# SPDX-License-Identifier: MIT
"""AE-A03 UP-20: XPD condicionada a Ap (P.618-14 §4.2). Sin caso oficial: ORACULO.

Oráculos independientes:
- la normal de ``statistics.NormalDist`` en float sobre r = 10^(−XPD/20);
- un Monte Carlo con semilla fija;
- propiedades: P(XPD ≤ XPDrain) = 1/2, monotonía en x y dominio de Ap.

No validan el modelo frente a una solución oficial.
"""

from __future__ import annotations

import random
from decimal import Decimal as D
from statistics import NormalDist

import pytest

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.satcom.xpd_joint import xpd_conditional_probability

BASE = dict(percentage="0.01", frequency_ghz=20, elevation_deg=30, tilt_deg=45)


def _p(ap, x):
    return xpd_conditional_probability(rain_attenuation_db=ap, xpd_db=x, **BASE)


def test_mediana_en_xpdrain():
    r = _p(5, 0)
    med = _p(5, r.rain.xpd_rain_db)
    assert abs(med.probability_not_exceeded - D("0.5")) < D("1E-30")


@pytest.mark.parametrize("ap,x", [(3, 15), (5, 20), (8, 25), (6, 10), (4, 30)])
def test_frente_a_normal_float(ap, x):
    r = _p(ap, x)
    rm = 10 ** (-float(r.rain.xpd_rain_db) / 20)
    ref = 1 - NormalDist(rm, 0.038).cdf(10 ** (-x / 20))
    assert abs(float(r.probability_not_exceeded) - ref) < 1e-12


def test_monte_carlo():
    r = _p(6, 18)
    rm = float(r.r_mean)
    rng = random.Random(12345)
    n = 200_000
    hits = sum(1 for _ in range(n) if rng.gauss(rm, 0.038) >= 10 ** (-18 / 20))
    assert abs(hits / n - float(r.probability_not_exceeded)) < 4 * (0.25 / n) ** 0.5


def test_monotonia():
    ps = [_p(5, x).probability_not_exceeded for x in (5, 10, 15, 20, 25, 30, 40)]
    assert ps == sorted(ps)


@pytest.mark.parametrize("ap", [2.9, 8.1])
def test_dominio_ap(ap):
    with pytest.raises(ControlError) as e:
        _p(ap, 20)
    assert e.value.status == ControlStatus.UNSUPPORTED


def test_xpd_invalida():
    with pytest.raises(ControlError):
        _p(5, "nan")
    with pytest.raises(ControlError):
        _p(5, "x")
