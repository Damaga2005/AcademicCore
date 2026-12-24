# SPDX-License-Identifier: MIT
"""Dibujar una netlist (CI-14): sitio para cada pieza, cables, masas y nombres.

La colocación solo busca que se lea bien; que el dibujo **sea** esa netlist lo garantiza el final:
:func:`_finish` compara cada trozo de cable con el nodo que le toca y une con el mismo nombre lo que haya
quedado separado. Si algo queda unido de más, se dibuja con nombres y sin cables (:func:`_flags`).
"""

from __future__ import annotations

import re

from academic_core.application.circuit_sketch import (PINS, Line, Nets, Part, Point, Sketch, is_ground, on_segment,
                                                      same_wiring)

_STEP = 5          # separación entre ramas que cuelgan
_SPAN = 9          # entre nodos de la fila de arriba
_DROP = 7          # de la fila de arriba a la masa


class _Board:
    """El dibujo a medio hacer: una pieza solo entra si no pisa otra ni une dos nodos distintos."""

    def __init__(self, extra: list[str]) -> None:
        self.s = Sketch(extra=list(extra))
        self.want: list[tuple[Point, str]] = []
        self.boxes: list[tuple[float, float, float, float]] = []
        self.placed: set[str] = set()

    def put(self, line: Line, points: list[Point], wires: list[list[Point]] = (), marks: list[tuple[Point, str]] = ()) -> bool:
        xs, ys = [p[0] for p in points], [p[1] for p in points]
        if len(points) == 2:                            # el cuerpo, sin las patillas
            wide = min(ys) == max(ys)
            box = (min(xs) + (1 if wide else -0.9), min(ys) + (-0.9 if wide else 1),
                   max(xs) - (1 if wide else -0.9), max(ys) - (-0.9 if wide else 1))
        else:
            box = (min(xs) + 0.4, min(ys) + 0.2, max(xs) + 0.4, max(ys) - 0.2)
        if line.kind == "O":
            box = (box[0], box[1] - 1, box[2] - 1, box[3] + 1)
        if any(box[0] < b[2] and b[0] < box[2] and box[1] < b[3] and b[1] < box[3] for b in self.boxes):
            return False
        names = [str(i + 1) for i in range(len(points))] if line.kind == "X" else PINS[line.kind]
        trial = self.s.copy()
        trial.parts.append(Part(line.ref, line.kind, dict(zip(names, points, strict=True)), line.tail, line.bulk))
        trial.wires += [list(w) for w in wires if w[0] != w[-1]]
        want = [*self.want, *zip(points, line.nodes, strict=True), *marks]
        if not _agrees(trial, want):
            return False
        # un cable no pasa por encima del cuerpo de otra pieza
        if any(_crosses(w, b) for w in wires for b in self.boxes) or any(_crosses(w, box) for w in self.s.wires):
            return False
        self.s, self.want = trial, want
        self.boxes.append(box)
        self.placed.add(line.ref)
        return True

    def join(self, points: list[Point], net: str) -> bool:
        trial = self.s.copy()
        trial.wires.append(list(points))
        want = [*self.want, (points[0], net)]
        if any(_crosses(points, b) for b in self.boxes) or not _agrees(trial, want):
            return False
        self.s, self.want = trial, want
        return True


def _crosses(w: list[Point], box: tuple) -> bool:
    x0, y0, x1, y1 = box[0] + 0.3, box[1] + 0.3, box[2] - 0.3, box[3] - 0.3
    return any(min(a[0], b[0]) < x1 and max(a[0], b[0]) > x0 and min(a[1], b[1]) < y1 and max(a[1], b[1]) > y0
               for a, b in zip(w, w[1:], strict=False))


def _agrees(s: Sketch, want: list[tuple[Point, str]]) -> bool:
    nets, seen = Nets(s), {}
    for p, n in want:
        if p in nets.points and seen.setdefault(nets.island(p), n) != n:
            return False
    return True


