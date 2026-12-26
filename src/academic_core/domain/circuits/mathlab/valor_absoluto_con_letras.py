# SPDX-License-Identifier: MIT
"""k·|m·x + n| + r = 0 con letras en k, m, n o r: se despeja la barra y salen dos rectas, si lo de la derecha no es negativo."""

from __future__ import annotations

from fractions import Fraction
from math import lcm

from academic_core.domain.circuits.mathlab import expresiones_ast as A
from academic_core.domain.circuits.mathlab import fracciones_con_letras as F
from academic_core.domain.circuits.mathlab import mvexpr_presentacion as pres
from academic_core.domain.circuits.mathlab import mvexpr_walk
from academic_core.domain.circuits.mathlab import polinomios_multivariables as P
from academic_core.domain.circuits.mathlab.estudio_diferenciabilidad import _mapea
from academic_core.domain.circuits.mathlab.mvexpr_evaluacion_especiales import valor_real
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import AcademicCoreError

_W = "w__"


def _coef(p: P.Polynomial, v: str) -> tuple[P.Polynomial, P.Polynomial] | None:
    """(k, r) de k·v + r, o None si v no va a la primera potencia."""
    if any(P.is_atom(n) for m in p for n, _e in m) or max((P.mono_exp(m, v) for m in p), default=0) != 1:
        return None
    k = {tuple(f for f in m if f[0] != v): c for m, c in p.items() if P.mono_exp(m, v)}
    return k, {m: c for m, c in p.items() if not P.mono_exp(m, v)}


def _entre(a: P.Polynomial, b: P.Polynomial) -> A.Expr:
    if not a:
        return A.Num(Fraction(0))
    if set(b) == {()}:
        a, b = P.scale(a, 1 / b[()]), P.const(1)
        k = lcm(*[c.denominator for c in a.values()])
        entero = P.ordenado(P.scale(a, k))
        return A.Num(a[()]) if set(a) == {()} else entero if k == 1 else A.Div(entero, A.Num(Fraction(k)))
    return F.presentable(A.Div(P.to_expr(a), P.to_expr(b)))


def resuelve(f: A.Expr, x: str, trace: Trace) -> tuple[dict[str, str], list[A.Expr], int] | None:
    """(las filas, lo que no puede ser 0, cuántas comprobaciones), o None si no es de esta forma."""
    barras = {n for n in mvexpr_walk._walk(f) if isinstance(n, A.Call) and n.name == "abs" and x in mvexpr_walk.variables(n)}
    if len(barras) != 1:
        return None
    barra, = barras
    try:
        fuera = P.as_poly(_mapea(f, lambda n: A.Sym(_W) if n == barra else n))
        dentro = P.as_poly(barra.args[0])
    except AcademicCoreError:
        return None
    if (kr := _coef(fuera, _W)) is None:
        return None
    if any(P.mono_exp(m, x) for m in fuera) or (mn := _coef(dentro, x)) is None:
        from academic_core.domain.circuits.mathlab import valor_absoluto_con_x_fuera

        return valor_absoluto_con_x_fuera.resuelve(barra, *kr, f, x, trace)
    (k, r), (m, n) = kr, mn
    menos_r = P.scale(r, -1)
    q = _entre(menos_r, k)
    trace.regla("absoluto.despeja", f"Se deja sola la barra: {pres.pretty(barra)} = {pres.pretty(q)}", why="un valor absoluto nunca es negativo: si lo de la derecha lo es, no hay solución")
    # (m·x + n)·k = ∓r → x = (∓r − n·k)/(m·k)
    nk, mk = P.mul(n, k), P.mul(m, k)
    dos = [_entre(P.add(t, nk, -1), mk) for t in (r, menos_r)] if menos_r else [_entre(P.scale(n, -1), m)]
    trace.regla("absoluto.dos", " o ".join(f"{pres.pretty(barra.args[0])} = {t}" for t in ((f"-({pres.pretty(q)})", pres.pretty(q)) if menos_r else ("0",))))
    bien = 0
    for i in range(16):
        en = {v: Fraction((-1) ** ((i >> j) & 1) * (3 * i + 5 * j + 2), 4 + j) for j, v in enumerate(sorted(mvexpr_walk.variables(f) - {x}))}
        vq = valor_real(q, {v: float(c) for v, c in en.items()})
        if vq is None:
            continue
        for s in dos:
            env = {v: float(c) for v, c in en.items()}
            xv = valor_real(s, env)
            resto = None if xv is None else valor_real(f, env | {x: xv})
            if resto is None or (abs(resto) < 1e-9 * (1 + abs(vq) * 40)) != (vq >= 0):
                return None
        bien += 1
    if bien < 8:
        return None
    sol = ", ".join(dict.fromkeys(f"{x} = {pres.pretty(s)}" for s in dos))
    if isinstance(q, A.Num):
        filas = {"": sol if q.value >= 0 else "no hay ninguna solución"}
    elif isinstance(q, A.Pow) and isinstance(q.exponent, A.Num) and q.exponent.value % 2 == 0:
        filas = {"": sol}                                    # a² nunca es negativo
    else:
        guia = pres.pretty(q.left if isinstance(q, A.Div) and isinstance(q.right, A.Num) and q.right.value > 0 else q)
        filas = {f"Si {guia} ≥ 0": sol, f"Si {guia} < 0": "no hay ninguna solución"}
    return filas, [P.to_expr(p) for p in (k, m) if set(p) != {()}], bien


__all__ = ["resuelve"]
