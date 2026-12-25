# SPDX-License-Identifier: MIT
"""∫ dx/(1 + sen²x) con t = tan x.

Si al cambiar a la vez el signo del seno y el del coseno el integrando se queda igual, basta t = tan x en vez de t = tan(x/2):
sen²x = t²/(1 + t²), cos²x = 1/(1 + t²), sen x·cos x = t/(1 + t²) y dx = dt/(1 + t²). Quedan polinomios de la mitad de grado.
"""

from __future__ import annotations

from fractions import Fraction

from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import UnsupportedError

_S, _C, _T = "S_", "C_", "T_"


def _a_letras(e: mx.Expr, angulos: list[mx.Expr]) -> mx.Expr:
    if isinstance(e, mx.Call) and e.name in ("sin", "cos") and len(e.args) == 1:
        angulos.append(e.args[0])
        return mx.Sym(_S if e.name == "sin" else _C)
    if isinstance(e, (mx.Add, mx.Sub, mx.Mul, mx.Div)):
        return type(e)(_a_letras(e.left, angulos), _a_letras(e.right, angulos))
    if isinstance(e, mx.Pow):
        return mx.Pow(_a_letras(e.base, angulos), e.exponent)
    return mx.Neg(_a_letras(e.arg, angulos)) if isinstance(e, mx.Neg) else e


def primitiva(f: mx.Expr, var: str, trace: Trace, _profundidad: int = 0) -> mx.Expr:
    from academic_core.domain.circuits.mathlab import multiple as MI
    from academic_core.domain.circuits.mathlab import polinomios_multivariables as P
    from academic_core.domain.circuits.mathlab import raices

    no = UnsupportedError("no es del tipo t = tan x")
    if not isinstance(f, mx.Div):
        raise no
    angulos: list[mx.Expr] = []
    e = _a_letras(f, angulos)
    if not angulos or any(a != angulos[0] for a in angulos) or mx.variables(e) - {_S, _C}:
        raise no
    p = raices._polinomio_de(angulos[0], var)
    if p is None or len(p) != 2:
        raise no
    arriba, abajo = ({m: c for m, c in P.as_poly(q).items() if c} for q in (e.left, e.right))
    paridad = {sum(k for _v, k in m) % 2 for q in (arriba, abajo) for m in q}
    if any(v not in (_S, _C) or Fraction(k).denominator != 1 for q in (arriba, abajo) for m in q for v, k in m) or len(paridad) != 1:
        raise no
    extra = paridad.pop()                                               # con todos los grados impares, se multiplica arriba y abajo por cos x
    grado = max((sum(k for _v, k in m) + extra) // 2 for q in (arriba, abajo) for m in q)
    t = mx.Sym(_T)
    uno_t2 = mx.Add(mx.ONE, mx.Pow(t, mx.Num(Fraction(2))))

    def en_t(q: dict) -> mx.Expr:                                       # Σ c·tⁱ·cos^(i+j), multiplicado por (1 + t²)^grado
        suma: mx.Expr = mx.ZERO
        for m, c in q.items():
            g = dict(m)
            suma = mx.Add(suma, mx.Mul(mx.Num(Fraction(c)), mx.Mul(mx.Pow(t, mx.Num(Fraction(g.get(_S, 0)))),
                                                                    mx.Pow(uno_t2, mx.Num(Fraction(grado - (sum(g.values()) + extra) // 2))))))
        return P.to_expr(P.as_poly(suma))

    racional = mx.Div(en_t(arriba), P.to_expr(P.as_poly(mx.Mul(en_t(abajo), uno_t2))))
    G = MI.primitiva(racional, _T, Trace())
    F = mx.substitute(G, _T, mx.Call("tan", (angulos[0],)))
    trace.regla("integral.tangente", f"Cambio t = tan({mx.pretty(angulos[0])}): queda ∫ {mx.pretty(mx.substitute(racional, _T, mx.Sym('t')))} dt",
                why="el integrando no cambia si se cambian a la vez los signos del seno y del coseno: sen² = t²/(1 + t²), cos² = 1/(1 + t²)")
    return mx.Div(F, mx.Num(Fraction(p[1]))) if p[1] != 1 else F


__all__ = ["primitiva"]
