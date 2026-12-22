# SPDX-License-Identifier: MIT
"""Un circuito dibujado a mano: piezas con sus pines en una rejilla, cables, masas y nombres de nodo.

El dibujo es la fuente y la netlist sale de él (:meth:`Sketch.text`): los nodos se deducen de lo que se
toca. Los nombres que escribe la persona (``RB1``, ``VCC``, ``salida``) se conservan. No calcula nada del
circuito: eso es del motor, que recibe ese texto.
"""

from __future__ import annotations

import copy
import math
import re
from dataclasses import asdict, dataclass, field

Point = tuple[float, float]

#: pines de cada pieza, en el orden de la netlist
PINS = {"R": ("1", "2"), "C": ("1", "2"), "L": ("1", "2"), "V": ("1", "2"), "I": ("1", "2"), "D": ("1", "2"),
        "S": ("1", "2"), "E": ("1", "2"), "G": ("1", "2"), "F": ("1", "2"), "H": ("1", "2"),
        "Q": ("c", "b", "e"), "J": ("d", "g", "s"), "M": ("d", "g", "s"), "O": ("+", "−", "salida")}
NAMES = {"R": "Resistencia", "C": "Condensador", "L": "Bobina", "V": "Fuente de tensión", "I": "Fuente de corriente",
         "D": "Diodo", "S": "Interruptor", "E": "Fuente de tensión controlada por tensión",
         "G": "Fuente de corriente controlada por tensión", "F": "Fuente de corriente controlada por corriente",
         "H": "Fuente de tensión controlada por corriente", "Q": "Transistor bipolar", "J": "Transistor JFET",
         "M": "Transistor MOSFET", "O": "Amplificador operacional", "X": "Bloque"}
UNITS = {"R": "Ω", "C": "F", "L": "H", "V": "V", "I": "A"}

#: herramienta → (letra, resto de la línea). Las de tres pines se ponen con un clic
NEW = {"R": ("R", "1k"), "C": ("C", "1u"), "L": ("L", "1m"), "V": ("V", "5"), "VA": ("V", "AC 1"), "I": ("I", "1m"),
       "D": ("D", "DMOD"), "S": ("S", "abierto cerrado"), "E": ("E", ""), "G": ("G", ""), "F": ("F", ""), "H": ("H", ""),
       "Q": ("Q", "QN"), "QP": ("Q", "QP"), "M": ("M", "MN"), "MP": ("M", "MP"), "OA": ("O", "")}
MODELS = {"DMOD": ".model DMOD D(Is=1e-14)", "QN": ".model QN NPN(Bf=100)", "QP": ".model QP PNP(Bf=100)",
          "MN": ".model MN NMOS(Kp=2m Vto=1)", "MP": ".model MP PMOS(Kp=2m Vto=-1)"}
_AT = {"Q": {"b": (0, 0), "c": (4, -2), "e": (4, 2)}, "QP": {"b": (0, 0), "c": (4, 2), "e": (4, -2)},
       "M": {"g": (0, 0), "d": (4, -2), "s": (4, 2)}, "MP": {"g": (0, 0), "d": (4, 2), "s": (4, -2)},
       "OA": {"−": (0, 0), "+": (0, 2), "salida": (7, 1)}}
GROUND = ("0", "gnd", "tierra", "masa")
_ORDER = {"abierto": False, "cerrado": True, "open": False, "closed": True}


@dataclass
class Part:
    ref: str
    kind: str
    pins: dict[str, Point]
    tail: str = ""
    bulk: str = ""          # MOSFET: nodo del sustrato si no es el de la fuente

    @property
    def two(self) -> bool:
        return len(self.pins) == 2 and self.kind != "X"


@dataclass
class Line:
    """Un elemento de la netlist, antes de tener sitio en el dibujo."""

    ref: str
    kind: str
    nodes: list[str]
    tail: str = ""
    bulk: str = ""

    def text(self) -> str:
        n, tail = self.nodes, self.tail
        if self.kind == "M":
            n = [*n, self.bulk or n[2]]
        elif self.kind == "O" and self.ref[0].upper() == "E":
            n, tail = [n[2], "0", n[0], n[1]], tail or "1e6"
        return " ".join(x for x in (self.ref, *n, tail) if x)


