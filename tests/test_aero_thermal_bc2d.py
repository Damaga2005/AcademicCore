# SPDX-License-Identifier: MIT
"""BC de convección/radiación en placa 2D (capa 89, AE-THM-001).

Oráculos: parche uniforme en equilibrio exacto (convección y radiación
a 350 K sin Dirichlet ni generación), balance global de energía
Σreacciones + generación = conv_out + rad_out calculado desde las
temperaturas del resultado, y equilibrio transitorio→estacionario con
convección.
"""

from __future__ import annotations

from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.orbital.advanced_orbit import (
    fem_thermal_plate_2d,
    fem_thermal_plate_2d_transient,
)

KW = dict(nx=4, ny=3, dx_m=D("0.25"), dy_m=D("0.25"),
          conductivity_w_mk=D(200), thickness_m=D("0.01"))
SIGMA = 5.670374419e-8


def _area(i, j):
    return 0.25 * (0.5 if i in (0, 4) else 1.0) \
        * 0.25 * (0.5 if j in (0, 3) else 1.0)


def test_parche_uniforme_conv_y_rad():
    conv = tuple((i, j, D(10), D(350)) for i in range(5) for j in range(4))
    r = fem_thermal_plate_2d(**KW, convection_bc=conv)
    for row in r.temperatures_k:
        assert all(abs(float(v) - 350.0) < 1e-9 for v in row)
    rad = tuple((i, j, D("0.9"), D(350)) for i in range(5) for j in range(4))
    g = fem_thermal_plate_2d(**KW, radiation_bc=rad)
    for row in g.temperatures_k:
        assert all(abs(float(v) - 350.0) < 1e-9 for v in row)


def test_balance_energia_bc():
    dirs = tuple((0, j, D(300)) for j in range(4))
    conv = tuple((4, j, D(50), D(300)) for j in range(4))
    rad = tuple((i, 3, D("0.9"), D(300)) for i in range(5))
    r = fem_thermal_plate_2d(**KW, dirichlet_temperatures_k=dirs,
                             convection_bc=conv, radiation_bc=rad,
                             volumetric_heat_w_m3=D(1000))
    temps = [[float(v) for v in row] for row in r.temperatures_k]
    conv_out = sum(50.0 * _area(4, j) * (temps[j][4] - 300.0)
                   for j in range(4))
    rad_out = sum(0.9 * SIGMA * _area(i, 3) * (temps[3][i] ** 4 - 300.0**4)
                  for i in range(5))
    assert float(r.total_generated_w) == pytest.approx(7.5, rel=1e-15)
    assert float(r.total_reaction_w) + 7.5 == pytest.approx(
        conv_out + rad_out, abs=1e-6)


def test_transitorio_conv_equilibrio():
    dirs = tuple((0, j, D(300)) for j in range(4))
    conv = tuple((4, j, D(50), D(300)) for j in range(4))
    init = tuple(tuple(D(350) for _ in range(5)) for _ in range(4))
    steady = fem_thermal_plate_2d(**KW, dirichlet_temperatures_k=dirs,
                                  convection_bc=conv)
    trans = fem_thermal_plate_2d_transient(
        **KW, density_kg_m3=D(2700), specific_heat_j_kg_k=D(900),
        initial_temperatures_k=init, dirichlet_temperatures_k=dirs,
        convection_bc=conv, duration_s=D(40000), step_s=D(200))
    err = max(abs(float(trans.temperatures_k[j][i])
                  - float(steady.temperatures_k[j][i]))
              for j in range(4) for i in range(5))
    assert err < 1e-5


def test_dominio_bc():
    with pytest.raises(ControlError):
        fem_thermal_plate_2d(**KW, convection_bc=((0, 0, D(1), D(300)),
                                                  (0, 0, D(1), D(300))))
    with pytest.raises(ControlError):
        fem_thermal_plate_2d(**KW, radiation_bc=((0, 0, D("1.5"), D(300)),))
    with pytest.raises(ControlError):
        fem_thermal_plate_2d(**KW, convection_bc=((9, 0, D(1), D(300)),))