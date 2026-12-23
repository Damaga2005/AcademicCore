# SPDX-License-Identifier: MIT
"""Averías de un circuito de puertas (UI-11): un cable, o una sola patilla, que se queda siempre a 0 o a 1.

Se prueban todas las entradas, así que «no se puede descubrir» y «no se distinguen» son exactos. Una avería cada vez."""

from __future__ import annotations

import random
import re
from collections import Counter
from dataclasses import dataclass

from academic_core.application import logic_drawing as D
from academic_core.application.digital_design import INPUT, OUTPUT, DigitalDesign
from academic_core.errors import ValidationError

MAX_INPUTS, MAX_GATES, BUDGET = 10, 60, 2_000_000


@dataclass(frozen=True)
class Circuit:
    inputs: tuple[str, ...]
    gates: tuple[tuple[str, str, tuple[str, ...]], ...]     # nombre, tipo y lo que entra, en orden de cálculo
    outs: tuple[tuple[str, str], ...]                       # salida y de qué cable sale
    consts: dict[str, int]
    flips: tuple[tuple[str, str], ...] = ()                 # biestable y el cable que le llega: aquí, una entrada y una salida más
    clock: str = ""                                         # como se escribe: CLK o ↓CLK

    @property
    def pins(self) -> tuple[str, ...]:
        """Las entradas de verdad, sin los biestables."""
        return self.inputs[:len(self.inputs) - len(self.flips)]

    @property
    def rows(self) -> int:
        return 1 << len(self.inputs)

    def bits(self, m: int) -> str:
        return format(m, f"0{len(self.inputs)}b")


@dataclass(frozen=True)
class Fault:
    net: str
    value: int
    into: tuple[str, int] | None = None                     # solo en esa entrada de esa puerta

    def __str__(self) -> str:
        return f"{self.net} a {self.value}" + (f" en la entrada de {self.into[0]}" if self.into else "")


@dataclass(frozen=True)
class Group:
    """Averías que dan siempre lo mismo a la salida: midiendo ahí no hay forma de distinguirlas."""

    faults: tuple[Fault, ...]
    outs: tuple[int, ...]                                   # cada salida, un bit por fila
    seen: int                                               # filas en las que se nota


@dataclass(frozen=True)
class Study:
    circuit: Circuit
    good: tuple[int, ...]
    faults: tuple[Fault, ...]
    groups: tuple[Group, ...]                               # las que se notan en alguna fila
    hidden: tuple[Fault, ...]                               # las que no se notan nunca
    tests: tuple[int, ...]
    least: bool                                             # se ha comprobado que con menos no basta

    def group(self, f: Fault) -> Group | None:
        return next((g for g in self.groups if f in g.faults), None)


def read(text: str) -> Circuit:
    return from_design(D.from_text(text))


def from_design(design: DigitalDesign) -> Circuit:
    els, into, _origin = D._simple(design)
    data, clock = _cut(els, into)
    outs = sorted((k for k, e in els.items() if e["type"] == OUTPUT), key=D._weight)
    if not outs and not data:
        raise ValidationError("Ponle una salida.")
    names = {k: k for k, e in els.items() if e["type"] == INPUT and k != clock.lstrip("↓")} | {k: k for k in data}
    for o in outs:                                          # el cable de una salida se llama como ella
        if els[into[o][0]]["type"] in (*D.GATES, *D.FLIPFLOPS) and names.get(into[o][0], into[o][0]) == into[o][0]:
            names[into[o][0]] = o
    consts = {k: int(e["type"] == "CONST1") for k, e in els.items() if e["type"] in ("CONST0", "CONST1")}
    gates, left = [], [k for k, e in els.items() if e["type"] in D.GATES]
    if len(left) > MAX_GATES:
        raise ValidationError(f"Aquí caben {MAX_GATES} puertas.")
    done, n = {*names} - set(left) | set(consts) | set(data), 0
    taken = {*els, *names.values()}
    while left:
        ready = [k for k in left if all(x in done for x in into[k])]
        if not ready:
            raise ValidationError("Tiene un lazo: aquí solo van circuitos sin memoria.")
        for k in ready:
            if k not in names:
                if re.fullmatch(r"[a-z]+\d+", k):           # sin nombre propio
                    n += 1
                    while f"N{n}" in taken:
                        n += 1
                    names[k] = f"N{n}"
                else:
                    names[k] = k
            gates.append((names[k], els[k]["type"], tuple(names.get(x, x) for x in into[k])))
            done.add(k)
            left.remove(k)
    pins = sorted((k for k, e in els.items() if e["type"] == INPUT and k != clock.lstrip("↓")), key=D._weight)
    flips = tuple(sorted(((names[k], names.get(x, x)) for k, x in data.items()), key=lambda f: D._weight(f[0])))
    inputs = (*pins, *(q for q, _x in flips))
    if not 1 <= len(inputs) <= MAX_INPUTS:
        raise ValidationError(f"Van de 1 a {MAX_INPUTS} entradas{', contando los biestables' if flips else ''}: se prueban todas.")
    return Circuit(inputs, tuple(gates), (*((o, names.get(into[o][0], into[o][0])) for o in outs), *((f"{q}+", x) for q, x in flips)), consts, flips, clock)


