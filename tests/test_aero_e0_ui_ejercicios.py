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
    "state": dict(mu="398600.4418 km^3/s^2", e="0.1", inclination="30 deg", raan="40 deg",
                  arg_perigee="60 deg", true_anomaly="10 deg", a="8000 km"),
    "propagate": dict(mu="398600.4418 km^3/s^2", r="7000 km; 0 km; 0 km", v="0 m/s; 7500 m/s; 1000 m/s",
                      time="3000 s"),
    "sun-sync": dict(mu="3.986004418E14 m^3/s^2", body_radius="6378.137 km", j2="0.00108263",
                     year="31556925.2 s", altitude="800 km"),
    "molniya": dict(mu="3.986004418E14 m^3/s^2", body_radius="6378.137 km", j2="0.00108263",
                    period="43082.05 s", perigee_altitude="500 km"),
    "gravity-turn": dict(mu="3.986004418E14 m^3/s^2", body_radius="6378.137 km", mass="120 t",
                         thrust="1.8 MN", isp="290 s", burn_time="150 s", cd="0.3", area="10 m^2",
                         pitch_time="10 s", kick="2 deg"),
    "sun": dict(jde="2448908.5"),
    "look-angles": dict(r="4000 km; -3000 km; 5500 km", v="-5 km/s; -2 km/s; 4 km/s", jd_ut="2461382.0",
                        latitude="40.4 deg", longitude="-3.7 deg", height="650 m",
                        equatorial_radius="6378.137 km", flattening="0.0033528106647474805",
                        rotation_rate="7.2921150E-5 rad/s"),
    "ground-track": dict(r="4000 km; -3000 km; 5500 km", jd_ut="2461382.0", equatorial_radius="6378.137 km",
                         flattening="0.0033528106647474805"),
    "coverage": dict(altitude="800 km", min_elevation="10 deg", body_radius="6378.137 km"),
    "eclipse": dict(altitude="400 km", beta="30 deg", body_radius="6378.137 km", mu="3.986004418E14 m^3/s^2"),
    "upper-atmosphere": dict(altitude="400 km"),
    "nutation": dict(jde="2446895.5"),
    "precession": dict(right_ascension="41.054063 deg", declination="49.227750 deg",
                       jde_from="2451545.0", jde_to="2462088.69"),
    "refraction": dict(apparent_altitude="0.5 deg"),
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


# -- evidencia F9 → maestría F10 ---------------------------------------------------------------

def test_exercise_evidence_reaches_mastery(tmp_path):
    from academic_core.application.aero_exercises import AeroExerciseService
    from academic_core.application.mastery import MasteryService
    from academic_core.domain import entities as E
    from academic_core.domain.planning import StudyConcept
    from academic_core.infrastructure.academic_store import MasteryRepository, PersonalRepository
    from academic_core.infrastructure.database import Database
    from academic_core.infrastructure.repositories import AcademicRepository
    db = Database(tmp_path / "a.db")
    ac, pe = AcademicRepository(db), PersonalRepository(db)
    ac.add_subject(E.Subject("subject:aero", "AE", "Aeroespacial", "AE"))
    ac.add_topic(E.Topic("topic:aero:t01", "subject:aero", "01", "Maniobras"))
    pe.add_concept(StudyConcept("concept:aero:c:00001", "subject:aero", "Hohmann"))
    mastery = MasteryService(repo=MasteryRepository(db), academic=ac, personal=pe)
    svc = AeroExerciseService()
    value, _, _ = svc.engine_value("hohmann-leo-meo")
    ok = svc.evidence("hohmann-leo-meo", f"{float(value):.4g}", student_id="al", session_id="s1",
                      assessment_id="q", concepts=("concept:aero:c:00001",), topic_ref="topic:aero:t01")
    assert ok.items[0].is_correct is True and ok.passed and ok.items[0].verified
    assert mastery.apply_evidence(ok)["applied"] == 1
    assert mastery.get_mastery("al", "concept:aero:c:00001").alpha > D(1)
    bad = svc.evidence("hohmann-leo-meo", str(value * 2), student_id="al", session_id="s2",
                       assessment_id="q", concepts=("concept:aero:c:00001",), topic_ref="topic:aero:t01")
    assert bad.items[0].is_correct is False and not bad.passed
    mastery.apply_evidence(bad)
    assert mastery.get_mastery("al", "concept:aero:c:00001").beta > D(1)
    # sin conceptos no se inventa ninguno; sin respuesta: omitido, sin veredicto
    none = svc.evidence("hohmann-leo-meo", "123", student_id="al", session_id="s3", assessment_id="q")
    assert none.items[0].concepts == () and mastery.apply_evidence(none)["applied"] == 0
    omitted = svc.evidence("hohmann-leo-meo", "  ", student_id="al", session_id="s4", assessment_id="q",
                           concepts=("concept:aero:c:00001",), topic_ref="topic:aero:t01")
    with pytest.raises(Exception):  # conceptos sin tema: no se inventa el tema
        svc.evidence("hohmann-leo-meo", "1", student_id="al", session_id="s5", assessment_id="q",
                     concepts=("concept:aero:c:00001",))
    assert omitted.items[0].reason == "omitted" and omitted.items[0].is_correct is None


