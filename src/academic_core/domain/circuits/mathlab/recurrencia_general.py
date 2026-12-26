# SPDX-License-Identifier: MIT
"""aₙ = c₁·aₙ₋₁ + … + c_k·aₙ₋ₖ + (constante): la fórmula de aₙ, con las raíces de la ecuación característica si son fracciones, van con una raíz cuadrada (Fibonacci) o son complejas de un factor de grado dos, y los primeros términos."""

from __future__ import annotations

from fractions import Fraction

from academic_core.domain.circuits.mathlab import expresiones_ast as A
from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales, mvexpr_presentacion, valores_exactos
from academic_core.domain.circuits.mathlab import numeros_con_raices as NR
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import UnsupportedError, ValidationError


def _q(v: object) -> Fraction:
    try:
        return Fraction(str(v).strip().replace(",", "."))
    except (ValueError, ZeroDivisionError):
        raise ValidationError(f"BAD_INPUT: «{v}» no es un número") from None


def primeros(c: list[Fraction], k: Fraction, inicio: list[Fraction], cuantos: int) -> list[Fraction]:
    a = list(inicio)
    while len(a) < cuantos:
        a.append(sum((x * a[-1 - i] for i, x in enumerate(c)), Fraction(0)) + k)
    return a[:cuantos]


def _resuelve(M: list[list[NR.Numero]], b: list[NR.Numero]) -> list[NR.Numero]:
    """Gauss con números con raíces."""
    n = len(M)
    F = [[*f, y] for f, y in zip(M, b, strict=True)]
    for j in range(n):
        p = next(i for i in range(j, n) if F[i][j])
        F[j], F[p] = F[p], F[j]
        inv = NR.inverso(F[j][j])
        F[j] = [NR.por(x, inv) for x in F[j]]
        for i in range(n):
            if i != j and F[i][j]:
                k = F[i][j]
                F[i] = [NR.mas(x, NR.por(k, y), -1) for x, y in zip(F[i], F[j], strict=True)]
    return [f[-1] for f in F]


def _potencia(x: NR.Numero, n: int) -> NR.Numero:
    out: NR.Numero = {1: Fraction(1)}
    for _ in range(n):
        out = NR.por(out, x)
    return out


