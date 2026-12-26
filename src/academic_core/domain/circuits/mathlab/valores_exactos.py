# SPDX-License-Identifier: MIT
"""Los números que tienen forma exacta sencilla y se quedaban a medias: √50 = 5√2, sen 75° = (√6 + √2)/4, |3 + 4i| = 5, log₁₀ 1000 = 3.

Solo toca trozos sin letras. Cada cambio se comprueba después comparando con la expresión de partida, igual que el resto de «Simplificar».
"""

from __future__ import annotations

import math
from fractions import Fraction
from math import isqrt

from academic_core.domain.circuits.mathlab import factores_juntos, logaritmos_juntos
from academic_core.domain.circuits.mathlab import expresiones_ast as A
from academic_core.domain.circuits.mathlab import mvexpr_presentacion, mvexpr_walk, trig_base
from academic_core.domain.circuits.mathlab.trace import Trace

_n = A.Num


def _q(p: int, q: int = 1) -> A.Expr:
    return _n(Fraction(p, q))


def _raiz(p: int) -> A.Expr:
    return A.Root(2, _q(p))


def _r_mas(a: int, b: int, r: int, d: int) -> A.Expr:
    """√(a + b·√r)/d."""
    dentro = A.Mul(_q(abs(b)), _raiz(r)) if abs(b) != 1 else _raiz(r)
    raiz = A.Root(2, (A.Add if b > 0 else A.Sub)(_q(a), dentro))
    return raiz if d == 1 else A.Div(raiz, _q(d))


#: seno de k·π, con k en (0, 1/2)
_SENO = {
    Fraction(1, 12): A.Div(A.Sub(_raiz(6), _raiz(2)), _q(4)), Fraction(5, 12): A.Div(A.Add(_raiz(6), _raiz(2)), _q(4)),
    Fraction(1, 8): _r_mas(2, -1, 2, 2), Fraction(3, 8): _r_mas(2, 1, 2, 2),
    Fraction(1, 10): A.Div(A.Sub(_raiz(5), _q(1)), _q(4)), Fraction(3, 10): A.Div(A.Add(_raiz(5), _q(1)), _q(4)),
    Fraction(1, 5): _r_mas(10, -2, 5, 4), Fraction(2, 5): _r_mas(10, 2, 5, 4),
}
_TANGENTE = {
    Fraction(1, 12): A.Sub(_q(2), _raiz(3)), Fraction(5, 12): A.Add(_q(2), _raiz(3)), Fraction(1, 8): A.Sub(_raiz(2), _q(1)), Fraction(3, 8): A.Add(_raiz(2), _q(1)),
    Fraction(1, 5): _r_mas(5, -2, 5, 1), Fraction(2, 5): _r_mas(5, 2, 5, 1), Fraction(1, 10): _r_mas(25, -10, 5, 5), Fraction(3, 10): _r_mas(25, 10, 5, 5),
}


def _angulo(nombre: str, k: Fraction) -> A.Expr | None:
    """sin, cos o tan de k·π, llevado al primer cuadrante."""
    if nombre == "cos":
        return _angulo("sin", k + Fraction(1, 2))
    tabla, periodo = (_TANGENTE, 1) if nombre == "tan" else (_SENO, 2)
    k %= periodo
    menos = False
    if nombre == "sin" and k > 1:
        k, menos = k - 1, True
    if k > Fraction(1, 2):
        k, menos = 1 - k, menos != (nombre == "tan")
    v = tabla.get(k)
    return None if v is None else A.Neg(v) if menos else v


def _potencia_fuera(n: int, grado: int) -> tuple[int, int] | None:
    """n = a^grado · m con a lo mayor posible; ``None`` si el número es tan grande que no se puede asegurar."""
    a, m, p = 1, n, 2
    while p ** grado <= m and p < 200000:
        while m % p ** grado == 0:
            a, m = a * p, m // p ** grado
        p += 1
    return (a, m) if p ** grado > m else None


