# SPDX-License-Identifier: MIT
"""Lo que consume un circuito síncrono (UI-11): por bloques, con el reloj parado, apagado, o más despacio y con menos tensión.

Por conmutar, α·C·V²·f; el reloj es una señal con α = 1; las fugas, I·V. No cuenta la corriente de cortocircuito."""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, replace
from fractions import Fraction

from academic_core.application.circuit_tools import quantity
from academic_core.errors import ValidationError

IDLE = (("run", "Sigue"), ("clock", "Reloj parado"), ("off", "Apagado"))
MAX_BLOCKS = 8
_PREFIX = {"": 0, "T": 12, "G": 9, "M": 6, "k": 3, "m": -3, "u": -6, "µ": -6, "μ": -6, "n": -9, "p": -12, "f": -15, "a": -18}


@dataclass(frozen=True)
class Block:
    name: str
    size: str = "100 pF"                                    # capacidad, o «50M × 12 λ»: transistores por anchura media
    act: str = "0,1"
    clock: str = "0"                                        # capacidad de su reloj
    leak: str = "0"                                         # corriente de fugas
    busy: str = "100"                                       # % del tiempo que trabaja
    idle: str = "run"                                       # qué se hace cuando no trabaja


@dataclass(frozen=True)
class Chip:
    blocks: tuple[Block, ...]
    volts: str = "1"
    freq: str = "1 GHz"
    cell: str = "0"                                         # capacidad de la célula que para cada reloj
    lam: str = "0,025"                                      # µm
    per: str = "1,8"                                        # fF/µm de anchura
    cycles: str = "1M"                                      # la tarea
    limit: str = "2 ms"
    vt: str = "0,3"


@dataclass(frozen=True)
class Spent:
    name: str
    cap: Fraction
    logic: Fraction                                         # W
    clock: Fraction
    leak: Fraction

    @property
    def total(self) -> Fraction:
        return self.logic + self.clock + self.leak


@dataclass(frozen=True)
class Bill:
    blocks: tuple[Spent, ...]
    total: Fraction
    before: Fraction                                        # si nada se parase
    steps: tuple[str, ...]


@dataclass(frozen=True)
class Way:
    name: str
    freq: float
    volts: float
    energy: float                                           # J por tarea


@dataclass(frozen=True)
class Task:
    ways: tuple[Way, ...]
    curve: tuple[tuple[float, float], ...]                  # frecuencia y energía, apagando al acabar
    best: Way
    least: float                                            # la frecuencia más baja que llega a tiempo


def amount(text: str, unit: str, what: str, zero: bool = True) -> Fraction:
    """«150 fF», «2,5 GHz», «50M»."""
    m = re.fullmatch(r"(\d{1,12}(?:[.,]\d{1,9})?)\s*([TGMkmuµμnpfa]?)\s*" + (f"(?:{unit})?" if unit else ""), text.strip())
    if not m or not zero and not Fraction(m[1].replace(",", ".")):
        raise ValidationError(f"{what}: escribe un valor" + (f" como {({'F': '150 fF', 'Hz': '1 GHz', 'V': '1,2', 'A': '5 mA', 's': '2 ms'}).get(unit, '50M')}" if unit or not zero else "") + ("." if zero else ", mayor que 0."))
    return Fraction(m[1].replace(",", ".")) * Fraction(10) ** _PREFIX[m[2]]


def _part(text: str, what: str, top: int = 1) -> Fraction:
    t = text.strip().rstrip("%").strip().replace(",", ".")
    if not re.fullmatch(r"\d{1,3}(\.\d{1,6})?", t) or Fraction(t) > top:
        raise ValidationError(f"{what}: escribe un número de 0 a {top}.")
    return Fraction(t)


def capacity(b: Block, c: Chip) -> Fraction:
    m = re.fullmatch(r"(.+?)\s*[×x*]\s*(.+?)\s*(λ|lambda)", b.size.strip())
    if not m:
        return amount(b.size, "F", f"Capacidad de {b.name}")
    count, wide = amount(m[1], "", f"Transistores de {b.name}"), amount(m[2], "", f"Anchura de {b.name}")
    return count * wide * amount(c.lam, "", "λ", False) * amount(c.per, "", "fF por µm", False) / 10**15


def _check(c: Chip) -> None:
    names = [b.name.strip() for b in c.blocks]
    if not 1 <= len(names) <= MAX_BLOCKS or not all(names):
        raise ValidationError(f"Hacen falta de 1 a {MAX_BLOCKS} bloques, cada uno con su nombre.")
    if len(set(names)) < len(names):
        raise ValidationError("Hay dos bloques con el mismo nombre.")
    if any(b.idle not in dict(IDLE) for b in c.blocks):
        raise ValidationError("Eso no se puede hacer con un bloque parado.")


def _one(b: Block, c: Chip, v: Fraction, f: Fraction) -> Spent:
    cap, act = capacity(b, c), _part(b.act, f"Actividad de {b.name}")
    ck, leak, busy = amount(b.clock, "F", f"Reloj de {b.name}"), amount(b.leak, "A", f"Fugas de {b.name}"), _part(b.busy, f"Trabaja de {b.name}", 100) / 100
    on = Fraction(1) if b.idle == "run" else busy
    cell = Fraction(0) if b.idle == "run" else amount(c.cell, "F", "Célula que para el reloj")
    return Spent(b.name, cap, act * cap * v * v * f * on, (ck * on + cell) * v * v * f, leak * v * (busy if b.idle == "off" else 1))