def _finish(b: _Board) -> Sketch:
    """Masas y nombres: los nodos con nombre propio, y los que han quedado en varios trozos."""
    nets = Nets(b.s)
    spots: dict[str, dict[Point, Point]] = {}
    ends: dict[Point, list[Point]] = {}
    for p, n in b.want:
        if p not in nets.points:
            continue
        here = spots.setdefault("0" if is_ground(n) else n, {})
        root = nets.island(p)
        better = max(p, here.get(root, p), key=lambda q: (q[1], q[0])) if is_ground(n) else p
        here[root] = better
        ends.setdefault(root, []).append(p)
    for n, here in spots.items():
        if n == "0":
            b.s.grounds += [_middle(b.s, p) for p in here.values()]
        elif len(here) > 1 or not re.fullmatch(r"n\d+", n):
            for root in here:                           # el hueco puede añadir un cable: rehace ``b.s``
                spot = _open_spot(b, nets, root, ends[root], n)
                b.s.labels.append((n, spot))
    return b.s


def _open_spot(b: _Board, nets: Nets, root: Point, ends: list[Point], net: str) -> Point:
    """Dónde cabe el nombre de ese trozo: un punto sin nada encima; si no lo hay, un ramal corto al lado."""
    here = [p for p in nets.points if nets.island(p) == root]

    def busy(p: Point) -> bool:
        above = (p[0], p[1] - 0.6)
        return (any(x0 - 0.8 < p[0] < x1 + 0.8 and y0 - 0.2 < p[1] - 0.8 < y1 + 0.4 for x0, y0, x1, y1 in b.boxes)
                or any(on_segment(above, a, c) for a, c in nets.segments)
                or any(on_segment(above, *part.pins.values()) for part in b.s.parts if part.two)
                or any(abs(p[0] - q[0]) < 1.6 and abs(p[1] - q[1]) < 1 for _n, q in b.s.labels))
    free = [p for p in here if not busy(p)]
    if free:
        return min(free, key=lambda p: (p[1], p[0]))
    for p in sorted(ends, key=lambda q: (q[1], q[0])):
        for dx in (2, -2, 3, -3):
            q = (p[0] + dx, p[1])
            if busy(q):
                continue
            if any(on_segment(q, a, c) and nets.island(a) == root for a, c in nets.segments) or b.join([p, q], net):
                return q
    return min(here, key=lambda p: (p[1], p[0]))


def _middle(s: Sketch, p: Point) -> Point:
    """La masa, a mitad del cable de abajo si es una sola línea recta."""
    for w in s.wires:
        if len(w) == 2 and w[0][1] == w[1][1] == p[1] and on_segment(p, w[0], w[1]):
            x = round((w[0][0] + w[1][0]) / 2)
            pins = {q for part in s.parts for q in part.pins.values()}
            return next(((x + d, p[1]) for d in (0, 1, -1, 2) if (x + d, p[1]) not in pins), p)
    return p


def _shift(s: Sketch) -> Sketch:
    pts = [q for p in s.parts for q in p.pins.values()] + [q for w in s.wires for q in w]
    if not pts:
        return s
    dx, dy = 3 - min(x for x, _y in pts), 3 - min(y for _x, y in pts)

    def go(p: Point) -> Point:
        return p[0] + dx, p[1] + dy
    for part in s.parts:
        part.pins = {n: go(q) for n, q in part.pins.items()}
    s.wires = [[go(q) for q in w] for w in s.wires]
    s.grounds = [go(q) for q in s.grounds]
    s.labels = [(n, go(q)) for n, q in s.labels]
    return s


