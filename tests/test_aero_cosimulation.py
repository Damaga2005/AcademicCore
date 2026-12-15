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
    ops_eps_thermal_cosimulation,
)
from academic_core.domain.circuits.orbital.spacecraft_power import (
    eps_orbit_power_profile,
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


EPS_KW = dict(bus_voltage_v=D(28), dod_limit=D("0.3"),
               charge_efficiency=D("0.9"),
               discharge_efficiency=D("0.95"))


def _preset3(soc_ref, soc_derate):
    return ops_eps_thermal_cosimulation(
        initial_payload_power_w=D(1000), payload_power_floor_w=D(200),
        derate_per_k=D("0.02"), temp_ref_k=D(300),
        soc_ref=soc_ref, soc_derate_per_unit=soc_derate, **OPS, **EPS_KW)


def test_preset_ops_eps_thermal_equivale_sin_acople_soc():
    old = ops_power_thermal_cosimulation(
        initial_payload_power_w=D(1000), payload_power_floor_w=D(200),
        derate_per_k=D("0.02"), temp_ref_k=D(300), **OPS)
    new = _preset3(D(0), D(2))
    ov, nv = dict(old.variables), dict(new.variables)
    assert new.converged and new.sector_names == ("ops", "eps", "derate")
    assert nv["payload_power_w"] == pytest.approx(ov["payload_power_w"], rel=1e-12)
    assert nv["min_soc"] == pytest.approx(ov["min_soc"], rel=1e-12)
    assert nv["temp_max_k"] == pytest.approx(ov["temp_max_k"], rel=1e-12)
    assert 0.0 < nv["eps_min_soc"] < 1.0


def test_preset_ops_eps_thermal_deriva_por_soc():
    r = _preset3(D("0.95"), D(3))
    vals = dict(r.variables)
    assert r.converged
    assert vals["payload_power_w"] < 750.0
    again = mission_operations_simulation(
        **{**OPS, "load_nominal_w": vals["payload_power_w"],
           "load_safe_w": vals["payload_power_w"] * 0.5})
    assert abs(float(again.temp_max_k) - vals["temp_max_k"]) < 0.01
    assert abs(float(again.min_soc) - vals["min_soc"]) < 0.01
    eps = eps_orbit_power_profile(
        orbital_period_s=D(5400), eclipse_duration_s=D(2200),
        solar_array_power_w=D(1200),
        load_sun_w=D(str(vals["payload_power_w"])),
        load_eclipse_w=D(str(vals["payload_power_w"])),
        battery_capacity_ah=D(30000) / D(28), bus_voltage_v=D(28),
        depth_of_discharge_limit=D("0.3"), charge_efficiency=D("0.9"),
        discharge_efficiency=D("0.95"), num_orbits=4,
        initial_soc=D("0.85"))
    assert abs(float(eps.min_soc) - vals["eps_min_soc"]) < 1e-6


def test_preset_ops_eps_thermal_dominio():
    base = dict(initial_payload_power_w=D(1000),
                payload_power_floor_w=D(200), derate_per_k=D("0.02"),
                temp_ref_k=D(300), soc_ref=D(0),
                soc_derate_per_unit=D(2), **OPS, **EPS_KW)
    for bad in ({"soc_ref": D("1.5")}, {"dod_limit": D("1.5")},
                {"bus_voltage_v": D(0)}, {"soc_derate_per_unit": D(-1)}):
        with pytest.raises(ControlError):
            ops_eps_thermal_cosimulation(**{**base, **bad})



def test_ops_attitude_link_preset_oracle_derate_invalid():
    import math
    from decimal import Decimal as D

    from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
    from academic_core.domain.circuits.orbital.mission_operations import (
        ops_attitude_link_cosimulation,
    )
    from academic_core.domain.circuits.orbital.spacecraft_systems import (
        ops_attitude_link_cosimulation as shim,
    )

    assert shim is ops_attitude_link_cosimulation

    def d(v):
        return D(str(v))

    common = dict(duration_s=d(21600), step_s=d(60), orbital_period_s=d(5400),
                  eclipse_duration_s=d(2200), array_power_w=d(1200),
                  battery_capacity_wh=d(30000), initial_soc=d("0.85"),
                  thermal_capacity_j_k=d(80000), thermal_sink_k=d(275), thermal_k_w_k=d(20))
    base = dict(initial_payload_power_w=d(1000), payload_power_floor_w=d(200),
                derate_per_k=d("0.02"), temp_ref_k=d(10000), pointing_error_deg=d(1),
                beamwidth_3db_deg=d(2), required_margin_db=d(3),
                link_derate_per_db=d("0.5"), **common)
    r1 = ops_attitude_link_cosimulation(baseline_margin_db=d(10), **base)
    assert r1.converged and r1.sector_names == ("ops", "attitude", "link", "derate")
    v1 = dict(r1.variables)
    assert v1["payload_power_w"] == pytest.approx(1000.0, abs=1e-6)
    assert v1["pointing_loss_db"] == pytest.approx(3.0, abs=1e-9)
    assert v1["link_margin_db"] == pytest.approx(7.0, abs=1e-6)
    r2 = ops_attitude_link_cosimulation(baseline_margin_db=d(4), **base)
    assert r2.converged
    v2 = dict(r2.variables)
    assert v2["payload_power_w"] == pytest.approx(200.0, abs=1e-3)
    assert v2["link_margin_db"] == pytest.approx(1.0 + 10.0 * math.log10(0.2), abs=1e-3)
    bad = dict(base)
    bad["beamwidth_3db_deg"] = d(0)
    with pytest.raises(ControlError) as exc:
        ops_attitude_link_cosimulation(baseline_margin_db=d(10), **bad)
    assert exc.value.status is ControlStatus.INVALID
