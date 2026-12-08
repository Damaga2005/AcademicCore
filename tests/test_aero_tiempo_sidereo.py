# SPDX-License-Identifier: MIT
"""AE tiempo sidéreo (AS-03): dominio, parser y oráculos independientes.

Oráculos:
- ``earth_attitude.gmst_iau1982`` (GMST82 de SOFA/ERFA, validada con el cookbook IAU);
- Meeus 12.4 (``gmst_deg``);
- la tasa sidérea.

Se cubren también el desfase horario, la longitud E/O y el fallo cerrado.
"""

from __future__ import annotations

import dataclasses
import decimal
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.math.trig import decimal_pi
from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.orbital import earth_attitude as EA
from academic_core.domain.circuits.orbital import orbit_state as OS
from academic_core.domain.circuits.orbital import problems as P


@pytest.fixture(autouse=True)
def _fifty():
    with decimal.localcontext() as c:
        c.prec = 50
        yield


@pytest.mark.parametrize("date", ["2001-12-05 18:45:30 UT", "2026-12-08 00:00 UT", "1990-03-21 06:15:00 UT",
                                  "2050-07-01 23:59:59 UT"])
def test_frente_a_gmst82_sofa(date):
    r = P.tiempo_sidereo(date=date)
    g82_deg = EA.gmst_iau1982(r.jd) * 180 / decimal_pi()      # gmst82 devuelve radianes
    d = (r.gmst_deg - g82_deg + 180) % 360 - 180
    assert abs(d) < D("1E-5")


def test_desfase_y_longitud():
    a = P.tiempo_sidereo(date="2001-12-05 13:45:30 UTC-05:00", longitude="80 deg 24.5 arcmin W")
    b = P.tiempo_sidereo(date="2001-12-05 18:45:30 UT", longitude="-80.408333333333333333333333333333333333333 deg")
    assert abs(a.jd - b.jd) < D("1E-40") and abs(a.lst_deg - b.lst_deg) < D("1E-30")
    c = P.tiempo_sidereo(date="2001-12-06 03:45:30 UTC+09:00", longitude="80 deg 24 arcmin 30 arcsec E")
    assert abs(c.jd - a.jd) < D("1E-40")
    diff = ((c.lst_deg - a.lst_deg) % 360 + 360) % 360
    assert abs(diff - 2 * a.longitude_deg.copy_abs()) < D("1E-30")


def test_tasa_sidérea():
    a = P.tiempo_sidereo(date="2010-01-01 00:00 UT")
    b = P.tiempo_sidereo(date="2010-01-01 12:00 UT")
    assert abs(((b.gmst_deg - a.gmst_deg) % 360 + 360) % 360 - (180 * OS.SOLAR_TO_SIDEREAL) % 360) < D("1E-30")
    assert a.gmst0_deg == b.gmst0_deg and a.jd0 == b.jd0


def test_hms():
    r = P.tiempo_sidereo(date="2001-12-05 18:45:30 UT", longitude="0 deg")
    h, m, s = r.lst_hms
    assert abs(D(h) * 15 + D(m) / 4 + s / 240 - r.lst_deg) < D("1E-40")


@pytest.mark.parametrize("bad", ["2001-12-05 18:45 EST", "2001-12-05 18:45:30 UTC-15:00", "2001-13-05 18:45 UT",
                                 "1500-01-01 00:00 UT"])
def test_fechas_invalidas(bad):
    with pytest.raises(ControlError):
        P.tiempo_sidereo(date=bad)


def test_longitudes_invalidas():
    with pytest.raises(ControlError):
        P.tiempo_sidereo(date="2001-12-05 18:45 UT", longitude="181 deg W")
    with pytest.raises(ControlError):
        P.tiempo_sidereo(date="2001-12-05 18:45 UT", longitude="80 grados O")


def test_epoca_posterior():
    with pytest.raises(ControlError):
        P.tiempo_sidereo_desde_epoca(gst_epoch="100 deg", epoch="2002-01-01 00:00 UT", date="2001-12-05 18:45 UT")


def test_fallo_cerrado(monkeypatch):
    real = OS.sidereal_time

    def broken(*a):
        r = real(*a)
        return dataclasses.replace(r, checks=(dataclasses.replace(r.checks[0], passed=False),))
    monkeypatch.setattr(OS, "sidereal_time", broken)
    with pytest.raises(ControlError) as e:
        P.tiempo_sidereo(date="2001-12-05 18:45 UT")
    assert e.value.status == ControlStatus.INCONSISTENT


@pytest.mark.parametrize("date", ["1960-01-01 00:00 UT", "2001-12-05 00:00 UT", "2050-06-30 00:00 UT"])
def test_gmst0_igual_a_gmst82_a_medianoche(date):
    # A 0 h UT1 el polinomio en T es GMST82 convertido a grados (24110,54841 s·360/86400 = 100,4606184°...)
    r = P.tiempo_sidereo(date=date)
    d = (r.gmst0_deg - EA.gmst_iau1982(r.jd0) * 180 / decimal_pi() + 180) % 360 - 180
    assert abs(d) < D("5E-8")      # 100,4606184 frente a 100,46061837 (redondeo de la constante): 3E-8
