# SPDX-License-Identifier: MIT
"""Fracciones con varias letras, en una sola y sin factores comunes: 1/(1/R₁ + 1/R₂) = R₁·R₂/(R₁ + R₂), (a/b)/(c/d) = a·d/(b·c).

También potencias de la misma base (aᵐ·aⁿ) y restas de logaritmos que se acortan (ln(ab) − ln b).
"""

from __future__ import annotations

from fractions import Fraction

from academic_core.domain.circuits.mathlab import expresiones_ast as A
from academic_core.domain.circuits.mathlab import factorizacion_enteros as FE
from academic_core.domain.circuits.mathlab import mvexpr_presentacion, mvexpr_valor_exacto, mvexpr_walk
from academic_core.domain.circuits.mathlab import polinomios_multivariables as P
from academic_core.errors import AcademicCoreError, UnsupportedError

_UNO: P.Polynomial = {(): Fraction(1)}
Factores = list[tuple[A.Expr, int]]


class _NoEs(Exception):
    pass


_RAROS = (AcademicCoreError, ArithmeticError, ValueError, TypeError)


def _lee(e: A.Expr, abajo: list[P.Polynomial]) -> tuple[P.Polynomial, P.Polynomial]:
    """(numerador, denominador); en ``abajo`` queda todo lo que no puede ser 0."""
    if isinstance(e, A.Num):
        return P.const(e.value), _UNO
    if isinstance(e, A.Sym):
        return P.variable(e.name), _UNO
    if isinstance(e, A.Neg):
        n, d = _lee(e.arg, abajo)
        return P.scale(n, -1), d
    if isinstance(e, (A.Add, A.Sub)):
        (a, b), (c, d) = _lee(e.left, abajo), _lee(e.right, abajo)
        s = 1 if isinstance(e, A.Add) else -1
        return (P.add(a, c, s), b) if b == d else (P.add(P.mul(a, d), P.mul(c, b), s), P.mul(b, d))
    if isinstance(e, A.Mul):
        (a, b), (c, d) = _lee(e.left, abajo), _lee(e.right, abajo)
        return P.mul(a, c), P.mul(b, d)
    if isinstance(e, A.Div):
        (a, b), (c, d) = _lee(e.left, abajo), _lee(e.right, abajo)
        if P.is_zero(c):
            raise _NoEs
        abajo.append(c)
        return P.mul(a, d), P.mul(b, c)
    if isinstance(e, A.Pow) and isinstance(k := mvexpr_valor_exacto.exact_value(e.exponent), Fraction | int) and Fraction(k).denominator == 1 and 0 < abs(k) <= 8:
        n, d = _lee(e.base, abajo)
        if k < 0:
            if P.is_zero(n):
                raise _NoEs
            abajo.append(n)
            n, d = d, n
        a, b = _UNO, _UNO
        for _ in range(abs(int(k))):
            a, b = P.mul(a, n), P.mul(b, d)
        return a, b
    raise _NoEs


def _divisiones(e: A.Expr) -> int:
    return sum(isinstance(n, A.Div) and bool(mvexpr_walk.variables(n.right)) for n in mvexpr_walk._walk(e))


def _parte(p: P.Polynomial, letras: list[str]) -> tuple[Fraction, dict[A.Expr, int]]:
    if set(p) == {()}:
        return p[()], {}
    k, limpio = FE.en_enteros({tuple(P.mono_exp(m, v) for v in letras): c for m, c in p.items()})
    return k, {P.ordenado({tuple((v, e) for v, e in zip(letras, m) if e): Fraction(c) for m, c in g.items()}): veces for g, veces in FE.varias(limpio)}


def _producto(k: Fraction, fs: dict[A.Expr, int]) -> A.Expr:
    fs = dict(sorted(fs.items(), key=lambda f: (not isinstance(f[0], A.Sym), mvexpr_presentacion.text(f[0]))))
    out: A.Expr | None = None if abs(k) == 1 and fs else A.Num(abs(k))
    for f, veces in fs.items():
        t = f if veces == 1 else A.Pow(f, A.Num(Fraction(veces)))
        out = t if out is None else A.Mul(out, t)
    return A.Neg(out) if k < 0 else out


