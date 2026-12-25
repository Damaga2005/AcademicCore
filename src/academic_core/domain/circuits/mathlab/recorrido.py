# SPDX-License-Identifier: MIT
"""El recorrido (o imagen) de una función: en cada tramo del dominio, entre el valor o límite más bajo y el más alto de los bordes y los extremos."""

from __future__ import annotations

import math
from fractions import Fraction

from academic_core.domain.circuits.mathlab import estudio_diferenciabilidad, limites_motor, mvexpr_evaluacion_especiales, mvexpr_parser, mvexpr_presentacion
from academic_core.domain.circuits.mathlab import expresiones_ast as A

#: (valor, cómo se escribe, si se alcanza)
Punta = tuple[float, str, bool]


def _borde(f: A.Expr, var: str, punto: str, lado: str) -> tuple[float, str] | None:
    r = limites_motor.limite(f, var, punto, lado)
    if r.expr is None or "∞" in r.valor:
        return (math.inf, "+∞") if r.valor in ("+∞", "∞") else (-math.inf, "−∞") if r.valor in ("−∞", "-∞") else None
    v = mvexpr_evaluacion_especiales.valor_real(r.expr, {})
    return None if v is None else (v, mvexpr_presentacion.pretty(estudio_diferenciabilidad._limpia(r.expr)))


def recorrido(est) -> str:
    """«» si no se puede asegurar."""
    f, var, dom = est.f, est.var, est.dominio
    if not est.completo or not (dom.completo or est.periodo) or not dom.tramos:
        return ""
    tramos = dom.tramos
    entero = len(dom.tramos) == 1 and dom.tramos[0].a is None and dom.tramos[0].b is None and not dom.puntos_aislados
    altos = []
    for p in est.extremos:
        y = mvexpr_evaluacion_especiales.valor_real(f, {var: p.x.x})
        if y is None:
            return ""
        if not p.x.exacta:
            return ""
        altos.append((p.x.x, y, mvexpr_presentacion.pretty(estudio_diferenciabilidad._limpia(p.y)) if isinstance(p.y, A.Expr) else str(p.y)))
    if est.periodo and not entero:                          # tan x, 1/sen x: los tramos de un periodo, con los extremos trasladados
        T = mvexpr_evaluacion_especiales.valor_real(mvexpr_parser.parse(est.periodo.split("=", 1)[1].split(":", 1)[0].replace("·", "*").replace("π", "pi")), {})
        tramos = [t for t in tramos if t.a is not None and t.b is not None and -1e-9 <= t.a.x < 2 * (T or 0) - 1e-9]
        if not T or dom.puntos_aislados or not tramos or max(t.b.x for t in tramos) - min(t.a.x for t in tramos) < T - 1e-9:
            return ""
        altos = [(x + k * T, y, s) for x, y, s in altos for k in range(4)]
    elif len(tramos) > 12:
        return ""
    partes: list[tuple[Punta, Punta]] = []
    for t in tramos:
        puntas: list[Punta] = [(y, s, True) for x, y, s in altos if (t.a is None or t.a.x <= x + 1e-12) and (t.b is None or x - 1e-12 <= t.b.x)]
        if not est.periodo or not entero:
            for r, cerrado, lado, inf in ((t.a, t.cerrado_a, "+", "-oo"), (t.b, t.cerrado_b, "-", "oo")):
                if r is not None and not r.exacta:
                    return ""
                b = _borde(f, var, inf, "") if r is None else _borde(f, var, mvexpr_presentacion.text(r.valor), lado)
                if b is None:
                    return ""
                puntas.append((*b, cerrado and r is not None and math.isfinite(b[0])))
        if not puntas:
            return ""
        tol = lambda a, b: a == b or abs(a - b) < 1e-9 * max(1.0, abs(a))  # noqa: E731
        bajo, alto = min(p[0] for p in puntas), max(p[0] for p in puntas)
        lo = max((p for p in puntas if tol(p[0], bajo)), key=lambda p: p[2])
        hi = max((p for p in puntas if tol(p[0], alto)), key=lambda p: p[2])
        if tol(bajo, alto):                                 # constante
            medio = mvexpr_evaluacion_especiales.valor_real(f, {var: t.medio()})
            if medio is None or not tol(medio, bajo):
                return ""
            lo = hi = (lo[0], lo[1], True)
        partes.append((lo, hi))
    for p in dom.puntos_aislados:
        y = mvexpr_evaluacion_especiales.valor_real(f, {var: p.x})
        if y is None or not p.exacta:
            return ""
        s = str(Fraction(y).limit_denominator(1000)) if abs(Fraction(y).limit_denominator(1000) - Fraction(y)) < 1e-12 else f"{y:.10g}"
        partes.append(((y, s, True), (y, s, True)))
    partes = _une(partes)
    if not _dentro(est, partes):
        return ""
    texto = " ∪ ".join("{" + a[1] + "}" if a[0] == b[0] else f"{'[' if a[2] else '('}{a[1]}, {b[1]}{']' if b[2] else ')'}" for a, b in partes)
    return "ℝ" if texto == "(−∞, +∞)" else texto


def _une(partes: list[tuple[Punta, Punta]]) -> list[tuple[Punta, Punta]]:
    partes = sorted(partes, key=lambda p: (p[0][0], not p[0][2]))
    out = [partes[0]]
    for a, b in partes[1:]:
        x, y = out[-1]
        if a[0] < y[0] - 1e-12 or abs(a[0] - y[0]) <= 1e-12 and (a[2] or y[2]) or a[0] == y[0] and math.isinf(a[0]):
            if b[0] > y[0] + 1e-12 or abs(b[0] - y[0]) <= 1e-12 and b[2]:
                y = b
            out[-1] = (x, y)
        else:
            out.append((a, b))
    return out


def _dentro(est, partes) -> bool:
    """Con muchos valores de la función: ninguno se sale."""
    xs = [k / 7 for k in range(-140, 141)] + [math.copysign(10 ** (k / 8), s) for k in range(-32, 33) for s in (1, -1)]
    mirados = 0
    for x in xs:
        if not est.dominio.contiene(x):
            continue
        y = mvexpr_evaluacion_especiales.valor_real(est.f, {est.var: x})
        if y is None or not math.isfinite(y):
            continue
        t = 1e-7 * max(1.0, abs(y))
        if not any(a[0] - t <= y <= b[0] + t for a, b in partes):
            return False
        mirados += 1
    return mirados > 0


__all__ = ["recorrido"]