def bill(c: Chip) -> Bill:
    _check(c)
    v, f = amount(c.volts, "V", "Tensión", False), amount(c.freq, "Hz", "Frecuencia", False)
    rows = tuple(_one(b, c, v, f) for b in c.blocks)
    before = sum((_one(replace(b, idle="run"), c, v, f).total for b in c.blocks), Fraction(0))
    steps = []
    for b, r in zip(c.blocks, rows, strict=True):
        part = "" if b.idle == "run" or _part(b.busy, "", 100) == 100 else f" · {b.busy.strip().rstrip('%').strip()} %"
        steps.append(f"{b.name}: α·C·V²·f = {b.act.strip()} · {quantity(r.cap, 'F')} · ({quantity(v, 'V')})² · {quantity(f, 'Hz')}{part} = {quantity(r.logic, 'W')}")
    return Bill(rows, sum((r.total for r in rows), Fraction(0)), before, tuple(steps))


def volts_for(ratio: float, v0: float, vt: float) -> float:
    """La tensión con que va ``ratio`` veces más deprisa: el retardo es como V/(V − Vt)²."""
    k = ratio * (v0 - vt) ** 2 / v0
    return vt + k / 2 + math.sqrt(k * k / 4 + k * vt)


def job(c: Chip) -> Task:
    """Una tarea de tantos ciclos con un plazo: deprisa y parar, o despacio y llegar justo. Todos los bloques trabajan mientras dura."""
    _check(c)
    v0, f0 = float(amount(c.volts, "V", "Tensión", False)), float(amount(c.freq, "Hz", "Frecuencia", False))
    n, limit, vt = float(amount(c.cycles, "", "Ciclos", False)), float(amount(c.limit, "s", "Plazo", False)), float(amount(c.vt, "V", "Tensión umbral"))
    if vt >= v0:
        raise ValidationError("La tensión umbral tiene que ser menor que la de alimentación.")
    slow = n / limit
    if slow > f0 * (1 + 1e-12):
        raise ValidationError(f"A {quantity(Fraction(f0), 'Hz')} no da tiempo: hacen falta {quantity(Fraction(slow), 'Hz')}.")
    ck = float(sum(amount(b.clock, "F", f"Reloj de {b.name}") for b in c.blocks))
    cap = ck + float(sum(_part(b.act, f"Actividad de {b.name}") * capacity(b, c) for b in c.blocks))
    leak = float(sum(amount(b.leak, "A", f"Fugas de {b.name}") for b in c.blocks))
    low = volts_for(slow / f0, v0, vt)

    def off(f: float) -> Way:
        v = volts_for(f / f0, v0, vt)
        return Way("La que menos gasta, y apagar", f, v, cap * v * v * n + leak * v * n / f)
    ways = (Way("Deprisa, y el reloj sigue", f0, v0, cap * v0 * v0 * n + ck * v0 * v0 * (f0 * limit - n) + leak * v0 * limit),
            Way("Deprisa, y parar el reloj", f0, v0, cap * v0 * v0 * n + leak * v0 * limit),
            Way("Deprisa, y apagar", f0, v0, cap * v0 * v0 * n + leak * v0 * n / f0),
            Way("Despacio, con la misma tensión", slow, v0, cap * v0 * v0 * n + leak * v0 * limit),
            Way("Despacio, con menos tensión", slow, low, cap * low * low * n + leak * low * limit))
    marks = [slow + (f0 - slow) * k / 120 for k in range(121)]
    a, b = slow, f0                                         # la energía baja y luego sube: se estrecha hasta el mínimo
    for _ in range(100):
        p, q = a + (b - a) * 0.382, b - (b - a) * 0.382
        a, b = (a, q) if off(p).energy <= off(q).energy else (p, b)
    best = min((off(slow), off((a + b) / 2), off(f0)), key=lambda w: w.energy)
    return Task((*ways, best), tuple((f, off(f).energy) for f in marks) if f0 > slow * (1 + 1e-9) else (), best, slow)


EXAMPLES = (
    ("Un procesador pequeño", Chip((Block("núcleo", "400 pF", "0,1", "60 pF", "2 mA", "60", "clock"), Block("coma flotante", "300 pF", "0,1", "50 pF", "1,5 mA", "10", "off"), Block("memoria", "900 pF", "0,02", "20 pF", "4 mA", "80")), "1", "800 MHz", "0,5 pF")),
    ("Mil millones de transistores", Chip((Block("lógica", "50M × 12 λ", "0,1"), Block("memoria", "950M × 4 λ", "0,02")))),
    ("Muchas fugas", Chip((Block("núcleo", "300 pF", "0,1", "40 pF", "80 mA", "30", "off"),), "0,9", "1 GHz", cycles="1M", limit="4 ms")),
)

__all__ = ["Bill", "Block", "Chip", "EXAMPLES", "IDLE", "MAX_BLOCKS", "Spent", "Task", "Way", "amount", "bill", "capacity", "job", "volts_for"]
