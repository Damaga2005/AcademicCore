# SPDX-License-Identifier: MIT
"""Comparación SGP4-vs-numérico (Oleada 6, capa 69).

Oráculos: la regresión nodal secular J2 de primer orden (analítica,
desde los elementos osculantes del epoch SGP4) contra la rotación nodal
del vector momento angular propagado numéricamente, y la separación de
escalas entre la divergencia Kepler–SGP4 (sin J2) y numérico–SGP4 (con J2).
"""

from __future__ import annotations

from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.orbital.advanced_orbit import (
    sgp4_numerical_comparison,
)

L1 = "1 25544U 98067A   24001.50000000  .00016717  00000-0  10270-3 0  9000"
L2 = "2 25544  51.6416 247.4627 0006703  69.9862  25.2906 15.49560530"


def test_sgp4_vs_numerico_iss():
    r = sgp4_numerical_comparison(line1=L1, line2=L2, whichconst="wgs72",
                                  duration_days=7, step_s=D(60))
    assert r.samples == 7
    assert float(r.nodal_regression_analytic_deg) < 0
    rel = abs(float(r.nodal_regression_num_deg)
              / float(r.nodal_regression_analytic_deg) - 1)
    assert rel < 0.02
    assert float(r.final_div_num_sgp4_km) < 100.0
    assert float(r.final_div_kep_sgp4_km) > 50 * float(r.final_div_num_sgp4_km)
    assert float(r.final_div_num_sgp4_km) > float(r.sample_divergences[0][1])
    with pytest.raises(ControlError):
        sgp4_numerical_comparison(line1=L1, line2=L2, duration_days=0)