# -- solo piezas de dos terminales: nodos en fila arriba, masa abajo ----------------------------------
def _ladder(lines: list[Line], extra: list[str]) -> Sketch:
    b = _Board(extra)
    near: dict[str, list[str]] = {}
    for x in lines:
        p, q = x.nodes
        for n in (p, q):
            if not is_ground(n):
                near.setdefault(n, [])
        if not is_ground(p) and not is_ground(q) and p != q:
            near[p].append(q)
            near[q].append(p)
    source = next((x for x in lines if x.kind == "V"), lines[0])
    order: list[str] = []
    for start in [n for n in source.nodes if not is_ground(n)] + list(near):
        queue = [start]
        while queue:
            n = queue.pop(0)
            if n not in order:
                order.append(n)
                queue += [m for m in near[n] if m not in order]
    hang = {n: [x for x in lines if n in x.nodes and any(is_ground(m) for m in x.nodes)] for n in order}
    at, x = {}, 0.0
    for n in order:
        width = max(0, len(hang[n]) - 1) * _STEP
        at[n] = (x, x + width)
        x += width + _SPAN
    for n in order:
        x0, x1 = at[n]
        if x1 > x0:
            b.join([(x0, 0), (x1, 0)], n)
        for i, line in enumerate(hang[n]):
            top, low = (x0 + i * _STEP, 0.0), (x0 + i * _STEP, float(_DROP))
            b.put(line, [low if is_ground(m) else top for m in line.nodes])
    used, level = set(), 0
    for line in lines:
        p, q = line.nodes
        if is_ground(p) or is_ground(q) or p == q:
            continue
        i, j = sorted((order.index(p), order.index(q)))
        xa, xb = at[order[i]][1], at[order[j]][0]
        if j == i + 1 and (i, j) not in used:
            used.add((i, j))
            ends = {order[i]: (xa, 0.0), order[j]: (xb, 0.0)}
            b.put(line, [ends[p], ends[q]])
            continue
        level += 1
        xa, y = at[order[i]][0], -3.0 * level
        ends = {order[i]: (xa, y), order[j]: (xb, y)}
        b.put(line, [ends[p], ends[q]], [[(xa, 0.0), (xa, y)], [(xb, 0.0), (xb, y)]])
    lows = sorted({q[0] for part in b.s.parts for q in part.pins.values() if q[1] == _DROP})
    if len(lows) > 1:
        b.join([(lows[0], _DROP), (lows[-1], _DROP)], "0")
    _rest(b, lines)
    return _finish(b)


