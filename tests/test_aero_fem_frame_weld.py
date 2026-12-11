# SPDX-License-Identifier: MIT
"""Pórtico espacial 3D y grupo soldado rectangular (capa ORACULO).

Oráculos independientes: soluciones analíticas de voladizo (PL³/3EI en ambos
planos con Iy≠Iz, TL/GJ, PL/EA) y elemento inclinado con fallback de
referencia; para la soldadura, integración numérica por trapecios del momento
polar del perímetro y tensiones en esquina recomputadas fuera del motor."""

from __future__ import annotations

import math
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.orbital.advanced_orbit import (
    fem_frame3d_analysis,
    weld_rectangular_group,
)

E = D("200e9")
G = D("77e9")
A_SECT = D("0.002")
IY = D("8e-6")
IZ = D("20e-6")
J_TORS = D("12e-6")


def _cantilever(loads_tip, nodes=((0, 0, 0), (2, 0, 0)), pairs=((0, 1),)):
    elements = tuple((i, j, E, G, A_SECT, IY, IZ, J_TORS) for i, j in pairs)
    nodal_loads = [(0, 0, 0, 0, 0, 0)] * len(nodes)
    nodal_loads[-1] = loads_tip
    supports = [(True,) * 6] + [(False,) * 6] * (len(nodes) - 1)
    return fem_frame3d_analysis(
        nodes=nodes, elements=elements, nodal_loads_n_m=nodal_loads,
        supports=supports)


def _rel(got, expected, tol=1e-9):
    assert abs(got - expected) <= tol * abs(expected), (got, expected)


def test_frame_voladizo_axial_torsion_y_doble_flexion():
    Ef, Gf, Iy, Iz, Jf, Af, L, P = 200e9, 77e9, 8e-6, 20e-6, 12e-6, 0.002, 2.0, 1000.0
    # Flexión en el plano XY (I_z): v y θz en punta; reacción y momento en base.
    r = _cantilever((0, -1000, 0, 0, 0, 0))
    u = r.displacements[-1]
    _rel(float(u[1]), -P * L**3 / (3 * Ef * Iz))
    _rel(float(u[5]), -P * L**2 / (2 * Ef * Iz))
    assert float(r.reactions[1]) == pytest.approx(1000.0, rel=1e-12)
    assert float(r.reactions[5]) == pytest.approx(2000.0, rel=1e-12)
    # Fuerzas locales de extremo (elemento alineado con X: locales = globales).
    f = r.element_end_forces_local[0]
    assert float(f[1]) == pytest.approx(1000.0, rel=1e-9)
    assert float(f[5]) == pytest.approx(2000.0, rel=1e-9)
    assert float(f[7]) == pytest.approx(-1000.0, rel=1e-9)
    assert float(f[11]) == pytest.approx(0.0, abs=1e-6)
    # Flexión en el plano XZ (I_y): w y θy (signo θy = −dw/dx).
    r = _cantilever((0, 0, -1000, 0, 0, 0))
    u = r.displacements[-1]
    _rel(float(u[2]), -P * L**3 / (3 * Ef * Iy))
    _rel(float(u[4]), P * L**2 / (2 * Ef * Iy))
    # Torsión y axil.
    r = _cantilever((0, 0, 0, 500, 0, 0))
    _rel(float(r.displacements[-1][3]), 500.0 * L / (Gf * Jf))
    r = _cantilever((-1000, 0, 0, 0, 0, 0))
    _rel(float(r.displacements[-1][0]), -P * L / (Ef * Af))


def test_frame_dos_elementos_y_eje_inclinado():
    Ef, Iy, L, P = 200e9, 8e-6, 2.0, 1000.0
    r = _cantilever((0, -1000, 0, 0, 0, 0),
                    nodes=((0, 0, 0), (1, 0, 0), (2, 0, 0)), pairs=((0, 1), (1, 2)))
    _rel(float(r.displacements[-1][1]), -P * L**3 / (3 * Ef * 20e-6))
    # Elemento en Y: la referencia Y es paralela y debe saltar a Z; Fx global es
    # la dirección local z, así que manda Iy y no hay acoplamiento a uy/uz.
    r = _cantilever((-1000, 0, 0, 0, 0, 0),
                    nodes=((0, 0, 0), (0, 2, 0)), pairs=((0, 1),))
    u = r.displacements[-1]
    _rel(float(u[0]), -P * L**3 / (3 * Ef * Iy))
    assert float(u[1]) == 0.0
    assert float(u[2]) == 0.0


