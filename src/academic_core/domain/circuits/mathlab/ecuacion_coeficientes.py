# SPDX-License-Identifier: MIT
"""Ecuaciones polinómicas y racionales cuyos coeficientes llevan π, e, raíces, exponenciales o logaritmos de números: ``x² − 2πx + 1 = 0``.

Con coeficientes racionales las resuelve :mod:`raices`. Aquí salen exactas las de grado 1 y 2, las que son de grado 1 o 2 en una
potencia de la incógnita (``x⁴ − 5πx² + 4π² = 0``) y los productos y cocientes de todas ellas. Qué signo tiene un discriminante se
decide con 60 cifras; que valga 0 no se decide así: hay que demostrarlo, y si no se puede, se deja la ecuación al método general.
"""

from __future__ import annotations

import decimal
from decimal import Decimal
from fractions import Fraction
from typing import NamedTuple

from academic_core.domain.circuits.mathlab import expresiones_ast as E
from academic_core.domain.circuits.mathlab import mvexpr_presentacion, mvexpr_valor_exacto, mvexpr_walk
from academic_core.domain.circuits.mathlab import polinomios_multivariables as P
from academic_core.domain.circuits.mathlab.trace import Trace

F = Fraction
REGLA = "ecuacion.coeficientes."
PI = Decimal("3.14159265358979323846264338327950288419716939937510582097494459230781640628620899862803")
#: por debajo de esto, con 60 cifras, un número o es 0 o no se sabe
NADA = Decimal("1e-40")
UNO = E.Num(F(1))


class Fuera(Exception):
    """No es de estas."""


class Hallada(NamedTuple):
    exacta: E.Expr
    valor: Decimal


def alto(e: E.Expr) -> Decimal:
    """Un número real, con 60 cifras."""
    if isinstance(e, E.Num):
        return Decimal(e.value.numerator) / Decimal(e.value.denominator)
    if isinstance(e, E.Const) and e.name in ("pi", "e"):
        return PI if e.name == "pi" else Decimal(1).exp()
    if isinstance(e, E.Neg):
        return -alto(e.arg)
    if isinstance(e, (E.Add, E.Sub, E.Mul, E.Div)):
        a, b = alto(e.left), alto(e.right)
        if isinstance(e, E.Div) and abs(b) < NADA:
            raise Fuera
        return a + b if isinstance(e, E.Add) else a - b if isinstance(e, E.Sub) else a * b if isinstance(e, E.Mul) else a / b
    if isinstance(e, E.Root):
        v = alto(e.radicand)
        if v < 0 and not e.degree % 2:
            raise Fuera
        return _raiz(v, e.degree)
    if isinstance(e, E.Pow):
        base, n = alto(e.base), mvexpr_valor_exacto.exact_integer(e.exponent)
        if n is not None and abs(n) <= 60 and (n > 0 or abs(base) > NADA):
            return base ** n
        if base <= NADA:
            raise Fuera
        return base ** alto(e.exponent)
    if isinstance(e, E.Call) and len(e.args) == 1 and e.name in ("exp", "ln"):
        v = alto(e.args[0])
        if e.name == "ln" and v <= NADA or e.name == "exp" and abs(v) > 200:
            raise Fuera
        return v.exp() if e.name == "exp" else v.ln()
    raise Fuera


def _raiz(v: Decimal, n: int) -> Decimal:
    if not v:
        return v
    r = v.sqrt() if n == 2 else abs(v) ** (Decimal(1) / n)
    return -r if v < 0 else r


def _limpio(e: E.Expr) -> E.Expr:
    from academic_core.domain.circuits.mathlab import ecuacion_general

    return ecuacion_general._limpio(e)


def _signo(e: E.Expr) -> int:
    """−1, 0 o 1. El 0, demostrado."""
    from academic_core.domain.circuits.mathlab import ecuacion_general

    v = alto(e)
    if abs(v) > NADA:
        return 1 if v > 0 else -1
    if ecuacion_general._es_cero_exacto(e):
        return 0
    raise Fuera


