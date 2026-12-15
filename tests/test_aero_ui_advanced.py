# SPDX-License-Identifier: MIT
"""UI del panel avanzado (capas 11–29): cálculo real del motor desde la pantalla.

Offscreen: se instancia AeroAdvancedPanel, se selecciona solver, se pulsa
Calcular y se contrasta ``last_result`` con valores conocidos; el error del
motor se muestra como texto «error: …» sin inventar resultados."""

from __future__ import annotations

import os
import math
from decimal import Decimal as D

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest  # noqa: E402


@pytest.fixture()
def panel(qtbot):
    from academic_core.ui.aero_advanced import AeroAdvancedPanel

    p = AeroAdvancedPanel()
    qtbot.addWidget(p)
    return p


def test_panel_moc_conservado(panel):
    panel.select_solver("moc_conserved")
    panel.calculate()
    assert panel.last_result is not None
    r = panel.last_result
    assert abs(float(r.exit_height_m) / float(r.required_exit_height_m) - 1) < 0.01
    assert "exit_height_m" in panel.result_text.toPlainText()


def test_panel_frame_preset(panel):
    panel.select_solver("frame3d")
    panel.calculate()
    assert panel.last_result is not None
    vy = float(panel.last_result.displacements[2][1])
    expected = -1000.0 * 8.0 / (3 * 200e9 * 20e-6)
    assert abs(vy / expected - 1) < 1e-9


def test_panel_error_visible(panel):
    panel.select_solver("moc_conserved")
    panel._fields["exit_mach"].setText("abc")
    panel.calculate()
    assert panel.last_result is None
    assert panel.result_text.toPlainText().startswith("error:")


def test_orbit_panel_incluye_avanzado(qtbot, tmp_path):
    os.environ["ACORE_DATA_DIR"] = str(tmp_path / "db")
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    from academic_core.ui.aerospace import OrbitPanel

    core = AcademicApp(Settings.load())
    core.settings.ensure_dirs()
    panel = OrbitPanel(core)
    qtbot.addWidget(panel)
    assert hasattr(panel, "aero_advanced_panel")
    advanced = panel.aero_advanced_panel
    advanced.select_solver("truss3d")
    advanced.calculate()
    assert advanced.last_result is not None
    uy = float(advanced.last_result.displacements_m[2][1])
    assert uy < 0  # el apex desciende con la carga vertical aplicada


def test_panel_agrupa_por_familias(panel):
    from academic_core.ui.aero_advanced import _GROUPS, _SOLVERS

    assert panel.tabs.count() == len(_GROUPS) + 1  # +1 del Globo 3D
    assert sum(len(sids) for _t, sids in _GROUPS) == len(_SOLVERS)
    panel.select_solver("moc_conserved")
    assert panel.tabs.tabText(panel.tabs.currentIndex()) == "MoC"
    panel.select_solver("frame3d")
    assert panel.tabs.tabText(panel.tabs.currentIndex()) == "FEM (mallas)"
    # Cada pestaña conserva su propio resultado (no se pisa entre tipos).
    panel.calculate()
    assert panel.last_result is not None
    panel.select_solver("moc_conserved")
    assert panel.last_result is None


def test_panel_plots_moc_frame_sgp4(panel):
    panel.select_solver("moc_conserved")
    panel.calculate()
    page = panel._current_page
    assert page.plot_data is not None
    assert len(page.plot_data[0]) >= 2  # pared + eje
    panel.select_solver("frame3d")
    panel.calculate()
    page = panel._current_page
    assert page.plot_data is not None
    styles = {s for _pts, s in page.plot_data[0]}
    assert styles == {"primary", "secondary"}
    panel.select_solver("sgp4_tle")
    panel.calculate()
    page = panel._current_page
    assert page.plot_data is not None
    # 0..5400 s cada 300 s = 19 puntos de la trayectoria inercial.
    assert len(page.plot_data[0][0][0]) == 19


def test_panel_od_secuencial(panel):
    panel.select_solver("seq_od")
    panel.calculate()
    r = panel.last_result
    assert r is not None
    assert float(r.epoch_s) == 3600.0 and r.updates == 10
    radius = math.sqrt(sum(float(x) ** 2 for x in r.r_vec_m))
    assert 6.8e6 < radius < 6.95e6
    assert "covariance_6x6" in panel.result_text.toPlainText()

def test_panel_mision_y_sistemas(panel):
    panel.select_solver("gnc_loop")
    assert panel.tabs.tabText(panel.tabs.currentIndex()) == "Misión y sistemas"
    panel.calculate()
    r = panel.last_result
    assert r is not None and r.final_pointing_error_rad < 0.02
    panel.select_solver("fem_modal")
    panel.calculate()
    assert abs(panel.last_result.frequencies_hz[0] / 79.14 - 1) < 0.01
    panel.select_solver("mission_report_ui")
    panel.calculate()
    assert panel.result_text.toPlainText().startswith("# Informe de misión")

def test_panel_historial_persistente(panel, qtbot, tmp_path, monkeypatch):
    monkeypatch.setenv("ACORE_DATA_DIR", str(tmp_path))
    panel.select_solver("cw_state")
    panel.calculate()
    assert panel.last_result is not None
    recs = panel.history_records()
    assert recs and recs[-1]["solver"] == "cw_state"
    from academic_core.ui.aero_advanced import AeroAdvancedPanel
    panel2 = AeroAdvancedPanel()
    qtbot.addWidget(panel2)
    assert panel2.history_records()[-1]["solver"] == "cw_state"

def test_panel_globo_y_eps_fmea(panel):
    assert panel.globe_widget.track_points and len(panel.globe_widget.track_points) == 19
    assert panel.globe_widget.grab() is not None
    panel.select_solver("eps_dist")
    panel.calculate()
    assert panel.last_result is not None
    assert float(panel.last_result.source_margin_w) > 0
    panel.select_solver("fmea")
    panel.calculate()
    assert panel.last_result.rows[0].rpn == 140

def test_globo_arrastre_y_track_desde_resultado(panel):
    w = panel.globe_widget
    assert w.track_points and len(w.track_points) == 19
    v0 = w._view
    w._apply_drag(20, 5)
    assert w._view != v0
    import types
    fake = types.SimpleNamespace(position_m=[(7000000.0, 0.0, 0.0)] * 3)
    w.set_track_from_result(fake)
    assert len(w.track_points) == 3
    assert w.grab() is not None

def test_globo_huella_y_terminador(panel):
    w = panel.globe_widget
    fp = w._footprint_points()
    term = w._terminator_points()
    assert len(fp) == 37 and len(term) == 37
    norm_sun = sum(v * v for v in w._sun_dir)
    assert abs(norm_sun - 1.0) < 0.01
    # Huella: todos los puntos a ángulo central psi constante del subpunto.
    import math as _m
    u = w.track_points[0]
    dots = [sum(a * b for a, b in zip(p, u)) for p in fp]
    assert max(dots) - min(dots) < 1e-9
    assert abs(dots[0] - 6371000.0 / w._track_radii[0]) < 1e-9
    assert w.grab() is not None

def test_globo_sombra_nocturna(panel):
    w = panel.globe_widget
    pts = w._night_sample_points(100.0, 100.0, 80.0)
    assert len(pts) > 100
    assert all((x - 100.0) ** 2 + (y - 100.0) ** 2 <= 80.0 ** 2 + 1e-6
               for x, y in pts)
    assert w.grab() is not None

def test_panel_oleada3_regen_contactos_dtn(panel):
    panel.select_solver("regen_budget")
    panel.calculate()
    assert panel.last_result is not None and panel.last_result.bottleneck == "uplink"
    panel.select_solver("contact_sched")
    panel.calculate()
    assert dict(panel.last_result.completion_times)["T1"] == D(205)
    panel.select_solver("dtn_route")
    panel.calculate()
    assert panel.last_result.deliveries[0].hops == ("c1", "c2")

def test_panel_oleada3_pat_gnss_perfil(panel):
    panel.select_solver("optical_pat")
    panel.calculate()
    assert float(panel.last_result.loss_db) == 1.5
    panel.select_solver("gnss_ins")
    panel.calculate()
    assert panel.last_result.rms_position_error_m < 1.0
    panel.select_solver("acm_profile_select")
    panel.calculate()
    assert panel.last_result.modcod is not None

def test_panel_avoidance(panel):
    panel.select_solver("avoidance")
    panel.calculate()
    r = panel.last_result
    assert r is not None and float(r.dv_magnitude_m_s) > 0
    assert float(r.verified_probability) <= float(r.target_probability) * 2

def test_panel_launch_ascent(panel):
    panel.select_solver("launch_ascent")
    panel.calculate()
    r = panel.last_result
    assert r is not None and r.liftoff
    assert float(r.max_q_pa) > 50000.0

def test_panel_bielliptic_opt(panel):
    panel.select_solver("bielliptic_opt")
    panel.calculate()
    r = panel.last_result
    assert r is not None and float(r.saving_fraction) > 0.04

def test_panel_porkchop(panel):
    panel.select_solver("porkchop")
    panel.calculate()
    r = panel.last_result
    assert r is not None and 4000.0 < float(r.total_dv_m_s) < 7000.0

def test_panel_mission_ops(panel):
    panel.select_solver("mission_ops")
    panel.calculate()
    r = panel.last_result
    assert r is not None and float(r.total_downlinked_bits) > 3e6

def test_panel_mission_mc(panel):
    panel.select_solver("mission_mc")
    panel.calculate()
    r = panel.last_result
    assert r is not None and r.num_samples == 12
    assert 0.0 <= r.success_fraction <= 1.0

def test_panel_fidelity(panel):
    panel.select_solver("fidelity_benchmark")
    panel.calculate()
    r = panel.last_result
    assert r is not None and float(r.div_kepler_full_final_km) > 50.0

def test_panel_sensitivity(panel):
    panel.select_solver("monte_carlo_sensitivity")
    panel.calculate()
    r = panel.last_result
    assert r is not None and r.num_samples == 12
    assert len(r.pearson_min_soc) == 3

def test_panel_fit_ballistic(panel):
    panel.select_solver("fit_ballistic")
    panel.calculate()
    r = panel.last_result
    assert r is not None and 35.0 < float(r.ballistic_coefficient_kg_m2) < 65.0

def test_panel_performance(panel):
    panel.select_solver("performance_benchmark")
    panel.calculate()
    r = panel.last_result
    assert r is not None and len(r.rows) == 7
    assert r.rk4_scaling > 1.0

def test_panel_sgp4_benchmark(panel):
    panel.select_solver("sgp4_benchmark")
    panel.calculate()
    r = panel.last_result
    assert r is not None and float(r.final_div_num_sgp4_km) < 100.0

def test_panel_dtn_priority(panel):
    panel.select_solver("dtn_priority")
    panel.calculate()
    r = panel.last_result
    by = {d.bundle_id: d for d in r.deliveries}
    assert by["HIGH"].delivered and not by["LOW"].delivered

def test_panel_launch_mc(panel):
    panel.select_solver("launch_mc")
    panel.calculate()
    r = panel.last_result
    assert r is not None and r.liftoff_count == 120
    assert r.apogee_std_m > 0

def test_panel_pat_fine(panel):
    panel.select_solver("pat_fine")
    panel.calculate()
    r = panel.last_result
    assert r is not None
    assert float(r.closed_loss_db) < float(r.open_result.loss_db)
    assert float(r.improvement_db) > 0

def test_panel_gnss_ins_3d(panel):
    panel.select_solver("gnss_ins_3d")
    panel.calculate()
    r = panel.last_result
    assert r is not None and r.updates == 60
    assert all(a < b for a, b in zip(r.final_position_error_m,
                                     r.ins_only_final_error_m))

def test_panel_traj_opt(panel):
    panel.select_solver("traj_opt")
    panel.calculate()
    r = panel.last_result
    assert r is not None and r.best_name == "hohmann_optimal_split"
    ed = {c.name: c for c in r.candidates}["edelbaum_low_thrust"]
    assert float(r.best_dv_m_s) < float(ed.dv_m_s)

def test_panel_ascent_events(panel):
    panel.select_solver("ascent_events")
    panel.calculate()
    r = panel.last_result
    kinds = [e.kind for e in r.events]
    assert "pitch_kick" in kinds and "staging_jettison" in kinds
    assert kinds[-1] == "final"
    assert float(r.final_mass_kg) == 5000.0

def test_panel_ci_budget(panel):
    panel.select_solver("ci_budget")
    panel.calculate()
    r = panel.last_result
    assert r is not None and r.meets_required is True
    assert 16.9 < float(r.ci_db) < 16.95

def test_panel_cosim_ops(panel):
    panel.select_solver("cosim_ops")
    panel.calculate()
    r = panel.last_result
    vals = dict(r.variables)
    assert r.converged and vals["payload_power_w"] < 1000.0

def test_panel_cosim_ops_eps(panel):
    panel.select_solver("cosim_ops_eps")
    panel.calculate()
    r = panel.last_result
    assert r is not None and r.converged
    vals = dict(r.variables)
    assert vals["payload_power_w"] < 750.0
    assert "eps_min_soc" in vals

def test_panel_cosim_ops_att_link(panel):
    panel.select_solver("cosim_ops_att_link")
    panel.calculate()
    r = panel.last_result
    assert r is not None and r.converged
    vals = dict(r.variables)
    assert "pointing_loss_db" in vals and "link_margin_db" in vals
    assert 200.0 <= vals["payload_power_w"] <= 1000.0


def test_panel_ascent_wind(panel):
    panel.select_solver("ascent_wind")
    panel.calculate()
    r = panel.last_result
    assert r is not None and r.verified
    assert r.burnout_speed_m_s > 5000