def _numero(e: A.Expr) -> Fraction | None:
    """El valor de una cuenta de fracciones, sin raíces ni letras."""
    if isinstance(e, A.Num):
        return e.value
    if isinstance(e, A.Neg):
        v = _numero(e.arg)
        return None if v is None else -v
    if isinstance(e, (A.Add, A.Sub, A.Mul, A.Div)):
        a, b = _numero(e.left), _numero(e.right)
        if a is None or b is None or isinstance(e, A.Div) and not b:
            return None
        return a + b if isinstance(e, A.Add) else a - b if isinstance(e, A.Sub) else a * b if isinstance(e, A.Mul) else a / b
    if isinstance(e, A.Pow):
        a, b = _numero(e.base), _numero(e.exponent)
        return a ** int(b) if a is not None and b is not None and b.denominator == 1 and abs(b) <= 64 and (a or b > 0) else None
    return None


def _cuadrado(q: Fraction) -> Fraction | None:
    p = Fraction(isqrt(q.numerator), isqrt(q.denominator)) if q >= 0 else None
    return p if p is not None and p * p == q else None


def _dos_raices(r: A.Expr) -> A.Expr | None:
    """√(3 + 2√2) = √2 + 1: cuando a² − b²·r es un cuadrado."""
    if not isinstance(r, (A.Add, A.Sub)):
        return None
    for uno, otro, menos_uno, menos_otro in ((r.left, r.right, False, isinstance(r, A.Sub)), (r.right, r.left, isinstance(r, A.Sub), False)):
        a, b2 = _numero(uno), _numero(_al_cuadrado(otro))
        if a is None or b2 is None or _numero(otro) is not None:
            continue
        if menos_uno:
            return None
        d = _cuadrado(a * a - b2)
        if a <= 0 or d is None:
            continue
        x, y = (_saca(A.Root(2, _n(v / 2))) for v in (a + d, a - d))
        return (A.Sub if menos_otro != _negativo(otro) else A.Add)(x, y)
    return None


def _al_cuadrado(e: A.Expr) -> A.Expr:
    """El cuadrado de b·√r, sin la raíz."""
    if isinstance(e, A.Neg):
        return _al_cuadrado(e.arg)
    if isinstance(e, (A.Mul, A.Div)):
        return type(e)(_al_cuadrado(e.left), _al_cuadrado(e.right))
    return e.radicand if isinstance(e, A.Root) and e.degree == 2 else A.Pow(e, _n(Fraction(2)))


def _negativo(e: A.Expr) -> bool:
    if isinstance(e, A.Neg):
        return not _negativo(e.arg)
    if isinstance(e, (A.Mul, A.Div)):
        return _negativo(e.left) != _negativo(e.right)
    return isinstance(e, A.Num) and e.value < 0


def _saca(e: A.Root) -> A.Expr:
    valor = _numero(e.radicand)
    if isinstance(e.radicand, A.Call) and e.radicand.name == "exp" and (k := _numero(e.radicand.args[0])) is not None:
        return A.Call("exp", (_q(k / e.degree),))           # √(e²) = e
    if valor is None and e.degree == 2:
        return _dos_raices(e.radicand) or e
    if valor == 0:
        return _n(Fraction(0))
    if valor is None or valor < 0 and e.degree % 2 == 0:
        return e
    q = abs(valor)
    dentro = q.numerator * q.denominator ** (e.degree - 1)      # √(p/q) = √(p·q)/q
    partes = _potencia_fuera(dentro, e.degree) if dentro < 10**30 else None
    if partes is None:
        return e
    a, m = partes
    fuera = Fraction(a, q.denominator) * (-1 if valor < 0 else 1)
    if m == 1:
        return _n(fuera)
    raiz = A.Root(e.degree, _q(m))
    if abs(fuera.numerator) != 1:
        raiz = A.Mul(_q(abs(fuera.numerator)), raiz)
    if fuera.denominator != 1:
        raiz = A.Div(raiz, _q(fuera.denominator))
    return A.Neg(raiz) if fuera < 0 else raiz


def _logaritmo_de_diez(v: Fraction) -> Fraction | None:
    k = len(str(max(v.numerator, v.denominator))) - 1
    return next((Fraction(s) for s in (k, -k) if Fraction(10) ** s == v), None)


