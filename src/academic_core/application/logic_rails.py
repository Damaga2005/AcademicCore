# SPDX-License-Identifier: MIT
"""El circuito de dos niveles de una función, dibujado con raíles: cada entrada (y su negada) baja en vertical y las puertas toman de ahí (UI-11).

Se monta la red de puertas, se comprueba contra la tabla en todas las filas y solo entonces se dibuja. Unidades: las del dibujo, sin Qt."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from academic_core.errors import ValidationError

#: (id, rótulo, de qué forma mínima sale, primera puerta, última, qué se dice debajo)
STYLES = (
    ("and_or", "AND-OR", "sop", "AND", "OR", "Sale de la mínima suma de productos."),
    ("nand", "NAND-NAND", "sop", "NAND", "NAND", "La misma suma de productos: por De Morgan, A·B + C·D = ((A·B)'·(C·D)')'. Un término de una sola letra entra negado."),
    ("or_and", "OR-AND", "pos", "OR", "AND", "Sale del mínimo producto de sumas."),
    ("nor", "NOR-NOR", "pos", "NOR", "NOR", "El mismo producto de sumas: (A + B)·(C + D) = ((A + B)' + (C + D)')'. Un término de una sola letra entra negado."),
    ("aoi", "AND-NOR", "pos", "AND", "NOR", "Agrupa los ceros y niega al final. En CMOS cabe en una sola puerta compleja (AOI)."),
    ("oai", "OR-NAND", "sop", "OR", "NAND", "Agrupa los unos por sus negadas y niega al final. En CMOS cabe en una sola puerta compleja (OAI)."),
)
STYLE = {s[0]: s for s in STYLES}
_FLIPPED = {"AND": "NAND", "OR": "NOR", "NAND": "AND", "NOR": "OR"}
_STEP, _PIN, _LANE = 30, 15, 9


@dataclass(frozen=True)
class Gate:
    id: str
    kind: str                                               # NOT, AND, OR, NAND, NOR
    pins: tuple[str, ...]                                   # nombres de entrada, o de otra puerta (llevan «#»: ninguna entrada se llama así)


@dataclass(frozen=True)
class Net:
    names: tuple[str, ...]
    gates: tuple[Gate, ...]
    out: str                                                # la señal que sale

    def values(self, row: int) -> dict[str, int]:
        n = len(self.names)
        v = {x: row >> (n - 1 - k) & 1 for k, x in enumerate(self.names)}
        for g in self.gates:
            pins = [v[p] for p in g.pins]
            v[g.id] = {"NOT": lambda p: 1 - p[0], "AND": all, "OR": any, "NAND": lambda p: not all(p), "NOR": lambda p: not any(p)}[g.kind](pins) + 0
        return v

    @property
    def transistors(self) -> int:
        """CMOS estático: 2 por entrada, y un inversor más en AND y OR."""
        return sum(2 * len(g.pins) + (2 if g.kind in ("AND", "OR") else 0) for g in self.gates)

    @property
    def depth(self) -> int:
        level = dict.fromkeys(self.names, 0)
        for g in self.gates:
            level[g.id] = 1 + max(level[p] for p in g.pins)
        return level[self.out]


@dataclass(frozen=True)
class Drawing:
    net: Net
    items: tuple[dict, ...]
    width: float
    height: float


def _not(x: str) -> str:
    return x + "'"


def terms_of(style: str, groups: Sequence[Sequence[tuple[str, bool]]]) -> list[list[tuple[str, bool]]]:
    """Los literales que entran en cada puerta del primer nivel (o en la última, si van solos), desde los de la forma mínima."""
    first = STYLE[style][3]
    if style in ("aoi", "oai"):
        return [[(v, not neg) for v, neg in g] for g in groups]
    return [[(v, not neg) for v, neg in g] if len(g) == 1 and first in ("NAND", "NOR") else list(g) for g in groups]


def wire(names: Sequence[str], groups: Sequence[Sequence[tuple[str, bool]]], style: str) -> Net:
    """La red con esas puertas. ``groups`` son los términos de la forma mínima, no vacíos."""
    _id, _label, _form, first, last, _about = STYLE[style]
    if not groups or not all(groups):
        raise ValidationError("La función es constante: no necesita puertas.")
    names = tuple(names)
    if len(groups) == 1:
        (only,) = groups
        if len(only) == 1:
            (x, neg), = only
            return Net(names, (Gate(_not(x), "NOT", (x,)),) if neg else (), _not(x) if neg else x)
    terms = terms_of(style, groups)
    used = {v for t in terms for v, neg in t if neg}
    gates = [Gate(_not(x), "NOT", (x,)) for x in names if x in used]
    pin = lambda v, neg: _not(v) if neg else v  # noqa: E731
    if len(terms) == 1:
        pins = tuple(pin(*x) for x in terms[0])
        if style in ("aoi", "oai"):                         # la puerta y su negación son una sola
            return Net(names, (*gates, Gate("#1'", _FLIPPED[first], pins)), "#1'")
        gates.append(Gate("#1", first, pins))
        if first in ("NAND", "NOR"):
            gates.append(Gate("#1'", "NOT", ("#1",)))
        return Net(names, tuple(gates), gates[-1].id)
    ends = []
    for k, t in enumerate(terms, 1):
        if len(t) == 1:
            ends.append(pin(*t[0]))
        else:
            gates.append(Gate(f"#{k}", first, tuple(pin(*x) for x in t)))
            ends.append(f"#{k}")
    gates.append(Gate("#out", last, tuple(ends)))
    return Net(names, tuple(gates), "#out")


def check(net: Net, values: str) -> None:
    """Fila a fila contra la tabla. Si no coincide no se dibuja nada: sería un circuito falso."""
    bad = [m for m, v in enumerate(values) if v != "X" and net.values(m)[net.out] != int(v)]
    if bad:
        raise ValidationError(f"El circuito no da la tabla en la fila {bad[0]}. No se dibuja.")


def draw(net: Net, name: str) -> Drawing:
    items: list[dict] = []
    line = lambda sig, *pts: items.append({"kind": "wire", "net": sig, "points": [list(p) for p in pts]})  # noqa: E731
    dot = lambda sig, x, y: items.append({"kind": "dot", "net": sig, "points": [[x, y]]})  # noqa: E731
    word = lambda text, x, y, sig="", side="center", small=False: items.append({"kind": "text", "net": sig, "points": [[x, y]], "text": text, "side": side, "small": small})  # noqa: E731
    by = {g.id: g for g in net.gates}
    rails, inverters = {}, {g.id for g in net.gates if g.kind == "NOT" and g.pins[0] in net.names}
    x = 26
    for v in net.names:
        rails[v] = x
        x += _STEP
        if _not(v) in inverters:
            rails[_not(v)] = x
            x += _STEP
    level2 = by.get("#out")
    ends = list(level2.pins) if level2 else [net.out if net.out != "#1'" or "#1" not in by else "#1"]
    top, gate_x = 78.0, x + 26.0
    rows, y = [], top
    for sig in ends:
        n = len(by[sig].pins) if sig in by and sig not in rails else 1
        tall = max(34.0, n * _PIN)
        rows.append((sig, y + tall / 2, tall))
        y += tall + 20
    bottom = y - 6
    for v in net.names:
        word(v, rails[v], 12, v)
        line(v, (rails[v], 24), (rails[v], bottom))
        if _not(v) in inverters:
            nx = rails[_not(v)]
            dot(v, rails[v], 32)
            line(v, (rails[v], 32), (nx, 32), (nx, 38))
            items.append({"kind": "gate", "net": _not(v), "type": "NOT", "down": True, "x": nx - 8, "y": 38, "w": 16, "h": 20})
            line(_not(v), (nx, 58), (nx, bottom))
    outs = []
    for sig, cy, tall in rows:
        if sig in rails:
            dot(sig, rails[sig], cy)
            outs.append((sig, rails[sig], cy))
            continue
        g = by[sig]
        for k, p in enumerate(g.pins):
            py = cy - tall / 2 + tall * (k + 1) / (len(g.pins) + 1)
            dot(p, rails[p], py)
            line(p, (rails[p], py), (gate_x, py))
        items.append({"kind": "gate", "net": sig, "type": g.kind, "down": False, "x": gate_x, "y": cy - tall / 2, "w": 46, "h": tall})
        outs.append((sig, gate_x + 46, cy))
    n = len(outs)
    if level2:
        lanes = (n + 1) // 2
        last_x = gate_x + 46 + 26 + lanes * _LANE
        mid = (outs[0][2] + outs[-1][2]) / 2
        tall = max(40.0, n * _PIN)
        for k, (sig, sx, sy) in enumerate(outs):
            qy = mid - tall / 2 + tall * (k + 1) / (n + 1)
            lane = last_x - 14 - min(k, n - 1 - k) * _LANE  # las de fuera doblan más tarde: así no se cruzan
            line(sig, (sx, sy), (lane, sy), (lane, qy), (last_x, qy))
        items.append({"kind": "gate", "net": "#out", "type": level2.kind, "down": False, "x": last_x, "y": mid - tall / 2, "w": 46, "h": tall})
        end = ("#out", last_x + 46, mid)
        bottom = max(bottom, mid + tall / 2 + 6)
    else:
        end = outs[0]
        if net.out == "#1'" and "#1" in by:                 # una sola puerta negada y su inversor
            sig, sx, sy = end
            line(sig, (sx, sy), (sx + 26, sy))
            items.append({"kind": "gate", "net": "#1'", "type": "NOT", "down": False, "x": sx + 26, "y": sy - 11, "w": 26, "h": 22})
            end = ("#1'", sx + 52, sy)
    sig, sx, sy = end
    ex = max(sx + 30, gate_x)
    line(sig, (sx, sy), (ex, sy))
    word(name, ex + 6, sy, sig, "right")
    return Drawing(net, tuple(items), ex + 20 + 9 * len(name), bottom + 6)


__all__ = ["STYLE", "STYLES", "Drawing", "Gate", "Net", "check", "draw", "terms_of", "wire"]