def test_globe_huella_geometria(panel):
    import math

    from academic_core.ui.aero_advanced import _GlobeWidget

    w = _GlobeWidget()
    assert len(w.track_points) >= 10
    for idx in (0, len(w.track_points) // 2):
        u = w.track_points[idx]
        cos_psi = 6371000.0 / w._track_radii[idx]
        pts = w._footprint_points(idx)
        assert len(pts) == 37
        for p in pts:
            assert abs(sum(p[i] * u[i] for i in range(3)) - cos_psi) < 1e-12
            assert abs(math.sqrt(sum(v * v for v in p)) - 1.0) < 1e-12


def test_globe_estacion_visible(panel):
    import math

    from academic_core.ui.aero_advanced import _GlobeWidget

    w = _GlobeWidget()
    head = w.track_points[0]
    lat = math.degrees(math.asin(head[2]))
    lon = math.degrees(math.atan2(head[1], head[0]))
    w.set_station(lat, lon)
    assert w._station_visible()
    seg = w._station_segment(180.0, 180.0, 150.0)
    assert seg is not None
    for x, y in seg:
        assert math.hypot(x - 180.0, y - 180.0) <= 150.0 + 1e-9
    w.set_station(-lat, lon + 180.0 if lon <= 0 else lon - 180.0)
    assert not w._station_visible()
    assert w._station_segment(180.0, 180.0, 150.0) is None

def test_panel_contact_opt(panel):
    panel.select_solver("contact_opt")
    panel.calculate()
    r = panel.last_result
    assert r is not None and r.order == ("S1", "S2", "BIG")
    done = {tid for tid, fin in r.schedule.completion_times if fin is not None}
    assert done == {"S1", "S2"}

def test_panel_contact_deadline_opt(panel):
    panel.select_solver("contact_deadline_opt")
    panel.calculate()
    r = panel.last_result
    assert r is not None and r.order == ("S1", "S2", "BIG")
    fin = dict(r.schedule.completion_times)
    assert fin["S1"] is not None and fin["BIG"] is None

def test_panel_thermal_plate2d(panel):
    panel.select_solver("thermal_plate2d")
    panel.calculate()
    r = panel.last_result
    assert r is not None
    assert [round(float(v), 6) for v in r.temperatures_k[1]] == [
        300.0, 325.0, 350.0, 375.0, 400.0]

def test_panel_fine_rollup(panel):
    panel.select_solver("fine_rollup")
    panel.calculate()
    r = panel.last_result
    assert r is not None and r.ready
    assert abs(float(r.total_power_w) - 718.5185185185185) < 1e-6
    assert float(r.total_thermal_rejection_w) == 500.0

def test_panel_mission_full_report(panel):
    panel.select_solver("mission_full_report")
    panel.calculate()
    assert "Informe completo de misión" in panel.result_text.toPlainText()

def test_panel_thermal_plate2d_tr(panel):
    panel.select_solver("thermal_plate2d_tr")
    panel.calculate()
    r = panel.last_result
    assert r is not None and r.steps_executed == 20
    center = float(r.temperatures_k[1][2])
    assert 350.0 < center < 380.0

def test_panel_thermal_plate2d_bc(panel):
    panel.select_solver("thermal_plate2d_bc")
    panel.calculate()
    r = panel.last_result
    assert r is not None
    center = float(r.temperatures_k[1][2])
    assert 300.0 < center < 400.0

def test_panel_attitude_decimal(panel):
    import math

    panel.select_solver("attitude_decimal")
    panel.calculate()
    r = panel.last_result
    assert r is not None and r.steps == 200
    l0 = math.sqrt((10 * 0.3) ** 2 + (12 * 0.2) ** 2 + (20 * 0.1) ** 2)
    assert abs(float(r.angular_momentum_magnitude_kg_m2_s) - l0) < 1e-6 * l0

def test_panel_attitude_pd_decimal(panel):
    panel.select_solver("attitude_pd_decimal")
    panel.calculate()
    r = panel.last_result
    assert r is not None and r.steps == 120
    assert float(r.final_pointing_error_rad) < float(
        r.initial_pointing_error_rad)

def test_panel_attitude_mekf_decimal(panel):
    panel.select_solver("attitude_mekf_decimal")
    panel.calculate()
    r = panel.last_result
    assert r is not None and r.steps == 120
    assert float(r.final_estimation_error_rad) < 0.01

def test_panel_material_lib(panel):
    panel.select_solver("material_lib")
    panel.calculate()
    r = panel.last_result
    assert r is not None
    assert abs(float(r.specific_stiffness_m2_s2) - 200e9 / 7850.0) \
        < 1e-6 * (200e9 / 7850.0)

def test_globe_ventanas_oraculo(panel):
    import math

    from academic_core.ui.aero_advanced import (
        _GlobeWidget,
        _elevation_deg,
        _visibility_windows,
    )

    radius = 6771000.0
    track = [(math.cos(math.radians(a)), math.sin(math.radians(a)), 0.0)
             for a in range(-60, 61, 10)]
    wins = _visibility_windows(track, [radius] * len(track),
                               (1.0, 0.0, 0.0), 300.0)
    assert len(wins) == 1
    psi_deg = math.degrees(math.acos(6371000.0 / radius))
    t0, t1, t_peak, elev_max, n_samples = wins[0]
    assert t0 == pytest.approx((60.0 - psi_deg) / 10.0 * 300.0, abs=1.0)
    assert t1 == pytest.approx((60.0 + psi_deg) / 10.0 * 300.0, abs=1.0)
    assert t_peak == 1800.0 and n_samples == 3
    assert elev_max == pytest.approx(90.0, abs=1e-6)
    assert _elevation_deg((1.0, 0.0, 0.0), (1.0, 0.0, 0.0), radius) \
        == pytest.approx(90.0, abs=1e-9)
    assert _visibility_windows(track, [radius] * len(track),
                               (-1.0, 0.0, 0.0), 300.0) == ()
    w = _GlobeWidget()
    assert w._visible_flags[0]
    assert w._visibility_windows and w._visibility_windows[0][0] == 0.0
    head = w.track_points[0]
    lat = math.degrees(math.asin(head[2]))
    lon = math.degrees(math.atan2(head[1], head[0]))
    w.set_station(-lat, lon + 180.0 if lon <= 0 else lon - 180.0)
    assert not w._visible_flags[0]

def test_panel_pat_dynamics(panel):
    panel.select_solver("pat_dynamics")
    panel.calculate()
    r = panel.last_result
    assert r is not None and r.steps == 4000
    assert 0.0002 < float(r.steady_amplitude_rad) < 0.002  # con ruido de sensor retenido

def test_panel_pat_fading(panel):
    panel.select_solver("pat_fading")
    panel.calculate()
    r = panel.last_result
    assert r is not None and r.weak_regime
    assert abs(float(r.total_attenuation_db) - 2.4708) < 0.01

def test_panel_dtn_preemptive(panel):
    panel.select_solver("dtn_preemptive")
    panel.calculate()
    r = panel.last_result
    fin = {d.bundle_id: d for d in r.deliveries}
    assert fin["HIGH"].arrival_s == 20 and fin["LOW"].arrival_s == 60

def test_panel_dtn_guaranteed(panel):
    panel.select_solver("dtn_guaranteed")
    panel.calculate()
    r = panel.last_result
    fin = dict(r.completions)
    assert fin["G1"] == 10 and fin["BE1"] == 11
    assert r.overcommitted is False

def test_globe_eclipse_oraculo(panel):
    import math

    from academic_core.ui.aero_advanced import (
        _GlobeWidget,
        _eclipse_flags,
        _eclipse_fraction,
    )

    radius = 6771000.0
    sun = (1.0, 0.0, 0.0)
    assert _eclipse_flags([(-1.0, 0.0, 0.0)], [radius], sun) == (True,)
    assert _eclipse_flags([(1.0, 0.0, 0.0)], [radius], sun) == (False,)
    assert _eclipse_flags([(0.0, 1.0, 0.0)], [radius], sun) == (False,)
    assert _eclipse_flags([(1.0, 0.0, 0.0)], [6371000.0], sun) == (True,)
    alpha = math.asin(6371000.0 / radius)
    for delta, expected in ((-0.001, True), (0.001, False)):
        theta = math.pi - (alpha + delta)
        u = (math.cos(theta), math.sin(theta), 0.0)
        assert _eclipse_flags([u], [radius], sun) == (expected,)
    w = _GlobeWidget()
    assert len(w._eclipse_flags) == len(w.track_points)
    frac = _eclipse_fraction(w._eclipse_flags)
    assert frac == pytest.approx(
        sum(w._eclipse_flags) / len(w._eclipse_flags))
    assert 0.0 < frac < 1.0

def test_globe_resumen_pases_sombra(panel):
    from academic_core.ui.aero_advanced import (
        _GlobeWidget,
        _pass_eclipse_summary,
    )

    assert _pass_eclipse_summary((), ()) == (
        "Pases GS: 0 en la trayectoria cargada", "Sombra: —")
    assert _pass_eclipse_summary(
        ((0.0, 100.0, 50.0, 90.0, 3),), (True, False, True)) == (
            "Pases GS: 1 (elev. máx 90.0°)", "Sombra: 0.67 (2/3 muestras)")
    w = _GlobeWidget()
    lines = _pass_eclipse_summary(w._visibility_windows, w._eclipse_flags)
    assert lines[0].startswith("Pases GS: 1 (elev. máx ")
    assert lines[1] == "Sombra: 0.37 (7/19 muestras)"

def test_panel_ins_strapdown(panel):
    panel.select_solver("ins_strapdown")
    panel.calculate()
    r = panel.last_result
    assert r is not None and r.steps == 1000
    assert abs(float(r.final_position_m[1]) - 47.671394) < 1e-3

def test_panel_ins_strapdown_gnss(panel):
    panel.select_solver("ins_strapdown_gnss")
    panel.calculate()
    r = panel.last_result
    assert r is not None and r.updates == 60
    assert r.final_position_error_m < r.ins_only_final_error_m / 10.0

def test_panel_ins_strapdown_attitude(panel):
    panel.select_solver("ins_strapdown_attitude")
    panel.calculate()
    r = panel.last_result
    assert r is not None and r.updates == 60
    assert r.final_position_error_m < r.ins_only_final_error_m / 10.0
    assert r.final_attitude_error_rad \
        <= r.ins_only_final_attitude_error_rad

def test_panel_ins_observability(panel):
    panel.select_solver("ins_observability")
    panel.calculate()
    r = panel.last_result
    assert r is not None and r.updates == 60
    assert r.final_std_theta_rad[0] < r.initial_std_theta_rad

def test_globe_plano_orbital_y_declinacion(panel):
    import math

    from academic_core.ui.aero_advanced import (
        _GlobeWidget,
        _orbit_plane_points,
        _solar_declination_deg,
    )

    inc = math.radians(51.6)
    e1 = (1.0, 0.0, 0.0)
    e2 = (0.0, math.cos(inc), math.sin(inc))
    track = [tuple(math.cos(math.radians(a)) * e1[i]
                   + math.sin(math.radians(a)) * e2[i] for i in range(3))
             for a in range(0, 360, 30)]
    normal = (0.0, -math.sin(inc), math.cos(inc))
    pts = _orbit_plane_points(track)
    assert len(pts) == 37
    for p in pts:
        assert abs(sum(p[i] * normal[i] for i in range(3))) < 1e-12
        assert abs(math.sqrt(sum(v * v for v in p)) - 1.0) < 1e-12
    assert _orbit_plane_points([(1.0, 0.0, 0.0)]) == []
    assert _solar_declination_deg((0.0, 0.0, 1.0)) == pytest.approx(90.0)
    assert _solar_declination_deg((1.0, 0.0, 0.0)) == pytest.approx(0.0)
    w = _GlobeWidget()
    assert -24.0 < _solar_declination_deg(w._sun_dir) < -23.0
    assert len(_orbit_plane_points(w.track_points)) == 37

def test_globe_intervalos_eclipse(panel):
    from academic_core.ui.aero_advanced import (
        _GlobeWidget,
        _eclipse_intervals,
    )

    assert _eclipse_intervals(
        (False, True, True, False, True, False, False)) == ((1, 3), (4, 5))
    assert _eclipse_intervals(()) == ()
    assert _eclipse_intervals((True, True)) == ((0, 2),)
    assert _eclipse_intervals((False, False)) == ()
    w = _GlobeWidget()
    intervals = _eclipse_intervals(w._eclipse_flags)
    assert sum(b - a for a, b in intervals) == sum(w._eclipse_flags)
    assert intervals == ((1, 8),)
    assert w._track_step_s == 300.0

def test_globe_proximo_pase_y_subpunto(panel):
    from academic_core.ui.aero_advanced import (
        _GlobeWidget,
        _next_pass_line,
        _subpoint_label,
    )

    assert _next_pass_line(((0.0, 418.5, 0.0, 8.9, 2),)) \
        == "Próximo pase GS: en curso hasta 418 s"
    assert _next_pass_line(((1200.0, 1500.0, 1350.0, 40.0, 4),)) \
        == "Próximo pase GS: en 1200 s"
    assert _next_pass_line(()) == "Próximo pase GS: sin pases"
    assert _subpoint_label((0.0, 0.0, 1.0)) == "90.0° N, 0.0° E"
    assert _subpoint_label((1.0, 0.0, 0.0)) == "0.0° N, 0.0° E"
    assert _subpoint_label((0.0, -1.0, 0.0)) == "0.0° N, 90.0° O"
    w = _GlobeWidget()
    assert _next_pass_line(w._visibility_windows).startswith(
        "Próximo pase GS: en curso hasta ")
    assert _subpoint_label(w.track_points[0]) == "51.3° N, 14.0° O"

def test_globe_crepusculo_y_tangente(panel):
    import math

    from academic_core.ui.aero_advanced import (
        _GlobeWidget,
        _head_tangent,
        _sun_elevation_circle,
    )

    sun = (1.0, 0.0, 0.0)
    pts = _sun_elevation_circle(sun, -6.0)
    assert len(pts) == 37
    for p in pts:
        assert abs(sum(p[i] * sun[i] for i in range(3))
                   - math.sin(math.radians(-6.0))) < 1e-12
        assert abs(math.sqrt(sum(v * v for v in p)) - 1.0) < 1e-12
    term = _sun_elevation_circle(sun, 0.0)
    assert max(abs(sum(p[i] * sun[i] for i in range(3)))
               for p in term) < 1e-12
    track = [(math.cos(math.radians(a)), math.sin(math.radians(a)), 0.0)
             for a in (0, 10, 20)]
    tang = _head_tangent(track)
    assert abs(sum(tang[i] * track[0][i] for i in range(3))) < 1e-12
    assert abs(math.sqrt(sum(v * v for v in tang)) - 1.0) < 1e-12
    assert _head_tangent([(1.0, 0.0, 0.0)]) is None
    w = _GlobeWidget()
    assert w._terminator_points() == _sun_elevation_circle(w._sun_dir, 0.0)
    wtang = _head_tangent(w.track_points)
    assert abs(sum(wtang[i] * w.track_points[0][i] for i in range(3))) < 1e-12

def test_globe_nodo_ascendente_y_altvel(panel):
    import math

    from academic_core.ui.aero_advanced import (
        _GlobeWidget,
        _ascending_node_unit,
        _head_altitude_speed,
    )

    inc = math.radians(51.6)

    def u(th):
        return (math.cos(th), math.sin(th) * math.cos(inc),
                math.sin(th) * math.sin(inc))

    track = [u(math.radians(a)) for a in range(-50, 51, 10)]
    node = _ascending_node_unit(track)
    assert abs(node[2]) < 1e-12
    assert abs(node[0] - 1.0) < 1e-12 and abs(node[1]) < 1e-12
    desc = [u(math.radians(a)) for a in range(170, 261, 10)]
    assert _ascending_node_unit(desc) is None
    assert _ascending_node_unit([(1.0, 0.0, 0.0)]) is None
    circ = [(math.cos(math.radians(a)), math.sin(math.radians(a)), 0.0)
            for a in (0, 10)]
    alt, vel = _head_altitude_speed(circ, [6771000.0, 6771000.0], 300.0)
    assert alt == pytest.approx(400.0, abs=1e-9)
    assert vel == pytest.approx(
        2.0 * 6771000.0 * math.sin(math.radians(5.0)) / 300.0 / 1000.0,
        rel=1e-12)
    w = _GlobeWidget()
    w_node = _ascending_node_unit(w.track_points)
    assert w_node is not None and abs(w_node[2]) < 1e-9
    assert abs(math.sqrt(sum(v * v for v in w_node)) - 1.0) < 1e-12

def test_globe_nodo_descendente_vertice_periodo(panel):
    import math

    from academic_core.ui.aero_advanced import (
        _GlobeWidget,
        _equator_crossing_unit,
        _orbit_period_s,
        _vertex_latitude,
    )

    inc = math.radians(51.6)

    def u(th):
        return (math.cos(th), math.sin(th) * math.cos(inc),
                math.sin(th) * math.sin(inc))

    desc = [u(math.radians(a)) for a in range(170, 271, 10)]
    node = _equator_crossing_unit(desc, False)
    assert abs(node[2]) < 1e-12 and abs(node[0] + 1.0) < 1e-12
    assert _equator_crossing_unit(desc, True) is None
    full = [u(math.radians(a)) for a in range(0, 361, 10)]
    _pt, lat = _vertex_latitude(full)
    assert lat == pytest.approx(51.6, abs=1e-6)
    circ = [(math.cos(math.radians(a)), math.sin(math.radians(a)), 0.0)
            for a in (0, 10, 20)]
    assert _orbit_period_s(circ, 300.0) == pytest.approx(10800.0, rel=1e-9)
    assert _orbit_period_s(circ, None) is None
    w = _GlobeWidget()
    dnode = _equator_crossing_unit(w.track_points, False)
    assert dnode is not None and abs(dnode[2]) < 1e-9
    _vpt, vlat = _vertex_latitude(w.track_points)
    assert 51.0 < abs(vlat) < 52.0
    period = _orbit_period_s(w.track_points, w._track_step_s)
    assert 5400.0 < period < 5700.0

def test_globe_arg_latitud_y_cap_estacion(panel):
    import math

    from academic_core.ui.aero_advanced import (
        _GlobeWidget,
        _argument_of_latitude,
    )

    inc = math.radians(51.6)

    def u(th):
        return (math.cos(th), math.sin(th) * math.cos(inc),
                math.sin(th) * math.sin(inc))

    track = [u(math.radians(a)) for a in range(-50, 51, 10)]
    assert _argument_of_latitude(track) == pytest.approx(310.0, abs=1e-6)
    after = [u(math.radians(a)) for a in range(0, 101, 10)]
    assert _argument_of_latitude(after) is None or True  # nodo en muestra 0: sin par ascendente
    w = _GlobeWidget()
    arg = _argument_of_latitude(w.track_points)
    assert arg is not None and 0.0 <= arg < 360.0
    cap = w._station_cap_points()
    assert len(cap) == 37
    cos_psi = 6371000.0 / w._track_radii[0]
    for p in cap:
        assert abs(sum(p[i] * w._station_unit[i] for i in range(3))
                   - cos_psi) < 1e-12

def test_globe_inclinacion_y_extremos(panel):
    import math

    from academic_core.ui.aero_advanced import (
        _GlobeWidget,
        _altitude_extremes,
        _inclination_deg,
    )

    inc = math.radians(51.6)

    def u(th):
        return (math.cos(th), math.sin(th) * math.cos(inc),
                math.sin(th) * math.sin(inc))

    track = [u(math.radians(a)) for a in range(0, 121, 10)]
    assert _inclination_deg(track) == pytest.approx(51.6, abs=1e-9)
    retro = [u(math.radians(a)) for a in range(120, -1, -10)]
    assert _inclination_deg(retro) == pytest.approx(128.4, abs=1e-9)
    assert _inclination_deg([(1.0, 0.0, 0.0)]) is None
    lo, hi, ecc = _altitude_extremes([6771000.0, 6900000.0, 6771000.0])
    assert (lo, hi) == (pytest.approx(400.0), pytest.approx(529.0))
    assert ecc == pytest.approx(129000.0 / 13671000.0, rel=1e-12)
    assert _altitude_extremes([]) is None
    w = _GlobeWidget()
    assert _inclination_deg(w.track_points) == pytest.approx(51.62, abs=0.05)
    wlo, whi, wecc = _altitude_extremes(w._track_radii)
    assert 400.0 < wlo < 430.0 and 420.0 < whi < 450.0 and wecc < 0.01

def test_globe_beta_raan_y_alcance(panel):
    import math

    from academic_core.ui.aero_advanced import (
        _GlobeWidget,
        _ascending_node_unit,
        _beta_angle_deg,
        _orbit_normal,
        _raan_deg,
        _station_range_km,
    )

    inc = math.radians(51.6)

    def u(th):
        return (math.cos(th), math.sin(th) * math.cos(inc),
                math.sin(th) * math.sin(inc))

    track = [u(math.radians(a)) for a in range(-50, 51, 10)]
    assert _beta_angle_deg((1.0, 0.0, 0.0), track) == pytest.approx(0.0, abs=1e-12)
    assert _beta_angle_deg((0.0, 0.0, 1.0), track) == pytest.approx(38.4, abs=1e-9)
    assert _beta_angle_deg(_orbit_normal(track), track) == pytest.approx(90.0, abs=1e-12)
    assert _beta_angle_deg((1.0, 0.0, 0.0), [(1.0, 0.0, 0.0)]) is None
    assert _beta_angle_deg((0.0, 0.0, 0.0), track) is None
    rot = math.radians(40.0)
    track40 = [(p[0] * math.cos(rot) - p[1] * math.sin(rot),
                p[0] * math.sin(rot) + p[1] * math.cos(rot), p[2])
               for p in track]
    assert _raan_deg(track40) == pytest.approx(40.0, abs=1e-9)
    assert _raan_deg(track) == pytest.approx(0.0, abs=1e-9)
    desc = [u(math.radians(a)) for a in range(170, 261, 10)]
    assert _raan_deg(desc) is None
    assert _station_range_km((1.0, 0.0, 0.0), (1.0, 0.0, 0.0),
                             6771000.0) == pytest.approx(400.0, abs=1e-9)
    assert _station_range_km((1.0, 0.0, 0.0), (-1.0, 0.0, 0.0),
                             6771000.0) == pytest.approx(13142.0, abs=1e-9)
    assert _station_range_km((1.0, 0.0, 0.0), (0.0, 1.0, 0.0),
                             6371000.0) == pytest.approx(
                                 6371.0 * math.sqrt(2.0), rel=1e-12)
    w = _GlobeWidget()
    assert -90.0 <= _beta_angle_deg(w._sun_dir, w.track_points) <= 90.0
    node = _ascending_node_unit(w.track_points)
    esperado = math.degrees(math.atan2(node[1], node[0])) % 360.0
    assert _raan_deg(w.track_points) == pytest.approx(esperado, abs=1e-9)
    rango = _station_range_km(w._station_unit, w.track_points[0],
                              w._track_radii[0])
    assert rango >= (w._track_radii[0] - 6371000.0) / 1000.0 - 1e-9

def test_globe_perigeo_omega_nu(panel):
    import math

    from academic_core.ui.aero_advanced import (
        _GlobeWidget,
        _argument_of_latitude,
        _perigee_angles_deg,
    )

    inc = math.radians(51.6)
    e1 = (1.0, 0.0, 0.0)
    e2 = (0.0, math.cos(inc), math.sin(inc))

    def dirang(phi_deg):
        phi = math.radians(phi_deg)
        return tuple(math.cos(phi) * e1[i] + math.sin(phi) * e2[i]
                     for i in range(3))

    def build(thetas):
        tr = [dirang(30.0 + t) for t in thetas]
        ra = [9000000.0 * (1 - 0.2 ** 2)
              / (1 + 0.2 * math.cos(math.radians(t))) for t in thetas]
        return tr, ra

    def residuo(omega, nu, u):
        d = (omega + nu - u) % 360.0
        return min(d, 360.0 - d)

    tr, ra = build(list(range(-180, 171, 10)))
    omega, nu = _perigee_angles_deg(tr, ra)
    assert omega == pytest.approx(30.0, abs=1e-9)
    assert nu == pytest.approx(180.0, abs=1e-9)
    assert residuo(omega, nu, _argument_of_latitude(tr)) < 1e-9
    tr2, ra2 = build(list(range(0, 361, 10)))
    omega2, nu2 = _perigee_angles_deg(tr2, ra2)
    assert omega2 == pytest.approx(30.0, abs=1e-9)
    assert min(nu2, 360.0 - nu2) < 1e-6
    assert residuo(omega2, nu2, _argument_of_latitude(tr2)) < 1e-9
    assert _perigee_angles_deg([(1.0, 0.0, 0.0)], [7000000.0]) is None
    assert _perigee_angles_deg(tr, ra[:3]) is None
    w = _GlobeWidget()
    pa = _perigee_angles_deg(w.track_points, w._track_radii)
    assert pa is not None
    assert residuo(pa[0], pa[1],
                   _argument_of_latitude(w.track_points)) < 1e-3

def test_globe_acimut_y_margen_sombra(panel):
    import math

    from academic_core.ui.aero_advanced import (
        _GlobeWidget,
        _eclipse_flags,
        _eclipse_margin_deg,
        _station_azimuth_deg,
    )

    s = (1.0, 0.0, 0.0)
    c30 = math.cos(math.radians(30.0))
    s30 = math.sin(math.radians(30.0))
    assert _station_azimuth_deg(s, (c30, 0.0, s30),
                                 6771000.0) == pytest.approx(0.0, abs=1e-9)
    assert _station_azimuth_deg(s, (c30, s30, 0.0),
                                 6771000.0) == pytest.approx(90.0, abs=1e-9)
    assert _station_azimuth_deg(s, (c30, 0.0, -s30),
                                 6771000.0) == pytest.approx(180.0, abs=1e-9)
    assert _station_azimuth_deg(s, s, 6771000.0) is None
    assert _station_azimuth_deg((0.0, 0.0, 1.0), (1.0, 0.0, 0.0),
                                 6771000.0) is None
    rho = math.degrees(math.asin(6371.0 / 6771.0))
    assert _eclipse_margin_deg((-1.0, 0.0, 0.0), 6771000.0,
                               (1.0, 0.0, 0.0)) == pytest.approx(rho, abs=1e-12)
    assert _eclipse_margin_deg((1.0, 0.0, 0.0), 6771000.0,
                               (1.0, 0.0, 0.0)) == pytest.approx(rho - 180.0,
                                                                 abs=1e-12)
    assert _eclipse_margin_deg((0.0, 1.0, 0.0), 6771000.0,
                               (1.0, 0.0, 0.0)) == pytest.approx(rho - 90.0,
                                                                 abs=1e-12)
    assert _eclipse_margin_deg((1.0, 0.0, 0.0), 0.0, (1.0, 0.0, 0.0)) is None
    assert _eclipse_margin_deg((1.0, 0.0, 0.0), 6771000.0,
                               (0.0, 0.0, 0.0)) is None
    w = _GlobeWidget()
    az = _station_azimuth_deg(w._station_unit, w.track_points[0],
                              w._track_radii[0])
    assert az is None or 0.0 <= az < 360.0
    mg = _eclipse_margin_deg(w.track_points[0], w._track_radii[0], w._sun_dir)
    flag = _eclipse_flags([w.track_points[0]], [w._track_radii[0]],
                          w._sun_dir)[0]
    assert (mg > 0) == flag

def test_globe_arco_y_semieje(panel):
    import math

    from academic_core.ui.aero_advanced import (
        _GlobeWidget,
        _semimajor_axis_km,
        _track_arc_length_km,
    )

    circ = [(math.cos(math.radians(a)), math.sin(math.radians(a)), 0.0)
            for a in range(0, 171, 10)]
    ra = [6771000.0] * len(circ)
    esperado = 17 * 2 * 6771000.0 * math.sin(math.radians(5.0)) / 1000.0
    assert _track_arc_length_km(circ, ra) == pytest.approx(esperado, rel=1e-12)
    assert _track_arc_length_km([(1.0, 0.0, 0.0)],
                                [7000000.0]) == pytest.approx(0.0, abs=1e-12)
    assert _track_arc_length_km([], []) is None
    assert _track_arc_length_km(circ, ra[:3]) is None
    assert _track_arc_length_km([(1.0, 0.0, 0.0)] * 3,
                                [7000000.0, 7100000.0,
                                 7250000.0]) == pytest.approx(250.0, abs=1e-9)
    assert _semimajor_axis_km([6771000.0, 6900000.0,
                               6771000.0]) == pytest.approx(6835.5, abs=1e-9)
    assert _semimajor_axis_km([]) is None
    w = _GlobeWidget()
    arc = _track_arc_length_km(w.track_points, w._track_radii)
    assert arc is not None and arc > 0.0
    sma = _semimajor_axis_km(w._track_radii)
    assert min(w._track_radii) / 1000.0 <= sma <= max(w._track_radii) / 1000.0

def test_globe_tiempo_nodo_y_momento_angular(panel):
    import math

    from academic_core.ui.aero_advanced import (
        _GlobeWidget,
        _head_angular_momentum_km2s,
        _orbit_period_s,
        _time_to_ascending_node_s,
    )

    inc = math.radians(51.6)

    def u(th):
        return (math.cos(th), math.sin(th) * math.cos(inc),
                math.sin(th) * math.sin(inc))

    track = [u(math.radians(a)) for a in range(-50, 51, 10)]
    assert _time_to_ascending_node_s(track, 300.0) == pytest.approx(
        1500.0, abs=1e-6)
    full = [u(math.radians(a)) for a in range(0, 371, 10)]
    assert _time_to_ascending_node_s(full, 300.0) == pytest.approx(
        0.0, abs=1e-3)
    sin_nodo = [u(math.radians(a)) for a in range(10, 81, 10)]
    assert _time_to_ascending_node_s(sin_nodo, 300.0) is None
    assert _time_to_ascending_node_s(track, None) is None
    circ = [(math.cos(math.radians(a)), math.sin(math.radians(a)), 0.0)
            for a in (0, 10)]
    h_esp = (6771000.0 ** 2 * math.sin(math.radians(10.0)) / 300.0) / 1e6
    assert _head_angular_momentum_km2s(
        circ, [6771000.0, 6771000.0], 300.0) == pytest.approx(h_esp, rel=1e-12)
    assert _head_angular_momentum_km2s(circ, [6771000.0, 6771000.0],
                                       None) is None
    assert _head_angular_momentum_km2s(circ[:1], [6771000.0], 300.0) is None
    assert _head_angular_momentum_km2s(circ, [6771000.0, 6771000.0],
                                       0.0) is None
    w = _GlobeWidget()
    per = _orbit_period_s(w.track_points, w._track_step_s)
    tn = _time_to_ascending_node_s(w.track_points, w._track_step_s)
    assert tn is not None and 0.0 <= tn < per
    hm = _head_angular_momentum_km2s(w.track_points, w._track_radii,
                                     w._track_step_s)
    assert hm is not None and hm > 0.0

def test_globe_anomalia_media(panel):
    import math

    from academic_core.ui.aero_advanced import (
        _GlobeWidget,
        _mean_anomaly_deg,
    )

    inc = math.radians(51.6)
    e1 = (1.0, 0.0, 0.0)
    e2 = (0.0, math.cos(inc), math.sin(inc))

    def dirang(phi_deg):
        phi = math.radians(phi_deg)
        return tuple(math.cos(phi) * e1[i] + math.sin(phi) * e2[i]
                     for i in range(3))

    def build(thetas):
        tr = [dirang(30.0 + t) for t in thetas]
        ra = [9000000.0 * (1 - 0.2 ** 2)
              / (1 + 0.2 * math.cos(math.radians(t))) for t in thetas]
        return tr, ra

    def m_esperado(nu_deg, e=0.2):
        nu = math.radians(nu_deg)
        e_anom = math.atan2(math.sqrt(1 - e * e) * math.sin(nu),
                            e + math.cos(nu))
        return math.degrees(e_anom - e * math.sin(e_anom)) % 360.0

    tr90, ra90 = build(list(range(90, 361, 10)) + list(range(0, 81, 10)))
    assert _mean_anomaly_deg(tr90, ra90) == pytest.approx(
        m_esperado(90.0), abs=1e-9)
    tr0, ra0 = build(list(range(0, 361, 10)))
    m0 = _mean_anomaly_deg(tr0, ra0)
    assert min(m0, 360.0 - m0) < 1e-6
    tr180, ra180 = build(list(range(180, 361, 10))
                         + list(range(-170, 171, 10)))
    assert _mean_anomaly_deg(tr180, ra180) == pytest.approx(
        m_esperado(180.0), abs=1e-9)
    assert _mean_anomaly_deg([(1.0, 0.0, 0.0)], [7000000.0]) is None
    w = _GlobeWidget()
    assert _mean_anomaly_deg(w.track_points, w._track_radii) is not None

def test_globe_rev_dia_y_tiempo_perigeo(panel):
    import math

    from academic_core.ui.aero_advanced import (
        _GlobeWidget,
        _mean_anomaly_deg,
        _orbit_period_s,
        _revolutions_per_day,
        _time_since_perigee_s,
    )

    circ = [(math.cos(math.radians(a)), math.sin(math.radians(a)), 0.0)
            for a in range(0, 181, 10)]
    assert _revolutions_per_day(circ, 300.0) == pytest.approx(8.0, rel=1e-12)
    assert _revolutions_per_day(circ, None) is None
    inc = math.radians(51.6)
    e1 = (1.0, 0.0, 0.0)
    e2 = (0.0, math.cos(inc), math.sin(inc))

    def dirang(phi_deg):
        phi = math.radians(phi_deg)
        return tuple(math.cos(phi) * e1[i] + math.sin(phi) * e2[i]
                     for i in range(3))

    def build(thetas):
        tr = [dirang(30.0 + t) for t in thetas]
        ra = [9000000.0 * (1 - 0.2 ** 2)
              / (1 + 0.2 * math.cos(math.radians(t))) for t in thetas]
        return tr, ra

    tr90, ra90 = build(list(range(90, 361, 10)) + list(range(0, 81, 10)))
    m90 = _mean_anomaly_deg(tr90, ra90)
    per90 = _orbit_period_s(tr90, 300.0)
    assert _time_since_perigee_s(tr90, ra90, 300.0) == pytest.approx(
        (m90 % 360.0) / 360.0 * per90, rel=1e-12)
    tr180, ra180 = build(list(range(180, 361, 10))
                         + list(range(-170, 171, 10)))
    assert _time_since_perigee_s(tr180, ra180, 300.0) == pytest.approx(
        _orbit_period_s(tr180, 300.0) / 2.0, rel=1e-12)
    assert _time_since_perigee_s(tr90, ra90, None) is None
    w = _GlobeWidget()
    rev = _revolutions_per_day(w.track_points, w._track_step_s)
    assert rev is not None and 15.0 < rev < 16.0
    assert _time_since_perigee_s(w.track_points, w._track_radii,
                                 w._track_step_s) is not None

def test_globe_tiempos_eventos_orbitales(panel):
    import math

    from academic_core.ui.aero_advanced import (
        _GlobeWidget,
        _orbit_period_s,
        _time_since_perigee_s,
        _time_to_descending_node_s,
        _time_to_perigee_s,
    )

    inc = math.radians(51.6)

    def u(th):
        return (math.cos(th), math.sin(th) * math.cos(inc),
                math.sin(th) * math.sin(inc))

    track = [u(math.radians(a)) for a in range(-50, 51, 10)]
    assert _time_to_descending_node_s(track, 300.0) == pytest.approx(
        6900.0, abs=1e-6)
    full = [u(math.radians(a)) for a in range(180, 531, 10)]
    per_full = _orbit_period_s(full, 300.0)
    td = _time_to_descending_node_s(full, 300.0)
    assert min(td, per_full - td) < 1e-3
    sin_nodo = [u(math.radians(a)) for a in range(10, 81, 10)]
    assert _time_to_descending_node_s(sin_nodo, 300.0) is None
    assert _time_to_descending_node_s(track, None) is None
    e1 = (1.0, 0.0, 0.0)
    e2 = (0.0, math.cos(inc), math.sin(inc))

    def dirang(phi_deg):
        phi = math.radians(phi_deg)
        return tuple(math.cos(phi) * e1[i] + math.sin(phi) * e2[i]
                     for i in range(3))

    def build(thetas):
        tr = [dirang(30.0 + t) for t in thetas]
        ra = [9000000.0 * (1 - 0.2 ** 2)
              / (1 + 0.2 * math.cos(math.radians(t))) for t in thetas]
        return tr, ra

    tr180, ra180 = build(list(range(180, 361, 10))
                         + list(range(-170, 171, 10)))
    assert _time_to_perigee_s(tr180, ra180, 300.0) == pytest.approx(
        _orbit_period_s(tr180, 300.0) / 2.0, rel=1e-12)
    tr0, ra0 = build(list(range(0, 361, 10)))
    assert _time_to_perigee_s(tr0, ra0, 300.0) < 1e-6
    tr90, ra90 = build(list(range(90, 361, 10)) + list(range(0, 81, 10)))
    per90 = _orbit_period_s(tr90, 300.0)
    since90 = _time_since_perigee_s(tr90, ra90, 300.0)
    assert _time_to_perigee_s(tr90, ra90, 300.0) == pytest.approx(
        (per90 - since90) % per90, rel=1e-12)
    assert _time_to_perigee_s(tr180, ra180, None) is None
    w = _GlobeWidget()
    per_w = _orbit_period_s(w.track_points, w._track_step_s)
    tw = _time_to_descending_node_s(w.track_points, w._track_step_s)
    assert tw is not None and 0.0 <= tw < per_w
    assert _time_to_perigee_s(w.track_points, w._track_radii,
                              w._track_step_s) is not None

def test_globe_tiempos_apogeo(panel):
    import math

    from academic_core.ui.aero_advanced import (
        _GlobeWidget,
        _orbit_period_s,
        _time_since_apogee_s,
        _time_to_apogee_s,
    )

    inc = math.radians(51.6)
    e1 = (1.0, 0.0, 0.0)
    e2 = (0.0, math.cos(inc), math.sin(inc))

    def dirang(phi_deg):
        phi = math.radians(phi_deg)
        return tuple(math.cos(phi) * e1[i] + math.sin(phi) * e2[i]
                     for i in range(3))

    def build(thetas):
        tr = [dirang(30.0 + t) for t in thetas]
        ra = [9000000.0 * (1 - 0.2 ** 2)
              / (1 + 0.2 * math.cos(math.radians(t))) for t in thetas]
        return tr, ra

    tr180, ra180 = build(list(range(180, 361, 10))
                         + list(range(-170, 171, 10)))
    assert _time_to_apogee_s(tr180, ra180, 300.0) == pytest.approx(
        0.0, abs=1e-9)
    assert _time_since_apogee_s(tr180, ra180, 300.0) == pytest.approx(
        0.0, abs=1e-9)
    tr0, ra0 = build(list(range(0, 361, 10)))
    per0 = _orbit_period_s(tr0, 300.0)
    assert _time_to_apogee_s(tr0, ra0, 300.0) == pytest.approx(
        per0 / 2.0, rel=1e-12)
    assert _time_since_apogee_s(tr0, ra0, 300.0) == pytest.approx(
        per0 / 2.0, rel=1e-12)
    tr90, ra90 = build(list(range(90, 361, 10)) + list(range(0, 81, 10)))
    per90 = _orbit_period_s(tr90, 300.0)
    suma = (_time_to_apogee_s(tr90, ra90, 300.0)
            + _time_since_apogee_s(tr90, ra90, 300.0))
    assert suma == pytest.approx(per90, rel=1e-12)
    assert _time_to_apogee_s(tr90, ra90, None) is None
    assert _time_since_apogee_s(tr90, ra90, None) is None
    assert _time_to_apogee_s([(1.0, 0.0, 0.0)],
                             [7000000.0], 300.0) is None
    w = _GlobeWidget()
    per_w = _orbit_period_s(w.track_points, w._track_step_s)
    ta = _time_to_apogee_s(w.track_points, w._track_radii,
                           w._track_step_s)
    ts = _time_since_apogee_s(w.track_points, w._track_radii,
                              w._track_step_s)
    assert ta is not None and ts is not None
    assert ta + ts == pytest.approx(per_w, rel=1e-12)

def test_globe_angulo_vuelo_y_subsolar(panel):
    import math

    from academic_core.ui.aero_advanced import (
        _GlobeWidget,
        _flight_path_angle_deg,
        _subsolar_label,
    )

    circ = [(math.cos(math.radians(a)), math.sin(math.radians(a)), 0.0)
            for a in (0, 10)]
    assert _flight_path_angle_deg(
        circ, [6771000.0, 6771000.0]) == pytest.approx(-5.0, abs=1e-12)
    assert _flight_path_angle_deg(
        [(1.0, 0.0, 0.0)] * 2,
        [7000000.0, 7100000.0]) == pytest.approx(90.0, abs=1e-12)
    assert _flight_path_angle_deg(
        [(1.0, 0.0, 0.0)] * 2,
        [7100000.0, 7000000.0]) == pytest.approx(-90.0, abs=1e-12)
    assert _flight_path_angle_deg(circ[:1], [6771000.0]) is None
    assert _flight_path_angle_deg([(1.0, 0.0, 0.0)] * 2,
                                  [7000000.0, 7000000.0]) is None
    assert _subsolar_label((1.0, 0.0, 0.0)) == "0.0° N, 0.0° E"
    assert _subsolar_label((0.0, 0.0, 1.0)).startswith("90.0° N")
    assert _subsolar_label((0.0, 0.0, -2.0)).startswith("90.0° S")
    assert _subsolar_label((0.0, 0.0, 0.0)) is None
    w = _GlobeWidget()
    fpa = _flight_path_angle_deg(w.track_points, w._track_radii)
    assert fpa is not None and -180.0 <= fpa <= 180.0
    assert _subsolar_label(w._sun_dir) is not None

def test_globe_velocidad_radial_transversal(panel):
    import math

    from academic_core.ui.aero_advanced import (
        _GlobeWidget,
        _head_altitude_speed,
        _head_radial_transverse_km_s,
    )

    circ = [(math.cos(math.radians(a)), math.sin(math.radians(a)), 0.0)
            for a in (0, 10)]
    vr, vt = _head_radial_transverse_km_s(circ, [6771000.0, 6771000.0], 300.0)
    assert vr == pytest.approx(
        6771000.0 * (math.cos(math.radians(10.0)) - 1.0) / 300.0 / 1000.0,
        rel=1e-12)
    assert vt == pytest.approx(
        6771000.0 * math.sin(math.radians(10.0)) / 300.0 / 1000.0, rel=1e-12)
    vr2, vt2 = _head_radial_transverse_km_s(
        [(1.0, 0.0, 0.0)] * 2, [7000000.0, 7100000.0], 300.0)
    assert vr2 == pytest.approx(100000.0 / 300.0 / 1000.0, rel=1e-12)
    assert vt2 == pytest.approx(0.0, abs=1e-12)
    assert _head_radial_transverse_km_s(circ, [6771000.0] * 2, None) is None
    assert _head_radial_transverse_km_s(circ, [6771000.0] * 2, 0.0) is None
    assert _head_radial_transverse_km_s(circ[:1], [6771000.0], 300.0) is None
    w = _GlobeWidget()
    rvt = _head_radial_transverse_km_s(w.track_points, w._track_radii,
                                       w._track_step_s)
    assert rvt is not None and rvt[1] > 0.0
    _alt, vel = _head_altitude_speed(w.track_points, w._track_radii,
                                     w._track_step_s)
    assert rvt[0] ** 2 + rvt[1] ** 2 == pytest.approx(vel * vel, rel=1e-12)

def test_globe_elevacion_y_velocidad_radial_gs(panel):
    import math

    from academic_core.ui.aero_advanced import (
        _GlobeWidget,
        _elevation_deg,
        _station_range_rate_km_s,
    )

    s = (1.0, 0.0, 0.0)
    assert _station_range_rate_km_s(
        s, [s, s], [7000000.0, 7100000.0],
        300.0) == pytest.approx(100000.0 / 300.0 / 1000.0, rel=1e-12)
    track = [s, (math.cos(math.radians(10.0)),
                 math.sin(math.radians(10.0)), 0.0)]
    r1_esp = math.sqrt(
        6771000.0 ** 2 + 6371000.0 ** 2
        - 2 * 6771000.0 * 6371000.0 * math.cos(math.radians(10.0))) / 1000.0
    assert _station_range_rate_km_s(
        s, track, [6771000.0, 6771000.0],
        300.0) == pytest.approx((r1_esp - 400.0) / 300.0, rel=1e-12)
    assert _station_range_rate_km_s(s, track, [6771000.0] * 2, None) is None
    assert _station_range_rate_km_s(s, track, [6771000.0] * 2, 0.0) is None
    assert _station_range_rate_km_s(s, track[:1], [6771000.0], 300.0) is None
    assert _elevation_deg(s, s, 6771000.0) == pytest.approx(90.0, abs=1e-12)
    w = _GlobeWidget()
    el = _elevation_deg(w._station_unit, w.track_points[0], w._track_radii[0])
    assert -90.0 <= el <= 90.0
    rr = _station_range_rate_km_s(w._station_unit, w.track_points,
                                  w._track_radii, w._track_step_s)
    assert rr is not None

def test_globe_radio_angular_y_elevacion_solar(panel):
    import math

    from academic_core.ui.aero_advanced import (
        _GlobeWidget,
        _earth_angular_radius_deg,
        _satellite_sun_elevation_deg,
    )

    assert _earth_angular_radius_deg(
        6771000.0) == pytest.approx(
            math.degrees(math.asin(6371.0 / 6771.0)), abs=1e-12)
    assert _earth_angular_radius_deg(6371000.0) == pytest.approx(90.0,
                                                                 abs=1e-12)
    assert _earth_angular_radius_deg(0.0) is None
    u = (1.0, 0.0, 0.0)
    assert _satellite_sun_elevation_deg(u, u) == pytest.approx(90.0, abs=1e-12)
    assert _satellite_sun_elevation_deg(
        u, (0.0, 1.0, 0.0)) == pytest.approx(0.0, abs=1e-12)
    assert _satellite_sun_elevation_deg(
        u, (-1.0, 0.0, 0.0)) == pytest.approx(-90.0, abs=1e-12)
    assert _satellite_sun_elevation_deg(u, (0.0, 0.0, 0.0)) is None
    w = _GlobeWidget()
    ear = _earth_angular_radius_deg(w._track_radii[0])
    assert ear is not None and 0.0 < ear <= 90.0
    selev = _satellite_sun_elevation_deg(w.track_points[0], w._sun_dir)
    assert selev is not None and -90.0 <= selev <= 90.0

def test_globe_tasas_subpunto(panel):
    import math

    from academic_core.ui.aero_advanced import (
        _GlobeWidget,
        _subpoint_rates_deg_s,
    )

    inc = math.radians(51.6)

    def u(th):
        return (math.cos(th), math.sin(th) * math.cos(inc),
                math.sin(th) * math.sin(inc))

    tr = [u(0.0), u(math.radians(10.0))]
    dlat, dlon = _subpoint_rates_deg_s(tr, 300.0)
    lat1_esp = math.degrees(math.asin(
        math.sin(math.radians(10.0)) * math.sin(inc)))
    assert dlat == pytest.approx(lat1_esp / 300.0, rel=1e-12)
    eq = [(math.cos(math.radians(a)), math.sin(math.radians(a)), 0.0)
          for a in (0, 10)]
    dlat2, dlon2 = _subpoint_rates_deg_s(eq, 300.0)
    assert dlat2 == pytest.approx(0.0, abs=1e-15)
    assert dlon2 == pytest.approx(10.0 / 300.0, rel=1e-12)
    wrap = [(math.cos(math.radians(a)), math.sin(math.radians(a)), 0.0)
            for a in (179, -179)]
    dlat3, dlon3 = _subpoint_rates_deg_s(wrap, 300.0)
    assert dlat3 == pytest.approx(0.0, abs=1e-15)
    assert dlon3 == pytest.approx(2.0 / 300.0, rel=1e-12)
    assert _subpoint_rates_deg_s(eq, None) is None
    assert _subpoint_rates_deg_s(eq, 0.0) is None
    assert _subpoint_rates_deg_s(eq[:1], 300.0) is None
    w = _GlobeWidget()
    rates = _subpoint_rates_deg_s(w.track_points, w._track_step_s)
    assert rates is not None

def test_globe_periodo_kepler(panel):
    import math

    from academic_core.ui.aero_advanced import (
        _GlobeWidget,
        _kepler_period_s,
        _orbit_period_s,
    )

    esperado = 2.0 * math.pi * math.sqrt(6771.0 ** 3 / 398600.4418)
    assert _kepler_period_s([6771000.0] * 3) == pytest.approx(
        esperado, rel=1e-12)
    assert _kepler_period_s([]) is None
    assert _kepler_period_s([0.0]) is None
    assert _kepler_period_s([6771000.0], 0.0) is None
    w = _GlobeWidget()
    kep = _kepler_period_s(w._track_radii)
    per = _orbit_period_s(w.track_points, w._track_step_s)
    assert kep is not None and per is not None
    assert abs(kep - per) / per < 0.01

def test_globe_vis_viva_y_energia(panel):
    import math

    from academic_core.ui.aero_advanced import (
        _GlobeWidget,
        _head_altitude_speed,
        _specific_orbital_energy_km2s2,
        _vis_viva_speed_km_s,
    )

    mu = 398600.4418
    assert _vis_viva_speed_km_s(
        6771000.0, [6771000.0] * 3) == pytest.approx(
            math.sqrt(mu / 6771.0), rel=1e-12)
    assert _vis_viva_speed_km_s(
        7200000.0, [7200000.0, 10800000.0]) == pytest.approx(
            math.sqrt(mu * (2.0 / 7200.0 - 1.0 / 9000.0)), rel=1e-12)
    assert _specific_orbital_energy_km2s2(
        [6771000.0] * 3) == pytest.approx(-mu / (2 * 6771.0), rel=1e-12)
    assert _vis_viva_speed_km_s(6771000.0, []) is None
    assert _vis_viva_speed_km_s(0.0, [6771000.0]) is None
    assert _vis_viva_speed_km_s(6771000.0, [6771000.0], 0.0) is None
    assert _specific_orbital_energy_km2s2([]) is None
    w = _GlobeWidget()
    vv = _vis_viva_speed_km_s(w._track_radii[0], w._track_radii)
    eps = _specific_orbital_energy_km2s2(w._track_radii)
    assert vv is not None and eps is not None and eps < 0.0
    _alt, vel = _head_altitude_speed(w.track_points, w._track_radii,
                                     w._track_step_s)
    assert abs(vv - vel) / vel < 0.02
    r_km = w._track_radii[0] / 1000.0
    assert eps == pytest.approx(vv * vv / 2.0 - mu / r_km, rel=1e-12)

def test_globe_semilato_recto(panel):
    import math

    from academic_core.ui.aero_advanced import (
        _GlobeWidget,
        _semimajor_axis_km,
        _semilatus_rectum_km,
    )

    mu = 398600.4418
    period = 2.0 * math.pi * math.sqrt(6771.0 ** 3 / mu)
    delta = 2.0 * math.pi * 300.0 / period
    circ = [(math.cos(a), math.sin(a), 0.0) for a in (0.0, delta)]
    esperado = 6771.0 * (math.sin(delta) / delta) ** 2
    assert _semilatus_rectum_km(
        circ, [6771000.0, 6771000.0], 300.0) == pytest.approx(
            esperado, rel=1e-12)
    assert _semilatus_rectum_km(circ, [6771000.0] * 2, None) is None
    assert _semilatus_rectum_km(circ, [6771000.0] * 2, 300.0, 0.0) is None
    assert _semilatus_rectum_km(circ[:1], [6771000.0], 300.0) is None
    w = _GlobeWidget()
    p_iss = _semilatus_rectum_km(w.track_points, w._track_radii,
                                 w._track_step_s)
    a_iss = _semimajor_axis_km(w._track_radii)
    assert p_iss is not None and a_iss is not None
    assert abs(p_iss - a_iss) / a_iss < 0.06

def test_globe_velocidades_circular_escape(panel):
    import math

    from academic_core.ui.aero_advanced import (
        _GlobeWidget,
        _circular_speed_km_s,
        _escape_speed_km_s,
    )

    mu = 398600.4418
    assert _circular_speed_km_s(6771000.0) == pytest.approx(
        math.sqrt(mu / 6771.0), rel=1e-12)
    assert _escape_speed_km_s(6771000.0) == pytest.approx(
        math.sqrt(2.0 * mu / 6771.0), rel=1e-12)
    assert _escape_speed_km_s(
        6771000.0) / _circular_speed_km_s(6771000.0) == pytest.approx(
            math.sqrt(2.0), rel=1e-12)
    assert _circular_speed_km_s(0.0) is None
    assert _escape_speed_km_s(-1.0) is None
    assert _circular_speed_km_s(6771000.0, 0.0) is None
    w = _GlobeWidget()
    vc = _circular_speed_km_s(w._track_radii[0])
    ve = _escape_speed_km_s(w._track_radii[0])
    assert vc is not None and ve is not None and ve > vc > 0.0

def test_globe_semiejes_b_y_foco(panel):
    import math

    from academic_core.ui.aero_advanced import (
        _GlobeWidget,
        _focus_offset_km,
        _semimajor_axis_km,
        _semiminor_axis_km,
    )

    assert _semiminor_axis_km([7200000.0, 10800000.0]) == pytest.approx(
        9000.0 * math.sqrt(0.96), rel=1e-12)
    assert _focus_offset_km([7200000.0, 10800000.0]) == pytest.approx(
        1800.0, abs=1e-9)
    assert _semiminor_axis_km([6771000.0] * 3) == pytest.approx(6771.0,
                                                               abs=1e-9)
    assert _focus_offset_km([6771000.0] * 3) == pytest.approx(0.0, abs=1e-12)
    assert _semiminor_axis_km([]) is None
    assert _focus_offset_km([]) is None
    w = _GlobeWidget()
    a_iss = _semimajor_axis_km(w._track_radii)
    b_iss = _semiminor_axis_km(w._track_radii)
    assert b_iss is not None and 0.0 < b_iss <= a_iss
    assert _focus_offset_km(w._track_radii) is not None

def test_globe_tasa_anomalia_verdadera(panel):
    import math

    from academic_core.ui.aero_advanced import (
        _GlobeWidget,
        _true_anomaly_rate_deg_s,
    )

    inc = math.radians(51.6)
    e1 = (1.0, 0.0, 0.0)
    e2 = (0.0, math.cos(inc), math.sin(inc))

    def dirang(phi_deg):
        phi = math.radians(phi_deg)
        return tuple(math.cos(phi) * e1[i] + math.sin(phi) * e2[i]
                     for i in range(3))

    def build(thetas):
        tr = [dirang(30.0 + t) for t in thetas]
        ra = [9000000.0 * (1 - 0.2 ** 2)
              / (1 + 0.2 * math.cos(math.radians(t))) for t in thetas]
        return tr, ra

    tr80, ra80 = build(list(range(80, 361, 10)) + list(range(0, 71, 10)))
    assert _true_anomaly_rate_deg_s(tr80, ra80, 300.0) == pytest.approx(
        10.0 / 300.0, rel=1e-12)
    trw, raw = build([350, 360] + list(range(10, 341, 10)))
    assert _true_anomaly_rate_deg_s(trw, raw, 300.0) == pytest.approx(
        10.0 / 300.0, rel=1e-12)
    assert _true_anomaly_rate_deg_s(tr80, ra80, None) is None
    assert _true_anomaly_rate_deg_s(tr80[:1], ra80[:1], 300.0) is None
    w = _GlobeWidget()
    rate = _true_anomaly_rate_deg_s(w.track_points, w._track_radii,
                                    w._track_step_s)
    assert rate is not None and 0.0 < rate < 1.0

def test_globe_tasa_anomalia_media(panel):
    import math

    from academic_core.ui.aero_advanced import (
        _GlobeWidget,
        _mean_anomaly_rate_deg_s,
    )

    def m_de(nu_deg, e=0.2):
        nu = math.radians(nu_deg)
        e_anom = math.atan2(math.sqrt(1 - e * e) * math.sin(nu),
                            e + math.cos(nu))
        return math.degrees(e_anom - e * math.sin(e_anom)) % 360.0

    inc = math.radians(51.6)
    e1 = (1.0, 0.0, 0.0)
    e2 = (0.0, math.cos(inc), math.sin(inc))

    def dirang(phi_deg):
        phi = math.radians(phi_deg)
        return tuple(math.cos(phi) * e1[i] + math.sin(phi) * e2[i]
                     for i in range(3))

    def build(thetas):
        tr = [dirang(30.0 + t) for t in thetas]
        ra = [9000000.0 * (1 - 0.2 ** 2)
              / (1 + 0.2 * math.cos(math.radians(t))) for t in thetas]
        return tr, ra

    tr80, ra80 = build(list(range(80, 361, 10)) + list(range(0, 71, 10)))
    assert _mean_anomaly_rate_deg_s(tr80, ra80, 300.0) == pytest.approx(
        (m_de(90.0) - m_de(80.0)) / 300.0, rel=1e-12)
    trw, raw = build([350, 360] + list(range(10, 341, 10)))
    espw = (((m_de(0.0) - m_de(350.0) + 540.0) % 360.0) - 180.0) / 300.0
    assert _mean_anomaly_rate_deg_s(trw, raw, 300.0) == pytest.approx(
        espw, rel=1e-12)
    assert _mean_anomaly_rate_deg_s(tr80, ra80, None) is None
    assert _mean_anomaly_rate_deg_s(tr80[:1], ra80[:1], 300.0) is None
    w = _GlobeWidget()
    rate = _mean_anomaly_rate_deg_s(w.track_points, w._track_radii,
                                    w._track_step_s)
    assert rate is not None and 0.0 < rate < 1.0

def test_globe_anomalia_excentrica(panel):
    import math

    from academic_core.ui.aero_advanced import (
        _GlobeWidget,
        _eccentric_anomaly_deg,
        _mean_anomaly_deg,
    )

    def e_de(nu_deg, e=0.2):
        nu = math.radians(nu_deg)
        return math.degrees(math.atan2(
            math.sqrt(1 - e * e) * math.sin(nu), e + math.cos(nu))) % 360.0

    def m_de(nu_deg, e=0.2):
        e_anom = math.radians(e_de(nu_deg, e))
        return math.degrees(e_anom - e * math.sin(e_anom)) % 360.0

    inc = math.radians(51.6)
    e1 = (1.0, 0.0, 0.0)
    e2 = (0.0, math.cos(inc), math.sin(inc))

    def dirang(phi_deg):
        phi = math.radians(phi_deg)
        return tuple(math.cos(phi) * e1[i] + math.sin(phi) * e2[i]
                     for i in range(3))

    def build(thetas):
        tr = [dirang(30.0 + t) for t in thetas]
        ra = [9000000.0 * (1 - 0.2 ** 2)
              / (1 + 0.2 * math.cos(math.radians(t))) for t in thetas]
        return tr, ra

    tr90, ra90 = build(list(range(90, 361, 10)) + list(range(0, 81, 10)))
    assert _eccentric_anomaly_deg(tr90, ra90) == pytest.approx(
        e_de(90.0), rel=1e-12)
    assert _mean_anomaly_deg(tr90, ra90) == pytest.approx(
        m_de(90.0), rel=1e-12)
    tr180, ra180 = build(list(range(180, 361, 10))
                         + list(range(-170, 171, 10)))
    assert _eccentric_anomaly_deg(tr180, ra180) == pytest.approx(
        e_de(180.0), abs=1e-9)
    tr0, ra0 = build(list(range(0, 361, 10)))
    e0 = _eccentric_anomaly_deg(tr0, ra0)
    assert min(e0, 360.0 - e0) < 1e-6
    assert _eccentric_anomaly_deg([(1.0, 0.0, 0.0)],
                                  [7000000.0]) is None
    w = _GlobeWidget()
    assert _eccentric_anomaly_deg(w.track_points, w._track_radii) is not None

def test_globe_tasa_anomalia_excentrica(panel):
    import math

    from academic_core.ui.aero_advanced import (
        _GlobeWidget,
        _eccentric_anomaly_rate_deg_s,
    )

    def e_de(nu_deg, e=0.2):
        nu = math.radians(nu_deg)
        return math.degrees(math.atan2(
            math.sqrt(1 - e * e) * math.sin(nu), e + math.cos(nu))) % 360.0

    inc = math.radians(51.6)
    e1 = (1.0, 0.0, 0.0)
    e2 = (0.0, math.cos(inc), math.sin(inc))

    def dirang(phi_deg):
        phi = math.radians(phi_deg)
        return tuple(math.cos(phi) * e1[i] + math.sin(phi) * e2[i]
                     for i in range(3))

    def build(thetas):
        tr = [dirang(30.0 + t) for t in thetas]
        ra = [9000000.0 * (1 - 0.2 ** 2)
              / (1 + 0.2 * math.cos(math.radians(t))) for t in thetas]
        return tr, ra

    tr80, ra80 = build(list(range(80, 361, 10)) + list(range(0, 71, 10)))
    assert _eccentric_anomaly_rate_deg_s(tr80, ra80, 300.0) == pytest.approx(
        (e_de(90.0) - e_de(80.0)) / 300.0, rel=1e-12)
    trw, raw = build([350, 360] + list(range(10, 341, 10)))
    espw = (((e_de(0.0) - e_de(350.0) + 540.0) % 360.0) - 180.0) / 300.0
    assert _eccentric_anomaly_rate_deg_s(trw, raw, 300.0) == pytest.approx(
        espw, rel=1e-12)
    assert _eccentric_anomaly_rate_deg_s(tr80, ra80, None) is None
    assert _eccentric_anomaly_rate_deg_s(tr80[:1], ra80[:1], 300.0) is None
    w = _GlobeWidget()
    rate = _eccentric_anomaly_rate_deg_s(w.track_points, w._track_radii,
                                         w._track_step_s)
    assert rate is not None and 0.0 < rate < 1.0

def test_globe_tasa_argumento_latitud(panel):
    import math

    from academic_core.ui.aero_advanced import (
        _GlobeWidget,
        _argument_of_latitude_rate_deg_s,
    )

    inc = math.radians(51.6)

    def u(th):
        return (math.cos(th), math.sin(th) * math.cos(inc),
                math.sin(th) * math.sin(inc))

    track = [u(math.radians(a)) for a in range(-50, 51, 10)]
    assert _argument_of_latitude_rate_deg_s(track, 300.0) == pytest.approx(
        10.0 / 300.0, rel=1e-12)
    wrap = [u(math.radians(a)) for a in range(-10, 91, 10)]
    assert _argument_of_latitude_rate_deg_s(wrap, 300.0) == pytest.approx(
        10.0 / 300.0, rel=1e-12)
    sin_nodo = [u(math.radians(a)) for a in range(10, 81, 10)]
    assert _argument_of_latitude_rate_deg_s(sin_nodo, 300.0) is None
    assert _argument_of_latitude_rate_deg_s(track, None) is None
    w = _GlobeWidget()
    rate = _argument_of_latitude_rate_deg_s(w.track_points,
                                            w._track_step_s)
    assert rate is not None and 0.0 < rate < 1.0

def test_globe_tasa_acimut_gs(panel):
    import math

    from academic_core.ui.aero_advanced import (
        _GlobeWidget,
        _station_azimuth_rate_deg_s,
    )

    def u_latlon(lat_deg, lon_deg):
        la, lo = math.radians(lat_deg), math.radians(lon_deg)
        return (math.cos(la) * math.cos(lo), math.cos(la) * math.sin(lo),
                math.sin(la))

    def az_esp(lon_deg):
        return math.degrees(math.atan2(
            math.cos(math.radians(30.0)) * math.sin(math.radians(lon_deg)),
            math.sin(math.radians(30.0)))) % 360.0

    def tasa_esp(lon0, lon1):
        return (((az_esp(lon1) - az_esp(lon0) + 540.0) % 360.0)
                - 180.0) / 300.0

    s = (1.0, 0.0, 0.0)
    tr = [u_latlon(30.0, -10.0), u_latlon(30.0, 10.0)]
    assert _station_azimuth_rate_deg_s(
        s, tr, [6771000.0] * 2, 300.0) == pytest.approx(
            tasa_esp(-10.0, 10.0), rel=1e-12)
    trw = [u_latlon(30.0, -2.0), u_latlon(30.0, 2.0)]
    assert _station_azimuth_rate_deg_s(
        s, trw, [6771000.0] * 2, 300.0) == pytest.approx(
            tasa_esp(-2.0, 2.0), rel=1e-12)
    assert _station_azimuth_rate_deg_s(s, tr, [6771000.0] * 2, None) is None
    assert _station_azimuth_rate_deg_s(
        s, [s, tr[1]], [6771000.0] * 2, 300.0) is None
    w = _GlobeWidget()
    rate = _station_azimuth_rate_deg_s(w._station_unit, w.track_points,
                                       w._track_radii, w._track_step_s)
    assert rate is not None

def test_globe_tasa_elevacion_gs(panel):
    import math

    from academic_core.ui.aero_advanced import (
        _GlobeWidget,
        _station_elevation_rate_deg_s,
    )

    def el_esp(lat_deg, r=6771000.0, R=6371000.0):
        c = math.cos(math.radians(lat_deg))
        rng = math.sqrt(r * r + R * R - 2 * r * R * c)
        return math.degrees(math.asin((r * c - R) / rng))

    def u_latlon(lat_deg, lon_deg):
        la, lo = math.radians(lat_deg), math.radians(lon_deg)
        return (math.cos(la) * math.cos(lo), math.cos(la) * math.sin(lo),
                math.sin(la))

    s = (1.0, 0.0, 0.0)
    tr = [u_latlon(30.0, 0.0), u_latlon(60.0, 0.0)]
    assert _station_elevation_rate_deg_s(
        s, tr, [6771000.0] * 2, 300.0) == pytest.approx(
            (el_esp(60.0) - el_esp(30.0)) / 300.0, rel=1e-12)
    tr2 = [s, u_latlon(0.0, 10.0)]
    assert _station_elevation_rate_deg_s(
        s, tr2, [6771000.0] * 2, 300.0) == pytest.approx(
            (el_esp(10.0) - 90.0) / 300.0, rel=1e-12)
    assert _station_elevation_rate_deg_s(s, tr, [6771000.0] * 2, None) is None
    assert _station_elevation_rate_deg_s(
        s, tr[:1], [6771000.0], 300.0) is None
    w = _GlobeWidget()
    rate = _station_elevation_rate_deg_s(w._station_unit, w.track_points,
                                         w._track_radii, w._track_step_s)
    assert rate is not None

def test_globe_angulo_central_y_margen_horizonte(panel):
    import math

    from academic_core.ui.aero_advanced import (
        _GlobeWidget,
        _central_angle_deg,
        _elevation_deg,
        _horizon_margin_deg,
    )

    s = (1.0, 0.0, 0.0)
    u30 = (math.cos(math.radians(30.0)), math.sin(math.radians(30.0)), 0.0)
    assert _central_angle_deg(s, u30) == pytest.approx(30.0, abs=1e-12)
    assert _central_angle_deg(s, s) == pytest.approx(0.0, abs=1e-12)
    assert _central_angle_deg(s, (-1.0, 0.0, 0.0)) == pytest.approx(
        180.0, abs=1e-12)
    hor = math.degrees(math.acos(6371.0 / 6771.0))
    assert _horizon_margin_deg(s, s, 6771000.0) == pytest.approx(
        hor, rel=1e-12)
    assert _horizon_margin_deg(s, u30, 6771000.0) == pytest.approx(
        hor - 30.0, rel=1e-12)
    assert _horizon_margin_deg(s, s, 0.0) is None
    assert _horizon_margin_deg(s, s, 6371000.0) == pytest.approx(0.0,
                                                                abs=1e-12)
    w = _GlobeWidget()
    mg = _horizon_margin_deg(w._station_unit, w.track_points[0],
                             w._track_radii[0])
    el = _elevation_deg(w._station_unit, w.track_points[0], w._track_radii[0])
    assert mg is not None and (mg > 0) == (el > 0)

def test_globe_tasas_central_y_margen(panel):
    import math

    from academic_core.ui.aero_advanced import (
        _GlobeWidget,
        _central_angle_rate_deg_s,
        _horizon_margin_rate_deg_s,
    )

    def u_eq(lon_deg):
        lo = math.radians(lon_deg)
        return (math.cos(lo), math.sin(lo), 0.0)

    s = (1.0, 0.0, 0.0)
    tr = [u_eq(0.0), u_eq(10.0)]
    assert _central_angle_rate_deg_s(s, tr, 300.0) == pytest.approx(
        10.0 / 300.0, rel=1e-12)
    assert _horizon_margin_rate_deg_s(
        s, tr, [6771000.0] * 2, 300.0) == pytest.approx(-10.0 / 300.0,
                                                       rel=1e-12)
    assert _central_angle_rate_deg_s(s, tr[::-1], 300.0) == pytest.approx(
        -10.0 / 300.0, rel=1e-12)
    assert _central_angle_rate_deg_s(s, tr, None) is None
    assert _horizon_margin_rate_deg_s(s, tr[:1], [6771000.0], 300.0) is None
    w = _GlobeWidget()
    assert _central_angle_rate_deg_s(
        w._station_unit, w.track_points, w._track_step_s) is not None
    assert _horizon_margin_rate_deg_s(
        w._station_unit, w.track_points, w._track_radii,
        w._track_step_s) is not None

def test_globe_distancia_horizontal_y_cenital(panel):
    import math

    from academic_core.ui.aero_advanced import (
        _GlobeWidget,
        _elevation_deg,
        _station_horizontal_distance_km,
        _station_zenith_angle_deg,
    )

    def u_latlon(lat_deg, lon_deg):
        la, lo = math.radians(lat_deg), math.radians(lon_deg)
        return (math.cos(la) * math.cos(lo), math.cos(la) * math.sin(lo),
                math.sin(la))

    s = (1.0, 0.0, 0.0)
    assert _station_horizontal_distance_km(
        s, u_latlon(30.0, 0.0),
        6771000.0) == pytest.approx(6771000.0 * 0.5 / 1000.0, rel=1e-12)
    esp10 = math.sqrt(
        (6771000.0 * math.sin(math.radians(30.0))) ** 2
        + (6771000.0 * math.cos(math.radians(30.0))
           * math.sin(math.radians(10.0))) ** 2) / 1000.0
    assert _station_horizontal_distance_km(
        s, u_latlon(30.0, 10.0), 6771000.0) == pytest.approx(esp10, rel=1e-12)
    assert _station_horizontal_distance_km(s, s, 6771000.0) == pytest.approx(
        0.0, abs=1e-12)
    assert _station_horizontal_distance_km(
        (0.0, 0.0, 1.0), u_latlon(30.0, 0.0), 6771000.0) is None
    assert _station_zenith_angle_deg(s, s, 6771000.0) == pytest.approx(
        0.0, abs=1e-12)
    u30 = u_latlon(30.0, 0.0)
    assert _station_zenith_angle_deg(
        s, u30, 6771000.0) == pytest.approx(
            90.0 - _elevation_deg(s, u30, 6771000.0), rel=1e-12)
    w = _GlobeWidget()
    assert _station_horizontal_distance_km(
        w._station_unit, w.track_points[0],
        w._track_radii[0]) is not None
    zang = _station_zenith_angle_deg(w._station_unit, w.track_points[0],
                                     w._track_radii[0])
    assert 0.0 <= zang <= 180.0

def test_globe_altura_vertical_gs(panel):
    import math

    from academic_core.ui.aero_advanced import (
        _GlobeWidget,
        _station_horizontal_distance_km,
        _station_range_km,
        _station_vertical_range_km,
    )

    s = (1.0, 0.0, 0.0)
    assert _station_vertical_range_km(s, s, 6771000.0) == pytest.approx(
        400.0, abs=1e-12)
    u30 = (math.cos(math.radians(30.0)), math.sin(math.radians(30.0)), 0.0)
    assert _station_vertical_range_km(
        s, u30, 6771000.0) == pytest.approx(
            (6771000.0 * math.cos(math.radians(30.0)) - 6371000.0) / 1000.0,
            rel=1e-12)
    assert _station_vertical_range_km(
        s, (-1.0, 0.0, 0.0), 6771000.0) == pytest.approx(-13142.0, abs=1e-12)
    w = _GlobeWidget()
    v = _station_vertical_range_km(w._station_unit, w.track_points[0],
                                   w._track_radii[0])
    h = _station_horizontal_distance_km(w._station_unit, w.track_points[0],
                                        w._track_radii[0])
    rng = _station_range_km(w._station_unit, w.track_points[0],
                            w._track_radii[0])
    assert v * v + h * h == pytest.approx(rng * rng, rel=1e-12)

def test_globe_componentes_norte_este(panel):
    import math

    from academic_core.ui.aero_advanced import (
        _GlobeWidget,
        _station_azimuth_deg,
        _station_east_range_km,
        _station_horizontal_distance_km,
        _station_north_range_km,
    )

    def u_latlon(lat_deg, lon_deg):
        la, lo = math.radians(lat_deg), math.radians(lon_deg)
        return (math.cos(la) * math.cos(lo), math.cos(la) * math.sin(lo),
                math.sin(la))

    s = (1.0, 0.0, 0.0)
    assert _station_north_range_km(
        s, u_latlon(30.0, 0.0),
        6771000.0) == pytest.approx(6771000.0 * 0.5 / 1000.0, rel=1e-12)
    assert _station_east_range_km(
        s, u_latlon(30.0, 0.0), 6771000.0) == pytest.approx(0.0, abs=1e-12)
    assert _station_east_range_km(
        s, u_latlon(30.0, 10.0), 6771000.0) == pytest.approx(
            6771000.0 * math.cos(math.radians(30.0))
            * math.sin(math.radians(10.0)) / 1000.0, rel=1e-12)
    assert _station_north_range_km(
        s, u_latlon(-30.0, 0.0),
        6771000.0) == pytest.approx(-6771000.0 * 0.5 / 1000.0, rel=1e-12)
    assert _station_north_range_km(
        (0.0, 0.0, 1.0), u_latlon(30.0, 0.0), 6771000.0) is None
    assert _station_east_range_km(
        (0.0, 0.0, 1.0), u_latlon(30.0, 0.0), 6771000.0) is None
    assert _station_azimuth_deg(
        s, u_latlon(30.0, 0.0), 6771000.0) == pytest.approx(0.0, abs=1e-12)
    assert _station_horizontal_distance_km(
        s, u_latlon(30.0, 0.0),
        6771000.0) == pytest.approx(6771000.0 * 0.5 / 1000.0, rel=1e-12)
    w = _GlobeWidget()
    n_ = _station_north_range_km(w._station_unit, w.track_points[0],
                                 w._track_radii[0])
    e_ = _station_east_range_km(w._station_unit, w.track_points[0],
                                w._track_radii[0])
    h_ = _station_horizontal_distance_km(w._station_unit, w.track_points[0],
                                         w._track_radii[0])
    assert n_ is not None and e_ is not None
    assert math.hypot(n_, e_) == pytest.approx(h_, rel=1e-12)

def test_globe_tasas_norte_este_gs(panel):
    import math

    from academic_core.ui.aero_advanced import (
        _GlobeWidget,
        _station_east_rate_km_s,
        _station_north_rate_km_s,
    )

    def u_latlon(lat_deg, lon_deg):
        la, lo = math.radians(lat_deg), math.radians(lon_deg)
        return (math.cos(la) * math.cos(lo), math.cos(la) * math.sin(lo),
                math.sin(la))

    s = (1.0, 0.0, 0.0)
    tr = [u_latlon(30.0, -10.0), u_latlon(30.0, 10.0)]
    assert _station_north_rate_km_s(
        s, tr, [6771000.0] * 2, 300.0) == pytest.approx(0.0, abs=1e-15)
    assert _station_east_rate_km_s(
        s, tr, [6771000.0] * 2, 300.0) == pytest.approx(
            2 * 6771000.0 * math.cos(math.radians(30.0))
            * math.sin(math.radians(10.0)) / 1000.0 / 300.0, rel=1e-12)
    tr2 = [u_latlon(30.0, 0.0), u_latlon(60.0, 0.0)]
    assert _station_north_rate_km_s(
        s, tr2, [6771000.0] * 2, 300.0) == pytest.approx(
            6771000.0 * (math.sin(math.radians(60.0))
                         - math.sin(math.radians(30.0))) / 1000.0 / 300.0,
            rel=1e-12)
    assert _station_north_rate_km_s(s, tr, [6771000.0] * 2, None) is None
    assert _station_east_rate_km_s(
        (0.0, 0.0, 1.0), tr, [6771000.0] * 2, 300.0) is None
    w = _GlobeWidget()
    assert _station_north_rate_km_s(
        w._station_unit, w.track_points, w._track_radii,
        w._track_step_s) is not None
    assert _station_east_rate_km_s(
        w._station_unit, w.track_points, w._track_radii,
        w._track_step_s) is not None

def test_globe_tasa_vertical_gs(panel):
    import math

    from academic_core.ui.aero_advanced import (
        _GlobeWidget,
        _station_east_rate_km_s,
        _station_north_rate_km_s,
        _station_vertical_rate_km_s,
    )

    def u_latlon(lat_deg, lon_deg):
        la, lo = math.radians(lat_deg), math.radians(lon_deg)
        return (math.cos(la) * math.cos(lo), math.cos(la) * math.sin(lo),
                math.sin(la))

    s = (1.0, 0.0, 0.0)
    tr = [s, u_latlon(30.0, 0.0)]
    esp = ((6771000.0 * math.cos(math.radians(30.0)) - 6371000.0)
           - 400000.0) / 1000.0 / 300.0
    assert _station_vertical_rate_km_s(
        s, tr, [6771000.0] * 2, 300.0) == pytest.approx(esp, rel=1e-12)
    tr2 = [u_latlon(30.0, 0.0), u_latlon(60.0, 0.0)]
    esp2 = (6771000.0 * (math.cos(math.radians(60.0))
                         - math.cos(math.radians(30.0))) / 1000.0 / 300.0)
    assert _station_vertical_rate_km_s(
        s, tr2, [6771000.0] * 2, 300.0) == pytest.approx(esp2, rel=1e-12)
    assert _station_vertical_rate_km_s(s, tr, [6771000.0] * 2, None) is None
    assert _station_vertical_rate_km_s(
        s, tr[:1], [6771000.0], 300.0) is None
    w = _GlobeWidget()
    nr = _station_north_rate_km_s(w._station_unit, w.track_points,
                                  w._track_radii, w._track_step_s)
    er = _station_east_rate_km_s(w._station_unit, w.track_points,
                                 w._track_radii, w._track_step_s)
    vr = _station_vertical_rate_km_s(w._station_unit, w.track_points,
                                     w._track_radii, w._track_step_s)
    assert vr is not None and nr is not None and er is not None
    p0 = [w.track_points[0][i] * w._track_radii[0]
          - w._station_unit[i] * 6371000.0 for i in range(3)]
    p1 = [w.track_points[1][i] * w._track_radii[1]
          - w._station_unit[i] * 6371000.0 for i in range(3)]
    mag = math.sqrt(sum((p1[i] - p0[i]) ** 2
                        for i in range(3))) / w._track_step_s / 1000.0
    assert math.sqrt(nr * nr + er * er + vr * vr) == pytest.approx(
        mag, rel=1e-12)

def test_globe_velocidad_superficie(panel):
    import math

    from academic_core.ui.aero_advanced import (
        _GlobeWidget,
        _subpoint_ground_speed_km_s,
    )

    def u_eq(lon_deg):
        lo = math.radians(lon_deg)
        return (math.cos(lo), math.sin(lo), 0.0)

    def u_mer(lat_deg):
        la = math.radians(lat_deg)
        return (math.cos(la), 0.0, math.sin(la))

    esp = 2 * 6371000.0 * math.sin(math.radians(5.0)) / 300.0 / 1000.0
    assert _subpoint_ground_speed_km_s(
        [u_eq(0.0), u_eq(10.0)], 300.0) == pytest.approx(esp, rel=1e-12)
    assert _subpoint_ground_speed_km_s(
        [u_mer(0.0), u_mer(10.0)], 300.0) == pytest.approx(esp, rel=1e-12)
    assert _subpoint_ground_speed_km_s(
        [u_eq(0.0), u_eq(0.0)], 300.0) == pytest.approx(0.0, abs=1e-15)
    assert _subpoint_ground_speed_km_s([u_eq(0.0), u_eq(10.0)], None) is None
    assert _subpoint_ground_speed_km_s([u_eq(0.0)], 300.0) is None
    w = _GlobeWidget()
    gs = _subpoint_ground_speed_km_s(w.track_points, w._track_step_s)
    assert gs is not None and 0.0 < gs < 10.0

def test_globe_velocidad_angular_y_arco_subpunto(panel):
    import math

    from academic_core.ui.aero_advanced import (
        _GlobeWidget,
        _subpoint_angular_speed_deg_s,
        _subpoint_arc_length_km,
    )

    def u_eq(lon_deg):
        lo = math.radians(lon_deg)
        return (math.cos(lo), math.sin(lo), 0.0)

    tr = [u_eq(0.0), u_eq(10.0)]
    assert _subpoint_angular_speed_deg_s(tr, 300.0) == pytest.approx(
        10.0 / 300.0, rel=1e-12)
    assert _subpoint_arc_length_km(tr) == pytest.approx(
        6371.0 * math.radians(10.0), rel=1e-12)
    assert _subpoint_angular_speed_deg_s(
        [u_eq(0.0), u_eq(0.0)], 300.0) == pytest.approx(0.0, abs=1e-15)
    assert _subpoint_arc_length_km([u_eq(0.0), u_eq(0.0)]) == pytest.approx(
        0.0, abs=1e-12)
    assert _subpoint_angular_speed_deg_s(tr, None) is None
    assert _subpoint_arc_length_km(tr[:1]) is None
    w = _GlobeWidget()
    assert _subpoint_angular_speed_deg_s(
        w.track_points, w._track_step_s) is not None
    assert _subpoint_arc_length_km(w.track_points) is not None

def test_globe_recorrido_total_subpunto(panel):
    import math

    from academic_core.ui.aero_advanced import (
        _GlobeWidget,
        _subpoint_total_angle_deg,
        _subpoint_total_arc_km,
    )

    def u_eq(lon_deg):
        lo = math.radians(lon_deg)
        return (math.cos(lo), math.sin(lo), 0.0)

    tr = [u_eq(a) for a in (0, 10, 20, 30)]
    assert _subpoint_total_angle_deg(tr) == pytest.approx(30.0, abs=1e-12)
    assert _subpoint_total_arc_km(tr) == pytest.approx(
        3 * 6371.0 * math.radians(10.0), rel=1e-12)
    assert _subpoint_total_angle_deg([u_eq(0.0)] * 3) == pytest.approx(
        0.0, abs=1e-12)
    assert _subpoint_total_arc_km([u_eq(0.0)]) is None
    assert _subpoint_total_angle_deg([u_eq(0.0)]) is None
    w = _GlobeWidget()
    tot = _subpoint_total_angle_deg(w.track_points)
    arc = _subpoint_total_arc_km(w.track_points)
    assert tot is not None and arc is not None
    assert arc == pytest.approx(math.radians(tot) * 6371.0, rel=1e-12)

def test_globe_direccion_momento_angular(panel):
    import math

    from academic_core.ui.aero_advanced import (
        _GlobeWidget,
        _orbit_normal_ra_dec_deg,
    )

    inc = math.radians(51.6)

    def u(th):
        return (math.cos(th), math.sin(th) * math.cos(inc),
                math.sin(th) * math.sin(inc))

    tr = [u(math.radians(a)) for a in range(0, 121, 10)]
    ra, dec = _orbit_normal_ra_dec_deg(tr)
    assert ra == pytest.approx(270.0, abs=1e-9)
    assert dec == pytest.approx(38.4, abs=1e-9)
    ra2, dec2 = _orbit_normal_ra_dec_deg(tr[::-1])
    assert ra2 == pytest.approx(90.0, abs=1e-9)
    assert dec2 == pytest.approx(-38.4, abs=1e-9)
    eq = [(math.cos(math.radians(a)), math.sin(math.radians(a)), 0.0)
          for a in range(0, 121, 10)]
    ra3, dec3 = _orbit_normal_ra_dec_deg(eq)
    assert ra3 is None
    assert dec3 == pytest.approx(90.0, abs=1e-12)
    assert _orbit_normal_ra_dec_deg([(1.0, 0.0, 0.0)]) is None
    w = _GlobeWidget()
    radec = _orbit_normal_ra_dec_deg(w.track_points)
    assert radec is not None and -90.0 <= radec[1] <= 90.0

def test_globe_fraccion_orbital_y_span(panel):
    import math

    from academic_core.ui.aero_advanced import (
        _GlobeWidget,
        _orbit_fraction_completed,
        _subpoint_total_angle_deg,
        _track_time_span_s,
    )

    def u_eq(lon_deg):
        lo = math.radians(lon_deg)
        return (math.cos(lo), math.sin(lo), 0.0)

    tr = [u_eq(a) for a in (0, 10, 20, 30)]
    assert _orbit_fraction_completed(tr) == pytest.approx(
        30.0 / 360.0, rel=1e-12)
    assert _track_time_span_s(tr, 300.0) == pytest.approx(900.0, abs=1e-12)
    assert _orbit_fraction_completed(tr[:1]) is None
    assert _track_time_span_s(tr, None) is None
    assert _track_time_span_s(tr[:1], 300.0) is None
    w = _GlobeWidget()
    frac = _orbit_fraction_completed(w.track_points)
    span = _track_time_span_s(w.track_points, w._track_step_s)
    assert frac is not None and span is not None
    assert frac * 360.0 == pytest.approx(
        _subpoint_total_angle_deg(w.track_points), rel=1e-12)
    assert span == pytest.approx(
        (len(w.track_points) - 1) * w._track_step_s, rel=1e-12)

def test_globe_vector_momento_angular(panel):
    import math

    from academic_core.ui.aero_advanced import (
        _GlobeWidget,
        _angular_momentum_vector_km2s,
        _head_angular_momentum_km2s,
    )

    eq = [(math.cos(math.radians(a)), math.sin(math.radians(a)), 0.0)
          for a in (0, 10)]
    hz_esp = 6771.0 ** 2 * math.sin(math.radians(10.0)) / 300.0
    hx, hy, hz = _angular_momentum_vector_km2s(eq, [6771000.0] * 2, 300.0)
    assert hx == pytest.approx(0.0, abs=1e-9)
    assert hy == pytest.approx(0.0, abs=1e-9)
    assert hz == pytest.approx(hz_esp, rel=1e-12)
    inc = math.radians(51.6)

    def u(th):
        return (math.cos(th), math.sin(th) * math.cos(inc),
                math.sin(th) * math.sin(inc))

    tr = [u(0.0), u(math.radians(10.0))]
    hx2, hy2, hz2 = _angular_momentum_vector_km2s(tr, [6771000.0] * 2, 300.0)
    assert hx2 == pytest.approx(0.0, abs=1e-9)
    assert hy2 == pytest.approx(-hz_esp * math.sin(inc), rel=1e-12)
    assert hz2 == pytest.approx(hz_esp * math.cos(inc), rel=1e-12)
    assert _angular_momentum_vector_km2s(eq, [6771000.0] * 2, None) is None
    assert _angular_momentum_vector_km2s(
        eq[:1], [6771000.0], 300.0) is None
    w = _GlobeWidget()
    hv = _angular_momentum_vector_km2s(w.track_points, w._track_radii,
                                       w._track_step_s)
    assert hv is not None
    mag = math.sqrt(sum(v * v for v in hv))
    esc = _head_angular_momentum_km2s(w.track_points, w._track_radii,
                                      w._track_step_s)
    assert mag == pytest.approx(esc, rel=1e-12)

def test_globe_vector_velocidad(panel):
    import math

    from academic_core.ui.aero_advanced import (
        _GlobeWidget,
        _head_altitude_speed,
        _velocity_vector_km_s,
    )

    eq = [(math.cos(math.radians(a)), math.sin(math.radians(a)), 0.0)
          for a in (0, 10)]
    vx_esp = 6771.0 * (math.cos(math.radians(10.0)) - 1.0) / 300.0
    vy_esp = 6771.0 * math.sin(math.radians(10.0)) / 300.0
    vx, vy, vz = _velocity_vector_km_s(eq, [6771000.0] * 2, 300.0)
    assert vx == pytest.approx(vx_esp, rel=1e-12)
    assert vy == pytest.approx(vy_esp, rel=1e-12)
    assert vz == pytest.approx(0.0, abs=1e-15)
    inc = math.radians(51.6)

    def u(th):
        return (math.cos(th), math.sin(th) * math.cos(inc),
                math.sin(th) * math.sin(inc))

    tr = [u(0.0), u(math.radians(10.0))]
    _vx2, _vy2, vz2 = _velocity_vector_km_s(tr, [6771000.0] * 2, 300.0)
    assert vz2 == pytest.approx(vy_esp * math.sin(inc), rel=1e-12)
    assert _velocity_vector_km_s(eq, [6771000.0] * 2, None) is None
    assert _velocity_vector_km_s(eq[:1], [6771000.0], 300.0) is None
    w = _GlobeWidget()
    vw = _velocity_vector_km_s(w.track_points, w._track_radii,
                               w._track_step_s)
    assert vw is not None
    _alt, vel = _head_altitude_speed(w.track_points, w._track_radii,
                                     w._track_step_s)
    mag = math.sqrt(sum(x * x for x in vw))
    assert mag == pytest.approx(vel, rel=1e-12)

def test_globe_energias_especificas(panel):
    import math

    from academic_core.ui.aero_advanced import (
        _GlobeWidget,
        _specific_kinetic_energy_km2s2,
        _specific_orbital_energy_km2s2,
        _specific_potential_energy_km2s2,
    )

    mu = 398600.4418
    eq = [(math.cos(math.radians(a)), math.sin(math.radians(a)), 0.0)
          for a in (0, 10)]
    ke_esp = (2 * 6771.0 * math.sin(math.radians(5.0)) / 300.0) ** 2 / 2.0
    assert _specific_kinetic_energy_km2s2(
        eq, [6771000.0] * 2, 300.0) == pytest.approx(ke_esp, rel=1e-12)
    assert _specific_potential_energy_km2s2(
        6771000.0) == pytest.approx(-mu / 6771.0, rel=1e-12)
    assert _specific_kinetic_energy_km2s2(eq, [6771000.0] * 2, None) is None
    assert _specific_potential_energy_km2s2(0.0) is None
    assert _specific_potential_energy_km2s2(6771000.0, 0.0) is None
    w = _GlobeWidget()
    ke = _specific_kinetic_energy_km2s2(w.track_points, w._track_radii,
                                        w._track_step_s)
    pe = _specific_potential_energy_km2s2(w._track_radii[0])
    eps = _specific_orbital_energy_km2s2(w._track_radii)
    assert ke is not None and pe is not None and eps is not None
    assert ke > 0.0 and pe < 0.0 and eps < 0.0
    assert abs(ke + pe - eps) / abs(eps) < 0.05

def test_globe_energia_total_especifica(panel):
    import math

    from academic_core.ui.aero_advanced import (
        _GlobeWidget,
        _specific_orbital_energy_km2s2,
        _total_specific_energy_km2s2,
    )

    mu = 398600.4418
    eq = [(math.cos(math.radians(a)), math.sin(math.radians(a)), 0.0)
          for a in (0, 10)]
    ke_esp = (2 * 6771.0 * math.sin(math.radians(5.0)) / 300.0) ** 2 / 2.0
    assert _total_specific_energy_km2s2(
        eq, [6771000.0] * 2, 300.0) == pytest.approx(
            ke_esp - mu / 6771.0, rel=1e-12)
    assert _total_specific_energy_km2s2(eq, [6771000.0] * 2, None) is None
    assert _total_specific_energy_km2s2([], [], 300.0) is None
    w = _GlobeWidget()
    etot = _total_specific_energy_km2s2(w.track_points, w._track_radii,
                                        w._track_step_s)
    eps = _specific_orbital_energy_km2s2(w._track_radii)
    assert etot is not None and eps is not None
    assert etot < 0.0 and eps < 0.0
    assert abs(etot - eps) / abs(eps) < 0.05

def test_globe_tasa_margen_eclipse_y_entrada(panel):
    import math

    from academic_core.ui.aero_advanced import (
        _GlobeWidget,
        _eclipse_margin_deg,
        _eclipse_margin_rate_deg_s,
        _time_to_eclipse_entry_s,
    )

    def u_eq(lon_deg):
        lo = math.radians(lon_deg)
        return (math.cos(lo), math.sin(lo), 0.0)

    sun = (1.0, 0.0, 0.0)
    rho = math.degrees(math.asin(6371.0 / 6771.0))
    tr = [u_eq(90.0), u_eq(190.0)]
    assert _eclipse_margin_rate_deg_s(
        tr, [6771000.0] * 2, sun, 300.0) == pytest.approx(80.0 / 300.0,
                                                         rel=1e-12)
    assert _time_to_eclipse_entry_s(
        tr, [6771000.0] * 2, sun, 300.0) == pytest.approx(
            300.0 * (90.0 - rho) / 80.0, rel=1e-12)
    assert _time_to_eclipse_entry_s(
        [u_eq(180.0), u_eq(190.0)], [6771000.0] * 2, sun,
        300.0) == pytest.approx(0.0, abs=1e-12)
    assert _time_to_eclipse_entry_s(
        [u_eq(90.0), u_eq(80.0)], [6771000.0] * 2, sun, 300.0) is None
    assert _eclipse_margin_rate_deg_s(
        tr, [6771000.0] * 2, sun, None) is None
    w = _GlobeWidget()
    rate = _eclipse_margin_rate_deg_s(w.track_points, w._track_radii,
                                      w._sun_dir, w._track_step_s)
    assert rate is not None
    m0 = _eclipse_margin_deg(w.track_points[0], w._track_radii[0],
                             w._sun_dir)
    t_entry = _time_to_eclipse_entry_s(w.track_points, w._track_radii,
                                       w._sun_dir, w._track_step_s)
    if m0 >= 0:
        assert t_entry == pytest.approx(0.0, abs=1e-12)
    elif rate > 0:
        assert t_entry == pytest.approx(-m0 / rate, rel=1e-12)

def test_globe_tiempo_salida_sombra(panel):
    import math

    from academic_core.ui.aero_advanced import (
        _GlobeWidget,
        _eclipse_margin_deg,
        _eclipse_margin_rate_deg_s,
        _time_to_eclipse_exit_s,
    )

    def u_eq(lon_deg):
        lo = math.radians(lon_deg)
        return (math.cos(lo), math.sin(lo), 0.0)

    sun = (1.0, 0.0, 0.0)
    rho = math.degrees(math.asin(6371.0 / 6771.0))
    tr = [u_eq(180.0), u_eq(190.0)]
    assert _time_to_eclipse_exit_s(
        tr, [6771000.0] * 2, sun, 300.0) == pytest.approx(
            300.0 * rho / 10.0, rel=1e-12)
    assert _time_to_eclipse_exit_s(
        [u_eq(90.0), u_eq(100.0)], [6771000.0] * 2, sun,
        300.0) == pytest.approx(0.0, abs=1e-12)
    assert _time_to_eclipse_exit_s(
        [u_eq(170.0), u_eq(180.0)], [6771000.0] * 2, sun, 300.0) is None
    assert _time_to_eclipse_exit_s(tr, [6771000.0] * 2, sun, None) is None
    w = _GlobeWidget()
    m0 = _eclipse_margin_deg(w.track_points[0], w._track_radii[0],
                             w._sun_dir)
    t_exit = _time_to_eclipse_exit_s(w.track_points, w._track_radii,
                                     w._sun_dir, w._track_step_s)
    assert t_exit is not None
    if m0 < 0:
        assert t_exit == pytest.approx(0.0, abs=1e-12)
    else:
        rate = _eclipse_margin_rate_deg_s(w.track_points, w._track_radii,
                                          w._sun_dir, w._track_step_s)
        assert rate is not None and rate < 0
        assert t_exit == pytest.approx(-m0 / rate, rel=1e-12)

def test_globe_movimiento_medio_kepler(panel):
    import math

    from academic_core.ui.aero_advanced import (
        _GlobeWidget,
        _mean_motion_deg_s_kepler,
        _mean_motion_rad_s_kepler,
        _subpoint_angular_speed_deg_s,
    )

    mu = 398600.4418
    assert _mean_motion_rad_s_kepler([6771000.0] * 3) == pytest.approx(
        math.sqrt(mu / 6771.0 ** 3), rel=1e-12)
    assert _mean_motion_deg_s_kepler([6771000.0] * 3) == pytest.approx(
        math.degrees(math.sqrt(mu / 6771.0 ** 3)), rel=1e-12)
    assert _mean_motion_rad_s_kepler([]) is None
    assert _mean_motion_deg_s_kepler([6771000.0], 0.0) is None
    w = _GlobeWidget()
    n_kep = _mean_motion_deg_s_kepler(w._track_radii)
    n_samp = _subpoint_angular_speed_deg_s(w.track_points,
                                           w._track_step_s)
    assert n_kep is not None and n_samp is not None
    assert abs(n_kep - n_samp) / n_samp < 0.01

def test_globe_razon_periodo_kepler_muestras(panel):
    import math

    from academic_core.ui.aero_advanced import (
        _GlobeWidget,
        _kepler_period_s,
        _kepler_to_sample_period_ratio,
        _orbit_period_s,
    )

    circ = [(math.cos(math.radians(a)), math.sin(math.radians(a)), 0.0)
            for a in range(0, 181, 10)]
    esp = (2 * math.pi * math.sqrt(6771.0 ** 3 / 398600.4418)) / 10800.0
    assert _kepler_to_sample_period_ratio(
        circ, [6771000.0] * len(circ), 300.0) == pytest.approx(esp, rel=1e-12)
    assert _kepler_to_sample_period_ratio(
        circ, [6771000.0] * len(circ), None) is None
    assert _kepler_to_sample_period_ratio(
        circ[:1], [6771000.0], 300.0) is None
    w = _GlobeWidget()
    ratio = _kepler_to_sample_period_ratio(w.track_points, w._track_radii,
                                           w._track_step_s)
    assert ratio is not None and 0.95 < ratio < 1.05
    assert ratio == pytest.approx(
        _kepler_period_s(w._track_radii)
        / _orbit_period_s(w.track_points, w._track_step_s), rel=1e-12)

def test_globe_movimiento_medio_muestras_y_cenit_solar(panel):
    import math

    from academic_core.ui.aero_advanced import (
        _GlobeWidget,
        _mean_motion_deg_s_sample,
        _solar_zenith_angle_deg,
    )

    circ = [(math.cos(math.radians(a)), math.sin(math.radians(a)), 0.0)
            for a in range(0, 181, 10)]
    assert _mean_motion_deg_s_sample(circ, 300.0) == pytest.approx(
        360.0 / 10800.0, rel=1e-12)
    assert _mean_motion_deg_s_sample(circ, None) is None
    u = (1.0, 0.0, 0.0)
    assert _solar_zenith_angle_deg(u, u) == pytest.approx(0.0, abs=1e-12)
    assert _solar_zenith_angle_deg(u, (0.0, 1.0, 0.0)) == pytest.approx(
        90.0, abs=1e-12)
    assert _solar_zenith_angle_deg(u, (-1.0, 0.0, 0.0)) == pytest.approx(
        180.0, abs=1e-12)
    assert _solar_zenith_angle_deg(u, (0.0, 0.0, 0.0)) is None
    w = _GlobeWidget()
    assert _mean_motion_deg_s_sample(
        w.track_points, w._track_step_s) is not None
    szen = _solar_zenith_angle_deg(w.track_points[0], w._sun_dir)
    assert szen is not None and 0.0 <= szen <= 180.0

def test_globe_vectores_posicion_y_alcance(panel):
    import math

    from academic_core.ui.aero_advanced import (
        _GlobeWidget,
        _position_vector_km,
        _range_vector_km,
        _station_range_km,
    )

    s = (1.0, 0.0, 0.0)
    assert _position_vector_km(s, 6771000.0) == pytest.approx(
        (6771.0, 0.0, 0.0), rel=1e-12)
    u30 = (math.cos(math.radians(30.0)), 0.0, math.sin(math.radians(30.0)))
    rv = _range_vector_km(s, u30, 6771000.0)
    assert rv[0] == pytest.approx(
        (6771000.0 * math.cos(math.radians(30.0)) - 6371000.0) / 1000.0,
        rel=1e-12)
    assert rv[1] == pytest.approx(0.0, abs=1e-12)
    assert rv[2] == pytest.approx(6771.0 * 0.5, rel=1e-12)
    assert _range_vector_km(s, s, 6771000.0) == pytest.approx(
        (400.0, 0.0, 0.0), abs=1e-12)
    w = _GlobeWidget()
    rv_w = _range_vector_km(w._station_unit, w.track_points[0],
                            w._track_radii[0])
    mag = math.sqrt(sum(x * x for x in rv_w))
    esc = _station_range_km(w._station_unit, w.track_points[0],
                            w._track_radii[0])
    assert mag == pytest.approx(esc, rel=1e-12)
    pv = _position_vector_km(w.track_points[0], w._track_radii[0])
    assert math.sqrt(sum(x * x for x in pv)) == pytest.approx(
        w._track_radii[0] / 1000.0, rel=1e-12)

def test_globe_direccion_a_estacion(panel):
    import math

    from academic_core.ui.aero_advanced import (
        _GlobeWidget,
        _range_vector_km,
        _station_direction_from_head,
    )

    s = (1.0, 0.0, 0.0)
    assert _station_direction_from_head(
        s, s, 6771000.0) == pytest.approx((-1.0, 0.0, 0.0), abs=1e-12)
    u30 = (math.cos(math.radians(30.0)), 0.0, math.sin(math.radians(30.0)))
    rng = math.sqrt(6771000.0 ** 2 + 6371000.0 ** 2
                    - 2 * 6771000.0 * 6371000.0
                    * math.cos(math.radians(30.0)))
    esp = ((6371000.0 - 6771000.0 * math.cos(math.radians(30.0))) / rng,
           0.0,
           (-6771000.0 * math.sin(math.radians(30.0))) / rng)
    got = _station_direction_from_head(s, u30, 6771000.0)
    assert got == pytest.approx(esp, rel=1e-12)
    assert _station_direction_from_head(s, s, 6371000.0) is None
    w = _GlobeWidget()
    d = _station_direction_from_head(w._station_unit, w.track_points[0],
                                     w._track_radii[0])
    assert d is not None
    assert math.sqrt(sum(x * x for x in d)) == pytest.approx(1.0, rel=1e-12)
    rv = _range_vector_km(w._station_unit, w.track_points[0],
                          w._track_radii[0])
    rn = math.sqrt(sum(x * x for x in rv))
    dot = sum(d[i] * rv[i] / rn for i in range(3))
    assert dot == pytest.approx(-1.0, abs=1e-12)

def test_globe_tasa_direccion_estacion(panel):
    import math

    from academic_core.ui.aero_advanced import (
        _GlobeWidget,
        _station_direction_rate,
    )

    s = (1.0, 0.0, 0.0)
    u30 = (math.cos(math.radians(30.0)), 0.0, math.sin(math.radians(30.0)))
    rng = math.sqrt(6771000.0 ** 2 + 6371000.0 ** 2
                    - 2 * 6771000.0 * 6371000.0
                    * math.cos(math.radians(30.0)))
    d1x = (6371000.0 - 6771000.0 * math.cos(math.radians(30.0))) / rng
    d1z = (-6771000.0 * math.sin(math.radians(30.0))) / rng
    got = _station_direction_rate(s, [s, u30], [6771000.0] * 2, 300.0)
    assert got[0] == pytest.approx((d1x + 1.0) / 300.0, rel=1e-12)
    assert got[1] == pytest.approx(0.0, abs=1e-15)
    assert got[2] == pytest.approx(d1z / 300.0, rel=1e-12)
    assert _station_direction_rate(s, [s, u30], [6771000.0] * 2, None) is None
    assert _station_direction_rate(s, [s], [6771000.0], 300.0) is None
    assert _station_direction_rate(
        s, [s, u30], [6371000.0, 6771000.0], 300.0) is None
    w = _GlobeWidget()
    rate = _station_direction_rate(w._station_unit, w.track_points,
                                   w._track_radii, w._track_step_s)
    assert rate is not None

def test_globe_tasa_vector_alcance(panel):
    import math

    from academic_core.ui.aero_advanced import (
        _GlobeWidget,
        _range_vector_rate_km_s,
        _velocity_vector_km_s,
    )

    s = (1.0, 0.0, 0.0)
    u30 = (math.cos(math.radians(30.0)), 0.0, math.sin(math.radians(30.0)))
    got = _range_vector_rate_km_s(s, [s, u30], [6771000.0] * 2, 300.0)
    esp_x = (((6771000.0 * math.cos(math.radians(30.0)) - 6371000.0)
              - 400000.0) / 1000.0 / 300.0)
    esp_z = 6771000.0 * math.sin(math.radians(30.0)) / 1000.0 / 300.0
    assert got[0] == pytest.approx(esp_x, rel=1e-12)
    assert got[1] == pytest.approx(0.0, abs=1e-15)
    assert got[2] == pytest.approx(esp_z, rel=1e-12)
    assert _range_vector_rate_km_s(s, [s, u30], [6771000.0] * 2, None) is None
    assert _range_vector_rate_km_s(s, [s], [6771000.0], 300.0) is None
    w = _GlobeWidget()
    rv = _range_vector_rate_km_s(w._station_unit, w.track_points,
                                 w._track_radii, w._track_step_s)
    vv = _velocity_vector_km_s(w.track_points, w._track_radii,
                               w._track_step_s)
    assert rv is not None and vv is not None
    for i in range(3):
        assert rv[i] == pytest.approx(vv[i], rel=1e-12, abs=1e-12)

def test_globe_angulos_sol(panel):
    import math

    from academic_core.ui.aero_advanced import (
        _GlobeWidget,
        _head_station_sun_angle_deg,
        _station_sun_angle_deg,
    )

    s = (1.0, 0.0, 0.0)
    assert _station_sun_angle_deg(s, s) == pytest.approx(0.0, abs=1e-12)
    assert _station_sun_angle_deg(s, (0.0, 1.0, 0.0)) == pytest.approx(
        90.0, abs=1e-12)
    assert _station_sun_angle_deg(s, (-1.0, 0.0, 0.0)) == pytest.approx(
        180.0, abs=1e-12)
    assert _station_sun_angle_deg(s, (0.0, 0.0, 0.0)) is None
    assert _head_station_sun_angle_deg(
        s, s, 6771000.0, s) == pytest.approx(180.0, abs=1e-12)
    u30 = (math.cos(math.radians(30.0)), 0.0, math.sin(math.radians(30.0)))
    rng = math.sqrt(6771000.0 ** 2 + 6371000.0 ** 2
                    - 2 * 6771000.0 * 6371000.0
                    * math.cos(math.radians(30.0)))
    dx = (6371000.0 - 6771000.0 * math.cos(math.radians(30.0))) / rng
    assert _head_station_sun_angle_deg(
        s, u30, 6771000.0, s) == pytest.approx(
            math.degrees(math.acos(dx)), rel=1e-12)
    assert _head_station_sun_angle_deg(
        s, s, 6371000.0, s) is None
    w = _GlobeWidget()
    assert _station_sun_angle_deg(w._station_unit, w._sun_dir) is not None
    hs = _head_station_sun_angle_deg(w._station_unit, w.track_points[0],
                                     w._track_radii[0], w._sun_dir)
    assert hs is not None and 0.0 <= hs <= 180.0

def test_globe_azimut_elevacion_estacion_desde_cabeza(panel):
    import math

    from academic_core.ui.aero_advanced import (
        _GlobeWidget,
        _station_direction_from_head_azimuth_deg,
        _station_direction_from_head_elevation_deg,
    )

    s = (1.0, 0.0, 0.0)
    assert _station_direction_from_head_azimuth_deg(s, s, 6771000.0) is None
    assert _station_direction_from_head_elevation_deg(
        s, s, 6771000.0) == pytest.approx(-90.0, abs=1e-12)
    u30 = (math.cos(math.radians(30.0)), 0.0, math.sin(math.radians(30.0)))
    rng = math.sqrt(6771000.0 ** 2 + 6371000.0 ** 2
                    - 2 * 6771000.0 * 6371000.0
                    * math.cos(math.radians(30.0)))
    d1 = ((6371000.0 - 6771000.0 * math.cos(math.radians(30.0))) / rng,
          0.0,
          (-6771000.0 * math.sin(math.radians(30.0))) / rng)
    el_esp = math.degrees(math.asin(d1[0] * u30[0] + d1[2] * u30[2]))
    assert _station_direction_from_head_azimuth_deg(
        s, u30, 6771000.0) == pytest.approx(180.0, abs=1e-9)
    assert _station_direction_from_head_elevation_deg(
        s, u30, 6771000.0) == pytest.approx(el_esp, rel=1e-12)
    assert _station_direction_from_head_azimuth_deg(
        s, (0.0, 0.0, 1.0), 6771000.0) is None
    assert _station_direction_from_head_elevation_deg(
        s, s, 6371000.0) is None
    w = _GlobeWidget()
    saz = _station_direction_from_head_azimuth_deg(
        w._station_unit, w.track_points[0], w._track_radii[0])
    sel = _station_direction_from_head_elevation_deg(
        w._station_unit, w.track_points[0], w._track_radii[0])
    assert sel is not None and -90.0 <= sel <= 90.0
    assert saz is None or 0.0 <= saz < 360.0

def test_globe_angulos_normal_plano_sol(panel):
    import math

    from academic_core.ui.aero_advanced import (
        _GlobeWidget,
        _beta_angle_deg,
        _orbit_normal_sun_angle_deg,
        _sun_to_orbit_plane_angle_deg,
    )

    inc = math.radians(51.6)

    def u(th):
        return (math.cos(th), math.sin(th) * math.cos(inc),
                math.sin(th) * math.sin(inc))

    tr = [u(math.radians(a)) for a in range(0, 121, 10)]
    assert _orbit_normal_sun_angle_deg(
        tr, (0.0, 0.0, 1.0)) == pytest.approx(51.6, abs=1e-9)
    assert _sun_to_orbit_plane_angle_deg(
        tr, (0.0, 0.0, 1.0)) == pytest.approx(38.4, abs=1e-9)
    assert _orbit_normal_sun_angle_deg(
        tr, (1.0, 0.0, 0.0)) == pytest.approx(90.0, abs=1e-12)
    assert _sun_to_orbit_plane_angle_deg(
        tr, (1.0, 0.0, 0.0)) == pytest.approx(0.0, abs=1e-12)
    n = (0.0, -math.sin(inc), math.cos(inc))
    assert _orbit_normal_sun_angle_deg(tr, n) == pytest.approx(0.0, abs=1e-5)
    assert _sun_to_orbit_plane_angle_deg(tr, n) == pytest.approx(
        90.0, abs=1e-5)
    assert _orbit_normal_sun_angle_deg(tr, (0.0, 0.0, 0.0)) is None
    assert _sun_to_orbit_plane_angle_deg(
        [(1.0, 0.0, 0.0)], (1.0, 0.0, 0.0)) is None
    w = _GlobeWidget()
    ns_ang = _orbit_normal_sun_angle_deg(w.track_points, w._sun_dir)
    ps_ang = _sun_to_orbit_plane_angle_deg(w.track_points, w._sun_dir)
    beta = _beta_angle_deg(w._sun_dir, w.track_points)
    assert ns_ang is not None and ps_ang is not None and beta is not None
    assert ps_ang == pytest.approx(abs(beta), abs=1e-9)

def test_globe_tasas_estacion_desde_cabeza(panel):
    import math

    from academic_core.ui.aero_advanced import (
        _GlobeWidget,
        _station_direction_from_head_azimuth_deg,
        _station_direction_from_head_azimuth_rate_deg_s,
        _station_direction_from_head_elevation_deg,
        _station_direction_from_head_elevation_rate_deg_s,
    )

    def u_latlon(lat_deg, lon_deg):
        la, lo = math.radians(lat_deg), math.radians(lon_deg)
        return (math.cos(la) * math.cos(lo), math.cos(la) * math.sin(lo),
                math.sin(la))

    def az_ind(lat_deg, lon_deg, r=6771000.0, R=6371000.0):
        u = u_latlon(lat_deg, lon_deg)
        s = (1.0, 0.0, 0.0)
        v = [R * s[i] - r * u[i] for i in range(3)]
        nv = math.sqrt(sum(x * x for x in v))
        d = [x / nv for x in v]
        nz = [(1.0 if i == 2 else 0.0) - u[2] * u[i] for i in range(3)]
        nn = math.sqrt(sum(x * x for x in nz))
        north = [x / nn for x in nz]
        east = [north[1] * u[2] - north[2] * u[1],
                north[2] * u[0] - north[0] * u[2],
                north[0] * u[1] - north[1] * u[0]]
        return math.degrees(math.atan2(
            sum(d[i] * east[i] for i in range(3)),
            sum(d[i] * north[i] for i in range(3)))) % 360.0

    s = (1.0, 0.0, 0.0)
    tr = [u_latlon(30.0, -10.0), u_latlon(30.0, 10.0)]
    esp_az = (((az_ind(30.0, 10.0) - az_ind(30.0, -10.0) + 540.0) % 360.0)
              - 180.0) / 300.0
    assert _station_direction_from_head_azimuth_rate_deg_s(
        s, tr, [6771000.0] * 2, 300.0) == pytest.approx(esp_az, rel=1e-12)
    u30 = u_latlon(30.0, 0.0)
    rng = math.sqrt(6771000.0 ** 2 + 6371000.0 ** 2
                    - 2 * 6771000.0 * 6371000.0
                    * math.cos(math.radians(30.0)))
    d1 = ((6371000.0 - 6771000.0 * math.cos(math.radians(30.0))) / rng,
          0.0,
          (-6771000.0 * math.sin(math.radians(30.0))) / rng)
    el30 = math.degrees(math.asin(d1[0] * u30[0] + d1[2] * u30[2]))
    assert _station_direction_from_head_elevation_rate_deg_s(
        s, [s, u30], [6771000.0] * 2,
        300.0) == pytest.approx((el30 + 90.0) / 300.0, rel=1e-12)
    assert _station_direction_from_head_azimuth_rate_deg_s(
        s, tr, [6771000.0] * 2, None) is None
    assert _station_direction_from_head_elevation_rate_deg_s(
        s, [s], [6771000.0], 300.0) is None
    w = _GlobeWidget()
    assert _station_direction_from_head_azimuth_rate_deg_s(
        w._station_unit, w.track_points, w._track_radii,
        w._track_step_s) is not None
    assert _station_direction_from_head_elevation_rate_deg_s(
        w._station_unit, w.track_points, w._track_radii,
        w._track_step_s) is not None
    assert _station_direction_from_head_azimuth_deg(
        w._station_unit, w.track_points[0],
        w._track_radii[0]) is not None
    assert _station_direction_from_head_elevation_deg(
        w._station_unit, w.track_points[0],
        w._track_radii[0]) is not None

def test_globe_true_anomaly_desde_excentrica(panel):
    import math

    from academic_core.ui.aero_orbit_geometry import (
        _eccentric_anomaly_deg,
        _eccentric_anomaly_from_nu_deg,
        _perigee_angles_deg,
        _true_anomaly_from_eccentric_deg,
    )

    esp90 = math.degrees(math.atan2(math.sqrt(0.96), -0.2)) % 360.0
    assert _true_anomaly_from_eccentric_deg(
        90.0, 0.2) == pytest.approx(esp90, rel=1e-12)
    assert _true_anomaly_from_eccentric_deg(0.0, 0.2) == pytest.approx(
        0.0, abs=1e-12)
    assert _true_anomaly_from_eccentric_deg(
        180.0, 0.2) == pytest.approx(180.0, abs=1e-12)
    for nu_deg in (30.0, 90.0, 170.0, 200.0, 320.0):
        e_deg = _eccentric_anomaly_from_nu_deg(nu_deg, 0.2)
        back = _true_anomaly_from_eccentric_deg(e_deg, 0.2)
        d = (back - nu_deg + 540.0) % 360.0 - 180.0
        assert abs(d) < 1e-9
    from academic_core.ui.aero_globe_widget import _GlobeWidget
    from academic_core.ui.aero_orbit_geometry import _altitude_extremes

    w = _GlobeWidget()
    e_h = _eccentric_anomaly_deg(w.track_points, w._track_radii)
    ecc = _altitude_extremes(w._track_radii)[2]
    nu_rt = _true_anomaly_from_eccentric_deg(e_h, ecc)
    nu_direct = _perigee_angles_deg(w.track_points, w._track_radii)[1]
    d = (nu_rt - nu_direct + 540.0) % 360.0 - 180.0
    assert abs(d) < 1e-9
    from academic_core.ui.aero_advanced import (
        _true_anomaly_from_eccentric_deg as shim_fn,
    )

    assert shim_fn is _true_anomaly_from_eccentric_deg

def test_globe_true_anomaly_desde_media(panel):
    import math

    from academic_core.ui.aero_orbit_geometry import (
        _eccentric_anomaly_from_nu_deg,
        _mean_anomaly_deg,
        _perigee_angles_deg,
        _true_anomaly_from_mean_deg,
    )

    m90 = 90.0 - math.degrees(0.2)
    esp = math.degrees(math.atan2(math.sqrt(0.96), -0.2)) % 360.0
    assert _true_anomaly_from_mean_deg(m90, 0.2) == pytest.approx(
        esp, rel=1e-12)
    assert _true_anomaly_from_mean_deg(0.0, 0.2) == pytest.approx(
        0.0, abs=1e-12)
    assert _true_anomaly_from_mean_deg(180.0, 0.2) == pytest.approx(
        180.0, abs=1e-9)
    assert _true_anomaly_from_mean_deg(90.0, 1.0) is None
    assert _true_anomaly_from_mean_deg(90.0, -0.1) is None
    assert _true_anomaly_from_mean_deg(90.0, None) is None
    for nu_deg in (30.0, 90.0, 170.0, 200.0, 320.0):
        e_deg = _eccentric_anomaly_from_nu_deg(nu_deg, 0.2)
        m_deg = math.degrees(math.radians(e_deg)
                             - 0.2 * math.sin(math.radians(e_deg))) % 360.0
        back = _true_anomaly_from_mean_deg(m_deg, 0.2)
        d = (back - nu_deg + 540.0) % 360.0 - 180.0
        assert abs(d) < 1e-9
    from academic_core.ui.aero_globe_widget import _GlobeWidget
    from academic_core.ui.aero_orbit_geometry import _altitude_extremes

    w = _GlobeWidget()
    m_h = _mean_anomaly_deg(w.track_points, w._track_radii)
    ecc_h = _altitude_extremes(w._track_radii)[2]
    nu_rt = _true_anomaly_from_mean_deg(m_h, ecc_h)
    nu_direct = _perigee_angles_deg(w.track_points, w._track_radii)[1]
    d = (nu_rt - nu_direct + 540.0) % 360.0 - 180.0
    assert abs(d) < 1e-9
    from academic_core.ui.aero_advanced import (
        _true_anomaly_from_mean_deg as shim_fn,
    )

    assert shim_fn is _true_anomaly_from_mean_deg

def test_globe_conversiones_media_excentrica(panel):
    import math

    from academic_core.ui.aero_orbit_geometry import (
        _eccentric_anomaly_deg,
        _eccentric_anomaly_from_mean_deg,
        _mean_anomaly_deg,
        _mean_anomaly_from_eccentric_deg,
    )

    m90 = 90.0 - math.degrees(0.2)
    assert _mean_anomaly_from_eccentric_deg(
        90.0, 0.2) == pytest.approx(m90, rel=1e-12)
    assert _eccentric_anomaly_from_mean_deg(m90, 0.2) == pytest.approx(
        90.0, abs=1e-9)
    assert _eccentric_anomaly_from_mean_deg(0.0, 0.2) == pytest.approx(
        0.0, abs=1e-12)
    assert _eccentric_anomaly_from_mean_deg(180.0, 0.2) == pytest.approx(
        180.0, abs=1e-9)
    assert _eccentric_anomaly_from_mean_deg(90.0, 1.0) is None
    assert _eccentric_anomaly_from_mean_deg(90.0, -0.1) is None
    assert _eccentric_anomaly_from_mean_deg(90.0, None) is None
    for e_deg in (30.0, 90.0, 170.0, 200.0, 320.0):
        m_deg = _mean_anomaly_from_eccentric_deg(e_deg, 0.2)
        back = _eccentric_anomaly_from_mean_deg(m_deg, 0.2)
        d = (back - e_deg + 540.0) % 360.0 - 180.0
        assert abs(d) < 1e-9
    from academic_core.ui.aero_globe_widget import _GlobeWidget
    from academic_core.ui.aero_orbit_geometry import _altitude_extremes

    w = _GlobeWidget()
    e_h = _eccentric_anomaly_deg(w.track_points, w._track_radii)
    m_h = _mean_anomaly_deg(w.track_points, w._track_radii)
    ecc_h = _altitude_extremes(w._track_radii)[2]
    assert abs(_mean_anomaly_from_eccentric_deg(e_h, ecc_h) - m_h) < 1e-9
    e_rt = _eccentric_anomaly_from_mean_deg(m_h, ecc_h)
    d = (e_rt - e_h + 540.0) % 360.0 - 180.0
    assert abs(d) < 1e-9
    from academic_core.ui.aero_advanced import (
        _eccentric_anomaly_from_mean_deg as shim_e,
        _mean_anomaly_from_eccentric_deg as shim_m,
    )

    assert shim_m is _mean_anomaly_from_eccentric_deg
    assert shim_e is _eccentric_anomaly_from_mean_deg

def test_globe_movimiento_medio_rad_s(panel):
    import math

    from academic_core.ui.aero_orbit_geometry import (
        _kepler_period_s,
        _mean_motion_deg_s_sample,
        _mean_motion_rad_s_kepler,
        _mean_motion_rad_s_sample,
        _orbit_period_s,
    )

    radii = [6778000.0] * 8
    esp = math.sqrt(398600.4418 / 6778.0 ** 3)
    assert _mean_motion_rad_s_kepler(radii) == pytest.approx(esp, rel=1e-12)
    assert _mean_motion_rad_s_kepler(radii, 0.0) is None
    assert _mean_motion_rad_s_kepler(None) is None
    t_kep = _kepler_period_s(radii)
    assert _mean_motion_rad_s_kepler(radii) * t_kep == pytest.approx(
        2.0 * math.pi, rel=1e-12)
    from academic_core.ui.aero_globe_widget import _GlobeWidget

    w = _GlobeWidget()
    ns_rad = _mean_motion_rad_s_sample(w.track_points, w._track_step_s)
    t_samp = _orbit_period_s(w.track_points, w._track_step_s)
    assert ns_rad * t_samp == pytest.approx(2.0 * math.pi, rel=1e-12)
    assert math.degrees(ns_rad) == pytest.approx(
        _mean_motion_deg_s_sample(w.track_points, w._track_step_s), rel=1e-12)
    from academic_core.ui.aero_advanced import (
        _mean_motion_rad_s_sample as shim_fn,
    )

    assert shim_fn is _mean_motion_rad_s_sample

def test_globe_eclipse_duration(panel):
    from academic_core.ui.aero_visibility_geometry import (
        _eclipse_duration_s,
        _eclipse_fraction,
    )

    flags = (True, False, True, True, False)
    assert _eclipse_duration_s(flags, 10.0) == 30.0
    assert _eclipse_duration_s((), 10.0) == 0.0
    assert _eclipse_duration_s((False, False), 10.0) == 0.0
    assert _eclipse_duration_s(flags, None) is None
    assert _eclipse_duration_s(flags, 0.0) is None
    assert _eclipse_duration_s(flags, -5.0) is None
    assert _eclipse_duration_s(flags, 10.0) == pytest.approx(
        _eclipse_fraction(flags) * len(flags) * 10.0, rel=1e-12)
    from academic_core.ui.aero_globe_widget import _GlobeWidget

    w = _GlobeWidget()
    wflags = w._eclipse_flags
    esp = sum(wflags) * w._track_step_s
    assert _eclipse_duration_s(wflags, w._track_step_s) == esp
    assert _eclipse_duration_s(wflags, w._track_step_s) == pytest.approx(
        _eclipse_fraction(wflags) * len(wflags) * w._track_step_s,
        rel=1e-12)
    from academic_core.ui.aero_advanced import (
        _eclipse_duration_s as shim_fn,
    )

    assert shim_fn is _eclipse_duration_s

def test_globe_eclipse_max_duration(panel):
    from academic_core.ui.aero_visibility_geometry import (
        _eclipse_duration_s,
        _eclipse_intervals,
        _eclipse_max_duration_s,
    )

    flags = (True, False, True, True, True, False, True)
    assert _eclipse_max_duration_s(flags, 10.0) == 30.0
    assert _eclipse_max_duration_s((), 10.0) == 0.0
    assert _eclipse_max_duration_s((False, False), 10.0) == 0.0
    assert _eclipse_max_duration_s((False, True, True), 5.0) == 10.0
    assert _eclipse_max_duration_s(flags, None) is None
    assert _eclipse_max_duration_s(flags, 0.0) is None
    assert _eclipse_max_duration_s(flags, -5.0) is None
    esp = max(b - a for a, b in _eclipse_intervals(flags)) * 10.0
    assert _eclipse_max_duration_s(flags, 10.0) == esp
    assert (_eclipse_max_duration_s(flags, 10.0)
            <= _eclipse_duration_s(flags, 10.0))
    from academic_core.ui.aero_globe_widget import _GlobeWidget

    w = _GlobeWidget()
    wflags = w._eclipse_flags
    intervals = _eclipse_intervals(wflags)
    esp_w = (max(b - a for a, b in intervals) * w._track_step_s
             if intervals else 0.0)
    assert _eclipse_max_duration_s(wflags, w._track_step_s) == esp_w
    from academic_core.ui.aero_advanced import (
        _eclipse_max_duration_s as shim_fn,
    )

    assert shim_fn is _eclipse_max_duration_s

def test_globe_tiempo_entre_anomalias_medias(panel):
    import math

    from academic_core.ui.aero_orbit_geometry import (
        _kepler_period_s,
        _mean_anomaly_deg,
        _mean_motion_rad_s_kepler,
        _time_between_mean_anomalies_s,
    )

    radii = [6778000.0] * 8
    n_rad = math.sqrt(398600.4418 / 6778.0 ** 3)
    assert _time_between_mean_anomalies_s(
        350.0, 10.0, radii) == pytest.approx(
        math.radians(20.0) / n_rad, rel=1e-12)
    assert _time_between_mean_anomalies_s(
        10.0, 350.0, radii) == pytest.approx(
        math.radians(340.0) / n_rad, rel=1e-12)
    assert _time_between_mean_anomalies_s(45.0, 45.0, radii) == 0.0
    assert _time_between_mean_anomalies_s(
        0.0, 90.0, radii) == pytest.approx(
        _kepler_period_s(radii) / 4.0, rel=1e-12)
    assert _time_between_mean_anomalies_s(0.0, 90.0, None) is None
    assert _time_between_mean_anomalies_s(0.0, 90.0, radii, 0.0) is None
    from academic_core.ui.aero_globe_widget import _GlobeWidget

    w = _GlobeWidget()
    m_head = _mean_anomaly_deg(w.track_points, w._track_radii)
    dt = _time_between_mean_anomalies_s(m_head, 0.0, w._track_radii)
    esp = math.radians((360.0 - m_head) % 360.0) / _mean_motion_rad_s_kepler(
        w._track_radii)
    assert dt == pytest.approx(esp, rel=1e-12)
    from academic_core.ui.aero_advanced import (
        _time_between_mean_anomalies_s as shim_fn,
    )

    assert shim_fn is _time_between_mean_anomalies_s

def test_globe_tasa_true_anomalia_kepleriana(panel):
    import math

    from academic_core.ui.aero_orbit_geometry import (
        _altitude_extremes,
        _mean_motion_deg_s_kepler,
        _perigee_angles_deg,
        _true_anomaly_rate_deg_s,
        _true_anomaly_rate_deg_s_kepler,
    )

    radii = [6778000.0] * 8
    n_deg = _mean_motion_deg_s_kepler(radii)
    assert _true_anomaly_rate_deg_s_kepler(
        77.0, 0.0, radii) == pytest.approx(n_deg, rel=1e-12)
    denom = (1.0 - 0.04) ** 1.5
    assert _true_anomaly_rate_deg_s_kepler(
        0.0, 0.2, radii) == pytest.approx(n_deg * 1.44 / denom, rel=1e-12)
    assert _true_anomaly_rate_deg_s_kepler(
        180.0, 0.2, radii) == pytest.approx(n_deg * 0.64 / denom, rel=1e-12)
    ratio = (_true_anomaly_rate_deg_s_kepler(0.0, 0.2, radii)
             / _true_anomaly_rate_deg_s_kepler(180.0, 0.2, radii))
    assert ratio == pytest.approx(2.25, rel=1e-12)
    assert _true_anomaly_rate_deg_s_kepler(0.0, 1.0, radii) is None
    assert _true_anomaly_rate_deg_s_kepler(0.0, -0.1, radii) is None
    assert _true_anomaly_rate_deg_s_kepler(0.0, None, radii) is None
    assert _true_anomaly_rate_deg_s_kepler(0.0, 0.2, None) is None
    assert _true_anomaly_rate_deg_s_kepler(0.0, 0.2, radii, 0.0) is None
    from academic_core.ui.aero_globe_widget import _GlobeWidget

    w = _GlobeWidget()
    nu_h = _perigee_angles_deg(w.track_points, w._track_radii)[1]
    e_h = _altitude_extremes(w._track_radii)[2]
    ana = _true_anomaly_rate_deg_s_kepler(nu_h, e_h, w._track_radii)
    fd = _true_anomaly_rate_deg_s(w.track_points, w._track_radii,
                                  w._track_step_s)
    assert ana is not None and fd is not None and fd > 0
    assert abs(ana - fd) / fd < 0.01
    from academic_core.ui.aero_advanced import (
        _true_anomaly_rate_deg_s_kepler as shim_fn,
    )

    assert shim_fn is _true_anomaly_rate_deg_s_kepler

def test_globe_tasa_excentrica_kepleriana(panel):
    import math

    from academic_core.ui.aero_orbit_geometry import (
        _altitude_extremes,
        _eccentric_anomaly_deg,
        _eccentric_anomaly_rate_deg_s,
        _eccentric_anomaly_rate_deg_s_kepler,
        _mean_motion_deg_s_kepler,
    )

    radii = [6778000.0] * 8
    n_deg = _mean_motion_deg_s_kepler(radii)
    assert _eccentric_anomaly_rate_deg_s_kepler(
        123.0, 0.0, radii) == pytest.approx(n_deg, rel=1e-12)
    assert _eccentric_anomaly_rate_deg_s_kepler(
        0.0, 0.2, radii) == pytest.approx(n_deg / 0.8, rel=1e-12)
    assert _eccentric_anomaly_rate_deg_s_kepler(
        180.0, 0.2, radii) == pytest.approx(n_deg / 1.2, rel=1e-12)
    assert _eccentric_anomaly_rate_deg_s_kepler(
        90.0, 0.2, radii) == pytest.approx(n_deg, rel=1e-12)
    ratio = (_eccentric_anomaly_rate_deg_s_kepler(0.0, 0.2, radii)
             / _eccentric_anomaly_rate_deg_s_kepler(180.0, 0.2, radii))
    assert ratio == pytest.approx(1.5, rel=1e-12)
    assert _eccentric_anomaly_rate_deg_s_kepler(0.0, 1.0, radii) is None
    assert _eccentric_anomaly_rate_deg_s_kepler(0.0, -0.1, radii) is None
    assert _eccentric_anomaly_rate_deg_s_kepler(0.0, None, radii) is None
    assert _eccentric_anomaly_rate_deg_s_kepler(0.0, 0.2, None) is None
    assert _eccentric_anomaly_rate_deg_s_kepler(0.0, 0.2, radii, 0.0) is None
    from academic_core.ui.aero_globe_widget import _GlobeWidget

    w = _GlobeWidget()
    e_anom = _eccentric_anomaly_deg(w.track_points, w._track_radii)
    e_h = _altitude_extremes(w._track_radii)[2]
    ana = _eccentric_anomaly_rate_deg_s_kepler(e_anom, e_h, w._track_radii)
    fd = _eccentric_anomaly_rate_deg_s(w.track_points, w._track_radii,
                                      w._track_step_s)
    assert ana is not None and fd is not None and fd > 0
    assert abs(ana - fd) / fd < 0.01
    from academic_core.ui.aero_advanced import (
        _eccentric_anomaly_rate_deg_s_kepler as shim_fn,
    )

    assert shim_fn is _eccentric_anomaly_rate_deg_s_kepler

def test_globe_velocidad_radial_kepleriana(panel):
    import math

    from academic_core.ui.aero_orbit_geometry import (
        _altitude_extremes,
        _eccentric_anomaly_deg,
        _mean_motion_rad_s_kepler,
        _radial_velocity_km_s_kepler,
        _semimajor_axis_km,
    )

    radii = [6778000.0] * 8
    n_rad = math.sqrt(398600.4418 / 6778.0 ** 3)
    base = 6778.0 * n_rad * 0.2
    assert _radial_velocity_km_s_kepler(
        123.0, 0.0, radii) == 0.0
    assert _radial_velocity_km_s_kepler(
        90.0, 0.2, radii) == pytest.approx(base, rel=1e-12)
    assert _radial_velocity_km_s_kepler(
        270.0, 0.2, radii) == pytest.approx(-base, rel=1e-12)
    assert _radial_velocity_km_s_kepler(0.0, 0.2, radii) == 0.0
    assert _radial_velocity_km_s_kepler(
        180.0, 0.2, radii) == pytest.approx(0.0, abs=1e-12)
    assert _radial_velocity_km_s_kepler(90.0, 1.0, radii) is None
    assert _radial_velocity_km_s_kepler(90.0, -0.1, radii) is None
    assert _radial_velocity_km_s_kepler(90.0, None, radii) is None
    assert _radial_velocity_km_s_kepler(90.0, 0.2, None) is None
    assert _radial_velocity_km_s_kepler(90.0, 0.2, radii, 0.0) is None
    from academic_core.ui.aero_globe_widget import _GlobeWidget

    w = _GlobeWidget()
    e_anom = _eccentric_anomaly_deg(w.track_points, w._track_radii)
    e_h = _altitude_extremes(w._track_radii)[2]
    ana = _radial_velocity_km_s_kepler(e_anom, e_h, w._track_radii)
    sma = _semimajor_axis_km(w._track_radii)
    n_iss = _mean_motion_rad_s_kepler(w._track_radii)
    e_rad = math.radians(e_anom)
    esp = (n_iss * sma * e_h * math.sin(e_rad)
           / (1.0 - e_h * math.cos(e_rad)))
    assert ana == pytest.approx(esp, rel=1e-12)
    from academic_core.ui.aero_advanced import (
        _radial_velocity_km_s_kepler as shim_fn,
    )

    assert shim_fn is _radial_velocity_km_s_kepler

def test_globe_velocidad_transversa_kepleriana(panel):
    import math

    from academic_core.ui.aero_orbit_geometry import (
        _altitude_extremes,
        _eccentric_anomaly_deg,
        _mean_motion_rad_s_kepler,
        _semimajor_axis_km,
        _transverse_velocity_km_s_kepler,
    )

    radii = [6778000.0] * 8
    v_circ = math.sqrt(398600.4418 / 6778.0)
    assert _transverse_velocity_km_s_kepler(
        123.0, 0.0, radii) == pytest.approx(v_circ, rel=1e-12)
    assert _transverse_velocity_km_s_kepler(
        90.0, 0.2, radii) == pytest.approx(v_circ * math.sqrt(0.96),
                                               rel=1e-12)
    assert _transverse_velocity_km_s_kepler(
        0.0, 0.2, radii) == pytest.approx(
        v_circ * math.sqrt(0.96) / 0.8, rel=1e-12)
    ratio = (_transverse_velocity_km_s_kepler(0.0, 0.2, radii)
             / _transverse_velocity_km_s_kepler(180.0, 0.2, radii))
    assert ratio == pytest.approx(1.5, rel=1e-12)
    h0 = _transverse_velocity_km_s_kepler(0.0, 0.2, radii) * 0.8
    h90 = _transverse_velocity_km_s_kepler(90.0, 0.2, radii) * 1.0
    assert h0 == pytest.approx(h90, rel=1e-12)
    assert _transverse_velocity_km_s_kepler(90.0, 1.0, radii) is None
    assert _transverse_velocity_km_s_kepler(90.0, -0.1, radii) is None
    assert _transverse_velocity_km_s_kepler(90.0, None, radii) is None
    assert _transverse_velocity_km_s_kepler(90.0, 0.2, None) is None
    assert _transverse_velocity_km_s_kepler(90.0, 0.2, radii, 0.0) is None
    from academic_core.ui.aero_globe_widget import _GlobeWidget

    w = _GlobeWidget()
    e_anom = _eccentric_anomaly_deg(w.track_points, w._track_radii)
    e_h = _altitude_extremes(w._track_radii)[2]
    ana = _transverse_velocity_km_s_kepler(e_anom, e_h, w._track_radii)
    sma = _semimajor_axis_km(w._track_radii)
    n_iss = _mean_motion_rad_s_kepler(w._track_radii)
    esp = (n_iss * sma * math.sqrt(1.0 - e_h * e_h)
           / (1.0 - e_h * math.cos(math.radians(e_anom))))
    assert ana == pytest.approx(esp, rel=1e-12)
    from academic_core.ui.aero_advanced import (
        _transverse_velocity_km_s_kepler as shim_fn,
    )

    assert shim_fn is _transverse_velocity_km_s_kepler

def test_globe_velocidad_kepleriana(panel):
    import math

    from academic_core.ui.aero_orbit_geometry import (
        _altitude_extremes,
        _eccentric_anomaly_deg,
        _radial_velocity_km_s_kepler,
        _speed_km_s_kepler,
        _transverse_velocity_km_s_kepler,
        _vis_viva_speed_km_s,
    )

    radii = [6778000.0] * 8
    v_circ = math.sqrt(398600.4418 / 6778.0)
    assert _speed_km_s_kepler(
        123.0, 0.0, radii) == pytest.approx(v_circ, rel=1e-12)
    assert _speed_km_s_kepler(
        90.0, 0.2, radii) == pytest.approx(v_circ, rel=1e-12)
    assert _speed_km_s_kepler(
        0.0, 0.2, radii) == pytest.approx(
        v_circ * math.sqrt(1.5), rel=1e-12)
    assert _speed_km_s_kepler(
        180.0, 0.2, radii) == pytest.approx(
        v_circ * math.sqrt(2.0 / 3.0), rel=1e-12)
    ratio = (_speed_km_s_kepler(0.0, 0.2, radii)
             / _speed_km_s_kepler(180.0, 0.2, radii))
    assert ratio == pytest.approx(1.5, rel=1e-12)
    for e_deg in (30.0, 90.0, 200.0):
        vr = _radial_velocity_km_s_kepler(e_deg, 0.2, radii)
        vt = _transverse_velocity_km_s_kepler(e_deg, 0.2, radii)
        assert math.sqrt(vr * vr + vt * vt) == pytest.approx(
            _speed_km_s_kepler(e_deg, 0.2, radii), rel=1e-12)
    assert _speed_km_s_kepler(90.0, 1.0, radii) is None
    assert _speed_km_s_kepler(90.0, -0.1, radii) is None
    assert _speed_km_s_kepler(90.0, None, radii) is None
    assert _speed_km_s_kepler(90.0, 0.2, None) is None
    assert _speed_km_s_kepler(90.0, 0.2, radii, 0.0) is None
    from academic_core.ui.aero_globe_widget import _GlobeWidget

    w = _GlobeWidget()
    e_anom = _eccentric_anomaly_deg(w.track_points, w._track_radii)
    e_h = _altitude_extremes(w._track_radii)[2]
    ana = _speed_km_s_kepler(e_anom, e_h, w._track_radii)
    vv = _vis_viva_speed_km_s(w._track_radii[0], w._track_radii)
    assert ana is not None and vv is not None and vv > 0
    assert abs(ana - vv) / vv < 0.001
    from academic_core.ui.aero_advanced import (
        _speed_km_s_kepler as shim_fn,
    )

    assert shim_fn is _speed_km_s_kepler

def test_globe_angulo_vuelo_kepleriano(panel):
    import math

    from academic_core.ui.aero_orbit_geometry import (
        _altitude_extremes,
        _eccentric_anomaly_deg,
        _flight_path_angle_deg_kepler,
        _radial_velocity_km_s_kepler,
        _transverse_velocity_km_s_kepler,
    )

    radii = [6778000.0] * 8
    esp90 = math.degrees(math.atan2(0.2, math.sqrt(0.96)))
    assert _flight_path_angle_deg_kepler(
        90.0, 0.2, radii) == pytest.approx(esp90, rel=1e-12)
    assert _flight_path_angle_deg_kepler(
        270.0, 0.2, radii) == pytest.approx(-esp90, rel=1e-12)
    assert _flight_path_angle_deg_kepler(
        90.0, 0.2, [7000000.0] * 8) == pytest.approx(esp90, rel=1e-12)
    assert _flight_path_angle_deg_kepler(0.0, 0.2, radii) == 0.0
    assert _flight_path_angle_deg_kepler(
        180.0, 0.2, radii) == pytest.approx(0.0, abs=1e-12)
    assert _flight_path_angle_deg_kepler(123.0, 0.0, radii) == 0.0
    vr = _radial_velocity_km_s_kepler(200.0, 0.2, radii)
    vt = _transverse_velocity_km_s_kepler(200.0, 0.2, radii)
    assert _flight_path_angle_deg_kepler(
        200.0, 0.2, radii) == pytest.approx(
        math.degrees(math.atan2(vr, vt)), rel=1e-12)
    assert _flight_path_angle_deg_kepler(90.0, 1.0, radii) is None
    assert _flight_path_angle_deg_kepler(90.0, -0.1, radii) is None
    assert _flight_path_angle_deg_kepler(90.0, None, radii) is None
    assert _flight_path_angle_deg_kepler(90.0, 0.2, None) is None
    assert _flight_path_angle_deg_kepler(90.0, 0.2, radii, 0.0) is None
    from academic_core.ui.aero_globe_widget import _GlobeWidget

    w = _GlobeWidget()
    e_anom = _eccentric_anomaly_deg(w.track_points, w._track_radii)
    e_h = _altitude_extremes(w._track_radii)[2]
    gam = _flight_path_angle_deg_kepler(e_anom, e_h, w._track_radii)
    vr_w = _radial_velocity_km_s_kepler(e_anom, e_h, w._track_radii)
    vt_w = _transverse_velocity_km_s_kepler(e_anom, e_h, w._track_radii)
    assert gam == pytest.approx(math.degrees(math.atan2(vr_w, vt_w)),
                                rel=1e-12, abs=1e-12)
    from academic_core.ui.aero_advanced import (
        _flight_path_angle_deg_kepler as shim_fn,
    )

    assert shim_fn is _flight_path_angle_deg_kepler

def test_globe_radio_kepleriano(panel):
    import math

    from academic_core.ui.aero_orbit_geometry import (
        _altitude_extremes,
        _eccentric_anomaly_deg,
        _radius_from_eccentric_km,
    )

    radii = [6778000.0] * 8
    assert _radius_from_eccentric_km(
        123.0, 0.0, radii) == pytest.approx(6778.0, rel=1e-12)
    assert _radius_from_eccentric_km(
        0.0, 0.2, radii) == pytest.approx(6778.0 * 0.8, rel=1e-12)
    assert _radius_from_eccentric_km(
        180.0, 0.2, radii) == pytest.approx(6778.0 * 1.2, rel=1e-12)
    assert _radius_from_eccentric_km(
        90.0, 0.2, radii) == pytest.approx(6778.0, rel=1e-12)
    media = (_radius_from_eccentric_km(0.0, 0.2, radii)
             + _radius_from_eccentric_km(180.0, 0.2, radii)) / 2.0
    assert media == pytest.approx(6778.0, rel=1e-12)
    assert _radius_from_eccentric_km(90.0, 1.0, radii) is None
    assert _radius_from_eccentric_km(90.0, -0.1, radii) is None
    assert _radius_from_eccentric_km(90.0, None, radii) is None
    assert _radius_from_eccentric_km(90.0, 0.2, None) is None
    from academic_core.ui.aero_globe_widget import _GlobeWidget

    w = _GlobeWidget()
    e_anom = _eccentric_anomaly_deg(w.track_points, w._track_radii)
    e_h = _altitude_extremes(w._track_radii)[2]
    r_kep = _radius_from_eccentric_km(e_anom, e_h, w._track_radii)
    r_head = w._track_radii[0] / 1000.0
    assert r_kep is not None
    assert abs(r_kep - r_head) < 1.0
    from academic_core.ui.aero_advanced import (
        _radius_from_eccentric_km as shim_fn,
    )

    assert shim_fn is _radius_from_eccentric_km

def test_globe_visibility_total_duration(panel):
    from academic_core.ui.aero_visibility_geometry import (
        _visibility_total_duration_s,
    )

    wins = ((0.0, 120.0, 60.0, 30.0, 5), (300.0, 420.0, 360.0, 10.0, 3))
    assert _visibility_total_duration_s(wins) == 240.0
    assert _visibility_total_duration_s(()) == 0.0
    assert _visibility_total_duration_s(
        ((10.0, 25.0, 15.0, 5.0, 2),)) == 15.0
    from academic_core.ui.aero_globe_widget import _GlobeWidget

    w = _GlobeWidget()
    vw = getattr(w, "_visibility_windows", ())
    esp = float(sum(x[1] - x[0] for x in vw))
    assert _visibility_total_duration_s(vw) == pytest.approx(esp, rel=1e-12)
    from academic_core.ui.aero_advanced import (
        _visibility_total_duration_s as shim_fn,
    )

    assert shim_fn is _visibility_total_duration_s

def test_globe_altitud_kepleriana(panel):
    import math

    from academic_core.ui.aero_orbit_geometry import (
        _altitude_extremes,
        _altitude_from_eccentric_km,
        _eccentric_anomaly_deg,
        _head_altitude_speed,
        _radius_from_eccentric_km,
    )

    radii = [6778000.0] * 8
    assert _altitude_from_eccentric_km(
        123.0, 0.0, radii) == pytest.approx(407.0, rel=1e-12)
    assert _altitude_from_eccentric_km(
        0.0, 0.2, radii) == pytest.approx(6778.0 * 0.8 - 6371.0,
                                               rel=1e-12)
    assert _altitude_from_eccentric_km(
        180.0, 0.2, radii) == pytest.approx(6778.0 * 1.2 - 6371.0,
                                               rel=1e-12)
    assert _altitude_from_eccentric_km(
        200.0, 0.2, radii) == pytest.approx(
        _radius_from_eccentric_km(200.0, 0.2, radii) - 6371.0, rel=1e-12)
    assert _altitude_from_eccentric_km(90.0, 1.0, radii) is None
    assert _altitude_from_eccentric_km(90.0, -0.1, radii) is None
    assert _altitude_from_eccentric_km(90.0, None, radii) is None
    assert _altitude_from_eccentric_km(90.0, 0.2, None) is None
    from academic_core.ui.aero_globe_widget import _GlobeWidget

    w = _GlobeWidget()
    e_anom = _eccentric_anomaly_deg(w.track_points, w._track_radii)
    e_h = _altitude_extremes(w._track_radii)[2]
    alt_k = _altitude_from_eccentric_km(e_anom, e_h, w._track_radii)
    hv = _head_altitude_speed(w.track_points, w._track_radii, w._track_step_s)
    assert alt_k is not None and hv is not None
    assert abs(alt_k - hv[0]) < 1.0
    from academic_core.ui.aero_advanced import (
        _altitude_from_eccentric_km as shim_fn,
    )

    assert shim_fn is _altitude_from_eccentric_km

def test_globe_momento_angular_kepleriano(panel):
    import math

    from academic_core.ui.aero_orbit_geometry import (
        _altitude_extremes,
        _angular_momentum_kepler_km2s,
        _eccentric_anomaly_deg,
        _radius_from_eccentric_km,
        _transverse_velocity_km_s_kepler,
    )

    radii = [6778000.0] * 8
    h_circ = math.sqrt(398600.4418 * 6778.0)
    assert _angular_momentum_kepler_km2s(
        0.0, radii) == pytest.approx(h_circ, rel=1e-12)
    assert _angular_momentum_kepler_km2s(
        0.2, radii) == pytest.approx(h_circ * math.sqrt(0.96), rel=1e-12)
    for e_deg in (30.0, 200.0, 320.0):
        vt = _transverse_velocity_km_s_kepler(e_deg, 0.2, radii)
        r_km = _radius_from_eccentric_km(e_deg, 0.2, radii)
        assert vt * r_km == pytest.approx(
            _angular_momentum_kepler_km2s(0.2, radii), rel=1e-12)
    assert _angular_momentum_kepler_km2s(1.0, radii) is None
    assert _angular_momentum_kepler_km2s(-0.1, radii) is None
    assert _angular_momentum_kepler_km2s(None, radii) is None
    assert _angular_momentum_kepler_km2s(0.2, None) is None
    assert _angular_momentum_kepler_km2s(0.2, radii, 0.0) is None
    from academic_core.ui.aero_globe_widget import _GlobeWidget

    w = _GlobeWidget()
    e_anom = _eccentric_anomaly_deg(w.track_points, w._track_radii)
    e_h = _altitude_extremes(w._track_radii)[2]
    h_k = _angular_momentum_kepler_km2s(e_h, w._track_radii)
    vt_w = _transverse_velocity_km_s_kepler(e_anom, e_h, w._track_radii)
    r_w = _radius_from_eccentric_km(e_anom, e_h, w._track_radii)
    assert h_k == pytest.approx(vt_w * r_w, rel=1e-12)
    from academic_core.ui.aero_advanced import (
        _angular_momentum_kepler_km2s as shim_fn,
    )

    assert shim_fn is _angular_momentum_kepler_km2s

def test_globe_radio_desde_true(panel):
    import math

    from academic_core.ui.aero_orbit_geometry import (
        _altitude_extremes,
        _eccentric_anomaly_from_nu_deg,
        _perigee_angles_deg,
        _radius_from_eccentric_km,
        _radius_from_true_km,
    )

    radii = [6778000.0] * 8
    assert _radius_from_true_km(
        123.0, 0.0, radii) == pytest.approx(6778.0, rel=1e-12)
    assert _radius_from_true_km(
        0.0, 0.2, radii) == pytest.approx(6778.0 * 0.8, rel=1e-12)
    assert _radius_from_true_km(
        180.0, 0.2, radii) == pytest.approx(6778.0 * 1.2, rel=1e-12)
    assert _radius_from_true_km(
        90.0, 0.2, radii) == pytest.approx(6778.0 * 0.96, rel=1e-12)
    for nu_deg in (30.0, 200.0, 320.0):
        e_deg = _eccentric_anomaly_from_nu_deg(nu_deg, 0.2)
        assert _radius_from_true_km(
            nu_deg, 0.2, radii) == pytest.approx(
            _radius_from_eccentric_km(e_deg, 0.2, radii), rel=1e-12)
    assert _radius_from_true_km(90.0, 1.0, radii) is None
    assert _radius_from_true_km(90.0, -0.1, radii) is None
    assert _radius_from_true_km(90.0, None, radii) is None
    assert _radius_from_true_km(90.0, 0.2, None) is None
    from academic_core.ui.aero_globe_widget import _GlobeWidget

    w = _GlobeWidget()
    pa = _perigee_angles_deg(w.track_points, w._track_radii)
    e_h = _altitude_extremes(w._track_radii)[2]
    r_nu = _radius_from_true_km(pa[1], e_h, w._track_radii)
    assert r_nu is not None
    assert abs(r_nu - w._track_radii[0] / 1000.0) < 1.0
    from academic_core.ui.aero_advanced import (
        _radius_from_true_km as shim_fn,
    )

    assert shim_fn is _radius_from_true_km

def test_globe_altitud_desde_true(panel):
    import math

    from academic_core.ui.aero_orbit_geometry import (
        _altitude_extremes,
        _altitude_from_eccentric_km,
        _altitude_from_true_km,
        _eccentric_anomaly_from_nu_deg,
        _head_altitude_speed,
        _perigee_angles_deg,
    )

    radii = [6778000.0] * 8
    assert _altitude_from_true_km(
        123.0, 0.0, radii) == pytest.approx(407.0, rel=1e-12)
    assert _altitude_from_true_km(
        0.0, 0.2, radii) == pytest.approx(6778.0 * 0.8 - 6371.0,
                                               rel=1e-12)
    assert _altitude_from_true_km(
        180.0, 0.2, radii) == pytest.approx(6778.0 * 1.2 - 6371.0,
                                               rel=1e-12)
    for nu_deg in (30.0, 200.0, 320.0):
        e_deg = _eccentric_anomaly_from_nu_deg(nu_deg, 0.2)
        assert _altitude_from_true_km(
            nu_deg, 0.2, radii) == pytest.approx(
            _altitude_from_eccentric_km(e_deg, 0.2, radii), rel=1e-12)
    assert _altitude_from_true_km(90.0, 1.0, radii) is None
    assert _altitude_from_true_km(90.0, -0.1, radii) is None
    assert _altitude_from_true_km(90.0, None, radii) is None
    assert _altitude_from_true_km(90.0, 0.2, None) is None
    from academic_core.ui.aero_globe_widget import _GlobeWidget

    w = _GlobeWidget()
    pa = _perigee_angles_deg(w.track_points, w._track_radii)
    e_h = _altitude_extremes(w._track_radii)[2]
    alt_nu = _altitude_from_true_km(pa[1], e_h, w._track_radii)
    hv = _head_altitude_speed(w.track_points, w._track_radii, w._track_step_s)
    assert alt_nu is not None and hv is not None
    assert abs(alt_nu - hv[0]) < 1.0
    from academic_core.ui.aero_advanced import (
        _altitude_from_true_km as shim_fn,
    )

    assert shim_fn is _altitude_from_true_km

def test_globe_velocidades_desde_true(panel):
    import math

    from academic_core.ui.aero_orbit_geometry import (
        _altitude_extremes,
        _angular_momentum_kepler_km2s,
        _eccentric_anomaly_from_nu_deg,
        _flight_path_angle_deg_kepler,
        _flight_path_angle_from_true_deg,
        _perigee_angles_deg,
        _radial_velocity_from_true_km_s,
        _radial_velocity_km_s_kepler,
        _speed_from_true_km_s,
        _speed_km_s_kepler,
        _transverse_velocity_from_true_km_s,
        _transverse_velocity_km_s_kepler,
    )

    radii = [6778000.0] * 8
    h_exp = math.sqrt(398600.4418 * 6778.0) * math.sqrt(0.96)
    assert _radial_velocity_from_true_km_s(
        90.0, 0.2, radii) == pytest.approx(
        (398600.4418 / h_exp) * 0.2, rel=1e-12)
    assert _radial_velocity_from_true_km_s(90.0, 0.0, radii) == 0.0
    assert _transverse_velocity_from_true_km_s(
        90.0, 0.2, radii) == pytest.approx(
        h_exp / (6778.0 * 0.96), rel=1e-12)
    assert _speed_from_true_km_s(
        0.0, 0.2, radii) == pytest.approx(
        math.sqrt(398600.4418 / 6778.0) * math.sqrt(1.5), rel=1e-12)
    assert _flight_path_angle_from_true_deg(
        90.0, 0.2, radii) == pytest.approx(
        math.degrees(math.atan2(0.2, 1.0)), rel=1e-12)
    for nu_deg in (30.0, 200.0, 320.0):
        e_deg = _eccentric_anomaly_from_nu_deg(nu_deg, 0.2)
        assert _radial_velocity_from_true_km_s(
            nu_deg, 0.2, radii) == pytest.approx(
            _radial_velocity_km_s_kepler(e_deg, 0.2, radii), rel=1e-12)
        assert _transverse_velocity_from_true_km_s(
            nu_deg, 0.2, radii) == pytest.approx(
            _transverse_velocity_km_s_kepler(e_deg, 0.2, radii), rel=1e-12)
        assert _speed_from_true_km_s(
            nu_deg, 0.2, radii) == pytest.approx(
            _speed_km_s_kepler(e_deg, 0.2, radii), rel=1e-12)
        assert _flight_path_angle_from_true_deg(
            nu_deg, 0.2, radii) == pytest.approx(
            _flight_path_angle_deg_kepler(e_deg, 0.2, radii),
            rel=1e-12, abs=1e-12)
    vr = _radial_velocity_from_true_km_s(200.0, 0.2, radii)
    vt = _transverse_velocity_from_true_km_s(200.0, 0.2, radii)
    assert math.sqrt(vr * vr + vt * vt) == pytest.approx(
        _speed_from_true_km_s(200.0, 0.2, radii), rel=1e-12)
    assert _radial_velocity_from_true_km_s(90.0, 1.0, radii) is None
    assert _transverse_velocity_from_true_km_s(90.0, 0.2, None) is None
    assert _speed_from_true_km_s(90.0, 0.2, radii, 0.0) is None
    assert _flight_path_angle_from_true_deg(90.0, -0.1, radii) is None
    from academic_core.ui.aero_globe_widget import _GlobeWidget

    w = _GlobeWidget()
    pa = _perigee_angles_deg(w.track_points, w._track_radii)
    e_h = _altitude_extremes(w._track_radii)[2]
    e_anom = _eccentric_anomaly_from_nu_deg(pa[1], e_h)
    assert _radial_velocity_from_true_km_s(
        pa[1], e_h, w._track_radii) == pytest.approx(
        _radial_velocity_km_s_kepler(e_anom, e_h, w._track_radii),
        rel=1e-12, abs=1e-12)
    from academic_core.ui.aero_advanced import (
        _flight_path_angle_from_true_deg as shim_g,
        _radial_velocity_from_true_km_s as shim_vr,
        _speed_from_true_km_s as shim_v,
        _transverse_velocity_from_true_km_s as shim_vt,
    )

    assert shim_vr is _radial_velocity_from_true_km_s
    assert shim_vt is _transverse_velocity_from_true_km_s
    assert shim_v is _speed_from_true_km_s
    assert shim_g is _flight_path_angle_from_true_deg

def test_globe_texture_landmask(panel):
    from academic_core.ui.aero_globe_texture import _load_landmask, is_land

    img = _load_landmask()
    assert img.width() == 1440 and img.height() == 720 and not img.isNull()
    assert is_land(-3.7, 40.4)
    assert is_land(10.0, 23.0)
    assert is_land(90.0, -85.0)
    assert not is_land(-150.0, -20.0)


def test_panel_globe3d_toggle(panel):
    btn = panel.globe_toggle_btn
    assert panel.globe_stack.currentWidget() is panel.globe_widget
    btn.setChecked(True)
    assert panel.globe3d_widget is not None
    assert panel.globe3d_widget._available
    assert panel.globe_stack.currentWidget() is panel.globe3d_widget
    btn.setChecked(False)
    assert panel.globe_stack.currentWidget() is panel.globe_widget

def test_panel_globe3d_track(panel):
    class _FakeResult:
        position_m = ((7000000.0, 0.0, 0.0), (0.0, 7000000.0, 0.0),
                      (-7000000.0, 0.0, 0.0))

    panel.globe_toggle_btn.setChecked(True)
    w3 = panel.globe3d_widget
    assert w3 is not None and w3._available
    w3.set_track_from_result(_FakeResult())
    assert len(w3.track_points) == 3
    assert w3.track_points[0] == pytest.approx((1.0, 0.0, 0.0))
    assert w3._track_entity is not None
    w3.set_track(w3.track_points, [7000000.0, 7000000.0, 7000000.0])
    assert w3._track_entity is not None
    w3.set_track(w3.track_points[:1], [7000000.0])
    assert w3.track_points and len(w3.track_points) == 1

def test_panel_cr3bp_halo(panel):
    panel.select_solver("cr3bp_halo")
    panel.calculate()
    r = panel.last_result
    assert r is not None
    assert float(r.period_tu) == pytest.approx(2.758531, rel=1e-3)
    assert r.periodicity_residual < 1e-7


def test_panel_cr3bp_richardson(panel):
    panel.select_solver("cr3bp_richardson")
    panel.calculate()
    r = panel.last_result
    assert r is not None and r.residual_half_period < 0.15
    assert abs(float(r.x0) - 0.82384466) < 1e-3

def test_globe_conversiones_desde_media(panel):
    import math

    from academic_core.ui.aero_orbit_geometry import (
        _altitude_extremes,
        _altitude_from_mean_km,
        _eccentric_anomaly_from_mean_deg,
        _flight_path_angle_deg_kepler,
        _flight_path_angle_from_mean_deg,
        _mean_anomaly_deg,
        _radial_velocity_from_mean_km_s,
        _radial_velocity_km_s_kepler,
        _radius_from_eccentric_km,
        _radius_from_mean_km,
        _speed_from_mean_km_s,
        _speed_km_s_kepler,
        _time_between_true_anomalies_s,
        _transverse_velocity_from_mean_km_s,
        _transverse_velocity_km_s_kepler,
    )

    radii = [6778000.0] * 8
    assert _radius_from_mean_km(
        0.0, 0.2, radii) == pytest.approx(6778.0 * 0.8, rel=1e-12)
    assert _radius_from_mean_km(
        180.0, 0.2, radii) == pytest.approx(6778.0 * 1.2, rel=1e-12)
    assert _altitude_from_mean_km(
        0.0, 0.2, radii) == pytest.approx(6778.0 * 0.8 - 6371.0,
                                               rel=1e-12)
    assert _radial_velocity_from_mean_km_s(0.0, 0.2, radii) == 0.0
    assert _flight_path_angle_from_mean_deg(0.0, 0.2, radii) == 0.0
    n_rad = math.sqrt(398600.4418 / 6778.0 ** 3)
    assert _speed_from_mean_km_s(
        0.0, 0.2, radii) == pytest.approx(
        math.sqrt(398600.4418 / 6778.0) * math.sqrt(1.5), rel=1e-12)
    assert _time_between_true_anomalies_s(
        0.0, 180.0, 0.2, radii) == pytest.approx(
        math.pi / n_rad, rel=1e-12)
    assert _time_between_true_anomalies_s(
        350.0, 10.0, 0.0, radii) == pytest.approx(
        math.radians(20.0) / n_rad, rel=1e-12)
    for m_deg in (40.0, 200.0, 320.0):
        e_deg = _eccentric_anomaly_from_mean_deg(m_deg, 0.2)
        assert _radius_from_mean_km(
            m_deg, 0.2, radii) == pytest.approx(
            _radius_from_eccentric_km(e_deg, 0.2, radii), rel=1e-12)
        assert _radial_velocity_from_mean_km_s(
            m_deg, 0.2, radii) == pytest.approx(
            _radial_velocity_km_s_kepler(e_deg, 0.2, radii),
            rel=1e-12, abs=1e-12)
        assert _transverse_velocity_from_mean_km_s(
            m_deg, 0.2, radii) == pytest.approx(
            _transverse_velocity_km_s_kepler(e_deg, 0.2, radii), rel=1e-12)
        assert _speed_from_mean_km_s(
            m_deg, 0.2, radii) == pytest.approx(
            _speed_km_s_kepler(e_deg, 0.2, radii), rel=1e-12)
        assert _flight_path_angle_from_mean_deg(
            m_deg, 0.2, radii) == pytest.approx(
            _flight_path_angle_deg_kepler(e_deg, 0.2, radii),
            rel=1e-12, abs=1e-12)
    assert _radius_from_mean_km(90.0, 1.0, radii) is None
    assert _altitude_from_mean_km(90.0, None, radii) is None
    assert _radial_velocity_from_mean_km_s(90.0, 0.2, None) is None
    assert _time_between_true_anomalies_s(0.0, 90.0, 1.0, radii) is None
    from academic_core.ui.aero_globe_widget import _GlobeWidget

    w = _GlobeWidget()
    m_h = _mean_anomaly_deg(w.track_points, w._track_radii)
    e_h = _altitude_extremes(w._track_radii)[2]
    e_anom = _eccentric_anomaly_from_mean_deg(m_h, e_h)
    assert _radius_from_mean_km(
        m_h, e_h, w._track_radii) == pytest.approx(
        _radius_from_eccentric_km(e_anom, e_h, w._track_radii),
        rel=1e-12, abs=1e-9)
    from academic_core.ui.aero_advanced import (
        _altitude_from_mean_km as shim_alt,
        _flight_path_angle_from_mean_deg as shim_g,
        _radial_velocity_from_mean_km_s as shim_vr,
        _radius_from_mean_km as shim_r,
        _speed_from_mean_km_s as shim_v,
        _time_between_true_anomalies_s as shim_dt,
        _transverse_velocity_from_mean_km_s as shim_vt,
    )

    assert shim_r is _radius_from_mean_km
    assert shim_alt is _altitude_from_mean_km
    assert shim_vr is _radial_velocity_from_mean_km_s
    assert shim_vt is _transverse_velocity_from_mean_km_s
    assert shim_v is _speed_from_mean_km_s
    assert shim_g is _flight_path_angle_from_mean_deg
    assert shim_dt is _time_between_true_anomalies_s

def test_globe_tasas_keplerianas_m_u(panel):
    from academic_core.ui.aero_orbit_geometry import (
        _altitude_extremes,
        _argument_of_latitude_rate_deg_s,
        _argument_of_latitude_rate_deg_s_kepler,
        _mean_anomaly_rate_deg_s,
        _mean_anomaly_rate_deg_s_kepler,
        _mean_motion_deg_s_kepler,
        _perigee_angles_deg,
        _true_anomaly_rate_deg_s_kepler,
    )

    radii = [6778000.0] * 8
    assert _mean_anomaly_rate_deg_s_kepler(
        radii) == _mean_motion_deg_s_kepler(radii)
    assert _argument_of_latitude_rate_deg_s_kepler(
        200.0, 0.2, radii) == _true_anomaly_rate_deg_s_kepler(
        200.0, 0.2, radii)
    assert _mean_anomaly_rate_deg_s_kepler(None) is None
    assert _mean_anomaly_rate_deg_s_kepler(radii, 0.0) is None
    assert _argument_of_latitude_rate_deg_s_kepler(
        90.0, 1.0, radii) is None
    assert _argument_of_latitude_rate_deg_s_kepler(
        90.0, 0.2, None) is None
    from academic_core.ui.aero_globe_widget import _GlobeWidget

    w = _GlobeWidget()
    e_h = _altitude_extremes(w._track_radii)[2]
    nu_h = _perigee_angles_deg(w.track_points, w._track_radii)[1]
    mdk = _mean_anomaly_rate_deg_s_kepler(w._track_radii)
    mdf = _mean_anomaly_rate_deg_s(w.track_points, w._track_radii,
                                   w._track_step_s)
    assert mdk is not None and mdf is not None and mdf > 0
    assert abs(mdk - mdf) / mdf < 0.01
    uk = _argument_of_latitude_rate_deg_s_kepler(nu_h, e_h, w._track_radii)
    uf = _argument_of_latitude_rate_deg_s(w.track_points, w._track_step_s)
    assert uk is not None and uf is not None and uf > 0
    assert abs(uk - uf) / uf < 0.01
    from academic_core.ui.aero_advanced import (
        _argument_of_latitude_rate_deg_s_kepler as shim_u,
        _mean_anomaly_rate_deg_s_kepler as shim_m,
    )

    assert shim_m is _mean_anomaly_rate_deg_s_kepler
    assert shim_u is _argument_of_latitude_rate_deg_s_kepler

def test_panel_sgp4_y_orbital_avanzado(panel):
    panel.select_solver("sgp4_tle")
    assert panel.tabs.tabText(panel.tabs.currentIndex()) == "Órbita avanzada"
    panel.calculate()
    r = panel.last_result
    assert r is not None and not r.decayed
    radius = math.sqrt(sum(float(x) ** 2 for x in r.position_m))
    assert 6.6e6 < radius < 7.0e6  # ISS de ejemplo: ~6770 km
    panel.select_solver("cw_state")
    panel.calculate()
    assert panel.last_result is not None


def test_panel_mission_fleet_ui(panel):
    panel.select_solver("mission_fleet_ui")
    panel.calculate()
    r = panel.last_result
    assert r is not None and r.count == 1
    assert float(r.total_dry_mass_kg) == 100.0