def una_sola(e: A.Expr) -> tuple[A.Expr, list[str]] | None:
    """La expresión en una fracción sin factores comunes, y qué no podía ser 0 y ya no se ve; None si no es una cuenta de fracciones con varias letras."""
    if len(mvexpr_walk.variables(e)) < 2 or _divisiones(e) < 2:
        return None
    try:
        return _acorta(e)
    except _NoEs:
        return None


def comunes(e: A.Expr) -> tuple[A.Expr, A.Expr, list[A.Expr]] | None:
    """De un cociente de polinomios, sus dos partes en factores y los factores que se van; None si no hay ninguno.

    (x² − 4)/(x² − 4x + 4): (x − 2)·(x + 2), (x − 2)² y [x − 2].
    """
    letras = sorted(mvexpr_walk.variables(e))
    if not letras or not isinstance(e, A.Div | A.Neg):
        return None
    try:
        n, d = _lee(e, [])
        if P.is_zero(n) or P.is_zero(d):
            return None
        (kn, fn), (kd, fd) = _parte(n, letras), _parte(d, letras)
    except (_NoEs, UnsupportedError):
        return None
    juntos = [f if (k := min(fn[f], fd[f])) == 1 else A.Pow(f, A.Num(Fraction(k))) for f in fn if f in fd]
    return (_producto(kn, fn), _producto(kd, fd), juntos) if juntos else None


def fracciones_abajo(e: A.Expr) -> bool:
    """¿Hay fracciones dentro de un denominador, como en 1/(x/2 + 1/2)?"""
    return any(isinstance(n, A.Div) and any(isinstance(m, A.Num) and Fraction(m.value).denominator > 1 for m in mvexpr_walk._walk(n.right)) for n in mvexpr_walk._walk(e))


def ordenado(e: A.Expr) -> A.Expr | None:
    """Un polinomio de mayor a menor grado; None si no lo es o si no es solo cuestión de orden."""
    try:
        p = P.as_poly(e)
    except _RAROS:
        return None
    if P.atoms_of(p) or len(mvexpr_presentacion.text(s := P.ordenado(p))) != len(mvexpr_presentacion.text(e)):
        return None
    return s


def _exp_arg(e: A.Expr) -> tuple[int, A.Expr] | None:
    """Si ``e`` es ``exp(k·u)`` o ``e^(k·u)`` con entero k ≠ 0 (|k| ≤ 8), devuelve ``(k, u)``."""
    arg: A.Expr | None = None
    if isinstance(e, A.Call) and e.name == "exp" and len(e.args) == 1:
        arg = e.args[0]
    elif isinstance(e, A.Pow) and isinstance(e.base, A.Sym) and e.base.name == "e":
        arg = e.exponent
    if arg is None:
        return None
    if isinstance(arg, A.Mul) and isinstance(arg.left, A.Num) and Fraction(arg.left.value).denominator == 1:
        k = int(arg.left.value)
        if 0 < abs(k) <= 8:
            return k, arg.right
    if isinstance(arg, A.Neg):
        return -1, arg.arg
    return 1, arg


