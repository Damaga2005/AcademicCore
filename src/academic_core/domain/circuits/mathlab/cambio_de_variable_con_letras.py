# SPDX-License-Identifier: MIT
"""Ecuaciones con letras que un cambio de variable vuelve de segundo grado: e^x + a·e^(−x) = 2b con u = e^x, x⁴ + a·x² + b = 0 con u = x².

Se busca qué trozo de la ecuación lleva dentro toda la incógnita, se llama u, se resuelve en u y se deshace el cambio. Al final, con números
en las letras, cada solución se sustituye y se mira que la función no cambie de signo en ningún otro sitio.
"""

from __future__ import annotations

from collections.abc import Callable
from fractions import Fraction

from academic_core.domain.circuits.mathlab import cuasipolinomios as Q
from academic_core.domain.circuits.mathlab import expresiones_ast as A
from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales as E
from academic_core.domain.circuits.mathlab import mvexpr_presentacion, mvexpr_valor_exacto, mvexpr_walk
from academic_core.domain.circuits.mathlab.estudio_diferenciabilidad import _mapea
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import AcademicCoreError

_UNO, _DOS = A.Num(Fraction(1)), A.Num(Fraction(2))


def _num(e: A.Expr) -> Fraction | None:
    k = None if mvexpr_walk.variables(e) else mvexpr_valor_exacto.exact_value(e)
    return Fraction(k) if isinstance(k, int | Fraction) else None


def _hiperbolicas(e: A.Expr) -> A.Expr:
    """cosh y sinh, con exponenciales."""
    if isinstance(e, A.Call) and e.name in ("cosh", "sinh"):
        mas, menos = A.Call("exp", e.args), A.Call("exp", (A.Neg(e.args[0]),))
        return A.Div(A.Add(mas, menos) if e.name == "cosh" else A.Sub(mas, menos), _DOS)
    return e


def _exponente(e: A.Expr, x: str) -> tuple[A.Expr | None, A.Expr, A.Expr] | None:
    """(base, k, c) si e es base^(k·x + c); la base None es el número e."""
    if isinstance(e, A.Call) and e.name == "exp":
        base, arriba = None, e.args[0]
    elif isinstance(e, A.Pow) and not mvexpr_walk.depends(e.base, x) and mvexpr_walk.depends(e.exponent, x):
        base, arriba = (None if isinstance(e.base, A.Const) and e.base.name == "e" else e.base), e.exponent
    else:
        return None
    lin = Q._lineal(arriba, x)
    return None if lin is None or _num(lin[0]) in (None, 0) else (base, *lin)


def _misma_base(f: A.Expr, x: str) -> A.Expr:
    """4^x y 2^x: la mayor, como potencia de la menor."""
    bases = {b for n in mvexpr_walk._walk(f) if (p := _exponente(n, x)) and p[0] is not None and (b := _num(p[0])) is not None and b > 0 and b != 1}
    if len(bases) < 2:
        return f
    menor = min(bases, key=lambda b: (max(b, 1 / b), b < 1))
    veces = {b: next((m for m in range(-12, 13) if m and menor ** m == b), None) for b in bases}
    if None in veces.values():
        return f

    def pon(e: A.Expr) -> A.Expr:
        b = _num(p[0]) if (p := _exponente(e, x)) and p[0] is not None else None
        return e if b is None or b == menor else A.Pow(A.Num(menor), A.Add(A.Mul(A.Mul(A.Num(Fraction(veces[b])), p[1]), A.Sym(x)), A.Mul(A.Num(Fraction(veces[b])), p[2])))

    return _mapea(f, pon)


def _uno_es_negativo(us: list[A.Expr]) -> bool:
    """Dos soluciones en u cuyo producto es un número negativo: una de las dos es siempre negativa."""
    from academic_core.domain.circuits.mathlab import multiple_integrando

    if len(us) != 2:
        return False
    k = _num(multiple_integrando._limpio(A.Mul(*us)))
    return k is not None and k < 0


def _potencia(e: A.Expr, x: str) -> int | None:
    """n si e es xⁿ."""
    if isinstance(e, A.Sym) and e.name == x:
        return 1
    if isinstance(e, A.Pow) and isinstance(e.base, A.Sym) and e.base.name == x:
        n = _num(e.exponent)
        return int(n) if n is not None and n.denominator == 1 and n > 0 else None
    return None