def _coeficientes(e: E.Expr, var: str) -> dict[int, E.Expr]:
    """{grado: coeficiente}, sin los que valen 0."""
    partes: dict[int, P.Polynomial] = {}
    for mono, c in P.as_poly(e).items():
        grado = 0
        resto = []
        for nombre, n in mono:
            if nombre == var:
                grado = n
            elif not P.is_atom(nombre) or n < 0:
                raise Fuera
            else:
                resto.append((nombre, n))
        partes.setdefault(grado, {})[tuple(resto)] = c
    out = {}
    for n, p in partes.items():
        c = _limpio(P.to_expr(p))
        if var in mvexpr_walk.variables(c) or n < 0:
            raise Fuera                                     # la incógnita dentro de un ln, un seno…
        if _signo(c):
            out[n] = c
    return out


def _fraccion(e: E.Expr, var: str) -> tuple[E.Expr, E.Expr]:
    """e = N/D. Lo que lleva la incógnita debajo, en D."""
    if var not in mvexpr_walk.variables(e):
        return e, UNO
    if isinstance(e, E.Neg):
        n, d = _fraccion(e.arg, var)
        return E.Neg(n), d
    if isinstance(e, (E.Add, E.Sub)):
        (n, d), (m, q) = _fraccion(e.left, var), _fraccion(e.right, var)
        if d == q:
            return type(e)(n, m), d
        return type(e)(_por(n, q), _por(m, d)), _por(d, q)
    if isinstance(e, E.Mul):
        (n, d), (m, q) = _fraccion(e.left, var), _fraccion(e.right, var)
        return _por(n, m), _por(d, q)
    if isinstance(e, E.Div):
        (n, d), (m, q) = _fraccion(e.left, var), _fraccion(e.right, var)
        if q != UNO:
            raise Fuera                                     # una fracción dentro de otra: se pierde dónde no existe
        return (_por(E.Div(UNO, m), n) if m != UNO else n, d) if var not in mvexpr_walk.variables(m) else (n, _por(d, m))
    if isinstance(e, E.Pow):
        k = mvexpr_valor_exacto.exact_integer(e.exponent)
        n, d = _fraccion(e.base, var)
        if k is None or not k or abs(k) > 6 or k < 0 and d != UNO:
            raise Fuera
        a, b = (E.Pow(x, E.Num(F(abs(k)))) if x != UNO and abs(k) > 1 else x for x in (n, d))
        return (a, b) if k > 0 else (UNO, a)
    return e, UNO


def _por(a: E.Expr, b: E.Expr) -> E.Expr:
    return b if a == UNO else a if b == UNO else E.Mul(a, b)


def _corta(*formas: E.Expr) -> E.Expr:
    return min((_limpio(f) for f in formas), key=lambda f: len(mvexpr_presentacion.text(f)))


def _de(e: E.Expr) -> Hallada:
    return Hallada(e, alto(e))


def _menos(e: E.Expr) -> E.Expr:
    return _limpio(E.Neg(e))


def _tex(e: E.Expr) -> str:
    return mvexpr_presentacion.latex(e)


