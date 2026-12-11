# SPDX-License-Identifier: MIT
"""Cercha espacial 3D, palanca en unión y pandeo de cilindro (ORACULO).

Oráculos: PL/EA y estática de dos barras simétricas (N = −P/√2, uy por
compatibilidad), equilibrio de la placa con palanca (factor (a+b)/a derivado
en el propio test desde ΣF/ΣM), y fórmula clásica de pandeo con su
aproximación 0,605·E·t/R."""

from __future__ import annotations

import math
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.orbital.advanced_orbit import (
    axial_shell_buckling_stress_pa,
    bolted_joint_prying,
    fem_truss3d_analysis,
)

E_MOD = D("200e9")
AREA = D("0.001")


def test_truss_barra_guiada_y_apex_simetrico():
    r = fem_truss3d_analysis(
        nodes=((0, 0, 0), (2, 0, 0)), elements=((0, 1, E_MOD, AREA),),
        nodal_forces_n=((0, 0, 0), (10000, 0, 0)),
        supports=((True, True, True), (False, True, True)))
    assert abs(float(r.displacements_m[1][0]) / 1e-4 - 1) < 1e-9
    assert abs(float(r.element_axial_forces_n[0]) - 10000.0) < 1e-6
    assert float(r.reactions[0]) == pytest.approx(-10000.0, rel=1e-12)
    # Dos barras a 45° con carga vertical en el apex (uz restringido: coplanar).
    r = fem_truss3d_analysis(
        nodes=((1, 0, 0), (-1, 0, 0), (0, 1, 0)),
        elements=((2, 0, E_MOD, AREA), (2, 1, E_MOD, AREA)),
        nodal_forces_n=((0, 0, 0), (0, 0, 0), (0, -10000, 0)),
        supports=((True, True, True), (True, True, True), (False, False, True)))
    n_expected = -10000.0 / math.sqrt(2)
    for force in r.element_axial_forces_n:
        assert abs(float(force) / n_expected - 1) < 1e-9
    uy_expected = -10000.0 * math.sqrt(2) / (200e9 * 0.001)
    assert abs(float(r.displacements_m[2][1]) / uy_expected - 1) < 1e-9
    assert abs(float(r.displacements_m[2][0])) < 1e-15


def test_truss_mecanismo_y_dominio():
    with pytest.raises(ControlError):  # mecanismo: uy libre sin rigidez
        fem_truss3d_analysis(
            nodes=((0, 0, 0), (2, 0, 0)), elements=((0, 1, E_MOD, AREA),),
            nodal_forces_n=((0, 0, 0), (0, 1000, 0)),
            supports=((True, False, False), (False, False, False)))
    with pytest.raises(ControlError):  # elemento de longitud nula
        fem_truss3d_analysis(
            nodes=((0, 0, 0), (0, 0, 0)), elements=((0, 1, E_MOD, AREA),),
            nodal_forces_n=((0, 0, 0), (0, 0, 0)),
            supports=((True, True, True), (True, True, True)))


def test_prying_equilibrio_de_placa():
    # a=0,02 (tornillo-borde), b=0,05 (tornillo-carga): factor (a+b)/a = 3,5 en tracción.
    r = bolted_joint_prying(
        bolt_offsets_m=(D("-0.05"), D("-0.05"), D("0.05"), D("0.05")),
        axial_force_n=D(0), overturning_moment_n_m=D(400),
        prying_arm_a_m=D("0.02"), load_arm_b_m=D("0.05"))
    assert [float(x) for x in r.external_forces_n] == [-2000.0, -2000.0, 2000.0, 2000.0]
    assert [float(x) for x in r.bolt_forces_n] == [-2000.0, -2000.0, 7000.0, 7000.0]
    assert [float(x) for x in r.prying_forces_n] == [0.0, 0.0, 5000.0, 5000.0]
    # Solo axil: los cuatro a tracción amplifican igual.
    r = bolted_joint_prying(
        bolt_offsets_m=(D("-0.05"), D("-0.05"), D("0.05"), D("0.05")),
        axial_force_n=D(8000), overturning_moment_n_m=D(0),
        prying_arm_a_m=D("0.02"), load_arm_b_m=D("0.05"))
    assert [float(x) for x in r.bolt_forces_n] == [7000.0] * 4
    # b = 0: sin palanca (factor 1).
    r = bolted_joint_prying(
        bolt_offsets_m=(D("-0.05"), D("0.05")), axial_force_n=D(0),
        overturning_moment_n_m=D(400), prying_arm_a_m=D("0.02"), load_arm_b_m=D(0))
    assert float(r.max_bolt_force_n) == 4000.0
    with pytest.raises(ControlError):  # brazo a nulo
        bolted_joint_prying(bolt_offsets_m=(D("0.05"),), axial_force_n=D(100),
                            overturning_moment_n_m=D(0), prying_arm_a_m=D(0),
                            load_arm_b_m=D("0.05"))


def test_shell_buckling_clasico_y_dominio():
    sigma = axial_shell_buckling_stress_pa(
        youngs_modulus_pa=D("200e9"), poisson_ratio=D("0.3"),
        thickness_m=D("0.002"), radius_m=D(1))
    expected = 200e9 * 0.002 / (1.0 * math.sqrt(3 * (1 - 0.3**2)))
    assert abs(float(sigma) / expected - 1) < 1e-12
    assert abs(float(sigma) / (0.605 * 200e9 * 0.002) - 1) < 0.002
    reduced = axial_shell_buckling_stress_pa(
        youngs_modulus_pa=D("200e9"), poisson_ratio=D("0.3"),
        thickness_m=D("0.002"), radius_m=D(1),
        knockdown_factor=D("0.75"))
    assert abs(float(reduced) / float(sigma) - 0.75) < 1e-12
    with pytest.raises(ControlError):
        axial_shell_buckling_stress_pa(
            youngs_modulus_pa=D("200e9"), poisson_ratio=D("0.5"),
            thickness_m=D("0.002"), radius_m=D(1))
    with pytest.raises(ControlError):
        axial_shell_buckling_stress_pa(
            youngs_modulus_pa=D("200e9"), poisson_ratio=D("0.3"),
            thickness_m=D("0.002"), radius_m=D(1),
            knockdown_factor=D("1.5"))