def formula(coefs: list[object], constante: object, inicio: list[object], desde: int, trace: Trace) -> tuple[A.Expr, list[Fraction]]:
    """(aₙ, los primeros). ``inicio`` son a_desde, a_{desde+1}…"""
    from academic_core.domain.circuits.mathlab.calculadoras_factorizar import _factores_q

    c, k, ini = [_q(x) for x in coefs], _q(constante or 0), [_q(x) for x in inicio]
    while c and not c[-1]:
        c.pop()
    if not c or len(c) > 6:
        raise ValidationError("BAD_INPUT: hacen falta entre uno y seis coeficientes, y no todos 0")
    if len(ini) < len(c):
        raise ValidationError(f"BAD_INPUT: hacen falta {len(c)} valores iniciales")
    lista = primeros(c, k, ini[: len(c)], max(12, 2 * len(c) + 8))
    if lista[: len(ini)] != ini:
        raise ValidationError("BAD_INPUT: los valores iniciales no cumplen la recurrencia")
    # rᵏ − c₁rᵏ⁻¹ − … = 0; una constante añade la raíz 1
    p = [-x for x in reversed(c)] + [Fraction(1)]
    factores = _factores_q(p)[1]
    trace.regla("recurrencia.caracteristica", "Ecuación característica: " + mvexpr_presentacion.pretty(_poli(p)) + " = 0", why="se prueba con aₙ = rⁿ")
    raices: list[tuple[NR.Numero, int]] = []
    parejas: list[tuple[Fraction, Fraction, int]] = []      # p ± i·√q, repetida m veces
    for f, m in factores:
        if len(f) == 2:
            raices.append(({1: -f[0] / f[1]}, m))
        elif len(f) == 3 and (disc := f[1] ** 2 - 4 * f[2] * f[0]) > 0 and (s := NR.leer(A.Root(2, A.Num(disc)))):
            raices += [(NR.por(NR.mas({1: -f[1]} if f[1] else {}, s, signo), {1: 1 / (2 * f[2])}), m) for signo in (1, -1)]
        elif len(f) == 3:
            parejas.append((-f[1] / (2 * f[2]), -disc / (4 * f[2] ** 2), m))
        else:
            raise UnsupportedError("UNSUPPORTED: la ecuación característica tiene un factor de grado tres o más sin raíces sencillas")
    trace.regla("recurrencia.raices", "Raíces: " + ", ".join(mvexpr_presentacion.pretty(NR.expresion(r)) + (f" (repetida {m} veces)" if m > 1 else "") for r, m in raices) + (", " if raices and parejas else "") + ", ".join(f"{p} ± i·{mvexpr_presentacion.pretty(_raiz(q))}".removeprefix("0 ") + (f" (repetidas {m} veces)" if m > 1 else "") for p, q, m in parejas),
                why="cada raíz r pone un rⁿ; si se repite, también n·rⁿ" + ("; dos complejas conjugadas ponen ρⁿ·cos(nθ) y ρⁿ·sen(nθ), con ρ su módulo y θ su ángulo" if parejas else ""))
    if k:
        uno = next((i for i, (r, _m) in enumerate(raices) if r == {1: 1}), None)
        if uno is None:
            raices.append(({1: Fraction(1)}, 1))
        else:
            raices[uno] = (raices[uno][0], raices[uno][1] + 1)
    if parejas:
        return _con_senos(raices, parejas, lista, desde, trace), lista
    base = [(r, j) for r, m in raices for j in range(m)]
    ns = range(desde, desde + len(base))

    def valor(r: NR.Numero, j: int, n: int) -> NR.Numero:
        potencia = _potencia(r, n) if n >= 0 else NR.inverso(_potencia(r, -n))
        return NR.por(potencia, {1: Fraction(n) ** j} if n or not j else {})
    coef = _resuelve([[valor(r, j, n) for r, j in base] for n in ns], [{1: x} if x else {} for x in lista[: len(base)]])
    for i, x in enumerate(lista):
        s: NR.Numero = {}
        for a, (r, j) in zip(coef, base, strict=True):
            s = NR.mas(s, NR.por(a, valor(r, j, desde + i)))
        if s != ({1: x} if x else {}):
            raise ValidationError("DISCREPANT: la fórmula no da los primeros términos")
    total: A.Expr | None = None
    for a, (r, j) in sorted(zip(coef, base, strict=True), key=lambda t: (-abs(NR.valor(t[1][0])), -t[1][1])):
        if not a:
            continue
        menos = NR.valor(a) < 0
        t = _termino({q: -v for q, v in a.items()} if menos else a, r, j)
        total = (A.Neg(t) if menos else t) if total is None else A.Sub(total, t) if menos else A.Add(total, t)
    e = total if total is not None else A.Num(Fraction(0))
    for i in (3, 7):
        v = mvexpr_evaluacion_especiales.valor_real(e, {"n": desde + i})
        if v is None or abs(v - float(lista[i])) > 1e-7 * max(1.0, abs(float(lista[i]))):
            raise ValidationError("DISCREPANT: lo escrito no da los primeros términos")
    return e, lista


def _raiz(q: Fraction) -> A.Expr:
    return valores_exactos.exactos(A.Root(2, A.Num(q)))


def _angulo(p: Fraction, q: Fraction) -> A.Expr:
    """El ángulo de p + i·√q, con q > 0: exacto si es de los conocidos."""
    pi = lambda a, b: A.Div(A.Const("pi") if a == 1 else A.Mul(A.Num(Fraction(a)), A.Const("pi")), A.Num(Fraction(b)))  # noqa: E731
    for cuadrado, a, b in ((Fraction(0), 1, 2), (Fraction(1, 4), 1, 3), (Fraction(1, 2), 1, 4), (Fraction(3, 4), 1, 6)):
        if p * p == cuadrado * (p * p + q):
            return pi(a, b) if p >= 0 else pi(b - a, b)
    return A.Call("acos", (NR.expresion(NR.por({1: p}, NR.inverso(NR.leer(A.Root(2, A.Num(p * p + q)))))),))


