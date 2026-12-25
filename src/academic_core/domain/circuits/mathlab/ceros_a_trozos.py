# SPDX-License-Identifier: MIT
"""Dónde vale 0 una función a trozos, y si cumple lo que pide el teorema de Bolzano en un intervalo.

En cada tramo se resuelve su ecuación y solo se queda lo que cae dentro. Que no haya más se apoya en que la ecuación de cada tramo se
haya resuelto entera; si alguna solo se resuelve con decimales, se dice que no.
"""

from __future__ import annotations

import math
import re

from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import expresiones_ast as A
from academic_core.domain.circuits.mathlab import funcion_a_trozos as FT
from academic_core.domain.circuits.mathlab import mvexpr_parser
from academic_core.domain.circuits.mathlab import mvexpr_presentacion as pres
from academic_core.domain.circuits.mathlab import mvexpr_walk
from academic_core.domain.circuits.mathlab import verify as V
from academic_core.domain.circuits.mathlab.mvexpr_evaluacion_especiales import valor_real
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import UnsupportedError

_NADA = re.compile(r"^sin solución")


def _condicion(t: FT.Tramo, var: str) -> str:
    izq = "" if t.desde is None else f"{pres.pretty(t.desde)} {'≤' if t.con_desde else '<'} "
    der = "" if t.hasta is None else f" {'≤' if t.con_hasta else '<'} {pres.pretty(t.hasta)}"
    return f"{izq}{var}{der}"


def _dentro(t: FT.Tramo, x: float) -> bool:
    a, b, poco = FT._v(t.desde, -math.inf), FT._v(t.hasta, math.inf), 1e-11 * (1 + abs(x))
    return (a + poco < x or t.con_desde and abs(x - a) <= poco) and (x < b - poco or t.con_hasta and abs(x - b) <= poco)


def ceros(tramos: list[FT.Tramo], var: str, trace: Trace) -> tuple[list[tuple[float, str]], bool]:
    """([(número, «5·π/6»)], si se han resuelto todos los tramos exactamente)."""
    halladas: dict[float, str] = {}
    exacto = True
    for t in tramos:
        donde = _condicion(t, var)
        if var not in mvexpr_walk.variables(t.f):
            if (valor_real(t.f, {}) or 0) == 0:
                raise UnsupportedError(f"la función vale 0 en todo el tramo {donde}: no son puntos sueltos")
            trace.regla("ceros.constante", f"Si {donde}, vale siempre {pres.pretty(t.f)}: no se anula")
            continue
        if t.desde is not None and t.hasta is not None and FT._v(t.desde, 0) == FT._v(t.hasta, 0):      # un punto suelto
            x = FT._v(t.desde, 0)
            y = valor_real(t.f, {var: x})
            if y is None:
                raise UnsupportedError(f"la función no tiene valor en {var} = {pres.pretty(t.desde)}")
            if abs(y) < 1e-12 and not any(abs(x - w) < 1e-9 * (1 + abs(x)) for w in halladas):
                halladas[x] = pres.pretty(t.desde)
            continue
        entrada = {"ecuacion": f"{pres.text(t.f)} = 0", "var": var}
        if t.desde is not None and t.hasta is not None:
            entrada |= {"desde": pres.text(t.desde), "hasta": pres.text(t.hasta)}
        r = C.calcular(C.Peticion("resolver", entrada))
        exacto = exacto and r.sello.verdict == V.VERIFIED
        suyas = []
        for s in r.exacto if isinstance(r.exacto, (list, tuple)) else [r.exacto]:
            s = str(s)
            if _NADA.search(s):
                continue
            derecha = s.split(" = ")[-1].split(" ≈ ")[0]
            if "∈" in s or re.search(r"\bk\b", derecha):
                raise UnsupportedError(f"en el tramo {donde} hay infinitas soluciones o no se han podido separar: acota el intervalo")
            v = valor_real(mvexpr_parser.parse(mvexpr_parser.normaliza_entrada(derecha)), {})
            f = None if v is None else valor_real(t.f, {var: v})
            if f is None or abs(f) > 1e-7 * (1 + abs(v)):
                raise UnsupportedError(f"no se ha podido comprobar una de las soluciones de {donde}")
            if _dentro(t, v):
                suyas.append((v, pres.pretty(mvexpr_parser.parse(mvexpr_parser.normaliza_entrada(derecha)))))
        _repasa(t, var, [v for v, _s in suyas])
        trace.regla("ceros.tramo", f"Si {donde}: {pres.pretty(t.f)} = 0", after=" o ".join(f"{var} = {s}" for _v0, s in suyas) or "no se anula en este tramo")
        for v, s in suyas:
            if not any(abs(v - w) < 1e-9 * (1 + abs(v)) for w in halladas):
                halladas[v] = s
    return sorted(halladas.items()), exacto