# -- con transistores u operacionales -----------------------------------------------------------------
def _stages(lines: list[Line], extra: list[str]) -> Sketch:
    b = _Board(extra)
    supply = {n for x in lines if x.kind == "V" and any(is_ground(m) for m in x.nodes) and "ac" not in x.tail.lower().split()
              for n in x.nodes if not is_ground(n)
              and (re.fullmatch(r"(?i)[+-]?v?(cc|dd|ee|ss|bb|al|alim|\+|-)\d*", n) or sum(n in y.nodes for y in lines) > 2)}
    active = [x for x in lines if len(x.nodes) > 2]
    signal = next((x for x in lines if x.kind == "V" and "ac" in x.tail.lower().split()), None)
    active.sort(key=lambda x: _hops(lines, signal.nodes[0] if signal else "", x, supply))
    twos = [x for x in lines if len(x.nodes) == 2]
    pins_of = {n for x in active for n in x.nodes}

    def loose(net: str) -> list[tuple[Line, str]]:
        """Las piezas aún sin sitio que tocan ``net``, con su otro nodo."""
        return [(x, x.nodes[1] if x.nodes[0] == net else x.nodes[0]) for x in twos
                if x.ref not in b.placed and net in x.nodes and x.nodes[0] != x.nodes[1]]

    def ends(x: Line, net: str, here: Point, there: Point) -> list[Point]:
        return [here, there] if x.nodes[0] == net else [there, here]

    def tower(net: str, p: Point, up: bool, wanted) -> None:
        """Apila las ramas de ``net`` que van a ``wanted``, hacia arriba o hacia abajo, desde ``p``."""
        k = 0
        for x, other in loose(net):
            if not wanted(other):
                continue
            for d in (0, 5, 10, 15) if up else (0, 5, 10, 15):
                here = (p[0] + (k + d if k else d), p[1])
                there = (here[0], p[1] + (-6 if up else 6))
                if b.put(x, ends(x, net, here, there), [[p, here]] if here != p else []):
                    k += 5
                    break

    known: dict[str, Point] = {}                         # nodos ya dibujados de la etapa en curso

    def over(x: Line, net: str, p: Point, q: Point) -> bool:
        """Una pieza que une ``p`` con ``q`` por encima de la etapa."""
        top = min(p[1], q[1])
        for y in (top - 4, top - 7, top - 10, top - 13):
            here, there = (p[0], y), (q[0], y)
            if b.put(x, ends(x, net, here, there), [[p, here], [there, q]]):
                return True
        return False

    def aside(net: str, p: Point, way: int, depth: int = 0) -> None:
        """Las ramas de ``net`` a otro nodo, en horizontal; en su otro extremo cuelga lo que va a masa."""
        row = 0
        for x, other in loose(net):
            if is_ground(other) or other in supply or (other in pins_of and way < 0):
                continue
            here, there = (p[0], p[1] + row), (p[0] + 7 * way, p[1] + row)
            if b.put(x, ends(x, net, here, there), [[p, here]] if row else []):
                far = (there[0] + 2 * way, there[1])
                if loose(other) and b.join([there, far], other):
                    known[other] = far
                    tower(other, far, False, is_ground)
                    if depth < 4 and way < 0:
                        aside(other, far, way, depth + 1)
                row += 3

    x0 = 0.0
    for a in active:
        if a.kind == "O":
            plus, minus, out = a.nodes
            pm, pp, po = (x0, 0.0), (x0, 2.0), (x0 + 7, 1.0)
            if not b.put(a, [pp, pm, po]):
                x0 += 24
                continue
            known.clear()
            side = (x0 + 9, 1.0)
            start, stop = pm, po                        # hasta dónde llega ya el cable de cada pin
            if minus == out:
                b.join([pm, (x0 - 1, 0.0), (x0 - 1, -2.0), (x0 + 9, -2.0), side, po], out)
            elif not is_ground(minus) and loose(minus):
                near, left = (x0 - 2, 0.0), (x0 - 4, 0.0)
                if any(other == out for _x, other in loose(minus)) and b.join([pm, near], minus) and b.join([po, side], out):
                    start, stop = near, side
                    for x, other in loose(minus):
                        if other == out:                # la realimentación, por encima
                            over(x, minus, near, side)
                if loose(minus) and b.join([start, left], minus):
                    known[minus] = left
                    tower(minus, left, False, is_ground)
                    aside(minus, left, -1)
            if is_ground(plus):
                b.join([pp, (x0 - 1, 2.0), (x0 - 1, 3.0)], plus)
                b.want.append(((x0 - 1, 3.0), plus))
            elif loose(plus):
                low = (x0 - 1, 4.0)
                if b.join([pp, (x0 - 1, 2.0), low], plus):
                    known[plus] = low
                    tower(plus, low, False, is_ground)
                    aside(plus, low, -1)
            for x, other in loose(out):
                if other in known:
                    over(x, other, known[other], side)
            right = (x0 + 11, 1.0)
            if (loose(out) or not re.fullmatch(r"n\d+", out)) and b.join([side if minus == out else stop, right], out):
                tower(out, right, False, is_ground)
                aside(out, right, 1)
            x0 += 26
            continue
        if a.kind == "X":
            half = (len(a.nodes) + 1) // 2
            pts = [(x0, 2.0 * i) for i in range(half)] + [(x0 + 8, 2.0 * i) for i in range(len(a.nodes) - half)]
            b.put(a, pts)
            x0 += 20
            continue
        top, base, low = a.nodes                        # c b e / d g s
        inverted = _is_p(a, extra)
        pc, pb, pe = (x0 + 4, 2.0 if inverted else -2.0), (x0, 0.0), (x0 + 4, -2.0 if inverted else 2.0)
        if not b.put(a, [pc, pb, pe]):
            x0 += 24
            continue
        hi, lo = ((low, pe), (top, pc)) if inverted else ((top, pc), (low, pe))
        for (net, p), up in ((hi, True), (lo, False)):
            if is_ground(net) or net in supply:
                continue
            spot = (p[0], p[1] + (-1 if up else 1))
            if loose(net) and b.join([p, spot], net):
                tower(net, spot, up, (lambda n: n in supply) if up else (lambda n: is_ground(n) or n in supply))
                if up:
                    out = (spot[0] + 3, spot[1])
                    if loose(net) and b.join([spot, out], net):
                        aside(net, out, 1)
                        tower(net, out, False, is_ground)
                elif loose(net) and b.join([spot, (spot[0] + 3, spot[1])], net):
                    aside(net, (spot[0] + 3, spot[1]), 1)
        left = (x0 - 4, 0.0)
        if not is_ground(base) and loose(base) and b.join([pb, left], base):
            tower(base, left, True, lambda n: n in supply)
            tower(base, left, False, is_ground)
            aside(base, left, -1)
        x0 += 26
    _rest(b, lines)
    return _finish(b)


