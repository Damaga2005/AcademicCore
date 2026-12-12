# SPDX-License-Identifier: MIT
"""INS 3D traslacional por ejes (capa 76, AE-GNSS-001).

Oráculos: (1) cada eje reproducido bit a bit por el kernel 1D con su
semilla de stream separado (seed + eje*1000003); (2) sin ruido de
acelerómetro la deriva de la INS sola es exactamente ½·sesgo·T² por eje;
(3) la fusión aplasta ambos errores (posición y sesgo) frente a la
deriva INS-only en el escenario con ruido.
"""

from __future__ import annotations

from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.orbital.spacecraft_systems import (
    gnss_ins_fusion,
    gnss_ins_fusion_3d,
)

KW = dict(x0_m=(0, 0, 0), v0_m_s=(10, 0, 5),
          true_accel_m_s2=(D("0.5"), D("-0.2"), D("0.1")),
          bias_true_m_s2=(D("0.05"), D("-0.03"), D("0.02")),
          accel_noise_std_m_s2=D("0.02"), gnss_std_m=D("0.5"),
          gnss_every_steps=10, steps=600, dt_s=D("0.1"))


def test_equivalencia_por_eje_con_1d():
    r = gnss_ins_fusion_3d(**KW, seed=7)
    for axis in range(3):
        one = gnss_ins_fusion(
            x0_m=KW["x0_m"][axis], v0_m_s=KW["v0_m_s"][axis],
            true_accel_m_s2=KW["true_accel_m_s2"][axis],
            bias_true_m_s2=KW["bias_true_m_s2"][axis],
            accel_noise_std_m_s2=D("0.02"), gnss_std_m=D("0.5"),
            gnss_every_steps=10, steps=600, dt_s=D("0.1"),
            seed=7 + axis * 1000003)
        assert r.final_position_m[axis] == one.final_position_m
        assert r.rms_position_error_m[axis] == one.rms_position_error_m
        assert r.final_bias_m_s2[axis] == one.final_bias_m_s2
    assert r.updates == 60


def test_deriva_ins_sola_analitica():
    z = gnss_ins_fusion_3d(**{**KW, "accel_noise_std_m_s2": 0}, seed=1)
    # T = 600*0.1 = 60 s; deriva = 0.5 * sesgo * T^2 por eje.
    for got, bias in zip(z.ins_only_final_error_m, (0.05, 0.03, 0.02)):
        assert abs(got - 0.5 * bias * 60.0**2) < 1e-9


def test_fusion_mejor_que_ins_sola():
    r = gnss_ins_fusion_3d(**KW, seed=7)
    for axis in range(3):
        assert r.final_position_error_m[axis] < r.ins_only_final_error_m[axis]
        assert r.rms_position_error_m[axis] < r.ins_only_final_error_m[axis]
        assert r.bias_estimate_error_m_s2[axis] < abs(
            float(KW["bias_true_m_s2"][axis]))


def test_dominio_3d():
    with pytest.raises(ControlError):
        gnss_ins_fusion_3d(**{**KW, "x0_m": (0, 0)}, seed=7)
    with pytest.raises(ControlError):
        gnss_ins_fusion_3d(**KW, seed=True)