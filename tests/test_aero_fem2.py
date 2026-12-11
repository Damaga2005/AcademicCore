# SPDX-License-Identifier: MIT
"""FEM viga con carga distribuida, Q4 de tensiones planas y conducción térmica 1D,
contra soluciones analíticas cerradas."""

from __future__ import annotations

import math
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.orbital import advanced_orbit as AO


def test_viga_carga_uniforme_voladizo():
    e_mod, inertia = D("200E9"), D("0.0001")
    ei = 200e9 * 1e-4
    w = 1000.0
    for n_elem, elem_len in ((1, D(2)), (4, D("0.5"))):
        out = AO.fem_beam_analysis(
            elements=tuple((e_mod, inertia, elem_len) for _ in range(n_elem)),
            nodal_loads=tuple((D(0), D(0)) for _ in range(n_elem + 1)),
            supports=((True, True),) + ((False, False),) * n_elem,
            element_uniform_loads_n_m=tuple(D(-1000) for _ in range(n_elem)))
        exp_tip = -w * 2.0 ** 4 / (8 * ei)
        assert abs(float(out.displacements_m[-1]) / exp_tip - 1) < 1e-9
        # Momento en el empotramiento: wL²/2 en magnitud.
        assert abs(abs(float(out.element_end_moments_n_m[0][0])) - w * 4 / 2) < 1e-6


def test_viga_carga_uniforme_biapoyada():
    e_mod, inertia = D("200E9"), D("0.0001")
    ei = 200e9 * 1e-4
    out = AO.fem_beam_analysis(
        elements=((e_mod, inertia, D(1)), (e_mod, inertia, D(1))),
        nodal_loads=((D(0), D(0)), (D(0), D(0)), (D(0), D(0))),
        supports=((True, False), (False, False), (True, False)),
        element_uniform_loads_n_m=(D(-1000), D(-1000)))
    exp_mid = -5 * 1000 * 2.0 ** 4 / (384 * ei)
    assert abs(float(out.displacements_m[1]) / exp_mid - 1) < 1e-9
    # Reacciones verticales wL/2 y momento en apoyos ≈ 0.
    assert abs(abs(float(out.reactions[0])) - 1000.0) < 1e-6
    assert abs(abs(float(out.reactions[4])) - 1000.0) < 1e-6
    assert abs(float(out.element_end_moments_n_m[0][0])) < 1e-6
    assert abs(float(out.element_end_moments_n_m[1][1])) < 1e-6


def test_q4_patch_tension_uniforme():
    nodes = ((D(0), D(0)), (D(2), D(0)), (D(2), D(1)), (D(0), D(1)))
    forces = ((D(0), D(0)), (D(50000), D(0)), (D(50000), D(0)), (D(0), D(0)))
    out = AO.fem_quads_plane_stress(
        nodes=nodes, elements=((0, 1, 2, 3),), thickness_m=D("0.01"),
        youngs_modulus_pa=D("70E9"), poisson_ratio=D("0.33"),
        nodal_forces_n=forces, fixed_dofs=((0, 0), (0, 1), (3, 0)))
    exp_sx = 100000 / (1.0 * 0.01)
    stress = out.element_stresses_pa[0]
    assert abs(float(stress[0]) / exp_sx - 1) < 1e-9
    assert abs(float(stress[1])) < 1e-3
    assert abs(float(stress[2])) < 1e-3
    exp_ux = exp_sx / 70e9 * 2.0
    assert abs(float(out.displacements_m[1][0]) / exp_ux - 1) < 1e-9
    exp_uy = -0.33 * (exp_sx / 70e9)
    assert abs(float(out.displacements_m[2][1]) / exp_uy - 1) < 1e-9
    with pytest.raises(ControlError):
        AO.fem_quads_plane_stress(
            nodes=nodes, elements=((0, 1, 2, 2),), thickness_m=D("0.01"),
            youngs_modulus_pa=D("70E9"), poisson_ratio=D("0.33"),
            nodal_forces_n=forces, fixed_dofs=((0, 0), (0, 1), (3, 0)))


def test_termica_1d():
    # Perfil lineal sin fuente entre extremos fijos.
    out = AO.fem_thermal_bar_1d(
        elements=((D(50), D("0.001"), D("0.5")), (D(50), D("0.001"), D("0.5"))),
        nodal_heat_sources_w=(D(0), D(0), D(0)),
        fixed_temperatures_k=((0, D(300)), (2, D(400))))
    assert abs(float(out.temperatures_k[1]) - 350.0) < 1e-9
    assert all(abs(float(q) + 5000.0) < 1e-6 for q in out.element_heat_flux_w_m2)
    # Fuente puntual central: resistencias térmicas en serie.
    out2 = AO.fem_thermal_bar_1d(
        elements=((D(50), D("0.001"), D("0.5")), (D(50), D("0.001"), D("0.5"))),
        nodal_heat_sources_w=(D(0), D(100), D(0)),
        fixed_temperatures_k=((0, D(300)), (2, D(300))))
    assert abs(float(out2.temperatures_k[1]) - 800.0) < 1e-9
    # Convección en el extremo libre.
    out3 = AO.fem_thermal_bar_1d(
        elements=((D(50), D("0.001"), D(1)),),
        nodal_heat_sources_w=(D(0), D(0)),
        fixed_temperatures_k=((0, D(300)),),
        convection_bc=((1, D("0.1"), D(20)),))
    exp_t1 = (0.05 * 300 + 0.1 * 20) / (0.05 + 0.1)
    assert abs(float(out3.temperatures_k[1]) / exp_t1 - 1) < 1e-12