# SPDX-License-Identifier: MIT
"""Sistemas de nave de la Oleada 2 (capa 42, ORACULO de diseño) e informe (AE-REP-001).

Oráculos: conservación de momento/energía en giro libre y convergencia PD;
EPS con aritmética de fracciones exacta; térmico estacionario resuelto a mano
(350/450 K) y transitorio que converge a él; modos FEM contra fórmulas
analíticas de viga (cantiliver/SS) y contra la frecuencia de `advanced_orbit`;
fiabilidad/FTA contra exponenciales y enumeración manual; dosis suma directa.
"""

from __future__ import annotations

import math
from decimal import Decimal as D
from fractions import Fraction

import pytest

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.orbital import spacecraft_systems as SS
from academic_core.domain.circuits.orbital.advanced_orbit import (
    cantilever_beam_frequency_hz,
)
from academic_core.domain.circuits.orbital.system_model import (
    mission_report_from_budgets,
    mission_rollup_from_budgets,
)

Q0 = (1.0, 0.0, 0.0, 0.0)
INERTIA = (10.0, 12.0, 14.0)


def test_gnc_giro_libre_conserva_y_pd_converge():
    w0 = (0.10, 0.20, -0.05)
    free = SS.attitude_closed_loop_simulation(
        initial_quaternion_wxyz=Q0, initial_angular_velocity_rad_s=w0,
        target_quaternion_wxyz=Q0, principal_moments_kg_m2=INERTIA,
        duration_s=5, step_s=0.01, kp_n_m_rad=0, kd_n_m_s_rad=0,
        wheel_torque_max_n_m=1.0, wheel_momentum_capacity_nms=100.0)
    h0 = math.sqrt(sum((INERTIA[i] * w0[i]) ** 2 for i in range(3)))
    hf = math.sqrt(sum((INERTIA[i] * free.final_angular_velocity_rad_s[i]) ** 2
                       for i in range(3)))
    ke0 = 0.5 * sum(INERTIA[i] * w0[i] ** 2 for i in range(3))
    kef = 0.5 * sum(INERTIA[i] * free.final_angular_velocity_rad_s[i] ** 2
                    for i in range(3))
    assert abs(hf / h0 - 1) < 1e-9 and abs(kef / ke0 - 1) < 1e-9
    tgt = (math.cos(math.radians(12.5)), math.sin(math.radians(12.5)), 0.0, 0.0)
    pd = SS.attitude_closed_loop_simulation(
        initial_quaternion_wxyz=Q0, initial_angular_velocity_rad_s=(0, 0, 0),
        target_quaternion_wxyz=tgt, principal_moments_kg_m2=INERTIA,
        duration_s=30, step_s=0.05, kp_n_m_rad=D("0.5"), kd_n_m_s_rad=D(3),
        wheel_torque_max_n_m=D("0.2"), wheel_momentum_capacity_nms=D(50),
        gyro_bias_rad_s=(D("0.001"), 0, 0), gyro_noise_std_rad_s=D("0.0005"),
        seed=7)
    assert abs(pd.initial_pointing_error_rad - math.radians(25)) < 1e-9
    assert pd.final_pointing_error_rad < 0.02
    assert pd.max_applied_torque_n_m <= 0.2 + 1e-12 and pd.saturated_steps >= 1


