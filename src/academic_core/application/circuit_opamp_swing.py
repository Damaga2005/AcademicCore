# SPDX-License-Identifier: MIT
"""El transitorio de un circuito con op-amps de verdad: la salida se queda en sus topes, no cambia más deprisa de lo que puede y tiene
el ancho de banda de la hoja. Con eso un comparador, un Schmitt o un astable hacen lo que hacen; con el op-amp ideal no hay solución.

Cada op-amp se cambia por un macromodelo de piezas que el integrador ya conoce (como los de los fabricantes): un par diferencial, que da
corriente proporcional a la entrada y no pasa de un máximo; un condensador, donde esa corriente entre C es la velocidad de la salida; la
resistencia que da la ganancia en continua; dos diodos que la sujetan en los topes, y un seguidor con la resistencia de salida.
"""

from __future__ import annotations

import math
from dataclasses import replace
from decimal import Decimal

from academic_core.application import circuit_sketch as K
from academic_core.application.circuit_rig import Rig

_C = 1e-9                                                         # el condensador interno: su valor no se ve fuera
_VT = 0.025852                                                    # kT/q a 300,15 K, la temperatura de los modelos
_IS, _N = 1e-14, 0.2                                              # diodo casi ideal: 12 mV por década


def swap(r: Rig, d: dict) -> Rig:
    """El circuito con cada op-amp cambiado por su macromodelo. ``d``: ``top``, ``bottom``, ``sr`` (V/s), ``gbw``, ``a0``, ``vos`` y ``ro``."""
    top, bottom, sr, gbw, a0, vos, ro = (float(d[k]) for k in ("top", "bottom", "sr", "gbw", "a0", "vos", "ro"))
    used = {n.lower() for x in r.lines for n in x.nodes} | {x.ref.lower() for x in r.lines} | {n.lower() for n in r.names}

    def fresh(base: str) -> str:
        while base.lower() in used:
            base += "_"
        used.add(base.lower())
        return base

    most = sr * _C                                                # la corriente que carga el condensador a la velocidad máxima
    slope = 2 * math.pi * gbw * _C                                # A/V para que la ganancia valga 1 en GBW
    gain = slope * 2 * _VT / most                                 # lo que hay que multiplicar la entrada para que el par dé esa pendiente
    drop = _N * _VT * math.log(most / _IS)                        # el diodo sujeta un poco más allá: se descuenta
    pair, clamp = fresh("PAROA"), fresh("TOPEOA")
    lines: list[K.Line] = []
    for x in r.lines:
        if x.kind != "O":
            lines.append(x)
            continue
        plus, minus, out = x.nodes[:3]
        t = x.ref
        b, e, c1, c2, sup, z, hi, lo, y = (fresh(f"{t}_{w}") for w in ("b", "e", "c1", "c2", "s", "z", "hi", "lo", "y"))

        def add(kind: str, name: str, nodes: list[str], tail: object, t: str = t) -> str:
            ref = fresh(f"{kind}{t}{name}")
            lines.append(K.Line(ref, kind, nodes, f"{tail:.10g}" if isinstance(tail, float) else str(tail)))
            return ref
        w = fresh(f"{t}_w")
        add("V", "off", [w, minus], vos)
        add("E", "in", [b, "0"], f"{plus} {w} {gain:.10g}")
        add("V", "sup", [sup, "0"], "1000")                       # muy por encima de cualquier entrada: el par no satura
        add("Q", "p", [c1, b, e], pair)
        add("Q", "n", [c2, "0", e], pair)
        add("I", "tail", [e, "0"], most)
        one = add("V", "m1", [sup, c1], "0")                      # la corriente de cada rama del par
        two = add("V", "m2", [sup, c2], "0")
        add("F", "p", ["0", z], f"{one} 1")
        add("F", "n", [z, "0"], f"{two} 1")
        add("C", "c", [z, "0"], _C)
        add("R", "g", [z, "0"], a0 / slope)
        add("V", "hi", [hi, "0"], top - drop)
        add("V", "lo", [lo, "0"], bottom + drop)
        add("D", "hi", [z, hi], clamp)
        add("D", "lo", [lo, z], clamp)
        if ro > 0:
            add("E", "out", [y, "0"], f"{z} 0 1")
            add("R", "out", [y, out], ro)
        else:
            add("E", "out", [out, "0"], f"{z} 0 1")
    extra = [*r.extra, f".model {pair} NPN(IS=1e-16 BF=1e6)", f".model {clamp} D(IS={_IS:g} N={_N:g})"]
    return replace(r, lines=lines, extra=extra)


def slowest(circuit) -> float:
    """Para un comparador con realimentación positiva: la mitad de todas las R por todas las C; de ahí sale el periodo de un astable."""
    r, c = (sum((x.value.to_base() for x in circuit.components if x.type.upper() == k), Decimal(0)) for k in "RC")
    return float(r * c) / 2


__all__ = ["slowest", "swap"]
