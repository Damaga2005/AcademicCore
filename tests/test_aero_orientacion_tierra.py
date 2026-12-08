# SPDX-License-Identifier: MIT
"""AE orientación de la Tierra IAU 1976/1980/1982/1994: tests de dominio.

Oráculos independientes del módulo: la tabla de Meeus (22.A) transcrita aparte en
``astrometry`` (cada uno de sus 63 términos debe estar, idéntico, entre los 106 de IAU 1980),
la precesión de ``astrometry.precess_equatorial`` aplicada a estrellas, la fecha juliana de
Meeus (``orbit_state.julian_date``), propiedades de las matrices de rotación, fronteras de la
tabla de segundos intercalares, dominio y fallo cerrado. La validación oficial está en
``test_aero_validacion_oficial_sofa.py``.
"""

from __future__ import annotations

import dataclasses
import decimal
import math
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.orbital import astrometry as AM
from academic_core.domain.circuits.orbital import earth_attitude as EA
from academic_core.domain.circuits.orbital import orbit_state as OS
from academic_core.domain.circuits.orbital import problems as P


@pytest.fixture(autouse=True)
def _fifty_digits():
    with decimal.localcontext() as ctx:
        ctx.prec = 50
        yield


def _status(exc):
    return exc.value.status


def _meeus_key(row):
    d, m, mp, f, om = row[:5]  # Meeus ordena (D, M, M', F, Ω); IAU 1980 (l, l', F, D, Ω)
    return (mp, m, f, d, om)


def test_nutation_table_contains_meeus_terms_identically():
    full = {tuple(r[:5]): tuple(D(x) for x in r[5:]) for r in EA._NUT80}
    assert len(EA._NUT80) == 106 and len(full) == 106
    for row in AM._NUTATION_1980:
        key = _meeus_key(row)
        assert key in full, row
        for iau, meeus in zip(full[key], (D(str(x)) for x in row[5:9])):
            # Meeus deja fuera los coeficientes por debajo de 0,0003″ (3 en 0,1 mas).
            assert iau == meeus or (meeus == 0 and iau.copy_abs() < 3), (row, full[key])


def test_omitted_terms_are_small():
    meeus = {_meeus_key(r) for r in AM._NUTATION_1980}
    small = [r for r in EA._NUT80 if tuple(r[:5]) not in meeus]
    assert len(small) == 106 - len(AM._NUTATION_1980)
    assert all(abs(D(r[5])) <= 3 and abs(D(r[7])) <= 3 for r in small)


@pytest.mark.parametrize("jd", ["2451545.0", "2454196.0", "2460000.5", "2440000.5", "2470000.5"])
def test_nutation_close_to_meeus_series(jd):
    dpsi, deps = EA.nutation_iau1980(D(jd))
    nm = AM.nutation(D(jd))
    as_ = 206264.80624709636
    assert abs(float(dpsi) * as_ - float(nm.nutation_longitude_arcsec)) < 0.01
    assert abs(float(deps) * as_ - float(nm.nutation_obliquity_arcsec)) < 0.01


@pytest.mark.parametrize("ra,dec,jd", [(0, 0, "2454196.0"), (41.0542, 49.2283, "2462088.69"),
                                       (283.0, -67.5, "2440000.5")])
def test_precession_matrix_matches_astrometry(ra, dec, jd):
    m = EA.precession_matrix_iau1976(D(jd))
    a, d = math.radians(ra), math.radians(dec)
    v = (D(math.cos(d) * math.cos(a)), D(math.cos(d) * math.sin(a)), D(math.sin(d)))
    w = [sum(m[i][k] * v[k] for k in range(3)) for i in range(3)]
    pre = AM.precess_equatorial(D(str(ra)), D(str(dec)), D("2451545.0"), D(jd))
    a2 = math.radians(float(pre.right_ascension_deg))
    d2 = math.radians(float(pre.declination_deg))
    ref = (math.cos(d2) * math.cos(a2), math.cos(d2) * math.sin(a2), math.sin(d2))
    assert max(abs(float(x) - y) for x, y in zip(w, ref)) < 1e-12


def test_precession_identity_at_j2000():
    m = EA.precession_matrix_iau1976(D("2451545.0"))
    assert all(abs(m[i][j] - (1 if i == j else 0)) < D("1E-45") for i in range(3) for j in range(3))