def test_eps_contra_fracciones_y_factibilidad():
    ok = SS.eps_orbit_power_profile(
        orbital_period_s=D(5400), eclipse_duration_s=D(1800),
        solar_array_power_w=D(1000), load_sun_w=D(400), load_eclipse_w=D(200),
        battery_capacity_ah=D(20), bus_voltage_v=D(28),
        depth_of_discharge_limit=D("0.3"), charge_efficiency=D("0.9"),
        discharge_efficiency=D(1), num_orbits=1, initial_soc=D("0.8"))
    # A mano: cap=560 Wh, E0=448; sol +600W*1h*0.9 -> tope 560 (carga 112);
    # eclipse -200W*0.5h/1 -> 460 Wh. SOC final = 460/560 = 23/28.
    assert abs(float(ok.final_soc) - float(Fraction(23, 28))) < 1e-12
    assert float(ok.total_charged_wh) == 112.0 and float(ok.total_discharged_wh) == 100.0
    assert float(ok.min_soc) == 0.8 and ok.feasible
    bad = SS.eps_orbit_power_profile(
        orbital_period_s=D(5400), eclipse_duration_s=D(1800),
        solar_array_power_w=D(1000), load_sun_w=D(400), load_eclipse_w=D(2000),
        battery_capacity_ah=D(20), bus_voltage_v=D(28),
        depth_of_discharge_limit=D("0.3"), charge_efficiency=D("0.9"),
        discharge_efficiency=D(1), num_orbits=1, initial_soc=D("0.8"))
    assert not bad.feasible and float(bad.min_soc) == 0.0
    with pytest.raises(ControlError):
        SS.eps_orbit_power_profile(
            orbital_period_s=D(100), eclipse_duration_s=D(200),
            solar_array_power_w=D(1), load_sun_w=D(1), load_eclipse_w=D(1),
            battery_capacity_ah=D(1), bus_voltage_v=D(1),
            depth_of_discharge_limit=D("0.5"), charge_efficiency=D(1),
            discharge_efficiency=D(1), num_orbits=1, initial_soc=D("0.5"))


def test_termico_estacionario_a_mano_y_transitorio():
    st = SS.thermal_node_network_steady_state(
        num_nodes=2, links=((0, 1, D(1)),), boundaries=((0, D(2), D(300)),),
        external_power_w=(D(0), D(100)))
    assert [float(t) for t in st.temperatures_k] == [350.0, 450.0]
    tr = SS.thermal_node_network_transient(
        node_heat_capacities_j_k=(D(100), D(100)), links=((0, 1, D(1)),),
        boundaries=((0, D(2), D(300)),), external_power_w=(D(0), D(100)),
        temperatures0_k=(D(300), D(350)), duration_s=D(5000), step_s=D(10))
    assert all(abs(float(t) - e) < 0.01
               for t, e in zip(tr.final_temperatures_k, (350.0, 450.0)))
    with pytest.raises(ControlError):  # red flotante sin frontera: singular
        SS.thermal_node_network_steady_state(
            num_nodes=2, links=((0, 1, D(1)),), boundaries=(),
            external_power_w=(D(0), D(100)))


def test_modal_contra_analitico():
    e_mod, iz, rho_a, ltot = 200e9, 8e-6, 5.0, 2.0
    elems = tuple((D(str(e_mod)), D(str(iz)), D(str(rho_a)), D("0.5"))
                  for _ in range(4))
    cant = SS.fem_beam_modal_frequencies(
        elements=elems, supports=((True, True),) + ((False, False),) * 4,
        num_modes=2)
    ana = cantilever_beam_frequency_hz(
        youngs_modulus_pa=D(str(e_mod)), second_moment_m4=D(str(iz)),
        density_kg_m3=D(2700), area_m2=D(str(rho_a / 2700)),
        length_m=D(str(ltot)))
    assert abs(cant.frequencies_hz[0] / float(ana) - 1) < 0.001
    assert cant.frequencies_hz[1] > cant.frequencies_hz[0]
    ss = SS.fem_beam_modal_frequencies(
        elements=elems,
        supports=((True, False),) + ((False, False),) * 3 + ((True, False),),
        num_modes=1)
    ana_ss = math.pi / (2 * ltot ** 2) * math.sqrt(e_mod * iz / rho_a)
    assert abs(ss.frequencies_hz[0] / ana_ss - 1) < 0.001
    with pytest.raises(ControlError):
        SS.fem_beam_modal_frequencies(
            elements=elems, supports=((True, True),) * 5)


