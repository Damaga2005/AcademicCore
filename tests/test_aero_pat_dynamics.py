# SPDX-License-Identifier: MIT
"""Dinámica temporal del lazo PAT (capa 95, AE-OPT-001).

Oráculo de función de transferencia de un lazo de primer orden:
perturbación DC que decae exp(−ωc·t), seniode estacionaria con
amplitud A·ωd/√(ωd²+ωc²) y sesgo de sensor constante que desplaza el
residuo estacionario en −sesgo.
"""

from __future__ import annotations

import math
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.orbital.spacecraft_systems import (
    optical_pat_tracking_dynamics,
)

BASE = dict(beamwidth_3db_rad=D("0.002"), loop_bandwidth_hz=D(5))


def test_decaimiento_dc():
    r = optical_pat_tracking_dynamics(
        **BASE,
        disturbance_components=((D(0), D("0.001"), D("1.5707963267948966")),),
        duration_s=D(2), step_s=D("0.01"))
    wc = 2.0 * math.pi * 5.0
    assert float(r.samples[9][1]) == pytest.approx(
        0.001 * math.exp(-wc * 0.1), rel=1e-3)
    assert abs(float(r.samples[-1][1])) < 1e-28
    assert r.steps == 200


def test_senoide_estacionaria():
    r = optical_pat_tracking_dynamics(
        **BASE, disturbance_components=((D(2), D("0.001"), D(0)),),
        duration_s=D(20), step_s=D("0.005"))
    wd, wc = 2.0 * math.pi * 2.0, 2.0 * math.pi * 5.0
    amp = 0.001 * wd / math.sqrt(wd * wd + wc * wc)
    assert float(r.steady_amplitude_rad) == pytest.approx(amp, rel=1e-3)
    assert float(r.residual_rms_rad) == pytest.approx(
        amp / math.sqrt(2.0), rel=1e-2)
    assert float(r.loss_db_from_rms) > 0.0


def test_sesgo_y_cero():
    biased = optical_pat_tracking_dynamics(
        **BASE, disturbance_components=(), sensor_bias_rad=D("0.001"),
        duration_s=D(5), step_s=D("0.05"))
    assert float(biased.samples[-1][1]) == pytest.approx(-0.001, abs=1e-9)
    zero = optical_pat_tracking_dynamics(
        **BASE, disturbance_components=(), duration_s=D(1), step_s=D("0.1"))
    assert float(zero.residual_rms_rad) == 0.0


def test_dominio_dinamica():
    with pytest.raises(ControlError):
        optical_pat_tracking_dynamics(
            **{**BASE, "loop_bandwidth_hz": D(0)},
            disturbance_components=(), duration_s=D(1), step_s=D("0.1"))
    with pytest.raises(ControlError):
        optical_pat_tracking_dynamics(
            **BASE, disturbance_components=((D(1), D("0.001")),),
            duration_s=D(1), step_s=D("0.1"))
    with pytest.raises(ControlError):
        optical_pat_tracking_dynamics(
            **BASE,
            disturbance_components=((D(1), D("-0.001"), D(0)),),
            duration_s=D(1), step_s=D("0.1"))