def _segundo(a: E.Expr, b: E.Expr, c: E.Expr, x: str, trace: Trace) -> list[Hallada]:
    """a·x² + b·x + c = 0, con b y c que no son 0."""
    if a != UNO and _se_acorta(b, a) and _se_acorta(c, a):
        a, b, c = UNO, _limpio(E.Div(b, a)), _limpio(E.Div(c, a))
    dos, cuatro = E.Num(F(2)), E.Num(F(4))
    disc = _limpio(P.to_expr(P.as_poly(E.Sub(E.Pow(b, dos), E.Mul(cuatro, E.Mul(a, c))))))
    signo = _signo(disc)
    letra = _tex(E.Sym(x))
    datos = rf"a = {_tex(a)},\quad b = {_tex(b)},\quad c = {_tex(c)}"
    if signo < 0:
        trace.regla(REGLA + "discriminante", "La fórmula de segundo grado: el discriminante es negativo", latex=rf"{datos} \;\Rightarrow\; b^{{2}} - 4ac = {_tex(disc)} < 0", why="no hay raíz cuadrada real de un número negativo: ninguna solución")
        return []
    doble = E.Mul(dos, a)
    if not signo:
        sol = [_de(_corta(E.Div(E.Neg(b), doble)))]
    else:
        media = _limpio(E.Div(b, dos))
        cuarto = _limpio(P.to_expr(P.as_poly(E.Sub(E.Pow(media, dos), E.Mul(a, c)))))
        sol = [_de(_corta(E.Div(op(E.Neg(b), E.Root(2, disc)), doble), E.Div(op(E.Neg(media), E.Root(2, cuarto)), a))) for op in (E.Sub, E.Add)]
        x_ = E.Sym("x")
        sol = [_mejor(s, E.Add(E.Mul(a, E.Pow(x_, dos)), E.Add(E.Mul(b, x_), c))) if len(mvexpr_presentacion.text(s.exacta)) >= 14 else s for s in sol]
    halladas = r",\quad ".join(f"{letra} = {_tex(s.exacta)}" for s in sorted(sol, key=lambda s: s.valor))
    trace.regla(REGLA + "segundo", "La fórmula de segundo grado", latex=rf"{datos} \;\Rightarrow\; {letra} = \frac{{-b \pm \sqrt{{{_tex(disc)}}}}}{{2a}} \;\Rightarrow\; {halladas}", why="b² − 4ac = 0: las dos soluciones son la misma" if not signo else "los coeficientes son números, aunque lleven π, e o raíces: la fórmula es la de siempre")
    return sol


def _se_acorta(e: E.Expr, a: E.Expr) -> bool:
    """Si dividir ``e`` entre ``a`` lo deja más corto."""
    return len(mvexpr_presentacion.text(_limpio(E.Div(e, a)))) <= len(mvexpr_presentacion.text(e))


def _mejor(s: Hallada, f: E.Expr) -> Hallada:
    """√(3 − 2√2) es √2 − 1, y √(π²), π: si hay una forma corta que cumple f(x) = 0, esa."""
    from academic_core.domain.circuits.mathlab import ecuacion_general

    corta = ecuacion_general.exactifica(f, "x", float(s.valor))
    if corta is None:
        return s
    otra = _de(corta)
    return otra if abs(otra.valor - s.valor) < NADA else s


def _polinomica(e: E.Expr, var: str, trace: Trace) -> list[Hallada]:
    c = _coeficientes(e, var)
    if not c:
        raise Fuera                                         # se anula siempre: es una identidad
    letra = _tex(E.Sym(var))
    out: list[Hallada] = []
    if baja := min(c):
        out.append(Hallada(E.Num(F(0)), Decimal(0)))
        c = {n - baja: v for n, v in c.items()}
        if len(c) == 1:
            return out
        trace.regla(REGLA + "comun", "Se saca factor común", latex=rf"{_potencia(letra, baja)} \cdot \left({_escrito(c, letra)}\right) = 0 \;\Rightarrow\; {letra} = 0", why="un producto es cero solo si lo es alguno de sus factores")
    if len(c) == 1:
        return out
    alto_, *medios = sorted((n for n in c if n), reverse=True)
    if not medios:
        m, vals = alto_, [_de(_corta(E.Div(_menos(c[0]), c[alto_])))]
        trace.regla(REGLA + "despeja", "Se despeja", latex=rf"{_potencia(letra, m)} = {_tex(vals[0].exacta)}")
    elif len(medios) == 1 and alto_ == 2 * medios[0]:
        m = medios[0]
        if m > 1:
            trace.regla(REGLA + "cambio", "Se cambia de incógnita", latex=rf"t = {_potencia(letra, m)} \;\Rightarrow\; {_escrito({2: c[alto_], 1: c[m], 0: c[0]}, 't')} = 0", why="queda de segundo grado")
        vals = _segundo(c[alto_], c[m], c[0], var if m == 1 else "t", trace)
    else:
        raise Fuera
    if m == 1:
        return out + vals
    for v in vals:
        signo = _signo(v.exacta)
        if signo < 0 and not m % 2:
            trace.regla(REGLA + "raiz", "Una potencia par no puede ser negativa", latex=rf"{_potencia(letra, m)} = {_tex(v.exacta)} < 0")
            continue
        r = _limpio(E.Root(m, v.exacta)) if signo > 0 else _menos(E.Root(m, _menos(v.exacta)))
        r = _mejor(_de(r), E.Sub(E.Pow(E.Sym("x"), E.Num(F(m))), v.exacta)).exacta
        nuevas = [_de(r)] if m % 2 else [_de(_menos(r)), _de(r)]
        out += nuevas
        trace.regla(REGLA + "raiz", "Se hace la raíz", latex=rf"{_potencia(letra, m)} = {_tex(v.exacta)} \;\Rightarrow\; {letra} = {'' if m % 2 else chr(92) + 'pm '}{_tex(r)}")
    return out


