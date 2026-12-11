# SPDX-License-Identifier: MIT
"""Palanca con brida flexible (capa ORACULO): límites rígido y guiado.

Oráculos: factor rígido (a+b)/a por estática al rigidizar (EI→∞, raíz
blanda), T = P sin contacto con raíz guiada, equilibrio T = P + Q en
contacto, y monotonicidad en la rigidez de raíz."""

from __future__ import annotations

import pytest
from decimal import Decimal as D

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.orbital.advanced_orbit import (
    bolted_joint_prying_flexible,
)

KW = dict(external_load_per_bolt_n=D(10000), bolt_stiffness_n_m=D("4E8"),
          flange_youngs_modulus_pa=D("200e9"), flange_width_m=D("0.1"),
          flange_thickness_m=D("0.02"), load_arm_b_m=D("0.05"),
          prying_arm_a_m=D("0.02"))


def test_palanca_limite_rigido_y_guiado():
    # Raíz blanda + brida gruesa: contacto activo y factor ~ (a+b)/a = 3.5.
    r = bolted_joint_prying_flexible(
        stem_rotational_stiffness_n_m_rad=D("1E3"),
        **{**KW, "flange_thickness_m": D("0.05")})
    assert r.contact_active
    assert abs(float(r.bolt_force_n) / 10000.0 / 3.5 - 1) < 0.01
    # Equilibrio vertical: T = P + Q.
    assert abs(float(r.bolt_force_n) - (10000.0 + float(r.prying_force_n))) < 1e-6
    # Raíz guiada: sin contacto, el tornillo carga solo P.
    g = bolted_joint_prying_flexible(
        stem_rotational_stiffness_n_m_rad=D("1E12"), **KW)
    assert not g.contact_active
    assert abs(float(g.bolt_force_n) / 10000.0 - 1) < 1e-9
    assert float(g.prying_force_n) == 0.0


def test_palanca_monotona_en_raiz_y_dominio():
    soft = bolted_joint_prying_flexible(
        stem_rotational_stiffness_n_m_rad=D("1E3"), **KW)
    hard = bolted_joint_prying_flexible(
        stem_rotational_stiffness_n_m_rad=D("1E12"), **KW)
    assert float(soft.bolt_force_n) > float(hard.bolt_force_n)
    with pytest.raises(ControlError):  # rigidez de tornillo nula
        bolted_joint_prying_flexible(
            stem_rotational_stiffness_n_m_rad=D("1E3"),
            **{**KW, "bolt_stiffness_n_m": D(0)})
    with pytest.raises(ControlError):  # brazo a nulo
        bolted_joint_prying_flexible(
            stem_rotational_stiffness_n_m_rad=D("1E3"),
            **{**KW, "prying_arm_a_m": D(0)})