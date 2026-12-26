# SPDX-License-Identifier: MIT
"""Modelo común de misión, matriz AE machine-readable y cierre Oleada 0 (capa 41).

Oráculos: rollup recomputado a mano desde los presupuestos de subsistema;
matriz JSON regenerada desde la reconciliación y comparada con el fichero
 versionado; existencia de rutas de evidencia y SHA256 de procedencia
recomputados desde disco (nada se fía de la copia guardada).
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import pathlib
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.orbital.system_model import (
    MissionModel,
    ProvenanceEntry,
    Requirement,
    SubsystemBudget,
    mission_model_to_dict,
    mission_rollup,
)

ROOT = pathlib.Path(__file__).resolve().parents[1]


def _model(**overrides):
    kw = dict(
        mission_id="oleada0-demo",
        name="Misión de demostración del modelo común",
        central_body="Earth",
        frame="ECI",
        epoch_jd=D("2460000.5"),
        requirements=(
            Requirement("AE-SYS-001", "basic",
                        ("src/academic_core/domain/circuits/orbital/system_model.py",), "41"),
            Requirement("AE-SYS-002", "implemented",
                        ("docs/labs/AEROSPACE_SPEC_MATRIX.json",), "41"),
            Requirement("AE-ORB-003", "oracle",
                        ("src/academic_core/domain/circuits/orbital/advanced_orbit.py",), "39"),
        ),
        provenance=(
            ProvenanceEntry("demo", "code",
                            "src/academic_core/domain/circuits/orbital/system_model.py",
                            sha256="0" * 64),
        ),
        subsystems=(
            SubsystemBudget("bus", D(100), D(150), D(800), D(3000), D(2500), D(500), D(600)),
            SubsystemBudget("payload", D(50), D(80), D(200), D(0), D(0), D(100), D(100)),
        ),
        mass_capacity_kg=D(1000),
        power_capacity_w=D(2000),
        link_margin_db=D(3),
    )
    kw.update(overrides)
    return MissionModel(**kw)


def test_rollup_contra_suma_manual_y_dict():
    roll = mission_rollup(_model())
    assert roll.ready and roll.issues == ()
    assert roll.total_dry_mass_kg == D(150) and roll.total_wet_mass_kg == D(230)
    assert roll.total_power_w == D(1000)
    assert roll.total_delta_v_capability_m_s == D(3000)
    assert roll.total_delta_v_required_m_s == D(2500)
    assert roll.total_data_volume_mbit == D(600)
    assert roll.total_thermal_rejection_w == D(700)
    assert roll.mass_margin_kg == D(770) and roll.power_margin_w == D(1000)
    assert roll.delta_v_margin_m_s == D(500)
    assert dict(roll.requirement_counts)["basic"] == 1
    d = mission_model_to_dict(_model())
    assert d["epoch_jd"] == "2460000.5" and d["subsystems"][0]["wet_mass_kg"] == "150"


def test_rollup_fail_closed():
    over = mission_rollup(_model(power_capacity_w=D(500)))
    assert not over.ready and any("potencia" in i for i in over.issues)
    incomplete = _model(requirements=(
        Requirement("AE-SYS-001", "partial", ("src/x.py",), None),))
    roll = mission_rollup(incomplete)
    assert not roll.ready and any("AE-SYS-001" in i for i in roll.issues)
    no_link = mission_rollup(_model(link_margin_db=None))
    assert not no_link.ready and any("enlace" in i for i in no_link.issues)


def test_modelo_dominio():
    cases = [
        lambda: _model(central_body="Pluto"),      # fuera del registro canónico
        lambda: _model(frame="ECEF"),              # fuera del conjunto cerrado
        lambda: _model(epoch_jd=D("2299160.4")),   # pre-gregoriano
        lambda: _model(requirements=(Requirement("AE-SYS-001", "basic", (), None),)),
        lambda: _model(requirements=(Requirement("AE-SYS-001", "basic", ("a.py",)),
                                     Requirement("AE-SYS-001", "basic", ("b.py",)))),
        lambda: _model(provenance=(ProvenanceEntry("x", "code", "r", sha256="zz"),)),
        lambda: _model(subsystems=(SubsystemBudget("s", D(10), D(5), D(1)),)),
        lambda: _model(subsystems=(SubsystemBudget("s", D(10), D(10), D(-1)),)),
        lambda: _model(subsystems=()),
    ]
    for make in cases:
        with pytest.raises(ControlError):
            make()


def _load_tool():
    spec = importlib.util.spec_from_file_location(
        "aero_spec_matrix", ROOT / "tools" / "aero_spec_matrix.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_matriz_json_reproducible_y_evidencia_existente():
    tool = _load_tool()
    built = tool.build_matrix(ROOT)
    on_disk = json.loads((ROOT / "docs" / "labs" / "AEROSPACE_SPEC_MATRIX.json")
                         .read_text(encoding="utf-8"))
    assert built == on_disk
    summary = on_disk["summary"]
    assert summary["total"] == 35  # §9.30: fuente canónica de reconciliación
    assert summary["additional_total"] == 19  # §9.34: IDs adicionales, sin mezclar estados
    assert len(on_disk["requirements"]) == 35
    additional = on_disk["additional_requirements"]
    assert len(additional) == 19
    assert {row["req_id"] for row in additional} == {
        "AE-ENV-002", "AE-ORB-006", "AE-ORB-007", "AE-ORB-008",
        "AE-PLN-001", "AE-PLN-002", "AE-PLN-003",
        "AE-DSC-001", "AE-DSC-002",
        "AE-VIS-001", "AE-VIS-002", "AE-VIS-003", "AE-VIS-004",
        "AE-VIS-005", "AE-VIS-006", "AE-VIS-007", "AE-VIS-008",
        "AE-VIS-009", "AE-VIS-010",
    }
    assert all(row["traceability"] and row["evidence"] and row["status"]
               for row in additional)
    assert summary["by_status_code"].get("absent", 0) == 0
    assert summary["by_status_code"]["partial"] == 1
    assert summary["by_status_code"]["implemented"] == 5
    assert summary["by_status_code"]["basic"] == 26
    assert any(p["path"] == "docs/labs/AEROSPACE_TRACEABILITY_MATRIX.md"
               for p in on_disk["provenance"])
    for prov in on_disk["provenance"]:
        data = (ROOT / prov["path"]).read_bytes().replace(b"\r\n", b"\n")
        assert hashlib.sha256(data).hexdigest() == prov["sha256"], prov["path"]
        assert len(data) == prov["bytes"]
    for row in on_disk["requirements"]:
        for rel in row["evidence_paths"]:
            assert (ROOT / rel).exists(), f"{row['req_id']}: {rel}"
    for row in additional:
        assert row["priority"] in {"P0", "P1"}
        assert "TR-" in row["traceability"]

    traceability = (ROOT / "docs" / "labs" / "AEROSPACE_TRACEABILITY_MATRIX.md").read_text(
        encoding="utf-8")
    expected = {
        "TR-PLN": 74, "TR-VIS": 79, "TR-DOC": 17,
        "TR-ACC": 9, "TR-MIS": 14,
    }
    for prefix, total in expected.items():
        ids = [line.split("|")[1].strip() for line in traceability.splitlines()
               if line.startswith(f"| {prefix}-")]
        assert len(ids) == total
        assert len(set(ids)) == total
        assert set(ids) == {f"{prefix}-{i:03d}" for i in range(1, total + 1)}
    six_axis = traceability.split("## 3.1.", 1)[1].split("## 4.", 1)[0]
    assert sum(line.startswith("| AE-") for line in six_axis.splitlines()) == 54


def test_cierre_oleada0_documenta_bloqueo_ci():
    text = (ROOT / "docs" / "labs" / "AEROSPACE_SPEC_RECONCILIACION.md").read_text(
        encoding="utf-8")
    assert "Cierre de la Oleada 0" in text
    assert "48876883247" in text  # run de CI en main: jobs no arrancados (billing)
    assert "spending limit" in text


def test_fleet_rollup_y_adaptador_actitud():
    from decimal import Decimal as DD

    from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
    from academic_core.domain.circuits.orbital.system_model import (
        _model_from_budgets,
        mission_fleet_rollup,
        mission_rollup_from_fine_budgets,
    )

    def _m(mid, dry, req):
        return _model_from_budgets(
            mission_id=mid, central_body="Earth", frame="ECI",
            epoch_jd=DD("2460000.5"), subsystem_names=("EPS",),
            dry_mass_kg=(DD(dry),), wet_mass_kg=(DD(dry) + 10, ),
            power_demand_w=(DD(0),), delta_v_capability_m_s=(DD(0),),
            delta_v_required_m_s=(DD(req),))

    fl = mission_fleet_rollup((_m("fleet-a", 100, 200), _m("fleet-b", 50, 100)))
    assert fl.mission_ids == ("fleet-a", "fleet-b") and fl.count == 2
    assert fl.total_dry_mass_kg == DD(150)
    assert fl.delta_v_margin_m_s == DD(-200)
    assert fl.ready is False
    assert fl.per_mission[0] == ("fleet-a", False, DD(-200))
    assert fl.mass_margin_kg is None and fl.link_margin_db is None
    with pytest.raises(ControlError) as exc:
        mission_fleet_rollup(())
    assert exc.value.status is ControlStatus.INVALID
    fine = mission_rollup_from_fine_budgets(
        mission_id="fleet-fine", central_body="Earth", frame="ECI",
        epoch_jd=DD("2460000.5"), subsystem_names=("ADCS",),
        dry_mass_kg=(DD(10),), wet_mass_kg=(DD(10),),
        delta_v_required_m_s=(DD(0),),
        attitude_inputs=((DD("0.001"), DD(3600), DD("0.01"), DD("25")),))
    assert fine.total_power_w == DD("25")
    with pytest.raises(ControlError):
        mission_rollup_from_fine_budgets(
            mission_id="fleet-fine", central_body="Earth", frame="ECI",
            epoch_jd=DD("2460000.5"), subsystem_names=("ADCS",),
            dry_mass_kg=(DD(10),), wet_mass_kg=(DD(10),),
            delta_v_required_m_s=(DD(0),),
            attitude_inputs=((DD("0.001"), DD(3600), DD(0), DD("25")),))


def test_flota_desde_dicts_e_informe_con_telemetria_ops():
    from academic_core.domain.circuits.control.errors import ControlError
    from academic_core.domain.circuits.orbital.mission_operations import (
        mission_operations_simulation,
    )
    from academic_core.domain.circuits.orbital.system_model import (
        mission_fleet_rollup_from_dicts,
        mission_model_from_dict,
        mission_model_to_dict,
        mission_report_from_ops_simulation,
        mission_rollup,
    )

    m = _model()
    d = mission_model_to_dict(m)
    m2 = mission_model_from_dict(d)
    assert mission_rollup(m2) == mission_rollup(m)
    assert m2.mission_id == m.mission_id
    fl = mission_fleet_rollup_from_dicts([d, d])
    assert fl.count == 2 and fl.mission_ids == (m.mission_id, m.mission_id)
    with pytest.raises(ControlError):
        mission_model_from_dict({"foo": 1})
    ops = dict(duration_s=D(21600), step_s=D(60), orbital_period_s=D(5400),
               eclipse_duration_s=D(2200), array_power_w=D(1200),
               load_nominal_w=D(500), load_safe_w=D(250),
               battery_capacity_wh=D(30000), initial_soc=D("0.85"),
               thermal_capacity_j_k=D(80000), thermal_sink_k=D(275),
               thermal_k_w_k=D(20))
    opsr = mission_operations_simulation(**ops)
    rep = mission_report_from_ops_simulation(m, ops_params=ops)
    assert "Anexo: operaciones" in rep
    assert str(opsr.min_soc) in rep
