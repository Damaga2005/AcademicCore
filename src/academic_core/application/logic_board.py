# SPDX-License-Identifier: MIT
"""El circuito dibujado, en una placa DE2 (UI-11): a qué va cada entrada y salida, qué se enciende y el fichero de pines para Quartus.

Los pulsadores dan 0 al pulsarlos y un segmento se enciende con 0, como en la placa."""

from __future__ import annotations

import re
from dataclasses import dataclass

from academic_core.application.digital_design import INPUT, OUTPUT, DigitalDesign
from academic_core.domain.digital import placa_de2 as DE2
from academic_core.errors import ValidationError

SIZES = {"SW": 18, "KEY": 4, "LEDR": 18, "LEDG": 9, **{f"HEX{k}": 7 for k in range(8)}}
_CLOCKS = ("CLOCK_50", "CLOCK_27")


@dataclass(frozen=True)
class Port:
    name: str
    width: int
    out: bool
    clock: bool = False                                     # mueve el reloj o el borrado de algún biestable


@dataclass(frozen=True)
class Plugged:
    ports: tuple[Port, ...]
    pins: dict[str, tuple[str, int]]                        # «SW[3]» → (señal, bit)
    wrong: dict[str, str]                                   # señal → por qué no


def ports(design: DigitalDesign) -> tuple[Port, ...]:
    from academic_core.application.logic_drawing import _pins, _plain
    from academic_core.domain.digital.drc import secuenciales
    clocks: set[str] = set()
    try:
        els, into, _origin = _plain(design)
        for k in secuenciales(els):
            clocks |= {src for w, src in zip(_pins(els[k]), into[k], strict=False) if w[:3] in ("CLK", "PRE", "CLR")}
    except (ValidationError, KeyError, IndexError):
        pass                                                # a medio dibujar: se reparten igual, sin saber cuál es el reloj
    return tuple(Port(k, e.get("width", 1), e["type"] == OUTPUT, k in clocks) for k, e in design.elements.items() if e["type"] in (INPUT, OUTPUT))


def _in_order(all_: tuple[Port, ...]) -> list[Port]:
    """Como se han dibujado, pero Q2, Q1 y Q0 juntas y de mayor a menor."""
    families: dict[tuple, list[tuple[int, Port]]] = {}
    for p in all_:
        m = re.fullmatch(r"(.*?)_?(\d{1,4})", p.name)
        families.setdefault((p.out, m[1]) if m else (p.out, p.name, ""), []).append((int(m[2]) if m else 0, p))
    return [p for rows in families.values() for _k, p in sorted(rows, key=lambda r: -r[0])]


def suggest(all_: tuple[Port, ...]) -> dict[str, str]:
    """Un reparto para empezar: el reloj a un pulsador, a…g a un dígito y lo demás, por orden, a interruptores y luces."""
    out: dict[str, str] = {}
    free = {"SW": 0, "LEDR": 0, "LEDG": 0, "KEY": 0}

    def take(group: str, n: int) -> str:
        at = free[group]
        if at + n > SIZES[group]:
            return ""
        free[group] = at + n
        return f"{group}{at}" if n == 1 else f"{group}{at + n - 1}-{at}"
    segments = {p.name.lower(): p.name for p in all_ if p.out and p.width == 1 and p.name.lower() in "abcdefg"}
    digit = 0
    if len(segments) == 7:
        out |= {segments[s]: f"HEX0[{k}]" for k, s in enumerate("abcdefg")}
        digit = 1
    for p in reversed(_in_order(all_)):                     # la última, a la derecha: como se lee
        if p.name in out:
            continue
        if not p.out:
            out[p.name] = p.clock and p.width == 1 and take("KEY", 1) or take("SW", p.width)
        elif p.width == 7 and digit < 8:
            out[p.name], digit = f"HEX{digit}", digit + 1
        else:
            out[p.name] = take("LEDR", p.width) or take("LEDG", p.width)
    return {p.name: out[p.name] for p in all_}


