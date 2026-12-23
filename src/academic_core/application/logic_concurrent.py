# SPDX-License-Identifier: MIT
"""Varias máquinas de estados con el mismo reloj, que se hablan por sus señales (UI-11).

Cada máquina es una carta de ``logic_asm``. La salida de una es entrada de las demás en el mismo ciclo, sin biestable en medio; lo que no da
ninguna viene de fuera. Además de simularlas, se recorren todas las situaciones a las que se puede llegar con cualquier valor de fuera: así
«se quedan esperándose» o «nunca a la vez» se comprueba, no se deduce de una simulación."""

from __future__ import annotations

import re
from dataclasses import dataclass
from itertools import product

from academic_core.application import logic_asm as ASM
from academic_core.domain.digital.seq import fsm as F
from academic_core.errors import ValidationError

MAX_MACHINES, MAX_OUTSIDE, MAX_SITUATIONS, MAX_CYCLES = 4, 4, 5000, 256


@dataclass(frozen=True)
class System:
    machines: tuple[tuple[str, F.FSM], ...]
    outside: dict[str, str]                                 # lo que viene de fuera, con sus valores escritos
    never: tuple[tuple[str, ...], ...]                      # «Máquina.Estado» o señales que no pueden darse a la vez

    @property
    def start(self) -> tuple[str, ...]:
        return tuple(m.inicial for _n, m in self.machines)

    @property
    def signals(self) -> tuple[str, ...]:
        return tuple(s for _n, m in self.machines for s in m.salidas)


def read(text: str) -> System:
    outside: dict[str, str] = {}
    never: list[tuple[str, ...]] = []
    parts: list[tuple[str, list[str]]] = []
    for k, raw in enumerate(text.splitlines(), 1):
        line = raw.split("#")[0].strip()
        head = re.match(r"(m[áa]quina|fuera|nunca)\b\s*:?(.*)", line, re.I)
        if not line or head is None:
            if line and not parts:
                raise ValidationError(f"Línea {k}: antes va «máquina» y su nombre.")
            if line:
                parts[-1][1].append(line)
            continue
        rest = head[2].strip()
        if head[1].lower() == "fuera":
            for item in filter(None, map(str.strip, rest.split(","))):
                m = re.fullmatch(r"([A-Za-z]\w*)\s*(?:=\s*([01][01\s]*))?", item)
                if m is None:
                    raise ValidationError(f"Línea {k}: «{item[:20]}» no se entiende. Por ejemplo: fuera: s = 1 0 0.")
                outside[m[1]] = " ".join((m[2] or "0").split())
        elif head[1].lower() == "nunca":
            some = tuple(filter(None, map(str.strip, rest.split(","))))
            if not some:
                raise ValidationError(f"Línea {k}: di qué no puede pasar a la vez: nunca: Uno.Usa, Dos.Usa.")
            never.append(some)
        else:
            if not re.fullmatch(r"[A-Za-z]\w*", rest):
                raise ValidationError(f"Línea {k}: falta el nombre de la máquina, o no vale.")
            if rest in (n for n, _x in parts):
                raise ValidationError(f"Línea {k}: ya hay una máquina {rest}.")
            parts.append((rest, []))
    if not 1 <= len(parts) <= MAX_MACHINES:
        raise ValidationError(f"Aquí caben {MAX_MACHINES} máquinas." if parts else "Escribe al menos una máquina: máquina Uno y, debajo, sus estados.")
    machines = []
    for name, lines in parts:
        try:
            machines.append((name, ASM.read("\n".join(lines))))
        except ValidationError as exc:
            raise ValidationError(f"Máquina {name}. " + re.sub(r"^Línea (\d+)", r"Su línea \1", str(exc))) from exc
    given: dict[str, str] = {}
    for name, m in machines:
        for s in m.salidas:
            if s in given or s in outside:
                raise ValidationError(f"La señal {s} la da {name}, y también {f'la máquina {given[s]}' if s in given else 'viene de fuera'}.")
            given[s] = name
    asked = list(dict.fromkeys(x for _n, m in machines for x in m.entradas if x not in given))
    if len(asked) > MAX_OUTSIDE:
        raise ValidationError(f"Vienen de fuera {len(asked)} señales ({', '.join(asked)}) y aquí caben {MAX_OUTSIDE}.")
    odd = [x for x in outside if x not in asked]
    if odd:
        raise ValidationError(f"La señal {odd[0]} viene de fuera, pero ninguna máquina la mira.")
    places = {f"{n}.{e}" for n, m in machines for e in m.estados} | set(given) | set(asked)
    for some in never:
        for x in some:
            if x not in places:
                raise ValidationError(f"«{x[:24]}» no es un estado (Uno.Usa) ni una señal.")
    return System(tuple(machines), {x: outside.get(x, "0") for x in asked}, tuple(never))


