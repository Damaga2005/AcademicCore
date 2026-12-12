# SPDX-License-Identifier: MIT
"""Lazo PAT fino RSS (capa 75, AE-OPT-001).

Oráculo manual (float, independiente del Decimal del motor): abierto
θ=√(sesgo²+jitter²), cerrado θ=√((θ/(1+K))²+ruido²+sesgo_sensor²) y
pérdida parabólica 12·(θ/θ3dB)² en ambos casos. Límites: K=0 sin
sensor reproduce el abierto; K→∞ deja solo el suelo del sensor.
"""

from __future__ import annotations

import math
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.orbital.spacecraft_systems import (
    optical_pat_budget,
    optical_pat_fine_tracking,
)

KW = dict(beamwidth_3db_rad=D("0.002"), pointing_bias_rad=D("0.0005"),
          pointing_jitter_rss_rad=D("0.0005"),
          uncertainty_cone_radius_rad=D("0.01"), dwell_time_s=D("0.1"))


def test_caso_mano():
    open_total = math.sqrt(0.0005**2 + 0.0005**2)
    suppressed = open_total / 10.0
    floor = math.sqrt(0.0002**2 + 0.0001**2)
    closed = math.sqrt(suppressed**2 + floor**2)
    loss_closed = 12.0 * (closed / 0.002) ** 2
    r = optical_pat_fine_tracking(**KW, loop_gain=D(9),
                                  sensor_noise_rss_rad=D("0.0002"),
                                  sensor_bias_rad=D("0.0001"))
    assert abs(float(r.closed_total_error_rad) - closed) < 1e-12
    assert abs(float(r.closed_loss_db) - loss_closed) < 1e-9
    assert abs(float(r.open_result.loss_db) - 1.5) < 1e-12
    assert abs(float(r.improvement_db) - (1.5 - loss_closed)) < 1e-9
    base = optical_pat_budget(**KW)
    assert float(r.open_result.loss_db) == float(base.loss_db)


def test_limites_ganancia():
    ident = optical_pat_fine_tracking(**KW, loop_gain=D(0))
    open_r = optical_pat_budget(**KW)
    assert abs(float(ident.closed_total_error_rad)
               - float(open_r.total_pointing_error_rad)) < 1e-15
    assert abs(float(ident.improvement_db)) < 1e-12
    floored = optical_pat_fine_tracking(
        **KW, loop_gain=D(1000000), sensor_noise_rss_rad=D("0.0002"))
    assert abs(float(floored.closed_total_error_rad) - 0.0002) < 1e-9
    losses = [float(optical_pat_fine_tracking(
        **KW, loop_gain=D(k)).closed_loss_db) for k in (0, 9, 99)]
    assert losses[0] > losses[1] > losses[2]


def test_dominio_lazo():
    with pytest.raises(ControlError):
        optical_pat_fine_tracking(**KW, loop_gain=D(-1))
    with pytest.raises(ControlError):
        optical_pat_fine_tracking(**KW, loop_gain=D(1),
                                  sensor_noise_rss_rad=D("-0.001"))