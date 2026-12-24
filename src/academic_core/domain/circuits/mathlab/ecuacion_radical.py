"""Ecuaciones con una raíz cuadrada o cúbica y π, e, raíces o logaritmos en los coeficientes: ``√(x + π) = x``.

Con r = √A queda ``P·r + Q = 0``, con A, P y Q polinomios. Al elevar al cuadrado, ``P²·A = Q²``, que resuelve
``ecuacion_coeficientes``; ahí sobran las que cumplen ``P·r = Q`` en vez de ``P·r = −Q``, y se quitan mirando los signos de P y de
Q, que no son aproximados. Con la raíz cúbica no sobra ninguna. Las de coeficientes racionales van por ``ecuacion_general``.
"""

from __future__ import annotations

import decimal
from fractions import Fraction as F

from academic_core.domain.circuits.mathlab import ecuacion_coeficientes as EC
from academic_core.domain.circuits.mathlab import expresiones_ast as E
from academic_core.domain.circuits.mathlab import mvexpr_presentacion, mvexpr_valor_exacto, mvexpr_walk
from academic_core.domain.circuits.mathlab import polinomios_multivariables as P
from academic_core.domain.circuits.mathlab.trace import Trace

REGLA = "ecuacion.coeficientes.radical."
R = "r__"


def _sin_raiz(e: E.Expr, var: str, vistas: dict[str, tuple[int, E.Expr]]) -> E.Expr:
    """``e`` con r en el sitio de la raíz que lleva la incógnita."""
    if var not in mvexpr_walk.variables(e):
        return e
    if isinstance(e, E.Call) and e.name == "sqrt" and len(e.args) == 1:
        e = E.Root(2, e.args[0])
    if isinstance(e, E.Pow) and (k := mvexpr_valor_exacto.exact_value(e.exponent)) is not None and F(k).denominator > 1:
        if F(k).numerator != 1:
            raise EC.Fuera
        e = E.Root(F(k).denominator, e.base)
    if isinstance(e, E.Root):
        vistas[mvexpr_presentacion.text(e)] = (e.degree, e.radicand)
        if len(vistas) > 1 or e.degree not in (2, 3):
            raise EC.Fuera
        return E.Sym(R)
    if isinstance(e, E.Neg):
        return E.Neg(_sin_raiz(e.arg, var, vistas))
    if isinstance(e, (E.Add, E.Sub, E.Mul)) or isinstance(e, E.Div) and var not in mvexpr_walk.variables(e.right):
        return type(e)(_sin_raiz(e.left, var, vistas), _sin_raiz(e.right, var, vistas))
    if isinstance(e, E.Pow) and mvexpr_valor_exacto.exact_integer(e.exponent) in (2, 3):
        return E.Pow(_sin_raiz(e.base, var, vistas), e.exponent)
    if isinstance(e, E.Sym):
        return e
    raise EC.Fuera


def _partes(g: E.Expr, n: int, A: E.Expr) -> tuple[E.Expr, E.Expr]:
    """g = P·r + Q, con rⁿ = A."""
    out: dict[int, E.Expr] = {}
    for mono, c in P.as_poly(g).items():
        veces = P.mono_exp(mono, R)
        t = P.to_expr({tuple((v, k) for v, k in mono if v != R): c})
        if veces // n:
            t = E.Mul(t, E.Pow(A, E.Num(F(veces // n))))
        k = veces % n
        out[k] = E.Add(out[k], t) if k in out else t
    if set(out) - {0, 1} or 1 not in out:
        raise EC.Fuera
    return _ordena(out[1]), _ordena(out.get(0, E.Num(F(0))))


def _ordena(e: E.Expr) -> E.Expr:
    return P.to_expr(P.as_poly(e))


def _en(e: E.Expr, var: str, x: E.Expr) -> int:
    return EC._signo(mvexpr_walk.substitute(e, var, x))


def resolver(f: E.Expr, var: str, trace: Trace):
    """``Resultado`` completo, o None si no es de estas."""
    from academic_core.domain.circuits.mathlab.ecuacion_general import Resultado, Solucion

    if mvexpr_walk.variables(f) != {var}:
        return None
    parte = Trace(trace.level)
    vistas: dict[str, tuple[int, E.Expr]] = {}
    try:
        with decimal.localcontext() as c:
            c.prec = 60
            g = _sin_raiz(f, var, vistas)
            if not vistas:
                return None
            (n, A), = vistas.values()
            if EC._racional(g) and EC._racional(A):
                return None
            p, q = _partes(g, n, A)
            k = E.Num(F(n))
            raiz = EC._tex(E.Root(n, A))
            suelta = var not in mvexpr_walk.variables(p)
            if suelta:                                       # P es un número: se pasa dividiendo
                q, p = _ordena(EC._limpio(E.Div(q, p))) if p != EC.UNO else q, EC.UNO
            otro = _ordena(E.Neg(q))
            fuera = EC._tex(p) if isinstance(p, E.Sym) else rf"\left({EC._tex(p)}\right)"
            lado = raiz if suelta else rf"{fuera} \cdot {raiz}"
            parte.regla(REGLA + "sola", "Se deja sola la raíz", latex=rf"{lado} = {EC._tex(otro)}")
            sin = _ordena(E.Sub(E.Mul(E.Pow(p, k), A), E.Pow(otro, k)))
            parte.regla(REGLA + "eleva", "Se eleva al cuadrado" if n == 2 else "Se eleva al cubo", latex=rf"{EC._tex(sin)} = 0", why="no se pierde ninguna solución, pero pueden aparecer otras: hay que probarlas" if n == 2 else "dos números son iguales exactamente cuando lo son sus cubos: ni se pierden ni se añaden soluciones")
            sirven = []
            for h in EC._ceros(sin, var, parte):
                if any(abs(h.valor - o.valor) < EC.NADA for o in sirven):
                    continue
                if n == 2:
                    if _en(A, var, h.exacta) < 0 or _en(p, var, h.exacta) * _en(otro, var, h.exacta) < 0:
                        parte.regla(REGLA + "sobra", "Esta no vale", latex=rf"{EC._tex(E.Sym(var))} = {EC._tex(h.exacta)}", why="ahí el lado que no lleva la raíz es negativo, y una raíz cuadrada no puede serlo" if suelta else "al sustituirla en la ecuación de partida, los dos lados salen con signos contrarios")
                        continue
                sirven.append(h)
            sirven.sort(key=lambda h: h.valor)
            soluciones = tuple(Solucion(h.exacta, float(h.valor)) for h in sirven)
    except (EC.Fuera, decimal.DecimalException):
        return None
    trace.extend(parte)
    return Resultado(soluciones, True, "coeficientes exactos")


__all__ = ["resolver"]
