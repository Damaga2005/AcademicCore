# SPDX-License-Identifier: MIT
"""Colocar un circuito digital de izquierda a derecha, sin Qt: cada elemento en la columna que le toca y a la altura de lo que recibe."""

from __future__ import annotations

from academic_core.domain.digital import esquema as E
from academic_core.ui import digital_geometria as G

_GAP = 2                                                    # celdas entre dos elementos de una columna


def _levels(ids: list[str], into: dict[str, list[str]]) -> dict[str, int]:
    """La cadena más larga que llega a cada uno; lo que cierra un lazo no cuenta."""
    level: dict[str, int] = {}
    for root in ids:
        stack, open_ = [(root, iter(into.get(root, ())))], {root}
        if root in level:
            continue
        best = {root: 0}
        while stack:
            at, rest = stack[-1]
            s = next(rest, None)
            if s is None:
                level[at] = best[at]
                open_.discard(at)
                stack.pop()
                if stack:
                    best[stack[-1][0]] = max(best[stack[-1][0]], level[at] + 1)
            elif s in level:
                best[at] = max(best[at], level[s] + 1)
            elif s not in open_:
                open_.add(s)
                best[s] = 0
                stack.append((s, iter(into.get(s, ()))))
    return level


def _settle(column: list[str], want: dict[str, float], high: dict[str, float], y: dict[str, float]) -> None:
    """Lo más cerca de donde quieren estar sin pisarse: los que chocan se mueven juntos."""
    blocks: list[list] = []                                 # [de quiénes, suma de los deseos, arriba, alto]
    for k in column:
        block = [[k], want[k], want[k], high[k]]
        while blocks and blocks[-1][2] + blocks[-1][3] + _GAP > block[2]:
            last = blocks.pop()
            shift = last[3] + _GAP
            total = last[1] + block[1] - shift * len(block[0])
            who = last[0] + block[0]
            block = [who, total, total / len(who), last[3] + _GAP + block[3]]
        blocks.append(block)
    for who, _total, top, _h in blocks:
        for k in who:
            y[k] = top
            top += high[k] + _GAP


def ordenar(design) -> None:
    """Cambia ``x`` e ``y`` de todo (y quita giros y volteos); las notas se quedan debajo."""
    els = design.elements
    notes = [k for k, e in els.items() if e["type"] == E.NOTE]
    ids = [k for k in els if k not in notes]
    if not ids:
        return
    for k in ids:
        els[k].pop("rot", None)
        els[k].pop("flip", None)
        els[k]["x"] = els[k]["y"] = 0
    # una etiqueta que recibe da su valor a las que se llaman igual
    links = [(s, d, p) for s, d, p in design.wires if d not in notes]
    into: dict[str, list[str]] = {}
    fed = {}
    for s, d, _p in links:
        into.setdefault(d, []).append(s.split(".")[0])
        if els[d]["type"] == E.LABEL:
            fed[els[d]["net"]] = d
    for k in ids:
        if els[k]["type"] == E.LABEL and k not in into and els[k]["net"] in fed:
            into[k] = [fed[els[k]["net"]]]
    level = _levels(ids, into)
    last = max(level.values())
    for k in ids:
        if els[k]["type"] == "OUTPUT":
            level[k] = max(last, 1)
        elif els[k]["type"] in E.CONSTS:
            level[k] = max(0, min((level[d] for s, d, _p in links if s == k), default=1) - 1)
    columns = [[k for k in ids if level[k] == c] for c in range(max(level.values()) + 1)]
    high = {k: G.tamano(els[k])[1] for k in ids}
    y: dict[str, float] = {}
    for col in columns:
        top = 0.0
        for k in col:
            y[k] = top
            top += high[k] + _GAP

    def port(k: str, ref: str | None, p: int | None) -> float:
        return G.pin(els[k], p)[1] if ref is None else G.punto_de_origen(els, ref)[1]

    offset = [(s.split(".")[0], port(s.split(".")[0], s, None), d, port(d, None, p)) for s, d, p in links]
    before: dict[str, list] = {}
    after: dict[str, list] = {}
    for s, a, d, b in offset:
        if s != d:
            before.setdefault(d, []).append((s, a - b))     # y[d] = y[s] + a − b: el cable, recto
            after.setdefault(s, []).append((d, b - a))
    for turn in range(8):
        right = turn % 2 == 0
        for col in columns if right else reversed(columns):
            want = {}
            for k in col:
                near = (before if right else after).get(k) or (after if right else before).get(k) or [(k, 0.0)]
                want[k] = sum(y[o] + dy for o, dy in near) / len(near)
            order = sorted(col, key=lambda k: want[k] + high[k] / 2)
            _settle(order, want, high, y)
            columns[columns.index(col)] = order
    x = 1
    for c, col in enumerate(columns):
        for k in col:
            els[k]["x"] = x
        nets = {s for s, d, _p in links if level[s.split(".")[0]] <= c < level[d] or level[d] <= c < level[s.split(".")[0]] or level[s.split(".")[0]] == level[d] == c}
        x += int(max((G.tamano(els[k])[0] for k in col), default=0)) + 3 + min(8, len(nets) // 2)
    top = min(y.values())
    for col in columns:                                     # enteros y sin que el redondeo junte dos
        low = 1
        for k in col:
            els[k]["y"] = low = max(low, round(y[k] - top) + 1)
            low += int(high[k]) + 1
    low = max(els[k]["y"] + int(high[k]) for k in ids) + 2
    for k in notes:
        els[k]["x"], els[k]["y"] = 1, low
        low += 3


__all__ = ["ordenar"]
