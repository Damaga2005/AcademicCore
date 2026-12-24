# SPDX-License-Identifier: MIT
"""El control de «Control y datos» como microprograma (UI-11): una memoria con una palabra por ciclo.

Cada palabra da unas órdenes, mira como mucho una condición y lleva dos direcciones, la de «sí» y la de «no». Como no puede mirar dos cosas
a la vez ni decidir órdenes en el mismo ciclo en que mira, un estado de la carta puede pedir varias palabras: primero se mira todo, sin tocar
los registros, y luego se hace. El microprograma se escribe como otra carta y se ejecuta con el mismo motor, para comparar."""

from __future__ import annotations

from dataclasses import dataclass
from itertools import product

from academic_core.application import logic_asmd as D
from academic_core.errors import ValidationError

MAX_WORDS = 64


@dataclass(frozen=True)
class Word:
    where: str                                              # el estado de la carta del que sale
    do: tuple[str, ...]
    test: str                                               # "" si no mira nada
    yes: int
    no: int


@dataclass(frozen=True)
class Micro:
    words: tuple[Word, ...]
    tests: tuple[str, ...]
    orders: tuple[tuple[str, ...], ...]                     # un bit cada una; las que van siempre juntas, una sola
    text: str                                               # lo mismo, escrito como carta
    plan: D.Plan

    @property
    def address(self) -> int:
        return _bits(len(self.words))

    @property
    def select(self) -> int:
        """Bits para elegir qué se mira; «nada» es una opción más si hace falta."""
        return _bits(len(self.tests) + any(not w.test for w in self.words))

    @property
    def packed(self) -> int:
        """Bits de órdenes si se numeran las combinaciones que salen en vez de dar un bit a cada orden."""
        return _bits(len({w.do for w in self.words}))

    def width(self, packed: bool = False) -> int:
        return (self.packed if packed else len(self.orders)) + self.select + 2 * self.address


def _bits(n: int) -> int:
    return max(0, n - 1).bit_length()


def build(p: D.Plan) -> Micro:
    if p.unproven:
        raise ValidationError(f"No se ha podido comprobar que {p.unproven[0]} tenga siempre un camino, así que no se escribe el microprograma.")
    of, _names = D._status(p)
    raw: list[list] = []                                    # [estado, órdenes, condición, sí, no], con nombres de estado o números
    entry: dict[str, int] = {}

    def tree(s: D.State) -> tuple:
        """("va", camino) o ("mira", bit, sí, no), sin preguntar lo que ya se sabe."""
        bits = list(dict.fromkeys(of[str(t)][0] for x in s.paths for t in x.when or ()))
        cases = {}
        for comb in product((False, True), repeat=len(bits)):
            v = dict(zip(bits, comb, strict=True))
            fits = [k for k, x in enumerate(s.paths) if x.when is not None and all(v[of[str(t)][0]] == of[str(t)][1] for t in x.when)]
            other = [k for k, x in enumerate(s.paths) if x.when is None]
            if len(fits) == 1 or not fits and other:        # lo demás no puede darse: ya está comprobado
                cases[comb] = (fits or other)[0]

        def grow(left: dict, k: int) -> tuple:
            if len(set(left.values())) == 1:
                return "va", next(iter(left.values()))
            yes, no = ({c: x for c, x in left.items() if c[k] == w} for w in (True, False))
            if not yes or not no:
                return grow(yes or no, k + 1)
            a, b = grow(yes, k + 1), grow(no, k + 1)
            return a if a == b else ("mira", bits[k], a, b)
        return grow(cases, 0)

    for s in p.states:
        t = tree(s)
        entry[s.name] = len(raw)
        # en una sola palabra: mira una cosa y lo que hace no depende de ella
        if t[0] == "va" or all(x[0] == "va" for x in t[2:]) and not any(_did(x.do) for x in s.paths):
            if t[0] == "va":
                raw.append([s.name, _did(s.do + s.paths[t[1]].do), "", s.paths[t[1]].to, s.paths[t[1]].to])
            else:
                raw.append([s.name, _did(s.do), t[1], s.paths[t[2][1]].to, s.paths[t[3][1]].to])
            continue
        while_looking = () if p.always else s.do.marks      # si algo cuelga de una señal, esperar con ella puesta lo haría dos veces
        ends: dict[int, int | str] = {}

        def place(t: tuple, s: D.State = s, ends: dict = ends, looking: tuple = while_looking) -> int | str:
            if t[0] == "mira":
                at = len(raw)
                raw.append([s.name, looking, t[1], 0, 0])
                raw[at][3], raw[at][4] = place(t[2]), place(t[3])
                return at
            x = s.paths[t[1]]
            what = _did(s.do + x.do)
            if t[1] not in ends:
                ends[t[1]] = x.to if set(what) <= set(looking) else len(raw)
                if ends[t[1]] == len(raw):
                    raw.append([s.name, what, "", x.to, x.to])
            return ends[t[1]]
        place(t)
    if len(raw) > MAX_WORDS:
        raise ValidationError(f"Salen {len(raw)} palabras y aquí caben {MAX_WORDS}.")
    first = entry[p.start]                                  # se arranca en la dirección 0
    turn = [*range(first, len(raw)), *range(first)]
    new = {old: k for k, old in enumerate(turn)}
    words = tuple(Word(w, tuple(do), t, *(new[entry[x] if isinstance(x, str) else x] for x in (y, n))) for w, do, t, y, n in (raw[i] for i in turn))
    together: dict[tuple, list[str]] = {}
    for o in dict.fromkeys(o for w in words for o in w.do):
        together.setdefault(tuple(o in w.do for w in words), []).append(o)
    tests = tuple(dict.fromkeys(w.test for w in words if w.test))
    text = _chart(p, words)
    return Micro(words, tests, tuple(map(tuple, together.values())), text, D.read(text))


