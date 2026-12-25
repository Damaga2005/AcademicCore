# SPDX-License-Identifier: MIT
"""∫ P(x)·√(ax² + bx + c) dx y ∫ P(x)/√(ax² + bx + c) dx, sin buscar: por coeficientes indeterminados.

La primitiva es Q(x)·√q + λ·∫ dx/√q, con Q un grado menor que P. Al derivar y multiplicar por √q queda P = Q′·q + Q·q′/2 + λ, que da los coeficientes de
Q de mayor a menor. (El caso con la raíz arriba es el de abajo con P·q en vez de P.)
"""

from __future__ import annotations

from fractions import Fraction

from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import UnsupportedError

_GRADO_MAX = 12


def _num(v) -> mx.Expr:
    return mx.Num(Fraction(v))


def _raiz(e: mx.Expr) -> mx.Expr | None:
    """Lo de dentro, si es una raíz cuadrada."""
    if isinstance(e, mx.Root) and e.degree == 2:
        return e.radicand
    return e.base if isinstance(e, mx.Pow) and e.exponent == _num(Fraction(1, 2)) else None


def _poly(p: list[Fraction], var: str) -> mx.Expr:
    from academic_core.domain.circuits.mathlab import polinomios_multivariables as P

    e: mx.Expr = mx.ZERO
    for i, c in enumerate(p):
        if c:
            e = mx.Add(e, mx.Mul(mx.Num(c), mx.Pow(mx.Sym(var), _num(i))))
    return P.to_expr(P.as_poly(e))


def primitiva(f: mx.Expr, var: str, trace: Trace, _profundidad: int = 0) -> mx.Expr:
    from academic_core.domain.circuits.mathlab.impropias_exactas import _coeficientes, _factores, _por, _producto
    from academic_core.domain.circuits.mathlab.valores_exactos import en_corto

    no = UnsupportedError("no es un polinomio por la raíz de un polinomio de segundo grado")
    arriba, abajo = _factores(f)
    raices = [(e, 1) for e in arriba if _raiz(e) is not None] + [(e, -1) for e in abajo if _raiz(e) is not None]
    if len(raices) != 1:
        raise no
    raiz, lado = raices[0]
    q = _coeficientes(_raiz(raiz), var)                                 # type: ignore[arg-type]
    p = _coeficientes(_por(*[e for e in arriba if e is not raiz]), var)
    k = _coeficientes(_por(*[e for e in abajo if e is not raiz]), var)
    if not q or len(q) != 3 or not p or not k or len(k) != 1 or not any(p):
        raise no
    p = [c / k[0] for c in p]
    if len(p) - 1 < (2 if not q[1] else 1) or len(p) > _GRADO_MAX:         # x·√(x² + c) y x/√(x² + c) salen de un vistazo por su cambio de variable
        raise no
    if lado > 0:
        p = _producto(p, q)
    c, b, a = q
    disc = b * b - 4 * a * c
    if not disc or a < 0 and disc < 0:
        raise no
    n = len(p) - 1
    resto, Q = list(p), [Fraction(0)] * n
    for i in range(n, 0, -1):                                            # xⁱ⁻¹ da (i − 1)a·xⁱ + a·xⁱ = i·a·xⁱ arriba del todo
        t = resto[i] / (i * a)
        Q[i - 1] = t
        resto[i] = Fraction(0)
        resto[i - 1] -= t * b * (Fraction(i - 1) + Fraction(1, 2))
        if i >= 2:
            resto[i - 2] -= t * c * (i - 1)
    lam = resto[0]
    dentro = _poly(q, var)
    R = mx.Root(2, dentro)
    x = mx.Sym(var)
    if a > 0:
        ra = en_corto(mx.Root(2, mx.Num(a)))
        # ln|√a·√q + a·x + b/2|/√a, con a = 1 en la forma de siempre
        interior = mx.Add(R if ra == mx.ONE else _por(ra, R), x if a == 1 else mx.Mul(mx.Num(a), x))
        if b:
            interior = mx.Add(interior, mx.Num(b / 2))
        suelta = mx.Call("ln", (mx.Call("abs", (interior,)),))
        suelta = suelta if ra == mx.ONE else mx.Div(suelta, ra)
    else:
        ra = en_corto(mx.Root(2, mx.Num(-a)))
        suelta = mx.Call("asin", (mx.Div(_poly([-b, -2 * a], var), en_corto(mx.Root(2, mx.Num(disc)))),))
        suelta = suelta if ra == mx.ONE else mx.Div(suelta, ra)
    F: mx.Expr = mx.Mul(_poly(Q, var), R)
    if lam:
        F = mx.Add(F, mx.Mul(mx.Num(lam), suelta) if lam != 1 else suelta)
    trace.regla("integral.raiz_segundo_grado", f"∫ = Q({var})·√({mx.pretty(dentro)}) + λ·∫ d{var}/√({mx.pretty(dentro)}), con Q = {mx.pretty(_poly(Q, var))} y λ = {mx.pretty(mx.Num(lam))}",
                why="coeficientes indeterminados: se deriva esa forma, se multiplica por la raíz y se igualan los coeficientes")
    return F


__all__ = ["primitiva"]
