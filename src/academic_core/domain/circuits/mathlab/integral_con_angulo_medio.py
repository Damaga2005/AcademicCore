# SPDX-License-Identifier: MIT
"""Integrales definidas cuya primitiva lleva tan(x/2): ∫₀^{2π} dx/(2 + cos x) = 2π/√3.

El cambio t = tan(x/2) da una primitiva buena en cada tramo entre dos múltiplos impares de π, pero tan(π/2) no existe: no se puede poner
π en ella. Aquí el intervalo se parte en esos puntos y en cada uno se toma el límite de la primitiva, con t → +∞ por la izquierda y
t → −∞ por la derecha. El total se compara con una cuadratura que no usa la primitiva.
"""

from __future__ import annotations

import math
from fractions import Fraction

from academic_core.domain.circuits.mathlab import precondiciones_barrow as K
from academic_core.domain.circuits.mathlab import limites_motor
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab.cuasipolinomios import limpio
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import AcademicCoreError

_T = "T"
_MAXIMO = 40


def _veces_pi(e: mx.Expr) -> Fraction | None:
    """q si e = q·π, exacto."""
    from academic_core.domain.circuits.mathlab import polinomios_multivariables as P

    if mx.exact_value(e) == 0:
        return Fraction(0)
    try:
        p = {m: c for m, c in P.as_poly(_pi_a_letra(e)).items() if c}
    except AcademicCoreError:
        return None
    return Fraction(next(iter(p.values()))) if len(p) == 1 and next(iter(p)) == (("P", 1),) else None


def _pi_a_letra(e: mx.Expr) -> mx.Expr:
    if isinstance(e, mx.Const) and e.name == "pi":
        return mx.Sym("P")
    if isinstance(e, (mx.Add, mx.Sub, mx.Mul, mx.Div)):
        return type(e)(_pi_a_letra(e.left), _pi_a_letra(e.right))
    return mx.Neg(_pi_a_letra(e.arg)) if isinstance(e, mx.Neg) else e


def _con_t(e: mx.Expr, var: str, ritmos: set[Fraction]) -> mx.Expr:
    """tan(c·x) por T; en ``ritmos`` queda qué c hay."""
    from academic_core.domain.circuits.mathlab import raices

    if isinstance(e, mx.Call):
        if e.name == "tan" and len(e.args) == 1:
            p = raices._polinomio_de(e.args[0], var)
            if p is not None and len(p) == 2 and p[0] == 0 and p[1] > 0:
                ritmos.add(Fraction(p[1]))
                return mx.Sym(_T)
        return mx.Call(e.name, tuple(_con_t(a, var, ritmos) for a in e.args))
    if isinstance(e, (mx.Add, mx.Sub, mx.Mul, mx.Div)):
        return type(e)(_con_t(e.left, var, ritmos), _con_t(e.right, var, ritmos))
    if isinstance(e, mx.Pow):
        return mx.Pow(_con_t(e.base, var, ritmos), _con_t(e.exponent, var, ritmos))
    if isinstance(e, mx.Neg):
        return mx.Neg(_con_t(e.arg, var, ritmos))
    return mx.Root(e.degree, _con_t(e.radicand, var, ritmos)) if isinstance(e, mx.Root) else e


def valor(f: mx.Expr, F: mx.Expr, var: str, bajo: mx.Expr, alto: mx.Expr, trace: Trace) -> tuple[mx.Expr, float] | None:
    """(exacto, decimal) si entre los extremos, o en ellos, hay algún punto en que tan(c·x) no existe; None si no hace falta o no sale."""
    a, b = (mx.valor_real(e, {}) for e in (bajo, alto))
    if a is None or b is None or not a < b:
        return None
    ritmos: set[Fraction] = set()
    G = _con_t(F, var, ritmos)
    if len(ritmos) != 1:
        return None
    c = ritmos.pop()
    # tan(c·x) no existe en x = (k + ½)·π/c
    k0, k1 = math.floor(a * c / math.pi - 0.5) - 1, math.ceil(b * c / math.pi - 0.5) + 1
    if k1 - k0 > _MAXIMO:
        return None
    qa, qb = _veces_pi(bajo), _veces_pi(alto)
    cortes: list[tuple[Fraction, bool, bool]] = []                        # (x/π, es el extremo de abajo, es el de arriba)
    for k in range(k0, k1 + 1):
        q = (Fraction(k) + Fraction(1, 2)) / c
        x = float(q) * math.pi
        if q in (qa, qb):
            cortes.append((q, q == qa, q == qb))
        elif min(abs(x - a), abs(x - b)) < 1e-9:
            return None                                                     # demasiado cerca para saber de qué lado cae
        elif a < x < b:
            cortes.append((q, False, False))
    if not cortes:
        return None

    def pi_por(q: Fraction) -> mx.Expr:
        return limpio(mx.Mul(mx.Num(q), mx.PI))

    def hacia(q: Fraction, por_la_izquierda: bool) -> mx.Expr:
        g = mx.substitute(G, var, pi_por(q))
        if _T not in mx.variables(g):
            return g
        r = limites_motor.limite(g, _T, "oo" if por_la_izquierda else "-oo", "")
        if r.expr is None or r.laterales:
            raise ValueError
        return r.expr

    try:
        total: mx.Expr = mx.Num(Fraction(0))
        if not cortes[0][1]:
            total = mx.Sub(total, mx.substitute(F, var, bajo))
        for q, abajo, arriba in cortes:
            if not abajo:
                total = mx.Add(total, hacia(q, True))
            if not arriba:
                total = mx.Sub(total, hacia(q, False))
        if not cortes[-1][2]:
            total = mx.Add(total, mx.substitute(F, var, alto))
        exacto = _corto(total)
        v = mx.valor_real(exacto, {})
        medido = K.cuadratura(f, var, a, b)
    except (AcademicCoreError, ArithmeticError, ValueError, TypeError):
        return None
    if v is None or medido is None or abs(v - medido[0]) > max(1e-9 * max(1.0, abs(v)), 100 * medido[1]) or medido[1] > 1e-6:
        return None
    donde = ", ".join(mx.pretty(pi_por(q)) for q, _a, _b in cortes)
    trace.regla("integral.angulo_medio", f"La primitiva lleva tan({mx.pretty(limpio(mx.Mul(mx.Num(c), mx.Sym(var))))}), que no existe en {var} = {donde}: ahí se parte el intervalo y se toma el límite",
                before=mx.text(F), after=mx.text(exacto), why="por la izquierda la tangente tiende a +∞ y por la derecha a −∞; cada arcotangente tiende a π/2 o a −π/2")
    trace.verificacion("integral.cuadratura", f"Cuadratura de Gauss–Kronrod, sin la primitiva: {medido[0]:.12g}", why="segundo camino")
    return exacto, float(v)


