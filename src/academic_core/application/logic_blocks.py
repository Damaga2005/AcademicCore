# SPDX-License-Identifier: MIT
"""El dibujo de una función con un multiplexor, un decodificador o una memoria (UI-11).

Lo que lleva cada bloque lo decide ``domain.digital.boolean.techmap``; aquí se coloca y se comprueba, fila a fila, que da la tabla."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from academic_core.domain.digital.boolean import to_text
from academic_core.domain.digital.boolean.techmap import a_decodificador, a_multiplexor, a_rom
from academic_core.domain.digital.boolean.expr import evaluate
from academic_core.errors import ValidationError

KINDS = ("mux", "decodificador", "rom")
MAX_INPUTS = 5                                              # más patas no se leen
_PIN, _LANE = 20, 8


@dataclass(frozen=True)
class Picture:
    kind: str
    items: tuple[dict, ...]
    width: float
    height: float
    values: Callable[[int], dict[str, int]]                 # fila → lo que vale cada cable; «out» es la salida
    about: str


class _Pen:
    def __init__(self) -> None:
        self.items: list[dict] = []

    def line(self, net: str, *pts) -> None:
        self.items.append({"kind": "wire", "net": net, "points": [list(p) for p in pts]})

    def word(self, text: str, x: float, y: float, net: str = "", side: str = "center", small: bool = False, plain: bool = True) -> None:
        self.items.append({"kind": "text", "net": net, "points": [[x, y]], "text": text, "side": side, "small": small, "plain": plain})

    def box(self, x: float, y: float, w: float, h: float) -> None:
        self.items.append({"kind": "box", "x": x, "y": y, "w": w, "h": h})

    def out(self, name: str, x: float, y: float) -> float:
        self.line("out", (x, y), (x + 34, y))
        self.word(name, x + 40, y, "out", "right", plain=False)
        return x + 76 + 9 * len(name)


def _bits(names, row: int) -> dict[str, int]:
    return {v: row >> len(names) - 1 - k & 1 for k, v in enumerate(names)}


def _mux(name: str, names, ones, free) -> Picture:
    m, p = a_multiplexor(names, ones, free), _Pen()
    n, s = len(m.entradas), len(m.seleccion)
    wide, top = max(96, 34 * s), 14
    texts = [to_text(e.dato) for e in m.entradas]
    x = 30 + 9 * max(map(len, texts))
    high = n * _PIN + 44
    p.box(x + 24, top, wide, high)
    p.word("MUX", x + 24 + wide / 2, top + 14)
    for k, t in enumerate(texts):
        y = top + 34 + k * _PIN
        p.word(t, x - 6, y, f"d{k}", "left")
        p.line(f"d{k}", (x, y), (x + 24, y))
        p.word(str(k), x + 30, y, f"s{k}", "right", True)
    for k, v in enumerate(m.seleccion):
        at = x + 24 + wide * (k + 1) / (s + 1)
        p.word(f"S{s - 1 - k}", at, top + high - 12, small=True)
        p.line(v, (at, top + high), (at, top + high + 22))
        p.word(v, at, top + high + 34, v)
    end = p.out(name, x + 24 + wide, top + high / 2)

    def values(row: int) -> dict[str, int]:
        v = _bits(names, row)
        data = {f"d{k}": int(evaluate(e.dato, v)) for k, e in enumerate(m.entradas)}
        now = int("".join(str(v[x]) for x in m.seleccion), 2)
        return v | data | {f"s{k}": int(k == now) for k in range(n)} | {"out": data[f"d{now}"]}
    return Picture("mux", tuple(p.items), end, top + high + 46, values, "Las entradas de abajo eligen cuál de las de la izquierda sale.")


def _decoder(name: str, names, ones, free) -> Picture:
    m, p = a_decodificador(names, ones, free), _Pen()
    n, many, top = len(names), 1 << len(names), 14
    x, wide = 24 + 9 * max(map(len, names)), 84
    high = many * _PIN + 30
    at = [top + 34 + k * _PIN for k in range(many)]
    p.box(x + 24, top, wide, high)
    p.word("DEC", x + 24 + wide / 2, top + 14)
    for k, v in enumerate(names):
        y = top + 20 + (high - 20) * (k + 1) / (n + 1)
        p.word(v, x - 6, y, v, "left")
        p.line(v, (x, y), (x + 24, y))
        p.word(f"A{n - 1 - k}", x + 30, y, side="right", small=True)
    right = x + 24 + wide
    for k in range(many):
        p.word(str(k), right - 6, at[k], f"y{k}", "left", True)
        if k not in m.salidas:
            p.line(f"y{k}", (right, at[k]), (right + 10, at[k]))
    used, flips = sorted(m.salidas), m.puerta == "NOR"
    if len(used) == 1 and not flips:
        end = p.out(name, right, at[used[0]])
        height = top + high
    else:
        c = len(used)
        mid, tall = (at[used[0]] + at[used[-1]]) / 2, max(26.0 if c == 1 else 40.0, c * 14.0)
        pins = [mid - tall / 2 + tall * (k + 1) / (c + 1) for k in range(c)]
        # los que bajan doblan tanto más tarde cuanto más arriba están, y los que suben al revés: así no se cruzan
        down, up = [k for k in range(c) if pins[k] > at[used[k]]], [k for k in reversed(range(c)) if pins[k] < at[used[k]]]
        lanes = max(len(down), len(up), 1)
        gate = right + 32 + lanes * _LANE
        for group in (down, up):
            for i, k in enumerate(group):
                bend = gate - 14 - i * _LANE
                p.line(f"y{used[k]}", (right, at[used[k]]), (bend, at[used[k]]), (bend, pins[k]), (gate, pins[k]))
        for k in range(c):
            if k not in down and k not in up:
                p.line(f"y{used[k]}", (right, at[used[k]]), (gate, pins[k]))
        w = 32 if c == 1 else 46
        p.items.append({"kind": "gate", "net": "out", "type": "NOT" if c == 1 else m.puerta, "down": False, "x": gate, "y": mid - tall / 2, "w": w, "h": tall})
        end, height = p.out(name, gate + w, mid), max(top + high, mid + tall / 2)

    def values(row: int) -> dict[str, int]:
        some = int(row in m.salidas)
        return _bits(names, row) | {f"y{k}": int(k == row) for k in range(many)} | {"out": 1 - some if flips else some}
    return Picture("decodificador", tuple(p.items), end, height + 12, values, "Solo una salida del bloque está a 1: la del número que forman las entradas. " + ("Se juntan las de los ceros y se niega." if flips else "Se juntan las de los unos."))


def _rom(name: str, names, ones, free) -> Picture:
    m, p = a_rom(names, [(name, ones, free)]), _Pen()
    n, many, top = len(names), len(m.palabras), 14
    columns = 2 if many > 16 else 1
    rows, cell = many // columns, 48 + 8 * n
    x, wide = 24 + 9 * max(map(len, names)), 34 + columns * cell
    high = rows * 18 + 40
    p.box(x + 24, top, wide, high)
    p.word(f"ROM {many} × 1", x + 24 + wide / 2, top + 14)
    for k, v in enumerate(names):
        y = top + 20 + (high - 20) * (k + 1) / (n + 1)
        p.word(v, x - 6, y, v, "left")
        p.line(v, (x, y), (x + 24, y))
        p.word(f"A{n - 1 - k}", x + 30, y, side="right", small=True)
    for k, w in enumerate(m.palabras):
        p.word(f"{k:0{n}b}  →  {w}", x + 24 + 34 + cell * (k // rows + 0.5) - 4, top + 36 + (k % rows) * 18, f"w{k}", small=True)
    end = p.out(name, x + 24 + wide, top + high / 2)

    def values(row: int) -> dict[str, int]:
        return _bits(names, row) | {f"w{k}": int(k == row) for k in range(many)} | {"out": int(m.palabras[row])}
    return Picture("rom", tuple(p.items), end, top + high + 12, values, "Las entradas son la dirección, y dentro está la tabla tal cual." + (" Los indiferentes se graban a 0." if m.indiferentes_a_0 else ""))


def picture(kind: str, name: str, names, values: str) -> Picture:
    """``values`` es la columna de la tabla, con 0, 1 y X."""
    if kind not in KINDS:
        raise ValidationError("Ese bloque no se dibuja.")
    if not 2 <= len(names) <= MAX_INPUTS:
        raise ValidationError(f"Se dibuja de 2 a {MAX_INPUTS} entradas.")
    if not {"0", "1"} <= set(values):
        raise ValidationError("La función es constante: no necesita ningún bloque.")
    ones, free = ([k for k, v in enumerate(values) if v == x] for x in "1X")
    made = {"mux": _mux, "decodificador": _decoder, "rom": _rom}[kind](name, tuple(names), ones, free)
    if bad := [k for k, v in enumerate(values) if v != "X" and made.values(k)["out"] != int(v)]:
        raise ValidationError(f"El bloque no da la tabla en la fila {bad[0]}. No se dibuja.")
    return made


__all__ = ["KINDS", "MAX_INPUTS", "Picture", "picture"]