def _hops(lines: list[Line], start: str, goal: Line, supply: set[str]) -> int:
    seen, edge, k = {start}, {start}, 0
    while edge:
        if edge & set(goal.nodes):
            return k
        edge = {n for x in lines if edge & set(x.nodes) for n in x.nodes
                if n not in seen and not is_ground(n) and n not in supply}
        seen |= edge
        k += 1
    return 99


def _is_p(line: Line, extra: list[str]) -> bool:
    name = line.tail.split()[0] if line.tail else ""
    return any(re.match(rf"\.model\s+{re.escape(name)}\s+(pnp|pmos|pjf)\b", x, re.I) for x in extra) if name else False


def _rest(b: _Board, lines: list[Line]) -> None:
    """Lo que no ha encontrado sitio, en una fila aparte; se une por el nombre del nodo."""
    pts = [q for p in b.s.parts for q in p.pins.values()] + [q for w in b.s.wires for q in w]
    y = max((p[1] for p in pts), default=-6) + 5
    x = min((p[0] for p in pts), default=0)
    for line in lines:
        if line.ref in b.placed:
            continue
        while not b.put(line, _alone(line, x, y)):
            x += 1
        x += 6 if len(line.nodes) == 2 else 14
        if x > max((p[0] for p in pts), default=0) + 20 and x > 60:
            x, y = min((p[0] for p in pts), default=0), y + 11


def _alone(line: Line, x: float, y: float) -> list[Point]:
    if line.kind == "X":
        half = (len(line.nodes) + 1) // 2
        return [(x, y + 2 * i) for i in range(half)] + [(x + 8, y + 2 * i) for i in range(len(line.nodes) - half)]
    if line.kind == "O":
        return [(x, y + 2), (x, y), (x + 7, y + 1)]
    if len(line.nodes) == 3:
        return [(x + 4, y), (x, y + 2), (x + 4, y + 4)]
    return [(x, y + 5), (x, y)] if is_ground(line.nodes[0]) else [(x, y), (x, y + 5)]


def _flags(lines: list[Line], extra: list[str]) -> Sketch:
    b = _Board(extra)
    _rest(b, lines)
    return _finish(b)


def draw(lines: list[Line], extra: list[str]) -> Sketch:
    """El dibujo de esa netlist. Se comprueba que es ella; si no, se rehace con nombres en vez de cables."""
    if not lines:
        return Sketch(extra=list(extra))
    way = _stages if any(len(x.nodes) > 2 for x in lines) else _ladder
    for draw_with in (way, _flags):
        s = draw_with(lines, extra)
        s.parts.sort(key=lambda p: next(i for i, x in enumerate(lines) if x.ref == p.ref))
        if same_wiring(_named(s.lines(), lines), lines):
            return _shift(s)
    raise ValueError("no se ha podido dibujar esta netlist; se puede resolver igual desde su texto")


def _named(found: list[Line], lines: list[Line]) -> list[Line]:
    """Los nodos ``n1``, ``n2``… sin rótulo pueden salir en otro orden: se renombran si casan uno a uno."""
    names: dict[str, str] = {}
    for f, x in zip(found, lines, strict=True):
        for a, b in zip(f.nodes, x.nodes, strict=True):
            names.setdefault(a, b)
    if len(set(names.values())) < len(names):
        return found
    return [Line(f.ref, f.kind, [names[n] for n in f.nodes], f.tail, f.bulk) for f in found]


__all__ = ["draw"]