def _weld_numeric_oracle(b, d, t, force_y, moment_z, steps=4000):
    corners = [(b / 2, d / 2), (-b / 2, d / 2), (-b / 2, -d / 2), (b / 2, -d / 2)]

    def seg_j(p1, p2):
        total = 0.0
        seg_len = math.hypot(p2[0] - p1[0], p2[1] - p1[1])
        for i in range(steps + 1):
            x = p1[0] + (p2[0] - p1[0]) * i / steps
            y = p1[1] + (p2[1] - p1[1]) * i / steps
            weight = 0.5 if i in (0, steps) else 1.0
            total += weight * (x * x + y * y)
        return total * seg_len / steps

    j_polar = t * sum(seg_j(corners[i], corners[(i + 1) % 4]) for i in range(4))
    tau_direct = force_y / (t * 2 * (b + d))
    best = 0.0
    for x, y in corners:
        tau_x = -moment_z * y / j_polar
        tau_y = moment_z * x / j_polar + tau_direct
        best = max(best, math.hypot(tau_x, tau_y))
    return j_polar, tau_direct, best


def test_weld_contra_integracion_numerica():
    b, d, t, force_y, moment = 0.1, 0.08, 0.004, 10000.0, 800.0
    w = weld_rectangular_group(width_m=D("0.1"), depth_m=D("0.08"),
                               throat_m=D("0.004"), shear_force_n=D(10000),
                               in_plane_moment_n_m=D(800))
    j_num, tau_d_num, max_num = _weld_numeric_oracle(b, d, t, force_y, moment)
    assert abs(float(w.polar_moment_m4) / j_num - 1) < 1e-6
    assert abs(float(w.direct_shear_pa) / tau_d_num - 1) < 1e-12
    assert abs(float(w.max_shear_pa) / max_num - 1) < 1e-6
    assert (float(w.critical_point_m[0]), float(w.critical_point_m[1])) == (0.05, 0.04)
    assert w.utilization is None
    # Admisible el doble de la máxima: utilización 0,5 (ruta de división).
    w2 = weld_rectangular_group(
        width_m=D("0.1"), depth_m=D("0.08"), throat_m=D("0.004"),
        shear_force_n=D(10000), in_plane_moment_n_m=D(800),
        allowable_shear_pa=D(str(2 * float(w.max_shear_pa))))
    assert abs(float(w2.utilization) - 0.5) < 1e-9


def test_weld_cortante_puro():
    w = weld_rectangular_group(width_m=D("0.1"), depth_m=D("0.08"),
                               throat_m=D("0.004"), shear_force_n=D(10000),
                               in_plane_moment_n_m=D(0))
    expected = 10000.0 / (0.004 * 2 * (0.1 + 0.08))
    assert abs(float(w.max_shear_pa) / expected - 1) < 1e-12
    assert float(w.torsional_shear_pa) == 0.0


def test_frame_weld_dominio():
    with pytest.raises(ControlError):  # elemento de longitud nula
        fem_frame3d_analysis(
            nodes=((0, 0, 0), (0, 0, 0)),
            elements=((0, 1, E, G, A_SECT, IY, IZ, J_TORS),),
            nodal_loads_n_m=((0,) * 6, (0,) * 6),
            supports=((True,) * 6, (False,) * 6))
    with pytest.raises(ControlError):  # falta un apoyo (2 nodos, 1 apoyo)
        fem_frame3d_analysis(
            nodes=((0, 0, 0), (2, 0, 0)),
            elements=((0, 1, E, G, A_SECT, IY, IZ, J_TORS),),
            nodal_loads_n_m=((0,) * 6, (0,) * 6),
            supports=((True,) * 6,))
    with pytest.raises(ControlError):  # referencia paralela al eje
        fem_frame3d_analysis(
            nodes=((0, 0, 0), (2, 0, 0)),
            elements=((0, 1, E, G, A_SECT, IY, IZ, J_TORS),),
            nodal_loads_n_m=((0,) * 6, (0, -1000, 0, 0, 0, 0)),
            supports=((True,) * 6, (False,) * 6),
            reference_directions=((1, 0, 0),))
    with pytest.raises(ControlError):  # garganta nula
        weld_rectangular_group(width_m=D("0.1"), depth_m=D("0.08"), throat_m=D(0),
                               shear_force_n=D(1000), in_plane_moment_n_m=D(0))