def test_exercise_evidence_unverified_engine_gives_no_verdict(monkeypatch):
    from academic_core.application import aero_exercises as AX
    svc = AX.AeroExerciseService()
    real = svc.engine_value

    def unverified(key, student_id=None):
        value, _verified, trace = real(key, student_id)
        return value, False, trace

    monkeypatch.setattr(svc, "engine_value", unverified)
    ev = svc.evidence("hohmann-leo-meo", "1", student_id="a", session_id="s", assessment_id="q")
    assert ev.items[0].is_correct is None and ev.items[0].verified is False
    assert ev.items[0].reason == "needs_review"


def test_facade_exposes_aero_exercises(tmp_path):
    core = _core(tmp_path)
    assert core.aero_exercises.keys()[0] == "hohmann-leo-meo"


# -- vista gráfica de la transferencia ------------------------------------------------------------

def test_transfer_view_geometry_comes_from_engine_radii(qtbot, tmp_path):
    from academic_core.ui.aerospace import OrbitPanel
    panel = OrbitPanel(_core(tmp_path))
    qtbot.addWidget(panel)
    panel.altitude_km.setText("500")
    panel.target_km.setText("93800")
    panel.rb_km.setText("500000")
    panel.compute_transfer()
    h, b = panel.last_transfer["hohmann"], panel.last_transfer["bielliptic"]
    g = panel.transfer_view.geometry()
    assert g["circles"] == [h.r1_m, h.r2_m]
    (a0, c0, s0), (a1, c1, _), (a2, c2, _) = g["arcs"]
    # semielipse de Hohmann: perigeo en r1 (+x) y apogeo en r2 (−x) respecto al foco
    assert a0 - c0 == h.r1_m and a0 + c0 == h.r2_m and s0 == 1
    assert a1 - c1 == b.r1_m and a1 + c1 == b.rb_m      # r1 → rb
    assert a2 - c2 == b.r2_m and a2 + c2 == b.rb_m      # rb → r2
    assert g["extent_m"] == b.rb_m
    panel.transfer_view.resize(400, 300)
    img = panel.transfer_view.grab().toImage()
    colours = {img.pixel(x, y) for x in range(0, 400, 7) for y in range(0, 300, 7)}
    assert len(colours) > 2  # se ha pintado algo más que el fondo
    panel.target_km.setText("muy lejos")
    panel.compute_transfer()
    assert panel.transfer_view.geometry()["circles"] == []


def test_ui_exercise_panel_uses_service(qtbot, tmp_path):
    from academic_core.ui.aerospace import OrbitPanel
    core = _core(tmp_path)
    panel = OrbitPanel(core)
    qtbot.addWidget(panel)
    assert panel.exercise_combo.count() == len(core.aero_exercises.keys())
    key = panel.exercise_combo.currentData()
    assert core.aero_exercises.get(key).statement in panel.exercise_statement.text()
    value, _, _ = core.aero_exercises.engine_value(key)
    panel.exercise_answer.setText(f"{float(value):.5g}")
    panel.check_exercise()
    assert panel.last_exercise.correct and panel.exercise_result.text().startswith("Correcto")
    panel.exercise_answer.setText(str(value * 2))
    panel.check_exercise()
    assert not panel.last_exercise.correct and "No coincide" in panel.exercise_result.text()
    panel.exercise_answer.setText("mucho")
    panel.check_exercise()
    assert panel.last_exercise is None and panel.exercise_result.text().startswith("error")
    panel.exercise_combo.setCurrentIndex(3)
    assert panel.exercise_result.text() == "" and panel.exercise_answer.text() == ""