def logical_lines(text: str) -> list[str]:
    """Las líneas de una netlist con las continuaciones («+ …») unidas y sin comentarios al final."""
    out: list[str] = []
    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith("+") and out:
            out[-1] += " " + line[1:].strip()
        elif line:
            out.append(line if line.startswith("*") else line.split(";")[0].rstrip())
    return [x for x in out if x]


def _gain(text: str) -> float:
    from academic_core.domain.circuits.circuits.spice import _valor_spice
    try:
        return abs(float(_valor_spice(text, "1").value))
    except Exception:  # noqa: BLE001 — una expresión o un parámetro: no es la ganancia de un op-amp
        return 0.0


def read(text: str) -> tuple[list[Line], list[str], list[str]]:
    """``(elementos, otras líneas, problemas)`` de una netlist; aquí no se comprueban los valores."""
    lines, extra, problems = [], [], []
    inside, seen = False, set()
    for line in logical_lines(text):
        low = line.lower()
        if low.startswith(".subckt"):
            inside = True
        if inside or line[0] in ".*" or line[0].upper() == "K":
            extra.append(line)
            inside = inside and not low.startswith(".ends")
            continue
        t = line.split()
        ref, kind = t[0], t[0][0].upper()
        if ref.upper() in seen:
            problems.append(f"{ref} está dos veces")
            continue
        seen.add(ref.upper())
        bulk = ""
        if kind == "X":
            nodes, tail = t[1:-1], t[-1] if len(t) > 1 else ""
        elif kind == "T":
            nodes, tail = t[1:5], " ".join(t[5:])
        elif kind not in PINS:
            problems.append(f"no sé qué es «{line}»: la primera letra dice el tipo (R, C, L, V, I, D, Q, M, J, O, E, G, F, H, S)")
            continue
        else:
            n = len(PINS[kind]) + (kind == "M")
            nodes, tail = t[1:1 + n], " ".join(t[1 + n:])
            if len(nodes) < n:
                problems.append(f"a «{line}» le faltan nodos")
                continue
            if kind == "M":
                bulk = "" if nodes[3] == nodes[2] else nodes[3]
                nodes = nodes[:3]
        if kind in ("X", "T") and len(nodes) < 2:
            problems.append(f"a «{line}» le faltan nodos")
            continue
        if kind == "E" and is_ground(nodes[1]) and len(t) == 6 and _gain(t[5]) >= 1000:
            kind, nodes, tail = "O", [t[3], t[4], nodes[0]], t[5]     # una E de ganancia enorme es un op-amp
        lines.append(Line(ref, "X" if kind == "T" else kind, nodes, tail, bulk))
    return lines, extra, problems


def is_ground(name: str) -> bool:
    return name.lower() in GROUND


def write(lines: list[Line], extra: list[str]) -> str:
    return "\n".join([x.text() for x in lines] + extra)


def on_segment(p: Point, a: Point, b: Point) -> bool:
    cross = (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])
    return (abs(cross) < 1e-6 and min(a[0], b[0]) - 1e-6 <= p[0] <= max(a[0], b[0]) + 1e-6
            and min(a[1], b[1]) - 1e-6 <= p[1] <= max(a[1], b[1]) + 1e-6)


def distance(p: Point, a: Point, b: Point) -> float:
    dx, dy = b[0] - a[0], b[1] - a[1]
    size = dx * dx + dy * dy
    t = max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / size)) if size else 0.0
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)


def corner(a: Point, b: Point) -> Point:
    """El otro extremo de un tramo recto desde ``a`` hacia ``b``."""
    return (b[0], a[1]) if abs(b[0] - a[0]) >= abs(b[1] - a[1]) else (a[0], b[1])


