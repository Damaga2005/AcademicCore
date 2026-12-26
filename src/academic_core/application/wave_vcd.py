# SPDX-License-Identifier: MIT
"""Leer un fichero VCD (*Value Change Dump*, IEEE 1364): las ondas que guardan simuladores y analizadores lógicos.

Se leen las señales digitales, las de un bit y los buses, que se abren en sus bits. Las reales, los textos y los eventos se saltan.
Los tiempos salen en nanosegundos, exactos, y empiezan en 0."""

from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal

from academic_core.errors import ValidationError

MAX_VCD, MAX_CHANGES = 2_000_000, 200_000
_UNIT = {"s": Decimal(10**9), "ms": Decimal(10**6), "us": Decimal(1000), "ns": Decimal(1), "ps": Decimal("0.001"), "fs": Decimal("0.000001")}
_SKIP = {"real", "realtime", "string", "event", "parameter"}


@dataclass(frozen=True)
class Dump:
    runs: dict[str, tuple[tuple[Decimal, Decimal, str], ...]]  # señal → (desde, hasta, valor)
    zero: Decimal                                              # ns en que empieza el fichero
    skipped: tuple[str, ...] = ()                              # las que no son digitales
    extra: tuple[str, ...] = ()                                # las que no caben


def is_vcd(text: str) -> bool:
    return text.lstrip()[:1] == "$" and "$enddefinitions" in text


def _bits(name: str, width: int, spread: str) -> list[str]:
    """El bus, bit a bit, el de más peso primero; con el rango que diga el fichero."""
    if width == 1:
        return [name + spread]
    m = re.fullmatch(r"\[(\d+):(\d+)\]", spread)
    a, b = (int(m[1]), int(m[2])) if m and abs(int(m[1]) - int(m[2])) == width - 1 else (width - 1, 0)
    return [f"{name}{k}" for k in (range(a, b - 1, -1) if a >= b else range(a, b + 1))]


def read(text: str, most: int = 32) -> Dump:
    if len(text) > MAX_VCD:
        raise ValidationError("El fichero es demasiado grande: hasta 2 MB.")
    head, sep, body = text.partition("$enddefinitions")
    if not sep:
        raise ValidationError("No es un VCD: le falta $enddefinitions.")
    scale, scope, found, skipped = Decimal(1), [], [], []       # found: (código, ancho, camino, bits)
    for word, inside in re.findall(r"\$(\w+)(.*?)\$end\b", head, re.S):
        p = inside.split()
        if word == "timescale":
            m = re.fullmatch(r"(1|10|100)(s|ms|us|ns|ps|fs)", "".join(p))
            if m is None:
                raise ValidationError(f"No se entiende la escala de tiempo «{' '.join(p)}».")
            scale = int(m[1]) * _UNIT[m[2]]
        elif word == "scope":
            scope.append(p[-1] if p else "")
        elif word == "upscope":
            del scope[-1:]
        elif word == "var":
            if len(p) < 4 or not p[1].isdecimal() or not int(p[1]):
                raise ValidationError(f"No se entiende la señal «{' '.join(p)}».")
            spread = "".join(p[4:])
            name = p[3]
            if (m := re.fullmatch(r"(.+?)(\[\d+(?::\d+)?\])", name)) and not spread:
                name, spread = m[1], m[2]
            if p[0] in _SKIP:
                skipped.append(name)
            else:
                found.append((p[2], int(p[1]), ".".join(scope), name, spread))
    if not found:
        raise ValidationError("El fichero no tiene ninguna señal digital.")
    short = [f"{n}{s}" for _c, _w, _p, n, s in found]
    owners: dict[str, list[tuple[str, int]]] = {}               # código → (señal, bit desde la izquierda)
    names, extra = [], []
    for (code, width, path, name, spread), key in zip(found, short, strict=True):
        full = f"{path}.{name}" if short.count(key) > 1 and path else name
        for k, bit in enumerate(_bits(full, width, spread)):
            if bit in names:                                    # la misma señal, vista desde dos sitios
                continue
            if len(names) >= most:
                extra.append(bit)
                continue
            names.append(bit)
            owners.setdefault(code, []).append((bit, width - 1 - k))
    now, first = Decimal(0), None
    changes: dict[str, list[tuple[Decimal, str]]] = {n: [] for n in names}
    words, count = iter(body.split()), 0
    comment = False
    for w in words:
        if comment:
            comment = w != "$end"
        elif w == "$comment":
            comment = True
        elif w[0] == "$":
            continue
        elif w[0] == "#":
            if not w[1:].isdecimal() or int(w[1:]) * scale < now:
                raise ValidationError(f"El tiempo «{w}» no es un número o va hacia atrás.")
            now = int(w[1:]) * scale
            first = now if first is None else first
        else:
            kind = w[0].lower()
            if kind in "br":
                value, code = w[1:].lower(), next(words, None)
            elif kind in "s":
                next(words, None)
                continue
            else:
                value, code = kind, w[1:]
            if code is None or kind != "r" and (not value or set(value) - set("01xz")):
                raise ValidationError(f"No se entiende el cambio «{w}».")
            if kind == "r":
                continue
            fill = value[0] if value[0] in "xz" else "0"
            for name, bit in owners.get(code, ()):
                v = value[-1 - bit] if bit < len(value) else fill
                v = "X" if v in "xz" else v
                mine = changes[name]
                if mine and mine[-1][0] == now:                 # el último valor de ese instante
                    mine[-1] = (now, v)
                elif not mine or mine[-1][1] != v:
                    mine.append((now, v))
                    count += 1
                if count > MAX_CHANGES:
                    raise ValidationError(f"Hay demasiados cambios: hasta {MAX_CHANGES}.")
    if first is None or now <= first:
        raise ValidationError("El fichero no avanza en el tiempo.")
    runs = {}
    for name, mine in changes.items():
        mine = mine if mine and mine[0][0] <= first else [(first, "X"), *mine]
        mine = [c for i, c in enumerate(mine) if i == 0 or c[1] != mine[i - 1][1]]
        ends = [t for t, _v in mine[1:]] + [now]
        runs[name] = tuple((a - first, b - first, v) for (a, v), b in zip(mine, ends, strict=True) if b > a) or ((Decimal(0), now - first, mine[-1][1]),)
    return Dump(runs, first, tuple(skipped), tuple(extra))


__all__ = ["MAX_VCD", "Dump", "is_vcd", "read"]