def test_fiabilidad_fta_entorno_bisagra():
    rel = SS.mission_reliability(
        failure_rates_per_hour=(D("0.001"), D("0.002")), duration_h=D(1000),
        mode="series")
    assert abs(float(rel.reliability) / math.exp(-3) - 1) < 1e-12
    par = SS.mission_reliability(
        failure_rates_per_hour=(D("0.001"), D("0.002")), duration_h=D(1000),
        mode="parallel")
    esperado = 1 - (1 - math.exp(-1)) * (1 - math.exp(-2))
    assert abs(float(par.reliability) - esperado) < 1e-12
    cuts = SS.fault_tree_minimal_cut_sets(tree=("AND", "A", ("OR", "B", "C")))
    assert cuts == (("A", "B"), ("A", "C"))
    podado = SS.fault_tree_minimal_cut_sets(tree=("OR", ("AND", "A", "B"), "A"))
    assert podado == (("A",),)
    prob = SS.fault_tree_top_probability(
        tree=("AND", "A", ("OR", "B", "C")),
        event_probabilities=(("A", D("0.1")), ("B", D("0.2")), ("C", D("0.3"))))
    assert abs(float(prob) - 0.1 * (1 - 0.8 * 0.7)) < 1e-12
    with pytest.raises(ControlError):
        SS.fault_tree_top_probability(
            tree=("AND", "A", "C"),
            event_probabilities=(("A", D("0.1")),))
    dose = SS.radiation_dose_gy(
        bin_fluences_cm2=(D(1000000000), D(2000000000)),
        dose_factors_gy_cm2=(D("1E-9"), D("2E-9")), shielding_attenuation=D("0.5"))
    assert float(dose.dose_gy) == 2.5
    p_sw = SS.solar_wind_pressure_pa(density_cm3=D(5), speed_m_s=D(400000))
    assert abs(float(p_sw) / (5e6 * 1.67262192369e-27 * 400000.0 ** 2) - 1) < 1e-12
    hn = SS.hinge_deployment_simulation(
        moment_of_inertia_kg_m2=2, spring_torque_n_m=D("0.5"),
        damping_n_m_s_rad=D("0.8"), target_angle_rad=D("1.57"),
        duration_s=30, step_s=D("0.02"))
    assert hn.latched and hn.final_angle_rad == 1.57 and hn.final_rate_rad_s == 0.0


def test_workbench_rollup_e_informe():
    kw = dict(mission_id="demo-leo", central_body="Earth", frame="ECI",
              epoch_jd=D("2460000.5"), subsystem_names=("bus", "payload"),
              dry_mass_kg=(D(100), D(50)), wet_mass_kg=(D(150), D(80)),
              power_demand_w=(D(800), D(200)),
              delta_v_capability_m_s=(D(3000), D(0)),
              delta_v_required_m_s=(D(2500), D(0)),
              mass_capacity_kg=D(1000), power_capacity_w=D(2000),
              link_margin_db=D(3))
    roll = mission_rollup_from_budgets(**kw)
    assert roll.ready and roll.total_wet_mass_kg == D(230)
    informe = mission_report_from_budgets(**kw)
    assert informe.startswith("# Informe de misión")
    assert "Masa húmeda total: 230" in informe and "LISTO" in informe
def test_gnc_ekf_estima_y_controla():
    tgt = (math.cos(math.radians(12.5)), math.sin(math.radians(12.5)), 0.0, 0.0)
    base = dict(initial_quaternion_wxyz=Q0, initial_angular_velocity_rad_s=(0, 0, 0),
                target_quaternion_wxyz=tgt, principal_moments_kg_m2=INERTIA,
                duration_s=60, step_s=0.05, kp_n_m_rad=D("0.5"), kd_n_m_s_rad=D(3),
                wheel_torque_max_n_m=D("0.2"), wheel_momentum_capacity_nms=D(50),
                gyro_bias_true_rad_s=(D("0.01"), D("-0.005"), D("0.008")),
                gyro_noise_std_rad_s=D("0.001"), attitude_meas_std_rad=D("0.001"),
                initial_estimation_error_rad=D("0.05"), seed=7)
    con = SS.attitude_ekf_closed_loop_simulation(
        attitude_meas_interval_s=D(1), **base)
    assert con.final_estimation_error_rad < 0.01
    assert con.rms_estimation_error_rad < 0.01
    assert con.final_bias_error_rad_s < 0.001
    assert con.final_true_pointing_error_rad < 0.01
    sin = SS.attitude_ekf_closed_loop_simulation(
        attitude_meas_interval_s=None, **base)
    # Sin medidas el sesgo no estimado deriva la estimación (y el control la sigue).
    assert sin.final_estimation_error_rad > 0.5
    assert sin.rms_estimation_error_rad > 10 * con.rms_estimation_error_rad
    with pytest.raises(ControlError):
        SS.attitude_ekf_closed_loop_simulation(
            attitude_meas_interval_s=D(0), **base)