class Nets:
    """Qué está unido con qué: nombre del nodo de cada punto del dibujo."""

    def __init__(self, sketch: Sketch) -> None:
        self._up: dict[Point, Point] = {}
        self.segments = [(tuple(w[i]), tuple(w[i + 1])) for w in sketch.wires for i in range(len(w) - 1)]
        pins = [(p, part, name) for part in sketch.parts for name, p in part.pins.items()]
        spots = [p for p, _part, _n in pins] + list(sketch.grounds) + [p for _n, p in sketch.labels]
        for a, b in self.segments:
            self._join(a, b)
            spots += [a, b]
        for p in spots:
            self._add(p)
            for a, b in self.segments:
                if on_segment(p, a, b):
                    self._join(p, a)
        first: dict[str, Point] = {}
        for n, p in sketch.labels:                     # el mismo nombre en dos sitios los une
            self._join(p, first.setdefault("0" if is_ground(n) else n, p))
        for p in sketch.grounds:
            self._join(p, first.setdefault("0", p))
        self._names: dict[Point, str] = {}
        self.clashes: list[tuple[str, str]] = []
        for n, p in [("0", q) for q in sketch.grounds] + [("0" if is_ground(n) else n, p) for n, p in sketch.labels]:
            other = self._names.setdefault(self._root(p), n)
            if other != n:
                self.clashes.append((other, n))
        used, k = {*self._names.values(), *(p.bulk for p in sketch.parts)}, 1
        for p in sorted({q for q, _part, _n in pins}):
            root = self._root(p)
            if root not in self._names:
                while f"n{k}" in used:
                    k += 1
                self._names[root] = f"n{k}"
                used.add(f"n{k}")
        self.points = list(dict.fromkeys(spots))

    def _add(self, p: Point) -> None:
        self._up.setdefault(p, p)

    def _root(self, p: Point) -> Point:
        while self._up[p] != p:
            self._up[p] = p = self._up[self._up[p]]
        return p

    def _join(self, a: Point, b: Point) -> None:
        self._add(a)
        self._add(b)
        self._up[self._root(a)] = self._root(b)

    def at(self, p: Point) -> str:
        return self._names.get(self._root(p), "") if p in self._up else ""

    def island(self, p: Point) -> Point:
        return self._root(p)


