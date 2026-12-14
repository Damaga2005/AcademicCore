# SPDX-License-Identifier: MIT
"""Integrales impropias con parametro, en el bloque escindido de ``impropia.py``.

Procedencia: escisión por tema de ``impropia.py`` (regla de organización
de AGENTS.md); el código se mueve sin cambios. Helpers compartidos en
``impropia_base``; el módulo original queda como shim de compatibilidad.

Spec: MATH_LAB ML-2 (T10), integrales impropias (`docs/labs/MATH_LAB.md`).
Incluye: Definiciones públicas: ConParametro, con_parametro.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction

from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab.impropia_base import _no
from academic_core.domain.circuits.mathlab.impropia_convergencia_valor import (
    convergencia,
)
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import ValidationError


@dataclass(frozen=True)
class ConParametro:
    parametro: str
    intervalos: tuple[tuple[Fraction | None, bool, Fraction | None, bool], ...]
    fronteras: tuple[Fraction, ...]
    rango: tuple[int, int]

    def texto(self) -> str:
        if not self.intervalos:
            return f"no converge para ningún {self.parametro} de [{self.rango[0]}, {self.rango[1]}]"
        partes = []
        for lo, clo, hi, chi in self.intervalos:
            izq = "−∞" if lo is None else str(lo)
            der = "+∞" if hi is None else str(hi)
            partes.append(("[" if clo else "(") + f"{izq}, {der}" + ("]" if chi else ")"))
        return f"converge si {self.parametro} ∈ " + " ∪ ".join(partes)


def _veredicto(f: mx.Expr, var: str, a: str, b: str, alfa: str, v: Fraction) -> bool | None:
    g = mx.substitute(f, alfa, mx.Num(v) if v >= 0 else mx.Neg(mx.Num(-v)))
    try:
        return convergencia(g, var, a, b, con_valor=False).converge
    except ValidationError as exc:
        if "NOT_IMPROPER" in str(exc):
            return True
        return None
    except Exception:  # noqa: BLE001
        return None


def _simple(lo: Fraction, hi: Fraction) -> Fraction:
    """The rational of smallest denominator in [lo, hi]."""
    for den in range(1, 1025):
        num = -(-lo.numerator * den // lo.denominator)     # ceil(lo·den)
        c = Fraction(num, den)
        if c <= hi:
            return c
    return (lo + hi) / 2


def con_parametro(f: mx.Expr, var: str, a: str, b: str, alfa: str,
                  trace: Trace | None = None, rango: tuple[int, int] = (-10, 10)
                  ) -> ConParametro:
    trace = trace if trace is not None else Trace()
    trace.metodo("impropia.barrido", f"barrido exacto en {alfa} con paso 1/4 en "
                 f"[{rango[0]}, {rango[1]}] y malla geométrica hasta ±10⁶, "
                 "con bisección racional de cada frontera",
                 why=("para cada valor del parámetro el criterio de comparación es exacto; "
                      "las fronteras se localizan donde cambia el veredicto y se comprueban "
                      "en el propio valor y a ambos lados; las sondas no decididas se ignoran"))
    muestras = [Fraction(k, 4) for k in range(4 * rango[0], 4 * rango[1] + 1)]
    alcance = _extiende_muestras_impropia(muestras, f, var, a, b, alfa)
    veredictos = [_veredicto(f, var, a, b, alfa, v) for v in muestras]
    if any(v is None for v in veredictos):
        malos = [str(m) for m, v in zip(muestras, veredictos) if v is None][:5]
        raise _no(f"no sé decidir la convergencia para {alfa} = {', '.join(malos)}…")
    fronteras: list[Fraction] = []
    for (m0, v0), (m1, v1) in zip(zip(muestras, veredictos), zip(muestras[1:], veredictos[1:])):
        if v0 == v1:
            continue
        lo, hi = m0, m1
        for _ in range(40):
            medio = (lo + hi) / 2
            if _veredicto(f, var, a, b, alfa, medio) == v0:
                lo = medio
            else:
                hi = medio
        c = _simple(lo, hi) if hi - lo < Fraction(1, 2 ** 30) else hi
        # c itself may belong to either side; check just around it
        eps = Fraction(1, 10 ** 6)
        if _veredicto(f, var, a, b, alfa, c - eps) == _veredicto(f, var, a, b, alfa, c + eps):
            raise _no(f"la frontera cerca de {alfa} ≈ {float(c):.6g} no se deja aislar")
        fronteras.append(c)
    # intervals of convergence
    intervalos = []
    puntos = [None] + fronteras + [None]
    for lo, hi in zip(puntos, puntos[1:]):
        medio = (Fraction(rango[0]) if lo is None else lo) if hi is None and lo is not None else None
        if lo is None and hi is None:
            prueba = Fraction(0)
        elif lo is None:
            prueba = hi - Fraction(1, 2)
        elif hi is None:
            prueba = lo + Fraction(1, 2)
        else:
            prueba = (lo + hi) / 2
        if not _veredicto(f, var, a, b, alfa, prueba):
            continue
        clo = lo is not None and bool(_veredicto(f, var, a, b, alfa, lo))
        chi = hi is not None and bool(_veredicto(f, var, a, b, alfa, hi))
        if intervalos and intervalos[-1][2] == lo and (intervalos[-1][3] or clo):
            prev = intervalos.pop()
            intervalos.append((prev[0], prev[1], hi, chi))
        else:
            intervalos.append((lo, clo, hi, chi))
    for c in fronteras:
        trace.regla("impropia.frontera", f"{alfa} = {c}: "
                    f"{'converge' if _veredicto(f, var, a, b, alfa, c) else 'diverge'} en la "
                    "frontera", why="el caso frontera se decide aparte (p = −1)")
    trace.aviso("impropia.rango", f"barrido en [{rango[0]}, {rango[1]}] con malla "
                                  f"geométrica decidida hasta ±{alcance:g}: fuera de ese "
                                  f"alcance de {alfa} se supone el mismo veredicto que en sus "
                                  "extremos")
    return ConParametro(alfa, tuple(intervalos), tuple(fronteras), rango)


def _extiende_muestras_impropia(muestras: list, f, var: str, a: str, b: str,
                                alfa: str) -> float:
    """Sondas geométricas ±10·2^k hasta ±10⁶; solo entran las decididas."""
    alcance = 10.0
    for signo in (-1, 1):
        for k in range(1, 18):
            m = Fraction(signo * 10 * 2 ** k)
            if abs(m) > 10 ** 6:
                break
            try:
                v = _veredicto(f, var, a, b, alfa, m)
            except Exception:  # noqa: BLE001
                continue
            if v is None:
                continue
            if m not in muestras:
                muestras.append(m)
            alcance = max(alcance, float(abs(m)))
    muestras.sort()
    return alcance
