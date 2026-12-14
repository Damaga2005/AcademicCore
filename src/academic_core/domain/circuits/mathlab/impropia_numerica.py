# SPDX-License-Identifier: MIT
"""Cuadratura y valor numerico, en el bloque escindido de ``impropia.py``.

Procedencia: escisión por tema de ``impropia.py`` (regla de organización
de AGENTS.md); el código se mueve sin cambios. Helpers compartidos en
``impropia_base``; el módulo original queda como shim de compatibilidad.

Spec: MATH_LAB ML-2 (T10), integrales impropias (`docs/labs/MATH_LAB.md`).
Incluye: Definiciones públicas: valor_numerico.
"""

from __future__ import annotations

from fractions import Fraction

from academic_core.domain.circuits.mathlab import limites_termino_principal as LM
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab.impropia_base import (
    _cambio_fase,
    _es_inf,
    _frecuencia,
)


def _gauss_legendre(n: int) -> list[tuple[float, float]]:
    """Nodos y pesos de Gauss–Legendre en [−1, 1] (Newton sobre Pₙ), sin numpy."""
    import math

    nodos = []
    for i in range(1, n + 1):
        x = math.cos(math.pi * (i - 0.25) / (n + 0.5))
        for _ in range(100):
            p0, p1 = 1.0, x
            for k in range(2, n + 1):
                p0, p1 = p1, ((2 * k - 1) * x * p1 - (k - 1) * p0) / k
            dp = n * (x * p1 - p0) / (x * x - 1)
            dx = p1 / dp
            x -= dx
            if abs(dx) < 1e-16:
                break
        nodos.append((x, 2 / ((1 - x * x) * dp * dp)))
    return nodos


_GL = None


def _gl(f, a: float, b: float) -> float:
    global _GL
    if _GL is None:
        _GL = _gauss_legendre(24)
    m, r = (a + b) / 2, (b - a) / 2
    return r * sum(w * f(m + r * x) for x, w in _GL)


def _wynn(sumas: list[float]) -> tuple[float, float]:
    """Algoritmo ε de Wynn: límite de una sucesión de sumas parciales alternadas."""
    e_prev = [0.0] * (len(sumas) + 1)
    e_cur = list(sumas)
    mejores = []
    for k in range(1, len(sumas)):
        e_next = []
        for i in range(len(e_cur) - 1):
            d = e_cur[i + 1] - e_cur[i]
            if d == 0:
                return e_cur[i + 1], 0.0
            e_next.append(e_prev[i + 1] + 1 / d)
        e_prev, e_cur = e_cur, e_next
        if k % 2 == 0 and e_cur:
            mejores.append(e_cur[-1])
        if len(e_cur) < 2:
            break
    if len(mejores) < 2:
        return sumas[-1], abs(sumas[-1] - sumas[-2])
    return mejores[-1], abs(mejores[-1] - mejores[-2])