@dataclass
class Sketch:
    parts: list[Part] = field(default_factory=list)
    wires: list[list[Point]] = field(default_factory=list)
    grounds: list[Point] = field(default_factory=list)
    labels: list[tuple[str, Point]] = field(default_factory=list)
    extra: list[str] = field(default_factory=list)      # .model, .subckt…, K y comentarios, tal cual

    # -- ida y vuelta ---------------------------------------------------------------------------
    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> Sketch:
        def pt(p) -> Point:
            x, y = float(p[0]), float(p[1])
            if not (math.isfinite(x) and math.isfinite(y) and abs(x) < 1e5 and abs(y) < 1e5):
                raise ValueError("un punto del dibujo está fuera de sitio")
            return x, y
        s = cls([Part(str(p["ref"]), str(p["kind"]), {str(k): pt(v) for k, v in p["pins"].items()}, str(p.get("tail", "")),
                      str(p.get("bulk", ""))) for p in d.get("parts", [])],
                [[pt(p) for p in w] for w in d.get("wires", [])], [pt(p) for p in d.get("grounds", [])],
                [(str(n), pt(p)) for n, p in d.get("labels", [])], [str(x) for x in d.get("extra", [])])
        for p in s.parts:
            if p.kind != "X" and set(p.pins) != set(PINS.get(p.kind, ())):
                raise ValueError(f"{p.ref}: los pines guardados no son los de esa pieza")
        return s

    def copy(self) -> Sketch:
        return copy.deepcopy(self)

    # -- netlist --------------------------------------------------------------------------------
    def lines(self, nets: Nets | None = None) -> list[Line]:
        nets = nets or Nets(self)
        return [Line(p.ref, p.kind, [nets.at(q) for q in p.pins.values()] if p.kind == "X" else
                     [nets.at(p.pins[n]) for n in PINS[p.kind]], p.tail, p.bulk) for p in self.parts]

    def text(self) -> str:
        return write(self.lines(), self.extra)

    def part(self, ref: str) -> Part | None:
        return next((p for p in self.parts if p.ref.upper() == ref.upper()), None)

    def warnings(self) -> list[str]:
        nets = Nets(self)
        count: dict[str, int] = {}
        for p in self.parts:
            for q in p.pins.values():
                count[nets.at(q)] = count.get(nets.at(q), 0) + 1
        out = [f"{p.ref}: pin {n} sin conectar" for p in self.parts for n, q in p.pins.items()
               if count[nets.at(q)] == 1 and nets.at(q) != "0"]
        if self.parts and not self.grounds and not any(is_ground(n) for n, _p in self.labels):
            out.append("falta la masa: pon el símbolo ⏚ en algún nodo")
        out += [f"«{a}» y «{b}» están en el mismo cable: quita uno" for a, b in nets.clashes]
        names = {nets.at(q) for p in self.parts for q in p.pins.values()}
        for p in self.parts:
            if p.kind in "EGFH":
                t = p.tail.split()
                if len(t) < (3 if p.kind in "EG" else 2):
                    out.append(f"{p.ref}: di qué la controla y su ganancia")
                elif p.kind in "EG":
                    out += [f"{p.ref}: no hay ningún nodo {n}" for n in t[:2] if n not in names and not is_ground(n)]
                elif self.part(t[0]) is None:
                    out.append(f"{p.ref}: no hay ninguna fuente {t[0]}")
        return out

    def dots(self) -> list[Point]:
        """Las uniones de tres o más ramas, que se marcan con un punto."""
        nets = Nets(self)
        degree: dict[Point, int] = {}
        for p in self.parts:
            for q in p.pins.values():
                degree[q] = degree.get(q, 0) + 1
        for a, b in nets.segments:
            for q in (a, b):
                degree[q] = degree.get(q, 0) + 1
        return [q for q in nets.points if degree.get(q, 0) + sum(
            2 for a, b in nets.segments if q not in (a, b) and on_segment(q, a, b)) >= 3]

    # -- editar ---------------------------------------------------------------------------------
    def next_ref(self, letter: str) -> str:
        used, k = {p.ref.upper() for p in self.parts}, 1
        while f"{letter}{k}" in used:
            k += 1
        return f"{letter}{k}"

    def _model(self, tail: str) -> None:
        name = tail.split()[0] if tail else ""
        if name in MODELS and not any(re.match(rf"\.model\s+{re.escape(name)}\b", x, re.I) for x in self.extra):
            self.extra.append(MODELS[name])

    def add(self, tool: str, a: Point, b: Point | None = None) -> str:
        """Pone una pieza: de dos terminales entre ``a`` y ``b``; de tres, con su primer pin en ``a``."""
        letter, tail = NEW[tool]
        if tool in _AT:
            pins = {n: (a[0] + _AT[tool][n][0], a[1] + _AT[tool][n][1]) for n in PINS[letter]}
        else:
            end = corner(a, b or a)
            if math.dist(a, end) < 2:
                return ""
            pins = {"1": a, "2": end}
        ref = self.next_ref(letter)
        self.parts.append(Part(ref, letter, pins, tail))
        if letter in "DQM":
            self._model(tail)
        return ref

    def wire(self, a: Point, b: Point) -> None:
        if a == b:
            return
        c = corner(a, b)
        self.wires.append([a, b] if c == b else [a, c, b])

    def label(self, name: str, p: Point) -> None:
        """Nombra el nodo de ``p``; si ese cable ya tenía otro nombre, lo cambia."""
        nets = Nets(self)
        root = nets.island(p) if p in nets.points else None
        self.labels = [(n, q) for n, q in self.labels if not (root is not None and nets.island(q) == root) and q != p]
        self.labels.append((name, p))

    def rename(self, ref: str, new: str) -> None:
        part = self.part(ref)
        kind = part.kind
        if not re.fullmatch(r"[A-Za-z][\w.]*", new) or (new[0].upper() != kind and not (kind == "O" and new[0].upper() == "E")):
            raise ValueError(f"el nombre tiene que empezar por {kind}: esa letra dice qué pieza es")
        other = self.part(new)
        if other is not None and other is not part:
            raise ValueError(f"ya hay una pieza {new}")
        for p in self.parts:                            # las controladas por su corriente la siguen
            if p.kind in "FH" and p.tail.split()[:1] == [part.ref]:
                p.tail = " ".join([new, *p.tail.split()[1:]])
        part.ref = new

    def remove(self, ref: str) -> None:
        self.parts = [p for p in self.parts if p.ref.upper() != ref.upper()]

    def erase(self, p: Point) -> bool:
        """Quita lo que hay en ``p``: una pieza, un tramo de cable, una masa o un nombre."""
        part = self.hit_part(p)
        if part is not None:
            self.remove(part.ref)
            return True
        for i, w in enumerate(self.wires):
            for k in range(len(w) - 1):
                if distance(p, w[k], w[k + 1]) < 0.35:
                    self.wires[i:i + 1] = [x for x in (w[:k + 1], w[k + 1:]) if len(x) > 1]
                    return True
        for box, spot in ((self.grounds, lambda g: g), (self.labels, lambda g: g[1])):
            for item in box:
                x, y = spot(item)
                if math.hypot(x - p[0], y + (0.5 if box is self.grounds else -0.8) - p[1]) < 0.9:
                    box.remove(item)
                    return True
        return False

    def duplicate(self, ref: str) -> str:
        part = self.part(ref)
        dy = max(4, 3 + max(q[1] for q in part.pins.values()) - min(q[1] for q in part.pins.values()))
        letter = "E" if part.kind == "O" and part.ref[0].upper() == "E" else part.kind
        new = Part(self.next_ref(letter), part.kind, {n: (x, y + dy) for n, (x, y) in part.pins.items()}, part.tail, part.bulk)
        self.parts.append(new)
        return new.ref

    def turn(self, ref: str, mirror: bool = False) -> None:
        """Gira 90° (o refleja) alrededor de su primer pin; lo conectado la sigue."""
        part = self.part(ref)
        x0, y0 = next(iter(part.pins.values()))
        self._replace(part, {n: ((2 * x0 - x, y) if mirror and len(part.pins) > 2 else (x0 - (y - y0), y0 + (x - x0)))
                             for n, (x, y) in part.pins.items()})

    def flip(self, ref: str) -> None:
        """Intercambia los dos terminales de una pieza de dos (la polaridad de una fuente o un diodo)."""
        part = self.part(ref)
        if part.two:
            part.pins = dict(zip(part.pins, reversed(part.pins.values()), strict=True))
        else:
            self.turn(ref, mirror=True)

    def move(self, ref: str, dx: float, dy: float) -> None:
        part = self.part(ref)
        if dx or dy:
            self._replace(part, {n: (x + dx, y + dy) for n, (x, y) in part.pins.items()})

    def _replace(self, part: Part, pins: dict[str, Point]) -> None:
        """Lleva los pines a su sitio nuevo y arrastra los cables. Si no hay forma de conservar las mismas
        conexiones, manda el dibujo: la pieza queda donde se ha puesto y la netlist cambia con ella."""
        want = _connections(self)
        base = self.copy()
        for flip in (False, True):
            trial = base.copy()
            t = trial.part(part.ref)
            for name, new in pins.items():
                old = t.pins[name]
                t.pins[name] = new
                trial._drag(old, new, flip)
            trial.wires = [w for w in (_tidy(w) for w in trial.wires) if len(w) > 1]
            if _connections(trial) == want:
                self.parts, self.wires, self.grounds, self.labels = trial.parts, trial.wires, trial.grounds, trial.labels
                return
        part.pins = pins

    def _drag(self, old: Point, new: Point, flip: bool) -> None:
        ends = [(w, i) for w in self.wires for i in (0, -1) if w[i] == old]
        others = (any(q == old for p in self.parts for q in p.pins.values()) or len(ends) > 1
                  or any(old != w[i] and old != w[i + 1] and on_segment(old, w[i], w[i + 1])
                         for w in self.wires for i in range(len(w) - 1)))
        if ends and not others:                         # solo ese cable: se estira con el pin
            w, i = ends[0]
            near = w[1] if i == 0 else w[-2]
            level = near[1] == old[1]
            turn = (new[0], near[1]) if level != flip else (near[0], new[1])
            piece = [new] if turn in (near, new) else [turn, new]
            w[:] = [*reversed(piece), *w[1:]] if i == 0 else [*w[:-1], *piece]
        elif ends or others:
            turn = (new[0], old[1]) if not flip else (old[0], new[1])
            self.wires.append([old, new] if turn in (old, new) else [old, turn, new])
        self.grounds = [new if g == old and not ends and not others else g for g in self.grounds]
        self.labels = [(n, new if q == old and not ends and not others else q) for n, q in self.labels]

    # -- qué hay debajo del ratón ----------------------------------------------------------------
    def hit_part(self, p: Point) -> Part | None:
        best, near = None, 0.75
        for part in self.parts:
            q = list(part.pins.values())
            if part.two:
                a, b = q
                size = math.dist(a, b) or 1
                h = min(size / 2, 1.2)
                mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
                u = ((b[0] - a[0]) / size * h, (b[1] - a[1]) / size * h)
                d = distance(p, (mid[0] - u[0], mid[1] - u[1]), (mid[0] + u[0], mid[1] + u[1]))
            else:
                xs, ys = [x for x, _y in q], [y for _x, y in q]
                pad = 0.3 if part.kind == "X" else 0
                inside = min(xs) + 0.5 - pad <= p[0] <= max(xs) + 0.4 + pad and min(ys) + 0.4 - 2 * pad <= p[1] <= max(ys) - 0.4 + 2 * pad
                if part.kind == "O":
                    inside = min(xs) <= p[0] <= max(xs) and min(ys) - 0.6 <= p[1] <= max(ys) + 0.6
                d = 0.3 if inside else 9
            if d < near:
                best, near = part, d
        return best

    def hit_net(self, p: Point) -> str:
        nets = Nets(self)
        best, near = "", 0.5
        tests = [(distance(p, a, b), a) for a, b in nets.segments]
        for part in self.parts:
            q = list(part.pins.values())
            tests += [(math.dist(p, x), x) for x in q]
            if part.two:                                # la patilla cuenta como su nodo
                a, b = q
                size = math.dist(a, b) or 1
                h = min(size / 2, 1.2)
                for x, y in ((a, b), (b, a)):
                    k = max(0.0, size / 2 - h) / size
                    tests.append((distance(p, x, (x[0] + (y[0] - x[0]) * k, x[1] + (y[1] - x[1]) * k)), x))
        for d, q in tests:
            if d < near:
                best, near = nets.at(q), d
        return best


