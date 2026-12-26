# SPDX-License-Identifier: MIT
"""Curvatura, radio y centro de la circunferencia osculatriz de una curva plana, y curvatura y torsión de una en el espacio."""

from __future__ import annotations

from fractions import Fraction

from academic_core.domain.circuits.mathlab import calculo_extra, limites_pliega_tasas, mvexpr_evaluacion_especiales, mvexpr_presentacion, mvexpr_walk
from academic_core.domain.circuits.mathlab import expresiones_ast as A
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import ValidationError


def _limpio(e: A.Expr) -> A.Expr:
    from academic_core.domain.circuits.mathlab import valores_exactos

    try:
        e = limites_pliega_tasas._limpio(e)
    except Exception:  # noqa: BLE001 - se queda como estaba
        pass
    return valores_exactos.en_corto(e)


def _punto(u: list[A.Expr], v: list[A.Expr]) -> A.Expr:
    total: A.Expr = A.Num(Fraction(0))
    for x, y in zip(u, v, strict=True):
        total = A.Add(total, A.Mul(x, y))
    return _limpio(total)


def _cruz(u: list[A.Expr], v: list[A.Expr]) -> list[A.Expr]:
    return [_limpio(A.Sub(A.Mul(u[i], v[j]), A.Mul(u[j], v[i]))) for i, j in ((1, 2), (2, 0), (0, 1))]


def _v(e: A.Expr, t: str | None = None, x: float = 0.0) -> float | None:
    return mvexpr_evaluacion_especiales.valor_real(e, {t: x} if t else {})


def calcula(r: list[A.Expr], t: str, t0: A.Expr | None, trace: Trace) -> dict[str, A.Expr | str]:
    """En t0, o como fórmula si no se da."""
    if len(r) not in (2, 3):
        raise ValidationError("BAD_INPUT: la curva lleva dos o tres componentes")
    plana = len(r) == 2
    d1 = [calculo_extra._d(x, t) for x in r]
    d2 = [calculo_extra._d(x, t) for x in d1]
    d3 = [] if plana else [calculo_extra._d(x, t) for x in d2]
    trace.metodo("curvatura.formula", "κ = |x′·y″ − y′·x″|/(x′² + y′²)^(3/2)" if plana else "κ = |r′ × r″|/|r′|³ y τ = (r′ × r″)·r‴/|r′ × r″|²", why="mide cuánto gira la tangente por cada unidad de longitud; no depende de cómo se recorra la curva")

    def en(e: A.Expr) -> A.Expr:
        return e if t0 is None else _limpio(mvexpr_walk.substitute(e, t, t0))

    def fila(que: str, v: list[A.Expr]) -> None:
        trace.regla("curvatura.derivadas", f"{que} = ({', '.join(mvexpr_presentacion.pretty(x) for x in v)})")
    fila("r′", d1)
    fila("r″", d2)
    u, w, p = [en(x) for x in d1], [en(x) for x in d2], [en(x) for x in r]
    v2 = _punto(u, u)
    if t0 is not None and not (_v(v2) or 0) > 0:
        raise ValidationError("BAD_INPUT: ahí r′ = 0 o no existe: la curvatura no está definida")
    velocidad = A.Pow(v2, A.Num(Fraction(3, 2)))
    if not plana:
        c = _cruz(u, w)
        c2 = _punto(c, c)
        k = _limpio(A.Div(A.Root(2, c2), velocidad))
        out: dict[str, A.Expr | str] = {"Curvatura": k}
        if t0 is None or (_v(c2) or 0) > 0:
            tau = _limpio(A.Div(_punto(c, [en(x) for x in d3]), c2))
            out["Torsión"] = tau
            if _comprueba_nula(tau):
                out["Es plana"] = "sí: la torsión es 0"
        return _con_radio(out, k, t0)
    s = _limpio(A.Sub(A.Mul(u[0], w[1]), A.Mul(u[1], w[0])))
    signo = _v(s) if t0 is not None else None
    arriba = A.Call("abs", (s,)) if t0 is None and mvexpr_walk.variables(s) else A.Neg(s) if (signo if signo is not None else _v(s) or 0) < 0 else s
    k = _limpio(A.Div(arriba, velocidad))
    out = _con_radio({"Curvatura": k}, k, t0)
    if t0 is not None and signo:
        factor = _limpio(A.Div(v2, s))
        centro = [_limpio(A.Sub(p[0], A.Mul(u[1], factor))), _limpio(A.Add(p[1], A.Mul(u[0], factor)))]
        out["Centro de curvatura"] = "(" + ", ".join(mvexpr_presentacion.pretty(x) for x in centro) + ")"
        a, b, R = (_v(centro[0]), _v(centro[1]), 1 / (_v(k) or 1))
        x0, y0 = _v(p[0]), _v(p[1])
        if None in (a, b, x0, y0) or abs(((a - x0) ** 2 + (b - y0) ** 2) ** 0.5 - R) > 1e-7 * max(1.0, R):
            raise ValidationError("DISCREPANT: el centro no está a un radio del punto")
    return out


def _comprueba_nula(e: A.Expr) -> bool:
    return isinstance(e, A.Num) and e.value == 0


def _con_radio(out: dict, k: A.Expr, t0: A.Expr | None) -> dict:
    if t0 is None:
        return out
    v = _v(k)
    out["Radio de curvatura"] = "infinito: ahí no se curva" if not v else _limpio(A.Div(A.Num(Fraction(1)), k))
    return out


def por_puntos(r: list[A.Expr], t: str, x0: float) -> float | None:
    """La curvatura de otra manera: el radio de la circunferencia por tres puntos muy juntos."""
    h = 1e-3 * max(1.0, abs(x0))
    P = [[_v(c, t, x0 + s * h) for c in r] for s in (-1, 0, 1)]
    if any(x is None for p in P for x in p):
        return None

    def largo(a, b) -> float:
        return sum((x - y) ** 2 for x, y in zip(a, b, strict=True)) ** 0.5
    a, b, c = largo(P[0], P[1]), largo(P[1], P[2]), largo(P[0], P[2])
    u, w = [x - y for x, y in zip(P[1], P[0], strict=True)], [x - y for x, y in zip(P[2], P[0], strict=True)]
    uu, ww, uw = sum(x * x for x in u), sum(x * x for x in w), sum(x * y for x, y in zip(u, w, strict=True))
    return 2 * max(uu * ww - uw * uw, 0.0) ** 0.5 / (a * b * c) if a * b * c else None


__all__ = ["calcula", "por_puntos"]
