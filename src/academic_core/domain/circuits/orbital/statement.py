# SPDX-License-Identifier: MIT
"""AE transfers: magnitudes con unidad tal como las da un enunciado (NUEVO).

Un enunciado de mecánica orbital escribe sus datos en unidades de uso
común: ``1.3271E11 km^3/s^2``, ``0.387 AU``, ``500 km``, ``70 deg``. Este
módulo los convierte al SI del motor (m, s, rad, m^3/s^2, m/s) **dentro
del motor**, para que quien llama solo transcriba el dato.

Conjunto cerrado de unidades (nada se adivina):

- longitud: ``m``, ``km``, ``AU`` (la UA **no** tiene valor por defecto:
  el enunciado la fija, p. ej. ``1 AU = 149.6E6 km``, y se pasa como
  ``au``);
- parámetro gravitatorio: ``m^3/s^2``, ``km^3/s^2``;
- velocidad: ``m/s``, ``km/s``;
- ángulo: ``rad``, ``deg``;
- tiempo: ``s``, ``day`` (86 400 s exactos).

Una unidad fuera del conjunto, o de otra magnitud, es un error
``ControlError(INVALID)`` con el mensaje en castellano; nunca se
convierte en silencio.
"""

from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.math import decimal_pi, make_context

KINDS = ("length", "mu", "speed", "angle", "time")

_FACTORS = {
    "length": {"m": Decimal(1), "km": Decimal(1000)},
    "mu": {"m^3/s^2": Decimal(1), "km^3/s^2": Decimal(10) ** 9},
    "speed": {"m/s": Decimal(1), "km/s": Decimal(1000)},
    "time": {"s": Decimal(1), "day": Decimal(86400), "days": Decimal(86400)},
}

_QTY = re.compile(r"^\s*([+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)\s*(\S+)\s*$")


def _split(text: object, label: str) -> tuple:
    if not isinstance(text, str):
        raise ControlError(ControlStatus.INVALID,
                           f"{label}: se esperaba un texto «valor unidad»")
    m = _QTY.match(text)
    if not m:
        raise ControlError(ControlStatus.INVALID,
                           f"{label}: no se entiende {text!r} (formato «valor unidad»)")
    try:
        value = Decimal(m.group(1))
    except InvalidOperation:
        raise ControlError(ControlStatus.INVALID, f"{label}: número no válido")
    if not value.is_finite():
        raise ControlError(ControlStatus.INVALID, f"{label}: el valor debe ser finito")
    return value, m.group(2)


def parse(text: str, kind: str, *, label: str = "dato",
          au: str | None = None) -> Decimal:
    """Convierte ``"valor unidad"`` al SI del motor según la magnitud ``kind``.

    ``AU`` solo se admite si se pasa ``au`` (la UA que fija el enunciado,
    como longitud con unidad, p. ej. ``"149.6E6 km"``).
    """
    if kind not in KINDS:
        raise ControlError(ControlStatus.INVALID, f"magnitud desconocida: {kind!r}")
    value, unit = _split(text, label)
    ctx = make_context()
    if kind == "angle":
        if unit == "rad":
            return value
        if unit in ("deg", "°"):
            return ctx.divide(ctx.multiply(value, decimal_pi()), Decimal(180))
        raise ControlError(ControlStatus.INVALID,
                           f"{label}: unidad de ángulo no admitida {unit!r} (rad, deg)")
    if kind == "length" and unit == "AU":
        if au is None:
            raise ControlError(ControlStatus.INVALID,
                               f"{label}: dato en AU pero el enunciado no fija el valor de la UA")
        au_m = parse(au, "length", label="1 AU")
        if au_m <= 0:
            raise ControlError(ControlStatus.INVALID, "1 AU debe ser > 0")
        return ctx.multiply(value, au_m)
    table = _FACTORS[kind]
    if unit not in table:
        raise ControlError(ControlStatus.INVALID,
                           f"{label}: unidad no admitida {unit!r} para {kind} "
                           f"({', '.join(sorted(table))})")
    return ctx.multiply(value, table[unit])


def parse_positive(text: str, kind: str, *, label: str = "dato",
                   au: str | None = None) -> Decimal:
    """Como :func:`parse`, pero exige un valor > 0."""
    out = parse(text, kind, label=label, au=au)
    if out <= 0:
        raise ControlError(ControlStatus.INVALID, f"{label} debe ser > 0")
    return out


def parse_nonnegative(text: str, kind: str, *, label: str = "dato",
                      au: str | None = None) -> Decimal:
    """Como :func:`parse`, pero exige un valor >= 0."""
    out = parse(text, kind, label=label, au=au)
    if out < 0:
        raise ControlError(ControlStatus.INVALID, f"{label} debe ser >= 0")
    return out
