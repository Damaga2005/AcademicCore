# SPDX-License-Identifier: MIT
"""Potencias con una letra en el exponente: e^(a·ln x) es x^a, xⁿ/x es xⁿ⁻¹ y n·xⁿ⁻¹·ln x + xⁿ⁻¹ es xⁿ⁻¹·(n·ln x + 1).

Con un exponente que no es un número entero, x^a solo existe con x > 0, y ahí todas estas igualdades valen.
"""

from __future__ import annotations

from fractions import Fraction

from academic_core.domain.circuits.mathlab import expresiones_ast as A
from academic_core.domain.circuits.mathlab import mvexpr_presentacion, mvexpr_walk
from academic_core.domain.circuits.mathlab import polinomios_multivariables as P
from academic_core.domain.circuits.mathlab.estudio_diferenciabilidad import _mapea
from academic_core.domain.circuits.mathlab.fracciones_con_letras import _factores, potencias
from academic_core.errors import AcademicCoreError

_1 = A.Num(Fraction(1))


def hay(e: A.Expr) -> bool:
    """Si alguna potencia lleva una letra en el exponente y también en la base."""
    return any(isinstance(n, A.Pow) and mvexpr_walk.variables(n.exponent) and mvexpr_walk.variables(n.base) or isinstance(n, A.Call) and n.name == "exp" and _de_logaritmo(n) is not None for n in mvexpr_walk._walk(e))


def _de_logaritmo(e: A.Expr) -> A.Expr | None:
    """u^k si e es e^(k·ln u) con k con letras."""
    k = e.args[0]
    menos = isinstance(k, A.Neg)
    fs = _factores(k.arg if menos else k)
    fs = [g for f in fs for g in ([A.Neg(_1), f.arg] if isinstance(f, A.Neg) else [f])]
    logs = [f for f in fs if isinstance(f, A.Call) and f.name == "ln"]
    if len(logs) != 1:
        return None
    resto = None
    for f in fs:
        if f is not logs[0]:
            resto = f if resto is None else A.Mul(resto, f)
    if resto is None or not mvexpr_walk.variables(resto) or mvexpr_walk.variables(resto) & mvexpr_walk.variables(logs[0]):
        return None
    u = logs[0].args[0]
    u = u.args[0] if isinstance(u, A.Call) and u.name == "abs" else u
    try:
        return A.Pow(u, P.ordenado(P.as_poly(A.Neg(resto) if menos else resto)))
    except AcademicCoreError:
        return None


def _orden(f: A.Expr) -> tuple:
    """Números, letras, potencias, y al final e^… y ln …"""
    b = f.base if isinstance(f, A.Pow) else f
    return (0 if isinstance(f, A.Num | A.Const) else 1 if isinstance(f, A.Sym) else 2 if isinstance(b, A.Sym) else 3 if not isinstance(f, A.Call) else 4 if f.name != "exp" else 5)


def _producto(fs: list[A.Expr], quebrado: bool = True) -> A.Expr:
    """El producto en orden, con las potencias de exponente −n − 1 en el denominador."""
    arriba, abajo = [], []
    for f in sorted(fs, key=_orden):
        if f == _1:
            continue
        if quebrado and isinstance(f, A.Pow) and mvexpr_walk.variables(f.exponent):
            try:
                k = P.as_poly(f.exponent)
            except AcademicCoreError:
                k = {}
            letras = [c for m, c in k.items() if m]
            if letras and all(c < 0 for c in letras):
                m = P.ordenado(P.scale(k, -1))
                abajo.append(f.base if m == _1 else A.Pow(f.base, m))
                continue
        arriba.append(f)

    def une(xs: list[A.Expr]) -> A.Expr:
        r = xs[0] if xs else _1
        for x in xs[1:]:
            r = A.Mul(r, x)
        return r
    return A.Div(une(arriba), une(abajo)) if abajo else une(arriba)


def _arriba_abajo(e: A.Expr) -> tuple[list[A.Expr], list[A.Expr]]:
    """Los factores de encima y de debajo, también en fracciones de fracciones."""
    if isinstance(e, A.Mul):
        (a, b), (c, d) = _arriba_abajo(e.left), _arriba_abajo(e.right)
        return a + c, b + d
    if isinstance(e, A.Div):
        (a, b), (c, d) = _arriba_abajo(e.left), _arriba_abajo(e.right)
        return a + d, b + c
    return ([], []) if e == _1 else ([e], [])


