# SPDX-License-Identifier: MIT
"""Recorrer una tabla de páginas de varios niveles leyendo la memoria, con sus permisos (UI-11).

La memoria se escribe como en los enunciados: dirección y lo que hay a partir de ella. De cada nivel se dice qué entrada se lee, dónde está y qué dice.

- x86: hacen falta los permisos en todos los niveles, y el sistema tampoco escribe en páginas de solo lectura (CR0.WP = 1).
- RISC-V: mandan los de la última entrada, y el sistema no toca las páginas del usuario (SUM = 0)."""

from __future__ import annotations

import re
from dataclasses import dataclass, replace

from academic_core.application.logic_cache import number
from academic_core.errors import ValidationError

MAX_BYTES, MAX_ASKED = 16384, 32


@dataclass(frozen=True)
class Format:
    key: str
    name: str
    split: tuple[int, ...]                                  # bits de cada nivel, del primero al último
    low: int                                                # bits de posición en la página
    entry: int                                              # bytes de cada entrada
    frame: tuple[int, int]                                  # en la entrada: desde qué bit va el marco, y cuántos bits
    bits: tuple[tuple[str, int], ...]                       # nombre y sitio de los demás
    style: str                                              # x86, riscv o plain
    signed: bool = False                                    # los bits de arriba repiten el último que se usa

    @property
    def virtual(self) -> int:
        return sum(self.split) + self.low


FORMATS = (
    Format("x86", "x86 de 32 bits", (10, 10), 12, 4, (12, 20), (("P", 0), ("W", 1), ("U", 2), ("A", 5), ("D", 6), ("PS", 7)), "x86"),
    Format("x64", "x86 de 64 bits", (9, 9, 9, 9), 12, 8, (12, 40), (("P", 0), ("W", 1), ("U", 2), ("A", 5), ("D", 6), ("PS", 7), ("NX", 63)), "x86", True),
    Format("sv32", "RISC-V Sv32", (10, 10), 12, 4, (10, 22), (("V", 0), ("R", 1), ("W", 2), ("X", 3), ("U", 4), ("A", 6), ("D", 7)), "riscv"),
    Format("sv39", "RISC-V Sv39", (9, 9, 9), 12, 8, (10, 44), (("V", 0), ("R", 1), ("W", 2), ("X", 3), ("U", 4), ("A", 6), ("D", 7)), "riscv", True),
    Format("tiny", "De clase, 1 byte por entrada", (5, 5), 5, 1, (0, 7), (("V", 7),), "plain"),
)
ORDERS = (("little", "El menos significativo primero"), ("big", "El más significativo primero"))
OPS = {"L": "Leer", "E": "Escribir", "X": "Ejecutar", "C": "Leer y escribir"}
ERRORS = {
    "invalid": "Fallo de página: no es válida", "readonly": "Error: solo se puede leer", "kernel": "Error: es del sistema", "user": "Error: es del usuario", "noexec": "Error: no se puede ejecutar",
    "noread": "Error: no se puede leer", "canonical": "Error: dirección mal formada", "reserved": "Error: entrada mal formada", "unknown": "Falta esa memoria"}


def format_of(key: str) -> Format:
    found = next((f for f in FORMATS if f.key == key), None)
    if found is None:
        raise ValidationError("Elige un formato de la lista.")
    return found


@dataclass(frozen=True)
class Machine:
    fmt: str = "x86"
    order: str = "little"
    root: str = "0x1000"                                    # dónde empieza la tabla del primer nivel
    memory: str = ""
    system: bool = False                                    # accede el sistema, no el usuario