def _cut(els: dict, into: dict[str, list[str]]) -> tuple[dict[str, str], str]:
    """Con una cadena de scan, lo que guarda cada biestable se pone y se lee: su salida es una entrada más, y lo que le llega, una salida más."""
    data, clocks = {}, set()
    for k, e in els.items():
        if e["type"] not in D.FLIPFLOPS:
            continue
        if e["type"] != "DFF":
            raise ValidationError("De los biestables, aquí solo van los de tipo D.")
        by = dict(zip(D._pins(e), into[k], strict=False))
        if any(els[x]["type"] != "CONST1" for p, x in by.items() if p not in ("D", "CLK")):
            raise ValidationError("Aquí los biestables van sin borrado ni puesta a 1.")
        data[k] = by["D"]
        clocks.add((by["CLK"], e.get("flanco") == "desc"))
    if len(clocks) > 1 or any(els[x]["type"] != INPUT for x, _down in clocks):
        raise ValidationError("Todos los biestables tienen que llevar el mismo reloj, sin puertas por medio.")
    if any(x in ss and els[k]["type"] not in D.FLIPFLOPS or x == data.get(k) for x, _down in clocks for k, ss in into.items()):
        raise ValidationError("El reloj solo puede ir a los biestables.")
    return data, "".join(("↓" if down else "") + x for x, down in clocks)


def lines(c: Circuit) -> list[str]:
    """Una puerta por línea, con el nombre de cada cable."""
    out = []
    for name, kind, ins in c.gates:
        said = [str(c.consts[x]) if x in c.consts else x for x in ins]
        body = f"{said[0]}'" if kind == "NOT" else said[0] if kind == "BUF" else D._SIGN.get(kind, " ? ").join(said)
        out.append(f"{name} = " + (f"({body})'" if kind in D._BASE else body))
    out += [f"{q} = D({c.consts.get(x, x)}, {c.clock})" for q, x in c.flips]
    return out + [f"{o} = {c.consts.get(x, x)}" for o, x in c.outs if o != x and not o.endswith("+")]


def text_of(design: DigitalDesign) -> str:
    """El dibujo en líneas, con los nombres de sus cables si el texto los admite."""
    c = from_design(design)
    text = "\n".join(lines(c))
    try:
        if outputs(read(text)) == outputs(c):
            return text
    except ValidationError:
        pass
    return D.to_text(design)


# -- simular ----------------------------------------------------------------------------------
def simulate(c: Circuit, f: Fault | None = None) -> dict[str, int]:
    """Cada cable, un bit por fila de la tabla."""
    whole = (1 << c.rows) - 1
    v = {k: whole * b for k, b in c.consts.items()}
    n = len(c.inputs)
    for i, x in enumerate(c.inputs):
        v[x] = sum(1 << m for m in range(c.rows) if m >> (n - 1 - i) & 1)
    stuck = whole * f.value if f else 0
    if f and f.into is None and f.net in v:
        v[f.net] = stuck
    for name, kind, ins in c.gates:
        got = [stuck if f and f.into == (name, p) else v[x] for p, x in enumerate(ins)]
        out = got[0]
        for x in got[1:]:
            out = out & x if kind in ("AND", "NAND") else out | x if kind in ("OR", "NOR") else out ^ x
        v[name] = whole ^ out if kind in ("NOT", "NAND", "NOR", "XNOR") else out
        if f and f.into is None and f.net == name:
            v[name] = stuck
    return v


