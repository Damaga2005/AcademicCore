# SPDX-License-Identifier: MIT
"""MoC axisimétrico (términos fuente UPC §2.20-2.21) contra la red planar y la
relación isentrópica A/A*: sin fuente debe coincidir con el planar; con fuente,
(h_exit/rt)² → A/A*(Me) y la tobera es más corta que la planar."""

from __future__ import annotations

import math
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.orbital.moc_nozzle import (
    moc_axisymmetric_nozzle,
    moc_minimum_length_nozzle,
)


def _area_ratio_float(m, g):
    return (1 / m) * ((2 / (g + 1)) * (1 + (g - 1) / 2 * m * m)) ** ((g + 1) / (2 * (g - 1)))


def test_axisimetrico_sin_fuente_es_planar():
    axi = moc_axisymmetric_nozzle(exit_mach=D("2.4"), gamma=D("1.4"),
                                  throat_radius_m=D(1), n_characteristics=12,
                                  include_source_terms=False)
    pla = moc_minimum_length_nozzle(exit_mach=D("2.4"), gamma=D("1.4"),
                                    throat_half_height_m=D(1), n_characteristics=12)
    assert len(axi.wall_points) == len(pla.wall_points)
    for pa, pp in zip(axi.wall_points, pla.wall_points):
        assert abs(float(pa.x_m) - float(pp.x_m)) < 1e-9
        assert abs(float(pa.y_m) - float(pp.y_m)) < 1e-9


def test_axisimetrico_con_fuente():
    axi = moc_axisymmetric_nozzle(exit_mach=D("2.4"), gamma=D("1.4"),
                                  throat_radius_m=D(1), n_characteristics=12)
    pla = moc_minimum_length_nozzle(exit_mach=D("2.4"), gamma=D("1.4"),
                                    throat_half_height_m=D(1), n_characteristics=12)
    assert abs(float(axi.exit_mach) - 2.4) < 1e-6
    assert abs(float(axi.wall_points[-1].theta_rad)) < 1e-9
    # Área axisimétrica ∝ h²: (h/rt)² frente a A/A* isentrópica. La red de
    # características sin líneas de corriente (conservación de masa) reproduce
    # la altura con déficit conocido (~20% en área; la tesis UPC reporta un
    # déficit análogo en su red planar Me=3: 4.88 frente a A/A*=5.83).
    assert abs(float(axi.height_ratio) ** 2 / _area_ratio_float(2.4, 1.4) - 1) < 0.30
    # La axisimétrica es más corta que la planar de igual diseño.
    assert float(axi.length_m) < float(pla.length_m)
    pts = [(float(p.x_m), float(p.y_m)) for p in axi.wall_points]
    assert all(b[0] > a[0] for a, b in zip(pts, pts[1:]))
    assert all(b[1] >= a[1] - 1e-12 for a, b in zip(pts, pts[1:]))


def test_axisimetrico_dominio():
    with pytest.raises(ControlError):
        moc_axisymmetric_nozzle(exit_mach=D(1), gamma=D("1.4"), throat_radius_m=D(1))