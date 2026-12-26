# SPDX-License-Identifier: MIT
"""Dos cables que se tocan (UI-11): qué entradas lo descubren, si bastan las pruebas de «Averías» y qué se ve midiendo la corriente.

Los dos cables quedan con el mismo valor. Quién gana depende de los transistores, y por eso se elige. Si un cable depende del
otro, el cortocircuito cierra un lazo: con cada entrada se mira qué valores se sostienen. Uno solo: ese es el que hay. Ninguno: oscila.
Los dos: se queda con el que tenía. En esos dos últimos casos no se cuenta como descubierto."""

from __future__ import annotations

import random
import re
from dataclasses import dataclass
from itertools import combinations

from academic_core.application import logic_faults as F
from academic_core.errors import ValidationError

MODELS = (("and", "Gana el 0"), ("or", "Gana el 1"), ("strong", "Manda uno"))
MAX_NETS = 50
_FLIP = ("NOT", "NAND", "NOR", "XNOR")


@dataclass(frozen=True)
class Bridge:
    a: str                                                  # con «manda uno», el que manda
    b: str
    model: str

    def __str__(self) -> str:
        return f"{self.a} manda sobre {self.b}" if self.model == "strong" else f"{self.a} con {self.b}"


@dataclass(frozen=True)
class Effect:
    outs: tuple[int, ...]                                   # cada salida, un bit por fila; donde no hay valor fijo, el bueno
    seen: int                                               # filas en las que se nota seguro
    swings: int                                             # filas en las que oscila
    keeps: int                                              # filas en las que depende de lo de antes
    current: int                                            # filas en las que los dos cables tirarían en contra


@dataclass(frozen=True)
class Study:
    circuit: F.Circuit
    model: str
    good: tuple[int, ...]
    effects: dict[Bridge, Effect]
    tests: tuple[int, ...]                                  # las de los cables que se quedan a 0 o a 1
    extra: tuple[int, ...]                                  # las que hay que añadir para el resto
    extra_least: bool
    supply: tuple[int, ...]                                 # entradas que bastan si se mide la corriente
    supply_least: bool

    @property
    def hidden(self) -> tuple[Bridge, ...]:
        return tuple(b for b, e in self.effects.items() if not e.seen)

    @property
    def missed(self) -> tuple[Bridge, ...]:
        """Las que se pueden descubrir y las pruebas de antes no descubren."""
        have = sum(1 << m for m in self.tests)
        return tuple(b for b, e in self.effects.items() if e.seen and not e.seen & have)


def nets(c: F.Circuit) -> tuple[str, ...]:
    used = {x for _n, _k, ins in c.gates for x in ins} | {x for _o, x in c.outs}
    return (*(x for x in c.inputs if x in used), *(n for n, _k, _i in c.gates))


def _forced(c: F.Circuit, base: dict[str, int], pair: tuple[str, str], word: int) -> tuple[dict[str, int], int, int]:
    """Todos los cables con ``pair`` puesto a ``word``, y lo que daría por su cuenta cada uno de los dos."""
    whole = (1 << c.rows) - 1
    v = {k: whole * b for k, b in c.consts.items()} | {x: base[x] for x in c.inputs}
    own = {x: v[x] for x in pair if x in v}
    for x in own:
        v[x] = word
    for name, kind, ins in c.gates:
        out = v[ins[0]]
        for x in ins[1:]:
            out = out & v[x] if kind in ("AND", "NAND") else out | v[x] if kind in ("OR", "NOR") else out ^ v[x]
        out = whole ^ out if kind in _FLIP else out
        if name in pair:
            own[name], out = out, word
        v[name] = out
    return v, own[pair[0]], own[pair[1]]


def _join(model: str, a: int, b: int) -> int:
    return a & b if model == "and" else a | b if model == "or" else a


def settled(c: F.Circuit, base: dict[str, int], bridge: Bridge) -> tuple[dict[str, int], int, int]:
    """Los cables con el cortocircuito, y las filas en las que oscila y en las que depende de lo de antes."""
    whole = (1 << c.rows) - 1
    pair = (bridge.a, bridge.b)
    low, a0, b0 = _forced(c, base, pair, 0)
    high, a1, b1 = _forced(c, base, pair, whole)
    zero = whole ^ _join(bridge.model, a0, b0)              # filas en las que el 0 se sostiene
    one = _join(bridge.model, a1, b1)
    only1 = one & ~zero
    v = {x: low[x] & ~only1 & whole | high[x] & only1 for x in low}
    return v, whole & ~(zero | one), zero & one


def effect(c: F.Circuit, base: dict[str, int], good: tuple[int, ...], bridge: Bridge) -> Effect:
    v, swings, keeps = settled(c, base, bridge)
    sure = ((1 << c.rows) - 1) & ~(swings | keeps)
    outs = tuple(v[x] & sure | g & ~sure for (_o, x), g in zip(c.outs, good, strict=True))
    seen = 0
    for a, b in zip(outs, good, strict=True):
        seen |= a ^ b
    return Effect(outs, seen, swings, keeps, base[bridge.a] ^ base[bridge.b])


