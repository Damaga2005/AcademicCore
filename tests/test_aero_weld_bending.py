# SPDX-License-Identifier: MIT
"""Grupo soldado con flexión fuera del plano (capa ORACULO).

Oráculo independiente: integración numérica (trapecios) de ∫ds, ∫y²ds y ∫x²ds
sobre el perímetro de la garganta y tensiones en esquina recomputadas fuera
del motor."""

from __future__ import annotations

import math
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.orbital.advanced_orbit import (
    weld_rectangular_group_bending,
)


def _numeric_sections(b, d, t, steps=4000):
    corners = [(b / 2, d / 2), (-b / 2, d / 2), (-b / 2, -d / 2), (b / 2, -d / 2)]
    a_line = ix_line = iy_line = 0.0
    for i in range(4):
        p1, p2 = corners[i], corners[(i + 1) % 4]
        seg_len = math.hypot(p2[0] - p1[0], p2[1] - p1[1])
        for k in range(steps + 1):
            x = p1[0] + (p2[0] - p1[0]) * k / steps
            y = p1[1] + (p2[1] - p1[1]) * k / steps
            w = 0.5 if k in (0, steps) else 1.0
            idx = w * seg_len / steps
            a_line += idx
            ix_line += idx * y * y
            iy_line += idx * x * x
    return t * a_line, t * ix_line, t * iy_line


def test_weld_bending_contra_integracion():
    b, d, t = 0.12, 0.08, 0.005
    force_p, mx, my = 20000.0, 3000.0, 1500.0
    r = weld_rectangular_group_bending(
        width_m=D("0.12"), depth_m=D("0.08"), throat_m=D("0.005"),
        axial_tension_n=D(20000), bending_moment_x_n_m=D(3000),
        bending_moment_y_n_m=D(1500), allowable_tensile_pa=D("90000000"))
    area_n, ix_n, iy_n = _numeric_sections(b, d, t)
    assert abs(float(r.throat_area_m2) / area_n - 1) < 1e-6
    sigmas = []
    for sx in (1, -1):
        for sy in (1, -1):
            sigmas.append(force_p / area_n + mx * (sy * d / 2) / ix_n
                          + my * (sx * b / 2) / iy_n)
    assert abs(float(r.max_tensile_stress_pa) / max(sigmas) - 1) < 1e-6
    assert abs(float(r.max_compressive_stress_pa) / min(sigmas) - 1) < 1e-6
    # El oráculo numérico (trapecios) difiere ~2e-8 en utilización: tol. 1e-6.
    assert abs(float(r.utilization) - max(sigmas) / 90e6) < 1e-6
    assert abs(float(r.section_modulus_x_m3) / (ix_n / (d / 2)) - 1) < 1e-6


def test_weld_bending_casos_limite():
    # Solo axil: uniforme en toda la garganta.
    r = weld_rectangular_group_bending(width_m=D("0.1"), depth_m=D("0.1"),
                                       throat_m=D("0.004"), axial_tension_n=D(8000))
    expected = 8000.0 / (0.004 * 0.4)
    assert abs(float(r.max_tensile_stress_pa) / expected - 1) < 1e-12
    assert abs(float(r.max_compressive_stress_pa) / expected - 1) < 1e-12
    # Solo momento Mx: tracción y compresión simétricas ±M·(d/2)/Ix.
    r = weld_rectangular_group_bending(width_m=D("0.1"), depth_m=D("0.1"),
                                       throat_m=D("0.004"),
                                       bending_moment_x_n_m=D(1000))
    assert float(r.max_tensile_stress_pa) == -float(r.max_compressive_stress_pa)
    assert float(r.max_tensile_stress_pa) > 0
    with pytest.raises(ControlError):
        weld_rectangular_group_bending(width_m=D("0.1"), depth_m=D("0.1"),
                                       throat_m=D(0), axial_tension_n=D(1000))