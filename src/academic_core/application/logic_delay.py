# SPDX-License-Identifier: MIT
"""Cuánto tarda un circuito de puertas dibujado, con los tiempos de cada tipo (UI-11).

El camino más largo y el más corto son de ``calc.varias.retardo``. Aquí se mira además si el más largo se recorre alguna vez:
se cambian las entradas de todas las maneras y se apunta el último cambio de cada salida."""

from __future__ import annotations

import re
from dataclasses import dataclass
from fractions import Fraction

from academic_core.application.digital_design import GATES, INPUT, OUTPUT, DigitalDesign
from academic_core.domain.digital.calc import varias
from academic_core.errors import ValidationError

NAMES = {"NOT": "Inversor", "AND": "AND", "OR": "OR", "NAND": "NAND", "NOR": "NOR", "XOR": "XOR", "XNOR": "XNOR", "BUF": "Buffer"}
MOST_WORK = 40_000                                          # puertas por parejas de entradas que se miran


@dataclass(frozen=True)
class Out:
    name: str
    slow: Fraction                                          # por el camino más largo
    fast: Fraction | None                                   # por el más corto, si se han dado los mínimos
    real: Fraction | None                                   # lo que tarda de verdad en el peor cambio; None, no se ha mirado
    path: tuple[str, ...]
    change: tuple[str, str] | None                          # las entradas antes y después de ese cambio


@dataclass(frozen=True)
class Delay:
    outs: tuple[Out, ...]                                   # de la más lenta a la más rápida
    inputs: tuple[str, ...]
    steps: tuple[str, ...]


def kinds(design: DigitalDesign) -> tuple[str, ...]:
    """Los tipos de puerta que hay, para pedir sus tiempos."""
    els, _w = design.datos_planos()
    have = {e["type"] for e in els.values()} & set(GATES)
    return tuple(k for k in NAMES if k in have) + tuple(sorted(have - set(NAMES)))


def number(text: str, what: str) -> Fraction:
    t = text.strip().lower().removesuffix("ns").strip().replace(",", ".")
    if not re.fullmatch(r"\d{1,6}(\.\d{1,4})?", t):
        raise ValidationError(f"{what}: escribe un número, en ns.")
    return Fraction(t)


def say(v: Fraction) -> str:
    return f"{float(v):.4f}".rstrip("0").rstrip(".").replace(".", ",")


_OF = {"NOT": lambda v: 1 - v[0], "BUF": lambda v: v[0], "AND": min, "OR": max, "NAND": lambda v: 1 - min(v), "NOR": lambda v: 1 - max(v), "XOR": lambda v: sum(v) % 2, "XNOR": lambda v: 1 - sum(v) % 2}


def _wave(kind: str, ins: list[list[tuple[Fraction, int]]], d: Fraction) -> list[tuple[Fraction, int]]:
    """Los cambios de la salida, cada uno ``d`` después; ningún pulso se pierde. El primero es el valor de antes, en −1."""
    at = [0] * len(ins)
    now = [w[0][1] for w in ins]
    out = [(Fraction(-1), _OF[kind](now))]
    for t in sorted({t for w in ins for t, _v in w[1:]}):
        for i, w in enumerate(ins):
            while at[i] + 1 < len(w) and w[at[i] + 1][0] <= t:
                at[i] += 1
                now[i] = w[at[i]][1]
        v = _OF[kind](now)
        if v != out[-1][1]:
            out.append((t + d, v))
    return out


def study(design: DigitalDesign, most: dict[str, str], least: dict[str, str]) -> Delay:
    """``most`` y ``least``: tiempo máximo y mínimo de cada tipo, como se han escrito. Sin máximo, 1; con algún mínimo hacen falta todos."""
    els, wires = design.datos_planos()
    have = kinds(design)
    outs = [k for k, e in els.items() if e["type"] == OUTPUT]
    if not outs or not have or any(e["type"] not in (INPUT, OUTPUT, "CONST0", "CONST1", *GATES) for e in els.values()):
        raise ValidationError("Hace falta un circuito de puertas con alguna salida.")
    slow = {k: number(most[k], NAMES.get(k, k)) if most.get(k, "").strip() else Fraction(1) for k in have}
    fast = {k: number(least[k], f"{NAMES.get(k, k)}, mínimo") for k in have if least.get(k, "").strip()}
    if fast and len(fast) < len(have):
        raise ValidationError("Faltan mínimos: " + ", ".join(NAMES.get(k, k) for k in have if k not in fast) + ".")
    for k in fast:
        if fast[k] > slow[k]:
            raise ValidationError(f"{NAMES.get(k, k)}: el mínimo no puede pasar del máximo.")
    into: dict[str, list[tuple[int, str]]] = {}
    for s, d, p in wires:
        into.setdefault(d, []).append((p, s))
    src = {k: [s for _p, s in sorted(v)] for k, v in into.items()}
    if any(len(src.get(o, ())) != 1 for o in outs):
        raise ValidationError("Hay una salida sin conectar.")
    found, steps = {}, ()
    for o in outs:
        part = {k: e for k, e in els.items() if e["type"] != OUTPUT or k == o}
        got = varias.retardo(part, [w for w in wires if w[1] in part], slow, fast or None).datos
        found[o] = (got["total"], got.get("t_cd"), tuple(got["camino"]))
    order = _order(els, src)
    ins = sorted(k for k, e in els.items() if e["type"] == INPUT)
    gates = [k for k in order if els[k]["type"] in GATES]
    real: dict[str, tuple[Fraction, tuple[int, int] | None]] = {}
    if all(els[k]["type"] in _OF for k in gates) and 0 < len(ins) <= 8 and len(gates) << 2 * len(ins) <= MOST_WORK:
        real = {o: (Fraction(0), None) for o in outs}
        for a in range(1 << len(ins)):
            for b in range(1 << len(ins)):
                if a == b:
                    continue
                w = {k: [(Fraction(-1), int(e["type"] == "CONST1"))] for k, e in els.items() if e["type"].startswith("CONST")}
                for i, k in enumerate(ins):
                    x, y = a >> (len(ins) - 1 - i) & 1, b >> (len(ins) - 1 - i) & 1
                    w[k] = [(Fraction(-1), x)] + ([(Fraction(0), y)] if x != y else [])
                for k in gates:
                    w[k] = _wave(els[k]["type"], [w[s] for s in src[k]], slow[els[k]["type"]])
                for o in outs:
                    last = w[src[o][0]][-1][0]
                    if last > real[o][0]:
                        real[o] = (last, (a, b))
    rows = []
    for o, (total, short, path) in found.items():
        t, change = real.get(o, (None, None))
        rows.append(Out(o, total, short, t, path, tuple(format(x, f"0{len(ins)}b") for x in change) if change else None))
    rows.sort(key=lambda r: -r.slow)
    worst = rows[0]
    parts = [say(slow[els[k]["type"]]) for k in worst.path if els[k]["type"] in GATES]
    steps = (" → ".join(worst.path), f"{' + '.join(parts) or '0'} = {say(worst.slow)} ns")
    return Delay(tuple(rows), tuple(ins), steps)


def _order(els: dict, src: dict[str, list[str]]) -> list[str]:
    done, out, left = set(), [], list(els)
    while left:
        ready = [k for k in left if all(s in done for s in src.get(k, ()))]
        if not ready:
            raise ValidationError("Tiene un lazo: no hay un camino más largo.")
        out += ready
        done |= set(ready)
        left = [k for k in left if k not in done]
    return out


__all__ = ["Delay", "NAMES", "Out", "kinds", "number", "say", "study"]
