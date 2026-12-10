# SPDX-License-Identifier: MIT
"""Octava capa: hexadros 3D, térmico transitorio, tornillos a tracción y placa Mindlin,
contra soluciones analíticas cerradas (patch, Fourier, Navier, Timoshenko)."""

from __future__ import annotations

import math
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.orbital import advanced_orbit as AO


def test_hex_patch_tension_uniaxial():
    # Bloque 2×1×1, cara x=0 empotrada en x (y nodos extra para sólidos), tracción en x=2.
    nodes = []
    for z in (0, 1):
        for y in (0, 1):
            for x in (0, 2):
                nodes.append((D(x), D(y), D(z)))
    # Orden local: (-,-,-),(+,-,-),(+,+,-),(-,+,-),(-,-,+),(+,-,+),(+,+,+),(-,+,+)
    # Nuestros nodos: 0:(0,0,0) 1:(2,0,0) 2:(0,1,0) 3:(2,1,0) 4:(0,0,1) 5:(2,0,1) 6:(0,1,1) 7:(2,1,1)
    elements = ((0, 1, 3, 2, 4, 5, 7, 6),)
    forces = tuple((D(25000) if x == 2 else D(0), D(0), D(0)) for x, y, z in nodes)
    fixed_dofs = [(0, 0), (2, 0), (4, 0), (6, 0), (0, 1), (0, 2), (1, 2)]
    out = AO.fem_hex_plane(nodes=nodes, elements=elements,
                           youngs_modulus_pa=D("70E9"), poisson_ratio=D("0.33"),
                           nodal_forces_n=forces, fixed_dofs=fixed_dofs)
    exp_sx = 100000.0
    stress = out.element_stresses_pa[0]
    assert abs(float(stress[0]) / exp_sx - 1) < 1e-9
    for extra in stress[1:]:
        assert abs(float(extra)) < 1e-3 * exp_sx
    exp_ux = exp_sx / 70e9 * 2.0
    assert abs(float(out.displacements_m[1][0]) / exp_ux - 1) < 1e-9


def test_termico_transitorio_contra_fourier():
    # Barra L=1, extremos 0 °C, inicial uniforme 100 °C; solución serie de Fourier.
    n_nodes = 11
    length = 1.0
    dx = length / (n_nodes - 1)
    k_cond, area = 50.0, 0.001
    rho_c = 2700.0 * 900.0
    alpha = k_cond / rho_c
    duration = 2000.0
    out = AO.fem_thermal_bar_transient(
        elements=tuple((D(50), D("0.001"), D(str(dx))) for _ in range(n_nodes - 1)),
        nodal_heat_sources_w=tuple(D(0) for _ in range(n_nodes)),
        initial_temperatures_k=tuple(D(100) for _ in range(n_nodes)),
        fixed_temperatures_k=((0, D(0)), (n_nodes - 1, D(0))),
        duration_s=D(2000), step_s=D(20),
        density_kg_m3=D(2700), specific_heat_j_kg_k=D(900))

    def fourier(x, t):
        total = 0.0
        n = 1
        while n < 400:
            if n % 2 == 1:
                total += (4 * 100 / (n * math.pi)) * math.sin(n * math.pi * x / length) \
                    * math.exp(-alpha * (n * math.pi / length) ** 2 * t)
            n += 1
        return total

    for node in (2, 5, 8):
        x = node * dx
        exp_t = fourier(x, duration)
        assert abs(float(out.temperatures_k[node]) - exp_t) < 0.02 * max(1.0, abs(exp_t)) + 0.05


def test_tornillos_traccion_excentrica():
    grp = AO.bolted_joint_tension_group(bolt_offsets_m=(D("-0.03"), D("-0.01"), D("0.01"), D("0.03")),
                                        axial_force_n=4000, overturning_moment_n_m=2000)
    # Σy² = 900+100+100+900=2000 (mm² en m: 0.002); F = 1000 ± 2000·y/0.002
    exp = [1000 - 2000 * 0.03 / 0.002, 1000 - 2000 * 0.01 / 0.002,
           1000 + 2000 * 0.01 / 0.002, 1000 + 2000 * 0.03 / 0.002]
    for got, exp_f in zip(grp.bolt_forces_n, exp):
        assert abs(float(got) - exp_f) < 1e-6 * abs(exp_f)
    assert abs(float(AO.bolt_bearing_stress_pa(force_n=D(1000), bolt_diameter_m=D("0.01"),
                                               plate_thickness_m=D("0.005"))) - 2e7) < 1e-3


def _grid_mesh(nx, ny, lx, ly):
    nodes = []
    index = {}
    for j in range(ny + 1):
        for i in range(nx + 1):
            index[(i, j)] = len(nodes)
            nodes.append((D(str(lx * i / nx)), D(str(ly * j / ny))))
    elements = []
    for j in range(ny):
        for i in range(nx):
            elements.append((index[(i, j)], index[(i + 1, j)], index[(i + 1, j + 1)],
                             index[(i, j + 1)]))
    return nodes, elements, index


def test_placa_mindlin_biapoyada_uniforme():
    nx = ny = 4
    a = b_size = 10.0
    thick, e_mod, nu, q = 0.2, 70e9, 0.3, 10000.0
    nodes, elements, index = _grid_mesh(nx, ny, a, b_size)
    fixed = []
    for (i, j), node in index.items():
        if i in (0, nx) or j in (0, ny):
            fixed.append((node, 0))  # w=0 en todo el borde (SS)
    out = AO.fem_plate_mindlin(
        nodes=nodes, elements=elements, thickness_m=D("0.2"),
        youngs_modulus_pa=D("70E9"), poisson_ratio=D("0.3"),
        nodal_loads=tuple((D(0), D(0), D(0)) for _ in nodes),
        uniform_pressure_pa=D(10000), fixed_dofs=tuple(fixed))
    d_plate = e_mod * thick ** 3 / (12 * (1 - nu ** 2))
    w_kirchhoff = 0.00406 * q * a ** 4 / d_plate
    w_center = float(out.displacements[index[(2, 2)]][0])
    assert w_center > 0
    assert abs(w_center / w_kirchhoff - 1) < 0.12


def test_placa_mindlin_voladizo_tira():
    # Tira ancha en voladizo: punta ~ viga de Timoshenko (flexión + cortante).
    nx, ny = 8, 2
    length, width, thick, e_mod, nu = 10.0, 2.0, 0.2, 70e9, 0.3
    nodes, elements, index = _grid_mesh(nx, ny, length, width)
    loads = [(D(0), D(0), D(0))] * len(nodes)
    loads = list(loads)
    total_p = 1000.0
    tip_nodes = [index[(nx, j)] for j in range(ny + 1)]
    for node in tip_nodes:
        fz, mx, my = loads[node]
        loads[node] = (D(str(total_p / len(tip_nodes))), mx, my)
    fixed = [node for (i, j), node in index.items() if i == 0]
    out = AO.fem_plate_mindlin(
        nodes=nodes, elements=elements, thickness_m=D("0.2"),
        youngs_modulus_pa=D("70E9"), poisson_ratio=D("0.3"),
        nodal_loads=tuple(loads), fixed_nodes=tuple(fixed))
    inertia = width * thick ** 3 / 12
    g_shear = e_mod / (2 * (1 + nu))
    exp_tip = total_p * length ** 3 / (3 * e_mod * inertia) \
        + total_p * length / ((5 / 6) * g_shear * width * thick)
    w_tip = float(out.displacements[index[(nx, 1)]][0])
    assert w_tip > 0
    assert abs(w_tip / exp_tip - 1) < 0.08