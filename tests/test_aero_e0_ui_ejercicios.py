# SPDX-License-Identifier: MIT
"""AE transferencias/maniobras: traza E0, sección de la interfaz y banco de ejercicios.

* E0: cada tipo produce el mismo resultado que la entrada de enunciado del motor, una
  comprobación CHECK por cada ``Check`` del motor, reproducción (replay) equivalente,
  ida y vuelta JSON y fallo cerrado (ERROR, sin RESULT) si una comprobación no se cumple.
* Interfaz: la sección «Transferencia» de ``OrbitPanel`` muestra los valores del motor.
* Ejercicios: el valor del motor coincide con un oráculo en coma flotante (vis-viva) y la
  corrección acepta/rechaza según la tolerancia documentada.
"""

from __future__ import annotations

import decimal
import math
import os
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.orbital import problems as P
from academic_core.domain.circuits.orbital import transfers as T
from academic_core.domain.execution import maneuvers as MT
from academic_core.domain.execution.model import EventKind, ExecutionTrace
from academic_core.domain.execution.replay import compare

GM = "3.986005E14 m^3/s^2"
RE = "6378.14 km"
CASES = {
    "hohmann": dict(mu=GM, body_radius=RE, altitude_1="200 km", period_2="86164.1 s"),
    "circular": dict(mu=GM, body_radius=RE, altitude="200 km"),
    "plane-change": dict(mu=GM, body_radius=RE, altitude="600 km", inclination_1="28 deg",
                         inclination_2="20 deg"),
    "hohmann-plane": dict(mu=GM, body_radius=RE, altitude_1="200 km", period_2="86164.1 s",
                          inclination_1="28 deg", inclination_2="0 deg"),
    "one-tangent": dict(mu=GM, body_radius=RE, altitude_1="200 km", period_2="86164.1 s",
                        a_transfer="30000 km"),
    "bielliptic": dict(mu=GM, r1="6700 km", r2="93800 km", rb="268000 km"),
    "hyperbolic-excess": dict(mu=GM, body_radius=RE, altitude="200 km", burnout_speed="11500 m/s"),
    "soi": dict(distance="149597870 km", planet_mass="5.9737E24 kg", sun_mass="1.9891E30 kg"),
    "ellipse-perigee": dict(mu=GM, body_radius=RE, altitude_perigee="200 km", v_perigee="7850 m/s"),
    "burnout": dict(mu=GM, body_radius=RE, altitude="250 km", speed="7900 m/s", zenith_angle="89 deg"),
    "kepler-time": dict(mu=GM, a="7500 km", e="0.1", true_anomaly_0="30 deg", true_anomaly="90 deg"),
    "hyperbola": dict(mu="4.282831E13 m^3/s^2", r="100000 km", speed="5140.0 m/s",
                      flight_path_angle="-85.300 deg"),
    "hyperbolic-time": dict(mu=GM, a="-36000 km", e="1.1823", true_anomaly_0="15 deg",
                            true_anomaly="120 deg"),
    "lambert": dict(mu="1.327124E20 m^3/s^2", au="149.597870E9 m", time_of_flight="207 days",
                    r1="0.473265 AU; -0.899215 AU; 0 AU",
                    r2="0.066842 AU; 1.561256 AU; 0.030948 AU"),
}


@pytest.fixture(autouse=True)
def _fifty_digits():
    with decimal.localcontext() as ctx:
        ctx.prec = 50
        yield


def test_every_kind_has_a_case():
    assert set(CASES) == set(MT.MANEUVER_KINDS)


@pytest.mark.parametrize("kind", sorted(CASES))
def test_trace_result_and_checks_are_the_engine_ones(kind):
    trace = MT.explain_maneuver(kind, **CASES[kind])
    entry, _title, rows = MT._spec()[kind]
    args = MT._call_args(kind, CASES[kind])
    res = entry(**args)
    results = [e for e in trace.events if e.kind is EventKind.RESULT]
    assert len(results) == 1
    assert results[0].result.number == rows[0][1](res) == getattr(res, rows[0][0])
    assert len(trace.checks()) == len(res.checks) > 0
    assert all(c.check.status.name == "PASS" for c in trace.checks())
    assert not [e for e in trace.events if e.kind is EventKind.ERROR]
    inputs = dict((n, v.text) for n, v in trace.inputs)
    assert inputs.pop("kind") == kind and inputs == CASES[kind]  # textos tal cual


@pytest.mark.parametrize("kind", sorted(CASES))
def test_trace_replay_and_json_roundtrip(kind):
    trace = MT.explain_maneuver(kind, **CASES[kind])
    assert compare(trace, MT.replay_maneuver(trace)).equivalent
    back = ExecutionTrace.from_json(trace.to_json())
    assert back.digest() == trace.digest()


def test_trace_invalid_kind_and_non_text_rejected():
    with pytest.raises(ControlError):
        MT.explain_maneuver("warp-drive", mu=GM)
    with pytest.raises(ControlError):
        MT.explain_maneuver("circular", mu=GM, altitude=200)