def _modulo(e: A.Expr) -> A.Expr | None:
    """|a + b·i| con a y b exactos."""
    if A.Const("i") not in _hojas(e):
        return None
    from academic_core.domain.circuits.mathlab import numeros_complejos_base as N

    try:
        return exactos(N._fuerte(N.Complejo.de_expresion(e).modulo()))
    except Exception:  # noqa: BLE001 - se queda como estaba
        return None


def _hojas(e: A.Expr) -> list[A.Expr]:
    hijos = [v for k in e.__dataclass_fields__ for v in (getattr(e, k) if isinstance(getattr(e, k), tuple) else (getattr(e, k),)) if isinstance(v, A.Expr)]
    return [e] if not hijos else [x for h in hijos for x in _hojas(h)]


def _entero_de(nombre: str, u: A.Expr) -> Fraction | None:
    """⌊u⌋, ⌈u⌉ o el signo de un número: en exacto si es una fracción; si no, solo cuando su valor queda lejos de un entero."""
    from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales, mvexpr_valor_exacto

    if (q := mvexpr_valor_exacto.exact_value(u)) is None:
        try:
            v = mvexpr_evaluacion_especiales.evaluate(u)
        except (ArithmeticError, ValueError):
            return None
        if v is None or abs(v.imag) > 1e-12 * (1 + abs(v)) or abs(v.real) > 1e9 or abs(v.real - round(v.real)) < 1e-6:
            return None
        q = Fraction(v.real)
    if nombre == "sign":
        return Fraction((q > 0) - (q < 0))
    return Fraction(math.floor(q) if nombre == "floor" else math.ceil(q))


def exactos(e: A.Expr) -> A.Expr:
    """La misma expresión con esos números ya hechos."""
    if isinstance(e, (A.Add, A.Sub, A.Mul, A.Div, A.Neg)) and (juntos := logaritmos_juntos.junta(e)) != e:
        return juntos
    if isinstance(e, A.Div):
        a, b = exactos(e.left), exactos(e.right)
        if isinstance(a, A.Num) and isinstance(b, A.Num) and b.value and (a.value / b.value).denominator != b.value:
            return _n(a.value / b.value)                    # 3/6 = 1/2; una fracción ya reducida se queda
        if isinstance(a, A.Mul) and isinstance(a.left, A.Num) and isinstance(b, A.Num) and b.value and (q := a.left.value / b.value) and max(abs(q.numerator), q.denominator) < max(abs(a.left.value), abs(b.value)):
            arriba = a.right if q.numerator == 1 else A.Neg(a.right) if q.numerator == -1 else A.Mul(_n(Fraction(q.numerator)), a.right)
            return arriba if q.denominator == 1 else A.Div(arriba, _n(Fraction(q.denominator)))      # 4x/6 = 2x/3
        return A.Div(a, b)
    if isinstance(e, (A.Add, A.Sub, A.Mul)):
        n = type(e)(exactos(e.left), exactos(e.right))
        if isinstance(n, A.Mul) and not mvexpr_walk.variables(n) and (j := factores_juntos.junta(n)) != n and len(mvexpr_presentacion.text(j)) < len(mvexpr_presentacion.text(n)):
            return j                                        # √2·√3 = √6
        return n
    if isinstance(e, A.Neg):
        return A.Neg(exactos(e.arg))
    if isinstance(e, A.Pow):
        b, k = exactos(e.base), exactos(e.exponent)
        if isinstance(b, A.Num) and isinstance(k, A.Num) and k.value.denominator == 1 and abs(k.value) <= 60 and (b.value or k.value > 0):
            v = b.value ** int(k.value)                     # 2¹⁰ = 1024
            if max(abs(v.numerator), v.denominator) < 10**15:
                return _n(v)
        return A.Pow(b, k)
    if isinstance(e, A.Root):
        return _saca(A.Root(e.degree, exactos(e.radicand)))
    if isinstance(e, A.Call) and len(e.args) == 1:
        u = e.args[0]
        if not mvexpr_walk.variables(u):
            if e.name == "abs" and (m := _modulo(u)) is not None:
                return m
            if e.name in ("floor", "ceil", "sign") and (q := _entero_de(e.name, u)) is not None:
                return _n(q)
            if e.name == "log10" and (v := _numero(u)) is not None and v > 0 and (k := _logaritmo_de_diez(v)) is not None:
                return _n(k)
            if e.name in ("sin", "cos", "tan") and (k := trig_base._coef_de_pi(u)) is not None and (v := _angulo(e.name, k)) is not None:
                return v
        return A.Call(e.name, (exactos(u),))
    return e