def _impares(e: mx.Expr) -> mx.Expr:
    """arctan(−u) = −arctan(u), con el signo delante del producto."""
    if isinstance(e, mx.Call):
        u = e.args[0] if len(e.args) == 1 else None
        if e.name == "atan" and isinstance(u, mx.Neg):
            return mx.Neg(mx.Call("atan", (u.arg,)))
        if e.name == "atan" and isinstance(u, mx.Mul) and isinstance(u.left, mx.Num) and u.left.value < 0:
            return mx.Neg(mx.Call("atan", (mx.Mul(mx.Num(-u.left.value), u.right),)))
        return e
    if isinstance(e, mx.Neg):
        u = _impares(e.arg)
        return u.arg if isinstance(u, mx.Neg) else mx.Neg(u)
    if isinstance(e, (mx.Mul, mx.Div)):
        u, v = _impares(e.left), _impares(e.right)
        signo = isinstance(u, mx.Neg) != isinstance(v, mx.Neg)
        r = type(e)(u.arg if isinstance(u, mx.Neg) else u, v.arg if isinstance(v, mx.Neg) else v)
        return mx.Neg(r) if signo else r
    if isinstance(e, (mx.Add, mx.Sub)):
        u, v = _impares(e.left), _impares(e.right)
        if isinstance(v, mx.Neg):
            return (mx.Sub if isinstance(e, mx.Add) else mx.Add)(u, v.arg)
        return type(e)(u, v)
    return e


def _corto(e: mx.Expr) -> mx.Expr:
    from academic_core.domain.circuits.mathlab import polinomios_multivariables as P
    from academic_core.domain.circuits.mathlab import trig_motor_reglas
    from academic_core.domain.circuits.mathlab.calculadoras_base import pliega_constante

    def sin_ceros(n: mx.Expr) -> mx.Expr:
        """0/(2√3), 0·a y arctan(0) son 0."""
        if isinstance(n, mx.Call):
            args = tuple(sin_ceros(v) for v in n.args)
            return mx.ZERO if n.name in ("atan", "sin", "tan") and args == (mx.ZERO,) else mx.Call(n.name, args)
        if isinstance(n, mx.Neg):
            u = sin_ceros(n.arg)
            return u if u == mx.ZERO else mx.Neg(u)
        if isinstance(n, (mx.Add, mx.Sub, mx.Mul, mx.Div)):
            u, v = sin_ceros(n.left), sin_ceros(n.right)
            if u == mx.ZERO and isinstance(n, (mx.Mul, mx.Div)) or v == mx.ZERO and isinstance(n, mx.Mul):
                return mx.ZERO
            return type(n)(u, v)
        return n

    salen = [limpio(sin_ceros(limpio(e)))]
    for prueba in (lambda: trig_motor_reglas.simplify(P.to_expr(P.as_poly(pliega_constante(salen[0])))), lambda: limpio(P.to_expr(P.as_poly(salen[0])))):
        try:
            salen.append(limpio(sin_ceros(prueba())))
        except (AcademicCoreError, ArithmeticError, ValueError, TypeError):
            continue
    from academic_core.domain.circuits.mathlab.calculadoras_limites import _signos_limpios

    try:
        salen.append(limpio(_signos_limpios(_impares(salen[0]))))
    except (AcademicCoreError, ArithmeticError, ValueError, TypeError):
        pass
    return min(salen, key=lambda s: len(mx.text(s)))


__all__ = ["valor"]