def test_ui_own_exercise_form_saves_checks_and_deletes(qtbot, tmp_path):
    """El formulario guarda solo lo que el motor resuelve y verifica; persiste por alumno."""
    from academic_core.ui.aerospace import ALUMNO, OrbitPanel
    core = _core(tmp_path)
    panel = OrbitPanel(core)
    qtbot.addWidget(panel)
    n0 = panel.exercise_combo.count()
    panel.own_key.setText("mi-hohmann")
    panel.own_statement.setText("Hohmann de 400 a 1000 km: ¿Δv total?")
    panel.own_kind.setCurrentIndex(panel.own_kind.findData("hohmann"))
    panel.own_data.setPlainText("mu = 3.986004418E14 m^3/s^2\nbody_radius = 6378.137 km\n"
                                "altitude_1 = 400 km\naltitude_2 = 1000 km\n")
    panel.own_asked.setText("dv_total_m_s")
    panel.own_unit.setText("m/s")
    panel.save_own_exercise()
    assert panel.own_result.text().startswith("Guardado"), panel.own_result.text()
    assert panel.exercise_combo.count() == n0 + 1
    assert panel.exercise_combo.currentData() == "mi-hohmann"
    assert "(propio)" in panel.exercise_combo.currentText()
    assert "400 a 1000" in panel.exercise_statement.text()
    # Oráculo float independiente (vis-viva), no el motor.
    mu, r1, r2 = 3.986004418e14, 6778137.0, 7378137.0
    at = (r1 + r2) / 2
    dv = ((mu / r1) ** .5 * ((r2 / at) ** .5 - 1)) + ((mu / r2) ** .5 * (1 - (r1 / at) ** .5))
    panel.exercise_answer.setText(f"{dv:.1f}")
    panel.check_exercise()
    assert panel.last_exercise.correct
    assert core.aero_exercises.attempts(ALUMNO)[0]["clave"] == "mi-hohmann"
    # Duplicado, línea sin «=» y magnitud que el motor no da: no se guarda nada.
    panel.save_own_exercise()
    assert panel.own_result.text().startswith("No se guarda")
    panel.own_key.setText("otro")
    panel.own_data.setPlainText("mu 3.986E14")
    panel.save_own_exercise()
    assert panel.own_result.text().startswith("No se guarda") and "=" in panel.own_result.text()
    assert len(core.aero_exercises.own(ALUMNO)) == 1
    # Un ejercicio del banco fijo no se borra; el propio sí.
    panel.exercise_combo.setCurrentIndex(0)
    panel.delete_own_exercise()
    assert panel.own_result.text().startswith("Solo se pueden borrar")
    panel.exercise_combo.setCurrentIndex(panel.exercise_combo.findData("mi-hohmann"))
    panel.delete_own_exercise()
    assert panel.own_result.text().startswith("Borrado")
    assert panel.exercise_combo.count() == n0 and core.aero_exercises.own(ALUMNO) == ()


def test_ui_ground_track_against_analytic_circular_track(qtbot, tmp_path):
    """Huella del panel frente a la huella analítica de una órbita circular en float:
    lat = asin(sin i · sin u), lon = atan2(cos i · sin u, cos u) − θ(t) (θ = GMST)."""
    from academic_core.domain.circuits.orbital import EARTH
    from academic_core.domain.circuits.orbital import orbit_state as OS
    from academic_core.ui.aerospace import OrbitPanel
    pts = OrbitPanel.solve_ground_track("420", "51.6", "2461381.5", "1.5", samples_per_orbit=24)
    a = float(EARTH.radius_m) + 420000.0
    n = math.sqrt(float(EARTH.mu_m3_s2) / a ** 3)
    inc = math.radians(51.6)
    th0 = math.radians(float(OS.gmst_deg(D("2461381.5"))))
    w_e = math.radians(360.98564736629) / 86400
    period = 2 * math.pi / n
    assert len(pts) == 37
    for k, (lat, lon) in enumerate(pts):
        t = period * k / 24
        u = n * t
        lat_o = math.degrees(math.asin(math.sin(inc) * math.sin(u)))
        lon_o = math.degrees(math.atan2(math.cos(inc) * math.sin(u), math.cos(u)) - th0 - w_e * t)
        lon_o = (lon_o + 180) % 360 - 180
        assert float(lat) == pytest.approx(lat_o, abs=1e-6)
        assert ((float(lon) - lon_o + 180) % 360) - 180 == pytest.approx(0, abs=1e-6)
    assert max(float(p[0]) for p in pts) <= 51.6 + 1e-9
    # Panel: botón → vista con tramos cortados en ±180°.
    panel = OrbitPanel(_core(tmp_path))
    qtbot.addWidget(panel)
    panel.track_orbits.setText("1")
    panel.compute_track()
    assert panel.track_view.isVisibleTo(panel) and panel.track_result.text().startswith("73 puntos")
    segs = panel.track_view.segments()
    assert sum(len(s) for s in segs) == 73
    for s in segs:
        assert all(abs(float(b[1]) - float(a_[1])) <= 180 for a_, b in zip(s, s[1:]))
    panel.track_inclination.setText("200")
    panel.compute_track()
    assert panel.track_result.text().startswith("error")
    eq = OrbitPanel.solve_ground_track("35786", "0", "2461381.5", "0.5", samples_per_orbit=8)
    assert all(abs(float(p[0])) < 1e-9 for p in eq)