def valor_numerico(f: mx.Expr, var: str, a: str, b: str) -> tuple[float, float] | None:
    """(valor, error estimado) de una integral que se sabe convergente.

    Oscilante hacia ±∞ (cos x/(1 + x²)): integrales entre semiperiodos y ε de Wynn
    sobre las sumas parciales. En otro caso, tanh-sinh con dos tamaños de malla."""
    import math

    def F(x):
        try:
            v = mx.valor_real(f, {var: x})
        except (OverflowError, ValueError, ZeroDivisionError):
            return 0.0
        return 0.0 if v is None or not math.isfinite(v) else float(v)

    ia, ib = _es_inf(a), _es_inf(b)
    if ib and not ia:
        cambio = _cambio_fase(f, var)
        if cambio is not None:
            # sin(x³): con u = x³ la fase es lineal y valen los semiperiodos + Wynn
            g, p_ = cambio
            xa = float(mx.valor_real(mx.parse(a), {}))
            if xa >= 0:
                ua = mx.text(mx.Num(Fraction(xa ** float(p_)).limit_denominator(10 ** 9)))
                return valor_numerico(g, var, ua, "oo")
    w = _frecuencia(f, var) if (ia or ib) else None
    if w and not (ia and ib):
        semi = math.pi / w
        if ib:
            x0 = float(mx.valor_real(mx.parse(a), {}))
            # el tramo inicial hasta el primer múltiplo, por tanh-sinh si hace falta
            inicio = 0.0
            paso = semi
            borde = math.ceil(x0 / semi) * semi if x0 > 0 else 0.0
            if borde > x0:
                r = valor_numerico(f, var, a, mx.text(mx.Num(Fraction(borde).limit_denominator(10 ** 12))))
                inicio = r[0] if r else _gl(F, x0, borde)
            else:
                borde = x0
            # el primer semiperiodo por doble exponencial: puede tener una singularidad
            # integrable en el borde (u^(−2/3) tras u = x³) que Gauss–Legendre no ve
            primero = valor_numerico(
                f, var, mx.text(mx.Num(Fraction(borde).limit_denominator(10 ** 12))),
                mx.text(mx.Num(Fraction(borde + paso).limit_denominator(10 ** 12))))
            err0 = primero[1] if primero else 0.0
            s = inicio + (primero[0] if primero else _gl(F, borde, borde + paso))
            sumas = [s]
            for k in range(1, 60):
                s += _gl(F, borde + k * paso, borde + (k + 1) * paso)
                sumas.append(s)
            v, err = _wynn(sumas)
            return v, max(err + err0, 1e-14 * max(1.0, abs(v)))
        g = mx.substitute(f, var, mx.Neg(mx.Sym(var)))
        b_ = mx.text(LM._limpio(mx.Neg(mx.parse(b))))
        return valor_numerico(g, var, b_, "oo")
    if w and ia and ib:
        izq = valor_numerico(f, var, "-oo", "0")
        der = valor_numerico(f, var, "0", "oo")
        if izq is None or der is None:
            return None
        return izq[0] + der[0], izq[1] + der[1]
    # doble exponencial: sinh-sinh en (−∞, ∞), exp-sinh en [a, ∞), tanh-sinh en [a, b];
    # las tres llevan los nodos a los extremos tan deprisa que una cola algebraica
    # (x^(−3/2)) o una singularidad en el borde no estropean la suma
    if ia and ib:
        def nodo(s_):
            u = math.pi / 2 * math.sinh(s_)
            return math.sinh(u), math.pi / 2 * math.cosh(s_) * math.cosh(u)
    elif ia or ib:
        x0 = float(mx.valor_real(mx.parse(b if ia else a), {}))
        sg = -1.0 if ia else 1.0

        def nodo(s_):
            e = math.exp(math.pi / 2 * math.sinh(s_))
            return x0 + sg * e, math.pi / 2 * math.cosh(s_) * e
    else:
        xa = float(mx.valor_real(mx.parse(a), {}))
        xb = float(mx.valor_real(mx.parse(b), {}))

        def nodo(s_):
            # la distancia al extremo más cercano, sin cancelación: x − a = L/(1 + e^(−2u))
            u = math.pi / 2 * math.sinh(s_)
            L = xb - xa
            x = xa + L / (1 + math.exp(-2 * u)) if u < 0 else xb - L / (1 + math.exp(2 * u))
            return x, L / 2 * math.pi / 2 * math.cosh(s_) / math.cosh(u) ** 2

    def suma(h: float) -> float:
        total = 0.0
        kmax = int((5.0 if (ia or ib) else 4.0) / h)
        for k in range(-kmax, kmax + 1):
            try:
                x, peso = nodo(k * h)
                if ia or ib or (min(xa, xb) < x < max(xa, xb)):
                    total += F(x) * peso * h
            except (OverflowError, ZeroDivisionError):
                continue
        return total

    gruesa, fina = suma(1 / 32), suma(1 / 64)
    err = max(abs(fina - gruesa), 1e-15 * max(1.0, abs(fina)))
    if not (ia or ib):
        # singular en un extremo finito (1/√(1 − x²) en ±1): f(x) pierde cifras al
        # evaluarse tan cerca del borde, y la diferencia entre mallas no lo ve
        def singular(x):
            try:
                v = mx.valor_real(f, {var: x})
            except (OverflowError, ValueError, ZeroDivisionError):
                return True
            return v is None or not math.isfinite(v)
        if singular(xa) or singular(xb):
            err = max(err, 1e-7 * max(1.0, abs(fina)))
    return fina, err
