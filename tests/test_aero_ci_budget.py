# SPDX-License-Identifier: MIT
"""Presupuesto C/I agregado (capa 79, AE-TEL-004).

Oráculo manual (float): C = 40−200+40 = −120 dBW; G(3°) =
32−25·log10(3) (S.465, D/λ=50); I total = suma lineal de dos iguales;
C/N = C/N0−10log10(B) = 20 dB; C/(N+I) por 1/(1/(C/N)+1/(C/I)) y
C/N0 efectivo sumando 10log10(B). Lluvia como dato solo sobre C.
"""

from __future__ import annotations

import math
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.satcom.link_problems import (
    adjacent_satellite_ci_db,
    carrier_interference_budget,
)

KW = dict(wanted_eirp_dbw=D(40), wanted_path_loss_db=D(200),
          rx_gain_on_axis_dbi=D(40), d_over_lambda=D(50),
          clear_cn0_dbhz=D(80), bandwidth_hz=D(1000000),
          interferers=((D(40), D(200), D(3)), (D(40), D(200), D(3))))


def _hand(rain=0.0):
    g_off = 32.0 - 25.0 * math.log10(3.0)
    c = -120.0 - rain
    i_each = -160.0 + g_off
    i_tot = i_each + 10.0 * math.log10(2.0)
    ci = c - i_tot
    cn = 80.0 - rain - 60.0
    cn_eff = -10.0 * math.log10(10 ** (-cn / 10.0) + 10 ** (-ci / 10.0))
    return ci, cn_eff + 60.0, cn - cn_eff


def test_presupuesto_mano():
    ci, cn0_eff, degr = _hand()
    r = carrier_interference_budget(**KW, required_cn0_dbhz=D(70))
    assert float(r.received_wanted_dbw) == -120.0
    assert float(r.ci_db) == pytest.approx(ci, rel=1e-12)
    assert float(r.effective_cn0_dbhz) == pytest.approx(cn0_eff, rel=1e-12)
    assert float(r.degradation_db) == pytest.approx(degr, rel=1e-12)
    assert r.meets_required is True
    assert float(r.total_interference_dbw) == pytest.approx(
        float(r.interferer_received_dbw[0]) + 10 * math.log10(2), rel=1e-12)


def test_un_interferente_iguala_al_kernel():
    r = carrier_interference_budget(
        **{**KW, "interferers": ((D(40), D(200), D(3)),)})
    ref = adjacent_satellite_ci_db(
        wanted_eirp_dbw=40, interference_eirp_dbw=40,
        wanted_path_loss_db=200, interference_path_loss_db=200,
        rx_gain_on_axis_dbi=40, off_axis_deg=3, d_over_lambda=50)
    assert float(r.ci_db) == pytest.approx(float(ref), rel=1e-12)
    assert r.meets_required is None


def test_lluvia_como_dato():
    ci, cn0_eff, _degr = _hand(rain=5.0)
    r = carrier_interference_budget(**KW, rain_attenuation_db=D(5),
                                    required_cn0_dbhz=D(72))
    assert float(r.ci_db) == pytest.approx(ci, rel=1e-12)
    assert float(r.cn0_rain_dbhz) == 75.0
    assert float(r.effective_cn0_dbhz) == pytest.approx(cn0_eff, rel=1e-12)
    assert r.meets_required is False


def test_dominio():
    with pytest.raises(ControlError):
        carrier_interference_budget(**{**KW, "interferers": ()})
    with pytest.raises(ControlError):
        carrier_interference_budget(
            **{**KW, "interferers": ((D(40), D(200)),)})
    with pytest.raises(ControlError):  # φ=1 < φmin=2 para D/λ=50 (S.465)
        carrier_interference_budget(
            **{**KW, "interferers": ((D(40), D(200), D(1)),)})
    with pytest.raises(ControlError):
        carrier_interference_budget(**{**KW, "bandwidth_hz": D(0)})