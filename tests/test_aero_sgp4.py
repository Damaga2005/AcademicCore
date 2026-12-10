# SPDX-License-Identifier: MIT
"""SGP4 near-Earth (traducción Decimal de Vallado) contra la implementación de referencia
python-sgp4 instalada (oráculo). Deep-space debe fallar UNSUPPORTED declarado."""

from __future__ import annotations

import pytest

sgp4api = pytest.importorskip("sgp4.api")

from decimal import Decimal as D

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.orbital.advanced_orbit import parse_tle
from academic_core.domain.circuits.orbital.sgp4 import sgp4_init, sgp4_propagate


def _lines(mean_motion=15.49560530, inclination=51.6416, raan=247.4627):
    line1 = "1 25544U 98067A   24001.50000000  .00016717  00000-0  10270-3 0  9000"
    chars = list(" " * 69)

    def put(start, text):
        for i, ch in enumerate(text):
            chars[start + i] = ch

    put(0, "2 25544")
    put(8, f"{inclination:8.4f}")
    put(17, f"{raan:8.4f}")
    put(26, "0006703")
    put(34, f"{69.9862:8.4f}")
    put(43, f"{25.2906:8.4f}")
    put(52, f"{mean_motion:11.8f}")
    return line1, "".join(chars)


@pytest.mark.parametrize("dt_s,whichconst", [(0, "wgs72"), (3600, "wgs72"),
                                              (86400, "wgs72"), (30 * 86400, "wgs72"),
                                              (86400, "wgs84")])
def test_sgp4_contra_referencia(dt_s, whichconst):
    line1, line2 = _lines()
    sat = sgp4api.Satrec.twoline2rv(line1, line2, 1 if whichconst == "wgs72" else 2)
    jd, fr = sgp4api.jday(2024, 1, 1, 12, 0, 0)
    err, r_lib, v_lib = sat.sgp4(jd, fr + dt_s / 86400.0)
    assert err == 0
    out = sgp4_propagate(sgp4_init(parse_tle(line1, line2), whichconst=whichconst),
                         dt_s=D(dt_s))
    assert not out.decayed
    for i in range(3):
        assert abs(float(out.position_m[i]) / 1000.0 - r_lib[i]) < 1e-4  # km
        assert abs(float(out.velocity_m_s[i]) / 1000.0 - v_lib[i]) < 1e-7  # km/s


def _deep_lines(sat_, inc, raan, ecc, argp, m0, mm):
    line1 = f"1 {sat_}U 98067A   24001.50000000  .00000000  00000-0  00000-0 0  9000"
    chars = list(" " * 69)

    def put(start, text):
        for i, ch in enumerate(text):
            chars[start + i] = ch

    put(0, f"2 {sat_}")
    put(8, f"{inc:8.4f}")
    put(17, f"{raan:8.4f}")
    put(26, f"{int(round(ecc * 1e7)):07d}")
    put(34, f"{argp:8.4f}")
    put(43, f"{m0:8.4f}")
    put(52, f"{mm:11.8f}")
    return line1, "".join(chars)


@pytest.mark.parametrize("args", [
    ("40001", 0.05, 100.0, 0.0003, 80.0, 120.0, 1.0027379),   # GEO, irez=1
    ("29200", 63.4, 80.0, 0.72, 270.0, 10.0, 2.0060),          # Molniya, irez=2
    ("24876", 55.0, 40.0, 0.01, 30.0, 200.0, 2.0053),          # GPS, irez=0
])
def test_sgp4_deep_space_contra_referencia(args):
    line1, line2 = _deep_lines(*args)
    sat = sgp4api.Satrec.twoline2rv(line1, line2, 1)
    jd, fr = sgp4api.jday(2024, 1, 1, 12, 0, 0)
    sg = sgp4_init(parse_tle(line1, line2))
    assert sg.method == "d"
    for dt_s in (0, 86400, 7 * 86400, 30 * 86400):
        err, r_lib, v_lib = sat.sgp4(jd, fr + dt_s / 86400.0)
        assert err == 0
        out = sgp4_propagate(sg, dt_s=D(dt_s))
        for i in range(3):
            assert abs(float(out.position_m[i]) / 1000.0 - r_lib[i]) < 1e-2  # km