def _tidy(w: list[Point]) -> list[Point]:
    """Sin puntos repetidos ni intermedios en línea recta."""
    out: list[Point] = []
    for p in w:
        if out and out[-1] == p:
            continue
        while len(out) > 1 and ((out[-2][0] == out[-1][0] == p[0]) or (out[-2][1] == out[-1][1] == p[1])):
            out.pop()
        out.append(p)
    return out


def _connections(s: Sketch) -> set:
    """Qué pines están juntos, sin depender de los nombres automáticos."""
    nets, groups = Nets(s), {}
    for p in s.parts:
        for n, q in p.pins.items():
            groups.setdefault(nets.at(q), set()).add((p.ref, n))
    named = {n for n, _p in s.labels} | {"0"}
    return {(k if k in named else "", frozenset(v)) for k, v in groups.items()}


def same_wiring(a: list[Line], b: list[Line]) -> bool:
    """¿Las mismas piezas entre los mismos nodos? (entonces solo cambian los valores)."""
    def shape(lines):
        return {x.ref.upper(): (x.kind, tuple("0" if is_ground(n) else n for n in x.nodes), x.bulk) for x in lines}
    return shape(a) == shape(b)


def switched(lines: list[Line], extra: list[str]) -> tuple[str, str | None, dict[str, str]]:
    """``(después, antes, nombres)`` para el motor: un interruptor cerrado es una fuente de 0 V y uno abierto
    no está. «antes» es ``None`` si ninguno cambia en t = 0; ``nombres`` lleva ``VS1`` → ``S1``."""
    used = {x.ref.upper() for x in lines}
    names, sides, changes = {}, ([], []), False
    for x in lines:
        if x.kind != "S":
            for side in sides:
                side.append(x)
            continue
        words = x.tail.lower().split()
        if not words or any(w not in _ORDER for w in words) or len(words) > 2:
            raise ValueError(f"{x.ref}: escribe cómo está antes y después de t = 0, por ejemplo «{x.ref} a b abierto cerrado»")
        before, after = _ORDER[words[0]], _ORDER[words[-1]]
        changes = changes or before != after
        name = "V" + x.ref
        while name.upper() in used:
            name += "s"
        names[name] = x.ref
        for side, closed in zip(sides, (before, after), strict=True):
            if closed:
                side.append(Line(name, "V", x.nodes, "0"))
    return write(sides[1], extra), write(sides[0], extra) if changes else None, names


__all__ = ["GROUND", "MODELS", "NAMES", "NEW", "PINS", "UNITS", "Line", "Nets", "Part", "Point", "Sketch", "corner",
           "is_ground", "logical_lines", "on_segment", "read", "same_wiring", "switched", "write"]
