# SPDX-License-Identifier: MIT
"""Los polos de una función con senos, cosenos, exponenciales… en el denominador (o con tan, cot, sec, csc), dentro de un círculo.

Son infinitos, pero sobre rectas y a la misma distancia: sen(az+b) se anula en (kπ − b)/a, e^(az+b) = c en (ln c − b + 2kπi)/a, y así. Solo caben unos pocos
en el círculo, y se escriben exactos. Si algún factor del denominador no es de estos ni un polinomio, se rechaza. Quien los usa contrasta la integral con una
cuadratura sobre el círculo, que vería un polo olvidado.
"""

from __future__ import annotations

import cmath
import math
from collections.abc import Iterator
from fractions import Fraction

from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.errors import UnsupportedError

_I, _PI = mx.Const("i"), mx.Const("pi")
_ABAJO = {"tan": "cos", "sec": "cos", "cot": "sin", "csc": "sin", "tanh": "cosh", "sech": "cosh", "coth": "sinh", "csch": "sinh", "tg": "cos", "cotg": "sin", "cosec": "sin"}
_MAX = 200


def _no(m: str) -> UnsupportedError:
    return UnsupportedError(f"UNSUPPORTED: {m}")


def denominadores(f: mx.Expr, var: str) -> list[mx.Expr]:
    """Todo lo que, si se anula, puede dar una singularidad."""
    fuera: list[mx.Expr] = []
    for n in mx._walk(f):
        if not mx.depends(n, var):
            continue
        if isinstance(n, mx.Div) and mx.depends(n.right, var):
            fuera.append(n.right)
        elif isinstance(n, mx.Pow) and mx.depends(n.base, var) and n.base != mx.Const("e"):
            k = mx.exact_value(n.exponent)
            if k is None or Fraction(k).denominator != 1:
                raise _no("una potencia de exponente no entero tiene ramas, no solo polos")
            if k < 0:
                fuera.append(n.base)
        elif isinstance(n, mx.Root):
            raise _no("una raíz tiene ramas, no solo polos")
        elif isinstance(n, mx.Call):
            nombre = {"sen": "sin", "senh": "sinh"}.get(n.name, n.name)
            if nombre in _ABAJO:
                fuera.append(mx.Call(_ABAJO[nombre], n.args))
            elif nombre not in ("exp", "sin", "cos", "sinh", "cosh"):
                raise _no(f"«{n.name}» puede tener singularidades que aquí no se saben localizar")
    return fuera


def _factores(e: mx.Expr) -> Iterator[mx.Expr]:
    if isinstance(e, mx.Mul):
        yield from _factores(e.left)
        yield from _factores(e.right)
    elif isinstance(e, mx.Div):
        yield from _factores(e.left)                     # lo de abajo ya sale aparte
    elif isinstance(e, mx.Neg):
        yield from _factores(e.arg)
    elif isinstance(e, mx.Pow) and mx.exact_value(e.exponent) is not None:
        yield from _factores(e.base)
    else:
        yield e


def _lineal(e: mx.Expr, var: str) -> tuple[mx.Expr, mx.Expr]:
    """a y b de az + b."""
    from academic_core.domain.circuits.mathlab import derive_mv
    from academic_core.domain.circuits.mathlab.valores_exactos import en_corto

    a = en_corto(derive_mv.differentiate(e, var))
    if mx.depends(a, var) or not mx.valor_real(a, {}):
        raise _no(f"solo se localizan los ceros con algo de primer grado dentro, y hay {mx.pretty(e)}")
    return a, en_corto(mx.substitute(e, var, mx.ZERO))


def _exponencial(e: mx.Expr, var: str) -> tuple[mx.Expr, Fraction] | None:
    """e^w = c, de «e^w − c», «c − e^w», «k·e^w + d»…"""
    exps = {n for n in mx._walk(e) if mx.depends(n, var) and (isinstance(n, mx.Call) and n.name == "exp" or isinstance(n, mx.Pow) and n.base == mx.Const("e"))}
    if len(exps) != 1:
        return None
    n = exps.pop()

    def cambia(x: mx.Expr) -> mx.Expr:
        if x == n:
            return mx.Sym("E_")
        for campo in ("left", "right", "base", "exponent", "arg"):
            if hasattr(x, campo):
                x = type(x)(**{**x.__dict__, campo: cambia(getattr(x, campo))})
        return x

    otra = cambia(e)
    c = mx._coeficientes(otra, "E_") if not mx.depends(otra, var) else None
    if c is None or len(c) != 2 or not c[1]:
        return None
    return (n.args[0] if isinstance(n, mx.Call) else n.exponent), -Fraction(c[0]) / Fraction(c[1])