def simplifica_exp_racional(e: A.Expr) -> tuple[A.Expr, list[str]] | None:
    """Simplifica cocientes racionales en ``e^(k·u)`` sustituyendo ``u_exp = e^u``.

    Ejemplo: ``(e^(2x) − 1)/(e^x − 1)`` → ``e^x + 1`` (con restricción ``e^x − 1 ≠ 0``).
    """
    base_arg: list[A.Expr] = []
    marca = "__u_exp__"

    def sub(node: A.Expr) -> A.Expr:
        hit = _exp_arg(node)
        if hit is not None:
            k, u = hit
            if not base_arg:
                base_arg.append(u)
            elif u != base_arg[0]:
                raise _NoEs
            u_sym = A.Sym(marca)
            if k == 1:
                return u_sym
            if k > 0:
                return A.Pow(u_sym, A.Num(Fraction(k)))
            return A.Div(A.Num(Fraction(1)), u_sym if k == -1 else A.Pow(u_sym, A.Num(Fraction(-k))))
        if isinstance(node, A.Num):
            return node
        if isinstance(node, A.Neg):
            return A.Neg(sub(node.arg))
        if isinstance(node, A.Add):
            return A.Add(sub(node.left), sub(node.right))
        if isinstance(node, A.Sub):
            return A.Sub(sub(node.left), sub(node.right))
        if isinstance(node, A.Mul):
            return A.Mul(sub(node.left), sub(node.right))
        if isinstance(node, A.Div):
            return A.Div(sub(node.left), sub(node.right))
        if isinstance(node, A.Pow):
            return A.Pow(sub(node.base), node.exponent)
        raise _NoEs

    def desub(node: A.Expr, u: A.Expr) -> A.Expr:
        if isinstance(node, A.Sym) and node.name == marca:
            return A.Call("exp", (u,))
        if isinstance(node, A.Neg):
            return A.Neg(desub(node.arg, u))
        if isinstance(node, A.Add):
            return A.Add(desub(node.left, u), desub(node.right, u))
        if isinstance(node, A.Sub):
            return A.Sub(desub(node.left, u), desub(node.right, u))
        if isinstance(node, A.Mul):
            return A.Mul(desub(node.left, u), desub(node.right, u))
        if isinstance(node, A.Div):
            return A.Div(desub(node.left, u), desub(node.right, u))
        if isinstance(node, A.Pow):
            return A.Pow(desub(node.base, u), desub(node.exponent, u))
        return node

    try:
        sust = sub(e)
        if not base_arg:
            return None
        res, notas = _acorta(sust)
    except (_NoEs, UnsupportedError):
        return None
    u = base_arg[0]
    vuelto = desub(res, u)
    etiq = mvexpr_presentacion.pretty(A.Call("exp", (u,)))
    return vuelto, [n.replace(marca, etiq) for n in notas]


def en_una(e: A.Expr) -> A.Expr | None:
    """Una sola fracción sin factores comunes, con una letra o con varias; None si no es una cuenta de fracciones de polinomios."""
    try:
        return _acorta(e)[0]
    except (_NoEs, UnsupportedError):
        res = simplifica_exp_racional(e)
        return None if res is None else res[0]


def _acorta(e: A.Expr) -> tuple[A.Expr, list[str]]:
    letras = sorted(mvexpr_walk.variables(e))
    abajo: list[P.Polynomial] = []
    n, d = _lee(e, abajo)
    if P.is_zero(n):
        return A.Num(Fraction(0)), []
    try:
        (kn, fn), (kd, fd) = _parte(n, letras), _parte(d, letras)
    except UnsupportedError:                                # demasiadas letras para partirla: se deja como está
        raise _NoEs from None
    for f in set(fn) & set(fd):
        k = min(fn[f], fd[f])
        for x in (fn, fd):
            x[f] -= k
            if not x[f]:
                del x[f]
    q = kn / kd
    arriba, bajo = _producto(Fraction(q.numerator), fn), _producto(Fraction(q.denominator), fd)
    if len(fn) > 1:                                         # el numerador, desarrollado si queda más corto
        r = _UNO
        for f, veces in fn.items():
            for _ in range(veces):
                r = P.mul(r, P.as_poly(f))
        suelto = P.ordenado(P.scale(r, q.numerator))
        arriba = suelto if len(mvexpr_presentacion.text(suelto)) + 2 < len(mvexpr_presentacion.text(arriba)) else arriba
    if isinstance(arriba, A.Neg) and isinstance(arriba.arg, A.Add | A.Sub):        # −(a − 1) es 1 − a
        r = P.scale(P.as_poly(arriba.arg), -1)
        arriba = min((P.ordenado(r, ascendente=True), P.ordenado(r), arriba), key=lambda t: mvexpr_presentacion.text(t).startswith("-"))
    fuera = {f for p in abajo for f in _parte(p, letras)[1]} - set(fd)
    r = arriba if bajo == A.Num(Fraction(1)) else A.Div(arriba, bajo)
    return r, [f"Donde {mvexpr_presentacion.pretty(f)} ≠ 0" for f in sorted(fuera, key=mvexpr_presentacion.text)]