# -- un ciclo ---------------------------------------------------------------------------------
def wires(s: System, at: tuple[str, ...], v: dict[str, int]) -> dict[str, int]:
    """Todas las señales de un ciclo. Una salida se sabe cuando sale igual con todo lo que aún no se sabe."""
    v = dict(v)
    while True:
        new = {}
        for (_name, m), state in zip(s.machines, at, strict=True):
            if all(x in v for x in m.salidas):
                continue
            free = [x for x in m.entradas if x not in v]
            seen = {m.sal(state, _comb(m, v | dict(zip(free, bits, strict=True)))) for bits in product((0, 1), repeat=len(free))}
            new |= {x: int(next(iter(seen))[k]) for k, x in enumerate(m.salidas) if x not in v and len({o[k] for o in seen}) == 1}
        if not new:
            break
        v |= new
    left = [x for x in s.signals if x not in v]
    if left:
        where = ", ".join(f"{n} en {e}" for (n, _m), e in zip(s.machines, at, strict=True))
        raise ValidationError(f"Con {where}, {' y '.join(left)} {'depende de sí misma' if len(left) == 1 else 'dependen una de otra'} en el mismo ciclo. Es un lazo sin biestables: pon alguna de esas salidas en el estado, no en el camino.")
    return v


def _comb(m: F.FSM, v: dict[str, int]) -> int:
    out = 0
    for x in m.entradas:
        out = out * 2 + v[x]
    return out


def step(s: System, at: tuple[str, ...], v: dict[str, int]) -> tuple[dict[str, int], tuple[str, ...]]:
    w = wires(s, at, v)
    return w, tuple(m.siguiente[e, _comb(m, w)] for (_n, m), e in zip(s.machines, at, strict=True))


# -- simular ----------------------------------------------------------------------------------
@dataclass(frozen=True)
class Cycle:
    at: tuple[str, ...]
    signals: dict[str, int]
    to: tuple[str, ...]


@dataclass(frozen=True)
class Run:
    cycles: tuple[Cycle, ...]
    back: int | None                                        # desde qué ciclo (de 0) se repite; None si se cortó


def feeds(s: System, over: dict[str, str] | None = None) -> dict[str, list[int]]:
    out = {}
    for x, text in s.outside.items():
        words = re.sub(r"[\s,]", "", (over or {}).get(x, text))
        if not words or set(words) - set("01"):
            raise ValidationError(f"En {x} escribe un 0 o un 1 por ciclo.")
        if len(words) > MAX_CYCLES // 2:
            raise ValidationError(f"En {x} caben {MAX_CYCLES // 2} ciclos.")
        out[x] = [int(w) for w in words]
    return out


def run(s: System, over: dict[str, str] | None = None) -> Run:
    """Hasta que se repite una situación con las señales de fuera ya quietas."""
    given = feeds(s, over)
    held = max([0, *(len(x) - 1 for x in given.values())])
    at, out, seen = s.start, [], {}
    while len(out) < MAX_CYCLES:
        k = len(out)
        if k >= held:
            if at in seen:
                return Run(tuple(out), seen[at])
            seen[at] = k
        w, to = step(s, at, {x: v[min(k, len(v) - 1)] for x, v in given.items()})
        out.append(Cycle(at, w, to))
        at = to
    return Run(tuple(out), None)


# -- todas las situaciones --------------------------------------------------------------------
@dataclass(frozen=True)
class Found:
    """Una situación y cómo se llega: los valores de fuera de cada ciclo, hasta el que la enseña."""

    at: tuple[str, ...]
    way: tuple[dict[str, int], ...]


