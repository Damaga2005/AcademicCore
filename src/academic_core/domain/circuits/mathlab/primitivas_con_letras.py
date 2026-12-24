# SPDX-License-Identifier: MIT
"""Las primitivas de tabla con letras en vez de números: ∫xⁿ dx, ∫dx/(x² + a²), ∫dx/√(a² − x²)… con la condición que pide cada una."""

from __future__ import annotations

from fractions import Fraction
from math import isqrt

from academic_core.domain.circuits.mathlab import expresiones_ast as A
from academic_core.domain.circuits.mathlab import limite_con_letras, mvexpr_presentacion, mvexpr_walk
from academic_core.domain.circuits.mathlab import polinomios_multivariables as P
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import AcademicCoreError

_1, _2 = A.Num(Fraction(1)), A.Num(Fraction(2))


def _por(*fs: A.Expr) -> A.Expr:
    fs = tuple(f for f in fs if f != _1)
    out = fs[0] if fs else _1
    for f in fs[1:]:
        out = A.Mul(out, f)
    return out


def _entre(a: A.Expr, b: A.Expr) -> A.Expr:
    return a if b == _1 else A.Div(a, b)


def _constante(f: A.Expr, x: str) -> tuple[A.Expr, A.Expr]:
    """f = k·g, con k sin la variable."""
    if not mvexpr_walk.depends(f, x):
        return f, _1
    if isinstance(f, A.Neg):
        k, g = _constante(f.arg, x)
        return A.Neg(k), g
    if isinstance(f, A.Mul):
        (k1, g1), (k2, g2) = _constante(f.left, x), _constante(f.right, x)
        return _por(k1, k2), _por(g1, g2)
    if isinstance(f, A.Div):
        (k1, g1), (k2, g2) = _constante(f.left, x), _constante(f.right, x)
        return _entre(k1, k2), _entre(g1, g2)
    return _1, f


def _coeficientes(q: A.Expr, x: str) -> dict[int, P.Polynomial] | None:
    """Los coeficientes de cada potencia de x, que pueden llevar letras."""
    try:
        p = P.as_poly(q)
    except AcademicCoreError:
        return None
    if P.atoms_of(p):
        return None
    out: dict[int, P.Polynomial] = {}
    for m, c in p.items():
        out.setdefault(P.mono_exp(m, x), {})[tuple((v, k) for v, k in m if v != x)] = c
    return out