@pytest.mark.parametrize("y,mo,d,sod", [(2007, 4, 5, D(43200)), (2000, 1, 1, D(43200)),
                                        (1972, 1, 1, D(0)), (2028, 12, 31, D("86399.5"))])
def test_julian_date_matches_meeus(y, mo, d, sod):
    h = int(sod // 3600)
    mi = int((sod % 3600) // 60)
    s = sod - 3600 * h - 60 * mi
    assert EA._jd(y, mo, d, sod) == OS.julian_date(y, mo, d, h, mi, s)


@pytest.mark.parametrize("y,m,expected", [(1972, 1, 10), (1972, 6, 10), (1972, 7, 11), (2005, 12, 32),
                                          (2006, 1, 33), (2016, 12, 36), (2017, 1, 37), (2028, 12, 37)])
def test_leap_second_table_boundaries(y, m, expected):
    assert EA.tai_minus_utc(y, m) == expected


@pytest.mark.parametrize("y,m", [(1971, 12), (2029, 1)])
def test_leap_second_table_out_of_range(y, m):
    with pytest.raises(ControlError) as exc:
        EA.tai_minus_utc(y, m)
    assert _status(exc) == ControlStatus.UNSUPPORTED


def test_gmst_increases_by_sidereal_rate():
    g0 = EA.gmst_iau1982(D("2454196.0"))
    g1 = EA.gmst_iau1982(D("2454196.0") + D("0.01"))
    rate = (g1 - g0) / D("864")  # rad/s
    assert abs(float(rate) - 7.292115855e-5) < 1e-12


def test_gast_minus_gmst_is_equation_of_equinoxes_and_small():
    r = EA.earth_attitude_iau1980(2010, 6, 1, 0, 0, D(0), D("0.1"), D(0), D(0))
    ee_as = float((r.gast_rad - r.gmst_rad) * 648000 / D(math.pi))
    assert abs(ee_as) < 19  # |EE| = |Δψ cos ε| + 0,0027″ <= ~18″
    assert abs(float(r.ee_rad - EA.equation_of_equinoxes_iau1994(r.jd_tt))) < 1e-40


def test_without_polar_motion_c2t_equals_c2t_no_polar():
    r = EA.earth_attitude_iau1980(2015, 3, 20, 9, 45, D("30.5"), D("-0.4"), D(0), D(0))
    assert r.verified
    assert all(r.c2t[i][j] == r.c2t_no_polar[i][j] for i in range(3) for j in range(3))


@pytest.mark.parametrize("kw", [dict(month=13), dict(day=31, month=4), dict(hour=24), dict(second=D(60)),
                                dict(dut1=D("0.95"))])
def test_domain(kw):
    args = dict(year=2007, month=4, day=5, hour=12, minute=0, second=D(0), dut1=D("-0.07"))
    args.update(kw)
    with pytest.raises(ControlError) as exc:
        EA.earth_attitude_iau1980(args["year"], args["month"], args["day"], args["hour"], args["minute"],
                                  args["second"], args["dut1"], D(0), D(0))
    assert _status(exc) == ControlStatus.INVALID


def test_wrapper_fails_closed_on_check(monkeypatch):
    real = EA.earth_attitude_iau1980

    def wrong(*a, **k):
        r = real(*a, **k)
        bad = dataclasses.replace(r.checks[0], passed=False)
        return dataclasses.replace(r, checks=(bad,) + r.checks[1:])

    monkeypatch.setattr(EA, "earth_attitude_iau1980", wrong)
    with pytest.raises(ControlError) as exc:
        P.orientacion_tierra_iau1980(date="2007-04-05 12:00:00", ut1_minus_utc="-0.07 s", xp="0 arcsec",
                                     yp="0 arcsec")
    assert _status(exc) == ControlStatus.INCONSISTENT


def test_parser_arcsec_and_mas():
    from academic_core.domain.circuits.orbital import statement as S
    a = S.parse("1 arcsec", "angle")
    b = S.parse("1000 mas", "angle")
    assert abs(a - b) < D("1E-48")
    assert abs(float(a) - math.radians(1 / 3600)) < 1e-20