@dataclass(frozen=True)
class Report:
    count: int
    whole: int                                              # todas las combinaciones de estados, se llegue o no
    parked: tuple[tuple[str, str, Found], ...]              # máquina, estado del que ya no sale y cómo se llega
    dead: Found | None                                      # todas paradas para siempre
    broken: tuple[tuple[tuple[str, ...], Found | None], ...]  # cada «nunca», con el caso que lo rompe
    order: tuple[tuple[str, ...], ...]


def explore(s: System) -> Report:
    names = list(s.outside)
    combs = [dict(zip(names, bits, strict=True)) for bits in product((0, 1), repeat=len(names))]
    came: dict[tuple, tuple | None] = {s.start: None}
    order, edges = [s.start], {}
    broken: dict[tuple[str, ...], Found | None] = dict.fromkeys(s.never)
    for at in order:
        edges[at] = set()
        for v in combs:
            w, to = step(s, at, v)
            now = {f"{n}.{e}" for (n, _m), e in zip(s.machines, at, strict=True)} | {x for x, b in w.items() if b}
            for some in s.never:
                if broken[some] is None and set(some) <= now:
                    broken[some] = Found(at, (*_way(came, at), v))
            edges[at].add(to)
            if to not in came:
                came[to] = (at, v)
                order.append(to)
                if len(order) > MAX_SITUATIONS:
                    raise ValidationError(f"Hay más de {MAX_SITUATIONS} situaciones distintas y no se han mirado todas, así que no se dice nada de esperas ni de choques.")
    before: dict[tuple, set] = {at: set() for at in order}
    for a, goes in edges.items():
        for b in goes:
            before[b].add(a)
    parked, stops = [], []
    for i, (name, m) in enumerate(s.machines):
        todo = [a for a in order if any(b[i] != a[i] for b in edges[a])]
        moves = set(todo)
        while todo:
            for a in before[todo.pop()] - moves:
                moves.add(a)
                todo.append(a)
        stays = [a for a in order if a not in moves]
        stops.append(set(stays))
        for e in dict.fromkeys(a[i] for a in stays):
            at = next(a for a in stays if a[i] == e)
            parked.append((name, e, Found(at, _way(came, at))))
    whole = 1
    for _n, m in s.machines:
        whole *= len(m.estados)
    dead = next((a for a in order if all(a in x for x in stops)), None)
    return Report(len(order), whole, tuple(parked), Found(dead, _way(came, dead)) if dead else None, tuple(broken.items()), tuple(order))


def _way(came: dict, at: tuple) -> tuple[dict[str, int], ...]:
    out = []
    while came[at] is not None:
        at, v = came[at]
        out.append(v)
    return tuple(reversed(out))


def feed_of(s: System, f: Found) -> dict[str, str]:
    """Los valores de fuera que llevan a una situación, para escribirlos en sus casillas."""
    return {x: " ".join(str(v[x]) for v in f.way) or "0" for x in s.outside}


def single(s: System, r: Report) -> F.FSM:
    """Todas juntas, como una sola máquina."""
    if r.count > ASM.MAX_STATES:
        raise ValidationError(f"Juntas son {r.count} estados y en «Máquinas de estados» caben {ASM.MAX_STATES}.")
    if not s.signals:
        raise ValidationError("Ninguna máquina da señales.")
    names, nexts, gives = list(s.outside), {}, {}
    for at in r.order:
        rows = [step(s, at, dict(zip(names, bits, strict=True))) for bits in product((0, 1), repeat=len(names))]
        nexts[".".join(at)] = [".".join(to) for _w, to in rows]
        gives[".".join(at)] = ["".join(str(w[x]) for x in s.signals) for w, _to in rows]
    moore = not names or all(len(set(g)) == 1 for g in gives.values())
    return F.desde_tabla("moore" if moore else "mealy", names, list(s.signals), list(nexts), ".".join(s.start), nexts, {e: g[0] for e, g in gives.items()} if moore else gives)


