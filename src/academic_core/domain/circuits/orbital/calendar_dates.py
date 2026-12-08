# SPDX-License-Identifier: MIT
"""AE calendario: fecha de una época más un intervalo (``ae-calendar/1``).

Un enunciado da una época de calendario («January 1, 2010») y el motor
calcula instantes relativos a ella (segundos desde ``t0``). Este módulo
convierte ``t0 + Δt`` en fecha y hora de calendario.

- Calendario gregoriano proléptico, escala de tiempo única (UT): sin
  segundos intercalares ni husos horarios. Años 1583-9999.
- Camino principal: ``datetime`` + ``timedelta`` de la biblioteca estándar
  (aritmética entera de días y microsegundos; Δt se redondea al
  microsegundo, mitad al par).
- Segundo camino (``checks``): fecha juliana de Meeus (cap. 7) de la
  época, más Δt/86 400, y vuelta a calendario por el algoritmo inverso de
  Meeus (cap. 7). Ambos deben dar el mismo instante (tolerancia 1 ms,
  muy por encima del redondeo al microsegundo y muy por debajo de un día).
"""

from __future__ import annotations

import datetime as _dt
from dataclasses import dataclass
from decimal import ROUND_FLOOR, ROUND_HALF_EVEN, Decimal

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.math import make_context
from academic_core.domain.circuits.orbital.orbit_state import julian_date
from academic_core.domain.circuits.orbital.transfers import compare_abs

CALENDAR_VERSION = "ae-calendar/1"

_DAY = Decimal(86400)
_MS_TOL = Decimal("0.001")  # s


def calendar_from_julian_date(jd: Decimal) -> tuple[int, int, int, Decimal]:
    """Inverso de Meeus (cap. 7): fecha juliana → (año, mes, día, segundos del día).

    Solo calendario gregoriano (JD >= 2299160.5, 15-10-1582).
    """
    if not isinstance(jd, Decimal) or not jd.is_finite():
        raise ControlError(ControlStatus.INVALID, "fecha juliana no finita")
    ctx = make_context()
    if jd < Decimal("2299160.5"):
        raise ControlError(ControlStatus.UNSUPPORTED, "solo calendario gregoriano (desde 15-10-1582)")
    shifted = ctx.add(jd, Decimal("0.5"))
    z = int(shifted.to_integral_value(rounding=ROUND_FLOOR))
    f = ctx.subtract(shifted, Decimal(z))
    alpha = int(((Decimal(z) - Decimal("1867216.25")) / Decimal("36524.25"))
                .to_integral_value(rounding=ROUND_FLOOR))
    a = z + 1 + alpha - alpha // 4
    b = a + 1524
    c = int(((Decimal(b) - Decimal("122.1")) / Decimal("365.25")).to_integral_value(rounding=ROUND_FLOOR))
    d = int((Decimal("365.25") * c).to_integral_value(rounding=ROUND_FLOOR))
    e = int((Decimal(b - d) / Decimal("30.6001")).to_integral_value(rounding=ROUND_FLOOR))
    day = b - d - int((Decimal("30.6001") * e).to_integral_value(rounding=ROUND_FLOOR))
    month = e - 1 if e < 14 else e - 13
    year = c - 4716 if month > 2 else c - 4715
    return year, month, day, ctx.multiply(f, _DAY)


@dataclass(frozen=True)
class CalendarInstant:
    epoch: _dt.datetime
    offset_s: Decimal
    instant: _dt.datetime
    checks: tuple
    hypotheses: tuple = (
        "calendario gregoriano proléptico y escala de tiempo única (UT): sin segundos intercalares ni husos",
        "Δt redondeado al microsegundo",
    )

    @property
    def verified(self) -> bool:
        return all(c.passed for c in self.checks)

    @property
    def date(self) -> _dt.date:
        return self.instant.date()

    @property
    def iso(self) -> str:
        return self.instant.isoformat(sep=" ", timespec="seconds")


def epoch_plus_seconds(epoch: _dt.datetime, offset_s: Decimal) -> CalendarInstant:
    """Instante ``epoch + offset_s`` en calendario, comprobado por la fecha juliana."""
    if not isinstance(epoch, _dt.datetime) or epoch.tzinfo is not None:
        raise ControlError(ControlStatus.INVALID, "la época debe ser una fecha y hora sin huso (UT)")
    if not isinstance(offset_s, Decimal) or not offset_s.is_finite():
        raise ControlError(ControlStatus.INVALID, "intervalo no finito")
    if epoch.year < 1583:
        raise ControlError(ControlStatus.UNSUPPORTED, "solo calendario gregoriano (año >= 1583)")
    micro = int(offset_s.scaleb(6).to_integral_value(rounding=ROUND_HALF_EVEN))
    try:
        instant = epoch + _dt.timedelta(microseconds=micro)
    except OverflowError as exc:
        raise ControlError(ControlStatus.UNSUPPORTED, "la fecha resultante sale del rango 1583-9999") from exc
    if instant.year < 1583:
        raise ControlError(ControlStatus.UNSUPPORTED, "la fecha resultante es anterior al calendario gregoriano")
    ctx = make_context()
    sec0 = ctx.add(Decimal(epoch.second), Decimal(epoch.microsecond).scaleb(-6))
    jd = ctx.add(julian_date(epoch.year, epoch.month, epoch.day, epoch.hour, epoch.minute, sec0),
                 ctx.divide(offset_s, _DAY))
    y, m, d, sod = calendar_from_julian_date(jd)
    midnight = _dt.datetime(instant.year, instant.month, instant.day)
    # Diferencia (s) entre el instante de datetime y el de Meeus.
    day_gap = (_dt.date(y, m, d) - midnight.date()).days
    path_b = ctx.add(ctx.multiply(Decimal(day_gap), _DAY), sod)
    path_a = ctx.add(Decimal(instant.hour * 3600 + instant.minute * 60 + instant.second),
                     Decimal(instant.microsecond).scaleb(-6))
    checks = (compare_abs("datetime ≡ fecha juliana de Meeus (ida y vuelta)", path_a, path_b, _MS_TOL),)
    return CalendarInstant(epoch, offset_s, instant, checks)
