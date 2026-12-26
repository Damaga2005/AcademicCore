# SPDX-License-Identifier: MIT
"""El dibujo de una función con un multiplexor, un decodificador o una memoria (UI-11).

Lo que lleva cada bloque lo decide ``domain.digital.boolean.techmap``; aquí se coloca y se comprueba, fila a fila, que da la tabla."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from academic_core.application.digital_design import INPUT, OUTPUT, DigitalDesign, default_stim
from academic_core.domain.digital.boolean import to_text
from academic_core.domain.digital.boolean.techmap import a_decodificador, a_multiplexor, a_rom
from academic_core.domain.digital.boolean.expr import VAR_RE, And, BoolExpr, Const, Not, Var, evaluate
from academic_core.errors import ValidationError

KINDS = ("mux", "decodificador", "rom")
MAX_INPUTS = 5                                              # más patas no se leen
WIDEST = 8                                                  # entradas de una puerta del logigrama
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


def _joined(d: DigitalDesign, kind: str, signals: list[str]) -> str:
    """Una puerta con todas las señales; con más de ocho, antes van por grupos."""
    while len(signals) > WIDEST:
        first = {"NOR": "OR", "NAND": "AND"}.get(kind, kind)
        size = -(-len(signals) // -(-len(signals) // WIDEST))
        parts = [signals[k:k + size] for k in range(0, len(signals), size)]
        signals = [_joined(d, first, p) if len(p) > 1 else p[0] for p in parts]
    gate = d.add_gate(kind)
    d.elements[gate]["n"] = len(signals)
    for k, s in enumerate(signals):
        d.connect(s, gate, k)
    return gate


def _gates(d: DigitalDesign, e: BoolExpr, made: dict[BoolExpr, str]) -> str:
    """La señal de ``e``, con las puertas que hagan falta; lo que ya esté hecho se aprovecha."""
    if e not in made:
        if isinstance(e, Const):
            made[e] = d.add_const(e.value)
        elif isinstance(e, Not):
            below, made[e] = _gates(d, e.arg, made), d.add_gate("NOT")
            d.connect(below, made[e], 0)
        else:
            made[e] = _joined(d, "AND" if isinstance(e, And) else "OR", [_gates(d, a, made) for a in e.args])
    return made[e]


def opens(kind: str, inputs: int) -> bool:
    """Si se puede abrir en el logigrama: el decodificador de la biblioteca acaba en 5 entradas."""
    return kind in KINDS and 2 <= inputs <= (MAX_INPUTS if kind == "decodificador" else 6)


def design(kind: str, name: str, names, values: str) -> DigitalDesign:
    """Lo mismo que ``picture``, como circuito para el logigrama: el bloque, lo que lo une y las puertas de sus entradas."""
    if kind not in KINDS:
        raise ValidationError("Ese bloque no se dibuja.")
    if not {"0", "1"} <= set(values):
        raise ValidationError("La función es constante: no necesita ningún bloque.")
    if not opens(kind, len(names)):
        raise ValidationError(f"El decodificador del logigrama llega a {MAX_INPUTS} entradas.")
    names = tuple(names)
    ones, free = ([k for k, v in enumerate(values) if v == x] for x in "1X")
    d = DigitalDesign(name)
    for k, v in enumerate(names):
        d.elements[v] = {"type": INPUT, "x": 0, "y": 4 * k, **default_stim(len(names) - 1 - k), "initial": "LOW"}
    made: dict[BoolExpr, str] = {Var(v): v for v in names}

    def bus(signals: list[str]) -> str:
        """Las señales, de la de menos peso a la de más, en un cable."""
        if len(signals) == 1:
            return signals[0]
        join = d.add_join(len(signals))
        for k, s in enumerate(signals):
            d.connect(s, join, k)
        return join
    if kind == "mux":
        m = a_multiplexor(names, ones, free)
        data = bus([_gates(d, e.dato, made) for e in m.entradas])
        pick = bus(list(reversed(m.seleccion)))
        block = d.add_msi("MUX", {"k": len(m.seleccion)})
        d.connect(data, block, 0)
        d.connect(pick, block, 1)
        end = f"{block}.0"
    elif kind == "rom":
        block = d.add_msi("ROM", {"a": len(names), "w": 1, "contenido": [int(w) for w in a_rom(names, [(name, ones, free)]).palabras]})
        d.connect(bus(list(reversed(names))), block, 0)
        end = f"{block}.0"
    else:
        m = a_decodificador(names, ones, free)
        block = d.add_msi("DEC", {"k": len(names), "habilitacion": False})
        d.connect(bus(list(reversed(names))), block, 0)
        split = d.add_split(1 << len(names))
        d.connect(f"{block}.0", split, 0)
        used = sorted(m.salidas)
        if len(used) == 1:
            end = f"{split}.{used[0]}"
            if m.puerta == "NOR":
                gate = d.add_gate("NOT")
                d.connect(end, gate, 0)
                end = gate
        else:
            end = _joined(d, m.puerta, [f"{split}.{i}" for i in used])
    out = name if name not in d.elements and VAR_RE.fullmatch(name) else "Y"
    while out in d.elements:
        out += "1"
    d.elements[out] = {"type": OUTPUT, "x": 0, "y": 0}
    d.connect(end, out, 0)
    found = d.funcion()
    table = found.tabla()
    place = {i: len(found.variables) - 1 - k for k, (i, _v) in enumerate(found.variables)}
    for row, v in enumerate(values):
        at = sum((row >> len(names) - 1 - k & 1) << place[x] for k, x in enumerate(names))
        if v != "X" and table.ones[0] >> at & 1 != int(v):
            raise ValidationError(f"El circuito no da la tabla en la fila {row}. No se abre.")
    return d


__all__ = ["KINDS", "MAX_INPUTS", "Picture", "design", "opens", "picture"]
