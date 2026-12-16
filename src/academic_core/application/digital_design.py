# SPDX-License-Identifier: MIT
"""Editable digital circuit design: pure data + edit operations, no Qt."""
from __future__ import annotations
import json
import math
import re
from decimal import Decimal, InvalidOperation
from academic_core.domain.circuits.digital import (
    DigitalCircuit, DigitalComponent, DigitalProbe, GateKind, LogicState,
    PatternStimulus, ToggleStimulus,
)
from academic_core.domain.circuits.digital.components import ARITY_RANGE
from academic_core.errors import ValidationError

SCHEMA = "digital-design/1"
INPUT = "INPUT"
GATES = tuple(k.value for k in GateKind)
MAX_ELEMENTS = 64
MAX_ARITY = 8
MODES = ("const", "toggle", "pattern")
_L, _H = LogicState.LOW, LogicState.HIGH
_ID = re.compile(r"[A-Za-z_][A-Za-z0-9_]{0,31}\Z")

def _bad(msg: str) -> ValidationError:
    return ValidationError(f"INVALID_DESIGN: {msg}")

def _dec(text, what: str) -> Decimal:
    try:
        v = Decimal(str(text).strip())
    except (InvalidOperation, ValueError, TypeError):
        raise _bad(f"{what}: '{text}' no es un número") from None
    if not v.is_finite() or v < 0:
        raise _bad(f"{what}: debe ser un número ≥ 0")
    return v

def _count(value) -> int:
    if isinstance(value, bool):
        raise _bad("count debe ser un entero entre 1 y 1000")
    if isinstance(value, int):
        count = value
    elif isinstance(value, str) and re.fullmatch(r"[0-9]+", value.strip()):
        count = int(value.strip())
    else:
        raise _bad("count debe ser un entero entre 1 y 1000")
    if not 1 <= count <= 1000:
        raise _bad("count debe ser un entero entre 1 y 1000")
    return count


