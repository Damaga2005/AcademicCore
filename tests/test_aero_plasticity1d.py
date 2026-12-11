# SPDX-License-Identifier: MIT
"""Plasticidad 1D (capa ORACULO): oráculos analíticos de ciclos.

Perfectamente plástico (monótona y ciclo con fluencia inversa), endurecimiento
lineal (σ resuelto de la compatibilidad) y dominio."""

from __future__ import annotations

import pytest
from decimal import Decimal as D

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.orbital.advanced_orbit import (
    elastoplastic_bar_stress_history,
)


def test_perfectamente_plastico_y_ciclo():
    kw = dict(youngs_modulus_pa=D("200e9"), yield_stress_pa=D("250e6"),
              hardening_modulus_pa=D(0))
    r = elastoplastic_bar_stress_history(
        total_strains=(D("0.001"), D("0.002"), D("0.003")), **kw)
    # Fluencia en eps_y=0.00125: luego sigma=250 MPa y ep crece.
    assert [float(s) for s in r.stresses_pa] == pytest.approx(
        [200e6, 250e6, 250e6], rel=1e-12)
    assert abs(float(r.plastic_strains[2]) - 0.00175) < 1e-15
    # Ciclo: cargar a 0.01, descargar a 0 (fluencia inversa) y recomprimir a -0.01.
    r = elastoplastic_bar_stress_history(
        total_strains=(D("0.01"), D(0), D("-0.01")), **kw)
    assert [float(s) for s in r.stresses_pa] == pytest.approx(
        [250e6, -250e6, -250e6], rel=1e-12)
    assert abs(float(r.cumulative_plastic_strain) - 0.02625) < 1e-15


def test_endurecimiento_lineal():
    r = elastoplastic_bar_stress_history(
        youngs_modulus_pa=D("200e9"), yield_stress_pa=D("250e6"),
        hardening_modulus_pa=D("2e9"), total_strains=(D("0.01"),))
    expected = (250e6 + 2e9 * 0.01) / (1 + 2e9 / 200e9)
    assert abs(float(r.final_stress_pa) / expected - 1) < 1e-12
    with pytest.raises(ControlError):
        elastoplastic_bar_stress_history(
            youngs_modulus_pa=D("200e9"), yield_stress_pa=D("250e6"),
            hardening_modulus_pa=D(0), total_strains=())