def _cambios(f: A.Expr, x: str) -> tuple[A.Expr, str, Callable, Callable] | None:
    """(la ecuación en u, qué es u, cómo se vuelve a x, qué tiene que cumplir u)."""
    nodos = [n for n in mvexpr_walk._walk(f) if mvexpr_walk.depends(n, x)]
    exps = [p for n in nodos if (p := _exponente(n, x))]
    u = A.Sym("u")
    if exps:
        base = exps[0][0]
        if any(b != base for b, _k, _c in exps):
            return None
        ks = [abs(_num(k)) for _b, k, _c in exps]
        paso = min(ks)
        if any((k / paso).denominator != 1 for k in ks):
            return None

        def pon(n: A.Expr) -> A.Expr:
            if (p := _exponente(n, x)) is None:
                return n
            k = _num(p[1]) / paso
            sube = A.Pow(u, A.Num(abs(k)))
            sube = sube if k > 0 else A.Div(_UNO, sube)
            return sube if _num(p[2]) == 0 else A.Mul(sube, A.Call("exp", (p[2],)) if base is None else A.Pow(base, p[2]))

        x_k = A.Mul(A.Num(paso), A.Sym(x)) if paso != 1 else A.Sym(x)
        divide = A.Num(paso) if base is None else A.Mul(A.Num(paso), A.Call("ln", (base,)))
        return _mapea(f, pon), mvexpr_presentacion.pretty(A.Call("exp", (x_k,)) if base is None else A.Pow(base, x_k)), lambda v: [A.Div(A.Call("ln", (v,)), divide)], lambda v: v > 0
    for n in nodos:
        if isinstance(n, A.Call) and n.name == "ln" and isinstance(n.args[0], A.Sym):
            return _mapea(f, lambda e: u if e == n else e), mvexpr_presentacion.pretty(n), lambda v: [A.Call("exp", (v,))], lambda v: True  # noqa: B023
    ns = [p for n in nodos if (p := _potencia(n, x)) and p > 1]
    if ns and all(p % 2 == 0 for p in ns):                  # solo potencias pares: x² = u
        g = _mapea(f, lambda e: A.Pow(u, A.Num(Fraction(_potencia(e, x) // 2))) if (_potencia(e, x) or 1) > 1 else e)
        return g, f"{x}²", lambda v: [A.Neg(A.Root(2, v)), A.Root(2, v)], lambda v: v >= 0
    return None


def resuelve(f: A.Expr, x: str, en_u: Callable, trace: Trace):
    """([soluciones], [condiciones], comprobaciones) o None. ``en_u`` resuelve la ecuación en u, como las demás con letras."""
    if "u" in mvexpr_walk.variables(f) or x == "u":
        return None
    letras = sorted(mvexpr_walk.variables(f) - {x})
    f = _misma_base(_mapea(f, _hiperbolicas), x)
    try:
        c = _cambios(f, x)
        if c is None or mvexpr_walk.depends(c[0], x):
            return None
        g, que, vuelve, vale = c
        paso = Trace(trace.level)
        r = en_u(g, "u", paso)
    except (AcademicCoreError, ArithmeticError):
        return None
    if r is None or not isinstance(r[0], list):
        return None
    from academic_core.domain.circuits.mathlab import multiple_integrando, mvexpr_parser
    from academic_core.domain.circuits.mathlab.fracciones_con_letras import presentable

    us = [mvexpr_parser.parse(t.split(" = ", 1)[1]) for t in r[0]]
    if not que.startswith("ln"):                            # e^x = 0 o x² = −4 no dan nada
        fuera = [v for v in us if (k := _num(v)) is not None and (k < 0 if que == f"{x}²" else k <= 0)]
        if fuera:
            us = [v for v in us if v not in fuera]
            paso.regla("cambio.imposible", ", ".join(f"u = {mvexpr_presentacion.pretty(v)}" for v in fuera) + f": se descarta, {que} no puede valer eso")
    if not que.startswith("ln") and _uno_es_negativo(us):
        una = {v: 0.7 + 0.3 * i for i, v in enumerate(letras)}
        us = [v for v in us if (E.valor_real(v, una) or 0) > 0]
        paso.regla("cambio.negativa", "El producto de las dos es un número negativo: una de ellas lo es siempre", why=f"y {que} no puede ser negativo")
    parejas = [(v, s) for v in us for s in ([v] if que == f"{x}²" and _num(v) == 0 else vuelve(v))]
    escritas = [presentable(multiple_integrando._limpio(s)) for _v, s in parejas]
    bien = _comprueba(f, x, letras, [(v, s) for (v, _), s in zip(parejas, escritas, strict=True)], vale)
    if bien < 4:
        return None
    trace.regla("cambio.variable", f"u = {que}", after=f"{mvexpr_presentacion.pretty(multiple_integrando._limpio(g))} = 0", why=f"toda la {x} está dentro de {que}")
    trace.extend(paso)
    trace.regla("cambio.deshacer", f"Se deshace el cambio: {que} = u", after="; ".join(f"{x} = {mvexpr_presentacion.pretty(s)}" for s in escritas))
    base = next((p[0] for n in mvexpr_walk._walk(f) if (p := _exponente(n, x)) and p[0] is not None and mvexpr_walk.variables(p[0])), None)
    de_base = [f"si {mvexpr_presentacion.pretty(base)} > 0", f"si {mvexpr_presentacion.pretty(base)} ≠ 1"] if base is not None else []
    siempre = que.startswith("ln") or all(_num(v) is not None or isinstance(v, A.Call) for v in us) or len(us) == 1 and len(r[0]) == 2
    dentro = "" if siempre else "cada solución vale mientras lo que hay dentro de su " + ("logaritmo sea positivo" if not que.endswith("²") else "raíz no sea negativo")
    return escritas, [*de_base, *r[2], *([dentro] if dentro else [])], bien


def _comprueba(f: A.Expr, x: str, letras: list[str], parejas: list[tuple], vale: Callable) -> int:
    """Cuántas sustituciones han salido 0; 0 si alguna falla o si la función cambia de signo donde no hay solución."""
    bien = 0
    for i in range(24):
        env = {v: (0.2 + ((0.6180339887 * (i + 1) * (j + 3)) % 1) * 2.6) * (1 if i % 3 else -1 if (i + j) % 2 else 1) for j, v in enumerate(letras)}
        sale = []
        for v, s in parejas:
            uv = E.valor_real(v, env)
            if uv is None or not vale(uv):
                continue
            xv = E.valor_real(s, env)
            fv = None if xv is None else E.valor_real(f, {**env, x: xv})
            if fv is None:
                continue
            if abs(fv) > 1e-7 * max(1.0, abs(xv)):
                return 0
            sale.append(xv)
            bien += 1
        antes = None
        for k in range(241):
            xv = -6.03 + 0.05 * k
            fv = E.valor_real(f, {**env, x: xv})
            if fv is not None and antes is not None and fv * antes < 0 and not any(xv - 0.06 <= s <= xv + 0.01 for s in sale):
                return 0
            antes = fv
    return bien
