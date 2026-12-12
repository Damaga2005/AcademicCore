# SPDX-License-Identifier: MIT
"""Informe completo de misión (capa 87, AE-REP-001).

Oráculos: márgenes y totales calculados a mano desde el modelo de
test, presencia de detalle por subsistema (datos/térmica) y conteos;
anexos alimentados con resultados reales de la ops-sim, forward_budget
y la secuencia de eventos, con valores formateados desde esos objetos.
"""

from __future__ import annotations

from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.orbital.ascent import (
    AscentStage,
    ascent_event_sequence,
)
from academic_core.domain.circuits.orbital.spacecraft_systems import (
    mission_operations_simulation,
)
from academic_core.domain.circuits.orbital.system_model import (
    MissionModel,
    ProvenanceEntry,
    Requirement,
    SubsystemBudget,
    mission_full_report_from_budgets,
    mission_full_report_markdown,
)
from academic_core.domain.circuits.satcom import antennas as A
from academic_core.domain.circuits.satcom import link as L
from academic_core.domain.circuits.satcom.synthesis import forward_budget


def _model():
    return MissionModel(
        mission_id="demo", name="Demo", central_body="Earth", frame="ECI",
        epoch_jd=D("2460000.5"),
        requirements=(Requirement(
            "AE-SYS-001", "basic",
            ("src/academic_core/domain/circuits/orbital/system_model.py",),
            "41"),),
        provenance=(ProvenanceEntry(
            "demo", "code",
            "src/academic_core/domain/circuits/orbital/system_model.py",
            sha256="0" * 64),),
        subsystems=(
            SubsystemBudget("bus", D(100), D(150), D(800), D(3000), D(2500),
                            D(600), D(500)),
            SubsystemBudget("payload", D(50), D(80), D(200), D(0), D(0),
                            D(400), D(300))),
        mass_capacity_kg=D(1000), power_capacity_w=D(2000),
        link_margin_db=D(3))


def test_informe_completo_secciones_y_margenes():
    txt = mission_full_report_markdown(_model())
    for header in ("# Informe completo de misión — Demo (demo)",
                   "## Resumen de estado", "## Presupuestos integrados",
                   "## Subsistemas", "## Requisitos y evidencia",
                   "## Procedencia", "## Incidencias"):
        assert header in txt
    assert txt.index("## Presupuestos integrados") \
        < txt.index("## Subsistemas") < txt.index("## Incidencias")
    assert "- Margen de masa: 770" in txt
    assert "- Margen de potencia: 1000" in txt
    assert "- Margen de enlace (dB): 3" in txt
    assert "basic=1" in txt
    assert "datos 600 Mbit, térmica 500 W" in txt
    assert "AE-SYS-001 [basic]" in txt
    assert txt == mission_full_report_markdown(_model())


def test_anexos_reales():
    ops = mission_operations_simulation(
        duration_s=D(3600), step_s=D(60), orbital_period_s=D(3600),
        eclipse_duration_s=D(1200), array_power_w=D(1200),
        load_nominal_w=D(1000), load_safe_w=D(400),
        battery_capacity_wh=D(1000), initial_soc=D("0.8"),
        thermal_capacity_j_k=D(200000), thermal_sink_k=D(263),
        thermal_k_w_k=D(20))
    leg = L.LinkLeg(direction="downlink", ptx_w=D(100),
                    tx_antenna=A.Antenna(gain_dbi=D(40)), ltx_db=D(1),
                    freq_hz=D(12000000000), distance_m=D(35786000),
                    losses=(), rx_antenna=A.Antenna(gain_dbi=D(40)),
                    lrx_db=D(0), tsys_k=D(200), bandwidth_hz=D(1000000),
                    rb_bps=D(10000000), scheme="bpsk")
    budget = forward_budget(leg)
    stages = (AscentStage(D("1.8E6"), D(280), D(80000), D(8000)),
              AscentStage(D("3E5"), D(320), D(20000), D(2000)))
    seq = ascent_event_sequence(stages, D(3000), D(10))
    txt = mission_full_report_markdown(
        _model(), ops_result=ops, link_result=budget, ascent_sequence=seq)
    assert f"- SOC mínimo: {ops.min_soc}" in txt
    assert f"- Modo final: {ops.final_mode}" in txt
    assert f"- C/N0: {budget.cn0_dbhz} dBHz" in txt
    assert "staging_jettison" in txt
    assert f"- Δv ideal total: {seq.total_ideal_dv_m_s} m/s" in txt
    with pytest.raises(ControlError):
        mission_full_report_markdown(_model(), ops_result=object())


def test_desde_presupuestos():
    txt = mission_full_report_from_budgets(
        mission_id="demo-leo", central_body="Earth", frame="ECI",
        epoch_jd=D("2460000.5"), subsystem_names=("bus", "payload"),
        dry_mass_kg=(100, 50), wet_mass_kg=(150, 80),
        power_demand_w=(800, 200), delta_v_capability_m_s=(3000, 0),
        delta_v_required_m_s=(2500, 0), mass_capacity_kg=1000,
        power_capacity_w=2000, link_margin_db=3)
    assert "# Informe completo de misión — demo-leo (demo-leo)" in txt
    assert "- Margen de masa: 770" in txt