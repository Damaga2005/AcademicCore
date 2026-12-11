# SPDX-License-Identifier: MIT
"""Simulación integrada de operaciones (Oleada 5, capa 63; AE-OPS-001).

Oráculos analíticos por construcción (cargas constantes por fase):
SOC al cabo de una órbita sin fallos, instante de detección por umbral
durante el eclipse, bits descargados con/sin fallo de enlace y recuperación
con histérea tras bajar la carga a safe.
"""

from __future__ import annotations

import math

from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.orbital.spacecraft_systems import (
    mission_operations_simulation,
)

BASE = dict(orbital_period_s=D(3600), eclipse_duration_s=D(1200),
            load_nominal_w=D(1000), load_safe_w=D(400),
            battery_capacity_wh=D(1000), initial_soc=D("0.8"),
            thermal_capacity_j_k=D(200000), thermal_sink_k=D(263),
            thermal_k_w_k=D(20), heater_safe_w=D(200),
            heat_fraction=D("0.8"), tau_pointing_s=D(60),
            drift_rate_safe_rad_s=D(0), drift_rate_fault_rad_s=D("0.001"),
            initial_pointing_error_rad=D("0.01"), step_s=D(10),
            telemetry_interval_s=D(600),
            contacts=(("C1", "STA", "SAT1", D(0), D(3600), D(1000)),))


def test_nominal_soc_analitico_y_descarga():
    r = mission_operations_simulation(duration_s=D(10800),
                                      array_power_w=D(1200), **BASE)
    soc3600 = [f[1] for f in r.telemetry if f[0] == 3600.0]
    assert soc3600 and abs(soc3600[0] - 0.6) < 0.01
    assert abs(float(r.total_downlinked_bits) - 3.6e6) < 20000.0
    assert r.mode_transitions  # el déficit por órbita acaba disparando safe


def test_fallo_bateria_dispara_safe_y_recupera():
    r = mission_operations_simulation(duration_s=D(10800),
                                      array_power_w=D(1000), **BASE)
    safes = [t for t, m, _w in r.mode_transitions if m == "safe"]
    assert safes and 4100.0 <= safes[0] <= 4300.0
    assert r.min_soc < 0.3
    assert r.final_mode == "nominal"
    assert any(m == "nominal" and w == "recuperacion"
               for _t, m, w in r.mode_transitions)


def test_fallo_enlace_merma_descarga():
    r = mission_operations_simulation(
        duration_s=D(3600), array_power_w=D(1200),
        faults=((D(0), "link", D("0.5"), D(1800)),), **BASE)
    assert abs(float(r.total_downlinked_bits) - 2.7e6) < 20000.0
    r_ok = mission_operations_simulation(duration_s=D(3600),
                                         array_power_w=D(1200), **BASE)
    assert abs(float(r_ok.total_downlinked_bits) - 3.6e6) < 20000.0


def test_fallo_bateria_degrada_soc():
    r = mission_operations_simulation(
        duration_s=D(3600), array_power_w=D(1200),
        faults=((D(0), "battery", D("0.5"), D(3600)),), **BASE)
    soc3600 = [f[1] for f in r.telemetry if f[0] == 3600.0][0]
    assert 0.34 < soc3600 < 0.36
    assert any(m == "safe" for _t, m, _w in r.mode_transitions)
    with pytest.raises(ControlError):
        mission_operations_simulation(
            duration_s=D(3600), array_power_w=D(1200),
            faults=((D(0), "propulsion", D("0.5"), D(10)),), **BASE)

