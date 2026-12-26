# SPDX-License-Identifier: MIT
"""La derivada de orden n, como fórmula en n: (e^(2x))⁽ⁿ⁾ = 2ⁿ·e^(2x), (1/(1 − x))⁽ⁿ⁾ = n!/(1 − x)ⁿ⁺¹, (x·eˣ)⁽ⁿ⁾ = (x + n)·eˣ.

Sumas de exponenciales, senos, cosenos y logaritmos de a·x + b, potencias suyas, cocientes de polinomios que se partan en factores de grado uno, y un
polinomio por una exponencial, un seno o un coseno (regla de Leibniz). El resto se rechaza. La comprobación deriva de verdad varias veces y compara.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from fractions import Fraction
from math import factorial

from academic_core.domain.circuits.mathlab import derive_mv as D
from academic_core.domain.circuits.mathlab import expresiones_ast as A
from academic_core.domain.circuits.mathlab import fracciones_simples as FS
from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales, mvexpr_presentacion, mvexpr_walk
from academic_core.domain.circuits.mathlab import polinomios_multivariables as P
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import UnsupportedError, ValidationError


@dataclass
class Enesima:
    expr: A.Expr
    #: la fórmula vale para n ≥ desde
    desde: int = 0
    reglas: list[str] = field(default_factory=list)
    puntos: int = 0


def _n(q: object) -> A.Expr:
    return A.Num(Fraction(q))


def _no(e: A.Expr) -> UnsupportedError:
    return UnsupportedError(f"NO_RULE: no hay una fórmula sencilla para la derivada de orden n de {mvexpr_presentacion.pretty(e)}")


def _por(*es: A.Expr) -> A.Expr:
    """El producto, sin unos; 0 si alguno lo es."""
    numero, resto, cola = Fraction(1), [], list(es)
    while cola:
        e = cola.pop(0)
        if isinstance(e, A.Num):
            numero *= e.value
        elif isinstance(e, A.Neg):
            numero, cola = -numero, [e.arg, *cola]
        elif isinstance(e, A.Mul):
            cola = [e.left, e.right, *cola]
        else:
            resto.append(e)
    if not numero or not resto:
        return _n(numero)
    menos, numero = numero < 0, abs(numero)
    if numero != 1:
        resto.insert(0, _n(numero))
    total = resto[0]
    for e in resto[1:]:
        total = A.Mul(total, e)
    return A.Neg(total) if menos else total


def _mas(a: A.Expr | None, b: A.Expr) -> A.Expr:
    if a is None or a == _n(0):
        return b
    if b == _n(0):
        return a
    return A.Sub(a, b.arg) if isinstance(b, A.Neg) else A.Add(a, b)


def _corrido(n: A.Expr, k: int) -> A.Expr:
    return n if not k else A.Add(n, _n(k)) if k > 0 else A.Sub(n, _n(-k))


def _elevada(base: Fraction, n: A.Expr, k: int = 0) -> A.Expr:
    """base^(n + k), sin escribir 1ⁿ."""
    return _n(1) if base == 1 else A.Pow(_n(base), _corrido(n, k))


def _recta(u: A.Expr, var: str) -> tuple[Fraction, Fraction] | None:
    p = FS._lista(P.as_poly(u), var)
    return (p[1], p[0]) if p is not None and len(p) == 2 and p[1] else None


def _factores(e: A.Expr, arriba: bool = True) -> list[tuple[A.Expr, bool]]:
    if isinstance(e, A.Neg):
        return [(_n(-1), True), *_factores(e.arg, arriba)]
    if isinstance(e, A.Mul):
        return _factores(e.left, arriba) + _factores(e.right, arriba)
    if isinstance(e, A.Div):
        return _factores(e.left, arriba) + _factores(e.right, not arriba)
    return [(e, arriba)]


def _termino(e: A.Expr, var: str, n: A.Expr, out: Enesima) -> A.Expr:
    if not mvexpr_walk.depends(e, var):
        out.desde = max(out.desde, 1)
        return _n(0)
    if isinstance(e, (A.Add, A.Sub)):
        a, b = _termino(e.left, var, n, out), _termino(e.right, var, n, out)
        return _mas(a, _por(_n(-1), b) if isinstance(e, A.Sub) else b)
    if isinstance(e, A.Neg):
        return _por(_n(-1), _termino(e.arg, var, n, out))
    constante: A.Expr = _n(1)
    poli: list[Fraction] = [Fraction(1)]
    otros: list[tuple[A.Expr, bool]] = []
    for f, arriba in _factores(e):
        if not mvexpr_walk.depends(f, var):
            constante = _por(constante, f if arriba else A.Div(_n(1), f) if not isinstance(f, A.Num) else _n(1 / f.value))
        elif arriba and (p := FS._lista(P.as_poly(f), var)) is not None:
            poli = FS._por(poli, p)
        else:
            otros.append((f, arriba))
    if not otros:
        out.desde = max(out.desde, len(poli))
        out.reglas.append(f"un polinomio de grado {len(poli) - 1} se anula al derivarlo más de {len(poli) - 1} veces")
        return _n(0)
    if len(otros) == 1:
        f, arriba = otros[0]
        if (hecha := _una(f, arriba, poli, var, n, out)) is not None:
            return _por(constante, hecha)
    partida = _racional(e, var, n, out)
    if partida is None:
        raise _no(e)
    return partida


def _una(f: A.Expr, arriba: bool, poli: list[Fraction], var: str, n: A.Expr, out: Enesima) -> A.Expr | None:
    """p(x)·f(a·x + b), con f una de las conocidas."""
    if isinstance(f, A.Pow) and f.base == A.Const("e"):
        f = A.Call("exp", (f.exponent,))
    if isinstance(f, A.Pow) and isinstance(f.base, A.Num) and f.base.value > 0 and arriba:        # 2ˣ = e^(x·ln 2)
        ab = _recta(f.exponent, var)
        if ab is None or len(poli) > 1:
            return None
        out.reglas.append("(cᵃˣ)⁽ⁿ⁾ = (a·ln c)ⁿ·cᵃˣ")
        return _por(_n(poli[0]), A.Pow(_por(_n(ab[0]), A.Call("ln", (f.base,))), n), f)
    if isinstance(f, A.Call) and len(f.args) == 1 and (ab := _recta(f.args[0], var)) is not None:
        a, _b = ab
        if f.name == "exp":
            if not arriba:
                a, f = -a, A.Call("exp", (P.ordenado(P.as_poly(A.Neg(f.args[0]))),))
            out.reglas.append("(eᵃˣ)⁽ⁿ⁾ = aⁿ·eᵃˣ" + (": con un polinomio delante, la regla de Leibniz" if len(poli) > 1 else ""))
            return _leibniz(poli, var, n, a, lambda k: f)
        if f.name in ("sin", "cos") and arriba:
            out.reglas.append("cada derivada de un seno o un coseno lo adelanta π/2" + (": con un polinomio delante, la regla de Leibniz" if len(poli) > 1 else ""))
            return _leibniz(poli, var, n, a, lambda k: A.Call(f.name, (A.Add(f.args[0], A.Div(_por(_corrido(n, -k), A.Const("pi")), _n(2))),)))
        if f.name == "ln" and arriba and len(poli) == 1:
            out.desde = max(out.desde, 1)
            out.reglas.append("(ln(a·x + b))′ = a/(a·x + b), y desde ahí es una potencia de exponente −1")
            signo = _por(_n(-1), _elevada(-a, n)) if a < 0 else _por(A.Pow(_n(-1), _corrido(n, -1)), _elevada(a, n))
            return _por(_n(poli[0]), A.Div(_por(signo, A.Call("factorial", (_corrido(n, -1),))), A.Pow(f.args[0], n)))
    base, k = (f.base, f.exponent.value) if isinstance(f, A.Pow) and isinstance(f.exponent, A.Num) else (f, Fraction(1))
    if not arriba and k.denominator == 1 and k > 0 and len(poli) == 1 and (ab := _recta(base, var)) is not None:
        a, k = ab[0], int(k)
        out.reglas.append("((a·x + b)⁻ᵏ)⁽ⁿ⁾: cada derivada baja un exponente, que se va multiplicando, y saca una a")
        signo = _elevada(-a, n)                             # (−1)ⁿ·aⁿ = (−a)ⁿ
        return _por(_n(poli[0]), A.Div(_por(_n(Fraction(1, factorial(k - 1))), signo, A.Call("factorial", (_corrido(n, k - 1),))), A.Pow(base, _corrido(n, k))))
    return None


def _leibniz(poli: list[Fraction], var: str, n: A.Expr, a: Fraction, g) -> A.Expr:
    """Σ C(n, k)·p⁽ᵏ⁾·aⁿ⁻ᵏ·g⁽ⁿ⁻ᵏ⁾, que se acaba en el grado de p."""
    partes, p, k = [], poli, 0
    while any(p):
        combinatorio: A.Expr = _n(Fraction(1, factorial(k)))
        for j in range(k):
            combinatorio = _por(combinatorio, _corrido(n, -j))
        partes.append((combinatorio, p, k))
        p, k = [c * i for i, c in enumerate(p)][1:] or [Fraction(0)], k + 1
    if g(0) == g(1):                                        # la exponencial sale factor común
        dentro = None
        for c, q, k in partes:
            dentro = _mas(dentro, _por(c, _n(Fraction(1, 1) / a**k), FS.expresion(q, var)))
        if len(partes) > 1:
            dentro = P.ordenado(P.as_poly(dentro))
        return _por(_elevada(a, n), dentro, g(0))
    total = None
    for c, q, k in partes:
        total = _mas(total, _por(c, _elevada(a, n, -k), FS.expresion(q, var), g(k)))
    return total


def _racional(e: A.Expr, var: str, n: A.Expr, out: Enesima) -> A.Expr | None:
    try:
        partida = FS.descompone(e, var, Trace())
    except (ValidationError, UnsupportedError):
        return None
    if partida == e or not isinstance(partida, (A.Add, A.Sub)) and mvexpr_presentacion.text(partida) == mvexpr_presentacion.text(e):
        return None
    out.reglas.append(f"antes se parte en fracciones simples: {mvexpr_presentacion.pretty(partida)}")
    return _termino(partida, var, n, out)


def deriva(e: A.Expr, var: str, trace: Trace) -> Enesima:
    letra = "n" if "n" not in mvexpr_walk.variables(e) else "m"
    out = Enesima(_n(0))
    trace.metodo("enesima.patron", "Se busca cómo cambia cada sumando de una derivada a la siguiente", why="la derivada de una suma es la suma de las derivadas, y en cada tipo de función el cambio se repite")
    out.expr = _termino(e, var, A.Sym(letra), out)
    for r in dict.fromkeys(out.reglas):
        trace.regla("enesima.regla", r)
    _comprueba(_reducida(e, var), var, letra, out)
    return out


def _reducida(e: A.Expr, var: str) -> A.Expr:
    """Un cociente derivado cinco veces ocupa páginas: se deriva partido, que ya se ha comprobado que es lo mismo."""
    try:
        return FS.descompone(e, var, Trace()) if mvexpr_walk.variables(e) == {var} else e
    except (ValidationError, UnsupportedError):
        return e


def _comprueba(e: A.Expr, var: str, letra: str, out: Enesima) -> None:
    """Por inducción, con números: la primera se deriva de verdad, y derivar la fórmula de orden k tiene que dar la de orden k + 1."""
    otras = sorted(mvexpr_walk.variables(e) - {var, letra})
    primera = max(out.desde, 1)
    actual = e
    for _ in range(primera):
        actual = D.differentiate(actual, var, Trace())

    def de_orden(k: int) -> A.Expr:
        return mvexpr_walk.substitute(out.expr, letra, _n(k))
    parejas = [(actual, de_orden(primera), primera)] + [(D.differentiate(de_orden(k), var, Trace()) if mvexpr_walk.depends(de_orden(k), var) else _n(0), de_orden(k + 1), k + 1) for k in range(primera, primera + 5)]
    for a, b, k in parejas:
        for x in (0.37, 1.61, -0.83, 5.2):
            valores = {var: x} | {v: 1.3 + 0.4 * i for i, v in enumerate(otras)}
            va, vb = (mvexpr_evaluacion_especiales.valor_real(t, valores) for t in (a, b))
            if va is None or vb is None:
                continue
            if abs(va - vb) > 1e-9 * (1 + abs(va)):
                raise ValidationError(f"DISCREPANT: la derivada de orden {k} en {var} = {x} es {va:.8g} y la fórmula da {vb:.8g}")
            out.puntos += 1


__all__ = ["Enesima", "deriva"]