def _pi_i(q: Fraction) -> mx.Expr:
    return mx.Mul(mx.Mul(mx.Num(q), _I), _PI) if q else mx.ZERO


def _familia(e: mx.Expr, var: str, centro: complex, radio: float) -> list[mx.Expr] | None:
    """Los ceros de un factor dentro del círculo (y un poco más allá, para ver los que caen encima)."""
    from academic_core.domain.circuits.mathlab.valores_exactos import en_corto

    if isinstance(e, mx.Call) and {"sen": "sin", "senh": "sinh"}.get(e.name, e.name) in ("sin", "cos", "sinh", "cosh"):
        a, b = _lineal(e.args[0], var)
        medio = Fraction(1, 2) if e.name in ("cos", "cosh") else Fraction(0)
        hiper = e.name in ("sinh", "senh", "cosh")
        paso = 1j * math.pi if hiper else math.pi

        def w(k: int) -> mx.Expr:
            q = k + medio
            return _pi_i(q) if hiper else mx.Mul(mx.Num(q), _PI) if q else mx.ZERO
        base = float(medio) * paso
    elif (ec := _exponencial(e, var)) is not None:
        a, b = _lineal(ec[0], var)
        c = ec[1]
        if not c:
            return []
        ln = mx.Call("ln", (mx.Num(abs(c)),)) if abs(c) != 1 else mx.ZERO
        neg = 1 if c < 0 else 0
        paso, base = 2j * math.pi, math.log(abs(c)) + 1j * math.pi * neg

        def w(k: int) -> mx.Expr:
            im = _pi_i(Fraction(2 * k + neg))
            return im if ln == mx.ZERO else ln if im == mx.ZERO else mx.Add(ln, im)
    else:
        return None
    va, vb = complex(mx.evaluate(a, {})), complex(mx.evaluate(b, {}))
    # z_k = (base + k·paso − b)/a: los k con |z_k − centro| ≤ radio
    medio_k = ((centro * va + vb - base) / paso).real
    ancho = radio * abs(va) / abs(paso) + 1
    if ancho > _MAX:
        raise _no("caben demasiados polos en el círculo")
    fuera = []
    for k in range(math.floor(medio_k - ancho), math.ceil(medio_k + ancho) + 1):
        z = (base + k * paso - vb) / va
        if abs(z - centro) <= radio + 1e-6:
            arriba = w(k) if b == mx.ZERO else mx.Neg(b) if w(k) == mx.ZERO else mx.Sub(w(k), b)
            fuera.append(limpia(arriba if a == mx.ONE else mx.Div(arriba, a)))
    return [en_corto(z) if isinstance(z, mx.Num) else z for z in fuera]


def limpia(e: mx.Expr) -> mx.Expr:
    """q·π, q·i·π o q si es uno de esos números; si no, con lo de siempre."""
    from academic_core.domain.circuits.mathlab.valores_exactos import en_corto

    e = _euler(e)
    if isinstance(e, mx.Num):
        return e
    try:
        v = complex(mx.evaluate(e, {}))
    except (TypeError, ValueError, ZeroDivisionError):
        return e
    for unidad, sale in ((math.pi, _PI), (1.0, None), (1 / math.pi, 0)):
        for parte, im in ((v.real, False), (v.imag, True)):
            if abs(v.imag if not im else v.real) > 1e-13 * max(1.0, abs(v)):
                continue
            q = Fraction(parte / unidad).limit_denominator(5000)
            if abs(float(q) * unidad - parte) < 1e-14 * max(1.0, abs(parte)) and _solo(e, sale == 0 or sale is not None):
                if not q:
                    return mx.ZERO
                if q < 0:
                    return mx.Neg(limpia(mx.Num(-q) if sale is None and not im else mx.Neg(e)))
                n = mx.Num(q)
                r = n if sale is None else mx.Mul(n, _PI) if sale is _PI else mx.Div(n, _PI)
                r = r if q != 1 or sale is None else (_PI if sale is _PI else r)
                return mx.Mul(r, _I) if im and r != mx.ONE else _I if im else r
    return en_corto(e) if not any(n == _I for n in mx._walk(e)) else e