def _repasa(t: FT.Tramo, var: str, dadas: list[float]) -> None:
    """Cada cambio de signo del tramo tiene que tener su solución cerca."""
    a, b = max(FT._v(t.desde, -math.inf), -60.0), min(FT._v(t.hasta, math.inf), 60.0)
    n = 1500
    antes: tuple[float, float] | None = None
    for i in range(1, n):
        x = a + (b - a) * (i + 0.137) / (n + 1)
        y = valor_real(t.f, {var: x})
        if y is None:
            antes = None
            continue
        if antes and antes[1] * y < 0 and abs(y - antes[1]) < 1e3 and not any(antes[0] - 1e-9 <= v <= x + 1e-9 for v in dadas):
            medio = valor_real(t.f, {var: (antes[0] + x) / 2})
            if medio is not None and abs(medio) <= max(abs(y), abs(antes[1])):
                raise UnsupportedError("hay un cambio de signo sin solución al lado: puede faltar alguna")
        antes = (x, y)


def recorta(tramos: list[FT.Tramo], a: A.Expr, b: A.Expr, con_a: bool, con_b: bool) -> list[FT.Tramo]:
    """La parte de cada tramo que cae en el intervalo."""
    va, vb, fuera = FT._v(a, 0), FT._v(b, 0), []
    if not va < vb:
        raise C.error("BAD_INPUT", "el intervalo necesita dos números, el menor delante")
    for t in tramos:
        x, y = FT._v(t.desde, -math.inf), FT._v(t.hasta, math.inf)
        if y < va or x > vb or y == va and not (con_a and t.con_hasta) or x == vb and not (con_b and t.con_desde):
            continue
        desde, cd = (a, con_a and (x < va or t.con_desde)) if x <= va else (t.desde, t.con_desde)
        hasta, ch = (b, con_b and (y > vb or t.con_hasta)) if y >= vb else (t.hasta, t.con_hasta)
        fuera.append(FT.Tramo(t.f, desde, cd, hasta, ch))
    return fuera


def _cubre(tramos: list[FT.Tramo], a: A.Expr, b: A.Expr) -> bool:
    """Si la función está definida en todo [a, b]."""
    va, vb = FT._v(a, 0), FT._v(b, 0)
    pruebas = {va, vb, *(FT._v(c, 0) for t in tramos for c in (t.desde, t.hasta) if c is not None and va <= FT._v(c, 0) <= vb)}
    orden = sorted(pruebas)
    pruebas |= {(p + q) / 2 for p, q in zip(orden, orden[1:], strict=False)}
    return all(any(_dentro(t, p) for t in tramos) for p in pruebas)


def bolzano(tramos: list[FT.Tramo], uniones: list[FT.Union], var: str, a: A.Expr, b: A.Expr, trace: Trace) -> dict[str, str]:
    """Continuidad en [a, b] y signos distintos en los extremos."""
    va, vb = FT._v(a, 0), FT._v(b, 0)
    intervalo = f"[{pres.pretty(a)}, {pres.pretty(b)}]"
    if not va < vb:
        raise C.error("BAD_INPUT", "el intervalo necesita dos números, el menor delante")
    if not _cubre(tramos, a, b):
        return {"Teorema de Bolzano": f"no se puede usar: la función no está definida en todo {intervalo}"}
    from academic_core.domain.circuits.mathlab import cuasipolinomios

    filas, valores = {}, []
    for c, v in ((a, va), (b, vb)):
        t = next(t for t in tramos if _dentro(t, v))
        alto = cuasipolinomios.limpio(mvexpr_walk.substitute(t.f, var, c))
        r = C.calcular(C.Peticion("simplificar", pres.text(alto)))
        n = valor_real(t.f, {var: v})
        if n is None:
            raise UnsupportedError("en un extremo la función no tiene valor")
        texto = pres.pretty(r.exacto_expr) if r.exacto_expr is not None and abs((valor_real(r.exacto_expr, {}) or 0) - n) < 1e-9 * (1 + abs(n)) else pres.pretty(alto)
        valores.append(0.0 if abs(n) < 1e-12 else n)
        filas[f"f({pres.pretty(c)})"] = f"{texto}, {'positivo' if valores[-1] > 0 else 'negativo' if valores[-1] < 0 else 'cero'}"
    saltos = [u for u in uniones if not u.continua and va - 1e-12 <= FT._v(u.punto, 0) <= vb + 1e-12]
    if saltos:
        dice = f"no se cumplen las hipótesis: no es continua en {var} = {', '.join(pres.pretty(u.punto) for u in saltos)}"
    elif valores[0] * valores[1] < 0:
        dice = f"se cumplen las hipótesis: es continua en {intervalo} y tiene signos distintos en los extremos, así que hay al menos una raíz dentro"
    else:
        dice = f"no se cumplen las hipótesis: es continua en {intervalo}, pero no tiene signos distintos en los extremos"
    trace.regla("bolzano.extremos", "Los valores en los extremos", after="; ".join(f"{k} = {v}" for k, v in filas.items()))
    trace.regla("bolzano.dice", dice[0].upper() + dice[1:], why="el teorema pide una función continua en el intervalo cerrado y signos contrarios en los extremos")
    return filas | {"Teorema de Bolzano": dice}


__all__ = ["bolzano", "ceros", "recorta"]