def test_eps_distribucion_contra_fracciones():
    r = SS.eps_distribution_network(
        bus_voltage_v=D(28),
        loads=(("heater", D(24), D(240), D("0.9")),
               ("payload", D(12), D(120), D("0.85"))),
        harness_resistance_ohm=D("0.1"), source_capacity_w=D(500))
    pin = Fraction(240) / Fraction(9, 10) + Fraction(120) / Fraction(85, 100)
    ibus = pin / 28
    loss = ibus * ibus * Fraction(1, 10)
    assert abs(float(r.total_bus_input_power_w) - float(pin)) < 1e-9
    assert abs(float(r.bus_current_a) - float(ibus)) < 1e-12
    assert abs(float(r.harness_loss_w) - float(loss)) < 1e-9
    assert abs(float(r.source_power_w) - float(pin + loss)) < 1e-9
    assert abs(float(r.source_margin_w) - float(500 - (pin + loss))) < 1e-9
    assert r.rows[0].name == "heater"
    with pytest.raises(ControlError):
        SS.eps_distribution_network(
            bus_voltage_v=D(28),
            loads=(("x", D(12), D(10), D("1.1")),))


def test_fmea_tabular_rpn_y_criticos():
    fm = (("reaction wheel", "attitude control", "bearing wear",
           "loss of pointing", 8, 3, 4),
          ("battery", "power storage", "cell short", "bus undervoltage",
           9, 2, 3),
          ("downlink radio", "telemetry", "PA failure", "loss of telemetry",
           7, 4, 5))
    t = SS.fmea_table(failure_modes=fm)
    assert [row.rpn for row in t.rows] == [140, 96, 54]
    assert t.rows[0].item == "downlink radio" and t.max_rpn == 140
    crit = SS.fmea_critical_items(failure_modes=fm, rpn_threshold=100)
    assert [row.item for row in crit] == ["downlink radio"]
    with pytest.raises(ControlError):
        SS.fmea_table(failure_modes=(("x", "f", "m", "e", 11, 1, 1),))
    with pytest.raises(ControlError):
        SS.fmea_table(failure_modes=(("x", "f", "m", "e", 1, 1, 1),
                                      ("x", "f", "m", "otro efecto", 2, 2, 2)))
def test_trapped_spectrum_tabla_suministrada():
    # Tabla en ley de potencias exacta Flu=1e10 * E^-2: la interpolación
    # log-log debe reproducirla en los puntos medios (sqrt(10), sqrt(1000)).
    r = SS.trapped_dose_from_spectrum_table(
        table_energies_mev=(D(1), D(10), D(100)),
        table_fluences_cm2=(D(10000000000), D(100000000), D(1000000)),
        target_energies_mev=(D("3.1622776601683795"), D("31.622776601683793")),
        dose_factors_gy_cm2=(D("1E-9"), D("2E-9")),
        shielding_attenuation=D("0.5"))
    assert abs(float(r.interpolated_fluences_cm2[0]) / 1e9 - 1) < 1e-9
    assert abs(float(r.interpolated_fluences_cm2[1]) / 1e7 - 1) < 1e-9
    assert abs(float(r.dose_gy) - 0.51) < 1e-9
    with pytest.raises(ControlError):  # fuera de tabla: no extrapolar
        SS.trapped_dose_from_spectrum_table(
            table_energies_mev=(D(1), D(10)), table_fluences_cm2=(D(10), D(1)),
            target_energies_mev=(D(20),), dose_factors_gy_cm2=(D(1),))
    with pytest.raises(ControlError):  # energías no crecientes
        SS.trapped_dose_from_spectrum_table(
            table_energies_mev=(D(10), D(1)), table_fluences_cm2=(D(1), D(10)),
            target_energies_mev=(D(5),), dose_factors_gy_cm2=(D(1),))