def no_cero(e: A.Expr) -> list[str]:
    """Las condiciones para que ``e`` no sea 0, factor a factor."""
    letras = sorted(mvexpr_walk.variables(e))
    if not letras:
        return []
    try:
        fs = _parte(_lee(e, [])[0], letras)[1]
    except (_NoEs, UnsupportedError):
        return [f"Si {mvexpr_presentacion.pretty(e)} ≠ 0"]
    return [_distinto(f) for f in fs]


def _distinto(f: A.Expr) -> str:
    """r − 1 ≠ 0 se dice r ≠ 1; a − b ≠ 0, a ≠ b."""
    p = P.as_poly(f)
    letra = [m for m, c in p.items() if c == 1 and len(m) == 1 and m[0][1] == 1]
    resto = {m: c for m, c in p.items() if m not in letra[:1]}
    if letra and len(resto) == 1 and (next(iter(resto)) == () or next(iter(resto.values())) < 0):
        return f"Si {letra[0][0][0]} ≠ {mvexpr_presentacion.pretty(P.ordenado(P.scale(resto, -1)))}"
    return f"Si {mvexpr_presentacion.pretty(f)} ≠ 0"


def reducida(e: A.Expr, vueltas: int = 3) -> A.Expr:
    """Lo mismo con cualquier cosa dentro: ln a, √a o eᵃ se tratan como una letra más, y (√a)² es a."""
    atomos: dict[A.Expr, str] = {}

    def tapa(n: A.Expr) -> A.Expr:
        if isinstance(n, (A.Num, A.Sym)):
            return n
        if isinstance(n, A.Neg):
            return A.Neg(tapa(n.arg))
        if isinstance(n, (A.Add, A.Sub, A.Mul, A.Div)):
            return type(n)(tapa(n.left), tapa(n.right))
        if isinstance(n, A.Pow) and isinstance(k := mvexpr_valor_exacto.exact_value(n.exponent), Fraction | int) and Fraction(k).denominator == 1 and abs(k) <= 8:
            return A.Num(Fraction(1)) if k == 0 else A.Pow(tapa(n.base), A.Num(Fraction(k)))
        return A.Sym(atomos.setdefault(n, f"zz{len(atomos)}"))

    def destapa(n: A.Expr) -> A.Expr:
        if isinstance(n, A.Sym):
            return de.get(n.name, n)
        if isinstance(n, A.Neg):
            return A.Neg(destapa(n.arg))
        if isinstance(n, (A.Add, A.Sub, A.Mul, A.Div)):
            return type(n)(destapa(n.left), destapa(n.right))
        if isinstance(n, A.Pow):
            b, k = destapa(n.base), n.exponent
            if isinstance(b, A.Root) and b.degree == 2 and isinstance(k, A.Num) and k.value >= 2:
                entero, sobra = divmod(int(k.value), 2)
                dentro = b.radicand if entero == 1 else A.Pow(b.radicand, A.Num(Fraction(entero)))
                return A.Mul(dentro, b) if sobra else dentro
            return A.Pow(b, k)
        return n
    for _ in range(vueltas):
        atomos.clear()
        tapado = tapa(e)
        de = {v: k for k, v in atomos.items()}
        try:
            nuevo = destapa(signo_arriba(_acorta(tapado)[0]))
        except _NoEs:
            return e
        if nuevo == e:
            break
        e = nuevo
    return e


