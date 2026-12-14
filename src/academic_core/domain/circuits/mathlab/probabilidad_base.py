# SPDX-License-Identifier: MIT
"""Helpers y constantes compartidos, en el bloque escindido de ``probabilidad.py``.

Spec: MATH_LAB ML-9 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``probabilidad_base.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: fraccion, es_exacta, Phi, Q, phi, Phi_inv.
"""

from __future__ import annotations

import math
from fractions import Fraction

from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.errors import UnsupportedError, ValidationError


def _error(codigo: str, mensaje: str) -> ValidationError:
    return ValidationError(f"{codigo}: {mensaje}")


def _no(mensaje: str) -> UnsupportedError:
    return UnsupportedError(f"UNSUPPORTED: {mensaje}")


def fraccion(v, que: str = "el parámetro") -> Fraction:
    """Un número del enunciado como fracción exacta: ``"0,3"``, ``"1/6"``, ``2``."""
    if isinstance(v, Fraction):
        return v
    if isinstance(v, bool):
        raise _error("BAD_INPUT", f"{que} no es un número")
    if isinstance(v, int):
        return Fraction(v)
    if isinstance(v, float):
        if not math.isfinite(v):
            raise _error("BAD_INPUT", f"{que} no es finito")
        return Fraction(str(v))
    texto = str(v).strip().replace(",", ".").replace("−", "-")
    try:
        return Fraction(texto)
    except (ValueError, ZeroDivisionError):
        pass
    try:
        e = mx.parse(texto)
    except ValidationError:
        raise _error("BAD_INPUT", f"{que} «{v}» no es un número") from None
    q = mx.exact_value(e)
    if q is not None:
        return Fraction(q)
    val = mx.valor_real(e, {})
    if val is None:
        raise _error("BAD_INPUT", f"{que} «{v}» no es un número real")
    return Fraction(val).limit_denominator(10 ** 12)


def es_exacta(q: Fraction) -> bool:
    return q.denominator < 10 ** 9


# ---------------------------------------------------------------------------
# funciones especiales
# ---------------------------------------------------------------------------

SQRT2 = math.sqrt(2.0)


def Phi(z: float) -> float:
    """Función de distribución de la normal estándar."""
    return 0.5 * math.erfc(-z / SQRT2)


def Q(x: float) -> float:
    """Cola de la normal estándar: ``Q(x) = 1 − Φ(x) = ½·erfc(x/√2)``."""
    return 0.5 * math.erfc(x / SQRT2)


def phi(z: float) -> float:
    return math.exp(-0.5 * z * z) / math.sqrt(2 * math.pi)


def Phi_inv(p: float) -> float:
    """Cuantil de la normal estándar: aproximación racional de Acklam y dos pasos de
    Halley sobre ``erfc`` (error relativo < 1e-15)."""
    if not 0.0 < p < 1.0:
        raise _error("BAD_INPUT", "el cuantil necesita 0 < p < 1")
    a = (-3.969683028665376e+01, 2.209460984245205e+02, -2.759285104469687e+02,
         1.383577518672690e+02, -3.066479806614716e+01, 2.506628277459239e+00)
    b = (-5.447609879822406e+01, 1.615858368580409e+02, -1.556989798598866e+02,
         6.680131188771972e+01, -1.328068155288572e+01)
    c = (-7.784894002430293e-03, -3.223964580411365e-01, -2.400758277161838e+00,
         -2.549732539343734e+00, 4.374664141464968e+00, 2.938163982698783e+00)
    d = (7.784695709041462e-03, 3.224671290700398e-01, 2.445134137142996e+00,
         3.754408661907416e+00)
    if p < 0.02425:
        q = math.sqrt(-2 * math.log(p))
        x = (((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) / \
            ((((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1)
    elif p > 1 - 0.02425:
        q = math.sqrt(-2 * math.log(1 - p))
        x = -(((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) / \
            ((((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1)
    else:
        q = p - 0.5
        r = q * q
        x = (((((a[0] * r + a[1]) * r + a[2]) * r + a[3]) * r + a[4]) * r + a[5]) * q / \
            (((((b[0] * r + b[1]) * r + b[2]) * r + b[3]) * r + b[4]) * r + 1)
    for _ in range(2):
        e = Phi(x) - p if p < 0.5 else (1 - p) - Q(x)
        u = e * math.sqrt(2 * math.pi) * math.exp(x * x / 2)
        x = x - u / (1 + x * u / 2)
    return x
