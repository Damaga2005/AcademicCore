# SPDX-License-Identifier: MIT
"""AE-A03 UP-21: Nwet desde t y H (P.453-14 ecs. 4, 8, 9). Sin caso oficial: ORACULO.

Oráculos:
- identidades exactas del texto: es(0 °C) = EF·a, H = 0 → Nwet = 0 y linealidad en H;
- segundo camino interno: N(ec. 2) − Ndry;
- fórmula de Buck (1981) para es sobre agua, independiente de la UIT. Coincide al 0,5 % en 0-40 °C;
  la tolerancia se fija a la diferencia entre aproximaciones, no a la exactitud;
- la curva de saturación de la OMM para Nwet a 20 °C y 100 % es ≈ 101 N, como orden de magnitud.

Nada de esto valida el modelo frente a una solución oficial.
"""

from __future__ import annotations

import dataclasses
import decimal
import math
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.orbital.transfers import require_verified
from academic_core.domain.circuits.satcom import refractivity as R


@pytest.fixture(autouse=True)
def _fifty():
    with decimal.localcontext() as c:
        c.prec = 50
        yield


def test_es_en_cero_es_ef_por_a():
    for phase, a in (("water", D("6.1121")), ("ice", D("6.1115"))):
        es = R.saturation_vapour_pressure_hpa(temperature_c=0, pressure_hpa=1013, phase=phase)
        assert es == R.enhancement_factor(D(1013), D(0), phase) * a


@pytest.mark.parametrize("t", [0, 10, 20, 30, 40])
def test_es_frente_a_buck(t):
    es = R.saturation_vapour_pressure_hpa(temperature_c=t, pressure_hpa=1013.25)
    buck = 6.1121 * math.exp(17.502 * t / (240.97 + t))      # Buck (1981), ew sin factor de mejora
    ef = float(R.enhancement_factor(D("1013.25"), D(t), "water"))
    assert abs(float(es) / ef - buck) / buck < 5e-3


def test_nwet_lineal_en_h_y_segundo_camino():
    r50 = R.wet_refractivity_from_humidity(temperature_c=20, relative_humidity_percent=50, pressure_hpa=1013.25)
    r100 = R.wet_refractivity_from_humidity(temperature_c=20, relative_humidity_percent=100, pressure_hpa=1013.25)
    assert r50.verified and r100.verified
    assert abs(r100.n_wet - 2 * r50.n_wet) < D("1E-40")
    assert 95 < r100.n_wet < 110
    r0 = R.wet_refractivity_from_humidity(temperature_c=20, relative_humidity_percent=0, pressure_hpa=1013.25)
    assert r0.n_wet == 0 and r0.verified


def test_nwet_ec4_tal_cual():
    r = R.wet_refractivity_from_humidity(temperature_c=15, relative_humidity_percent=70, pressure_hpa=1000)
    t = D("288.15")
    assert abs(r.n_wet - (72 * r.vapour_pressure_hpa / t + D("3.75E5") * r.vapour_pressure_hpa / t ** 2)) < D("1E-40")


def test_dominio():
    with pytest.raises(ControlError) as e:
        R.saturation_vapour_pressure_hpa(temperature_c=51, pressure_hpa=1000)
    assert e.value.status == ControlStatus.UNSUPPORTED
    with pytest.raises(ControlError) as e:
        R.saturation_vapour_pressure_hpa(temperature_c=1, pressure_hpa=1000, phase="ice")
    assert e.value.status == ControlStatus.UNSUPPORTED
    for kw in (dict(relative_humidity_percent=101), dict(relative_humidity_percent=-1)):
        with pytest.raises(ControlError):
            R.wet_refractivity_from_humidity(temperature_c=20, pressure_hpa=1000, **kw)
    with pytest.raises(ControlError):
        R.wet_refractivity_from_humidity(temperature_c=40, relative_humidity_percent=100, pressure_hpa=10)
    with pytest.raises(ControlError):
        R.saturation_vapour_pressure_hpa(temperature_c=20, pressure_hpa=1000, phase="gas")


def test_fallo_cerrado():
    r = R.wet_refractivity_from_humidity(temperature_c=20, relative_humidity_percent=50, pressure_hpa=1000)
    bad = dataclasses.replace(r.checks[0], passed=False)
    with pytest.raises(ControlError) as e:
        require_verified((bad,), "Nwet")
    assert e.value.status == ControlStatus.INCONSISTENT
