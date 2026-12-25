# SPDX-License-Identifier: MIT
"""∫ P(x)·e^(αx + c) dx y ∫ P(x)·e^(αx + c)·cos(βx) dx con letras en α y β.

La primitiva es e^(αx + c) por otro polinomio (o por dos, uno con el coseno y otro con el seno) del mismo grado: se deriva y se igualan los
coeficientes de mayor a menor grado. Es lo mismo que integrar por partes tantas veces como grado tenga P, sin arrastrar los trozos.
"""

from __future__ import annotations

from fractions import Fraction

from academic_core.domain.circuits.mathlab import expresiones_ast as A
from academic_core.domain.circuits.mathlab import mvexpr_presentacion, mvexpr_walk
from academic_core.domain.circuits.mathlab import polinomios_multivariables as P
from academic_core.errors import AcademicCoreError

_1 = A.Num(Fraction(1))
Coef = dict[int, P.Polynomial]


def _factores(e: A.Expr, s: int = 1) -> list[tuple[A.Expr, int]]:
    if isinstance(e, A.Mul):
        return _factores(e.left, s) + _factores(e.right, s)
    if isinstance(e, A.Div):
        return _factores(e.left, s) + _factores(e.right, -s)
    if isinstance(e, A.Neg):
        return [(A.Num(Fraction(-1)), 1), *_factores(e.arg, s)]
    return [(e, s)]


def _exponente(e: A.Expr) -> A.Expr | None:
    if isinstance(e, A.Call) and e.name == "exp":
        return e.args[0]
    return e.exponent if isinstance(e, A.Pow) and isinstance(e.base, A.Const) and e.base.name == "e" else None


def _lineal(e: A.Expr, x: str) -> tuple[P.Polynomial, P.Polynomial] | None:
    """(α, c) de α·x + c."""
    p = P.as_poly(e)
    if P.atoms_of(p):
        return None
    c = _por_grado(p, x)
    return None if set(c) - {0, 1} else (c.get(1, {}), c.get(0, {}))


def _por_grado(p: P.Polynomial, x: str) -> Coef:
    out: Coef = {}
    for m, c in p.items():
        out.setdefault(P.mono_exp(m, x), {})[tuple((v, k) for v, k in m if v != x)] = c
    return out


def _potencia(p: P.Polynomial, n: int) -> P.Polynomial:
    r: P.Polynomial = {(): Fraction(1)}
    for _ in range(n):
        r = P.mul(r, p)
    return r


def _entre(e: A.Expr, d: P.Polynomial, n: int) -> A.Expr:
    if n == 0 or d == {(): Fraction(1)}:
        return e
    b = P.ordenado(d)
    return A.Div(e, b if n == 1 else A.Pow(b, A.Num(Fraction(n))))


def _signo(p: P.Polynomial) -> tuple[int, P.Polynomial]:
    """Si todos los términos son negativos, el menos sale fuera."""
    return (-1, P.scale(p, -1)) if p and all(c < 0 for c in p.values()) else (1, p)


def _divide(p: P.Polynomial, uno: P.Polynomial) -> P.Polynomial | None:
    """p entre un solo término; None si no sale justo."""
    (m, c), = uno.items()
    out = {}
    for t, v in p.items():
        q = P.mono_div(t, m)
        if q is None:
            return None
        out[q] = Fraction(v) / c
    return out