def test_montecarlo_mision_determinista_y_metricas():
    from academic_core.domain.circuits.orbital.spacecraft_systems import (
        mission_monte_carlo_availability as mc,
    )
    base = dict(duration_s=D(10800), array_power_w=D(1000), **BASE)
    r1 = mc(num_samples=12, seed=7, ops_params=base, fault_probability=0.5)
    r2 = mc(num_samples=12, seed=7, ops_params=base, fault_probability=0.5)
    assert r1 == r2
    assert r1.num_samples == 12
    assert 0.0 <= r1.success_fraction <= 1.0
    assert r1.success_fraction + r1.recovered_fraction <= 1.0 + 1e-12
    assert abs(r1.mean_downlinked_bits - 3590000.0) < 20000.0
    assert r1.worst_min_soc <= r1.p5_min_soc <= r1.mean_min_soc
    det = mc(num_samples=4, seed=1, ops_params=base,
             array_factor_range=(1.0, 1.0), load_scale_range=(1.0, 1.0),
             soc_jitter_std=0.0, fault_probability=0.0)
    base_run = mission_operations_simulation(duration_s=D(10800),
                                             array_power_w=D(1000), **BASE)
    assert det.mean_downlinked_bits == float(base_run.total_downlinked_bits)
    assert det.success_fraction == 0.0  # el caso base entra en safe (capa 63)
    with pytest.raises(ControlError):
        mc(num_samples=0, seed=1, ops_params=base)


def test_expediente_replay_e_integridad():
    from academic_core.domain.circuits.orbital.spacecraft_systems import (
        mission_evidence_export as export,
        mission_replay_from_evidence as replay,
    )
    import copy as _copy
    params = dict(duration_s=D(3600), array_power_w=D(1200), **BASE)
    one = mission_operations_simulation(**params)
    ev = export(ops_params=params, result=one)
    assert ev["schema"] == "aero-mission-evidence/1"
    rep = replay(ev)
    assert rep.telemetry == one.telemetry
    tampered = _copy.deepcopy(ev)
    tampered["telemetry"][1][1] = 0.999
    with pytest.raises(ControlError):
        replay(tampered)

def test_sensibilidad_helpers_exactos():
    from academic_core.domain.circuits.orbital.spacecraft_systems import (
        _pearson,
        _spearman,
    )
    assert abs(_pearson([1, 2, 3, 4], [2, 4, 6, 8]) - 1.0) < 1e-12
    assert abs(_pearson([1, 2, 3, 4], [8, 6, 4, 2]) + 1.0) < 1e-12
    # Rangos con empates: ranks x [1,2.5,2.5,4], y [1,2,3,4] -> sqrt(0.9).
    assert abs(_spearman([1, 2, 2, 4], [1, 2, 3, 4]) - math.sqrt(0.9)) < 1e-12


def test_sensibilidad_montecarlo_domina_array():
    from academic_core.domain.circuits.orbital.spacecraft_systems import (
        monte_carlo_sensitivity,
    )
    params = dict(duration_s=D(7200), step_s=D(10), orbital_period_s=D(3600),
                  eclipse_duration_s=D(1200), array_power_w=D(1000),
                  load_nominal_w=D(1000), load_safe_w=D(400),
                  battery_capacity_wh=D(1000), initial_soc=D("0.8"),
                  thermal_capacity_j_k=D(200000), thermal_sink_k=D(263),
                  thermal_k_w_k=D(20), heater_safe_w=D(200),
                  heat_fraction=D("0.8"), tau_pointing_s=D(60),
                  drift_rate_safe_rad_s=D(0),
                  drift_rate_fault_rad_s=D("0.001"),
                  initial_pointing_error_rad=D("0.01"),
                  telemetry_interval_s=D(600),
                  soc_safe_threshold=D("0.05"),
                  soc_recover_threshold=D("0.1"),
                  contacts=(("C1", "STA", "SAT1", D(0), D(3600), D(1000)),),
                  faults=(), telecommands=())
    r = monte_carlo_sensitivity(num_samples=24, seed=7, ops_params=params,
                                array_factor_range=(0.85, 1.0),
                                load_scale_range=(0.99, 1.01),
                                soc_jitter_std=0.02)
    assert r.num_samples == 24
    assert r.spearman_min_soc[0] > 0.8
    assert r.spearman_min_soc[0] > abs(r.spearman_min_soc[1])
    assert r.pearson_min_soc[0] > 0.6
    c = r.regression_coeffs_min_soc
    assert c[0] > 0.2 and c[1] < -0.8 and c[2] > 0.1
    with pytest.raises(ControlError):
        monte_carlo_sensitivity(num_samples=2, seed=1, ops_params=params)