def _sin_menos(e: A.Expr) -> A.Expr:
    """−4ac + b² se escribe b² − 4ac, también dentro de una raíz o de una fracción."""
    if isinstance(e, A.Neg):
        return A.Neg(_sin_menos(e.arg))
    if isinstance(e, A.Root):
        return A.Root(e.degree, _sin_menos(e.radicand))
    if isinstance(e, A.Pow):
        return A.Pow(_sin_menos(e.base), e.exponent)
    if isinstance(e, (A.Mul, A.Div)):
        return type(e)(_sin_menos(e.left), _sin_menos(e.right))
    if isinstance(e, (A.Add, A.Sub)):
        p = P.as_poly(e)
        if not P.atoms_of(p) and mvexpr_presentacion.text(e).startswith("-"):
            return min((e, P.ordenado(p, ascendente=True), P.ordenado(p)), key=lambda t: mvexpr_presentacion.text(t).startswith("-"))
        return type(e)(_sin_menos(e.left), _sin_menos(e.right))
    return e


def presentable(e: A.Expr) -> A.Expr:
    """La escritura más corta de una solución con letras, sin empezar por un menos si se puede."""
    if not mvexpr_walk.variables(e):
        return e
    corta = e if any(isinstance(n, A.Root) and mvexpr_walk.variables(n) for n in mvexpr_walk._walk(e)) else reducida(e)       # (−b ± √…)/(2a) se queda como en clase
    e = _sin_menos(corta if len(mvexpr_presentacion.text(corta)) < len(mvexpr_presentacion.text(e)) else e)
    if isinstance(e, A.Div) and isinstance(e.left, A.Neg):
        e = A.Neg(A.Div(e.left.arg, e.right))
    if isinstance(e, A.Neg) and isinstance(e.arg, A.Div) and isinstance(e.arg.right, A.Add | A.Sub | A.Mul):       # −a/(r − 1) es a/(1 − r)
        p = P.as_poly(e.arg.right)
        d = P.ordenado(P.scale(p, -1), ascendente=True)
        if not P.atoms_of(p) and not mvexpr_presentacion.text(d).startswith("-") and len(mvexpr_presentacion.text(d)) <= len(mvexpr_presentacion.text(e.arg.right)):
            return A.Div(e.arg.left, d)
        if not P.atoms_of(p) and mvexpr_presentacion.text(e.arg.right).startswith("-") and not mvexpr_presentacion.text(sube := P.ordenado(p, ascendente=True)).startswith("-"):
            return A.Neg(A.Div(e.arg.left, sube))            # −a/(−a² + 1) es −a/(1 − a²)
    return e


def signo_arriba(e: A.Expr) -> A.Expr:
    """−1/(−a + b) es 1/(a − b): el denominador empieza por un término positivo."""
    negado = isinstance(e, A.Neg)
    q = e.arg if negado else e
    if not isinstance(q, A.Div) or not mvexpr_walk.variables(q.right):
        return e
    d = P.as_poly(q.right)
    letras = sorted(P.all_vars(d))
    if P.atoms_of(d) or d[max(d, key=lambda m: (P.mono_degree(m), tuple(P.mono_exp(m, v) for v in letras)))] > 0:
        return e
    n = P.as_poly(q.left)
    if P.atoms_of(n):
        return e
    return A.Div(P.ordenado(P.scale(n, 1 if negado else -1)), P.ordenado(P.scale(d, -1)))


def _factores(e: A.Expr) -> list[A.Expr]:
    return _factores(e.left) + _factores(e.right) if isinstance(e, A.Mul) else [e]


