# SPDX-License-Identifier: MIT
"""Las primitivas de tabla con letras en vez de números: ∫xⁿ dx, ∫dx/(x² + a²), ∫dx/√(a² − x²)… con la condición que pide cada una."""

from __future__ import annotations

from fractions import Fraction
from math import gcd, isqrt, lcm

from academic_core.domain.circuits.mathlab import expresiones_ast as A
from academic_core.domain.circuits.mathlab import limite_con_letras, mvexpr_presentacion, mvexpr_walk, racionales_con_letras
from academic_core.domain.circuits.mathlab import polinomios_multivariables as P
from academic_core.domain.circuits.mathlab.desigualdad_con_letras import _cambia
from academic_core.domain.circuits.mathlab.fracciones_con_letras import _lee, _NoEs, _parte, reducida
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


def _dos_ondas(f: A.Expr, x: str) -> tuple[A.Expr, list[str]] | None:
    """∫sen(ax)·cos(bx): el producto se pasa a suma, y cada sumando es inmediato."""
    if not isinstance(f, A.Mul) or not all(isinstance(h, A.Call) and h.name in ("sin", "cos") for h in (f.left, f.right)):
        return None
    f = _cambia(f, A.Const("pi"), A.Sym("pi__"))            # π cuenta como una letra más
    uno, otro = (f.right, f.left) if (f.left.name, f.right.name) == ("cos", "sin") else (f.left, f.right)
    fr = [limite_con_letras._fraccion(h.args[0]) for h in (uno, otro)]
    try:
        d1, d2 = (P.as_poly(d) for _n, d in fr)
        ps = [_coeficientes(P.to_expr(P.mul(P.as_poly(n), d)), x) for (n, _d), d in zip(fr, ({(): Fraction(1)}, {(): Fraction(1)}) if d1 == d2 else (d2, d1), strict=True)]
        bajo = d1 if d1 == d2 else P.mul(d1, d2)
    except AcademicCoreError:
        return None
    if P.atoms_of(bajo) or x in P.all_vars(bajo):
        return None
    if any(not c or 1 not in c or not set(c) <= {0, 1} for c in ps) or not set().union(*(P.all_vars(c[1]) for c in ps)):
        return None
    u, v = (P.as_poly(P.to_expr(P.add(c.get(0, {}), P.mul(c[1], P.as_poly(A.Sym(x))), 1))) for c in ps)
    con_sen = (uno.name, otro.name) == ("sin", "cos")
    partes, donde = [], []
    for w, signo in ((P.add(u, v, 1), 1), (P.add(u, v, -1), -1)):
        k = P.add(ps[0][1], ps[1][1], signo)
        vale = Fraction(-1 if uno.name == "sin" and not con_sen and signo > 0 else 1, 2)
        if not k and not w:
            return None                                     # sen(ax)·cos(ax): el motor ya la da mejor
        if mvexpr_presentacion.text(P.ordenado(k or w)).startswith("-"):
            w, k, vale = P.scale(w, -1), P.scale(k, -1), -vale if con_sen else vale
        dentro = P.ordenado(w) if set(bajo) == {()} and bajo[()] == 1 else A.Div(P.ordenado(w), P.ordenado(bajo))
        if not k:                                           # sen(wt)·sen(wt + p): queda cos(p), que no lleva la variable
            partes.append(_cociente(vale, {(): Fraction(1)}, {(): Fraction(1)}, A.Sym(x), A.Call("sin" if con_sen else "cos", (dentro,))))
            continue
        partes.append(_cociente(-vale if con_sen else vale, bajo, k, A.Call("cos" if con_sen else "sin", (dentro,))))
        if P.all_vars(k):
            donde.append(P.ordenado(_sin_numero({tuple(t for t in m if t[0] != 'pi__'): c for m, c in k.items()})[1]))
    partes.sort(key=lambda t: isinstance(t, A.Neg))
    F, G = partes
    F = _cambia(A.Sub(F, G.arg) if isinstance(G, A.Neg) else A.Add(F, G), A.Sym("pi__"), A.Const("pi"))
    return F, [f"Si {mvexpr_presentacion.pretty(d)} ≠ 0" for d in donde]