def outputs(c: Circuit, f: Fault | None = None) -> tuple[int, ...]:
    v = simulate(c, f)
    return tuple(v[x] for _o, x in c.outs)


def every(c: Circuit) -> tuple[Fault, ...]:
    """Dos por cable y, si un cable va a varios sitios, dos más en cada entrada de puerta a la que llega."""
    uses = Counter(x for _n, _k, ins in c.gates for x in ins) + Counter(x for _o, x in c.outs)
    nets = [*(x for x in c.inputs if uses[x]), *(n for n, _k, _i in c.gates)]
    out = [Fault(x, b) for x in nets for b in (0, 1)]
    for n, _k, ins in c.gates:
        out += [Fault(x, b, (n, p)) for p, x in enumerate(ins) if x not in c.consts and uses[x] > 1 for b in (0, 1)]
    return tuple(out)


def study(c: Circuit) -> Study:
    good, faults = outputs(c), every(c)
    found: dict[tuple[int, ...], list[Fault]] = {}
    for f in faults:
        found.setdefault(outputs(c, f), []).append(f)
    hidden = tuple(found.pop(good, ()))
    groups = []
    for outs, fs in found.items():
        seen = 0
        for a, b in zip(outs, good, strict=True):
            seen |= a ^ b
        groups.append(Group(tuple(fs), outs, seen))
    tests, least = cover([g.seen for g in groups], c.rows)
    return Study(c, good, faults, tuple(groups), hidden, tests, least)


