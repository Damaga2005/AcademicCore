# SPDX-License-Identifier: MIT
"""«Halla a para que el área entre y = a·x² e y = x sea 6»: el valor de una letra que da un área.

Los cortes salen con la letra dentro. Tiene que haber dos o tres; cada valor que sale se comprueba midiendo el área con decimales.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import cuasipolinomios, laplace_inversa_parcial, mvexpr_parser, mvexpr_walk
from academic_core.domain.circuits.mathlab import expresiones_ast as A
from academic_core.domain.circuits.mathlab import verify as V
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.domain.circuits.mathlab.valores_de_una_letra import _escrito, _p, _soluciones, _t, _uno_solo, _valor
from academic_core.errors import UnsupportedError


def _cortes(d: A.Expr, x: str) -> list[A.Expr]:
    r = C.calcular(C.Peticion("resolver", {"ecuacion": f"{_t(d)} = 0", "var": x}))
    if r.sello.verdict != V.VERIFIED or not isinstance(r.exacto, (list, tuple)):
        raise UnsupportedError("no se han podido hallar los cortes con la letra dentro")
    out = []
    for s in map(str, r.exacto):
        if s.startswith("sin solución"):
            continue
        if "∈" in s or "±" in s:
            raise UnsupportedError("los cortes no son dos puntos sueltos")
        out.append(mvexpr_parser.parse(mvexpr_parser.normaliza_entrada(s.split(" = ")[-1].split(" ≈ ")[0])))
    return out


def halla(f: A.Expr, g: A.Expr, x: str, area: A.Expr, letra: str, trace: Trace, positiva: bool = False) -> list[tuple[str, float]]:
    """Los valores de ``letra`` con los que el área entre f y g (entre sus cortes) vale ``area``."""
    _uno_solo(letra, area, A.Sym(letra))
    d = cuasipolinomios.limpio(A.Sub(f, g))
    if mvexpr_walk.variables(d) != {x, letra}:
        raise C.error("BAD_INPUT", f"tienen que aparecer {x} y {letra}, y ninguna letra más")
    quiere = _valor(area, {})
    if quiere is None or quiere <= 0:
        raise C.error("BAD_INPUT", "el área tiene que ser un número positivo")
    trace.metodo("letra.area", f"Se calcula el área con {letra} dentro y se iguala a lo que tiene que valer", why="el área es la integral de la diferencia entre los cortes, sin el signo")
    cortes = _cortes(d, x)
    if len(cortes) not in (2, 3):
        raise UnsupportedError(f"las dos curvas se cortan en {len(cortes)} puntos, y aquí hacen falta 2 o 3")
    trace.regla("letra.cortes", "Se cortan en " + ", ".join(f"{x} = {_p(q)}" for q in cortes))
    r = C.calcular(C.Peticion("primitiva", {"expr": _t(d), "var": x}))
    if r.exacto_expr is None or r.sello.verdict != V.VERIFIED:
        raise UnsupportedError("la primitiva no sale con una fórmula")
    F = r.exacto_expr
    trace.regla("letra.primitiva", f"Primitiva de {_p(d)}", after=_p(F))
    en_corte = [mvexpr_walk.substitute(F, x, q) for q in cortes]
    # con tres cortes no se sabe cuál queda en medio: se prueban los tres, y con cada uno los signos de los dos trozos; medir decide
    formas = [[(0, 1)]] if len(cortes) == 2 else [[(p, m), (m, q)] for p, m, q in ((0, 1, 2), (1, 0, 2), (0, 2, 1))]
    out: list[tuple[str, float]] = []
    vistas: set[str] = set()
    for forma in formas:
        trozos = [_corto(A.Sub(en_corte[q], en_corte[p]), letra) for p, q in forma]
        for signos in ([(1,), (-1,)] if len(trozos) == 1 else [(1, 1), (1, -1), (-1, 1), (-1, -1)]):
            con_signo = [t if k > 0 else A.Neg(t) for t, k in zip(trozos, signos, strict=True)]
            suma = con_signo[0] if len(con_signo) == 1 else _corto(A.Add(*con_signo), letra)
            if letra not in mvexpr_walk.variables(suma) or _t(suma) in vistas:
                continue
            vistas.add(_t(suma))
            nuevas = _con(suma, d, x, cortes, area, quiere, letra, estricto=len(cortes) == 2)
            nuevas = [(t, v) for t, v in nuevas if not (positiva and v <= 0) and not any(abs(v - w) < 1e-9 for _s, w in out)]
            if nuevas or len(cortes) == 2:
                trace.regla("letra.iguala", f"{_p(suma)} = {_p(area)}", after=" o ".join(f"{letra} = {t}" for t, _v in nuevas), why="la integral, con el signo que la hace positiva")
            out += nuevas
    if not vistas:
        raise UnsupportedError(f"el área no depende de {letra}")
    return sorted(out, key=lambda s: s[1])


def _corto(e: A.Expr, letra: str) -> A.Expr:
    """La misma cuenta más corta, si se comprueba que vale lo mismo."""
    e = cuasipolinomios.limpio(e)
    r = C.calcular(C.Peticion("simplificar", _t(e)))
    return r.exacto_expr if r.exacto_expr is not None and all(_cerca(e, r.exacto_expr, {letra: v}) for v in (0.7, 1.9, 5.3, -2.3)) else e


def _con(suma: A.Expr, d: A.Expr, x: str, cortes: list[A.Expr], area: A.Expr, quiere: float, letra: str, estricto: bool) -> list[tuple[str, float]]:
    out: list[tuple[str, float]] = []
    for t in _soluciones({"ecuacion": f"{_t(suma)} = {_t(area)}", "var": letra}):
        texto = t.split(" = ")[-1].split(" ≈ ")[0]
        v = _valor(mvexpr_parser.parse(mvexpr_parser.normaliza_entrada(texto)), {})
        env = {letra: v}
        en = [None if v is None else _valor(q, env) for q in cortes]
        if v is None or any(q is None for q in en):
            continue
        medida = laplace_inversa_parcial._cuadratura(lambda u, env=env: abs(float(_valor(d, {**env, x: u}))), min(en), max(en))
        if abs(medida - quiere) <= 1e-5 * max(1.0, quiere):
            out.append((_escrito(texto), v))
        elif estricto:
            raise UnsupportedError("al medir el área con el valor que sale no da lo que se pide")
    return out


def otro_extremo(f: A.Expr, g: A.Expr, x: str, recta: str, trace: Trace) -> dict[str, str]:
    """Con una sola recta vertical, el recinto se cierra donde se cortan las curvas; tiene que haber un único corte fuera de la recta."""
    v = _valor(mvexpr_parser.parse(mvexpr_parser.normaliza_entrada(recta)), {})
    if v is None:
        raise C.error("BAD_INPUT", "di entre qué valores va")
    cortes = [(q, w) for q in _cortes(cuasipolinomios.limpio(A.Sub(f, g)), x) if (w := _valor(q, {})) is not None and abs(w - v) > 1e-9]
    if len(cortes) != 1:
        raise C.error("BAD_INPUT", f"con {x} = {recta} y {len(cortes)} cortes no se sabe qué recinto es: di entre qué valores va")
    q, w = cortes[0]
    trace.regla("area.corte", f"Las curvas se cortan en {x} = {_p(q)}: ahí se cierra el recinto")
    return {"a": _t(q), "b": recta} if w < v else {"a": recta, "b": _t(q)}


def _cerca(a: A.Expr, b: A.Expr, en: dict[str, float]) -> bool:
    v, w = _valor(a, en), _valor(b, en)
    return v is None and w is None or v is not None and w is not None and abs(v - w) < 1e-8 * (1 + abs(v))


__all__ = ["halla", "otro_extremo"]