def waves(s: System, r: Run) -> dict:
    n = len(r.cycles)

    def row(name: str, tone: str, vals: list[str], bus: bool) -> dict:
        runs: list[list] = []
        for k, v in enumerate(vals):
            if runs and runs[-1][2] == v:
                runs[-1][1] = k + 1
            else:
                runs.append([k, k + 1, v])
        return {"name": name, "tone": tone, "bus": bus, "runs": runs}
    rows = [{"name": "CLK", "tone": "dim", "bus": False, "runs": [x for k in range(n) for x in ([k, k + 0.5, "1"], [k + 0.5, k + 1, "0"])]}] if n <= 64 else []
    rows += [row(x, "input", [str(c.signals[x]) for c in r.cycles], False) for x in s.outside]
    for i, (name, m) in enumerate(s.machines):
        rows.append(row(name, "output", [c.at[i] for c in r.cycles], True))
        rows += [row(x, "dim", [str(c.signals[x]) for c in r.cycles], False) for x in m.salidas]
    every = max(1, -(-n // 16))
    return {"rows": rows, "start": 0, "end": n, "step": 1, "total": n, "lines": list(range(0, n + 1, 1 if n <= 64 else every)), "ticks": [[k + 0.5, str(k + 1)] for k in range(0, n, every)], "marks": []}


_LOCKS = """fuera: e1 = 1, e2 = 1
máquina Uno
Piensa
  e1 = 1 → PideA
  e1 = 0 → Piensa
PideA / pa
  a2 = 0 → TieneA
  a2 = 1 → PideA
TieneA / a1
  b2 = 0, pb = 0 → Usa
  si no → TieneA
Usa / a1, b1
  → Piensa
"""

EXAMPLES = (
    ("Petición y acuse", "fuera: hay = 1 0 0 0 0 0 1 0\nmáquina Emisor\nEspera\n  hay = 0 → Espera\n  hay = 1 → Pide\nPide / req\n  ack = 0 → Pide\n  ack = 1 → Suelta\nSuelta\n  ack = 1 → Suelta\n  ack = 0 → Espera\nmáquina Receptor\nLibre\n  req = 0 → Libre\n  req = 1 → Toma\nToma\n  → Acusa\nAcusa / ack\n  req = 1 → Acusa\n  req = 0 → Libre"),
    ("Árbitro", "fuera: p1 = 1 1 1 1 0, p2 = 1 1 1 1 1 1 0\nnunca: g1, g2\nmáquina Arbitro\nTurno1\n  p1 = 1 → Da1\n  p1 = 0, p2 = 1 → Da2\n  p1 = 0, p2 = 0 → Turno1\nDa1 / g1\n  u1 = 1 → Da1\n  u1 = 0 → Turno2\nTurno2\n  p2 = 1 → Da2\n  p2 = 0, p1 = 1 → Da1\n  p2 = 0, p1 = 0 → Turno2\nDa2 / g2\n  u2 = 1 → Da2\n  u2 = 0 → Turno1\nmáquina Uno\nMira / u1\n  g1 = 0 → Mira\n  g1 = 1 → Usa\nUsa / u1\n  → Deja\nDeja\n  → Mira\nmáquina Dos\nMira / u2\n  g2 = 0 → Mira\n  g2 = 1 → Usa\nUsa / u2\n  → Deja\nDeja\n  → Mira"),
    ("Se esperan para siempre", _LOCKS + "máquina Dos\nPiensa\n  e2 = 1 → PideB\n  e2 = 0 → Piensa\nPideB / pb\n  b1 = 0 → TieneB\n  b1 = 1 → PideB\nTieneB / b2\n  a1 = 0, pa = 0 → Usa\n  si no → TieneB\nUsa / b2, a2\n  → Piensa\nnunca: a1, a2\nnunca: b1, b2"),
    ("El mismo orden", _LOCKS.replace("  b2 = 0, pb = 0 → Usa", "  b2 = 0 → Usa") + "máquina Dos\nPiensa\n  e2 = 1 → PideA\n  e2 = 0 → Piensa\nPideA\n  a1 = 0, pa = 0 → TieneA\n  si no → PideA\nTieneA / a2\n  b1 = 0 → Usa\n  si no → TieneA\nUsa / a2, b2\n  → Piensa\nnunca: a1, a2\nnunca: b1, b2"),
)

__all__ = ["Cycle", "EXAMPLES", "Found", "MAX_SITUATIONS", "Report", "Run", "System", "explore", "feed_of", "feeds", "read", "run", "single", "step", "waves", "wires"]
