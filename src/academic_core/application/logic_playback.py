# SPDX-License-Identifier: MIT
"""Las ondas de un cronograma, paso a paso sobre el logigrama; y las de una captura, comparadas con lo que hace el dibujo (UI-11).

Cada paso son unas entradas ya asentadas: aquí no hay retardos. Los biestables empiezan en su valor inicial."""

from __future__ import annotations

from dataclasses import dataclass, field

from academic_core.application import logic_drawing as D
from academic_core.application import logic_waves as W
from academic_core.application.digital_design import FLIPFLOPS, INPUT, OUTPUT, DigitalDesign
from academic_core.errors import ValidationError

MAX_STEPS, MAX_ROWS = 256, 24


@dataclass(frozen=True)
class Play:
    steps: tuple[dict[str, int], ...]                       # elemento → lo que se le da, en cada paso
    when: tuple[str, ...]                                   # cómo se llama cada paso
    values: tuple[dict[str, str], ...]                      # lo que vale cada cable al asentarse
    rows: tuple[tuple[str, str, str], ...]                  # nombre, elemento de un bit, «input» o «made»
    measured: dict[str, str] = field(default_factory=dict)  # nombre → lo que trae la captura al final de cada paso
    left: tuple[str, ...] = ()                              # columnas de la captura que no son de este dibujo

    def line(self, eid: str) -> str:
        return "".join(v if (v := str(x.get(eid, "X"))) in ("0", "1", "Z") else "X" for x in self.values)

    def wrong(self, name: str) -> list[int]:
        """Los pasos en los que la captura no da lo que el dibujo."""
        return [k for k, (a, b) in enumerate(self._pairs(name)) if a in "01" and b in "01" and a != b]

    def unsure(self, name: str) -> list[int]:
        """Los pasos que no se pueden comparar porque uno de los dos no se sabe."""
        return [k for k, (a, b) in enumerate(self._pairs(name)) if a not in "01" or b not in "01"]

    def _pairs(self, name: str) -> list[tuple[str, str]]:
        eid = next(e for n, e, _k in self.rows if n == name)
        return list(zip(self.line(eid), self.measured[name], strict=True))


def _known(design: DigitalDesign) -> tuple[dict[str, str], list[tuple[str, str, str]]]:
    """Las entradas por el nombre que llevan en el texto, y las filas que se enseñan."""
    _text, names = D.written(design)
    els, into, _origin = D._simple(design)
    inputs = {names[k]: k for k, e in els.items() if e["type"] == INPUT}
    outs = [(names.get(k) or k.replace("_", ""), k, "made") for k, e in els.items() if e["type"] == OUTPUT]
    shown = {into[k][0] for _n, k, _kind in outs}
    flips = [(names[k], k, "made") for k, e in els.items() if e["type"] in FLIPFLOPS and k not in shown]
    return inputs, [*((n, k, "input") for n, k in inputs.items()), *flips, *outs]


def _values(design: DigitalDesign, inputs: dict[str, str], bits: dict[str, str], n: int) -> tuple[dict[str, int], ...]:
    """De un bit por nombre a un número por elemento: en el dibujo una entrada puede ser un bus."""
    origin = design.plano().origen
    out = []
    for k in range(n):
        row: dict[str, int] = {}
        for name, eid in inputs.items():
            home = origin.get(eid, eid)
            at = 0 if home == eid else int(eid.rsplit("_", 1)[1])
            row[home] = row.get(home, 0) | int(bits[name][k]) << at
        out.append(row)
    return tuple(out)


def _played(design: DigitalDesign, inputs, rows, bits: dict[str, str], when: tuple[str, ...], measured=None, left=()) -> Play:
    if len(rows) > MAX_ROWS:
        raise ValidationError(f"Hay demasiadas señales para seguirlas: caben {MAX_ROWS}.")
    steps = _values(design, inputs, bits, len(when))
    return Play(steps, when, tuple(design.recorrer_secuencial(steps)), tuple(rows), measured or {}, tuple(left))


def drawn(design: DigitalDesign, bits: dict[str, str]) -> Play:
    """Las entradas dibujadas por tramos."""
    inputs, rows = _known(design)
    if set(inputs) != set(bits):
        raise ValidationError("Las entradas del cronograma no son las del dibujo.")
    n = len(next(iter(bits.values()), ""))
    if not 1 <= n <= MAX_STEPS or any(len(v) != n or set(v) - {"0", "1"} for v in bits.values()):
        raise ValidationError(f"Hacen falta de 1 a {MAX_STEPS} tramos en cada entrada.")
    return _played(design, inputs, rows, bits, tuple(f"Tramo {k + 1}" for k in range(n)))


def captured(design: DigitalDesign, found: W.Found) -> Play:
    """Una captura: un paso cada vez que cambia una entrada del dibujo. Las columnas que se llaman como una salida se comparan."""
    inputs, rows = _known(design)
    lost = [x for x in inputs if x not in found.tracks]
    if lost:
        raise ValidationError(f"A la captura le falta{'n' if len(lost) > 1 else ''} {', '.join(lost)}. Las columnas tienen que llamarse como las entradas del dibujo: {', '.join(inputs)}.")
    if not inputs:
        raise ValidationError("El dibujo no tiene entradas.")
    when = sorted({r[0] for x in inputs for r in found.tracks[x].runs})
    if len(when) > MAX_STEPS:
        raise ValidationError(f"Las entradas cambian {len(when)} veces: caben {MAX_STEPS}. Recorta la captura.")
    bits = {x: "".join(found.tracks[x].at(t) for t in when) for x in inputs}
    if loose := [x for x, v in bits.items() if set(v) - {"0", "1"}]:
        raise ValidationError(f"En la captura hay momentos en que {loose[0]} no vale ni 0 ni 1.")
    ends = [*when[1:], found.end]
    made = [n for n, _e, kind in rows if kind == "made"]
    measured = {n: "".join(found.tracks[n].before(t) for t in ends) for n in made if n in found.tracks}
    return _played(design, inputs, rows, bits, tuple(W.say_time(t) for t in when), measured, [x for x in found.tracks if x not in inputs and x not in measured])


def same_circuit(design: DigitalDesign, text: str) -> bool:
    """Si el dibujo es ese circuito, puerta a puerta y con los mismos nombres."""
    try:
        mine = D.to_text(design)
        return mine == text or mine == D.to_text(D.from_text(text))
    except ValidationError:
        return False


__all__ = ["MAX_STEPS", "Play", "captured", "drawn", "same_circuit"]
