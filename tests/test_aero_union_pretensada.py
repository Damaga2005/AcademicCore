# SPDX-License-Identifier: MIT
"""Unión atornillada pretensada (capa ORACULO): reparto Φ de Shigley.

Oráculo: aritmética directa de F_ext por tornillo (reparto rígido), elevación
Φ·F_ext en el tornillo y pérdida (1−Φ)·F_ext de apriete, con Φ=0,25 y
precarga 10 kN en los casos con valores cerrados."""

from __future__ import annotations

from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.orbital.advanced_orbit import (
    preloaded_bolted_joint,
)

OFFS4 = (D("-0.05"), D("-0.05"), D("0.05"), D("0.05"))


def test_pretensada_solo_precarga_y_axil():
    r = preloaded_bolted_joint(bolt_offsets_m=OFFS4, axial_force_n=D(0),
                               overturning_moment_n_m=D(0),
                               stiffness_ratio=D("0.25"), preload_force_n=D(10000))
    assert [float(x) for x in r.bolt_forces_total_n] == [10000.0] * 4
    assert [float(x) for x in r.clamp_forces_n] == [10000.0] * 4
    assert not r.separated
    assert r.proof_utilization is None
    # Axil 8000 N: F_ext=2000/tornillo; tornillo +Φ·2000, apriete −(1−Φ)·2000.
    r = preloaded_bolted_joint(bolt_offsets_m=OFFS4, axial_force_n=D(8000),
                               overturning_moment_n_m=D(0),
                               stiffness_ratio=D("0.25"), preload_force_n=D(10000),
                               proof_force_n=D(20000))
    assert [float(x) for x in r.bolt_forces_total_n] == [10500.0] * 4
    assert [float(x) for x in r.clamp_forces_n] == [8500.0] * 4
    assert abs(float(r.proof_utilization) - 10500.0 / 20000.0) < 1e-12


def test_pretensada_flexion_y_separacion():
    # M=400: F_ext = M·y/Σy² = ±2000; el lado traccionado manda.
    r = preloaded_bolted_joint(bolt_offsets_m=OFFS4, axial_force_n=D(0),
                               overturning_moment_n_m=D(400),
                               stiffness_ratio=D("0.25"), preload_force_n=D(10000))
    assert [float(x) for x in r.external_forces_n] == [-2000.0, -2000.0, 2000.0, 2000.0]
    assert float(r.max_bolt_force_n) == 10500.0
    assert float(r.min_clamp_force_n) == 8500.0
    assert not r.separated
    # M=4000: F_ext=±20000; apriete = 10000 − 0,75·20000 = −5000 → separación.
    r = preloaded_bolted_joint(bolt_offsets_m=OFFS4, axial_force_n=D(0),
                               overturning_moment_n_m=D(4000),
                               stiffness_ratio=D("0.25"), preload_force_n=D(10000))
    assert r.separated
    assert float(r.min_clamp_force_n) == -5000.0
    assert float(r.max_bolt_force_n) == 15000.0


def test_pretensada_por_par_y_dominio():
    # T = K·d·F → F = 200/(0,2·0,02) = 50000 N; con axil 8000 en 2 tornillos.
    r = preloaded_bolted_joint(bolt_offsets_m=(D("-0.05"), D("0.05")),
                               axial_force_n=D(8000), overturning_moment_n_m=D(0),
                               stiffness_ratio=D("0.25"),
                               tightening_torque_n_m=D(200),
                               nominal_diameter_m=D("0.02"), nut_factor_k=D("0.2"))
    assert [float(x) for x in r.bolt_forces_total_n] == [51000.0, 51000.0]
    with pytest.raises(ControlError):  # Φ fuera de (0,1)
        preloaded_bolted_joint(bolt_offsets_m=OFFS4, axial_force_n=D(0),
                               overturning_moment_n_m=D(0), stiffness_ratio=D(1),
                               preload_force_n=D(10000))
    with pytest.raises(ControlError):  # precarga y par a la vez
        preloaded_bolted_joint(bolt_offsets_m=OFFS4, axial_force_n=D(0),
                               overturning_moment_n_m=D(0), stiffness_ratio=D("0.25"),
                               preload_force_n=D(10000), tightening_torque_n_m=D(200),
                               nominal_diameter_m=D("0.02"))
    with pytest.raises(ControlError):  # ni precarga ni par
        preloaded_bolted_joint(bolt_offsets_m=OFFS4, axial_force_n=D(0),
                               overturning_moment_n_m=D(0), stiffness_ratio=D("0.25"))
    with pytest.raises(ControlError):  # momento con Σy² = 0
        preloaded_bolted_joint(bolt_offsets_m=(D(0), D(0)), axial_force_n=D(0),
                               overturning_moment_n_m=D(100),
                               stiffness_ratio=D("0.25"), preload_force_n=D(10000))