def potencias(e: A.Expr, condiciones: list[str]) -> A.Expr:
    """aᵐ·aⁿ = aᵐ⁺ⁿ, aᵐ/aⁿ = aᵐ⁻ⁿ, (xᵃ)ᵇ = xᵃᵇ, con a > 0."""
    if isinstance(e, A.Pow) and isinstance(e.base, A.Pow) and mvexpr_walk.variables(e.exponent) | mvexpr_walk.variables(e.base.exponent):
        condiciones.append(f"Si {mvexpr_presentacion.pretty(e.base.base)} > 0")
        return A.Pow(e.base.base, P.ordenado(P.as_poly(A.Mul(e.base.exponent, e.exponent))))
    if isinstance(e, A.Div):
        arriba, abajo = _factores(e.left), _factores(e.right)
    elif isinstance(e, A.Mul):
        arriba, abajo = _factores(e), []
    else:
        return e
    juntos: dict[A.Expr, list[A.Expr]] = {}
    for fs, signo in ((arriba, 1), (abajo, -1)):
        for f in fs:
            b, k = (f.base, f.exponent) if isinstance(f, A.Pow) else (f, A.Num(Fraction(1)))
            juntos.setdefault(b, []).append(k if signo > 0 else A.Neg(k))
    if not any(len(ks) > 1 and any(mvexpr_walk.variables(k) for k in ks) for ks in juntos.values()):
        return e
    out: A.Expr | None = None
    for b, ks in juntos.items():
        total = ks[0]
        for k in ks[1:]:
            total = A.Add(total, k)
        p = P.as_poly(total)
        if P.is_zero(p):
            continue
        if any(mvexpr_walk.variables(k) for k in ks) and not isinstance(b, (A.Num, A.Const)):
            condiciones.append(f"Si {mvexpr_presentacion.pretty(b)} > 0")
        t = b if p == _UNO else A.Pow(b, P.ordenado(p))
        out = t if out is None else A.Mul(out, t)
    return out if out is not None else A.Num(Fraction(1))


def logaritmos(e: A.Expr, condiciones: list[str]) -> A.Expr:
    """ln(ab) − ln b = ln a, y ln(ab) − ln a − ln b = 0: solo si el cociente se acorta."""
    dentro: list[tuple[A.Expr, int]] = []

    def recorre(n: A.Expr, s: int) -> bool:
        if isinstance(n, (A.Add, A.Sub)):
            return recorre(n.left, s) and recorre(n.right, s if isinstance(n, A.Add) else -s)
        if isinstance(n, A.Neg):
            return recorre(n.arg, -s)
        if isinstance(n, A.Call) and n.name == "ln":
            dentro.append((n.args[0], s))
            return True
        return False
    if not recorre(e, 1) or {s for _u, s in dentro} != {1, -1}:
        return e
    arriba = abajo = None
    for u, s in dentro:
        if s > 0:
            arriba = u if arriba is None else A.Mul(arriba, u)
        else:
            abajo = u if abajo is None else A.Mul(abajo, u)
    letras = sorted(mvexpr_walk.variables(e))
    try:
        (n, d), (n2, d2) = _lee(arriba, []), _lee(abajo, [])
    except _NoEs:
        return e
    (kn, fn), (kd, fd) = _parte(P.mul(n, d2), letras), _parte(P.mul(d, n2), letras)
    if not set(fn) & set(fd):
        return e
    for f in set(fn) & set(fd):
        k = min(fn[f], fd[f])
        fn[f] -= k
        fd[f] -= k
    q = kn / kd
    a, b = _producto(Fraction(q.numerator), {f: k for f, k in fn.items() if k}), _producto(Fraction(q.denominator), {f: k for f, k in fd.items() if k})
    condiciones += [f"Si {mvexpr_presentacion.pretty(u)} > 0" for u, _s in dentro]
    r = a if b == A.Num(Fraction(1)) else A.Div(a, b)
    return A.Num(Fraction(0)) if r == A.Num(Fraction(1)) else A.Call("ln", (r,))


__all__ = ["logaritmos", "no_cero", "potencias", "presentable", "reducida", "signo_arriba", "una_sola"]
