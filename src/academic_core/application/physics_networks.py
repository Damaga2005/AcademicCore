# SPDX-License-Identifier: MIT
"""Física solo resuelve redes que son todas en serie o todas en paralelo. Aquí se comprueba, con el lector de circuitos, que la del enunciado lo sea.

Sin esto, «4 Ω en serie con el paralelo de 6 Ω y 12 Ω» salía como tres en paralelo, y «¿qué potencia consume la de 20 Ω?» añadía otra resistencia.
"""

from __future__ import annotations

import re
from dataclasses import replace

from academic_core.application import circuit_told as T
from academic_core.application import physics_detect as D

NETWORKS = "associacio_resistencies_xarxes"
SERIES, PARALLEL = ("serie", "dos_resistencias_serie", "tres_resistencias_serie", "resistencias_iguales_serie"), ("paral_lel", "dos_resistencias_paralelo", "tres_resistencias_paralelo", "resistencias_iguales_paralelo")
KINDS = {**{k: "serie" for k in SERIES}, **{k: "paralelo" for k in PARALLEL}}


def _shape(netlist: str) -> tuple[str, list[float]]:
    """``serie``, ``paralelo`` o ``""`` (mixta, o con algo que no es una resistencia), y las resistencias en ohmios."""
    from academic_core.domain.circuits.circuits.spice import _valor_spice
    parts = [line.split() for line in netlist.splitlines()]
    parts = [p for p in parts if p[0] not in ("V1", "I1")]
    if any(p[0][0] != "R" or p[0] == "Ri" for p in parts):
        return "", []
    values = [float(_valor_spice(p[3], "ohm").to_base()) for p in parts]
    if all(p[1:3] == ["a", "0"] for p in parts):
        return "paralelo" if len(parts) > 1 else "", values
    nodes = [n for p in parts for n in p[1:3]]
    return ("serie" if all(nodes.count(n) == 2 for n in set(nodes) - {"a", "0"}) and nodes.count("a") == nodes.count("0") == 1 else ""), values


def only_what_it_is(text: str, found: list[D.Reading]) -> list[D.Reading]:
    """Las lecturas sin las que ponen la red de otra manera que el enunciado; en las que quedan, las resistencias que son."""
    if not found:
        return found
    try:
        got = T.read(text)
        kind, values = _shape(got["text"]) if got else (None, [])
    except T.NotTold as why:
        got, kind, values = None, ("" if why.sure else None), []
    if got:                                                       # es una red que Circuitos resuelve: lo que aquí queda a medias no es la respuesta
        found = [r for r in found if not r.missing and not r.spare and not r.back]
    if kind is None:                                              # el lector no se aclara: solo se descarta lo que nombra las dos uniones
        f = D.fold(text)
        kind = "" if re.search(r"\bserie\b", f) and re.search(r"\bparalelo\b", f) else None
    out = []
    for r in found:
        if r.case in KINDS and kind is not None:
            if KINDS[r.case] != kind:
                continue
            if r.op == NETWORKS and values and list(r.entry["resistencies"]) != values:
                r = replace(r, entry={**r.entry, "resistencies": values})
        out.append(r)
    return out


def is_circuit(text: str) -> bool:
    """¿Se puede abrir en Circuitos tal como está escrito?"""
    try:
        return T.read(text) is not None
    except T.NotTold:
        return False


__all__ = ["is_circuit", "only_what_it_is"]
