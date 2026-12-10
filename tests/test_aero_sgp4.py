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


def test_sgp4_deep_space_unsupported():
    line1, line2 = _lines(mean_motion=1.0027379, inclination=0.05)
    tle = parse_tle(line1, line2)
    with pytest.raises(ControlError):
        sgp4_init(tle)