def primitiva(f: A.Expr, x: str) -> tuple[A.Expr, tuple[str, ...]] | None:
    """(primitiva, condiciones), o None si f no es de esa forma o no lleva letras donde importa."""
    arg: A.Expr | None = None
    onda: A.Call | None = None
    p: P.Polynomial = {(): Fraction(1)}
    k: A.Expr = _1
    letras: set[str] = set()                                # las que van dentro de la exponencial o de la onda
    try:
        for q, s in _factores(f):
            u = _exponente(q)
            if u is not None and mvexpr_walk.depends(u, x):
                u = u if s > 0 else A.Neg(u)
                letras |= mvexpr_walk.variables(u) - {x}
                arg = u if arg is None else A.Add(arg, u)
            elif isinstance(q, A.Call) and q.name in ("sin", "cos") and s > 0 and onda is None and mvexpr_walk.depends(q, x):
                onda = q
                letras |= mvexpr_walk.variables(q) - {x}
            elif not mvexpr_walk.depends(q, x):
                k = (q if k == _1 else A.Mul(k, q)) if s > 0 else A.Div(k, q)
            elif s > 0:
                n = P.as_poly(q)
                if P.atoms_of(n):
                    return None
                p = P.mul(p, n)
            else:
                return None
        if arg is None and onda is None:
            return None
        lin = _lineal(arg, x) if arg is not None else ({}, {})
        vaiven = _lineal(onda.args[0], x) if onda is not None else ({}, {})
    except AcademicCoreError:
        return None
    if lin is None or vaiven is None:
        return None
    alfa, beta = lin[0], vaiven[0]
    if not (P.all_vars(alfa) | P.all_vars(beta)) and (alfa or beta or not letras):           # con números ya hay quien lo hace
        return None
    c = _por_grado(p, x)
    g = max(c)
    if g > 8 or onda is not None and not beta:
        return None
    e_u = A.Call("exp", (P.ordenado(P.add(P.mul(alfa, {((x, 1),): Fraction(1)}), lin[1])),)) if alfa else None
    por = lambda a, b: b if a == _1 or a is None else a if b == _1 else A.Mul(a, b)  # noqa: E731
    con = lambda c, y, s: por(c, y) if s > 0 else por(c.arg, y) if isinstance(c, A.Neg) else A.Neg(por(c, y))  # noqa: E731
    if onda is None:
        if not alfa:                                        # e^(ax)·e^(−ax): ya no hay exponencial
            F = P.ordenado({t: v for j, q in c.items() for t, v in P.scale(P.mul(q, {((x, j + 1),): Fraction(1)}), Fraction(1, j + 1)).items()})
            return por(k, F), ()
        r: Coef = {}
        for j in range(g, -1, -1):                          # r_j es el numerador, con α^(g + 1 − j) debajo
            r[j] = P.add(P.mul(c.get(j, {}), _potencia(alfa, g - j)), P.scale(r.get(j + 1, {}), j + 1), -1)
        n: P.Polynomial = {}
        for j, q in r.items():
            n = P.add(n, P.mul(P.mul(q, _potencia(alfa, j)), {((x, j),): Fraction(1)} if j else {(): Fraction(1)}))
        abajo, s = alfa, 1
        if all(v < 0 for v in alfa.values()):
            abajo, s = P.scale(alfa, -1), (-1) ** (g + 1)
        s2, n = _signo(P.scale(n, s))
        veces = g + 1
        try:                                                # λ·e^(−λx)/λ: la λ de fuera se va con la de debajo
            delante = P.as_poly(k)
            if not P.atoms_of(delante) and len(delante) == 1:
                while len(abajo) == 1 and veces and (menos := _divide(delante, abajo)) is not None and P.all_vars(abajo):
                    delante, veces = menos, veces - 1
                s3, delante = _signo(delante)
                s2, k = s2 * s3, P.ordenado(delante)
        except AcademicCoreError:
            pass
        F = _entre(por(e_u, P.ordenado(n)) if n != {(): Fraction(1)} else e_u, abajo, veces)
        return con(k, F, s2), tuple([f"Si {mvexpr_presentacion.pretty(P.ordenado(abajo))} ≠ 0"] if P.all_vars(alfa) else [])
    v = onda.args[0]
    det = P.add(P.mul(alfa, alfa), P.mul(beta, beta))
    es_cos = onda.name == "cos"
    r, t = {}, {}
    for j in range(g, -1, -1):                              # lo de encima del coseno y del seno, con det^(g + 1 − j) debajo
        q = P.mul(c.get(j, {}), _potencia(det, g - j))
        pc = P.add(q if es_cos else {}, P.scale(r.get(j + 1, {}), j + 1), -1)
        ps = P.add({} if es_cos else q, P.scale(t.get(j + 1, {}), j + 1), -1)
        r[j], t[j] = P.add(P.mul(alfa, pc), P.mul(beta, ps), -1), P.add(P.mul(beta, pc), P.mul(alfa, ps))
    F: A.Expr | None = None
    unico = beta if not alfa and len(beta) == 1 else None   # sin exponencial, det = β²: se simplifica una β
    for j in range(g, -1, -1):
        nr, nt, bajo, veces = r[j], t[j], det, g + 1 - j
        if unico is not None:
            bajo, veces = unico, 2 * veces
            while veces and all(_divide(q, unico) is not None for q in (nr, nt) if q):
                nr, nt, veces = (_divide(nr, unico) or {}), (_divide(nt, unico) or {}), veces - 1
        trozos = [(q, A.Call(nombre, (v,))) for q, nombre in ((nr, "cos"), (nt, "sin")) if q]
        if not trozos:
            continue
        dentro: A.Expr | None = None
        trozos.sort(key=lambda z: _signo(z[0])[0] < 0)
        fuera = 1
        if all(_signo(q)[0] < 0 for q, _o in trozos):
            fuera, trozos = -1, [(P.scale(q, -1), o) for q, o in trozos]
        for q, o in trozos:
            s, q = _signo(q)
            uno = o if q == {(): Fraction(1)} else A.Mul(P.ordenado(q), o)
            dentro = (uno if s > 0 else A.Neg(uno)) if dentro is None else A.Add(dentro, uno) if s > 0 else A.Sub(dentro, uno)
        if j and len(trozos) == 1 and trozos[0][0] != {(): Fraction(1)}:           # 2x·cos(ax), y no x·2·cos(ax)
            dentro, j = por(P.ordenado(P.mul(_signo(trozos[0][0])[1], {((x, j),): Fraction(1)})), trozos[0][1]), 0
        x_j = None if j == 0 else A.Sym(x) if j == 1 else A.Pow(A.Sym(x), A.Num(Fraction(j)))
        termino = _entre(por(por(x_j, e_u) if x_j is not None and e_u is not None else x_j if e_u is None else e_u, dentro), bajo, veces)
        F = (termino if fuera > 0 else A.Neg(termino)) if F is None else A.Add(F, termino) if fuera > 0 else A.Sub(F, termino)
    if F is None:
        return None
    menos = isinstance(F, A.Neg)
    return con(k, F.arg if menos else F, -1 if menos else 1), (f"Si {mvexpr_presentacion.pretty(P.ordenado(beta if not alfa else det))} ≠ 0",)


__all__ = ["primitiva"]
