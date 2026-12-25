# SPDX-License-Identifier: MIT
"""Puntos críticos de una función de segundo grado en dos variables con letras: x² + a·x·y + y², x² + y² − 2a·x.

El gradiente es un sistema lineal, así que hay un punto y la clase depende del signo de D = f_xx·f_yy − f_xy². Los signos se dejan
escritos como condiciones sobre las letras. Se comprueba dando números a las letras y pasando cada caso por el método general, que
resuelve el sistema de otra manera.
"""

from __future__ import annotations

from fractions import Fraction

from academic_core.domain.circuits.mathlab import expresiones_ast as A
from academic_core.domain.circuits.mathlab import fracciones_con_letras as F
from academic_core.domain.circuits.mathlab import mvexpr_presentacion as pres
from academic_core.domain.circuits.mathlab import mvexpr_walk
from academic_core.domain.circuits.mathlab import polinomios_multivariables as P
from academic_core.domain.circuits.mathlab.mvexpr_evaluacion_especiales import valor_real
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import AcademicCoreError, UnsupportedError

_NUMEROS = (Fraction(1), Fraction(-1), Fraction(3), Fraction(-3), Fraction(1, 2), Fraction(-5, 2))


def _signo(p: P.Polynomial) -> int | None:
    """El signo de lo que es un número; None si lleva letras."""
    if P.is_zero(p):
        return 0
    return (1 if p[()] > 0 else -1) if set(p) == {()} else None


def _escrito(p: P.Polynomial) -> str:
    """El polinomio sin el número positivo que se puede sacar: 8 − 2a² → 4 − a²."""
    from math import gcd, lcm

    k = Fraction(gcd(*[c.numerator for c in p.values()]), lcm(*[c.denominator for c in p.values()]))
    return pres.pretty(P.ordenado(P.scale(p, 1 / k), ascendente=True))


def _siempre(p: P.Polynomial) -> int:
    """1 si todo son cuadrados con coeficiente positivo (4a², a² + b²), −1 si todos negativos; 0 si no se sabe."""
    if not all(e % 2 == 0 and not P.is_atom(n) for m in p for n, e in m):
        return 0
    return 1 if all(c > 0 for c in p.values()) else -1 if all(c < 0 for c in p.values()) else 0


def _casos(d: P.Polynomial, a: P.Polynomial, c: P.Polynomial) -> list[tuple[str, str]]:
    """[(condición, clase)] según el signo de D y, si es positivo, el de f_xx (o f_yy, que entonces tiene el mismo)."""
    sd, guia = _signo(d), c if _signo(a) is None and _signo(c) is not None else a
    sg = _signo(guia)
    fuera: list[tuple[str, str]] = []
    nunca = _siempre(d)
    if nunca and len(d) == 1:                                # −4a²·b² ≠ 0 es a·b ≠ 0
        cero = "·".join(n for n, _e in next(iter(d)))
    else:
        cero = _escrito(P.scale(d, nunca or 1))
    con_d = "" if sd else f"{cero} ≠ 0" if nunca else f"{_escrito(d)} > 0"
    if sd == 1 or sd is None and nunca >= 0:
        if sg is None and not nunca and _signo(c) is None and P.is_zero(P.add(d, P.mul(a, c), -1)):
            fuera += [(f"{_escrito(a)} {s} 0 y {_escrito(c)} {s} 0", clase) for s, clase in ((">", "mínimo relativo"), ("<", "máximo relativo"))]
        elif sg is None:
            fuera += [(" y ".join(x for x in (con_d, f"{_escrito(guia)} {s} 0") if x), clase) for s, clase in ((">", "mínimo relativo"), ("<", "máximo relativo"))]
        else:
            fuera.append((con_d, "mínimo relativo" if sg > 0 else "máximo relativo"))
    if sd == -1 or sd is None and nunca <= 0:
        fuera.append(("" if sd else f"{cero} ≠ 0" if nunca else f"{_escrito(d)} < 0", "punto de silla"))
    if sd is None and (() not in d or not nunca):
        fuera.append((f"{cero} = 0", "no hay ninguno, o hay infinitos"))
    return fuera


