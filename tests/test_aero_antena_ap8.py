# SPDX-License-Identifier: MIT
"""AE-A03 UP-27: diagrama de estación terrena del Apéndice 8 del RR (lóbulo principal incluido).

Fuente de fórmulas: ITU-R APL, patrón APERR_001V01 (2022-04-28). La ITU no publica ejemplo numérico:
el ítem es ORACULO. Comprobaciones independientes de la implementación:
- identidad exacta en φm: Gmax − 2,5·10⁻³·(D/λ·φm)² = G1 (por la definición de φm);
- casi continuidad en φr (D/λ ≥ 100): 15,85 ≈ 10^1,2, así que G1 ≈ 32 − 25·log φr;
- casi continuidad en φb = 48°: 32 − 25·log 48 ≈ −10,03;
- en la banda φr..48° con D/λ ≥ 100 coincide con el lóbulo lateral S.465 (32 − 25·log φ);
- tramos D/λ < 100: diferencia constante 20 − 10·log(D/λ) respecto a los de D/λ ≥ 100;
- dominio: Gmax ≤ 9,3 dB y solape φb < φr → UNSUPPORTED; φ fuera de [0, 180] → INVALID.
"""

from __future__ import annotations

import math
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.satcom.link_problems import (
    appendix8_earth_station_pattern as A8,
    earth_station_reference_pattern_dbi as S465,
)


def _g(phi, gmax):
    return A8(off_axis_deg=D(phi), gmax_dbi=D(gmax))


@pytest.mark.parametrize("gmax", ["57.7", "50", "40", "30", "20", "12"])
def test_identidad_en_phi_m(gmax):
    r = _g("0", gmax)
    assert r.gain_dbi == D(gmax)
    dl = 10 ** ((float(gmax) - 7.7) / 20)
    assert math.isclose(float(r.d_over_lambda), dl, rel_tol=1e-12)
    assert math.isclose(float(r.g1_dbi), 2 + 15 * math.log10(dl), rel_tol=1e-12)
    phim = float(r.phi_m_deg)
    below = _g(repr(phim * (1 - 1e-9)), gmax)
    assert below.region == "lóbulo principal"
    assert math.isclose(float(below.gain_dbi), float(r.g1_dbi), abs_tol=1e-6)
    at = A8(off_axis_deg=r.phi_m_deg, gmax_dbi=D(gmax))
    assert at.region == "G1" and at.gain_dbi == r.g1_dbi


@pytest.mark.parametrize("gmax", ["57.7", "50", "48"])
def test_casi_continuidad_en_phi_r_y_phi_b(gmax):
    r = _g("0", gmax)
    assert r.d_over_lambda >= 100
    phir = float(r.phi_r_deg)
    assert math.isclose(phir, 15.85 * float(r.d_over_lambda) ** -0.6, rel_tol=1e-12)
    side = A8(off_axis_deg=r.phi_r_deg, gmax_dbi=D(gmax))
    assert side.region == "lóbulos laterales"
    assert abs(float(side.gain_dbi) - float(r.g1_dbi)) < 0.01
    assert abs(float(_g("47.9999999", gmax).gain_dbi) + 10) < 0.04
    assert _g("48", gmax).gain_dbi == -10 and _g("180", gmax).region == "trasero"


@pytest.mark.parametrize("phi", ["1", "2.5", "10", "20", "36", "47"])
def test_igual_al_lobulo_lateral_s465(phi):
    r = _g(phi, "57.7")  # D/λ ≈ 316, φr ≈ 0,50°
    assert r.region == "lóbulos laterales"
    assert abs(r.gain_dbi - S465(off_axis_deg=D(phi), d_over_lambda=r.d_over_lambda)) < D("1E-40")
    assert math.isclose(float(r.gain_dbi), 32 - 25 * math.log10(float(phi)), abs_tol=1e-12)


@pytest.mark.parametrize("gmax,phi", [("40", "3"), ("40", "30"), ("30", "20")])
def test_tramos_d_lambda_menor_100(gmax, phi):
    r = _g(phi, gmax)
    dl = float(r.d_over_lambda)
    assert dl < 100 and r.region == "lóbulos laterales"
    assert math.isclose(float(r.phi_r_deg), 100 / dl, rel_tol=1e-12)
    expect = 32 - 25 * math.log10(float(phi)) + 20 - 10 * math.log10(dl)
    assert math.isclose(float(r.gain_dbi), expect, abs_tol=1e-12)
    back = _g("120", gmax)
    assert math.isclose(float(back.gain_dbi), -10 + 20 - 10 * math.log10(dl), abs_tol=1e-12)


def test_dominio():
    for gmax in ("9.3", "5"):
        with pytest.raises(ControlError) as e:
            _g("1", gmax)
        assert e.value.status is ControlStatus.UNSUPPORTED
    for phi in ("-0.1", "180.1"):
        with pytest.raises(ControlError) as e:
            _g(phi, "40")
        assert e.value.status is ControlStatus.INVALID
    r = _g("0", "12")  # D/λ ≈ 1,64 → φr ≈ 61° > φb
    assert r.phi_r_deg > 48
    with pytest.raises(ControlError) as e:
        _g("50", "12")
    assert e.value.status is ControlStatus.UNSUPPORTED
    with pytest.raises(ControlError) as e:
        _g("48", "12")  # φ = φb exacto dentro del solape
    assert e.value.status is ControlStatus.UNSUPPORTED
    assert _g("47", "12").region == "G1" and _g("61", "12").region == "trasero"
    assert _g("0", "9.31").gain_dbi == D("9.31")
