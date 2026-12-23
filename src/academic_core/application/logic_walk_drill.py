# SPDX-License-Identifier: MIT
"""Ejercicios de recorrer la tabla de páginas (UI-11): la dirección real, y si se puede."""

from __future__ import annotations

import random
import re
from dataclasses import dataclass

from academic_core.application import logic_walk as W
from academic_core.errors import ValidationError

TASKS = (("real", "Dirección real"), ("can", "Qué pasa"))
CHOICES = (("", "Se puede"), ("invalid", "No es válida"), ("readonly", "Solo se puede leer"), ("kernel", "Es del sistema"))


@dataclass(frozen=True)
class Task:
    kind: str
    text: str
    given: tuple[str, ...]
    machine: W.Machine
    walk: W.Walk
    answer: str                                             # la dirección, en hexadecimal, o la clave de lo que pasa
    steps: tuple[str, ...]
    traps: tuple[tuple[str, str], ...]


def _entry(x: W.Level, order: str) -> int:
    """La misma entrada, leída con los bytes al revés."""
    return int.from_bytes(x.entry.to_bytes(4, order), "big" if order == "little" else "little")


def task(kind: str, seed: int) -> Task:
    r = random.Random(f"walk-{kind}-{seed}")
    f = W.FORMATS[0]
    order = r.choice(("little", "big"))
    root = r.randrange(0x100, 0x200) << 12
    high = r.sample(range(1, 1000), 2)
    pages = [h << 10 | r.randrange(1, 1000) for h in high for _ in range(2)]
    maps = {p: (r.randrange(0x300, 0xFFF), r.choice((0x7, 0x7, 0x5, 0x3, 0x6)) if kind == "can" else r.choice((0x7, 0x5))) for p in pages}
    page = r.choice(pages)
    a = page << 12 | r.randrange(1, 0xFFF)
    op = r.choice("LEE") if kind == "can" else "L"
    memory = W.write_memory(W.build(f, order, root, root + 0x1000 * r.randint(1, 9), maps, 0x7))
    m = W.Machine("x86", order, f"0x{root:X}", memory)
    w = W.study(m, f"{op} 0x{a:X}")[0]
    steps = (f"0x{a:X} se parte en 10, 10 y 12 bits: 0x{w.parts[0]:X}, 0x{w.parts[1]:X} y 0x{w.low:X}.", *W.told(f, w))
    given = (f"La tabla del primer nivel empieza en 0x{root:X}.", "Páginas de 4 KB; entradas de 4 bytes: el marco en los 20 bits altos; P, W y U en los bits 0, 1 y 2.",
             f"En memoria va primero el byte {'menos' if order == 'little' else 'más'} significativo.", "", *memory.splitlines())
    if kind == "can":
        return Task(kind, f"Un programa de usuario quiere {W.OPS[op].lower()} en la dirección virtual 0x{a:X}. ¿Qué pasa?", given, m, w, w.error, steps, ())
    one, two = w.levels
    traps = {f"{(one.frame << 12) + w.low:X}": "Te has quedado en el primer nivel: eso está en la tabla siguiente.", f"{two.entry + w.low:X}": "Los 12 bits bajos de la entrada son permisos: quítalos antes de sumar la posición.",
             f"{two.frame << 12:X}": "Falta sumar la posición dentro de la página.", f"{(_entry(two, order) >> 12 << 12) + w.low:X}": "Has leído los bytes en el otro orden.", f"{a:X}": "Esa es la dirección virtual."}
    answer = f"{w.real:X}"
    traps.pop(answer, None)
    return Task(kind, f"¿A qué dirección real va la dirección virtual 0x{a:X}? En hexadecimal.", given, m, w, answer, steps, tuple(traps.items()))


def judge(text: str, t: Task) -> tuple[bool, str]:
    if t.kind == "can":
        if text not in dict(CHOICES):
            raise ValidationError("Elige una de las respuestas.")
        if text == t.answer:
            return True, "Correcto." + (f" {t.walk.why}" if t.walk.why else "")
        return False, "Sí hay algo que lo impide: mira los bits de los dos niveles." if not text else "Eso pasaría con otros bits. Mira P, W y U en los dos niveles." if t.answer else "Con esos bits se puede."
    m = re.fullmatch(r"\s*(?:0[xX])?([0-9A-Fa-f]{1,8})\s*", text)
    if m is None:
        raise ValidationError("Escribe la dirección en hexadecimal, como 0x4C047.")
    mine = m[1].upper().lstrip("0") or "0"
    if mine == t.answer:
        return True, "Correcto."
    return False, next((why for x, why in t.traps if x == mine), "No es esa.")


__all__ = ["CHOICES", "TASKS", "Task", "judge", "task"]