def _did(do: D.Do) -> tuple[str, ...]:
    return tuple(dict.fromkeys([*do.marks, *map(str, do.puts)]))


def _chart(p: D.Plan, words: tuple[Word, ...]) -> str:
    lines = ["registros: " + (", ".join(f"{n} {b} = {v}" for n, (b, v) in p.regs.items()) or "-"), "entradas: " + (", ".join(f"{n} {b} = {v}" for n, (b, v) in p.inputs.items()) or "-")]
    if p.wires:
        lines += ["cables:", *(f" {n} = {e}" for n, e in p.wires)]
    if p.always:
        lines += ["siempre:", *(f" {', '.join(map(str, when))} → {put}" for when, put in p.always)]
    for k, w in enumerate(words):
        lines.append(f"d{k} / {', '.join(w.do)}")
        if w.test:
            t = w.test if any(o in w.test for o in "=<>") else f"{w.test} = 1"
            lines += [f" {t} → d{w.yes}", f" si no → d{w.no}"]
        else:
            lines.append(f" → d{w.yes}")
    return "\n".join(lines)


def table(m: Micro) -> tuple[list[str], list[list[str]], list[str]]:
    """Cabeceras, una fila por dirección con sus bits, y lo que quiere decir cada nombre corto."""
    code = lambda k, n: format(k, f"0{n}b") if n else ""  # noqa: E731
    short = {o: o[0] for o in m.orders if len(o) == 1 and o[0].isidentifier()}
    names = (n for n in (f"c{k}" for k in range(1, 99)) if n not in m.plan.marks)
    short |= {o: next(names) for o in m.orders if o not in short}
    looks = [*([""] if any(not w.test for w in m.words) else []), *m.tests]
    rows = []
    for k, w in enumerate(m.words):
        on = [o for o in m.orders if o[0] in w.do]
        bits = [code(int("".join(str(int(o in on)) for o in m.orders), 2), len(m.orders)) if m.orders else "", code(looks.index(w.test), m.select), code(w.yes, m.address), code(w.no, m.address)]
        rows.append([str(k), w.where, " ".join(short[o] for o in on) or "—", w.test or "—", str(w.yes), str(w.no), " ".join(b for b in bits if b)])
    return ["Dirección", "Estado", "Órdenes", "Mira", "Si sí", "Si no", "Palabra"], rows, [f"{short[o]}: {', '.join(o)}" for o in m.orders if short[o] != o[0]]


@dataclass(frozen=True)
class Match:
    same: bool
    before: int
    after: int
    said: str


def compare(p: D.Plan, m: Micro, over: dict[str, str] | None = None) -> Match:
    """Con estos valores, los dos: qué dejan en los registros y cuántos ciclos tardan."""
    given = {n: " ".join(map(str, x)) for n, x in D.feeds(p, over).items()}
    a, b = D.run(p, given), D.run(m.plan, given)
    if not a.rests or not b.rests:
        return Match(False, len(a.cycles), len(b.cycles), "Con estos valores no se paran los dos, así que no se puede comparar el final.")
    same = a.regs == b.regs and m.words[int(b.state[1:])].where == a.state
    return Match(same, len(a.cycles), len(b.cycles), f"Con estos valores deja lo mismo en los registros. Ciclos: {len(a.cycles)} antes y {len(b.cycles)} ahora." if same else
                 "Con estos valores no deja lo mismo: el microprograma tarda más ciclos y alguna entrada ya ha cambiado cuando la mira.")


__all__ = ["MAX_WORDS", "Match", "Micro", "Word", "build", "compare", "table"]