def every(c: F.Circuit, model: str) -> tuple[Bridge, ...]:
    pairs = combinations(nets(c), 2)
    return tuple(Bridge(*p, model) for a, b in pairs for p in (((a, b), (b, a)) if model == "strong" else ((a, b),)))


def study(s: F.Study, model: str) -> Study:
    if model not in dict(MODELS):
        raise ValidationError("Elige quién gana.")
    c = s.circuit
    if len(nets(c)) > MAX_NETS:
        raise ValidationError(f"Aquí caben {MAX_NETS} cables: se prueban todas las parejas.")
    base = F.simulate(c)
    effects = {b: effect(c, base, s.good, b) for b in every(c, model)}
    have = sum(1 << m for m in s.tests)
    extra, least = F.cover(list(dict.fromkeys(e.seen for e in effects.values() if e.seen and not e.seen & have)), c.rows)
    supply, least2 = F.cover(list(dict.fromkeys(e.current for e in effects.values() if e.current)), c.rows)
    return Study(c, model, s.good, effects, s.tests, extra, least, supply, least2)


def told(c: F.Circuit, b: Bridge, m: int) -> str:
    """Qué pasa con ese cortocircuito en esa fila."""
    base = F.simulate(c)
    good = tuple(base[x] for _o, x in c.outs)
    va, vb = base[b.a] >> m & 1, base[b.b] >> m & 1
    v, swings, keeps = settled(c, base, b)
    head = f"Con {c.bits(m)}, sin cortocircuito {b.a} = {va} y {b.b} = {vb}. "
    if swings >> m & 1:
        return head + "Al tocarse cierran un lazo en el que ningún valor se sostiene: oscila."
    if keeps >> m & 1:
        return head + "Al tocarse cierran un lazo que se sostiene igual a 0 que a 1: depende de lo que hubiera antes."
    if va == vb:
        return head + "Valen lo mismo, así que no se nota."
    changed = [f"{x} pasa a {v[x] >> m & 1}" for x in (*c.inputs, *(n for n, _k, _i in c.gates)) if (v[x] ^ base[x]) >> m & 1]
    seen = [o for (o, x), g in zip(c.outs, good, strict=True) if (v[x] ^ g) >> m & 1]
    return head + f"Al tocarse, {', '.join(changed)}. " + (f"Se ve en {' y '.join(seen)}." if seen else "No llega a ninguna salida; solo se vería en la corriente.")


def fitting(s: Study, reads: dict[int, str]) -> tuple[Bridge, ...]:
    """Los que encajan con lo medido. Donde el cortocircuito no da un valor fijo, vale cualquier medida."""
    if not reads:
        return ()

    def fits(e: Effect) -> bool:
        return all((e.swings | e.keeps) >> m & 1 or "".join(str(o >> m & 1) for o in e.outs) == r for m, r in reads.items())
    return tuple(b for b, e in s.effects.items() if e.seen | e.swings | e.keeps and fits(e))


# -- practicar --------------------------------------------------------------------------------
TASKS = (("short", "Dos cables que se tocan"),)


@dataclass(frozen=True)
class Task:
    text: str
    given: tuple[str, ...]
    study: F.Study
    bridge: Bridge
    effect: Effect
    steps: tuple[str, ...]


def task(kind: str, seed: int) -> Task:
    r = random.Random(f"bridge-{kind}-{seed}")
    while True:
        s = F.study(F.read(F._some(r)))
        c = s.circuit
        base = F.simulate(c)
        b = r.choice(every(c, r.choice(("and", "or"))))
        e = effect(c, base, s.good, b)
        if not 0 < e.seen.bit_count() <= c.rows // 3 or e.current == e.seen:
            continue
        rows = F.rows_of(e.seen)
        wins = 0 if b.model == "and" else 1
        return Task(f"Los cables {b.a} y {b.b} se tocan, y cuando no coinciden gana el {wins}. ¿Con qué entradas se descubre mirando las salidas? Escribe los {len(c.inputs)} bits, en el orden {''.join(c.inputs)}. Vale cualquiera que sirva.",
                    tuple(F.lines(c)), s, b, e, (f"Primero, que {b.a} y {b.b} valgan distinto: si no, tocarse no cambia nada.", f"El que valía {1 - wins} pasa a {wins}. Después, que ese cambio llegue a una salida.", told(c, b, rows[0]), f"Sirven: {', '.join(c.bits(m) for m in rows)}."))


def judge(text: str, t: Task) -> tuple[bool, str]:
    c, bits = t.study.circuit, re.sub(r"[\s,]", "", text)
    if not re.fullmatch(f"[01]{{{len(c.inputs)}}}", bits):
        raise ValidationError(f"Van {len(c.inputs)} ceros y unos.")
    m = int(bits, 2)
    return bool(t.effect.seen >> m & 1), told(c, t.bridge, m)


__all__ = ["Bridge", "Effect", "MAX_NETS", "MODELS", "Study", "TASKS", "Task", "effect", "every", "fitting", "judge", "nets", "settled", "study", "task", "told"]
