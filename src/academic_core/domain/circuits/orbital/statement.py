# SPDX-License-Identifier: MIT
"""AE transfers: magnitudes con unidad tal como las da un enunciado (NUEVO).

Un enunciado de mecánica orbital escribe sus datos en unidades de uso
común: ``1.3271E11 km^3/s^2``, ``0.387 AU``, ``500 km``, ``70 deg``. Este
módulo los convierte al SI del motor (m, s, rad, m^3/s^2, m/s) **dentro
del motor**, para que quien llama solo transcriba el dato.

Conjunto cerrado de unidades (nada se adivina):

- longitud: ``mm``, ``cm``, ``m``, ``km``, ``AU`` (la UA **no** tiene valor por defecto:
  el enunciado la fija, p. ej. ``1 AU = 149.6E6 km``, y se pasa como
  ``au``);
- parámetro gravitatorio: ``m^3/s^2``, ``km^3/s^2``;
- velocidad: ``m/s``, ``km/s``, ``mm/s``, ``cm/s``;
- ángulo: ``rad``, ``deg``;
- tiempo: ``s``, ``min``, ``h``, ``day`` (86 400 s exactos);
- masa: ``kg``, ``t`` (1000 kg); caudal másico: ``kg/s``;
- fuerza: ``N``, ``kN``, ``MN``; presión: ``Pa``, ``N/m^2``, ``kPa``, ``MPa``, ``bar``, ``atm`` (101 325 Pa);
- área: ``m^2``;
- velocidad angular: ``rad/s``, ``deg/s``, ``deg/day``;
- densidad: ``kg/m^3``, ``g/ml``, ``g/cm^3``;
- constante de gravitación: ``m^3/kg/s^2``, ``km^3/kg/s^2``;
- aceleración: ``m/s^2``, ``km/s^2``;
- época de calendario (``parse_date``): ``2010-01-01``, ``January 1, 2010``, ``1 de enero de 2010``.

Una unidad fuera del conjunto, o de otra magnitud, es un error
``ControlError(INVALID)`` con el mensaje en castellano; nunca se
convierte en silencio.
"""

from __future__ import annotations

import datetime as _dt
import re
from decimal import Decimal, InvalidOperation

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.math import decimal_pi, make_context

KINDS = ("length", "mu", "speed", "angle", "time", "mass", "mass_flow", "force",
         "pressure", "area", "angular_rate", "density", "temperature",
         "gravitational_constant", "acceleration", "specific_angular_momentum")

