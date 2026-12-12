# SPDX-License-Identifier: MIT
"""Placa térmica 2D Q4 estacionaria (capa 84, AE-THM-001).

Oráculos analíticos: con lados superior/inferior adiabáticos y
Dirichlet laterales la solución es la lineal 1D exacta
T(x)=300+100x/L en todas las filas, con reacción ±150 W en los bordes
(k·t·Ly·ΔT/L); con generación uniforme y todo el borde a 350 K el
balance cierra (salida por Dirichlet = generación total) y el centro
se calienta sobre 350 K.
"""

from __future__ import annotations

import pytest
from decimal import Decimal as D

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.orbital.advanced_orbit import (
    fem_thermal_plate_2d,
)

KW = dict(nx=4, ny=3, dx_m=D("0.25"), dy_m=D("0.25"),
          conductivity_w_mk=D(200), thickness_m=D("0.01"))


def test_reduccion_1d_exacta():
    dirs = tuple((0, j, D(300)) for j in range(4)) \
        + tuple((4, j, D(400)) for j in range(4))
    r = fem_thermal_plate_2d(**KW, dirichlet_temperatures_k=dirs)
    for row in r.temperatures_k:
        assert [float(v) for v in row] == pytest.approx(
            [300.0, 325.0, 350.0, 375.0, 400.0], abs=1e-9)
    left = sum(v for (i, _j), v in r.dirichlet_reactions_w if i == 0)
    right = sum(v for (i, _j), v in r.dirichlet_reactions_w if i == 4)
    assert float(right) == pytest.approx(150.0, rel=1e-12)
    assert float(left) == pytest.approx(-150.0, rel=1e-12)
    assert abs(float(r.total_reaction_w)) < 1e-9


def test_generacion_volumetrica_balance():
    bnd = tuple((i, j, D(350)) for i in range(5) for j in range(4)
                if i in (0, 4) or j in (0, 3))
    r = fem_thermal_plate_2d(**KW, dirichlet_temperatures_k=bnd,
                             volumetric_heat_w_m3=D(1000))
    assert float(r.total_generated_w) == pytest.approx(7.5, rel=1e-15)
    assert float(r.total_reaction_w) == pytest.approx(-7.5, abs=1e-9)
    assert float(r.temperatures_k[1][2]) > 350.0
    assert float(r.temperatures_k[0][0]) == 350.0
    patch = fem_thermal_plate_2d(**KW, dirichlet_temperatures_k=bnd)
    for row in patch.temperatures_k:
        assert all(abs(float(v) - 350.0) < 1e-9 for v in row)


def test_dominio_placa():
    with pytest.raises(ControlError):
        fem_thermal_plate_2d(**{**KW, "nx": 0})
    with pytest.raises(ControlError):
        fem_thermal_plate_2d(**{**KW, "ny": 21})
    with pytest.raises(ControlError):
        fem_thermal_plate_2d(
            **KW, dirichlet_temperatures_k=((0, 0, D(300)), (0, 0, D(310))))
    with pytest.raises(ControlError):
        fem_thermal_plate_2d(**KW, dirichlet_temperatures_k=((5, 0, D(300)),))
    with pytest.raises(ControlError):
        fem_thermal_plate_2d(**{**KW, "conductivity_w_mk": D(0)})