# SPDX-License-Identifier: MIT
"""Transformadas y cuantiles, en el bloque escindido de ``va_continua.py``.

Spec: MATH_LAB ML-9 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``va_transformadas.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: Transformada, transforma.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from fractions import Fraction

from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab import probabilidad_especiales
from academic_core.domain.circuits.mathlab import probabilidad_intervalos
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.domain.circuits.mathlab.va_continua_base import _error, _no
from academic_core.domain.circuits.mathlab.va_densidad import (
    Densidad,
    invierte,
    muestreador,
)
from academic_core.domain.circuits.mathlab.va_expresiones import (
    _f_num,
    _num_integral,
    simplifica,
)


@dataclass(frozen=True)
class Transformada:
    g: mx.Expr
    tramos: tuple[tuple[float, float, mx.Expr], ...]   # (y0, y1, f_Y en ese intervalo)

    def f(self, y: float) -> float:
        for a, b, e in self.tramos:
            if a <= y <= b:
                v = mx.valor_real(e, {"y": y})
                return 0.0 if v is None else float(v)
        return 0.0


def transforma(d: Densidad, g: mx.Expr, trace: Trace, semilla: int = 20261007) -> Transformada:
    from academic_core.domain.circuits.mathlab import derive_mv as D

    var = d.var
    dg = D.differentiate(g, var)
    ramas = invierte(g, var)
    trace.metodo("transformacion.inversa", "ramas de la inversa: " + ", ".join(
        f"{var} = {mx.text(simplifica(h))}" for h in ramas),
                 why="se despeja x en y = g(x) deshaciendo cada operación en orden inverso; "
                     "una potencia par da dos ramas (±)")
    gx = _f_num(g, var)
    dgx = _f_num(dg, var)
    # puntos de corte: extremos de los tramos y ceros de g′
    cortes: set[float] = set()
    for t in d.tramos:
        a = -1e6 if t.a is None else float(t.a)
        b = 1e6 if t.b is None else float(t.b)
        cortes |= {a, b}
        n = 400
        prev = dgx(a + (b - a) * 0.5 / n)
        for i in range(1, n):
            x = a + (b - a) * (i + 0.5) / n
            v = dgx(x)
            if prev * v < 0:
                lo, hi = x - (b - a) / n, x
                for _ in range(80):
                    m = (lo + hi) / 2
                    if dgx(lo) * dgx(m) <= 0:
                        hi = m
                    else:
                        lo = m
                cortes.add((lo + hi) / 2)
            prev = v
        # ceros de g′ sin cambio de signo (x³ en 0): mínimos locales de |g′| que valen 0
        malla = [a + (b - a) * (i + 0.5) / n for i in range(n)]
        absd = [abs(dgx(x)) for x in malla]
        for i in range(1, n - 1):
            if absd[i] <= absd[i - 1] and absd[i] <= absd[i + 1]:
                lo, hi = malla[i - 1], malla[i + 1]
                for _ in range(100):
                    m1, m2 = lo + (hi - lo) / 3, hi - (hi - lo) / 3
                    if abs(dgx(m1)) < abs(dgx(m2)):
                        hi = m2
                    else:
                        lo = m1
                xc = (lo + hi) / 2
                vecinos = max(absd[i - 1], absd[i + 1])
                if abs(dgx(xc)) < 1e-9 and vecinos > 1e-6:
                    q = Fraction(xc).limit_denominator(1000)
                    cortes.add(float(q) if abs(float(q) - xc) < 1e-6 else xc)
    cortes_l = sorted(cortes)
    contribuciones: list[tuple[float, float, mx.Expr, mx.Expr]] = []  # (y0, y1, h, f_X tramo)
    for x0, x1 in zip(cortes_l, cortes_l[1:]):
        xm = (x0 + 1.0 if x1 >= 1e6 and x0 > -1e6 else x1 - 1.0 if x0 <= -1e6 < x1 < 1e6
              else (x0 + x1) / 2)
        tramo = next((t for t in d.tramos if t.contiene(xm)), None)
        if tramo is None:
            continue
        ya, yb = sorted((_limite_g(g, var, x0, "+"), _limite_g(g, var, x1, "-")))
        ym = gx(xm)
        h = None
        for r in ramas:
            v = mx.valor_real(r, {"y": ym})
            if v is not None and abs(v - xm) < 1e-7 * max(1, abs(xm)):
                h = r
                break
        if h is None:
            raise _no("ninguna rama de la inversa cae en un tramo monótono")
        contribuciones.append((ya, yb, h, tramo.expr))
    ys = sorted({c[0] for c in contribuciones} | {c[1] for c in contribuciones})
    tramos_y = []
    for y0, y1 in zip(ys, ys[1:]):
        ym = _rep(y0, y1)
        suma: mx.Expr = mx.ZERO
        for a, b, h, fx in contribuciones:
            if a <= ym <= b:
                dh = D.differentiate(h, "y")
                valor_dh = mx.valor_real(dh, {"y": ym})
                jac = dh if valor_dh is not None and valor_dh >= 0 else mx.Neg(dh)
                suma = mx.Add(suma, mx.Mul(mx.substitute(fx, var, h), jac))
        tramos_y.append((y0, y1, simplifica(suma)))
    trace.regla("transformacion.densidad", "; ".join(
        f"f_Y(y) = {mx.text(e)} en [{_fy(a)}, {_fy(b)}]" for a, b, e in tramos_y),
                why="f_Y(y) = Σ f_X(h(y))·|h′(y)| sobre las ramas monótonas (jacobiano de la "
                    "inversa)")
    T = Transformada(g, tuple(tramos_y))
    # segundo camino: ∫ f_Y = 1 y P(Y ≤ y0) por simulación sembrada de X
    tot = sum(_num_integral(T.f, a if math.isfinite(a) else None,
                            b if math.isfinite(b) else None) for a, b, _ in tramos_y)
    if abs(tot - 1) > 2e-5:   # singularidades integrables (y^(−2/3)) en un extremo
        raise _error("DISCREPANT", f"∫ f_Y = {tot:.10g} ≠ 1")
    muestra = muestreador(d)
    ymed = _cuantil_num(T, 0.5, tramos_y)
    sim = probabilidad_intervalos.simula(lambda gen: 1.0 if gx(muestra(gen)) <= ymed else 0.0, 20000, semilla)
    if not sim.dentro(0.5, 5):
        raise _error("DISCREPANT", f"P(g(X) ≤ mediana) simulada {sim.texto()} ≠ 0,5")
    trace.verificacion("transformacion.comprobacion",
                       f"∫ f_Y = {tot:.10g} y la mediana de f_Y ({ymed:.6g}) deja "
                       f"{sim.texto()} de las muestras simuladas de g(X)")
    return T


def _limite_g(g: mx.Expr, var: str, x: float, lado: str) -> float:
    """g en un extremo de un tramo monótono, por límite exacto (±∞ incluidos)."""
    from academic_core.domain.circuits.mathlab import limites_motor

    if abs(x) >= 1e6:
        punto = "oo" if x > 0 else "-oo"
        lado = ""
    else:
        q = Fraction(x).limit_denominator(10 ** 6)
        punto = str(q) if abs(float(q) - x) < 1e-12 else repr(x)
    try:
        lim = limites_motor.limite(g, var, punto, lado)
        if lim.valor in ("inf", "oo", "+oo", "∞", "+∞"):
            return math.inf
        if lim.valor in ("-inf", "-oo", "-∞", "−∞"):
            return -math.inf
        if lim.expr is not None:
            v = mx.valor_real(lim.expr, {})
            if v is not None and math.isfinite(v):
                return _redondea(float(v))
    except Exception:  # noqa: BLE001
        pass
    paso = 1e-9 * max(1.0, abs(x))
    v = _f_num(g, var)(x + paso if lado == "+" else x - paso) if abs(x) < 1e6 else \
        _f_num(g, var)(x)
    return _redondea(v)


def _rep(a: float, b: float) -> float:
    """Un punto interior representativo de (a, b), también si un extremo es infinito."""
    if math.isfinite(a) and math.isfinite(b):
        return a + 0.37 * (b - a)
    if math.isfinite(a):
        return a + 1.0
    if math.isfinite(b):
        return b - 1.0
    return 0.0


def _fy(v: float) -> str:
    return "−∞" if v == -math.inf else "+∞" if v == math.inf else f"{v:.6g}"


def _redondea(v: float) -> float:
    if abs(v) > 1e5:
        return math.inf if v > 0 else -math.inf
    q = Fraction(v).limit_denominator(1000)
    return float(q) if abs(float(q) - v) < 1e-9 else v


def _cuantil_num(T: Transformada, p: float, tramos) -> float:
    a = tramos[0][0] if math.isfinite(tramos[0][0]) else -1.0
    b = tramos[-1][1] if math.isfinite(tramos[-1][1]) else 1.0

    def F(y):
        total = 0.0
        for y0, y1, _ in tramos:
            if y <= y0:
                break
            total += _num_integral(T.f, y0 if math.isfinite(y0) else None, min(y1, y))
        return total
    return probabilidad_especiales._biseccion(F, p, a, b)
