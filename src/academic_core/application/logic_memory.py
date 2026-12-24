# SPDX-License-Identifier: MIT
"""Memorias: leer y escribir una RAM, una cola FIFO ciclo a ciclo y varias memorias en un mismo bus (UI-11).

Las memorias son de ``domain.digital.seq.memorias`` y el mapa, de ``domain.digital.memorias_pld``. Aquí se leen los números, se
sigue lo que pasa en cada ciclo y se prepara lo que se dibuja. Los números van en hexadecimal."""

from __future__ import annotations

import itertools
import math
import random
import re
from dataclasses import dataclass, field
from fractions import Fraction

from academic_core.application.logic_registers import same
from academic_core.application.logic_states import failure
from academic_core.application.logic_timing import number
from academic_core.domain.digital import memorias_pld as BUS
from academic_core.domain.digital.boolean.expr import variables
from academic_core.domain.digital.boolean.parse import parse_expr
from academic_core.domain.digital.seq import memorias as M
from academic_core.errors import ValidationError

MAX_LINES, MAX_WIDTH, MAX_DEPTH, MAX_STEPS, MAX_BLOCKS = 4, 16, 16, 32, 12
KINDS = (("async", "Sin reloj"), ("read", "Con reloj, sale lo viejo"), ("write", "Con reloj, sale lo nuevo"))
_MODE = {"read": "lectura_primero", "write": "escritura_primero"}


def value(text: str, top: int, what: str) -> int:
    """Un número en hexadecimal; con 0b, en binario, y con 0d, en decimal."""
    t = text.replace(" ", "").replace("_", "").lower()
    try:
        v = int(t[2:], 2) if t.startswith("0b") else int(t[2:]) if t.startswith("0d") else int(t.removeprefix("0x"), 16)
    except ValueError as exc:
        raise ValidationError(f"{what}: «{text}» no es un número en hexadecimal." if t else f"{what}: falta el número.") from exc
    if not 0 <= v <= top:
        raise ValidationError(f"{what}: {t.removeprefix('0x').upper()} no cabe; como mucho, {top:X}.")
    return v


def hexa(v: int | None, bits: int) -> str:
    return "?" if v is None else format(v, f"0{max(1, (bits + 3) // 4)}X")


# -- leer y escribir --------------------------------------------------------------------------
@dataclass(frozen=True)
class Access:
    where: str
    write: bool = False
    data: str = ""