def sin_fraccion_abajo(e: A.Expr) -> A.Expr:
    """1/(3/8·π) → 8/(3·π): el número de abajo, si es una fracción, sube del revés."""
    if not isinstance(e, A.Div):
        return e

    def parte(x: A.Expr) -> tuple[Fraction, A.Expr | None]:
        if isinstance(x, A.Num):
            return Fraction(x.value), None
        if isinstance(x, A.Mul) and isinstance(x.left, A.Num):
            return Fraction(x.left.value), x.right
        return Fraction(1), x
    (a, u), (b, v) = parte(e.left), parte(e.right)
    if b.denominator == 1 and (u is not None or a.denominator == 1) or not b or v is None:
        return e
    k = a / b
    arriba = _n(Fraction(k.numerator)) if u is None else u if k.numerator == 1 else A.Mul(_n(Fraction(k.numerator)), u)
    return A.Div(arriba, v if k.denominator == 1 else A.Mul(_n(Fraction(k.denominator)), v))


def en_corto(e: A.Expr) -> A.Expr:
    """Lo que da «simplificar», si es lo mismo; si algo falla, como estaba."""
    from academic_core.domain.circuits.mathlab import contrato as C

    try:
        r = C.calcular(C.Peticion("simplificar", {"expr": mvexpr_presentacion.text(e)}))
    except Exception:  # noqa: BLE001 - se queda como estaba
        return e
    return r.exacto_expr if isinstance(r.exacto_expr, A.Expr) and r.sello.verdict != "discrepa" else e


def arco(funcion: str, valor: A.Expr) -> A.Expr | None:
    """El ángulo k·π cuyo seno, coseno o tangente es ese número, si es uno de los de la tabla: arccos(√(1/2 − √3/4)) = 5π/12. Se compara el cuadrado, que es exacto, y el signo."""
    from math import acos, asin, atan, pi

    from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales, numeros_con_raices

    v = mvexpr_evaluacion_especiales.valor_real(valor, {}) if not mvexpr_walk.variables(valor) else None
    if v is None or funcion != "tan" and abs(v) > 1:
        return None
    x = {"sin": asin, "cos": acos, "tan": atan}[funcion](v) / pi
    k = Fraction(x).limit_denominator(12)
    if abs(float(k) - x) > 1e-12 or (exacto := _angulo(funcion, k)) is None:
        return None
    a, b = (numeros_con_raices.leer(_al_cuadrado(t)) for t in (valor, exacto))
    if a is None or a != b:
        return None
    return A.Neg(_por_pi(-k)) if k < 0 else _por_pi(k)


def _por_pi(k: Fraction) -> A.Expr:
    return A.Const("pi") if k == 1 else A.Mul(_n(k), A.Const("pi"))


def aplica(e: A.Expr, trace: Trace) -> A.Expr:
    """``exactos`` con su paso; la expresión de antes si nada cambia."""
    from academic_core.domain.circuits.mathlab import mvexpr_presentacion

    nueva = exactos(e)
    if nueva == e:
        return e
    trace.cambio("simplificar.exactos", "Se escriben con su valor exacto los números que lo tienen", before=mvexpr_presentacion.text(e), after=mvexpr_presentacion.text(nueva),
                 why="los cuadrados salen de la raíz, y los ángulos de 15°, 18°, 22,5° y sus múltiplos tienen seno y coseno con raíces")
    return nueva


__all__ = ["aplica", "exactos"]