def junta(e: A.Expr, quebrado: bool = True) -> A.Expr:
    """La misma expresión con cada producto de potencias de la misma base en una sola."""
    def una(n: A.Expr) -> A.Expr:
        if isinstance(n, A.Call) and n.name == "exp" and (p := _de_logaritmo(n)) is not None:
            return p
        try:
            if isinstance(n, A.Pow) and isinstance(n.base, A.Pow):
                return potencias(n, [])
            if not isinstance(n, A.Mul | A.Div) or not any(isinstance(k, A.Pow) and mvexpr_walk.variables(k.exponent) for q in _arriba_abajo(n) for k in q):
                return n
            une = lambda xs: xs[0] if len(xs) == 1 else A.Mul(une(xs[:-1]), xs[-1]) if xs else _1  # noqa: E731
            arriba, abajo = _arriba_abajo(n)
            arriba, abajo = _arriba_abajo(potencias(A.Div(une(arriba), une(abajo)) if abajo else une(arriba), []))
            queda = [f for f in abajo if not (isinstance(f, A.Pow) and mvexpr_walk.variables(f.exponent))]
            suben = [A.Pow(f.base, P.ordenado(P.scale(P.as_poly(f.exponent), -1))) for f in abajo if f not in queda]
        except AcademicCoreError:
            return n
        r = _producto(arriba + suben, quebrado)
        if not queda:
            return r
        return A.Div(r.left, une([*queda, *_factores(r.right)])) if isinstance(r, A.Div) else A.Div(r, une(queda))

    return _mapea(e, una)


def _sumandos(e: A.Expr, s: int = 1) -> list[tuple[int, A.Expr]]:
    if isinstance(e, A.Add | A.Sub):
        return _sumandos(e.left, s) + _sumandos(e.right, s if isinstance(e, A.Add) else -s)
    return _sumandos(e.arg, -s) if isinstance(e, A.Neg) else [(s, e)]


def _comunes(trozos: list[A.Expr]) -> list[A.Expr]:
    """Lo que se puede sacar de todos: la potencia con letras más baja y las e^… iguales."""
    fuera: list[A.Expr] = []
    partes = [[f for f in _factores(t.left if isinstance(t, A.Div) else t)] + [A.Pow(f.base, P.ordenado(P.scale(P.as_poly(f.exponent), -1))) for f in _factores(t.right) if isinstance(f, A.Pow)] if isinstance(t, A.Div) else _factores(t) for t in trozos]
    for f in partes[0]:
        if isinstance(f, A.Call) and f.name == "exp" and all(f in q for q in partes):
            fuera.append(f)
    pots = [{f.base: f.exponent for f in q if isinstance(f, A.Pow) and mvexpr_walk.variables(f.exponent)} for q in partes]
    for b in pots[0]:
        if not all(b in q for q in pots):
            continue
        ks = [P.as_poly(q[b]) for q in pots]
        lejos = [P.add(k, ks[0], -1) for k in ks]
        if not any(set(d) - {()} for d in lejos):           # xⁿ y xᵐ no tienen una menor
            fuera.append(A.Pow(b, P.ordenado(ks[min(range(len(ks)), key=lambda i: lejos[i].get((), 0))])))
    return fuera


def saca_factor(e: A.Expr) -> A.Expr:
    """La potencia con letras que comparten todos los sumandos, fuera del paréntesis, si así no queda más largo."""
    from academic_core.domain.circuits.mathlab.cuasipolinomios import limpio
    from academic_core.domain.circuits.mathlab.fracciones_con_letras import reducida

    e = junta(e)
    arriba, abajo = (e.left, e.right) if isinstance(e, A.Div) else (e, _1)
    trozos = [(s, junta(t if abajo == _1 else A.Div(t, abajo))) for s, t in _sumandos(arriba)]
    if len(trozos) < 2:
        return e
    if not hay(e):
        return reducida(e)
    try:
        comunes = _comunes([t for _s, t in trozos])
    except AcademicCoreError:
        return e
    if not comunes:
        return e
    dentro: A.Expr | None = None
    for s, t in trozos:
        fs, bajo = _factores(t.left if isinstance(t, A.Div) else t), _factores(t.right) if isinstance(t, A.Div) else []
        for c in comunes:
            if c in fs:
                fs.remove(c)
            else:
                fs.append(A.Div(_1, c))
        r = _1
        for f in fs:
            r = A.Mul(r, f) if not isinstance(f, A.Div) else A.Div(r, f.right)
        for f in bajo:
            r = A.Div(r, f)
        r = limpio(junta(r))
        dentro = (r if s > 0 else A.Neg(r)) if dentro is None else A.Add(dentro, r) if s > 0 else A.Sub(dentro, r)
    dentro = limpio(dentro)
    if not mvexpr_walk._walk(dentro) or not any(isinstance(n, A.Call) for n in mvexpr_walk._walk(dentro)):
        dentro = reducida(dentro)
    if isinstance(dentro, A.Neg) and isinstance(dentro.arg, A.Add):
        dentro = A.Sub(A.Neg(dentro.arg.left), dentro.arg.right)
    fuera = _producto(comunes)
    r = dentro if fuera == _1 else fuera if dentro == _1 else A.Div(A.Mul(fuera.left, dentro) if fuera.left != _1 else dentro, fuera.right) if isinstance(fuera, A.Div) else A.Mul(fuera, dentro)
    return min((r, e), key=lambda q: len(mvexpr_presentacion.text(q)))


__all__ = ["hay", "junta", "saca_factor"]