@dataclass
class Ram:
    lines: int = 3
    width: int = 8
    kind: str = "read"
    steps: tuple[Access, ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class Seen:
    """Un acceso: qué sale y cómo queda la memoria."""

    where: int
    write: bool
    data: int | None
    out: int | None
    old: int | None                                         # lo que había en esa dirección
    cells: tuple[int | None, ...]


def access(r: Ram) -> tuple[Seen, ...]:
    if not 1 <= r.lines <= MAX_LINES or not 1 <= r.width <= MAX_WIDTH:
        raise ValidationError(f"Aquí caben hasta {MAX_LINES} líneas de dirección y {MAX_WIDTH} bits por palabra.")
    ram = M.RAMAsincrona(r.lines, r.width) if r.kind == "async" else M.RAMSincrona(r.lines, r.width, _MODE[r.kind])
    out = []
    for k, s in enumerate(r.steps, 1):
        at = value(s.where, (1 << r.lines) - 1, f"Acceso {k}, dirección")
        data = value(s.data, (1 << r.width) - 1, f"Acceso {k}, dato") if s.write else None
        old = ram.mem.get(at)
        got = ram.acceso(at, int(s.write), data) if r.kind == "async" else ram.flanco(at, int(s.write), None, data)
        out.append(Seen(at, s.write, data, got, old, tuple(ram.mem.get(a) for a in range(ram.palabras))))
    return tuple(out)


def told(r: Ram, s: Seen) -> str:
    a, w = hexa(s.where, r.lines), r.width
    if not s.write:
        return f"Lee la dirección {a}: sale {hexa(s.out, w)}." if s.out is not None else f"Lee la dirección {a}, donde no se ha escrito nada: no se sabe qué sale."
    text = f"Escribe {hexa(s.data, w)} en la dirección {a}"
    if r.kind == "read":
        return text + (f". En ese mismo flanco sale lo que había, {hexa(s.old, w)}." if s.old is not None else ". En ese mismo flanco sale lo que había, que no se sabe.")
    return text + (", y es lo que sale." if r.kind == "async" else ". En ese mismo flanco ya sale el dato nuevo.")


# -- la cola ----------------------------------------------------------------------------------
@dataclass(frozen=True)
class Move:
    push: bool = False
    pop: bool = False
    data: str = "0"


@dataclass
class Queue:
    depth: int = 4
    width: int = 8
    steps: tuple[Move, ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class Shift:
    out: int | None
    lost: int | None                                        # el dato que no ha cabido
    starved: bool                                           # se pidió uno y no había
    slots: tuple[int | None, ...]                           # la memoria por dentro
    read: int                                               # de dónde sale el siguiente
    write: int                                              # dónde entra el siguiente
    count: int
    full: bool
    empty: bool


def queue(q: Queue) -> tuple[Shift, ...]:
    """Con la cola llena no se escribe, salvo que en ese ciclo salga uno; vacía, no se saca nada."""
    if not 2 <= q.depth <= MAX_DEPTH or not 1 <= q.width <= MAX_WIDTH:
        raise ValidationError(f"Aquí caben de 2 a {MAX_DEPTH} datos de hasta {MAX_WIDTH} bits.")
    f = M.FIFO(q.depth, q.width)
    read = write = 0
    slots: list[int | None] = [None] * q.depth
    out = []
    for k, s in enumerate(q.steps, 1):
        data = value(s.data, (1 << q.width) - 1, f"Ciclo {k}") if s.push else None
        pop = s.pop and not f.vacia
        push = s.push and (not f.llena or pop)
        got = f.flanco(int(push), int(pop), data if push else None)
        if pop:
            slots[read], read = None, (read + 1) % q.depth
        if push:
            slots[write], write = data, (write + 1) % q.depth
        out.append(Shift(got, data if s.push and not push else None, s.pop and not pop, tuple(slots), read, write, f.cuenta, f.llena, f.vacia))
    return tuple(out)


@dataclass(frozen=True)
class Depth:
    words: int
    round: int                                              # la potencia de dos siguiente
    quick: int                                              # la cuenta rápida: ráfaga × (1 − fr/fw)
    steps: tuple[str, ...]


def depth(burst: str, put: str, take: str) -> Depth:
    """Cuántos datos tiene que guardar la cola para que no se pierda ninguno de una ráfaga.

    Justo después de entrar el dato i (desde 0) han pasado i periodos de escritura, y se han podido sacar floor(i·fr/fw)."""
    n = number(burst, "Datos seguidos")
    fw, fr = Fraction(number(put, "Entran")), Fraction(number(take, "Salen"))
    if n != int(n) or not 1 <= n <= 1_000_000:
        raise ValidationError("Datos seguidos: un entero de 1 a 1 000 000.")
    if fw <= 0 or fr < 0:
        raise ValidationError("Las velocidades tienen que ser positivas.")
    n = int(n)
    gone = 0 if n == 1 else min(n - 1, int((n - 1) * fr / fw))
    need = max(1, n - gone) if fr < fw else 1
    text = [f"El último dato entra {n - 1} periodos de escritura después del primero.", f"En ese tiempo salen {gone}: {n - 1} × {_say(fr)} / {_say(fw)}, sin contar el que está a medias." if fr < fw else "Salen al menos tan deprisa como entran: basta con guardar uno.", f"{n} − {gone} = {need}." if fr < fw else ""]
    size = 1
    while size < need:
        size *= 2
    quick = max(1, math.ceil(n * (1 - fr / fw)))
    return Depth(need, size, quick, tuple(t for t in text if t))


def _say(v: Fraction) -> str:
    return f"{float(v):.6g}".replace(".", ",")


# -- en un bus --------------------------------------------------------------------------------
_SIZE = re.compile(r"(\d+)\s*([kKmM]?)")


def size_of(text: str, what: str = "Tamaño") -> int:
    m = _SIZE.fullmatch(text.strip())
    v = int(m[1]) * {"": 1, "k": 1 << 10, "m": 1 << 20}[m[2].lower()] if m else 0
    if not v:
        raise ValidationError(f"{what}: escribe cuántas posiciones, como 512, 8K o 1M.")
    if v & (v - 1):
        raise ValidationError(f"{what}: {text.strip()} no es una potencia de dos.")
    return v


def size_text(v: int) -> str:
    return f"{v >> 20}M" if v >= 1 << 20 and not v % (1 << 20) else f"{v >> 10}K" if v >= 1 << 10 and not v % (1 << 10) else str(v)


@dataclass
class Bus:
    lines: int = 16
    blocks: tuple[tuple[str, str, str, str], ...] = ()      # nombre, dónde empieza, tamaño, líneas que no se miran


@dataclass(frozen=True)
class Segment:
    first: int
    last: int
    names: tuple[str, ...]


@dataclass(frozen=True)
class Chart:
    lines: int
    rows: tuple[tuple[str, int, int, str, int], ...]        # nombre, primera, última, ecuación, veces que sale repetida
    segments: tuple[Segment, ...]
    clashes: tuple[tuple[str, str, int], ...]
    free: int
    blocks: tuple[BUS.BloqueDireccion, ...]


def chart(b: Bus) -> Chart:
    if not 4 <= b.lines <= 24:
        raise ValidationError("El bus puede tener de 4 a 24 líneas.")
    if not b.blocks:
        raise ValidationError("Añade alguna memoria.")
    top = (1 << b.lines) - 1
    blocks, rows = [], []
    for name, start, size, skip in b.blocks:
        if not name.strip() or [x[0] for x in b.blocks].count(name) > 1:
            raise ValidationError(f"Hay dos que se llaman {name}." if name.strip() else "A una memoria le falta el nombre.")
        n = size_of(size, name)
        if n > top + 1:
            raise ValidationError(f"{name}: {size_text(n)} posiciones no caben en un bus de {b.lines} líneas.")
        at = value(start, top, f"{name}, dónde empieza")
        if at % n:
            raise ValidationError(f"{name}: una memoria de {size_text(n)} tiene que empezar en un múltiplo de {n:X}. Aquí serían {at - at % n:X} o {at - at % n + n:X}.")
        mask = top & ~(n - 1)
        inner = n.bit_length() - 1
        for word in re.split(r"[\s,]+", skip.strip().upper()) if skip.strip() else ():
            m = re.fullmatch(r"A?(\d+)", word)
            if not m or not inner <= int(m[1]) < b.lines:
                raise ValidationError(f"{name}: las líneas que se pueden dejar sin mirar van de A{inner} a A{b.lines - 1}." if inner < b.lines else f"{name}: ocupa todo el bus, no hay líneas que mirar.")
            mask &= ~(1 << int(m[1]))
        blocks.append(BUS.BloqueDireccion(name, mask, at, n))
    if (1 << b.lines) // min(x.tamano_palabras for x in blocks) > 1 << 16:
        raise ValidationError(f"Con {b.lines} líneas, la memoria más pequeña tiene que ser de {size_text(1 << (b.lines - 16))} posiciones.")
    r = BUS.analizar_mapa_direcciones(b.lines, blocks)
    eqs = dict(r.ecuaciones_cs)
    for x in blocks:
        rows.append((x.nombre, x.patron, x.patron + x.tamano_palabras - 1, eqs[x.nombre].replace(" ", ""), 1 << (b.lines - x.tamano_palabras.bit_length() + 1 - x.mascara.bit_count())))
    return Chart(b.lines, tuple(rows), _segments(b.lines, blocks), r.solapamientos, r.total_direcciones_libres, tuple(blocks))


def _segments(lines: int, blocks: list) -> tuple[Segment, ...]:
    step = min(x.tamano_palabras for x in blocks)
    out: list[Segment] = []
    for a in range(0, 1 << lines, step):
        names = tuple(x.nombre for x in blocks if a & x.mascara == x.patron & x.mascara)
        if out and out[-1].names == names and (not names or a % max(x.tamano_palabras for x in blocks if x.nombre in names)):
            out[-1] = Segment(out[-1].first, a + step - 1, names)
        else:
            out.append(Segment(a, a + step - 1, names))
    return tuple(out)


def who(c: Chart, text: str) -> str:
    """Quién contesta a una dirección, y con qué dirección por dentro."""
    a = value(text, (1 << c.lines) - 1, "Dirección")
    hit = [x for x in c.blocks if a & x.mascara == x.patron & x.mascara]
    shown = hexa(a, c.lines)
    if not hit:
        return f"En {shown} no contesta nadie."
    inner = " y ".join(f"{x.nombre} (su posición {hexa(a & (x.tamano_palabras - 1), x.tamano_palabras.bit_length() - 1)})" for x in hit)
    return f"En {shown} contesta {inner}." if len(hit) == 1 else f"En {shown} contestan a la vez {inner}: chocan en el bus."


# -- cronogramas ------------------------------------------------------------------------------
def _frame(n: int, rows: list[dict], clock: bool) -> dict:
    if clock:
        rows.insert(0, {"name": "CLK", "tone": "dim", "bus": False, "runs": [x for k in range(n) for x in ([k, k + 0.5, "0"], [k + 0.5, k + 1, "1"])]})
    return {"rows": rows, "start": 0, "end": n, "step": 1, "total": n, "lines": [k + (0.5 if clock else 0) for k in range(0 if clock else 1, n)], "ticks": [[k + 0.5, str(k + 1)] for k in range(n) if n <= 16 or k % 4 == 3], "marks": []}


def _runs(vals: list[str], off: float = 0, first: str = "") -> list[list]:
    """Cada valor dura un ciclo; con ``off``, cambia con el flanco."""
    n = len(vals)
    out: list[list] = [[0, off, first]] if off else []
    for k, v in enumerate(vals):
        a, b = k + off, min(n, k + 1 + off)
        if out and out[-1][2] == v:
            out[-1][1] = b
        else:
            out.append([a, b, v])
    return out


def ram_waves(r: Ram, seen: tuple[Seen, ...]) -> dict:
    if not seen:
        return {}
    clock = r.kind != "async"
    rows = [{"name": "WE", "tone": "dim", "bus": False, "runs": _runs([str(int(s.write)) for s in seen])},
            {"name": "Dirección", "tone": "input", "bus": True, "runs": _runs([hexa(s.where, r.lines) for s in seen])},
            {"name": "Dato", "tone": "input", "bus": True, "runs": _runs([hexa(s.data, r.width) if s.write else "—" for s in seen])},
            {"name": "Sale", "tone": "output", "bus": True, "runs": _runs([hexa(s.out, r.width) for s in seen], 0.5 if clock else 0, "?")}]
    return _frame(len(seen), rows, clock)


def queue_waves(q: Queue, turns: tuple[Shift, ...]) -> dict:
    if not turns:
        return {}
    bit = lambda f: [str(int(f(t))) for t in turns]  # noqa: E731
    rows = [{"name": "Meter", "tone": "dim", "bus": False, "runs": _runs([str(int(s.push)) for s in q.steps])}, {"name": "Entra", "tone": "input", "bus": True, "runs": _runs([hexa(value(s.data, (1 << q.width) - 1, "Dato"), q.width) if s.push else "—" for s in q.steps])},
            {"name": "Sacar", "tone": "dim", "bus": False, "runs": _runs([str(int(s.pop)) for s in q.steps])}, {"name": "Sale", "tone": "output", "bus": True, "runs": _runs([hexa(t.out, q.width) if t.out is not None else "—" for t in turns], 0.5, "—")},
            {"name": "Quedan", "tone": "output", "bus": True, "runs": _runs([str(t.count) for t in turns], 0.5, "0")}, {"name": "Llena", "tone": "output", "bus": False, "runs": _runs(bit(lambda t: t.full), 0.5, "0")}, {"name": "Vacía", "tone": "output", "bus": False, "runs": _runs(bit(lambda t: t.empty), 0.5, "1")}]
    return _frame(len(turns), rows, True)


# -- ejemplos ---------------------------------------------------------------------------------
RAMS = (
    ("Escribir y leer", Ram(3, 8, "read", (Access("2", True, "5A"), Access("2"), Access("5", True, "C3"), Access("2", True, "11"), Access("2"), Access("7")))),
    ("Sin reloj", Ram(2, 4, "async", (Access("0", True, "9"), Access("1", True, "4"), Access("0"), Access("3")))),
    ("Sale lo nuevo", Ram(3, 8, "write", (Access("2", True, "5A"), Access("2", True, "11"), Access("2")))),
)
QUEUES = (
    ("Entra y sale", Queue(4, 8, (Move(True, False, "11"), Move(True, False, "22"), Move(False, True), Move(True, True, "33"), Move(False, True), Move(False, True)))),
    ("Se llena", Queue(4, 8, (*(Move(True, False, f"{k}{k}") for k in range(1, 6)), Move(True, True, "66"), Move(False, True)))),
    ("Da la vuelta", Queue(4, 8, (*(Move(True, False, f"A{k}") for k in range(3)), Move(False, True), Move(False, True), *(Move(True, False, f"B{k}") for k in range(3))))),
)
BUSES = (
    ("Un microcontrolador", Bus(16, (("RAM", "0000", "8K", ""), ("Periféricos", "4000", "256", ""), ("ROM", "8000", "32K", "")))),
    ("Cuatro chips de 2K", Bus(13, tuple((f"Chip {k}", f"{k * 0x800:X}", "2K", "") for k in range(4)))),
    ("Sin mirar una línea", Bus(16, (("RAM", "0000", "8K", "A13"), ("ROM", "C000", "16K", "")))),
    ("Dos que chocan", Bus(16, (("RAM", "0000", "32K", ""), ("Vídeo", "6000", "8K", ""), ("ROM", "8000", "32K", "")))),
)


# -- a mano -----------------------------------------------------------------------------------
TASKS = (("read", "Qué sale de la RAM"), ("queue", "Qué sale de la cola"), ("lines", "Líneas de dirección"), ("range", "Dónde acaba"), ("select", "Cuándo se activa"), ("depth", "Cuánta cola hace falta"))


@dataclass(frozen=True)
class Task:
    kind: str
    text: str
    given: tuple[str, ...]
    answer: str
    steps: tuple[str, ...]
    traps: tuple[tuple[str, str], ...]
    model: object                                           # lo que se abre arriba


def task(kind: str, seed: int) -> Task:
    r = random.Random(f"memory-{kind}-{seed}")
    t = {"read": _read, "queue": _queue, "lines": _lines, "range": _range, "select": _select, "depth": _depth}[kind](r)
    seen, traps = [t.answer], []
    for v, why in t.traps:
        if not any(_equal(kind, v, x) for x in seen):
            seen.append(v)
            traps.append((v, why))
    return Task(t.kind, t.text, t.given, t.answer, t.steps, tuple(traps), t.model)


def _equal(kind: str, a: str, b: str) -> bool:
    return same(a, b) if kind == "select" else int(a, 16) == int(b, 16) if kind in ("read", "queue", "range") else a == b


def _byte(r) -> str:
    return f"{r.randrange(16, 256):02X}"


def _read(r) -> Task:
    a, b = r.sample(range(8), 2)
    x, y, z = r.sample([f"{v:02X}" for v in range(16, 256)], 3)
    kind = r.choice(("read", "read", "write", "async"))
    ram = Ram(3, 8, kind, (Access(f"{a:X}", True, x), Access(f"{b:X}", True, y), Access(f"{a:X}", True, z)) if r.random() < 0.7 else (Access(f"{a:X}", True, x), Access(f"{b:X}", True, y), Access(f"{a:X}")))
    seen = access(ram)
    last = ram.steps[-1]
    how = {"read": "Todo pasa en el flanco, y si se escribe sale el dato viejo.", "write": "Todo pasa en el flanco, y si se escribe sale el dato nuevo.", "async": "No tiene reloj: siempre sale lo que hay en la dirección puesta."}[kind]
    answer = hexa(seen[-1].out, 8)
    traps = ((z if kind == "read" else x, "Con esta RAM sale el dato viejo mientras se escribe." if kind == "read" else "Con esta RAM sale ya el dato nuevo."),) if last.write else ()
    return Task("read", f"Una RAM de 8 palabras de 8 bits. {how} ¿Qué sale en el último acceso? En hexadecimal.", tuple(f"{k}. {'Escribe ' + s.data + ' en' if s.write else 'Lee'} la dirección {s.where}" for k, s in enumerate(ram.steps, 1)), answer,
                tuple(told(ram, s) for s in seen), (*traps, (y, f"Eso está en la dirección {b:X}."), (f"{a:02X}", "Eso es la dirección, no el dato.")), ram)


def _queue(r) -> Task:
    d = r.choice((3, 4))
    moves: list[Move] = [Move(True, False, _byte(r)) for _ in range(r.randint(2, d))]
    for _ in range(r.randint(3, 4)):
        c = r.random()
        moves.append(Move(True, False, _byte(r)) if c < 0.35 else Move(False, True) if c < 0.8 else Move(True, True, _byte(r)))
    q = Queue(d, 8, (*moves, Move(False, True)))
    turns = queue(q)
    if turns[-1].out is None or len({m.data for m in moves if m.push}) < sum(m.push for m in moves):
        return _queue(r)
    answer = hexa(turns[-1].out, 8)
    before = [s for s in turns[-2].slots if s is not None]
    newest = next(m.data for m, t in reversed(list(zip(moves, turns, strict=False))) if m.push and t.lost is None)
    lost = [hexa(t.lost, 8) for t in turns if t.lost is not None]
    first = moves[0].data
    return Task("queue", f"Una cola FIFO con sitio para {d} datos, vacía al empezar. Con la cola llena, lo que se mete se pierde, salvo que en ese ciclo salga otro. ¿Qué sale en el último ciclo? En hexadecimal.",
                tuple(f"{k}. " + " y ".join(x for x in ("saca uno" if m.pop else "", f"mete {m.data}" if m.push else "") if x) for k, m in enumerate(q.steps, 1)), answer,
                tuple(f"{k}. " + (f"Sale {hexa(t.out, 8)}. " if t.out is not None else "") + (f"{hexa(t.lost, 8)} no cabe y se pierde. " if t.lost is not None else "") + f"Quedan {t.count}." for k, t in enumerate(turns, 1)),
                ((newest, "Eso es el último que entró: así funciona una pila. En una cola sale antes el primero."), *((x, "Ese dato se perdió: la cola estaba llena.") for x in lost), (first, "Ese ya había salido."), *((hexa(v, 8), "Hay otro que entró antes.") for v in before)), q)


def _lines(r) -> Task:
    org = r.choice((f"{1 << r.randint(0, 6)}K", str(1 << r.randint(5, 9)), f"{1 << r.randint(0, 3)}M"))
    width = r.choice((1, 4, 8, 16, 32))
    if r.random() < 0.5:
        o = M.organizacion(f"{org} x {width}")
        return Task("lines", f"Una memoria de {org} × {width}. ¿Cuántas líneas de dirección tiene?", (), str(o.bits_dir), (f"{org}{f' = {o.palabras}' if org != str(o.palabras) else ''} palabras = 2^{o.bits_dir}.", f"Hacen falta {o.bits_dir} líneas de dirección. Las de datos son {width}."),
                    ((str(width), "Esas son las de datos."), (str(o.bits_dir + width), "Has sumado las de datos."), (str(o.bits_totales.bit_length() - 1), "Eso saldría contando bits: cada dirección da una palabra entera."), (str(o.bits_dir + 1), "Con n líneas hay 2^n direcciones, de 0 a 2^n − 1."), (str(o.bits_dir - 1), "Con esas solo llegas a la mitad.")), None)
    o = M.organizacion(f"{org} x {width}")
    chip = M.organizacion(f"{max(16, o.palabras >> r.randint(1, 3))} x {max(1, width >> r.randint(0, 1))}")
    a = M.ampliacion(chip, o)
    return Task("lines", f"Hay que hacer una memoria de {o.texto().replace('k', 'K')} con chips de {chip.texto().replace('k', 'K')}. ¿Cuántos chips hacen falta?", (), str(a.chips), (f"En ancho: {width} / {chip.ancho} = {a.en_paralelo}.", f"En palabras: {o.palabras} / {chip.palabras} = {a.bancos}.", f"{a.en_paralelo} × {a.bancos} = {a.chips} chips."),
                ((str(a.bancos), "Falta contar los que van en paralelo para dar todos los bits."), (str(a.en_paralelo), "Falta contar los bancos: no llegas a todas las palabras."), (str(a.bancos + a.en_paralelo), "Se multiplican: cada banco lleva todos los chips de ancho.")), None)


def _range(r) -> Task:
    k = r.randint(8, 14)
    n = 1 << k
    at = r.randrange(0, (1 << 16) // n) * n
    end = at + n - 1
    bus = Bus(16, (("M", f"{at:04X}", size_text(n), ""),))
    return Task("range", f"En un bus de 16 líneas hay una memoria de {size_text(n)} posiciones que empieza en {at:04X}. ¿Cuál es su última dirección, en hexadecimal?", (), f"{end:04X}", (f"{size_text(n)}{f' = {n}' if size_text(n) != str(n) else ''} posiciones = {n:X} en hexadecimal.", f"{at:04X} + {n:X} − 1 = {end:04X}."),
                ((f"{end + 1:X}", "Esa es la siguiente: resta 1, porque la primera también cuenta."), (f"{n - 1:X}", "Falta sumar dónde empieza."), (f"{at + int(str(n), 16) - 1:X}", "Has sumado el tamaño en decimal: pásalo a hexadecimal."), (f"{at + 2 * n - 1:X}", "Eso es el doble.")), bus)


def _select(r) -> Task:
    lines = r.choice((6, 7, 8))
    free = r.randint(2, 3)
    k = lines - free
    n = 1 << k
    pat = r.randrange(1, 1 << free)
    bus = Bus(lines, (("M", f"{pat * n:X}", str(n), ""),))
    eq = chart(bus).rows[0][3]
    bits = format(pat, f"0{free}b")
    pins = [f"A{lines - 1 - i}" for i in range(free)]
    wrong = lambda bb, pp: "·".join(p + ("" if b == "1" else "'") for b, p in zip(bb, pp, strict=True))  # noqa: E731
    return Task("select", f"Un bus de {lines} líneas, A{lines - 1} … A0. Una memoria de {n} posiciones empieza en {pat * n:02X}. ¿Con qué función de las líneas de dirección se activa?", (), eq,
                (f"{n} posiciones = 2^{k}: A{k - 1} … A0 van a la memoria.", f"Quedan {', '.join(pins)}. En {pat * n:02X} valen {', '.join(bits)}.", f"CS = {eq}"),
                ((wrong("".join("10"[int(b)] for b in bits), pins), "Al revés: donde la dirección tiene un 0 va negada."), (wrong(bits[::-1], pins), "Has leído los bits en el orden contrario."), (wrong(bits, [f"A{i}" for i in range(free - 1, -1, -1)]), "Esas líneas van dentro de la memoria. La activan las de arriba."), (wrong(bits[1:], pins[1:]), "Falta mirar la línea más alta: contestaría en dos sitios."), (" + ".join(p + ("" if b == "1" else "'") for b, p in zip(bits, pins, strict=True)), "Tienen que cumplirse todas a la vez: es un producto.")), bus)


def _depth(r) -> Task:
    fr, fw = r.choice(((50, 80), (50, 100), (40, 100), (30, 50), (75, 100), (25, 100), (60, 80)))
    n = r.choice((20, 40, 60, 80, 120, 160))
    d = depth(str(n), str(fw), str(fr))
    return Task("depth", f"Llegan {n} datos seguidos, uno en cada ciclo de un reloj de {fw} MHz, y se leen a {fr} MHz. ¿Cuántos datos tiene que guardar la cola, como poco, para no perder ninguno? El primero se empieza a leer cuando llega y tarda un ciclo de lectura en salir.", (), str(d.words), d.steps,
                ((str(n), "Mientras llegan, también van saliendo."), (str(n * fr // fw), "Esos son los que salen. Hay que guardar los que quedan."), (str(n - n * fr // fw), "Casi: cuando entra el último, el reloj de escritura solo ha dado una vuelta menos que datos hay."), (str(d.round), "Esa es la potencia de dos siguiente, que es lo que se suele poner. Aquí se pide lo justo.")), ("depth", str(n), str(fw), str(fr)))


def judge(text: str, t: Task) -> tuple[bool, str]:
    mine = text.strip()
    if not mine:
        raise ValidationError("Escribe tu respuesta.")
    if t.kind == "select":
        mine = mine.split("=", 1)[-1]
        odd = [v for v in variables(parse_expr(mine)) if not re.fullmatch(r"A\d+", v)]
        if odd:
            raise ValidationError(f"{odd[0]} no es una línea de dirección.")
    elif t.kind in ("read", "queue", "range"):
        mine = f"{value(mine, (1 << 20) - 1, 'Tu respuesta'):X}"
    elif not mine.isdigit():
        raise ValidationError("Escribe un número entero.")
    else:
        mine = str(int(mine))
    if _equal(t.kind, mine, t.answer):
        return True, "Correcto."
    return False, next((why for v, why in t.traps if _equal(t.kind, mine, v)), "No es eso.")


def every_address(c: Chart):
    """Cada dirección con quien contesta (para comprobar)."""
    return itertools.chain.from_iterable(((a, s.names) for a in range(s.first, s.last + 1)) for s in c.segments)


__all__ = ["BUSES", "KINDS", "MAX_BLOCKS", "MAX_DEPTH", "MAX_LINES", "MAX_STEPS", "MAX_WIDTH", "QUEUES", "RAMS", "TASKS", "Access", "Bus", "Chart", "Move", "Queue", "Ram", "Task", "access", "chart", "depth", "every_address", "failure", "hexa", "judge", "queue", "queue_waves", "ram_waves", "size_of", "size_text", "task", "told", "value", "who"]