_FACTORS = {
    "length": {"m": Decimal(1), "km": Decimal(1000), "mm": Decimal("0.001"), "cm": Decimal("0.01"),
               "in": Decimal("0.0254"), "ft": Decimal("0.3048")},
    "mu": {"m^3/s^2": Decimal(1), "km^3/s^2": Decimal(10) ** 9},
    "speed": {"m/s": Decimal(1), "km/s": Decimal(1000), "mm/s": Decimal("0.001"), "cm/s": Decimal("0.01")},
    "time": {"s": Decimal(1), "min": Decimal(60), "h": Decimal(3600), "hr": Decimal(3600),
             "day": Decimal(86400), "days": Decimal(86400)},
    "mass": {"kg": Decimal(1), "t": Decimal(1000)},
    "mass_flow": {"kg/s": Decimal(1)},
    "force": {"N": Decimal(1), "kN": Decimal(1000), "MN": Decimal(10) ** 6},
    "pressure": {"Pa": Decimal(1), "N/m^2": Decimal(1), "kPa": Decimal(1000), "hPa": Decimal(100), "mbar": Decimal(100),
                 "MPa": Decimal(10) ** 6, "bar": Decimal(10) ** 5, "atm": Decimal(101325)},
    "area": {"m^2": Decimal(1)},
    "temperature": {"K": Decimal(1)},
    "density": {"kg/m^3": Decimal(1), "g/ml": Decimal(1000), "g/cm^3": Decimal(1000)},
    "gravitational_constant": {"m^3/kg/s^2": Decimal(1), "km^3/kg/s^2": Decimal(10) ** 9},
    "acceleration": {"m/s^2": Decimal(1), "km/s^2": Decimal(1000)},
    "specific_angular_momentum": {"m^2/s": Decimal(1), "km^2/s": Decimal(10) ** 6},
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


_DEG_MIN = re.compile(r"^\s*([+-]?)(\d+)\s*deg\s+(\d+(?:\.\d+)?)\s*min(?:\s+(\d+(?:\.\d+)?)\s*s)?\s*$")
_RA_HMS = re.compile(r"^\s*(\d+)h\s*(\d+)m\s*(\d+(?:\.\d+)?)s\s*$")
_HMS = re.compile(r"^\s*(\d+)\s*h\s*(\d+)\s*(?:m|min)(?:\s*(\d+(?:\.\d+)?)\s*s)?\s*$")


def parse(text: str, kind: str, *, label: str = "dato",
          au: str | None = None) -> Decimal:
    """Convierte ``"valor unidad"`` al SI del motor según la magnitud ``kind``.

    ``AU`` solo se admite si se pasa ``au`` (la UA que fija el enunciado,
    como longitud con unidad, p. ej. ``"149.6E6 km"``).
    """
    if kind not in KINDS:
        raise ControlError(ControlStatus.INVALID, f"magnitud desconocida: {kind!r}")
    ctx = make_context()
    if kind == "angle" and isinstance(text, str):
        dm = _DEG_MIN.match(text)
        if dm:  # «37 deg 12.8 min» o «49 deg 13 min 42.48 s»: grados, minutos y segundos sexagesimales
            minutes = Decimal(dm.group(3))
            secs = Decimal(dm.group(4)) if dm.group(4) else Decimal(0)
            if minutes >= 60 or secs >= 60 or (dm.group(4) and minutes != minutes.to_integral_value()):
                raise ControlError(ControlStatus.INVALID, f"{label}: minutos o segundos fuera de rango")
            mag = ctx.add(Decimal(dm.group(2)), ctx.divide(ctx.add(minutes, ctx.divide(secs, Decimal(60))),
                                                            Decimal(60)))
            deg = ctx.minus(mag) if dm.group(1) == "-" else mag
            return ctx.divide(ctx.multiply(deg, decimal_pi()), Decimal(180))
        ra = _RA_HMS.match(text)
        if ra:  # «2h44m11.986s»: ascensión recta en horas (1 h = 15°)
            mins, secs = Decimal(ra.group(2)), Decimal(ra.group(3))
            if mins >= 60 or secs >= 60:
                raise ControlError(ControlStatus.INVALID, f"{label}: minutos o segundos ≥ 60")
            hours = ctx.add(Decimal(ra.group(1)), ctx.divide(ctx.add(mins, ctx.divide(secs, Decimal(60))), Decimal(60)))
            return ctx.divide(ctx.multiply(ctx.multiply(hours, Decimal(15)), decimal_pi()), Decimal(180))
    if kind == "time" and isinstance(text, str):
        hms = _HMS.match(text)
        if hms:  # «23h56m4s», «23 h 56 min 4 s» o «23 h 56 min»: horas, minutos y segundos
            mins, secs = Decimal(hms.group(2)), Decimal(hms.group(3) or 0)
            if mins >= 60 or secs >= 60:
                raise ControlError(ControlStatus.INVALID, f"{label}: minutos o segundos ≥ 60")
            return ctx.add(ctx.multiply(Decimal(hms.group(1)), Decimal(3600)),
                           ctx.add(ctx.multiply(mins, Decimal(60)), secs))
    value, unit = _split(text, label)
    if kind == "angle":
        if unit == "rad":
            return value
        if unit in ("deg", "°"):
            return ctx.divide(ctx.multiply(value, decimal_pi()), Decimal(180))
        if unit in ("arcsec", "mas"):
            per = Decimal(648000) if unit == "arcsec" else Decimal(648000000)
            return ctx.divide(ctx.multiply(value, decimal_pi()), per)
        raise ControlError(ControlStatus.INVALID,
                           f"{label}: unidad de ángulo no admitida {unit!r} (rad, deg, arcsec, mas)")
    if kind == "angular_rate":
        rates = {"rad/s": Decimal(1), "deg/s": Decimal(1), "deg/day": Decimal(86400)}
        if unit not in rates:
            raise ControlError(ControlStatus.INVALID,
                               f"{label}: unidad de velocidad angular no admitida {unit!r} "
                               "(rad/s, deg/s, deg/day)")
        if unit == "rad/s":
            return value
        return ctx.divide(ctx.multiply(value, decimal_pi()),
                          ctx.multiply(Decimal(180), rates[unit]))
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


_MONTHS = {name: i + 1 for i, name in enumerate((
    "january", "february", "march", "april", "may", "june", "july", "august",
    "september", "october", "november", "december"))}
_MONTHS.update({name: i + 1 for i, name in enumerate((
    "enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
    "septiembre", "octubre", "noviembre", "diciembre"))})
_MONTHS.update({name: i + 1 for i, name in enumerate((
    "jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"))})
_MONTHS["sept"] = 9
_ISO_DATE = re.compile(r"^\s*(\d{4})-(\d{2})-(\d{2})(?:[T ](\d{2}):(\d{2})(?::(\d{2}))?)?\s*$")
_TIME_SUFFIX = r"(?:,?\s+(?:(\d{1,2})h|(\d{1,2}):(\d{2})))?"
_EN_DATE = re.compile(r"^\s*([A-Za-z]+)\.?\s+(\d{1,2}),?\s+(\d{4})" + _TIME_SUFFIX + r"\s*$")
_DMY_DATE = re.compile(r"^\s*(\d{1,2})\s+(?:de\s+)?([A-Za-z]+)\.?\s+(?:de\s+)?(\d{4})" + _TIME_SUFFIX + r"\s*$")


def _clock(match, first: int) -> tuple[int, int, int]:
    """Hora opcional de la fecha: «12h» o «12:30»."""
    if match.group(first):
        return int(match.group(first)), 0, 0
    if match.group(first + 1):
        return int(match.group(first + 1)), int(match.group(first + 2)), 0
    return 0, 0, 0


def parse_date(text: str, *, label: str = "fecha") -> _dt.datetime:
    """Época de calendario tal como la escribe el enunciado → ``datetime`` (UT, sin huso).

    Formatos admitidos (conjunto cerrado): ``2010-01-01``, ``2010-01-01 12:30``,
    ``2010-01-01T12:30:00``, ``January 1, 2010``, ``Dec 16, 2001``,
    ``1 January 2010`` y ``1 de enero de 2010``; las tres últimas formas
    admiten hora final ``, 12h`` o ``, 12:30``. Meses en inglés (nombre o
    abreviatura) o castellano; nada más se adivina.
    """
    if not isinstance(text, str):
        raise ControlError(ControlStatus.INVALID, f"{label}: se esperaba texto")
    parts = None
    iso = _ISO_DATE.match(text)
    if iso:
        y, mo, d = int(iso.group(1)), int(iso.group(2)), int(iso.group(3))
        h = int(iso.group(4)) if iso.group(4) else 0
        mi = int(iso.group(5)) if iso.group(5) else 0
        s = int(iso.group(6)) if iso.group(6) else 0
        parts = (y, mo, d, h, mi, s)
    else:
        en = _EN_DATE.match(text)
        dmy = _DMY_DATE.match(text)
        if en and en.group(1).lower() in _MONTHS:
            parts = (int(en.group(3)), _MONTHS[en.group(1).lower()], int(en.group(2))) + _clock(en, 4)
        elif dmy and dmy.group(2).lower() in _MONTHS:
            parts = (int(dmy.group(3)), _MONTHS[dmy.group(2).lower()], int(dmy.group(1))) + _clock(dmy, 4)
    if parts is None:
        raise ControlError(ControlStatus.INVALID,
                           f"{label}: formato de fecha no admitido {text!r} "
                           "(2010-01-01, January 1, 2010, 1 de enero de 2010)")
    try:
        out = _dt.datetime(*parts)
    except ValueError as exc:
        raise ControlError(ControlStatus.INVALID, f"{label}: fecha inexistente {text!r}") from exc
    if out.year < 1583:
        raise ControlError(ControlStatus.UNSUPPORTED, f"{label}: solo calendario gregoriano (año >= 1583)")
    return out