def _solo(e: mx.Expr, con_pi: bool) -> bool:
    """Solo racionales, i y (si acaso) π: entonces reconocer el número por su valor no puede confundirlo con otro."""
    return all(isinstance(n, (mx.Num, mx.Add, mx.Sub, mx.Mul, mx.Div, mx.Neg, mx.Pow)) or n == _I or con_pi and n == _PI for n in mx._walk(e))


def _euler(e: mx.Expr) -> mx.Expr:
    """e^(ln c + iπq), cosh(iπq)…: por la fórmula de Euler, con el seno y el coseno exactos."""
    from academic_core.domain.circuits.mathlab.valores_exactos import en_corto

    for campo in ("left", "right", "base", "exponent", "arg"):
        if hasattr(e, campo):
            e = type(e)(**{**e.__dict__, campo: _euler(getattr(e, campo))})
    if isinstance(e, mx.Pow) and e.base == mx.Const("e"):
        e = mx.Call("exp", (e.exponent,))
    if not isinstance(e, mx.Call) or mx.variables(e):
        return e
    nombre = {"sen": "sin", "senh": "sinh"}.get(e.name, e.name)
    try:
        v = complex(mx.evaluate(e.args[0], {}))
    except (TypeError, ValueError, ZeroDivisionError):
        return e
    q = Fraction(v.imag / math.pi).limit_denominator(360)
    if abs(float(q) * math.pi - v.imag) > 1e-12 * max(1.0, abs(v.imag)):
        return e
    ang = mx.Mul(mx.Num(q), _PI)
    c, s = (en_corto(mx.Call(f, (ang,))) if q else (mx.ONE if f == "cos" else mx.ZERO) for f in ("cos", "sin"))
    giro = c if s == mx.ZERO else mx.Mul(s, _I) if c == mx.ZERO else mx.Add(c, mx.Mul(s, _I))
    if nombre == "exp" and q:
        m = Fraction(math.exp(v.real)).limit_denominator(5000) if abs(v.real) < 20 else None
        if m is None or not m or abs(math.exp(v.real) - float(m)) > 1e-13 * float(m) or not all(isinstance(n, (mx.Num, mx.Add, mx.Sub, mx.Mul, mx.Div, mx.Neg)) or n in (_I, _PI) or isinstance(n, mx.Call) and n.name == "ln" for n in mx._walk(e.args[0])):
            return e
        return giro if m == 1 else mx.Mul(mx.Num(m), giro)
    if nombre == "exp" and isinstance(e.args[0], mx.Call) and e.args[0].name == "ln":
        return e.args[0].args[0]
    if v.real or nombre not in ("cosh", "sinh", "sech", "csch", "tanh", "coth"):
        return e
    ci, se = c, mx.ZERO if s == mx.ZERO else mx.Mul(s, _I)                       # cosh(iθ) = cos θ, senh(iθ) = i·sen θ
    arriba, abajo = {"cosh": (ci, mx.ONE), "sinh": (se, mx.ONE), "sech": (mx.ONE, ci), "csch": (mx.ONE, se), "tanh": (se, ci), "coth": (ci, se)}[nombre]
    if abajo == mx.ZERO:
        return e
    return arriba if abajo == mx.ONE else mx.Div(arriba, abajo)


def polos(f: mx.Expr, var: str, centro: complex, radio: float) -> list[mx.Expr]:
    """Los puntos del círculo donde f puede tener una singularidad, sin repetir."""
    from academic_core.domain.circuits.mathlab import analisis_complejo

    fuera: list[tuple[complex, mx.Expr]] = []
    for d in denominadores(f, var):
        for g in _factores(d):
            if not mx.depends(g, var):
                continue
            cs = mx._coeficientes(g, var)
            suyos = analisis_complejo._polos(mx.Div(mx.ONE, g), var) if cs is not None else _familia(g, var, centro, radio)
            if suyos is None:
                raise _no(f"no se sabe dónde se anula {mx.pretty(g)}")
            for p in suyos:
                v = complex(mx.evaluate(p, {}))
                if not any(cmath.isclose(v, o, rel_tol=1e-10, abs_tol=1e-10) for o, _ in fuera):
                    fuera.append((v, p))
    fuera.sort(key=lambda t: (round(abs(t[0] - centro), 9), -round(t[0].real, 9), -round(t[0].imag, 9)))
    return [p for _, p in fuera]


__all__ = ["denominadores", "limpia", "polos"]