def criticos(f: A.Expr, x: str, y: str, trace: Trace) -> dict[str, str] | None:
    """Las filas de la respuesta, o None si no es de segundo grado en x, y."""
    from academic_core.domain.circuits.mathlab import calculo_hessiano

    letras = sorted(mvexpr_walk.variables(f) - {x, y})
    try:
        p = P.as_poly(f)
    except AcademicCoreError:
        return None
    if not letras or any(P.is_atom(n) and {x, y} & mvexpr_walk.variables(_atomo(n)) for m in p for n, _e in m):
        return None
    if max((P.mono_exp(m, x) + P.mono_exp(m, y) for m in p), default=0) != 2:
        return None

    def coef(i: int, j: int) -> P.Polynomial:
        return {tuple(q for q in m if q[0] not in (x, y)): c for m, c in p.items() if P.mono_exp(m, x) == i and P.mono_exp(m, y) == j}

    a, b, c, d, e = P.scale(coef(2, 0), 2), coef(1, 1), P.scale(coef(0, 2), 2), coef(1, 0), coef(0, 1)
    det = P.add(P.mul(a, c), P.mul(b, b), -1)
    if P.is_zero(det):
        return None
    trace.regla("mv.sistema", "Las dos derivadas parciales tienen que ser 0", after="; ".join(f"{pres.pretty(P.ordenado(g))} = 0" for g in (
        P.add(P.add(P.mul(a, P.variable(x)), P.mul(b, P.variable(y))), d), P.add(P.add(P.mul(b, P.variable(x)), P.mul(c, P.variable(y))), e))))
    arriba = P.add(P.mul(b, e), P.mul(c, d), -1), P.add(P.mul(b, d), P.mul(a, e), -1)
    punto = [F.presentable(A.Div(P.to_expr(n), P.to_expr(det))) if not P.is_zero(n) else A.Num(Fraction(0)) for n in arriba]
    escrito = f"({', '.join(pres.pretty(v) for v in punto)})"
    trace.regla("mv.punto", "Es un sistema lineal: una sola solución si D ≠ 0", after=escrito)
    trace.regla("mv.hessiano", f"D = f_xx·f_yy − f_xy² = {pres.pretty(P.ordenado(det, ascendente=True))}, con f_xx = {pres.pretty(P.ordenado(a)) if a else '0'}", why="si D > 0 es un extremo, mínimo si f_xx > 0; si D < 0, un punto de silla")
    casos = _casos(det, a, c)
    bien = 0
    for i in range(24):
        en = {v: _NUMEROS[(i * (j + 1) + j) % len(_NUMEROS)] + Fraction(i // 6, 7) for j, v in enumerate(letras)}
        vale = P.as_poly(_con(P.to_expr(det), en))
        if P.is_zero(vale):
            continue
        try:
            suyos = calculo_hessiano.puntos_criticos(_con(f, en), [x, y])
        except UnsupportedError:
            continue
        s = _signo(vale)
        # con D > 0, f_xx y f_yy tienen el mismo signo: basta mirar uno
        clase = "silla" if s < 0 else "mínimo" if (valor_real(_con(P.to_expr(a), en), {}) or 0) > 0 else "máximo"
        if len(suyos) != 1 or clase not in suyos[0][1] or any(abs(float(valor_real(u, {}) if isinstance(u, A.Expr) else u) - valor_real(_con(v, en), {})) > 1e-9 for u, v in zip(suyos[0][0], punto, strict=True)) or not any(clase in k for _q, k in casos):
            raise UnsupportedError("al poner números en las letras no sale el mismo punto")
        bien += 1
    if bien < 4:
        return None
    return {"Punto crítico": escrito} | {(f"Si {q}" if q else "Clase"): k for q, k in casos}


def _atomo(n: str) -> A.Expr:
    from academic_core.domain.circuits.mathlab import mvexpr_parser

    return mvexpr_parser.parse(P.atom_text(n))


def _con(e: A.Expr, en: dict[str, Fraction]) -> A.Expr:
    for v, k in en.items():
        e = mvexpr_walk.substitute(e, v, A.Num(k))
    return e


__all__ = ["criticos"]