def _potencia(x: str, n: int) -> str:
    return x if n == 1 else f"{x}^{{{n}}}"


def _escrito(c: dict[int, E.Expr], x: str) -> str:
    out = ""
    for n in sorted(c, reverse=True):
        v, menos = c[n], False
        if alto(v) < 0:
            v, menos = _menos(v), True
        t = _tex(v)
        if n and isinstance(v, (E.Add, E.Sub)):
            t = rf"\left({t}\right)"
        out += (" - " if menos else " + " if out else "") + (t if not n else _potencia(x, n) if v == UNO else f"{t} {_potencia(x, n)}")
    return out.strip().replace("- ", "-", 1) if out.startswith(" - ") else out


def _ceros(e: E.Expr, var: str, trace: Trace) -> list[Hallada]:
    if var not in mvexpr_walk.variables(e):
        if _signo(e):
            return []
        raise Fuera
    if isinstance(e, E.Neg):
        return _ceros(e.arg, var, trace)
    if isinstance(e, E.Mul):
        return _ceros(e.left, var, trace) + _ceros(e.right, var, trace)
    if isinstance(e, E.Div) and var not in mvexpr_walk.variables(e.right):
        return _ceros(e.left, var, trace)
    if isinstance(e, E.Pow) and (mvexpr_valor_exacto.exact_integer(e.exponent) or 0) > 0:
        return _ceros(e.base, var, trace)
    return _polinomica(e, var, trace)


def _racional(e: E.Expr) -> bool:
    """Todos los números que no llevan la incógnita son racionales: entonces no es de aquí."""
    return all(P.is_atom(n) is False for mono in P.as_poly(e) for n, _k in mono)


def resolver(f: E.Expr, var: str, trace: Trace):
    """``Resultado`` completo, o None si no es de estas."""
    from academic_core.domain.circuits.mathlab.ecuacion_general import Resultado, Solucion

    if mvexpr_walk.variables(f) != {var}:
        return None
    parte = Trace(trace.level)
    try:
        with decimal.localcontext() as c:
            c.prec = 60
            n, d = _fraccion(f.left if isinstance(f, E.Sub) and f.right == E.Num(F(0)) else f, var)
            if _racional(n) and _racional(d):
                return None
            if d != UNO:
                _coeficientes(d, var)                       # también abajo tiene que ser un polinomio
                parte.regla(REGLA + "denominadores", "Se quitan los denominadores", latex=rf"{_tex(n)} = 0,\quad {_tex(d)} \neq 0", why="se multiplica todo por lo que divide, que no puede ser 0")
            halladas: list[Hallada] = []
            fuera = []
            for h in _ceros(n, var, parte):
                if any(abs(h.valor - o.valor) < NADA for o in (*halladas, *fuera)):
                    if not any(_signo(E.Sub(h.exacta, o.exacta)) == 0 for o in (*halladas, *fuera) if abs(h.valor - o.valor) < NADA):
                        raise Fuera
                    continue
                (fuera if d != UNO and _signo(mvexpr_walk.substitute(d, var, h.exacta)) == 0 else halladas).append(h)
            if fuera:
                parte.regla(REGLA + "prohibidos", "Se quitan los que anulan un denominador", latex=r",\quad ".join(rf"{_tex(E.Sym(var))} \neq {_tex(h.exacta)}" for h in fuera))
            halladas.sort(key=lambda h: h.valor)
            soluciones = tuple(Solucion(h.exacta, float(h.valor)) for h in halladas)
    except (Fuera, decimal.DecimalException):
        return None
    trace.extend(parte)
    return Resultado(soluciones, True, "coeficientes exactos")


__all__ = ["alto", "resolver"]