def _sin_numero(p: P.Polynomial) -> tuple[Fraction, P.Polynomial]:
    """6·a + 4·b = 2·(3·a + 2·b)."""
    c = Fraction(gcd(*(k.numerator for k in p.values())), lcm(*(k.denominator for k in p.values())))
    return c, P.scale(p, 1 / c)


def _cociente(q: Fraction, arriba: P.Polynomial, abajo: P.Polynomial, *fs: A.Expr, bajo: A.Expr = _1) -> A.Expr:
    """q·arriba·fs/(abajo·bajo), con un solo número arriba y otro abajo."""
    (c1, u), (c2, v) = _sin_numero(arriba), _sin_numero(abajo)
    q = q * c1 / c2
    num = _por(A.Num(Fraction(abs(q.numerator))), P.ordenado(u), *fs)
    e = _entre(num, _por(A.Num(Fraction(q.denominator)), P.ordenado(v), bajo))
    return A.Neg(e) if q < 0 else e


def _campana_por_potencia(f: A.Expr, x: str) -> tuple[A.Expr, list[str]] | None:
    """∫x²·e^(−a·x²) y las siguientes potencias pares: por partes se baja de dos en dos hasta la campana."""
    if not isinstance(f, A.Mul):
        return None
    pot, camp = (f.left, f.right) if isinstance(f.left, A.Pow) and f.left.base == A.Sym(x) else (f.right, f.left)
    if not (isinstance(pot, A.Pow) and pot.base == A.Sym(x) and isinstance(pot.exponent, A.Num)):
        return None
    n = pot.exponent.value
    if n.denominator != 1 or n % 2 or not 2 <= n <= 10 or (base := _campana(camp, x)) is None:
        return None
    u = camp.exponent if isinstance(camp, A.Pow) else camp.args[0]
    arriba, abajo = limite_con_letras._fraccion(_constante(u, x)[0])
    a, b = P.ordenado(P.scale(P.as_poly(arriba), -1)), abajo                # e^(−(a/b)·x²)
    raiz, abajo_ = base[0].left, base[0].right              # √π·…·erf(…) y 2·√a…
    q, pa, pb, resto = Fraction(1), {(): Fraction(1)}, {(): Fraction(1)}, None
    for m in range(int(n), 0, -2):                          # Iₘ = −(b/2a)·x^(m−1)·e + (m−1)·(b/2a)·Iₘ₋₂
        q, pa, pb = q / 2, P.mul(pa, P.as_poly(a)), P.mul(pb, P.as_poly(b))
        t = _cociente(q, pb, pa, A.Sym(x) if m == 2 else A.Pow(A.Sym(x), A.Num(Fraction(m - 1))), camp)
        resto = t if resto is None else A.Add(resto, t)
        q *= m - 1
    dos = isinstance(abajo_, A.Mul) and abajo_.left == _2
    return A.Sub(_cociente(q / 2 if dos else q, pb, pa, raiz, bajo=abajo_.right if dos else abajo_), resto), base[1]


def _cuadrado_a_tres_medios(f: A.Expr, x: str) -> tuple[A.Expr, list[str]] | None:
    """∫dx/(q·x² + p)^(3/2) = x/(p·√(q·x² + p)): el campo de un hilo o de un disco."""
    if not (isinstance(f, A.Div) and f.left == _1):
        return None
    d, raiz = f.right, None
    if isinstance(d, A.Pow) and d.exponent == A.Num(Fraction(3, 2)):
        raiz = d.base
    elif isinstance(d, A.Pow) and d.exponent == A.Num(Fraction(3)) and isinstance(d.base, A.Root) and d.base.degree == 2:
        raiz = d.base.radicand
    elif isinstance(d, A.Root) and d.degree == 2 and isinstance(d.radicand, A.Pow) and d.radicand.exponent == A.Num(Fraction(3)):
        raiz = d.radicand.base
    elif isinstance(d, A.Mul):                              # así llega (x² + a²)^(3/2)
        for q, r in ((d.left, d.right), (d.right, d.left)):
            if isinstance(r, A.Root) and r.degree == 2 and P.as_poly(r.radicand) == P.as_poly(q):
                raiz = q
    while isinstance(raiz, A.Pow) and raiz.exponent == _1:
        raiz = raiz.base
    c = _coeficientes(raiz, x) if raiz is not None else None
    if c is None or set(c) != {0, 2} or not (P.all_vars(c[0]) | P.all_vars(c[2])):
        return None
    p = P.ordenado(c[0])
    return A.Div(A.Sym(x), _por(p, A.Root(2, raiz))), [f"Si {mvexpr_presentacion.pretty(e)} ≠ 0" for e in ([p.base] if isinstance(p, A.Pow) else [p]) if mvexpr_walk.variables(e)]


