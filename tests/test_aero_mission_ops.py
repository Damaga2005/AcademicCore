# SPDX-License-Identifier: MIT
"""Simulación integrada de operaciones (Oleada 5, capa 63; AE-OPS-001).

Oráculos analíticos por construcción (cargas constantes por fase):
SOC al cabo de una órbita sin fallos, instante de detección por umbral
durante el eclipse, bits descargados con/sin fallo de enlace y recuperación
con histérea tras bajar la carga a safe.
"""

from __future__ import annotations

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