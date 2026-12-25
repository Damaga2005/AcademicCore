# SPDX-License-Identifier: MIT
"""Simular › «Tabla de verdad»: qué puerta lógica es un circuito con diodos y transistores.

Se resuelve en continua con cada combinación de entradas y se lee la salida como 0 o 1. Los cálculos son de
``tramos_bjt.tabla_verdad`` (los MOS, con su modelo completo); la expresión mínima, de Quine-McCluskey."""

from __future__ import annotations

import re
from dataclasses import replace
from fractions import Fraction

from academic_core.application import circuit_class_model as M
from academic_core.application import circuit_rig as G
from academic_core.application import circuit_sketch as K
from academic_core.application.circuit_rig import Rig, RigError

MOST = 5                                                                    # entradas
_SUPPLY = re.compile(r"(v?cc|v?dd|vee|vss|vbb|vpp|v\+|v-|alim)\w*", re.I)
_INPUT = re.compile(r"v?(in|i|a|b|c|d|x|e)\d*", re.I)
_OUT = re.compile(r"v?(o|out|y|z|f|q|s|sal|salida)", re.I)
_NAMES = {"BUFFER": "Un seguidor: la salida copia la entrada", "NOT": "Un inversor (NOT)", "AND": "Una puerta AND", "OR": "Una puerta OR",
          "NAND": "Una puerta NAND", "NOR": "Una puerta NOR", "XOR": "Una puerta XOR", "XNOR": "Una puerta XNOR"}


def _grounded(r: Rig) -> list[K.Line]:
    """Las fuentes de tensión atadas a masa: las que pueden ser entrada o alimentación."""
    return [x for x in r.sources if x.kind == "V" and any(K.is_ground(n) for n in x.nodes)]


def _node(x: K.Line) -> str:
    return next(n for n in x.nodes if not K.is_ground(n))


def _split(r: Rig) -> tuple[list[K.Line], list[K.Line]]:
    """``(alimentaciones, entradas)``: por el nombre del nudo o de la fuente; si nada lo dice, alimenta la de más tensión que no tenga nombre de entrada."""
    there = _grounded(r)
    feeds = [x for x in there if _SUPPLY.fullmatch(_node(x)) or _SUPPLY.fullmatch(x.ref)]
    rest = [x for x in there if not _INPUT.fullmatch(_node(x))]
    if not feeds and rest and len(there) > 1:
        feeds = [max(rest, key=lambda x: abs(r.value(x) or 0))]
    return feeds, [x for x in there if x not in feeds]


def fits(r: Rig) -> bool:
    left = {x.ref for x in M.still(r)}
    return (any(x.kind in "DQM" for x in r.lines) and all(x.kind != "J" for x in r.lines) and len(_grounded(r)) > 1
            and any(x.ref in left for x in _split(r)[1]))


def _inputs(r: Rig, written: str, usual: list[K.Line]) -> list[K.Line]:
    if not written:
        return usual
    out = []
    for word in re.split(r"[\s,;]+", written.strip()):
        x = next((y for y in _grounded(r) if word.upper() in (y.ref.upper(), _node(y).upper())), None)
        if x is None:
            raise RigError(f"«{word}» no es una fuente de tensión atada a masa")
        if x not in out:
            out.append(x)
    return out