def test_trace_records_invalid_statement_as_error():
    trace = MT.explain_maneuver("circular", mu=GM, body_radius=RE, altitude="200 parsecs")
    errors = [e for e in trace.events if e.kind is EventKind.ERROR]
    assert len(errors) == 1 and not [e for e in trace.events if e.kind is EventKind.RESULT]


def test_trace_fails_closed_when_engine_check_fails(monkeypatch):
    from academic_core.domain.circuits.orbital import transfers as TR

    def broken(name, value, reference, tol=T.CHECK_REL_TOL):
        return T.Check(name, False, D(1), tol)

    monkeypatch.setattr(TR, "compare", broken)
    trace = MT.explain_maneuver("hohmann", **CASES["hohmann"])
    errors = [e for e in trace.events if e.kind is EventKind.ERROR]
    assert len(errors) == 1 and "segundo camino no cuadra" in errors[0].error.message
    assert not [e for e in trace.events if e.kind is EventKind.RESULT]


def test_explain_service_dispatch_and_replay(tmp_path):
    os.environ["ACORE_DATA_DIR"] = str(tmp_path / "db")
    from academic_core.application.explain_service import ExplainService
    svc = ExplainService.__new__(ExplainService)  # dispatch only: no circuits/digital deps
    trace = svc.maneuver_trace("hohmann", **CASES["hohmann"])
    assert svc._replayer(trace.operation)(trace).digest() == trace.digest()


# -- banco de ejercicios ------------------------------------------------------------------------

def test_exercise_engine_value_float_oracle():
    from academic_core.application.aero_exercises import AeroExerciseService
    svc = AeroExerciseService()
    mu, r1, r2 = 3.986004418e14, 6878137.0, 26378137.0
    a = (r1 + r2) / 2
    dv = (math.sqrt(mu * (2 / r1 - 1 / a)) - math.sqrt(mu / r1)) \
        + (math.sqrt(mu / r2) - math.sqrt(mu * (2 / r2 - 1 / a)))
    value, verified, _ = svc.engine_value("hohmann-leo-meo")
    assert verified and math.fabs(float(value) - dv) / dv < 1e-12
    t, _, _ = svc.engine_value("hohmann-time")
    assert math.fabs(float(t) - math.pi * math.sqrt(a ** 3 / mu)) < 1e-6


def test_exercise_every_item_solved_and_verified():
    from academic_core.application.aero_exercises import AeroExerciseService
    svc = AeroExerciseService()
    assert len(svc.keys()) == len(set(svc.keys())) == 9
    for k in svc.keys():
        _value, verified, _ = svc.engine_value(k)
        assert verified, k


def test_exercise_answer_tolerance():
    from academic_core.application.aero_exercises import ANSWER_REL_TOL, AeroExerciseService
    svc = AeroExerciseService()
    value, _, _ = svc.engine_value("hohmann-leo-meo")
    rounded = f"{float(value):.4g}"
    ok = svc.check("hohmann-leo-meo", rounded)
    assert ok.correct and ok.relative_error <= ANSWER_REL_TOL
    assert ExecutionTrace.from_json(ok.trace_json).operation == MT.OPERATION
    assert not svc.check("hohmann-leo-meo", str(value * D("1.02"))).correct
    assert svc.check("hohmann-leo-meo", str(value).replace(".", ",")).correct  # coma decimal
    for bad in ("tres mil", "inf", "NaN"):
        with pytest.raises(Exception):
            svc.check("hohmann-leo-meo", bad)
    with pytest.raises(Exception):
        svc.get("no-existe")


# -- interfaz ----------------------------------------------------------------------------------

def _core(tmp_path):
    os.environ["ACORE_DATA_DIR"] = str(tmp_path / "db")
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    core = AcademicApp(Settings.load())
    core.settings.ensure_dirs()
    return core


def test_ui_transfer_section_shows_engine_values(qtbot, tmp_path):
    from academic_core.domain.circuits.orbital import EARTH
    from academic_core.ui.aerospace import OrbitPanel
    panel = OrbitPanel(_core(tmp_path))
    qtbot.addWidget(panel)
    panel.altitude_km.setText("200")
    panel.target_km.setText("35786")
    panel.rb_km.setText("")
    panel.compute_transfer()
    expected = P.hohmann_alrededor(mu=f"{EARTH.mu_m3_s2} m^3/s^2", body_radius=f"{EARTH.radius_m} m",
                                   altitude_1="200 km", altitude_2="35786 km")
    assert panel.last_transfer["hohmann"].dv_total_m_s == expected.dv_total_m_s
    assert f"{expected.dv_total_m_s / 1000:.4f}" in panel.transfer_label.text()
    assert panel.status.text() == "ÉXITO"
    panel.target_km.setText("93800")
    panel.rb_km.setText("500000")
    panel.compute_transfer()
    assert "Bielíptica" in panel.transfer_label.text()


def test_ui_transfer_bad_input_flags_error(qtbot, tmp_path):
    from academic_core.ui.aerospace import OrbitPanel
    panel = OrbitPanel(_core(tmp_path))
    qtbot.addWidget(panel)
    panel.target_km.setText("muy lejos")
    panel.compute_transfer()
    assert panel.status.text() == "ERROR" and panel.last_transfer == {}
    assert panel.transfer_label.text().startswith("error")
