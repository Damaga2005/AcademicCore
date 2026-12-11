# SPDX-License-Identifier: MIT
"""Fatiga espectral (rainflow/Miner) y FEM de viga/triángulo CST contra soluciones analíticas."""

from __future__ import annotations

import math
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.orbital import advanced_orbit as AO


def _cycles_as_tuples(cycles):
    return sorted((float(c.range_value), float(c.mean_value), float(c.count)) for c in cycles)


def test_rainflow_casos_derivados_a_mano():
    # Ciclo interior 5↔8 + ciclo exterior 0↔10 en dos mitades.
    got = _cycles_as_tuples(AO.rainflow_cycles((0, 10, 5, 8, 0)))
    assert got == [(3.0, 6.5, 1.0), (10.0, 5.0, 0.5), (10.0, 5.0, 0.5)]
    # Picos senoidales: todo mitades de rango 20, equivalentes a 2 ciclos.
    got2 = AO.rainflow_cycles((-10, 10, -10, 10, -10))
    assert len(got2) == 4
    assert all(float(c.range_value) == 20.0 and float(c.count) == 0.5 for c in got2)
    assert sum(float(c.count) for c in got2) == 2.0
    # Monótona: un solo medio ciclo residual.
    got3 = AO.rainflow_cycles((0, 5, 10))
    assert _cycles_as_tuples(got3) == [(10.0, 5.0, 0.5)]
    # Invariante de daño: Σ count·range se conserva frente a recorrido total de
    # ida y vuelta en una serie simétrica cerrada.
    series = (0, 10, 0, 10, 0)
    total = sum(float(c.count) * float(c.range_value) for c in AO.rainflow_cycles(series))
    assert abs(total - 20.0) < 1e-12


def test_rainflow_miner_encadenado():
    res = AO.rainflow_miner_damage(series=(D(0), D(200), D(0)),
                                   coefficient_a_mpa=D(1000), exponent_b=D("-0.1"))
    # Un ciclo equivalente de rango 200 (σa=100) -> N=(0.1)^-10 = 1e10, D=1e-10.
    assert abs(float(res.damage) / 1e-10 - 1) < 1e-9


def test_fem_viga_voladizo_y_biapoyada():
    e_mod, inertia, length = D("200E9"), D("0.0001"), D(2)
    ei = 200e9 * 1e-4
    cant = AO.fem_beam_analysis(
        elements=((e_mod, inertia, length),),
        nodal_loads=((D(0), D(0)), (D(-1000), D(0))),
        supports=((True, True), (False, False)))
    exp_tip = -1000 * 2.0 ** 3 / (3 * ei)
    exp_rot = -1000 * 2.0 ** 2 / (2 * ei)
    assert abs(float(cant.displacements_m[1]) / exp_tip - 1) < 1e-12
    assert abs(float(cant.rotations_rad[1]) / exp_rot - 1) < 1e-12
    assert abs(float(cant.element_end_moments_n_m[0][0]) - 2000.0) < 1e-6
    assert abs(float(cant.reactions[0]) - 1000.0) < 1e-6
    # Biapoyada con carga central (2 elementos), δ = PL³/(48EI), Mmax = PL/4.
    total_l = 2.0
    ss = AO.fem_beam_analysis(
        elements=((e_mod, inertia, D(1)), (e_mod, inertia, D(1))),
        nodal_loads=((D(0), D(0)), (D(-1000), D(0)), (D(0), D(0))),
        supports=((True, False), (False, False), (True, False)))
    exp_mid = -1000 * total_l ** 3 / (48 * ei)
    assert abs(float(ss.displacements_m[1]) / exp_mid - 1) < 1e-9
    sig = AO.beam_max_bending_stress_pa(ss, extreme_fiber_m=D("0.05"), inertia_m4=inertia)
    assert abs(float(sig) - (1000 * total_l / 4) * 0.05 / 1e-4) < 1e-3
    with pytest.raises(ControlError):
        AO.fem_beam_analysis(elements=((e_mod, inertia, length),),
                             nodal_loads=((D(0), D(0)),),
                             supports=((True, True), (False, False)))


def test_fem_cst_patch_tension_uniforme():
    # Placa 2×1, dos triángulos CST, tracción uniforme P: estado σx = P/(Wt) exacto.
    nodes = ((D(0), D(0)), (D(2), D(0)), (D(2), D(1)), (D(0), D(1)))
    elements = ((0, 1, 2), (0, 2, 3))
    forces = ((D(0), D(0)), (D(50000), D(0)), (D(50000), D(0)), (D(0), D(0)))
    out = AO.fem_triangles_plane_stress(
        nodes=nodes, elements=elements, thickness_m=D("0.01"),
        youngs_modulus_pa=D("70E9"), poisson_ratio=D("0.33"),
        nodal_forces_n=forces, fixed_dofs=((0, 0), (0, 1), (3, 0)))
    exp_sx = 100000 / (1.0 * 0.01)
    for stress in out.element_stresses_pa:
        assert abs(float(stress[0]) / exp_sx - 1) < 1e-9
        assert abs(float(stress[1])) < 1e-3
        assert abs(float(stress[2])) < 1e-3
    exp_ux = exp_sx / 70e9 * 2.0
    assert abs(float(out.displacements_m[1][0]) / exp_ux - 1) < 1e-9
    exp_uy = -0.33 * (exp_sx / 70e9) * 1.0
    assert abs(float(out.displacements_m[2][1]) / exp_uy - 1) < 1e-9
    total_rx = sum(float(out.reactions_n[2 * i]) for i in range(4))
    assert abs(total_rx + 100000) < 1e-6