def _racional(f: A.Expr, x: str) -> tuple[A.Expr, list[str]] | None:
    """N/((x + a)·(x + b)…), con todos los factores de grado 1 y distintos: fracciones simples y un logaritmo por cada una."""
    letras = sorted(mvexpr_walk.variables(f))
    try:
        n, d = _lee(f, [])
        if not n:
            return None
        (kn, arriba), (kd, abajo) = _parte(n, letras), _parte(d, letras)
    except (_NoEs, AcademicCoreError):
        return None
    comun = {q: min(v, abajo.get(q, 0)) for q, v in arriba.items()}
    arriba = {q: v - comun[q] for q, v in arriba.items()}
    abajo = {q: v - comun.get(q, 0) for q, v in abajo.items()}
    rectas = [q for q, v in abajo.items() if v and x in mvexpr_walk.variables(q)]
    grado = sum(P.degree_in(P.as_poly(q), x) * v for q, v in arriba.items())
    if len(rectas) < 2 or grado >= len(rectas) or any(abajo[q] != 1 or P.degree_in(P.as_poly(q), x) != 1 for q in rectas):
        return None
    sin_x = _por(A.Num(kn / kd), *(A.Pow(q, A.Num(Fraction(v))) for q, v in arriba.items() if v))
    for q, v in abajo.items():
        if v and q not in rectas:
            sin_x = A.Div(sin_x, A.Pow(q, A.Num(Fraction(v))))
    partes, donde = [], []
    for q in rectas:
        c = _coeficientes(q, x)
        a = P.ordenado(c[1])
        r = reducida(A.Neg(A.Div(P.ordenado(c[0]), a))) if c.get(0) else A.Num(Fraction(0))
        coef = A.Div(mvexpr_walk.substitute(sin_x, x, r), a)
        for otra in rectas:
            if otra != q:
                en_r = mvexpr_walk.substitute(otra, x, r)
                coef = A.Div(coef, en_r)
                if mvexpr_walk.variables(p := reducida(en_r)):
                    donde += [f"Si {mvexpr_presentacion.pretty(h)} ≠ 0" for h in _parte(_lee(p, [])[0], sorted(mvexpr_walk.variables(p)))[1]]
        coef = reducida(coef)
        if not (isinstance(coef, A.Num) and coef.value == 0):
            partes.append((coef, q))
    if len(partes) == 2 and reducida(A.Add(partes[0][0], partes[1][0])) == A.Num(Fraction(0)):                 # c·ln|u| − c·ln|v| = c·ln|u/v|
        partes.sort(key=lambda t: mvexpr_presentacion.text(t[0]).startswith("-"))
        (k, u), (_k, v) = partes
        partes = [(k, A.Div(u, v))]
    out = None
    for k, u in partes:
        ln = A.Call("ln", (A.Call("abs", (u,)),))
        menos = isinstance(k, A.Neg) or isinstance(k, A.Num) and k.value < 0 or isinstance(k, A.Div) and isinstance(k.left, A.Num) and k.left.value < 0
        if menos:
            k = k.arg if isinstance(k, A.Neg) else A.Num(-k.value) if isinstance(k, A.Num) else A.Div(A.Num(-k.left.value), k.right)
        t = A.Div(_por(k.left, ln), k.right) if isinstance(k, A.Div) else _por(k, ln)
        out = (A.Neg(t) if menos else t) if out is None else A.Sub(out, t) if menos else A.Add(out, t)
    donde += [f"Si {mvexpr_presentacion.pretty(q)} ≠ 0" for q, v in abajo.items() if v and q not in rectas]
    return out, list(dict.fromkeys(donde))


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
    from academic_core.domain.circuits.mathlab import primitivas_exponencial_por_polinomio as E

    if (r := E.primitiva(f, x)) is not None:
        trace.metodo("primitiva.tabla", "La primitiva tiene la misma forma: se deriva y se igualan los coeficientes", why="al derivar un polinomio por e^(αx), por cos(βx) o por sen(βx) sale otra función del mismo tipo; es como integrar por partes tantas veces como el grado del polinomio")
        trace.regla("primitiva.tabla.resultado", f"∫ {mvexpr_presentacion.pretty(f)} d{x} = {mvexpr_presentacion.pretty(r[0])}")
        return r
    k, g = _constante(f, x)
    if (r := _exponencial_por_onda(g, x)) is not None:
        trace.metodo("primitiva.tabla", "Es de la tabla: una exponencial por un seno o un coseno", why="integrando por partes dos veces vuelve a salir la misma integral, y se despeja")
    elif (r := _campana(g, x)) is not None:
        trace.metodo("primitiva.tabla", "Es de la tabla: la campana de Gauss, con la función erf", why="no tiene primitiva con las funciones corrientes; erf se define como esa integral")
    elif (r := _dos_ondas(g, x)) is not None:
        trace.metodo("primitiva.tabla", "Se pasa el producto a suma: sen u·cos v = (sen(u + v) + sen(u − v))/2, y las parecidas", why="cada seno o coseno suelto se integra directamente")
    elif (r := _campana_por_potencia(g, x)) is not None:
        trace.metodo("primitiva.tabla", "Por partes, bajando la potencia de dos en dos hasta la campana de Gauss", why="x·e^(−a·x²) sí tiene primitiva, −e^(−a·x²)/(2a), y con ella se baja la potencia")
    elif (r := _cuadrado_a_tres_medios(g, x)) is not None:
        trace.metodo("primitiva.tabla", "Es de la tabla: con x = a·tan t queda ∫cos t dt", why="1 + tan²t = 1/cos²t quita la raíz")
    else:
        return None
    F = _por(k, r[0])
    trace.regla("primitiva.tabla.resultado", f"∫ {mvexpr_presentacion.pretty(f)} d{x} = {mvexpr_presentacion.pretty(F)}")
    return F, tuple(dict.fromkeys(r[1]))


