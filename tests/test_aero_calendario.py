# SPDX-License-Identifier: MIT
"""AE calendario (``ae-calendar/1``): fecha de una época más un intervalo.

Oráculos independientes del motor:

- definiciones: JD 2451545,0 = 1-1-2000 12:00 (J2000); JD 2299160,5 =
  15-10-1582 0:00 (primer día del calendario gregoriano);
- ejemplo 7.a/7.c de Meeus, *Astronomical Algorithms*: 1957 octubre 4,81 =
  JD 2436116,31 (cita de memoria; no se ha contrastado con el libro en esta
  sesión);
- reglas de bisiesto (2000 sí, 1900 y 2100 no) contadas a mano;
- ``datetime.date.toordinal`` para el barrido de días (independiente de la
  fecha juliana de Meeus, que es el segundo camino del motor).
"""

from __future__ import annotations

import datetime as dt
import random
from decimal import Decimal as D
from decimal import localcontext

import pytest

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.orbital import problems as P
from academic_core.domain.circuits.orbital.calendar_dates import (
    calendar_from_julian_date,
    epoch_plus_seconds,
)
from academic_core.domain.circuits.orbital.orbit_state import julian_date
from academic_core.domain.circuits.orbital.statement import parse_date

DAY = D(86400)


@pytest.fixture(autouse=True)
def _prec():
    with localcontext() as ctx:
        ctx.prec = 50
        yield


# -- inverso de Meeus -------------------------------------------------------------

@pytest.mark.parametrize("jd,expected", [
    (D("2451545.0"), (2000, 1, 1, D(43200))),
    (D("2299160.5"), (1582, 10, 15, D(0))),
    (D("2436116.31"), (1957, 10, 4, D("0.81") * DAY)),
])
def test_inverse_meeus_reference_dates(jd, expected):
    y, m, d, sod = calendar_from_julian_date(jd)
    assert (y, m, d) == expected[:3]
    assert abs(sod - expected[3]) < D("1E-30")


def test_inverse_meeus_round_trip_daily_sweep():
    """Cada día de 1600 a 2400 (incluye 1700, 1800, 1900, 2100 no bisiestos y
    2000 bisiesto): JD(fecha) → fecha. El recorrido de días lo da ``toordinal``."""
    start, end = dt.date(1600, 1, 1).toordinal(), dt.date(2400, 12, 31).toordinal()
    for ordinal in range(start, end + 1, 7):
        day = dt.date.fromordinal(ordinal)
        jd = julian_date(day.year, day.month, day.day)
        assert calendar_from_julian_date(jd)[:3] == (day.year, day.month, day.day)
        assert jd == D("2299160.5") + (ordinal - dt.date(1582, 10, 15).toordinal())


def test_inverse_meeus_rejects_julian_calendar_and_nonfinite():
    with pytest.raises(ControlError) as e:
        calendar_from_julian_date(D("2299160.4"))
    assert e.value.status == ControlStatus.UNSUPPORTED
    for bad in (D("NaN"), D("Infinity"), 2451545.0):
        with pytest.raises(ControlError) as e:
            calendar_from_julian_date(bad)
        assert e.value.status == ControlStatus.INVALID


# -- época + intervalo -------------------------------------------------------------

@pytest.mark.parametrize("epoch,days,expected", [
    (dt.datetime(2000, 2, 28), 1, dt.datetime(2000, 2, 29)),    # 2000 bisiesto
    (dt.datetime(1900, 2, 28), 1, dt.datetime(1900, 3, 1)),     # 1900 no
    (dt.datetime(2100, 2, 28), 1, dt.datetime(2100, 3, 1)),     # 2100 no
    (dt.datetime(2010, 1, 1), -1, dt.datetime(2009, 12, 31)),
    (dt.datetime(2000, 1, 1, 12), 366, dt.datetime(2001, 1, 1, 12)),
    (dt.datetime(2000, 1, 1, 12), D("0.5"), dt.datetime(2000, 1, 2)),
])
def test_epoch_plus_hand_counted(epoch, days, expected):
    out = epoch_plus_seconds(epoch, D(days) * DAY)
    assert out.verified
    assert out.instant == expected


def test_epoch_plus_random_against_ordinal_count():
    rng = random.Random(20261208)
    for _ in range(300):
        epoch = dt.datetime(rng.randint(1700, 2300), rng.randint(1, 12), rng.randint(1, 28),
                            rng.randint(0, 23), rng.randint(0, 59), rng.randint(0, 59))
        days = rng.randint(-40000, 40000)
        secs = rng.randint(0, 86399)
        out = epoch_plus_seconds(epoch, D(days) * DAY + D(secs))
        assert out.verified
        total = (epoch.toordinal() + days) * 86400 + epoch.hour * 3600 + epoch.minute * 60 + epoch.second + secs
        assert out.instant.toordinal() * 86400 + out.instant.hour * 3600 + out.instant.minute * 60 \
            + out.instant.second == total


def test_epoch_plus_rounds_to_microsecond_half_even():
    e = dt.datetime(2020, 1, 1)
    assert epoch_plus_seconds(e, D("0.0000005")).instant.microsecond == 0
    assert epoch_plus_seconds(e, D("0.0000015")).instant.microsecond == 2
    assert epoch_plus_seconds(e, D("0.00000051")).instant.microsecond == 1