def read_memory(text: str, order: str, wide: int = 4) -> dict[int, int]:
    """Dirección → byte. Cada línea lleva la dirección y lo que hay desde ella: bytes de dos cifras, o palabras de ocho o dieciséis."""
    out: dict[int, int] = {}
    for k, raw in enumerate(text.splitlines(), 1):
        parts = raw.split("#", 1)[0].replace(":", " ").replace("|", " ").replace(",", " ").split()
        if not parts or re.fullmatch(r"[.…]+", parts[0]) or any(p.startswith("+") for p in parts):
            continue                                        # puntos suspensivos y la fila de +0 +1 +2
        words = [re.sub(r"^0[xX]", "", p) for p in parts]
        if not all(re.fullmatch(r"[0-9A-Fa-f]+", w) for w in words):
            raise ValidationError(f"Línea {k}: aquí todo va en hexadecimal.")
        if len(words) < 2:
            raise ValidationError(f"Línea {k}: tras la dirección va lo que hay en ella.")
        at = int(words[0], 16)
        for w in words[1:]:
            if len(w) not in (2, 8, 16):
                raise ValidationError(f"Línea {k}: «{w[:18]}» no vale. Se escriben bytes de 2 cifras, o palabras de 8 o de 16.")
            for b in int(w, 16).to_bytes(len(w) // 2, "big" if len(w) == 2 else order):
                if out.setdefault(at, b) != b:
                    raise ValidationError(f"Línea {k}: la dirección 0x{at:X} sale dos veces con valores distintos.")
                at += 1
        if len(out) > MAX_BYTES:
            raise ValidationError(f"Caben {MAX_BYTES} bytes. Deja solo las líneas que hagan falta.")
    return out


def read_asked(text: str) -> tuple[tuple[str, int], ...]:
    """«0x1047, E 0xC07665»: L lee, E escribe, X ejecuta y C lee y escribe. Sin letra, lee."""
    out = []
    for token in (x.strip() for x in re.split(r"[,;\n]+", text) if x.strip()):
        m = re.fullmatch(r"(?:([LEXCW])\s+)?(\S+)", token, re.I)
        if m is None:
            raise ValidationError(f"«{token[:20]}» no se entiende. Se escribe L 0x1047, E 0x1047, X 0x1047 o C 0x1047.")
        op = (m[1] or "L").upper().replace("W", "E")
        out.append((op, number(m[2])))
    if not 1 <= len(out) <= MAX_ASKED:
        raise ValidationError(f"Escribe de 1 a {MAX_ASKED} direcciones, separadas por comas.")
    return tuple(out)


@dataclass(frozen=True)
class Level:
    index: int
    table: int                                              # dónde empieza esta tabla
    where: int                                              # dónde está la entrada
    entry: int | None                                       # None: esa memoria no se ha dado
    frame: int
    flags: tuple[tuple[str, int], ...]
    leaf: bool                                              # dice ya dónde está la página

    def on(self, name: str) -> bool:
        return bool(dict(self.flags).get(name))


@dataclass(frozen=True)
class Walk:
    op: str
    where: int
    parts: tuple[int, ...]                                  # el índice de cada nivel
    low: int                                                # la posición, con los bits de los niveles que no hagan falta
    levels: tuple[Level, ...]
    real: int | None                                        # None si no se llega
    error: str                                              # "" si se puede
    why: str
    value: int | None                                       # el byte que hay, si se conoce
    size: int                                               # bytes de la página encontrada
    marks: tuple[str, ...]                                  # bits que se pondrían a 1


def split(f: Format, a: int) -> tuple[tuple[int, ...], int]:
    out, left = [], f.virtual
    for bits in f.split:
        left -= bits
        out.append(a >> left & (1 << bits) - 1)
    return tuple(out), a & (1 << f.low) - 1


def _entry(f: Format, order: str, memory: dict[int, int], at: int) -> int | None:
    got = [memory.get(at + k) for k in range(f.entry)]
    return None if None in got else int.from_bytes(bytes(got), order)


def walk(m: Machine, memory: dict[int, int], op: str, a: int) -> Walk:
    f = format_of(m.fmt)
    top = 64 if f.signed else f.virtual
    if a >> top:
        raise ValidationError(f"La dirección 0x{a:X} no cabe en {top} bits.")
    parts, low = split(f, a)
    if f.signed and a >> f.virtual - 1 not in (0, (1 << 64 - f.virtual + 1) - 1):
        return Walk(op, a, parts, low, (), None, "canonical", f"Los bits del {f.virtual} al 63 tienen que repetir el {f.virtual - 1}.", None, 0, ())
    root = number(m.root)
    if root & (1 << f.low) - 1:
        raise ValidationError(f"La tabla empieza en un múltiplo de 0x{1 << f.low:X}.")
    levels: list[Level] = []
    table = root

    def stop(error: str, why: str) -> Walk:
        return Walk(op, a, parts, low, tuple(levels), None, error, why, None, 0, ())
    for k, index in enumerate(parts):
        at = table + index * f.entry
        e = _entry(f, m.order, memory, at)
        if e is None:
            levels.append(Level(index, table, at, None, 0, (), False))
            return stop("unknown", f"No se ha dado lo que hay en 0x{at:X}, y ahí está la entrada del nivel {k + 1}.")
        flags = tuple((n, e >> b & 1) for n, b in f.bits)
        has = dict(flags)
        frame = e >> f.frame[0] & (1 << f.frame[1]) - 1
        last = k == len(parts) - 1
        leaf = last if f.style == "plain" else last or bool(has.get("PS")) and k >= len(parts) - 3 if f.style == "x86" else bool(has["R"] | has["X"])
        levels.append(Level(index, table, at, e, frame, flags, leaf))
        valid = "P" if f.style == "x86" else "V"
        if not has[valid]:
            return stop("invalid", f"La entrada del nivel {k + 1} tiene {valid} = 0.")
        if f.style == "riscv" and has["W"] and not has["R"]:
            return stop("reserved", f"En el nivel {k + 1}, W = 1 con R = 0 no está permitido.")
        if f.style == "riscv" and last and not leaf:
            return stop("invalid", "Es el último nivel y la entrada señala a otra tabla (R, W y X a 0).")
        if leaf:
            break
        table = frame << f.low
    end = levels[-1]
    more = sum(f.split[len(levels):])                       # página grande: los índices que sobran son posición
    low |= (a >> f.low & (1 << more) - 1) << f.low
    if end.frame & (1 << more) - 1 & ~int(f.style == "x86"):   # en x86, el primero de esos bits es de la caché (PAT)
        return stop("reserved", f"Una página de {1 << f.low + more} bytes tiene que empezar en un múltiplo de su tamaño.")
    real = (end.frame >> more << more + f.low) + low
    error, why = _allowed(f, m.system, op, tuple(levels))
    marks = []
    if not error:
        if f.style != "plain":
            marks = ["A"] if not end.on("A") else []
            marks += ["D"] if op in "EC" and not end.on("D") else []
    return Walk(op, a, parts, low, tuple(levels), real, error, why, None if error else memory.get(real), 1 << f.low + more, tuple(marks))


def _allowed(f: Format, system: bool, op: str, levels: tuple[Level, ...]) -> tuple[str, str]:
    if f.style == "plain":
        return "", ""
    end = levels[-1]
    if f.style == "x86":
        shut = lambda n: next((k for k, x in enumerate(levels, 1) if not x.on(n)), 0)  # noqa: E731
        if not system and (k := shut("U")):
            return "kernel", f"La entrada del nivel {k} tiene U = 0: el usuario no entra."
        if op in "EC" and (k := shut("W")):
            return "readonly", f"La entrada del nivel {k} tiene W = 0."
        if op == "X" and any(x.on("NX") for x in levels):
            return "noexec", f"La entrada del nivel {next(k for k, x in enumerate(levels, 1) if x.on('NX'))} tiene NX = 1."
        return "", ""
    if end.on("U") == system:
        return ("user", "La página tiene U = 1, y el sistema no entra en las del usuario (SUM = 0).") if system else ("kernel", "La página tiene U = 0: el usuario no entra.")
    if op == "X" and not end.on("X"):
        return "noexec", "La página tiene X = 0."
    if op in "LC" and not end.on("R"):
        return "noread", "La página tiene R = 0."
    if op in "EC" and not end.on("W"):
        return "readonly", "La página tiene W = 0."
    return "", ""


def study(m: Machine, asked: str) -> tuple[Walk, ...]:
    memory = read_memory(m.memory, m.order)
    return tuple(walk(m, memory, op, a) for op, a in read_asked(asked))


def told(f: Format, w: Walk) -> tuple[str, ...]:
    """El recorrido, un paso por línea."""
    out = []
    for k, x in enumerate(w.levels, 1):
        line = f"Nivel {k}: 0x{x.table:X} + 0x{x.index:X}·{f.entry} = 0x{x.where:X}"
        if x.entry is None:
            out.append(f"{line}, que no se ha dado.")
            continue
        on = " ".join(n for n, v in x.flags if v) or "ninguno"
        if k == len(w.levels) and w.real is None:
            out.append(f"{line}. Pone 0x{x.entry:0{2 * f.entry}X}, con estos bits a 1: {on}.")
            continue
        out.append(f"{line}. Pone 0x{x.entry:0{2 * f.entry}X}: marco 0x{x.frame:X}, a 1: {on}. " + (f"Página en 0x{x.frame << f.low:X}." if x.leaf else f"Tabla siguiente en 0x{x.frame << f.low:X}."))
    if w.real is not None:
        out.append(f"Dirección real{f', en una página de {w.size >> 20} MB' if w.size >= 1 << 20 else ''}: 0x{w.real - w.low:X} + 0x{w.low:X} = 0x{w.real:X}.")
    if w.error:
        out.append(w.why)
    return tuple(out)


def result(w: Walk) -> str:
    """Lo que saca el programa: el byte leído, «bien» o el error."""
    if w.error:
        return ERRORS[w.error]
    if w.op in "LC":
        return f"0x{w.value:02X}" if w.value is not None else "Bien (no se ha dado ese byte)"
    return "Bien"


def most(f: Format) -> tuple[tuple[int, int], ...]:
    """Lo que ocupa la tabla entera, si está llena: por nivel, cuántos trozos y cuántos bytes."""
    out, tables = [], 1
    for bits in f.split:
        out.append((tables, tables * f.entry << bits))
        tables <<= bits
    return tuple(out)


# -- hacer una tabla --------------------------------------------------------------------------
def build(f: Format, order: str, root: int, free: int, maps: dict[int, tuple[int, int]], inner: int) -> dict[int, bytes]:
    """La memoria de una tabla con esas páginas: página virtual → (marco, bits). Los trozos nuevos se cogen desde ``free``. Devuelve dirección → entrada."""
    out: dict[int, int] = {}
    tables = {(): root}
    for page, (frame, flags) in sorted(maps.items()):
        parts, _low = split(f, page << f.low)
        for k, index in enumerate(parts):
            at = tables[parts[:k]] + index * f.entry
            if k == len(parts) - 1:
                out[at] = frame << f.frame[0] | flags
            else:
                if parts[:k + 1] not in tables:
                    tables[parts[:k + 1]], free = free, free + (f.entry << f.split[k + 1] if f.entry << f.split[k + 1] > 1 << f.low else 1 << f.low)
                out[at] = tables[parts[:k + 1]] >> f.low << f.frame[0] | inner
    return {a: e.to_bytes(f.entry, order) for a, e in out.items()}


def write_memory(entries: dict[int, bytes], fill=None) -> str:
    """En líneas de 16 bytes. ``fill(dirección)`` da los que no están; si no, 0."""
    have = {a + k: b for a, e in entries.items() for k, b in enumerate(e)}
    rows = sorted({a >> 4 for a in have})
    return "\n".join(f"{r << 4:08X}  " + " ".join(f"{have.get((r << 4) + k, fill((r << 4) + k) if fill else 0):02X}" for k in range(16)) for r in rows)


def _example(key: str, root: int, free: int, maps: dict[int, tuple[int, int]], inner: int, data: dict[int, bytes], order: str = "little") -> str:
    return write_memory(build(format_of(key), order, root, free, maps, inner) | data)


EXAMPLES = (
    ("Dos niveles, x86", Machine("x86", "little", "0x1000", _example("x86", 0x1000, 0x2000, {0x00001: (0x5, 0x7), 0x00002: (0x6, 0x5), 0x00C07: (0x8, 0x3), 0xC0000: (0x9, 0x3)}, 0x7, {0x5040: bytes(range(0x40, 0x50)), 0x6000: bytes(range(0x10, 0x20))})),
     "0x1047, E 0x1047, 0x2004, E 0x2004, 0xC07665, 0x3000"),
    ("RISC-V, Sv39", Machine("sv39", "little", "0x80000000", _example("sv39", 0x80000000, 0x80001000, {0x10: (0x80010, 0xDB), 0x11: (0x80011, 0xD7), 0x3FFFFFF: (0x80020, 0xCB)}, 0x1, {0x80010120: bytes(range(0x60, 0x70)), 0x80011000: bytes(range(0xA0, 0xB0))})),
     "X 0x10120, E 0x10120, 0x11008, X 0x11008, 0x3FFFFFF000, 0x4000000000"),
    ("Entradas de 1 byte", Machine("tiny", "little", "0x40", _example("tiny", 0x40, 0x80, {0x021: (0x0A, 0x80), 0x022: (0x0B, 0x80), 0x3FF: (0x0C, 0x80)}, 0x80, {0x140: bytes(range(0x20, 0x30))})),
     "0x0424, 0x0445, 0x7FFF, 0x0460"),
)


def with_format(m: Machine, key: str) -> Machine:
    format_of(key)
    return replace(m, fmt=key)


__all__ = ["ERRORS", "EXAMPLES", "FORMATS", "Format", "Level", "Machine", "OPS", "ORDERS", "Walk", "build", "format_of", "most", "read_asked", "read_memory", "result", "split", "study", "told", "walk", "with_format", "write_memory"]