def pins_of(text: str) -> tuple[str, ...]:
    """«SW3», «SW7-4», «HEX0», «LEDR[2..0]», «SW3, SW1»: del bit más alto al más bajo."""
    out: list[str] = []
    for part in (p.strip().upper() for p in text.split(",")):
        if part in _CLOCKS:
            out.append(part)
            continue
        m = re.fullmatch(r"(HEX[0-7]|SW|KEY|LEDR|LEDG)\s*\[?\s*(?:(\d{1,2})\s*(?:(?:-|\.\.|:)\s*(?:SW|KEY|LEDR|LEDG)?\s*(\d{1,2}))?)?\s*\]?", part)
        if not m or m[2] is None and not m[1].startswith("HEX"):
            raise ValidationError(f"«{part[:20]}» no está en la placa. Escribe, por ejemplo, SW3, SW7-4, KEY0, LEDR2 o HEX0.")
        top = SIZES[m[1]]
        a = int(m[2]) if m[2] else top - 1
        b = int(m[3]) if m[3] else a if m[2] else 0
        if max(a, b) >= top:
            raise ValidationError(f"{m[1]} llega hasta {m[1]}{top - 1}." if not m[1].startswith("HEX") else f"{m[1]} tiene los segmentos 0 a 6.")
        out += [f"{m[1]}[{k}]" for k in range(a, b + (1 if b > a else -1), 1 if b > a else -1)]
    return tuple(out)


def plug(all_: tuple[Port, ...], places: dict[str, str]) -> Plugged:
    pins: dict[str, tuple[str, int]] = {}
    wrong: dict[str, str] = {}
    for p in all_:
        text = places.get(p.name, "").strip()
        if not text:
            wrong[p.name] = "Sin sitio."
            continue
        try:
            found = pins_of(text)
            if len(found) != p.width:
                raise ValidationError(f"Tiene {p.width} bit{'s' if p.width > 1 else ''} y ahí hay {len(found)}.")
            for pin in found:
                group = pin.partition("[")[0]
                if p.out == (group in ("SW", "KEY", *_CLOCKS)):
                    raise ValidationError("Una salida va a LEDR, LEDG o HEX." if p.out else "Una entrada va a SW, KEY o CLOCK_50.")
                if pin in pins or found.count(pin) > 1:
                    raise ValidationError(f"{pin} ya está ocupado" + (f" por {pins[pin][0]}." if pin in pins else "."))
        except ValidationError as exc:
            wrong[p.name] = str(exc)
            continue
        pins |= {pin: (p.name, len(found) - 1 - k) for k, pin in enumerate(found)}
    return Plugged(all_, pins, wrong)


def _to(name: str, bit: int, width: int) -> str:
    return f"{name}[{bit}]" if width > 1 else name


def assignments(x: Plugged) -> str:
    """Las líneas para el fichero .qsf del proyecto."""
    if x.wrong:
        name, why = next(iter(x.wrong.items()))
        raise ValidationError(f"{name}: {why}")
    width = {p.name: p.width for p in x.ports}
    rows = ["# Terasic DE2, Cyclone II EP2C35F672C6", 'set_global_assignment -name FAMILY "Cyclone II"', "set_global_assignment -name DEVICE EP2C35F672C6"]
    rows += [f'set_location_assignment {DE2.PINES_DE2_BASE[pin]} -to "{_to(name, bit, width[name])}"' for pin, (name, bit) in x.pins.items()]
    return "\n".join(rows) + "\n"


def lit(x: Plugged, values: dict[str, int | None]) -> dict[str, tuple[int | None, ...]]:
    """Lo que hay en cada pin usado, por grupos: el nivel 0 o 1, y ``None`` si nadie lo mueve o no se sabe."""
    out: dict[str, list[int | None]] = {g: [None] * n for g, n in SIZES.items()}
    for pin, (name, bit) in x.pins.items():
        if pin in _CLOCKS:
            continue
        group, _s, at = pin.rstrip("]").partition("[")
        v = values.get(name)
        out[group][int(at)] = None if v is None else v >> bit & 1
    return {g: tuple(v) for g, v in out.items()}


def digit(levels: tuple[int | None, ...]) -> str:
    """La cifra que se lee en un display: vacío si está apagado, «?» si no es ninguna."""
    if all(v is None or v for v in levels):
        return ""
    pattern = sum((1 if v is None else v) << k for k, v in enumerate(levels))
    return next((f"{n:X}" for n in range(16) if DE2.bcd_a_7seg_activo_bajo(n) == pattern), "?")


def seven() -> DigitalDesign:
    """Un ejemplo: cuatro interruptores y su cifra."""
    d = DigitalDesign("cifra")
    a = d.add_input(2, 8, 4)
    d.rename(a, "N")
    m = d.add_msi("SEG7", {"modo": "hex", "activo": "bajo"}, 12, 6)
    d.connect("N", m, 0)
    for k, s in enumerate("abcdefg"):
        o = d.add_output(24, 2 + 3 * k)
        d.connect(f"{m}.{k}", o, 0)
        d.rename(o, s)
    return d


__all__ = ["Plugged", "Port", "SIZES", "assignments", "digit", "lit", "pins_of", "plug", "ports", "seven", "suggest"]