def cover(seen: list[int], rows: int) -> tuple[tuple[int, ...], bool]:
    """Las menos filas que tocan todos los grupos. Si la búsqueda se alarga se deja la mejor encontrada, y se dice."""
    if not seen:
        return (), True
    hits = {m: sum(1 << g for g, s in enumerate(seen) if s >> m & 1) for m in range(rows)}
    useful = [m for m in hits if hits[m] and not any(hits[m] | hits[k] == hits[k] and (hits[k] != hits[m] or k < m) for k in hits if k != m)]
    whole = (1 << len(seen)) - 1
    best: list[int] = []
    left = whole
    while left:
        m = max(useful, key=lambda m: ((hits[m] & left).bit_count(), -m))
        best.append(m)
        left &= ~hits[m]
    spent = 0

    def go(left: int, chosen: list[int]) -> None:
        nonlocal best, spent
        spent += len(useful)
        if spent > BUDGET:
            return
        if not left:
            if len(chosen) < len(best):
                best = chosen
            return
        most = max((hits[m] & left).bit_count() for m in useful)
        if len(chosen) + -(-left.bit_count() // most) >= len(best):
            return
        g = min((g for g in range(len(seen)) if left >> g & 1), key=lambda g: sum(seen[g] >> m & 1 for m in useful))
        for m in sorted((m for m in useful if seen[g] >> m & 1), key=lambda m: -(hits[m] & left).bit_count()):
            go(left & ~hits[m], [*chosen, m])
    go(whole, [])
    return tuple(sorted(best)), spent <= BUDGET


def rows_of(mask: int) -> list[int]:
    return [m for m in range(mask.bit_length()) if mask >> m & 1]


def trail(c: Circuit, f: Fault, m: int) -> list[tuple[str, int, int]]:
    """Los cables que cambian con esa avería en esa fila, de la avería a la salida: nombre, sin avería y con ella."""
    a, b = simulate(c), simulate(c, f)
    out = [(f.net, a[f.net] >> m & 1, f.value)] if f.into and (a[f.net] >> m & 1) != f.value else []
    return out + [(x, a[x] >> m & 1, b[x] >> m & 1) for x in (*c.inputs, *(n for n, _k, _i in c.gates)) if (a[x] ^ b[x]) >> m & 1]


def told(c: Circuit, f: Fault, m: int) -> str:
    """Qué pasa con esa avería en esa fila."""
    normal = simulate(c)[f.net] >> m & 1
    good, bad = outputs(c), outputs(c, f)
    if normal == f.value:
        return f"Con {c.bits(m)}, {f.net} ya vale {f.value} sin avería, así que no se nota."
    way = trail(c, f, m)
    seen = [o for (o, _x), a, b in zip(c.outs, good, bad, strict=True) if (a ^ b) >> m & 1]
    said = ", ".join(f"{x} pasa de {a} a {b}" for x, a, b in way)
    return f"Con {c.bits(m)}: {said}. " + (f"Se ve en {' y '.join(seen)}." if seen else "No llega a ninguna salida.")


# -- buscar la avería -------------------------------------------------------------------------
@dataclass(frozen=True)
class Search:
    fine: bool                                              # lo medido encaja con que no haya avería
    left: tuple[Group, ...]
    ask: int | None                                         # la medida que más separa lo que queda


def search(s: Study, reads: dict[int, str]) -> Search:
    """``reads``: fila → lo que se mide en las salidas, en su orden."""
    def word(outs: tuple[int, ...], m: int) -> str:
        return "".join(str(o >> m & 1) for o in outs)
    fine = all(word(s.good, m) == r for m, r in reads.items())
    left = tuple(g for g in s.groups if all(word(g.outs, m) == r for m, r in reads.items()))
    options = [*(g.outs for g in left), *((s.good,) if fine else ())]
    best, ask = len(options), None
    for m in (m for m in range(s.circuit.rows) if m not in reads):
        worst = max(Counter(word(o, m) for o in options).values(), default=0)
        if worst < best:
            best, ask = worst, m
    return Search(fine, left, ask)


def fault_of(s: Study, text: str) -> Fault:
    """«N1 a 0», «N1/0» o, en una patilla, «A a 1 en F»."""
    m = re.fullmatch(r"\s*([A-Za-z_]\w*)\s*(?:a|/|=|s-?a-?)\s*([01])\s*(?:en\s+(?:la\s+entrada\s+de\s+)?([A-Za-z_]\w*))?\s*", text, re.I)
    if m is None:
        raise ValidationError("Se escribe el cable y el valor en el que se queda: N1 a 0.")
    fits = [f for f in s.faults if f.net.lower() == m[1].lower() and f.value == int(m[2]) and (f.into[0].lower() if f.into else None) == (m[3].lower() if m[3] else None)]
    if not fits:
        raise ValidationError(f"En este circuito no está «{text.strip()[:24]}».")
    return fits[0]


# -- practicar --------------------------------------------------------------------------------
TASKS = (("test", "Descubrir una avería"), ("find", "Qué está roto"), ("hidden", "La que no se ve"))


@dataclass(frozen=True)
class Task:
    kind: str
    text: str
    given: tuple[str, ...]
    study: Study
    fault: Fault
    steps: tuple[str, ...]


def _some(r: random.Random) -> str:
    n = r.randint(3, 4)
    have = list("ABCD"[:n])
    unused, out = list(have), []
    for k in range(1, r.randint(3, 5) + 1):
        a = unused.pop(r.randrange(len(unused))) if unused else r.choice(have)
        b = r.choice([x for x in have if x != a])
        op = r.choice(("·", "·", " + ", " + ", " ⊕ "))
        body = f"{a}{op}{b}"
        out.append(f"N{k} = " + (f"({body})'" if r.random() < 0.25 else body))
        have.append(f"N{k}")
        unused = [x for x in unused if x != b] + [f"N{k}"]
    out.append("F = " + (" + ".join(unused) if len(unused) > 1 else f"{unused[0]}·{r.choice([x for x in have if x != unused[0]])}"))
    return "\n".join(out)


def _redundant(r: random.Random) -> str:
    a, b, c = r.sample("ABC", 3)
    return r.choice((f"N1 = {a}·{b}\nN2 = {a}'·{c}\nN3 = {b}·{c}\nF = N1 + N2 + N3", f"N1 = {a}·{b}\nF = {a} + N1", f"N1 = {a} + {b}\nN2 = {a}' + {c}\nN3 = {b} + {c}\nF = N1·N2·N3", f"N1 = {a}·{b}\nN2 = N1 + {c}\nF = N2 + {a}·{b}·{c}"))


def task(kind: str, seed: int) -> Task:
    r = random.Random(f"fault-{kind}-{seed}")
    while True:
        s = study(read(_redundant(r) if kind == "hidden" else _some(r)))
        c = s.circuit
        given = tuple(lines(c))
        nets = [f for f in s.faults if f.into is None]
        if kind == "test":
            hard = [f for f in nets if (g := s.group(f)) and 0 < g.seen.bit_count() <= c.rows // 4]
            if not hard:
                continue
            f = r.choice(hard)
            seen = rows_of(s.group(f).seen)
            return Task(kind, f"¿Con qué entradas se descubre {f}? Escribe los {len(c.inputs)} bits, en el orden {''.join(c.inputs)}. Vale cualquiera que sirva.", given, s, f,
                        (f"Primero, que {f.net} valga {1 - f.value} si no hay avería.", "Después, que ese cambio llegue a la salida.", told(c, f, seen[0]), f"Sirven: {', '.join(c.bits(m) for m in seen)}."))
        if kind == "find":
            own = [f for f in nets if (g := s.group(f)) and any(x.into is None for x in g.faults)]
            f = r.choice(own)
            g = s.group(f)
            reads = {m: "".join(str(o >> m & 1) for o in g.outs) for m in s.tests}
            found = search(s, reads)
            if len(found.left) != 1 or not any(g.seen >> m & 1 for m in reads):
                continue
            rows = tuple(f"{''.join(c.inputs)} = {c.bits(m)}: mides {x}, y tenía que dar {''.join(str(o >> m & 1) for o in s.good)}" for m, x in reads.items())
            return Task(kind, "Un cable se ha quedado siempre a 0 o siempre a 1. ¿Cuál? Por ejemplo: N1 a 0.", (*given, "", *rows), s, f, (*(told(c, f, m) for m in reads if g.seen >> m & 1), f"Encaja con todo: {', '.join(map(str, g.faults))}. Midiendo solo la salida no se distinguen." if len(g.faults) > 1 else f"Solo encaja {f}."))
        dark = [f for f in s.hidden if f.into is None]
        if not dark:
            continue
        return Task(kind, "En este circuito sobra algo, así que hay una avería de un cable que no cambia nunca la salida. ¿Cuál? Por ejemplo: N1 a 0.", given, s, dark[0], (f"No se nota con ninguna entrada: {', '.join(map(str, dark))}.", "Por eso ese cable se puede cambiar por ese valor fijo, y el circuito hace lo mismo."))


def judge(text: str, t: Task) -> tuple[bool, str]:
    s, c = t.study, t.study.circuit
    if t.kind == "test":
        bits = re.sub(r"[\s,]", "", text)
        if not re.fullmatch(f"[01]{{{len(c.inputs)}}}", bits):
            raise ValidationError(f"Van {len(c.inputs)} ceros y unos.")
        m = int(bits, 2)
        return bool(s.group(t.fault).seen >> m & 1), told(c, t.fault, m)
    f = fault_of(s, text)
    if t.kind == "hidden":
        if f in s.hidden:
            return True, "Correcto: no cambia la salida en ninguna fila."
        return False, "Esa sí se ve. " + told(c, f, rows_of(s.group(f).seen)[0])
    g = s.group(t.fault)
    if f in g.faults:
        return True, "Correcto." if len(g.faults) == 1 else f"Correcto. Midiendo la salida no se distingue de {', '.join(str(x) for x in g.faults if x != f)}."
    mine = s.group(f)
    outs = mine.outs if mine else s.good
    m = next(m for m in s.tests if any((a ^ b) >> m & 1 for a, b in zip(outs, g.outs, strict=True)))
    return False, f"Con {f} y {c.bits(m)} saldría {''.join(str(o >> m & 1) for o in outs)}, y se mide {''.join(str(o >> m & 1) for o in g.outs)}."


EXAMPLES = (
    ("Dos niveles", "N1 = A·B\nN2 = B'·C\nF = N1 + N2"),
    ("Sumador completo", "N1 = A ⊕ B\nS = N1 ⊕ C\nN2 = N1·C\nN3 = A·B\nT = N2 + N3"),
    ("Le sobra una puerta", "N1 = A·B\nN2 = A'·C\nN3 = B·C\nF = N1 + N2 + N3"),
    ("Con biestables", "N1 = X·Q0'\nN2 = Q1 + N1\nQ0 = D(X ⊕ Q1, CLK)\nQ1 = D(N2, CLK)\nZ = Q1·Q0"),
    ("Mayoría con NAND", "N1 = (A·B)'\nN2 = (B·C)'\nN3 = (A·C)'\nF = (N1·N2·N3)'"),
)

__all__ = ["Circuit", "EXAMPLES", "Fault", "Group", "Search", "Study", "TASKS", "Task", "cover", "every", "fault_of", "from_design", "judge", "lines", "outputs", "read", "rows_of", "search", "simulate", "study", "task", "text_of", "told", "trail"]
