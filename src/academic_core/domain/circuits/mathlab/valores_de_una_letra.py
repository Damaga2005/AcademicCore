# SPDX-License-Identifier: MIT
"""«Halla a para que…»: que una integral valga lo que se dice, o que una recta sea tangente a una curva.

Se plantea la ecuación con la letra dentro, se resuelve con la calculadora de ecuaciones y cada valor se vuelve a poner en el
problema: la integral se mide con una cuadratura y la tangencia con la función y su pendiente medida.
"""

from __future__ import annotations

import re

from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import derive_mv, laplace_inversa_parcial, mvexpr_evaluacion_especiales, mvexpr_parser, mvexpr_presentacion, mvexpr_walk
from academic_core.domain.circuits.mathlab import expresiones_ast as A
from academic_core.domain.circuits.mathlab import verify as V
from academic_core.domain.circuits.mathlab.fracciones_con_letras import presentable
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import UnsupportedError

_p, _t = mvexpr_presentacion.pretty, mvexpr_presentacion.text
_valor = mvexpr_evaluacion_especiales.valor_real


def _escrito(texto: str) -> str:
    """−π/6 y no −1/6·π, cuando se puede."""
    e = mvexpr_parser.parse(mvexpr_parser.normaliza_entrada(texto))
    try:
        return _p(presentable(e))
    except (UnsupportedError, ValueError):
        return _p(e)


def _soluciones(entrada: dict) -> list[str]:
    r = C.calcular(C.Peticion("resolver", entrada))
    if r.sello.verdict != V.VERIFIED or r.exacto is None:
        raise UnsupportedError("la ecuación que queda para la letra no me sale exacta")
    out = [str(x) for x in (r.exacto if isinstance(r.exacto, (list, tuple)) else [r.exacto])]
    if len(out) == 1 and out[0].startswith("sin solución"):
        return []
    if any("ℤ" in x for x in out):
        raise UnsupportedError("hay infinitos valores: hace falta decir entre qué números se buscan")
    return out


def _uno_solo(letra: str, *es: A.Expr) -> None:
    sobran = sorted(set().union(*(mvexpr_walk.variables(e) for e in es)) - {letra})
    if sobran:
        raise C.error("BAD_INPUT", f"además de {letra} aparece{'n' if len(sobran) > 1 else ''} {', '.join(sobran)}: hace falta un número")
    if letra not in set().union(*(mvexpr_walk.variables(e) for e in es)):
        raise C.error("BAD_INPUT", f"«{letra}» no aparece")


def integral(f: A.Expr, x: str, a: A.Expr, b: A.Expr, valor: A.Expr, letra: str, trace: Trace) -> list[tuple[str, float]]:
    """Los valores de ``letra`` con los que ∫ₐᵇ f = valor."""
    trace.metodo("letra.integral", f"Se calcula la integral con {letra} dentro y se iguala a lo que tiene que valer", why=f"al integrar, {letra} es un número fijo")
    _uno_solo(letra, *(e for e in (a, b, valor)), A.Sym(letra))
    r = C.calcular(C.Peticion("integrar", {"integrando": _t(f), "var": x, "desde": _t(a), "hasta": _t(b)}))
    if r.exacto_expr is None or r.sello.verdict != V.VERIFIED:
        raise UnsupportedError("la integral no sale exacta con la letra dentro")
    trace.regla("letra.sale", f"∫ de {_p(a)} a {_p(b)} de {_p(f)} d{x} = {_p(r.exacto_expr)}")
    if letra not in mvexpr_walk.variables(r.exacto_expr):
        raise UnsupportedError(f"la integral vale {_p(r.exacto_expr)}, sin que importe {letra}")
    trace.regla("letra.iguala", f"{_p(r.exacto_expr)} = {_p(valor)}")
    out = []
    for s in _soluciones({"ecuacion": f"{_t(r.exacto_expr)} = {_t(valor)}", "var": letra}):
        texto = s.split(" = ")[-1]
        v = _valor(mvexpr_parser.parse(mvexpr_parser.normaliza_entrada(texto)), {})
        env = {letra: v}
        medida = laplace_inversa_parcial._cuadratura(lambda u, env=env: float(_valor(f, {**env, x: u})), _valor(a, env), _valor(b, env))
        quiere = _valor(valor, env)
        if abs(medida - quiere) > 1e-7 * max(1.0, abs(quiere)):
            raise UnsupportedError("al medir la integral con el valor que sale no da lo que se pide")
        out.append((_escrito(texto), v))
    return out


def tangente(f: A.Expr, g: A.Expr, x: str, letra: str, trace: Trace) -> list[tuple[str, str, str]]:
    """(valor de la letra, x del punto, y del punto) donde las dos gráficas se tocan con la misma pendiente."""
    trace.metodo("letra.tangente", "Donde se tocan, valen lo mismo y tienen la misma pendiente", why="una recta es tangente si pasa por el punto y lleva la dirección de la curva")
    if mvexpr_walk.variables(f) | mvexpr_walk.variables(g) != {x, letra}:
        raise C.error("BAD_INPUT", f"tienen que aparecer {x} y {letra}, y ninguna letra más")
    df, dg = derive_mv.differentiate(f, x), derive_mv.differentiate(g, x)
    trace.regla("letra.sistema", f"{_p(f)} = {_p(g)}  y  {_p(df)} = {_p(dg)}")
    out = []
    for s in _soluciones({"ecuaciones": f"{_t(f)} = {_t(g)}; {_t(df)} = {_t(dg)}"}):
        datos = dict(re.findall(r"([^\W\d_]) = ([^,]+)", s))
        if set(datos) != {x, letra}:
            raise UnsupportedError("no salen valores sueltos de la letra")
        v = {k: _valor(mvexpr_parser.parse(mvexpr_parser.normaliza_entrada(t)), {}) for k, t in datos.items()}
        h = 1e-5 * max(1.0, abs(v[x]))
        pendiente = [(_valor(e, {**v, x: v[x] + h}) - _valor(e, {**v, x: v[x] - h})) / (2 * h) for e in (f, g)]
        if abs(_valor(f, v) - _valor(g, v)) > 1e-8 * max(1.0, abs(_valor(f, v))) or abs(pendiente[0] - pendiente[1]) > 1e-5 * max(1.0, abs(pendiente[0])):
            raise UnsupportedError("con el valor que sale no se tocan con la misma pendiente")
        y = mvexpr_walk.substitute(mvexpr_walk.substitute(g, letra, mvexpr_parser.parse(mvexpr_parser.normaliza_entrada(datos[letra]))), x, mvexpr_parser.parse(mvexpr_parser.normaliza_entrada(datos[x])))
        r = C.calcular(C.Peticion("simplificar", _t(y)))
        out.append((_escrito(datos[letra]), _escrito(datos[x]), _p(r.exacto_expr) if r.exacto_expr is not None else str(r.exacto)))
    return out


__all__ = ["integral", "tangente"]