def table(r: Rig, probes: list[str], asked: dict) -> dict:
    from academic_core.application.cmos_circuit import minimal
    from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
    from academic_core.domain.circuits.circuits.tramos import ModeloInconsistente
    from academic_core.domain.circuits.circuits.tramos_bjt import tabla_verdad
    if any(x.kind == "J" for x in r.lines):
        raise RigError("La tabla de verdad no admite JFET")
    if not any(x.kind in "DQM" for x in r.lines):
        raise RigError("Aquí no hay diodos ni transistores: nada conmuta")
    feeds, usual = _split(r)
    inputs = _inputs(r, asked.get("inputs", ""), usual)
    if not inputs:
        raise RigError("Hace falta al menos una entrada: una fuente de tensión a masa, además de la alimentación")
    if len(inputs) > MOST:
        raise RigError(f"Como mucho {MOST} entradas; hay {len(inputs)}. Escribe cuáles")
    top = max((abs(r.value(x) or 0) for x in (feeds or inputs)), default=0) or 5
    low = G.number(asked["low"], "el 0 de entrada") if asked.get("low") else G.Decimal(0)
    high = G.number(asked["high"], "el 1 de entrada") if asked.get("high") else G.Decimal(top)
    if low >= high:
        raise RigError("El 0 de entrada tiene que ser una tensión menor que la del 1")
    limit = Fraction(G.number(asked["limit"], "el umbral")) if asked.get("limit") else None
    tied = {_node(x) for x in _grounded(r)}
    outs = [n for n in r.nodes if n not in tied]
    shown = [p[2:-1] for p in probes if p.startswith("V(") and p[2:-1] in outs]
    named = next((n for n in outs if _OUT.fullmatch(n)), None)
    out = asked.get("out") if asked.get("out") in outs else named if named else shown[-1] if shown else r.exit if r.exit in outs else (outs or [""])[-1]
    if not out:
        raise RigError("No queda ningún nudo que pueda ser la salida")
    # las entradas, con el + en su nudo: en el dibujo pueden estar del revés
    turned = {x.ref: (_node(x), next(n for n in x.nodes if K.is_ground(n))) for x in inputs}
    lines = [replace(x, nodes=type(x.nodes)(turned[x.ref]), tail=str(high)) if x.ref in turned else x for x in M.still(r)]
    if any(all(x.ref != i for x in lines) for i in turned):
        raise RigError("Alguna entrada solo está unida por un condensador: en continua no manda en nada")
    rig = G.load(r, [], text=K.write(lines, r.extra))
    back = {v.upper(): k for k, v in rig.renamed.items()}

    def name(engine: str) -> str:
        return back.get(engine.upper(), engine)
    models, betas, used = M.models_of(rig.circuit, name, asked)
    notes = []

    def solve(cut):
        return tabla_verdad(rig.circuit, models, [rig.ref(x.ref) for x in inputs], out, Fraction(low), Fraction(high), umbral=cut)
    try:
        t = solve(limit)
        if limit is None and all(b is None for _in, _v, b in t.filas):         # no hay dos tensiones justas: se parte por la mitad, y se dice
            middle = Fraction(low + high) / 2
            t = solve(middle)
            notes.append(f"La salida no toma justo dos tensiones: se lee como 1 lo que pasa de {M.amount(middle, 'V')}, la mitad. Escribe otro umbral si tu enunciado lo da.")
    except ModeloInconsistente as exc:
        raise RigError("Con alguna combinación de entradas ningún estado de los transistores se cumple") from exc
    except EntradaInvalida as exc:
        raise RigError(f"No se puede hacer la tabla de este circuito: {exc}") from exc
    names = [_node(x) for x in inputs]
    bits = [b for _in, _v, b in t.filas]
    rows = [[*map(str, given), _volts(v), "?" if b is None else str(b)] for given, v, b in t.filas]
    if t.funcion:
        verdict = _NAMES[t.funcion]
    elif None not in bits:
        verdict = "Siempre la misma salida" if len(set(bits)) == 1 else "No es una puerta de las que tienen nombre"
    else:
        verdict = "Alguna fila tiene más de un estado posible"
    formula = "" if None in bits else f"{out} = {minimal(tuple(names), bits)}"
    seen = [v for _in, v, _b in t.filas]
    ones, zeros = [v for v, b in zip(seen, bits) if b == 1], [v for v, b in zip(seen, bits) if b == 0]
    tiles = [{"name": f"El 1 de {out}", "value": _volts(min(ones)), "note": "el más bajo que sale"}] if ones else []
    tiles += [{"name": f"El 0 de {out}", "value": _volts(max(zeros)), "note": "el más alto que sale"}] if zeros else []
    if any(x.kind in "DQ" for x in r.lines):
        notes.append("Diodos y bipolares, con el modelo de clase (caída fija y β)." + (" Los MOS, con su modelo completo." if any(x.kind == "M" for x in r.lines) else ""))
    if ones and zeros and min(ones) < Fraction(high) * Fraction(7, 10):
        notes.append("El 1 de salida queda bastante por debajo del 1 de entrada: puede que otra puerta detrás no lo entienda.")
    data = {"heads": [*names, f"V({out})", out], "rows": rows, "verdict": verdict, "formula": formula, "outs": outs, "kpi": tiles, "named": bool(t.funcion),
            "fields": [f for f in M.fields(r.lines) if f["id"] == "vd" or any(x.kind == "Q" for x in r.lines)], "beta": M.of_whom(betas, used) if betas else ""}
    return {"data": data, "notes": notes, "checked": f"Resueltas las {len(rows)} combinaciones de entrada, una a una",
            "used": {"inputs": ", ".join(x.ref for x in inputs), "out": out, "low": G.written(low), "high": G.written(high), **{k: v for k, v in used.items() if any(f["id"] == k for f in data["fields"])}}}


def _volts(v: Fraction) -> str:
    return M.amount(v if abs(v) > Fraction(1, 10 ** 6) else Fraction(0), "V")           # los MOS se resuelven con un resto de picovoltios


__all__ = ["MOST", "fits", "table"]
