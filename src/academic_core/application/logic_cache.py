# SPDX-License-Identifier: MIT
"""Caché acceso a acceso (UI-11): cómo se parte la dirección, dónde cae, qué echa, por qué falla y cuánto se tarda de media.

``domain.digital.jerarquia_memoria`` cuenta aciertos con LRU; aquí se añaden FIFO, las escrituras, la causa de cada fallo y la caché víctima, y las pruebas comparan los dos.

La víctima es una caché pequeña donde cualquier línea va en cualquier sitio y que guarda las últimas que se han echado. Al fallar se mira en ella: si está, las dos
líneas se cambian de sitio y no se va a la memoria; si no, la que se echa entra en ella y sale la más antigua."""

from __future__ import annotations

import re
from collections import OrderedDict
from dataclasses import dataclass, replace
from decimal import Decimal

from academic_core.errors import ValidationError

MAX_ACCESSES, MAX_LINES, MAX_BITS = 256, 1024, 48
VICTIMS = (0, 1, 2, 4, 8, 16)                               # líneas de la víctima
POLICIES = (("lru", "LRU: la que hace más que no se usa"), ("fifo", "FIFO: la que entró antes"))
WRITES = (("back", "Al echar la línea (diferida)"), ("through", "Siempre (directa)"))
WHY = {"cold": "primera vez", "size": "no cabe", "clash": "choque"}


