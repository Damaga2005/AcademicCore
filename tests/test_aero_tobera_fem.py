# SPDX-License-Identifier: MIT
"""Contorno bell (Huzel-Rao declarado), FEM de barra, pandeo de placa y precarga.

Oráculos: relación área-Mach float (brentq), identidades geométricas del contorno y
soluciones analíticas de barra (PL/EA por tramos)."""

from __future__ import annotations

import math
from decimal import Decimal as D

import pytest
from scipy.optimize import brentq

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.orbital import advanced_orbit as AO
from academic_core.domain.circuits.orbital.nozzle_contour import (
    area_mach_ratio,
    bell_nozzle_contour,
    contour_axial_length_m,
    contour_wall_length_m,
    mach_from_area_ratio,
)


def _area_mach_float(m, g):
    return (1 / m) * ((2 / (g + 1)) * (1 + (g - 1) / 2 * m * m)) ** ((g + 1) / (2 * (g - 1)))


def test_area_mach_inversion():
    for eps, g in ((10.0, 1.2), (4.0, 1.4), (100.0, 1.25)):
        m = mach_from_area_ratio(area_ratio=D(str(eps)), gamma=D(str(g)))
        m_exp = brentq(lambda mm: _area_mach_float(mm, g) - eps, 1.0, 20.0, xtol=1e-14)
        assert abs(float(m) - m_exp) < 1e-9
        assert abs(float(area_mach_ratio(mach=m, gamma=D(str(g)))) - eps) < 1e-9 * eps


def test_bell_contour_geometria():
    rt = 0.05
    eps = 10.0
    c = bell_nozzle_contour(throat_radius_m=D("0.05"), expansion_ratio=D(10),
                            gamma=D("1.2"))
    assert abs(float(c.exit_radius_m) - rt * math.sqrt(eps)) < 1e-15
    assert abs(float(c.bell_length_m) - 0.8 * float(c.cone_length_m)) < 1e-12
    assert abs(float(contour_axial_length_m(c)) - float(c.bell_length_m)) < 1e-12
    pts = [(float(x), float(y)) for x, y in c.points]
    assert abs(pts[0][0]) < 1e-15 and abs(pts[0][1] - rt) < 1e-15
    assert abs(pts[-1][1] - rt * math.sqrt(eps)) < 1e-12
    ys = [p[1] for p in pts]
    assert all(b >= a - 1e-15 for a, b in zip(ys, ys[1:]))  # radio monótono
    xs = [p[0] for p in pts]
    assert all(b > a for a, b in zip(xs, xs[1:]))
    # Tangente de salida casi axial (Hermite con pendiente cero en la salida).
    slope_last = (pts[-1][1] - pts[-2][1]) / (pts[-1][0] - pts[-2][0])
    assert abs(slope_last) < 0.1
    wall = float(contour_wall_length_m(c))
    axial = float(contour_axial_length_m(c))
    assert axial < wall < 1.3 * axial
    assert abs(float(c.divergence_factor_cone) - (1 + math.cos(math.radians(15))) / 2) < 1e-12
    m_exp = brentq(lambda mm: _area_mach_float(mm, 1.2) - eps, 1.0, 20.0, xtol=1e-14)
    assert abs(float(c.exit_mach) - m_exp) < 1e-9


def test_bell_contour_dominio():
    with pytest.raises(ControlError):
        bell_nozzle_contour(throat_radius_m=D("0.05"), expansion_ratio=D("0.5"), gamma=D("1.2"))
    with pytest.raises(ControlError):
        bell_nozzle_contour(throat_radius_m=D("0.05"), expansion_ratio=D(10), gamma=D(1))


def test_fem_barra():
    # Un elemento: δ = PL/EA, σ = P/A, reacción −P.
    out = AO.fem_bar_analysis(elements=((D("200E9"), D("0.001"), D(1)),),
                              nodal_forces_n=(D(0), D(10000)), fixed_nodes=(0,))
    assert abs(float(out.displacements_m[1]) - 10000 * 1.0 / (200e9 * 0.001)) < 1e-15
    assert abs(float(out.element_stresses_pa[0]) - 1e7) < 1e-3
    assert abs(float(out.reactions_n[0]) + 10000) < 1e-6
    # Dos elementos en escalón: desplazamiento acumulado por tramos.
    out2 = AO.fem_bar_analysis(
        elements=((D("200E9"), D("0.001"), D(1)), (D("200E9"), D("0.002"), D(2))),
        nodal_forces_n=(D(0), D(0), D(10000)), fixed_nodes=(0,))
    d1 = 10000 * 1.0 / (200e9 * 0.001)
    d2 = d1 + 10000 * 2.0 / (200e9 * 0.002)
    assert abs(float(out2.displacements_m[1]) - d1) < 1e-15
    assert abs(float(out2.displacements_m[2]) - d2) < 1e-15
    assert abs(float(out2.element_stresses_pa[0]) - 1e7) < 1e-3
    assert abs(float(out2.element_stresses_pa[1]) - 5e6) < 1e-3
    total_reaction = sum(float(r) for r in out2.reactions_n)
    assert abs(total_reaction + 10000) < 1e-6


def test_placa_y_tornillo():
    sig = AO.plate_buckling_stress_pa(youngs_modulus_pa=D("70E9"), poisson_ratio=D("0.33"),
                                      thickness_m=D("0.002"), width_m=D(1))
    exp = 4 * math.pi ** 2 * 70e9 / (12 * (1 - 0.33 ** 2)) * (0.002) ** 2
    assert abs(float(sig) / exp - 1) < 1e-12
    bolt = AO.bolt_preload(tightening_torque_n_m=D(50), nominal_diameter_m=D("0.01"))
    assert abs(float(bolt.preload_n) - 50 / (0.2 * 0.01)) < 1e-9
    back = AO.bolt_preload(preload_n=bolt.preload_n, nominal_diameter_m=D("0.01"))
    assert abs(float(back.tightening_torque_n_m) - 50) < 1e-12
    with pytest.raises(ControlError):
        AO.bolt_preload(tightening_torque_n_m=D(50), preload_n=D(1000),
                        nominal_diameter_m=D("0.01"))