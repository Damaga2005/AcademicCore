# SPDX-License-Identifier: MIT
"""Problemas de máximos y mínimos con una cantidad que optimizar y datos que la atan: se despeja, se sustituye y se deriva.

Las letras son medidas (positivas) salvo que se diga otra cosa. El punto que sale se compara con muchos otros que cumplen los datos;
si alguno lo mejora, no hay máximo (o mínimo) y se dice.
"""

from __future__ import annotations

import math
import re

from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import derive_mv, mvexpr_evaluacion_especiales, mvexpr_parser, mvexpr_presentacion, mvexpr_walk
from academic_core.domain.circuits.mathlab import expresiones_ast as A
from academic_core.domain.circuits.mathlab import verify as V
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.domain.circuits.mathlab.valores_de_una_letra import _escrito, _soluciones, por_potencias
from academic_core.errors import AcademicCoreError, UnsupportedError

_p, _t = mvexpr_presentacion.pretty, mvexpr_presentacion.text


def _lee(texto: str) -> A.Expr:
    return mvexpr_parser.parse(mvexpr_parser.normaliza_entrada(texto))


def _num(e: A.Expr, env: dict[str, float]) -> float | None:
    try:
        v = mvexpr_evaluacion_especiales.valor_real(e, env)
    except (AcademicCoreError, ArithmeticError, ValueError):
        return None
    return None if v is None or not math.isfinite(v) else float(v)


def _despeja(ecuacion: str, letra: str) -> list[A.Expr]:
    r = C.calcular(C.Peticion("resolver", {"ecuacion": ecuacion, "var": letra}))
    if r.exacto is None or r.sello.verdict not in (V.VERIFIED, V.NUMERIC_ONLY):
        raise UnsupportedError(f"no he podido despejar {letra}")
    salen = r.exacto if isinstance(r.exacto, (list, tuple)) else [r.exacto]
    return [_lee(str(s).split(" = ")[-1].split(" si ")[0]) for s in salen]


def _elige(atadas: list[tuple[A.Expr, A.Expr]], letras: set[str], positivas: bool) -> tuple[int, str, A.Expr]:
    """(qué dato, qué letra se quita, cuánto vale): la que se despeja con un solo valor posible y sin raíces, si se puede."""
    salen = []
    for i, (izq, der) in enumerate(atadas):
        for w in sorted((mvexpr_walk.variables(izq) | mvexpr_walk.variables(der)) & letras, reverse=True):
            try:
                valen = _despeja(f"{_t(izq)} = {_t(der)}", w)
            except (AcademicCoreError, ArithmeticError, ValueError):
                continue
            otras = sorted(letras - {w})
            if positivas and len(valen) > 1:                    # x² + y² = 25: de ±√(25 − x²), la positiva
                valen = [e for e in valen if any((v := _num(e, dict.fromkeys(otras, k))) is not None and v > 0 for k in (0.01, 0.1, 1.0, 3.0, 10.0, 100.0))]
            if len(valen) == 1 and w not in mvexpr_walk.variables(valen[0]):
                salen.append((bool(re.search(r"sqrt|raiz|root", _t(valen[0]))), len(salen), (i, w, valen[0])))
    if salen:
        return min(salen)[2]
    raise UnsupportedError("no he podido despejar ninguna letra de los datos")


