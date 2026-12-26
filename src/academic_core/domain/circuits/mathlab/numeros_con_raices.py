# SPDX-License-Identifier: MIT
"""Las cuentas con números como 3 − 2√5 + √6/4, exactas: una suma de fracciones por raíces de enteros sin cuadrados. Con ellas se racionaliza (1/(√3 − 1) = (√3 + 1)/2) y se reconoce que √(1/2 − √3/4) es el seno de 15°."""

from __future__ import annotations

from fractions import Fraction
from math import gcd, isqrt, lcm, sqrt

from academic_core.domain.circuits.mathlab import expresiones_ast as A
from academic_core.domain.circuits.mathlab import mvexpr_walk
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import ValidationError

#: {entero sin cuadrados: coeficiente}; el 1 es la parte sin raíz
Numero = dict[int, Fraction]


def _sin_cuadrados(n: int) -> tuple[int, int]:
    """n = a²·m."""
    a, p = 1, 2
    while p * p <= n and p < 10**5:
        while n % (p * p) == 0:
            n, a = n // (p * p), a * p
        p += 1
    r = isqrt(n)
    return (a * r, 1) if r * r == n else (a, n)


def _limpio(x: Numero) -> Numero:
    return {k: v for k, v in sorted(x.items()) if v}


def mas(x: Numero, y: Numero, signo: int = 1) -> Numero:
    return _limpio({k: x.get(k, Fraction(0)) + signo * y.get(k, Fraction(0)) for k in {*x, *y}})


