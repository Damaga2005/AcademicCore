# SPDX-License-Identifier: MIT
"""Helpers y constantes compartidos, en el bloque escindido de ``integracion.py``.

Procedencia: escisión por tema de ``integracion.py`` (regla de organización
de AGENTS.md); el código se mueve sin cambios. Helpers compartidos en
``integracion_base``; el módulo original queda como shim de compatibilidad.

Spec: MATH_LAB, primitivas más allá del motor E0.1 (`docs/labs/MATH_LAB.md`).
Incluye: Definiciones públicas: comprueba.
"""

from __future__ import annotations

import contextlib
import contextvars
import time
from collections.abc import Iterator

from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.errors import UnsupportedError, ValidationError

MAX_PROFUNDIDAD = 4
MAX_SEGUNDOS = 8.0

# El plazo de CPU vive en un ContextVar, no en una global: cada pestaña de la
# interfaz calcula en su propio hilo y un ContextVar es por hilo, así que dos
# cálculos simultáneos ya no se pisan ni se amplian el plazo el uno al otro.
_PLAZO: contextvars.ContextVar[float] = contextvars.ContextVar("mathlab_plazo", default=0.0)


def _fijar_plazo(momento: float) -> None:
    _PLAZO.set(momento)


def _agotado() -> bool:
    return time.monotonic() > _PLAZO.get()


@contextlib.contextmanager
def _plazo_acortado(minimo: float = 0.5) -> Iterator[None]:
    """Da a un subcálculo como mucho la mitad del plazo que queda (nunca menos de `minimo`)."""
    anterior = _PLAZO.get()
    ahora = time.monotonic()
    _PLAZO.set(min(anterior, ahora + max(minimo, (anterior - ahora) / 2)))
    try:
        yield
    finally:
        _PLAZO.set(anterior)


def _no(mensaje: str) -> UnsupportedError:
    return UnsupportedError(f"UNSUPPORTED: {mensaje}")


def _limpio(e):
    from academic_core.domain.circuits.mathlab import multiple as MI

    return MI._limpio(e)


def _d(e, v):
    from academic_core.domain.circuits.mathlab import derive_mv as DM

    try:
        return _limpio(DM.differentiate(e, v))
    except Exception:  # noqa: BLE001
        return _limpio(DM.derivada_directa(e, v))


def _concuerdan(pares, rel: float) -> bool:
    """Todos los pares (a, b) coinciden con tolerancia RELATIVA a la escala de la funcion: |a - b| <= rel * escala, escala = max|b| de la muestra.
    El suelo absoluto «max(1.0, |b|)» que se usaba daba por buena cualquier primitiva de una funcion cuyo orden de magnitud fuese < 1e-9
    (p. ej. x/1e13 -> F = x^2/1e13 pasaba la comprobacion)."""
    escala = max((abs(b) for _, b in pares), default=0.0)
    return all(abs(a - b) <= rel * escala for a, b in pares) if escala > 0 else all(a == b for a, b in pares)


def comprueba(F: mx.Expr, f: mx.Expr, var: str) -> bool:
    """F′ = f: exacta si se puede; si no, en 12 puntos con tolerancia relativa 1e-9."""
    from academic_core.domain.circuits.mathlab import verify as V

    try:
        dF = _d(F, var)
    except ValidationError:
        # la derivada simbólica desborda el techo de texto (√(cos x/sin x) derivada y
        # simplificada pasa de 2000 caracteres): se deriva F numéricamente
        return _comprueba_diferencias(F, f, var)
    except Exception:  # noqa: BLE001
        return False
    try:
        iguales, _, _ = V.check_equivalence(dF, f)
        if iguales:
            return True
    except Exception:  # noqa: BLE001
        pass
    nombres = sorted(mx.variables(f) | mx.variables(dF) | {var})
    pares = []
    for k in range(24):
        signo = -1 if k % 3 == 2 else 1
        env = {n: signo * (0.13 + 0.117 * k + 0.029 * i) for i, n in enumerate(nombres)}
        try:
            a, b = mx.valor_real(dF, env), mx.valor_real(f, env)
        except (ValueError, ZeroDivisionError, OverflowError):
            continue
        if a is None or b is None:
            continue
        pares.append((a, b))
    return len(pares) >= 6 and _concuerdan(pares, 1e-9)


def _comprueba_diferencias(F: mx.Expr, f: mx.Expr, var: str) -> bool:
    """F′ = f con diferencias centradas de paso 10⁻⁵ (error O(h²) ≈ 10⁻¹⁰): tolerancia
    relativa 10⁻⁶ en al menos 8 de 24 puntos, y ninguno en contra."""
    pares = []
    for k in range(24):
        x = (-1 if k % 3 == 2 else 1) * (0.13 + 0.117 * k)
        h = 1e-5
        try:
            a = (mx.valor_real(F, {var: x + h}) - mx.valor_real(F, {var: x - h})) / (2 * h)
            b = mx.valor_real(f, {var: x})
        except (TypeError, ValueError, ZeroDivisionError, OverflowError):
            continue
        if b is None:
            continue
        pares.append((a, b))
    return len(pares) >= 8 and _concuerdan(pares, 1e-6)
