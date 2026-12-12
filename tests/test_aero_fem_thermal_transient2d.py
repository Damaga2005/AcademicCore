# SPDX-License-Identifier: MIT
"""Transitorio térmico 2D Q4 (capa 88, AE-THM-001).

Oráculos: equilibrio de largo plazo contra el estacionario del mismo
ensamblaje (error <1e-6 tras 20000 s), enfriamiento monótono de un
parche caliente hacia el borde a 350 K con pico en el inicial, y
parche constante inalterado.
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
          conductivity_w_mk=D(200), thickness_m=D("0.01"),
          density_kg_m3=D(2700), specific_heat_j_kg_k=D(900))


def test_equilibrio_contra_estacionario():
    dirs = tuple((0, j, D(300)) for j in range(4)) \
        + tuple((4, j, D(400)) for j in range(4))
    init = tuple(tuple(D(350) for _ in range(5)) for _ in range(4))
    r = fem_thermal_plate_2d_transient(
        **KW, initial_temperatures_k=init, dirichlet_temperatures_k=dirs,
        duration_s=D(20000), step_s=D(200))
    s = fem_thermal_plate_2d(nx=4, ny=3, dx_m=D("0.25"), dy_m=D("0.25"),
                             conductivity_w_mk=D(200), thickness_m=D("0.01"),
                             dirichlet_temperatures_k=dirs)
    assert r.steps_executed == 100
    err = max(abs(float(r.temperatures_k[j][i])
                  - float(s.temperatures_k[j][i]))
              for j in range(4) for i in range(5))
    assert err < 1e-6


def test_enfriamiento_y_parche_constante():
    bnd = tuple((i, j, D(350)) for i in range(5) for j in range(4)
                if i in (0, 4) or j in (0, 3))
    hot = ((350, 350, 350, 350, 350), (350, 380, 380, 380, 350),
           (350, 380, 380, 380, 350), (350, 350, 350, 350, 350))
    init = tuple(tuple(D(v) for v in row) for row in hot)
    r = fem_thermal_plate_2d_transient(
        **KW, initial_temperatures_k=init, dirichlet_temperatures_k=bnd,
        duration_s=D(1000), step_s=D(50))
    center = float(r.temperatures_k[1][2])
    assert 350.0 < center < 380.0
    assert float(r.peak_temperatures_k[1][2]) == 380.0
    flat = tuple(tuple(D(350) for _ in range(5)) for _ in range(4))
    p = fem_thermal_plate_2d_transient(
        **KW, initial_temperatures_k=flat, dirichlet_temperatures_k=bnd,
        duration_s=D(1000), step_s=D(100))
    assert p.steps_executed == 10
    for row in p.temperatures_k:
        assert all(abs(float(v) - 350.0) < 1e-9 for v in row)


def test_dominio_transitorio():
    init = tuple(tuple(D(350) for _ in range(5)) for _ in range(4))
    with pytest.raises(ControlError):
        fem_thermal_plate_2d_transient(
            **KW, initial_temperatures_k=init[:3],
            duration_s=D(100), step_s=D(10))
    with pytest.raises(ControlError):
        fem_thermal_plate_2d_transient(
            **{**KW, "density_kg_m3": D(0)},
            initial_temperatures_k=init, duration_s=D(100), step_s=D(10))
    with pytest.raises(ControlError):
        fem_thermal_plate_2d_transient(
            **{**KW, "nx": 0}, initial_temperatures_k=init,
            duration_s=D(100), step_s=D(10))