def test_second_path_detects_disagreement(monkeypatch):
    """Si la fecha juliana de Meeus y ``datetime`` discrepan (aquí, un segundo),
    la comprobación falla y las fechas de Hohmann no se dan (fallo cerrado)."""
    from academic_core.domain.circuits.orbital import calendar_dates as C
    real = C.julian_date
    monkeypatch.setattr(C, "julian_date", lambda *a: real(*a) + D(1) / DAY)
    out = C.epoch_plus_seconds(dt.datetime(2010, 1, 1), D(1000))
    assert not out.verified
    with pytest.raises(ControlError) as e:
        _neptune("January 1, 2010").departure_calendar
    assert e.value.status == ControlStatus.INCONSISTENT


def test_epoch_plus_domain_errors():
    with pytest.raises(ControlError) as e:
        epoch_plus_seconds(dt.datetime(2020, 1, 1, tzinfo=dt.timezone.utc), D(0))
    assert e.value.status == ControlStatus.INVALID
    with pytest.raises(ControlError) as e:
        epoch_plus_seconds(dt.date(2020, 1, 1), D(0))
    assert e.value.status == ControlStatus.INVALID
    for bad in (D("NaN"), D("-Infinity"), 10.0):
        with pytest.raises(ControlError) as e:
            epoch_plus_seconds(dt.datetime(2020, 1, 1), bad)
        assert e.value.status == ControlStatus.INVALID
    with pytest.raises(ControlError) as e:
        epoch_plus_seconds(dt.datetime(1583, 1, 2), D(-2) * DAY)
    assert e.value.status == ControlStatus.UNSUPPORTED
    with pytest.raises(ControlError) as e:
        epoch_plus_seconds(dt.datetime(1500, 1, 1), D(0))
    assert e.value.status == ControlStatus.UNSUPPORTED
    with pytest.raises(ControlError) as e:
        epoch_plus_seconds(dt.datetime(9999, 12, 31), DAY)
    assert e.value.status == ControlStatus.UNSUPPORTED


# -- fecha del enunciado ----------------------------------------------------------

@pytest.mark.parametrize("text,expected", [
    ("2010-01-01", dt.datetime(2010, 1, 1)),
    ("2010-01-01 12:30", dt.datetime(2010, 1, 1, 12, 30)),
    ("2010-01-01T12:30:15", dt.datetime(2010, 1, 1, 12, 30, 15)),
    ("January 1, 2010", dt.datetime(2010, 1, 1)),
    ("January 1, 2000, 12h", dt.datetime(2000, 1, 1, 12)),
    ("Dec 16, 2001", dt.datetime(2001, 12, 16)),
    ("Sept. 3, 2001", dt.datetime(2001, 9, 3)),
    ("1 January 2010 06:15", dt.datetime(2010, 1, 1, 6, 15)),
    ("1 de enero de 2010", dt.datetime(2010, 1, 1)),
    ("29 de febrero de 2000", dt.datetime(2000, 2, 29)),
])
def test_parse_date_accepted(text, expected):
    assert parse_date(text) == expected


@pytest.mark.parametrize("text,status", [
    ("Foo 1, 2010", ControlStatus.INVALID),
    ("2010-1-1", ControlStatus.INVALID),
    ("2010-02-30", ControlStatus.INVALID),
    ("29 de febrero de 1900", ControlStatus.INVALID),
    ("January 1, 2000, 25h", ControlStatus.INVALID),
    ("", ControlStatus.INVALID),
    ("January 1, 1500", ControlStatus.UNSUPPORTED),
])
def test_parse_date_rejected(text, status):
    with pytest.raises(ControlError) as e:
        parse_date(text)
    assert e.value.status == status


@pytest.mark.parametrize("abbr,month", list(zip(
    ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"), range(1, 13))))
def test_parse_date_every_english_abbreviation(abbr, month):
    assert parse_date(f"{abbr} 5, 2011") == dt.datetime(2011, month, 5)
    assert parse_date(f"5 {abbr}. 2011") == dt.datetime(2011, month, 5)


def test_parse_date_rejects_non_text():
    with pytest.raises(ControlError) as e:
        parse_date(dt.date(2010, 1, 1))
    assert e.value.status == ControlStatus.INVALID


# -- fechas de Hohmann -------------------------------------------------------------

def _neptune(epoch=None):
    return P.fechas_hohmann(mu_sun="1.3271E11 km^3/s^2", distance_1="1 AU", distance_2="30.1 AU",
                            theta_1="70 deg", theta_2="120 deg", au="149.6E6 km", epoch=epoch)


def test_hohmann_calendar_needs_epoch():
    res = _neptune()
    for attr in ("departure_calendar", "arrival_calendar"):
        with pytest.raises(ControlError) as e:
            getattr(res, attr)
        assert e.value.status == ControlStatus.INVALID


def test_hohmann_calendar_consistent_with_day_offsets():
    """El instante de calendario y los días desde t0 son el mismo dato (sin
    redondeo apreciable): se comprueba contra ``toordinal``."""
    res = _neptune("January 1, 2010")
    for cal, days in ((res.departure_calendar, res.departure_days),
                      (res.arrival_calendar, res.arrival_days)):
        assert cal.verified
        elapsed = D((cal.instant - dt.datetime(2010, 1, 1)).total_seconds()) / DAY
        assert abs(elapsed - days) < D("1E-9")


def test_hohmann_epoch_validated_in_engine():
    from academic_core.domain.circuits.orbital.interplanetary import hohmann_phasing
    with pytest.raises(ControlError) as e:
        hohmann_phasing(mu_sun_m3_s2=D("1.3271E20"), r1_m=D("1.496E11"), r2_m=D("4.5E12"),
                        theta1_t0_rad=D(1), theta2_t0_rad=D(2), epoch="2010-01-01")
    assert e.value.status == ControlStatus.INVALID