def _con_senos(raices, parejas, lista: list[Fraction], desde: int, trace: Trace) -> A.Expr:
    """Con raíces complejas p ± i√q: rⁿ = U + i·√q·V, con U y V fracciones, así que los coeficientes salen exactos."""
    n = A.Sym("n")
    if any(set(r) - {1} for r, _m in raices):
        raise UnsupportedError("UNSUPPORTED: hay raíces complejas junto a otras con raíz cuadrada: sin fórmula sencilla")

    def uv(p: Fraction, q: Fraction, k: int) -> tuple[Fraction, Fraction]:
        u, v = Fraction(1), Fraction(0)
        for _ in range(abs(k)):
            u, v = u * p - q * v, u + p * v
        if k < 0:                                            # 1/(U + i√q·V)
            h = u * u + q * v * v
            u, v = u / h, -v / h
        return u, v
    base = [("r", (r[1],), j) for r, m in raices for j in range(m)] + [(c, (p, q), j) for p, q, m in parejas for j in range(m) for c in "uv"]

    def valor(c: str, d: tuple, j: int, k: int) -> Fraction:
        x = d[0] ** k if c == "r" else uv(*d, k)[c == "v"]
        return x * Fraction(k) ** j
    ns = range(desde, desde + len(base))
    M = [[{1: x} if (x := valor(*b, k)) else {} for b in base] for k in ns]
    coef = [x.get(1, Fraction(0)) for x in _resuelve(M, [{1: x} if x else {} for x in lista[: len(base)]])]
    if any(sum((a * valor(*b, desde + i) for a, b in zip(coef, base, strict=True)), Fraction(0)) != x for i, x in enumerate(lista)):
        raise ValidationError("DISCREPANT: la fórmula no da los primeros términos")
    total: A.Expr | None = None

    def pon(factores: list[A.Expr | None], negativo: bool) -> None:
        nonlocal total
        t: A.Expr | None = None
        for f in factores:
            if f is not None and not (isinstance(f, A.Num) and f.value == 1):
                t = f if t is None else A.Mul(t, f)
        t = t if t is not None else A.Num(Fraction(1))
        total = (A.Neg(t) if negativo else t) if total is None else A.Sub(total, t) if negativo else A.Add(total, t)
    for a, (c, d, j) in zip(coef, base, strict=True):
        if not a:
            continue
        nj = None if not j else n if j == 1 else A.Pow(n, A.Num(Fraction(j)))
        if c == "r":
            pon([A.Num(abs(a)), nj, None if d[0] == 1 else A.Pow(A.Num(d[0]), n)], a < 0)
            continue
        p, q = d
        ro = p * p + q                                      # V = ρⁿ·sen(nθ)/√q
        delante = A.Num(abs(a)) if c == "u" else NR.expresion(NR.por({1: abs(a)}, NR.inverso(NR.leer(A.Root(2, A.Num(q))))))
        pon([delante, nj, None if ro == 1 else A.Pow(_raiz(ro), n), A.Call("cos" if c == "u" else "sin", (A.Mul(n, _angulo(p, q)),))], a < 0)
    e = total if total is not None else A.Num(Fraction(0))
    for i, x in enumerate(lista[:9]):
        v = mvexpr_evaluacion_especiales.valor_real(e, {"n": desde + i})
        if v is None or abs(v - float(x)) > 1e-7 * max(1.0, abs(float(x))):
            raise ValidationError("DISCREPANT: lo escrito no da los primeros términos")
    trace.verificacion("recurrencia.senos", "La fórmula da los primeros términos, que salen de aplicar la recurrencia")
    return e


def _poli(p: list[Fraction]) -> A.Expr:
    from academic_core.domain.circuits.mathlab.calculadoras_factorizar import _poli_expr

    return _poli_expr(p, "r")


def _termino(a: NR.Numero, r: NR.Numero, j: int) -> A.Expr:
    n = A.Sym("n")
    if not j and set(r) == {1} and set(a) == {1} and abs(r[1]) != 1:
        k = next((k for k in range(-6, 7) if r[1] ** k == a[1]), None)
        if k:                                               # 2·2ⁿ es 2ⁿ⁺¹
            return A.Pow(A.Num(r[1]), A.Add(n, A.Num(Fraction(k))) if k > 0 else A.Sub(n, A.Num(Fraction(-k))))
    partes: list[A.Expr] = []
    if a != {1: 1} or r == {1: 1} and not j:
        partes.append(NR.expresion(a))
    if j:
        partes.append(n if j == 1 else A.Pow(n, A.Num(Fraction(j))))
    if r != {1: 1}:
        partes.append(A.Pow(NR.expresion(r), n))
    out = partes[0]
    for x in partes[1:]:
        out = A.Mul(out, x)
    return out


__all__ = ["formula", "primeros"]