def por(x: Numero, y: Numero) -> Numero:
    out: Numero = {}
    for a, u in x.items():
        for b, v in y.items():
            g = gcd(a, b)                                   # √a·√b = g·√(a/g·b/g), y eso ya no lleva cuadrados
            k = (a // g) * (b // g)
            out[k] = out.get(k, Fraction(0)) + u * v * g
    return _limpio(out)


def _primo(n: int) -> int:
    return next((p for p in range(2, isqrt(n) + 1) if n % p == 0), n)


def inverso(x: Numero) -> Numero:
    """1/x: se quitan los primos de dentro de las raíces uno a uno, multiplicando por el conjugado."""
    if not x:
        raise ValidationError("BAD_INPUT: división por cero")
    raices = [k for k in x if k > 1]
    if not raices:
        return {1: 1 / x[1]}
    p = _primo(raices[0])
    conjugado = {k: -v if k % p == 0 else v for k, v in x.items()}
    return por(conjugado, inverso(por(x, conjugado)))


def leer(e: A.Expr) -> Numero | None:
    """None si no es de esta forma."""
    if isinstance(e, A.Num):
        return _limpio({1: Fraction(e.value)})
    if isinstance(e, A.Neg):
        x = leer(e.arg)
        return None if x is None else {k: -v for k, v in x.items()}
    if isinstance(e, (A.Add, A.Sub, A.Mul, A.Div)):
        x, y = leer(e.left), leer(e.right)
        if x is None or y is None or isinstance(e, A.Div) and not y or len(x) * len(y) > 256:
            return None
        return mas(x, y) if isinstance(e, A.Add) else mas(x, y, -1) if isinstance(e, A.Sub) else por(x, y) if isinstance(e, A.Mul) else por(x, inverso(y))
    if isinstance(e, A.Pow) and isinstance(e.exponent, A.Num) and e.exponent.value.denominator == 1 and abs(e.exponent.value) <= 32:
        x, n = leer(e.base), int(e.exponent.value)
        if x is None or not x and n <= 0:
            return None
        out: Numero = {1: Fraction(1)}
        for _ in range(abs(n)):
            out = por(out, x)
        return inverso(out) if n < 0 else out
    if isinstance(e, A.Root) and e.degree == 2:
        x = leer(e.radicand)
        if x is None or set(x) - {1} or x.get(1, 0) < 0:
            return None
        if not x:
            return {}
        q = x[1]
        if q.numerator * q.denominator > 10**18:
            return None
        a, m = _sin_cuadrados(q.numerator * q.denominator)
        return {m: Fraction(a, q.denominator)}
    return None


def valor(x: Numero) -> float:
    return sum(float(v) * sqrt(k) for k, v in x.items())


def expresion(x: Numero) -> A.Expr:
    """Con un denominador común: (√6 + √2)/4."""
    if not x:
        return A.Num(Fraction(0))
    d = lcm(*(v.denominator for v in x.values()))
    # delante, algo positivo si lo hay
    terminos = sorted(((int(v * d), k) for k, v in x.items()), key=lambda t: (t[0] < 0, t[1] == 1 and len(x) > 1, -t[1]))
    total = None
    for c, k in terminos:
        t = A.Num(Fraction(abs(c))) if k == 1 else A.Root(2, A.Num(Fraction(k))) if abs(c) == 1 else A.Mul(A.Num(Fraction(abs(c))), A.Root(2, A.Num(Fraction(k))))
        total = (A.Neg(t) if c < 0 else t) if total is None else A.Sub(total, t) if c < 0 else A.Add(total, t)
    return total if d == 1 else A.Div(total, A.Num(Fraction(d)))


def _partes_raiz(e: A.Expr) -> bool:
    if isinstance(e, A.Root):
        return True
    return any(_partes_raiz(h) for h in ((e.left, e.right) if isinstance(e, (A.Add, A.Sub, A.Mul, A.Div)) else (e.arg,) if isinstance(e, A.Neg) else ()))


def racionaliza(e: A.Expr, trace: Trace) -> tuple[A.Expr, list[str]]:
    """El mismo valor sin raíces abajo, y las condiciones si lleva letras."""
    trace.metodo("racionalizar.conjugado", "Se multiplica arriba y abajo por lo que quita la raíz de abajo", why="(A + B)·(A − B) = A² − B²: con el conjugado, las raíces cuadradas de abajo se elevan al cuadrado y se van")
    x = leer(e)
    if x is not None:
        return expresion(x), []
    if not isinstance(e, A.Div) or not _partes_raiz(e.right):
        raise ValidationError("BAD_INPUT: hace falta un cociente con una raíz en el denominador")
    from academic_core.domain.circuits.mathlab import mvexpr_presentacion
    from academic_core.domain.circuits.mathlab import polinomios_multivariables as P

    arriba, abajo = e.left, e.right
    if isinstance(abajo, A.Root):
        u, n = abajo.radicand, abajo.degree
        k = A.Root(n, u if n == 2 else A.Pow(u, A.Num(Fraction(n - 1))))
        if n > 2 and isinstance(u, A.Num) and u.value.denominator == 1:
            k = A.Root(n, A.Num(u.value ** (n - 1)))
        queda, condicion = u, []
    elif isinstance(abajo, (A.Add, A.Sub)):
        k = (A.Sub if isinstance(abajo, A.Add) else A.Add)(abajo.left, abajo.right)

        def cuadrado(t: A.Expr) -> A.Expr:
            if isinstance(t, A.Neg):
                return cuadrado(t.arg)
            if isinstance(t, (A.Mul, A.Div)):
                return type(t)(cuadrado(t.left), cuadrado(t.right))
            return t.radicand if isinstance(t, A.Root) and t.degree == 2 else A.Pow(t, A.Num(Fraction(2)))
        queda = A.Sub(cuadrado(abajo.left), cuadrado(abajo.right))
        condicion = [f"donde {mvexpr_presentacion.pretty(k)} ≠ 0"] if mvexpr_walk.variables(k) else []
    else:
        raise ValidationError("BAD_INPUT: solo se racionaliza una raíz sola o la suma o resta de dos cosas")
    if _partes_raiz(queda):
        raise ValidationError("BAD_INPUT: con un solo conjugado siguen quedando raíces abajo")
    try:
        queda = P.ordenado(P.as_poly(queda))
    except Exception:  # noqa: BLE001 - se deja sin ordenar
        pass
    trace.regla("racionalizar.por", f"Por {mvexpr_presentacion.pretty(k)}: abajo queda {mvexpr_presentacion.pretty(queda)}")
    numerador = k if arriba == A.Num(Fraction(1)) else A.Mul(arriba, k)
    if isinstance(queda, A.Num):
        return (numerador if queda.value == 1 else A.Neg(numerador) if queda.value == -1 else A.Div(numerador, queda)), condicion
    if queda == arriba:                                     # x/(√(x + 1) − 1) → abajo queda x, que se va con la de arriba
        return k, [*condicion, f"donde {mvexpr_presentacion.pretty(abajo)} ≠ 0: ahí no existía la de partida"]
    return A.Div(numerador, queda), condicion


__all__ = ["Numero", "expresion", "inverso", "leer", "mas", "por", "racionaliza", "valor"]