def primitiva(f: A.Expr, x: str, trace: Trace) -> tuple[A.Expr, tuple[str, ...]] | None:
    """(primitiva, condiciones) si f es una de la tabla; si no, None."""
    if not mvexpr_walk.variables(f) - {x}:
        return None
    from academic_core.domain.circuits.mathlab import exponentes_con_letras

    if exponentes_con_letras.hay(f):                        # x·x^a = x^(a + 1), y ya es de la tabla
        f = exponentes_con_letras.junta(f, quebrado=False)
    k, g = _constante(f, x)
    r = None
    if isinstance(g, A.Div) and g.left == _1:
        r = _cuadratica(g.right.radicand, x, "inversa_raiz") if isinstance(g.right, A.Root) and g.right.degree == 2 else _cuadratica(g.right, x, "inversa")
    elif isinstance(g, A.Root) and g.degree == 2:
        r = _cuadratica(g.radicand, x, "raiz")
    else:
        r = _potencia(g, x)
    if r is None and (r := _racional(f, x) or racionales_con_letras.integra(f, x)) is not None:
        trace.metodo("primitiva.simples", "Se parte en fracciones simples, con las letras como números fijos", why="las de c/(x + a) dan logaritmos, las de grado 2 dan además un arco tangente, y las repetidas, una fracción")
        trace.regla("primitiva.tabla.resultado", f"∫ {mvexpr_presentacion.pretty(f)} d{x} = {mvexpr_presentacion.pretty(r[0])}")
        return r[0], tuple(r[1])
    if r is None:
        return None
    F = _por(k, r[0])
    trace.metodo("primitiva.tabla", "Es de la tabla, con letras en vez de números", why="se compara con las formas xⁿ, 1/(x² ± a²), 1/√(x² ± a²), 1/√(a² − x²) y √(x² ± a²)")
    trace.regla("primitiva.tabla.resultado", f"∫ {mvexpr_presentacion.pretty(f)} d{x} = {mvexpr_presentacion.pretty(F)}")
    return F, tuple(dict.fromkeys(r[1]))


__all__ = ["directa", "divisores", "primitiva"]