def _raiz(p: P.Polynomial) -> tuple[int, A.Expr, list[str], list[str]]:
    """(signo, √|p|, lo que tiene que ser > 0 para que valga, las letras que salen de la raíz de un cuadrado)."""
    if len(p) == 1:
        (m, c), = p.items()
        s, c = (1 if c > 0 else -1), abs(c)
        n, d = isqrt(c.numerator), isqrt(c.denominator)
        raiz = A.Num(Fraction(n, d)) if n * n == c.numerator and d * d == c.denominator else A.Root(2, A.Num(c))
        if all(k % 2 == 0 for _v, k in m):
            letras = P.to_expr({tuple((v, k // 2) for v, k in m): Fraction(1)}) if m else _1
            return s, _por(raiz, letras), [], [mvexpr_presentacion.pretty(letras)] if m else []
        dentro = P.to_expr({m: Fraction(1)})
        return s, _por(raiz, A.Root(2, dentro)), [mvexpr_presentacion.pretty(dentro)], []
    e = P.ordenado(p)
    return 1, A.Root(2, e), [mvexpr_presentacion.pretty(e)], []


def _cuadratica(q: A.Expr, x: str, forma: str) -> tuple[A.Expr, list[str]] | None:
    """∫ de 1/Q, 1/√Q o √Q, con Q = q·x² + p."""
    c = _coeficientes(q, x)
    if c is None or set(c) != {0, 2}:
        return None
    sp, a, ca, la = _raiz(c[0])
    sq, b, cb, lb = _raiz(c[2])
    X = A.Sym(x)
    bx = _por(b, X)
    condiciones = [f"Si {k} > 0" for k in (*ca, *cb)]
    if forma == "inversa":
        condiciones += [f"Si {k} ≠ 0" for k in dict.fromkeys((*la, *lb))]
        if sp == sq:
            F = _entre(A.Call("atan", (_entre(bx, a),)), _por(a, b))
            return (F if sp > 0 else A.Neg(F)), condiciones
        F = _entre(A.Call("ln", (A.Call("abs", (A.Div(A.Sub(bx, a), A.Add(bx, a)),)),)), _por(_2, a, b))
        return (F if sq > 0 else A.Neg(F)), condiciones
    if sq < 0 and sp < 0:
        return None                                         # la raíz de algo negativo
    if sq > 0:
        condiciones += [f"Si {k} > 0" for k in lb]
        vuelta = _entre(A.Call("ln", (A.Call("abs", (A.Add(bx, A.Root(2, q)),)),)), b)
    else:
        condiciones += [f"Si {k} > 0" for k in dict.fromkeys((*la, *lb))]
        vuelta = _entre(A.Call("asin", (_entre(bx, a),)), b)
    if forma == "inversa_raiz":
        return vuelta, condiciones
    medio = A.Div(_por(X, A.Root(2, q)), _2)
    p = P.ordenado({m: abs(k) if len(c[0]) == 1 else k for m, k in c[0].items()})
    resto = A.Div(_por(p, vuelta), _2)
    return (A.Add if sp > 0 else A.Sub)(medio, resto), condiciones


def _potencia(g: A.Expr, x: str) -> tuple[A.Expr, list[str]] | None:
    """xⁿ, (a·x + b)ⁿ y xⁿ·ln x, con n una letra."""
    con_ln = False
    if isinstance(g, A.Mul) and A.Call("ln", (A.Sym(x),)) in (g.left, g.right):
        con_ln, g = True, g.right if g.left == A.Call("ln", (A.Sym(x),)) else g.left
    if not isinstance(g, A.Pow) or mvexpr_walk.depends(g.exponent, x) or not mvexpr_walk.variables(g.exponent):
        return None
    c = _coeficientes(g.base, x)
    if c is None or 1 not in c or not set(c) <= {0, 1} or con_ln and g.base != A.Sym(x):
        return None
    mas = P.ordenado(P.as_poly(A.Add(g.exponent, _1)))
    k = P.ordenado(c[1])
    subida = A.Pow(g.base, mas)
    donde = [f"Si {mvexpr_presentacion.pretty(mas)} ≠ 0; si es 0, la primitiva lleva un logaritmo"]
    if mvexpr_walk.variables(k):
        donde.append(f"Si {mvexpr_presentacion.pretty(k)} ≠ 0")
    if con_ln:
        return A.Sub(A.Div(A.Mul(subida, A.Call("ln", (A.Sym(x),))), mas), A.Div(subida, A.Pow(mas, _2))), donde
    return A.Div(subida, _por(k, mas)), donde


def _exponencial_por_onda(f: A.Expr, x: str) -> tuple[A.Expr, list[str]] | None:
    """∫e^(ax)·cos(bx) y ∫e^(ax)·sen(bx), que por partes dos veces salen con decenas de términos."""
    if not isinstance(f, A.Mul):
        return None
    lados = [A.Call("exp", (h.exponent,)) if isinstance(h, A.Pow) and h.base == A.Const("e") else h for h in (f.left, f.right)]
    por_nombre = {("onda" if h.name in ("sin", "cos") else h.name): h for h in lados if isinstance(h, A.Call) and len(h.args) == 1}
    if set(por_nombre) != {"exp", "onda"}:
        return None
    ca, cb = (_coeficientes(por_nombre[k].args[0], x) for k in ("exp", "onda"))
    if not ca or not cb or set(ca) != {1} or set(cb) != {1} or not set().union(*(P.all_vars(c[1]) for c in (ca, cb))):
        return None
    a, b = P.ordenado(ca[1]), P.ordenado(cb[1])
    u = por_nombre["onda"].args[0]
    sen, cos = A.Call("sin", (u,)), A.Call("cos", (u,))
    dentro = A.Add(_por(a, cos), _por(b, sen)) if por_nombre["onda"].name == "cos" else A.Sub(_por(a, sen), _por(b, cos))
    suma = P.ordenado(P.as_poly(A.Add(A.Pow(a, _2), A.Pow(b, _2))))
    return A.Div(A.Mul(por_nombre["exp"], dentro), suma), [f"Si {mvexpr_presentacion.pretty(suma)} ≠ 0"]


def _campana(f: A.Expr, x: str) -> tuple[A.Expr, list[str]] | None:
    """∫e^(−a·x²) = √π/(2√a)·erf(√a·x)."""
    u = f.exponent if isinstance(f, A.Pow) and f.base == A.Const("e") else f.args[0] if isinstance(f, A.Call) and f.name == "exp" else None
    if u is None or not mvexpr_walk.variables(u) - {x}:
        return None
    k, g = _constante(u, x)
    if g != A.Pow(A.Sym(x), _2):
        return None
    arriba, abajo = limite_con_letras._fraccion(k)
    try:
        (s1, a1, c1, l1), (s2, a2, c2, l2) = (_raiz(P.as_poly(t)) for t in (arriba, abajo))
    except AcademicCoreError:
        return None
    if s1 * s2 > 0:
        return None
    dentro = _entre(_por(a1, A.Sym(x)), a2)
    return A.Div(_por(a2, A.Root(2, A.Const("pi")), A.Call("erf", (dentro,))), _por(_2, a1)), [f"Si {v} > 0" for v in (*c1, *c2, *l1, *l2)]


def _factores(e: A.Expr) -> list[A.Expr]:
    if isinstance(e, A.Mul):
        return _factores(e.left) + _factores(e.right)
    return _factores(e.base) if isinstance(e, A.Pow) and isinstance(e.exponent, A.Num) and e.exponent.value > 0 else [e]


def divisores(F: A.Expr, x: str) -> tuple[str, ...]:
    """Las letras por las que divide una primitiva, que no pueden ser 0: en ln|ax + b|/a, la a."""
    out = [d for n in mvexpr_walk._walk(F) if isinstance(n, A.Div) and not mvexpr_walk.depends(n.right, x) for d in _factores(n.right) if mvexpr_walk.variables(d)]
    return tuple(dict.fromkeys(f"Si {mvexpr_presentacion.pretty(d)} ≠ 0" for d in out))


def directa(f: A.Expr, x: str, trace: Trace) -> tuple[A.Expr, tuple[str, ...]] | None:
    """Las que conviene dar por la tabla aunque el motor sepa hacerlas."""
    k, g = _constante(f, x)
    if (r := _exponencial_por_onda(g, x)) is not None:
        trace.metodo("primitiva.tabla", "Es de la tabla: una exponencial por un seno o un coseno", why="integrando por partes dos veces vuelve a salir la misma integral, y se despeja")
    elif (r := _campana(g, x)) is not None:
        trace.metodo("primitiva.tabla", "Es de la tabla: la campana de Gauss, con la función erf", why="no tiene primitiva con las funciones corrientes; erf se define como esa integral")
    else:
        return None
    F = _por(k, r[0])
    trace.regla("primitiva.tabla.resultado", f"∫ {mvexpr_presentacion.pretty(f)} d{x} = {mvexpr_presentacion.pretty(F)}")
    return F, tuple(r[1])


def primitiva(f: A.Expr, x: str, trace: Trace) -> tuple[A.Expr, tuple[str, ...]] | None:
    """(primitiva, condiciones) si f es una de la tabla; si no, None."""
    if not mvexpr_walk.variables(f) - {x}:
        return None
    k, g = _constante(f, x)
    r = None
    if isinstance(g, A.Div) and g.left == _1:
        r = _cuadratica(g.right.radicand, x, "inversa_raiz") if isinstance(g.right, A.Root) and g.right.degree == 2 else _cuadratica(g.right, x, "inversa")
    elif isinstance(g, A.Root) and g.degree == 2:
        r = _cuadratica(g.radicand, x, "raiz")
    else:
        r = _potencia(g, x)
    if r is None:
        return None
    F = _por(k, r[0])
    trace.metodo("primitiva.tabla", "Es de la tabla, con letras en vez de números", why="se compara con las formas xⁿ, 1/(x² ± a²), 1/√(x² ± a²), 1/√(a² − x²) y √(x² ± a²)")
    trace.regla("primitiva.tabla.resultado", f"∫ {mvexpr_presentacion.pretty(f)} d{x} = {mvexpr_presentacion.pretty(F)}")
    return F, tuple(dict.fromkeys(r[1]))


__all__ = ["directa", "divisores", "primitiva"]