def _coordinate(value, field: str):
    """Coordinates are finite JSON numbers; bools and numeric strings are invalid."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise _bad(f"{field} debe ser un número finito")
    if isinstance(value, float) and not math.isfinite(value):
        raise _bad(f"{field} debe ser un número finito")
    return value


def _pin(value) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise _bad("pin debe ser un entero no negativo")
    return value

def default_stim(index: int) -> dict:
    """Distinct rates so a fresh design already shows every input combination."""
    return {"mode": "toggle", "initial": "LOW", "first": "HIGH", "start": "0.5",
            "period": str(Decimal("0.5") * (2 ** index)), "count": max(2, 8 >> index),
            "step": "1", "states": "HLH"}

class DigitalDesign:
    def __init__(self, name: str = "mi-circuito"):
        if not isinstance(name, str) or not name.strip() or len(name) > 64:
            raise _bad("name debe ser un texto no vacío de hasta 64 caracteres")
        self.name = name
        self.elements: dict[str, dict] = {}
        self.wires: list[tuple[str, str, int]] = []

    def _new_id(self, prefix: str) -> str:
        if len(self.elements) >= MAX_ELEMENTS:
            raise _bad(f"máximo {MAX_ELEMENTS} elementos")
        k = 1
        while f"{prefix}{k}" in self.elements:
            k += 1
        return f"{prefix}{k}"

    def add_input(self, x: int = 0, y: int = 0) -> str:
        x, y = _coordinate(x, "x"), _coordinate(y, "y")
        n = sum(1 for e in self.elements.values() if e["type"] == INPUT)
        eid = self._new_id("in")
        self.elements[eid] = {"type": INPUT, "x": x, "y": y, **default_stim(n)}
        return eid

    def add_gate(self, kind: str, x: int = 0, y: int = 0) -> str:
        x, y = _coordinate(x, "x"), _coordinate(y, "y")
        if kind not in GATES:
            raise _bad(f"puerta desconocida: {kind}")
        eid = self._new_id(kind.lower())
        self.elements[eid] = {"type": kind, "x": x, "y": y, "n": ARITY_RANGE[GateKind(kind)][0]}
        return eid

    def move(self, eid: str, x: int, y: int) -> None:
        nx, ny = _coordinate(x, "x"), _coordinate(y, "y")
        self._el(eid).update(x=nx, y=ny)

    def rename(self, eid: str, new: str) -> None:
        self._el(eid)
        if not isinstance(new, str) or not _ID.fullmatch(new):
            raise _bad("el nombre usa letras, dígitos o _ (máx. 32) y no empieza por dígito")
        if new == eid:
            return
        if new in self.elements:
            raise _bad(f"ya existe '{new}'")
        self.elements = {(new if k == eid else k): v for k, v in self.elements.items()}
        self.wires = [(new if s == eid else s, new if d == eid else d, p) for s, d, p in self.wires]

    def delete(self, eid: str) -> None:
        self._el(eid)
        del self.elements[eid]
        self.wires = [w for w in self.wires if eid not in w[:2]]

    def connect(self, src: str, dst: str, pin: int) -> None:
        pin = _pin(pin)
        self._el(src)
        gate = self._el(dst)
        if gate["type"] == INPUT:
            raise _bad("una entrada no tiene pines de entrada")
        if not 0 <= pin < gate["n"]:
            raise _bad(f"{dst} no tiene el pin {pin}")
        if src == dst:
            raise _bad("una puerta no puede alimentarse a sí misma")
        self.wires = [w for w in self.wires if (w[1], w[2]) != (dst, pin)] + [(src, dst, pin)]

    def disconnect(self, dst: str, pin: int) -> None:
        pin = _pin(pin)
        gate = self._el(dst)
        if gate["type"] == INPUT or pin >= gate["n"]:
            raise _bad(f"{dst} no tiene el pin {pin}")
        self.wires = [w for w in self.wires if (w[1], w[2]) != (dst, pin)]

    def set_arity(self, gid: str, n: int) -> None:
        if isinstance(n, bool) or not isinstance(n, int):
            raise _bad("el número de entradas debe ser un entero")
        g = self._el(gid)
        if g["type"] == INPUT:
            raise _bad("una entrada no tiene número de pines")
        lo, hi = ARITY_RANGE[GateKind(g["type"])]
        if not lo <= n <= min(hi, MAX_ARITY):
            raise _bad(f"{g['type']} admite de {lo} a {min(hi, MAX_ARITY)} entradas")
        g["n"] = n
        self.wires = [w for w in self.wires if w[1] != gid or w[2] < n]

    def set_stimulus(self, eid: str, **fields) -> None:
        e = self._el(eid)
        if e["type"] != INPUT:
            raise _bad("solo las entradas tienen estímulo")
        allowed = {"mode", "initial", "first", "start", "period", "count", "step", "states"}
        unknown = set(fields) - allowed
        if unknown:
            raise _bad(f"campos de estímulo desconocidos: {', '.join(sorted(unknown))}")
        new = {**e, **fields}
        mode = new.get("mode")
        if mode not in MODES:
            raise _bad(f"modo desconocido: {mode}")
        for key in ("initial", "first"):
            if key not in new or new[key] not in ("LOW", "HIGH"):
                raise _bad(f"{key} debe ser LOW o HIGH")
        for key in ("start", "period", "step"):
            if key not in new:
                raise _bad(f"{key} es obligatorio")
            value = _dec(new[key], key)
            if key != "start" and value <= 0:
                raise _bad(f"{key} debe ser > 0")
        if new["mode"] == "toggle":
            if "count" not in new:
                raise _bad("count es obligatorio")
            new["count"] = _count(new["count"])
        if new["mode"] == "pattern" and (
                "states" not in new or not re.fullmatch(r"[HLhl01]{1,64}", str(new["states"]))):
            raise _bad("el patrón usa H/L (o 1/0), de 1 a 64 símbolos")
        e.update(new)

    def _el(self, eid: str) -> dict:
        if not isinstance(eid, str):
            raise _bad("el id del elemento debe ser texto")
        if eid not in self.elements:
            raise _bad(f"no existe el elemento '{eid}'")
        return self.elements[eid]

    def source_of(self, gid: str, pin: int) -> str | None:
        pin = _pin(pin)
        gate = self._el(gid)
        if gate["type"] == INPUT or pin >= gate["n"]:
            raise _bad(f"{gid} no tiene el pin {pin}")
        return next((s for s, d, p in self.wires if d == gid and p == pin), None)

    def problems(self) -> list[str]:
        out = []
        if not any(e["type"] != INPUT for e in self.elements.values()):
            out.append("añade al menos una puerta")
        for gid, g in self.elements.items():
            if g["type"] == INPUT:
                continue
            for pin in range(g["n"]):
                if self.source_of(gid, pin) is None:
                    out.append(f"{gid}: pin {pin} sin conectar")
        return out

    def build(self) -> DigitalCircuit:
        problems = self.problems()
        if problems:
            raise _bad("; ".join(problems[:4]))
        c = DigitalCircuit()
        for eid, e in self.elements.items():
            c.add_net(eid, _H if e["type"] == INPUT and e["initial"] == "HIGH" and e["mode"] == "const" else _L)
        for eid, e in self.elements.items():
            if e["type"] == INPUT:
                if e["mode"] == "toggle":
                    c.add_stimulus(ToggleStimulus(f"s_{eid}", eid, _H if e["first"] == "HIGH" else _L,
                                                  _dec(e["start"], "start"), _dec(e["period"], "period"),
                                                  _count(e["count"])))
                elif e["mode"] == "pattern":
                    states = tuple(_H if ch in "Hh1" else _L for ch in e["states"])
                    c.add_stimulus(PatternStimulus(f"s_{eid}", eid, _dec(e["start"], "start"),
                                                   _dec(e["step"], "step"), states))
            else:
                ins = tuple(self.source_of(eid, p) for p in range(e["n"]))
                c.add_component(DigitalComponent(f"c_{eid}", GateKind(e["type"]), ins, eid))
            c.add_probe(DigitalProbe(eid, eid))
        return c

    def to_json(self) -> str:
        return json.dumps({"schema": SCHEMA, "name": self.name, "elements": self.elements,
                           "wires": [list(w) for w in self.wires]}, indent=1, sort_keys=True)

    @classmethod
    def from_json(cls, text: str | bytes) -> "DigitalDesign":
        """Load a strict digital-design/1 document without lossy coercions."""
        try:
            doc = json.loads(text)
        except (ValueError, TypeError, UnicodeDecodeError, RecursionError):
            raise _bad("el archivo no es un JSON válido") from None
        if not isinstance(doc, dict):
            raise _bad("la raíz del documento debe ser un objeto JSON")
        if set(doc) != {"schema", "name", "elements", "wires"}:
            raise _bad("el documento contiene campos ausentes o desconocidos")
        if doc.get("schema") != SCHEMA:
            raise _bad("formato desconocido (se esperaba digital-design/1)")
        name = doc.get("name")
        elements = doc.get("elements")
        wires = doc.get("wires")
        if not isinstance(name, str) or not name.strip() or len(name) > 64:
            raise _bad("name debe ser un texto no vacío de hasta 64 caracteres")
        if not isinstance(elements, dict):
            raise _bad("elements debe ser un objeto JSON")
        if not isinstance(wires, list):
            raise _bad("wires debe ser una lista")
        if len(elements) > MAX_ELEMENTS:
            raise _bad("demasiados elementos")

        d = cls(name)
        for eid, raw in elements.items():
            if not isinstance(eid, str) or not _ID.fullmatch(eid):
                raise _bad(f"id no válido: {eid!r}")
            if not isinstance(raw, dict):
                raise _bad(f"el elemento {eid} debe ser un objeto JSON")
            if "type" not in raw or "x" not in raw or "y" not in raw:
                raise _bad(f"el elemento {eid} necesita type, x e y")
            x, y = _coordinate(raw["x"], f"{eid}.x"), _coordinate(raw["y"], f"{eid}.y")
            kind = raw["type"]
            if kind == INPUT:
                allowed = {"type", "x", "y", "mode", "initial", "first",
                           "start", "period", "count", "step", "states"}
                if set(raw) - allowed:
                    raise _bad(f"campos desconocidos en la entrada {eid}")
                d.elements[eid] = {"type": INPUT, "x": x, "y": y,
                                   **{k: v for k, v in raw.items() if k not in ("type", "x", "y")}}
            elif kind in GATES:
                if set(raw) != {"type", "x", "y", "n"}:
                    raise _bad(f"campos inválidos en la puerta {eid}")
                d.elements[eid] = {"type": kind, "x": x, "y": y, "n": raw["n"]}
                d.set_arity(eid, raw["n"])
            else:
                raise _bad(f"tipo desconocido en {eid}")

        for eid, element in d.elements.items():
            if element["type"] == INPUT:
                for key in ("mode", "initial", "first"):
                    if not isinstance(element.get(key), str):
                        raise _bad(f"{eid}.{key} debe ser texto")
                if element["mode"] == "toggle" and (
                        isinstance(element.get("count"), bool)
                        or not isinstance(element.get("count"), int)):
                    raise _bad(f"{eid}.count debe ser un entero JSON")
                if element["mode"] == "pattern" and not isinstance(element.get("states"), str):
                    raise _bad(f"{eid}.states debe ser texto")
                d.set_stimulus(eid)

        targets = set()
        for index, wire in enumerate(wires):
            if not isinstance(wire, list) or len(wire) != 3:
                raise _bad(f"wire[{index}] debe contener [origen, destino, pin]")
            src, dst, raw_pin = wire
            if not isinstance(src, str) or not isinstance(dst, str):
                raise _bad(f"wire[{index}] requiere ids de texto")
            pin = _pin(raw_pin)
            target = (dst, pin)
            if target in targets:
                raise _bad(f"pin duplicado en wire[{index}]: {dst}[{pin}]")
            targets.add(target)
            d.connect(src, dst, pin)
        return d
