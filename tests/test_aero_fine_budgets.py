# SPDX-License-Identifier: MIT
"""Presupuestos finos integrados en el rollup (capa 85, AE-SYS-003).

Oráculos: media ponderada sol/eclipse a mano para EPS, suma de
potencias externas (balance estacionario) para térmica, Tsiolkovsky
a mano para propulsión y margen de enlace = Eb/N0 de `forward_budget`
menos la requerida, calculado directamente en el test.
"""

from __future__ import annotations

import math
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.orbital.system_model import (
    mission_rollup_from_fine_budgets,
)
from academic_core.domain.circuits.satcom import antennas as A
from academic_core.domain.circuits.satcom import link as L
from academic_core.domain.circuits.satcom import synthesis as S

BASE = dict(mission_id="demo", central_body="Earth", frame="ECI",
            epoch_jd=D("2460000.5"), subsystem_names=("bus", "payload"),
            dry_mass_kg=(100, 50), wet_mass_kg=(150, 80),
            delta_v_required_m_s=(2500, 0),
            mass_capacity_kg=1000, power_capacity_w=2000)
EPS = (((5400, 2200, 1200, 800, 600, 50, 28, "0.5", "0.95", "0.95", 3,
          "0.8"), None))
THERM = (((2, ((0, 1, 2),), ((0, 2, 300),), (0, 500)), None))
PROP = ((None, (200, 80, 3000)))


def _leg():
    return L.LinkLeg(direction="downlink", ptx_w=D(100),
                     tx_antenna=A.Antenna(gain_dbi=D(40)), ltx_db=D(1),
                     freq_hz=D(12000000000), distance_m=D(35786000),
                     losses=(), rx_antenna=A.Antenna(gain_dbi=D(40)),
                     lrx_db=D(0), tsys_k=D(200),
                     bandwidth_hz=D(1000000), rb_bps=D(10000000),
                     scheme="bpsk")


def test_campos_finos_contra_oraculos():
    r = mission_rollup_from_fine_budgets(
        **BASE, eps_inputs=EPS, thermal_inputs=THERM,
        propulsion_inputs=PROP, link_margin_db=D(3))
    assert float(r.total_power_w) == pytest.approx(
        (800 * 3200 + 600 * 2200) / 5400, rel=1e-12)
    assert float(r.total_thermal_rejection_w) == 500.0
    assert float(r.total_delta_v_capability_m_s) == pytest.approx(
        3000.0 * math.log(200.0 / 80.0), rel=1e-12)
    assert r.ready


def test_enlace_calculado_desde_leg():
    expected = S.forward_budget(_leg()).ebno_db - D("5.0")
    r = mission_rollup_from_fine_budgets(
        **BASE, eps_inputs=EPS, thermal_inputs=THERM,
        propulsion_inputs=PROP, link_leg=_leg(),
        required_ebno_db=D("5.0"))
    assert float(r.link_margin_db) == pytest.approx(float(expected), rel=1e-12)
    with pytest.raises(ControlError):
        mission_rollup_from_fine_budgets(
            **BASE, link_leg=_leg(), required_ebno_db=D(5),
            link_margin_db=D(3))
    with pytest.raises(ControlError):
        mission_rollup_from_fine_budgets(**BASE, link_leg=_leg())


def test_dominio_fino():
    with pytest.raises(ControlError):  # alineación: 1 entrada para 2 subsistemas
        mission_rollup_from_fine_budgets(
            **BASE, eps_inputs=EPS[:1])
    with pytest.raises(ControlError):  # tupla EPS de 11 en vez de 12
        mission_rollup_from_fine_budgets(
            **BASE, eps_inputs=((5400, 2200, 1200, 800, 600, 50, 28,
                                 "0.5", "0.95", "0.95", 3), None))
    with pytest.raises(ControlError):  # red térmica flotante: singular
        mission_rollup_from_fine_budgets(
            **BASE, thermal_inputs=(((2, ((0, 1, 2),), (), (0, 500)), None)))