def optimiza(objetivo: A.Expr, datos: list[tuple[A.Expr, A.Expr]], maximo: bool, positivas: bool, trace: Trace) -> tuple[dict[str, str], str, float]:
    """({letra: valor}, valor óptimo, el mismo con decimales)."""
    letras = set().union(mvexpr_walk.variables(objetivo), *(mvexpr_walk.variables(a) | mvexpr_walk.variables(b) for a, b in datos))
    if len(letras) != len(datos) + 1 or len(letras) > 4:
        raise C.error("BAD_INPUT", f"hay {len(letras)} letras y {len(datos)} datos: tiene que haber una letra más que datos")
    que = "máximo" if maximo else "mínimo"
    trace.metodo("optimiza.pasos", "Se deja la cantidad con una sola letra y se busca dónde su derivada es 0", why="los datos dicen cuánto valen las demás letras")
    f, atadas, quitadas = objetivo, list(datos), []
    trace.regla("optimiza.plantea", f"Hay que hacer {que} {_p(objetivo)}", why=" y ".join(f"{_p(a)} = {_p(b)}" for a, b in datos) or "sin más datos")
    while atadas:
        i, w, vale = _elige(atadas, letras - {q for q, _e in quitadas}, positivas)
        trace.regla("optimiza.despeja", f"De {_p(atadas[i][0])} = {_p(atadas[i][1])}", after=f"{w} = {_p(vale)}")
        del atadas[i]
        f = mvexpr_walk.substitute(f, w, vale)
        atadas = [(mvexpr_walk.substitute(a, w, vale), mvexpr_walk.substitute(b, w, vale)) for a, b in atadas]
        quitadas = [(q, mvexpr_walk.substitute(e, w, vale)) for q, e in quitadas] + [(w, vale)]
    x = (letras - {q for q, _e in quitadas}).pop()
    r = C.calcular(C.Peticion("simplificar", _t(f)))
    f = por_potencias(r.exacto_expr if r.exacto_expr is not None and r.sello.verdict == V.VERIFIED else f, x)
    trace.regla("optimiza.sustituye", "La cantidad, con una sola letra", after=f"f({x}) = {_p(f)}")
    r = C.calcular(C.Peticion("derivar", {"expr": _t(f), "var": x}))
    df = r.exacto_expr if r.exacto_expr is not None else derive_mv.differentiate(f, x)
    trace.regla("optimiza.deriva", "Se deriva y se iguala a 0", after=f"f′({x}) = {_p(df)} = 0")

    def mide(v: float) -> tuple[float, dict[str, float]] | None:
        todas = {x: v} | {q: n for q, e in quitadas if (n := _num(e, {x: v})) is not None}
        y = _num(f, {x: v})
        return None if y is None or len(todas) != len(letras) or positivas and min(todas.values()) <= 1e-12 else (y, todas)

    buenos = []
    for s in _soluciones({"ecuacion": f"{_t(df)} = 0", "var": x}):
        c = _lee(s.split(" = ")[-1])
        v = _num(c, {})
        if v is None:
            raise UnsupportedError("la derivada se anula en un valor que no sé escribir con números")
        if (m := mide(v)) is None:
            trace.regla("optimiza.fuera", f"{x} = {_escrito(_t(c))} no vale", why="alguna medida saldría 0 o negativa" if positivas else "ahí no está definida")
        else:
            buenos.append((m[0], v, c, m[1]))
    if not buenos:
        raise UnsupportedError(f"no hay {que}: ningún punto con derivada 0 cumple los datos")
    signo = 1 if maximo else -1
    mejor, v, c, todas = max(buenos, key=lambda b: signo * b[0])
    paso = [abs(v) * 10 ** (k / 40) for k in range(-200, 201)] if v else [10 ** (k / 40) for k in range(-160, 161)]
    prueba = [u for d in paso for u in ((d, -d) if not positivas else (d,))] + [v * (1 + k / 200) for k in range(-199, 200)]
    if any((m := mide(u)) is not None and signo * (m[0] - mejor) > 1e-9 * max(1.0, abs(mejor)) for u in prueba):
        raise UnsupportedError(f"no hay {que}: en {x} = {_escrito(_t(c))} la derivada es 0, pero hay medidas que cumplen los datos y lo mejoran")
    h = 1e-4 * max(1.0, abs(v))
    lados = [_num(df, {x: v - h}), _num(df, {x: v + h})]
    if None not in lados and signo * lados[0] > 0 > signo * lados[1]:
        trace.regla("optimiza.signo", f"En {x} = {_escrito(_t(c))}, f′ pasa de {'positiva a negativa' if maximo else 'negativa a positiva'}: es un {que}", why=f"antes f {'sube y luego baja' if maximo else 'baja y luego sube'}")
    else:
        raise UnsupportedError(f"en {x} = {_escrito(_t(c))} no se ve que haya un {que}")
    fuera = {x: _escrito(_t(c))}
    for q, e in quitadas:
        fuera[q] = _sale(mvexpr_walk.substitute(e, x, c), todas[q])
    valor = _sale(mvexpr_walk.substitute(f, x, c), mejor)
    trace.regla("optimiza.valor", f"El {que}", after=f"f({fuera[x]}) = {valor}")
    # segundo camino: los valores, puestos en lo que se pedía y en los datos tal como venían
    env = {k: _num(_lee(t), {}) for k, t in fuera.items()}
    if None in env.values() or abs((_num(objetivo, env) or math.inf) - mejor) > 1e-7 * max(1.0, abs(mejor)) or any(abs(_num(a, env) - _num(b, env)) > 1e-7 * max(1.0, abs(_num(b, env))) for a, b in datos):
        raise UnsupportedError("al poner los valores en los datos no cuadran")
    return {k: fuera[k] for k in sorted(fuera)}, valor, mejor


def _sale(e: A.Expr, v: float) -> str:
    r = C.calcular(C.Peticion("simplificar", _t(e)))
    texto = _escrito(_t(r.exacto_expr if r.exacto_expr is not None else e))
    n = _num(_lee(texto), {})
    if n is None or abs(n - v) > 1e-8 * max(1.0, abs(v)):
        raise UnsupportedError("un valor no cuadra al simplificarlo")
    return texto


__all__ = ["optimiza"]
