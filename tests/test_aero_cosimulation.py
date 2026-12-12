# SPDX-License-Identifier: MIT
"""Co-simulación general con solvers sectoriales (capa 80, AE-SIM-001).

Oráculos: punto fijo analítico de un sistema lineal acoplado
(x = 1+0,25y, y = 2−0,5x ⇒ x=y=4/3), divergencia declarada sin
convergencia falsa, oscilación domada por amortiguación, y en el
preset EPS-térmico la consistencia del punto fijo (repetir la ops-sim
con la carga convergida reproduce la Tmax compartida).
"""

from __future__ import annotations

import pytest

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.orbital.spacecraft_systems import (
    coupled_cosimulation,
    mission_operations_simulation,
    ops_power_thermal_cosimulation,
)
from decimal import Decimal as D


def test_punto_fijo_analitico():
    r = coupled_cosimulation(
        initial={"x": 0.0, "y": 0.0},
        sectors=(("sy", lambda s: {"y": 2.0 - 0.5 * s["x"]}),
                 ("sx", lambda s: {"x": 1.0 + 0.25 * s["y"]})))
    vals = dict(r.variables)
    assert r.converged and r.iterations == len(r.max_change_history)
    assert vals["x"] == pytest.approx(4.0 / 3.0, rel=1e-9)
    assert vals["y"] == pytest.approx(4.0 / 3.0, rel=1e-9)


def test_divergencia_y_amortiguacion():
    d = coupled_cosimulation(initial={"x": 1.0},
                             sectors=(("s", lambda s: {"x": 2 * s["x"] + 1}),),
                             max_iterations=20, tol=1e-12)
    assert d.converged is False and d.iterations == 20
    o = coupled_cosimulation(initial={"x": 0.0},
                             sectors=(("s", lambda s: {"x": 2 - s["x"]}),),
                             damping=0.5, tol=1e-12)
    assert o.converged and dict(o.variables)["x"] == pytest.approx(1.0)


def test_dominio_cosim():
    with pytest.raises(ControlError):
        coupled_cosimulation(initial={"x": 0.0},
                             sectors=(("s", lambda s: {"z": 1.0}),))
    with pytest.raises(ControlError):
        coupled_cosimulation(initial={"x": 0.0},
                             sectors=(("s", lambda s: {"x": 0.0}),), tol=0)
    with pytest.raises(ControlError):
        coupled_cosimulation(initial={"x": 0.0},
                             sectors=(("s", lambda s: {"x": 0.0}),
                                      ("s", lambda s: {"x": 0.0})))
    with pytest.raises(ControlError):
        coupled_cosimulation(initial={}, sectors=(("s", lambda s: {}),))


OPS = dict(duration_s=D(21600), step_s=D(60), orbital_period_s=D(5400),
           eclipse_duration_s=D(2200), array_power_w=D(1200),
           battery_capacity_wh=D(30000), initial_soc=D("0.85"),
           thermal_capacity_j_k=D(80000), thermal_sink_k=D(275),
           thermal_k_w_k=D(20))


def test_preset_eps_termico_consistente():
    r = ops_power_thermal_cosimulation(
        initial_payload_power_w=D(1000), payload_power_floor_w=D(200),
        derate_per_k=D("0.02"), temp_ref_k=D(300), **OPS)
    vals = dict(r.variables)
    assert r.converged and r.sector_names == ("ops", "derate")
    assert 800.0 < vals["payload_power_w"] < 860.0
    assert 305.0 < vals["temp_max_k"] < 312.0
    again = mission_operations_simulation(
        **{**OPS, "load_nominal_w": vals["payload_power_w"],
           "load_safe_w": vals["payload_power_w"] * 0.5})
    assert abs(float(again.temp_max_k) - vals["temp_max_k"]) < 0.01
    with pytest.raises(ControlError):
        ops_power_thermal_cosimulation(
            initial_payload_power_w=D(100), payload_power_floor_w=D(200),
            derate_per_k=D("0.02"), temp_ref_k=D(300), **OPS)