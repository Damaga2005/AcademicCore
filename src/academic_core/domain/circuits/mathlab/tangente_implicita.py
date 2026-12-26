# SPDX-License-Identifier: MIT
"""Recta tangente y normal a una curva F(x, y) = 0 en uno de sus puntos, con el gradiente: x² + y² = 25 en (3, 4)."""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import calculo_hessiano, mvexpr_evaluacion_especiales, mvexpr_parser, mvexpr_presentacion, mvexpr_valor_exacto, mvexpr_walk, valores_exactos
from academic_core.domain.circuits.mathlab import expresiones_ast as A
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import UnsupportedError, ValidationError


def _corto(e: A.Expr) -> A.Expr:
    e = valores_exactos.en_corto(e)
    q = mvexpr_valor_exacto.exact_value(e)
    return e if q is None else A.Num(q)


def _en(e: A.Expr, x: str, y: str, p: tuple[A.Expr, A.Expr]) -> A.Expr:
    return _corto(mvexpr_walk.substitute(mvexpr_walk.substitute(e, x, p[0]), y, p[1]))


def _cero(e: A.Expr) -> bool:
    return isinstance(e, A.Num) and e.value == 0


def _valor(e: A.Expr) -> float:
    v = mvexpr_evaluacion_especiales.valor_real(e, {})
    if v is None:
        raise ValidationError(f"BAD_INPUT: {mvexpr_presentacion.pretty(e)} no tiene valor en ese punto")
    return v


def _recta(a: A.Expr, b: A.Expr, x: str, y: str, p: tuple[A.Expr, A.Expr]) -> str:
    """a·(x − x₀) + b·(y − y₀) = 0, despejada."""
    escribe = lambda e: mvexpr_presentacion.pretty(_corto(e))  # noqa: E731
    if _cero(b):
        return f"{x} = {escribe(p[0])}"
    m = _corto(A.Neg(A.Div(a, b)))
    n = _corto(A.Sub(p[1], A.Mul(m, p[0])))
    if _cero(m):
        return f"{y} = {escribe(n)}"
    q = abs(m.value) if isinstance(m, A.Num) else None
    recta = A.Mul(m, A.Sym(x)) if q is None else A.Sym(x) if q == 1 else A.Mul(A.Num(q), A.Sym(x))
    recta = A.Neg(recta) if q is not None and m.value < 0 else recta
    if _cero(n):
        return f"{y} = {mvexpr_presentacion.pretty(recta)}"
    menos = isinstance(n, A.Neg) or isinstance(n, A.Num) and n.value < 0
    suelto = (n.arg if isinstance(n, A.Neg) else A.Num(-n.value)) if menos else n
    return f"{y} = {mvexpr_presentacion.pretty(A.Sub(recta, suelto) if menos else A.Add(recta, suelto))}"


def rectas(F: A.Expr, x: str, y: str, punto: object, trace: Trace) -> dict[str, str]:
    if not isinstance(punto, (list, tuple)) or len(punto) != 2:
        raise ValidationError("BAD_INPUT: el punto son dos números, (x, y)")
    if sobran := mvexpr_walk.variables(F) - {x, y}:
        raise ValidationError(f"BAD_INPUT: la curva solo puede llevar {x} e {y}; sobra {', '.join(sorted(sobran))}")
    p = tuple(mvexpr_parser.parse(str(c)) for c in punto)
    if any(mvexpr_walk.variables(c) for c in p):
        raise ValidationError("BAD_INPUT: el punto tiene que ser de números")
    aqui = _en(F, x, y, p)
    donde = f"({', '.join(mvexpr_presentacion.pretty(c) for c in p)})"
    if not _cero(aqui):
        if abs(_valor(aqui)) > 1e-9:
            raise ValidationError(f"BAD_INPUT: {donde} no está en la curva: al ponerlo en ella no se cumple la igualdad")
        raise UnsupportedError(f"UNSUPPORTED: no se ha podido demostrar que {donde} esté en la curva")
    trace.metodo("tangente.gradiente", "La recta tangente es perpendicular al gradiente de la curva", why="a lo largo de la curva F no cambia, así que el gradiente no apunta en esa dirección")
    a, b = (_en(calculo_hessiano._d(F, v, trace), x, y, p) for v in (x, y))
    va, vb = _valor(a), _valor(b)
    trace.regla("tangente.valor", f"En {donde} el gradiente vale ({mvexpr_presentacion.pretty(a)}, {mvexpr_presentacion.pretty(b)})")
    if _cero(a) and _cero(b):
        raise UnsupportedError(f"UNSUPPORTED: en {donde} el gradiente es 0: la curva puede cruzarse o hacer un pico, y no hay una sola tangente segura")
    if abs(va) < 1e-9 and not _cero(a) or abs(vb) < 1e-9 and not _cero(b):
        raise UnsupportedError("UNSUPPORTED: una derivada parcial no se sabe si es 0 exacto")
    escrito = [mvexpr_presentacion.pretty(k) for k in (a, b, *p)]
    trace.regla("tangente.recta", f"({escrito[0]})·({x} − ({escrito[2]})) + ({escrito[1]})·({y} − ({escrito[3]})) = 0, es decir, {_recta(a, b, x, y, p)}", why="los puntos de la recta son los que se alejan del punto en perpendicular al gradiente; la normal va en la dirección del gradiente")
    # comprobación aparte: al avanzar h por la tangente, F crece como h², no como h
    x0, y0 = map(_valor, p)
    largo = (va * va + vb * vb) ** 0.5
    for h in (1e-4, -1e-4):
        v = mvexpr_evaluacion_especiales.valor_real(F, {x: x0 - vb / largo * h, y: y0 + va / largo * h})
        if v is not None and abs(v) > 1e-2 * abs(h) * largo:
            raise ValidationError("DISCREPANT: la recta no toca la curva como una tangente")
    trace.verificacion("tangente.contacto", "avanzando por la recta, la curva se separa mucho más despacio que la distancia recorrida")
    fuera = {"Recta tangente": _recta(a, b, x, y, p), "Recta normal": _recta(A.Neg(b), a, x, y, p)}
    if not _cero(b):
        fuera["Pendiente"] = mvexpr_presentacion.pretty(_corto(A.Neg(A.Div(a, b))))
    return fuera


__all__ = ["rectas"]