@dataclass(frozen=True)
class Cache:
    size: int = 128                                         # bytes de datos
    line: int = 16
    ways: int = 1
    policy: str = "lru"
    write: str = "back"
    allocate: bool = True                                   # al fallar una escritura, traer la línea
    bits: int = 12                                          # de la dirección
    unit: int = 1                                           # bytes que hay en cada dirección
    victim: int = 0                                         # líneas de la caché víctima; 0, no hay

    @property
    def sets(self) -> int:
        return self.size // self.line // self.ways

    @property
    def fields(self) -> tuple[int, int, int]:
        """Bits de etiqueta, de conjunto y de posición en la línea."""
        low, mid = (self.line // self.unit).bit_length() - 1, self.sets.bit_length() - 1
        return self.bits - low - mid, mid, low


@dataclass(frozen=True)
class Slot:
    tag: int
    dirty: bool
    age: int                                                # 0, el próximo que se echa


@dataclass(frozen=True)
class Victim:
    block: int                                              # la dirección de la línea, sin la posición: aquí no hay conjuntos
    dirty: bool


@dataclass(frozen=True)
class Access:
    write: bool
    where: int
    tag: int
    index: int
    low: int
    hit: bool
    why: str                                                # "", cold, size o clash
    way: int                                                # −1 si no se guarda
    out: int | None                                         # la etiqueta que se echa
    back: bool                                              # y hay que escribirla antes en la memoria; con víctima, la que sale de ella
    after: tuple[Slot | None, ...]                          # cómo queda ese conjunto
    saved: bool = False                                     # estaba en la víctima
    gone: int | None = None                                 # la línea que sale de la víctima
    held: tuple[Victim, ...] = ()                           # cómo queda la víctima, de la más antigua a la última


@dataclass(frozen=True)
class Run:
    cache: Cache
    turns: tuple[Access, ...]
    fetched: int                                            # líneas que se traen
    returned: int                                           # líneas que se devuelven al echarlas
    through: int                                            # escrituras que van directas a memoria

    @property
    def hits(self) -> int:
        return sum(t.hit for t in self.turns)

    @property
    def misses(self) -> int:
        return len(self.turns) - self.hits

    @property
    def saved(self) -> int:
        """Fallos que resuelve la víctima."""
        return sum(t.saved for t in self.turns)

    @property
    def far(self) -> int:
        """Fallos que van a la memoria."""
        return self.misses - self.saved


def _power(v: int) -> bool:
    return v > 0 and not v & (v - 1)


def check(c: Cache) -> Cache:
    if not (_power(c.size) and _power(c.line) and _power(c.unit)):
        raise ValidationError("El tamaño, la línea y lo que hay en cada dirección tienen que ser potencias de 2.")
    if c.line < c.unit:
        raise ValidationError("En la línea tiene que caber al menos una dirección.")
    if c.line > c.size:
        raise ValidationError("La línea no puede ser más grande que la caché.")
    if c.size // c.line > MAX_LINES:
        raise ValidationError(f"Aquí caben {MAX_LINES} líneas: haz la caché más pequeña o la línea más grande.")
    if not _power(c.ways) or c.ways > c.size // c.line:
        raise ValidationError(f"Las vías van de 1 a {c.size // c.line}, y son potencia de 2.")
    if not 1 <= c.bits <= MAX_BITS or c.fields[0] < 0:
        raise ValidationError(f"Con esta caché, la dirección necesita entre {c.fields[1] + c.fields[2]} y {MAX_BITS} bits.")
    if c.victim not in VICTIMS:
        raise ValidationError(f"La caché víctima tiene {', '.join(map(str, VICTIMS[1:-1]))} o {VICTIMS[-1]} líneas.")
    return c


_NUMBER = r"0x[0-9a-f]+|0b[01]+|[0-9][0-9a-f]*h|\d+"


def number(text: str) -> int:
    t = text.strip().lower().replace("_", "")
    if not re.fullmatch(_NUMBER, t):
        raise ValidationError(f"«{text.strip()[:16]}» no es una dirección. Se escribe 52, 0x34 o 0b110100.")
    return int(t[:-1], 16) if t.endswith("h") else int(t, 0) if t[:2] in ("0x", "0b") else int(t)


def read(text: str) -> tuple[tuple[bool, int], ...]:
    """«0x40, 0x44, E 0x40»: con E (o W) delante se escribe; con L (o R), o sin nada, se lee."""
    out = []
    for token in re.findall(r"(?:[ELWR]\s*)?[^\s,;]+", text, re.I) if text.strip() else []:
        m = re.fullmatch(r"([ELWR]?)\s*(\S+)", token, re.I)
        out.append((m[1].upper() in ("E", "W"), number(m[2])) if m[2] else (False, number(token)))
    if not out:
        raise ValidationError("Escribe las direcciones en orden, separadas por comas.")
    if len(out) > MAX_ACCESSES:
        raise ValidationError(f"Caben {MAX_ACCESSES} accesos.")
    return tuple(out)


def run(c: Cache, accesses: tuple[tuple[bool, int], ...]) -> Run:
    check(c)
    for _w, a in accesses:
        if a >> c.bits:
            raise ValidationError(f"La dirección {a} (0x{a:X}) no cabe en {c.bits} bits.")
    room: list[list] = [[None] * c.ways for _ in range(c.sets)]     # [etiqueta, sucia, orden]
    seen: set[int] = set()
    whole: OrderedDict[int, None] = OrderedDict()           # la misma caché sin conjuntos y con LRU: lo que tampoco acierta ella es que no cabe
    spare: OrderedDict[int, bool] = OrderedDict()           # la víctima: línea → sucia
    turns, fetched, returned, through = [], 0, 0, 0
    for clock, (write, a) in enumerate(accesses):
        block, low = divmod(a, c.line // c.unit)
        tag, index = divmod(block, c.sets)
        line = room[index]
        way = next((w for w, s in enumerate(line) if s and s[0] == tag), -1)
        hit, out, back, gone = way >= 0, None, False, None
        saved = not hit and block in spare
        keep = not write or c.allocate or saved             # lo que ya está en la víctima no hay que traerlo
        why = "" if hit else "cold" if block not in seen else "size" if block not in whole else "clash"
        if not hit and keep:
            way = next((w for w, s in enumerate(line) if s is None), -1)
            dirty = spare.pop(block, False)
            if way < 0:
                way = min(range(c.ways), key=lambda w: line[w][2])
                out, back = line[way][0], line[way][1]
                if c.victim:
                    spare[out * c.sets + index], back = back, False
                    if len(spare) > c.victim:
                        gone, back = spare.popitem(last=False)
                returned += back
            line[way] = [tag, dirty, clock]
            fetched += not saved
        if way >= 0 and hit and c.policy == "lru":
            line[way][2] = clock
        if write:
            if c.write == "through" or way < 0:
                through += 1
            else:
                line[way][1] = True
        seen.add(block)
        if block in whole or keep:
            whole[block] = None
            whole.move_to_end(block)
            if len(whole) > c.size // c.line:
                whole.popitem(last=False)
        order = sorted((s[2] for s in line if s))
        turns.append(Access(write, a, tag, index, low, hit, why, way, out, back, tuple(Slot(s[0], s[1], order.index(s[2])) if s else None for s in line),
                            saved, gone, tuple(Victim(b, d) for b, d in spare.items())))
    return Run(c, tuple(turns), fetched, returned, through)


def average(r: Run, hit: Decimal, miss: Decimal, swap: Decimal = Decimal(0)) -> Decimal:
    """Lo que se tarda de media: mirar siempre la caché y, cuando falla, cambiarla con la víctima o ir además a la memoria."""
    return hit + (Decimal(r.far) * miss + Decimal(r.saved) * swap) / len(r.turns)


def others(c: Cache, accesses) -> list[tuple[Cache, Run]]:
    """La misma caché con otras vías, de una a todas."""
    out, ways = [], 1
    while ways <= c.size // c.line:
        d = replace(c, ways=ways)
        if ways in (1, 2, 4, 8, c.ways, c.size // c.line):
            out.append((d, run(d, accesses)))
        ways *= 2
    return out


def rescued(c: Cache, accesses) -> list[tuple[Cache, Run]]:
    """La misma caché sin víctima y con cada tamaño de víctima."""
    return [(d, run(d, accesses)) for d in (replace(c, victim=v) for v in VICTIMS)]


def split(c: Cache, a: int) -> tuple[str, str, str]:
    """La dirección en binario, partida en etiqueta, conjunto y posición."""
    t, i, o = c.fields
    b = f"{a:0{c.bits}b}"
    return b[:t], b[t:t + i], b[t + i:]


def storage(c: Cache) -> tuple[int, int]:
    """(bits de datos, bits en total): por línea, además de los datos, la etiqueta, el de validez y, con escritura diferida, el de cambio.

    En la víctima la etiqueta es la dirección entera de la línea: no hay conjunto que la complete."""
    lines, tag, middle = c.size // c.line, *c.fields[:2]
    each = c.line * 8 + 1 + (c.write == "back")
    return (c.size + c.victim * c.line) * 8, lines * (each + tag) + c.victim * (each + tag + middle)


def told(c: Cache, t: Access) -> str:
    where = "la línea" if c.sets > 1 and c.ways == 1 else "el conjunto" if c.sets > 1 else ""
    place = f"Le toca {where} {t.index}. " if where else "Puede ir en cualquier línea. "
    if t.hit:
        return place + "Ahí está su etiqueta: acierto." + (" Se escribe también en la memoria." if t.write and c.write == "through" else "")
    why = {"cold": "es la primera vez que se pide", "size": "ya estuvo, pero en la caché no cabe todo lo que se usa entre medias", "clash": "ya estuvo, y la echó otra a la que le toca el mismo sitio. Si pudiera ir en cualquier línea, habría acertado"}[t.why]
    if t.saved:
        return place + "No está: " + why + f". Pero sigue en la caché víctima: {'se cambia por la de etiqueta ' + format(t.out, 'X') if t.out is not None else 'vuelve a su sitio'}, sin ir a la memoria." + (" Lo escrito va también a la memoria." if t.write and c.write == "through" else "")
    if t.way < 0:
        return place + f"No está: {why}. Se escribe en la memoria y no se trae."
    if t.out is not None and c.victim:
        left = "" if t.gone is None else f" De allí sale la línea {t.gone:X}" + (", que estaba cambiada: antes se copia a la memoria." if t.back else ".")
        return place + f"No está: {why}. Tampoco está en la víctima. Se trae, y la de etiqueta {t.out:X} pasa a la víctima.{left}"
    out = "" if t.out is None else f" Se echa la de etiqueta {t.out:X}" + (", que estaba cambiada: antes se copia a la memoria." if t.back else ".")
    return place + f"No está: {why}. Se trae.{out}"


EXAMPLES = (
    ("Un programa corto", Cache(128, 16, 1), "0x110, 0x136, 0x202, 0x1A3, 0x102, 0x361, 0x204, 0x114, 0x1A4, 0x177, 0x301, 0x206, 0x135"),
    ("Dos que se pisan", Cache(64, 16, 1), "0x00, 0x40, 0x00, 0x40, 0x00, 0x40"),
    ("Con caché víctima", Cache(64, 16, 1, victim=1), "0x00, 0x40, 0x00, 0x40, 0x10, 0x50, 0x10, 0x00"),
    ("Recorrer un vector", Cache(64, 16, 2), "0, 4, 8, 12, 16, 20, 24, 28, 32, 36, 40, 44"),
    ("Con escrituras", Cache(64, 16, 2), "E 0x00, 0x20, 0x04, 0x40, E 0x24, 0x00, 0x60, E 0x44"),
)

__all__ = ["Access", "Cache", "EXAMPLES", "MAX_BITS", "POLICIES", "Run", "Slot", "VICTIMS", "Victim", "WHY", "WRITES", "average", "check", "number", "others", "read", "rescued", "run", "split", "storage", "told"]
