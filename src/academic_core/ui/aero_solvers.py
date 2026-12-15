"""Registro de solvers del panel avanzado (parámetros, módulo de dominio y presets).

Capa 224: módulo extraído de aero_advanced.py por tema (ver AGENTS.md, «Module organization»).
"""

from __future__ import annotations

import dataclasses
import math
from decimal import Decimal


@dataclasses.dataclass(frozen=True)
class _Param:
    name: str
    label: str
    default: str = ""
    unit: str = ""
    kind: str = "decimal"  # decimal | int | text | bool | mesh | rows | pairs
    optional: bool = False

@dataclasses.dataclass(frozen=True)
class _Solver:
    sid: str
    title: str
    module: str
    attr: str
    params: tuple

def _p(name, label, default="", unit="", kind="decimal", optional=False):
    return _Param(name, label, default, unit, kind, optional)

MOC = "academic_core.domain.circuits.orbital.moc_nozzle"

LP = "academic_core.domain.circuits.satcom.link_problems"

ADV = "academic_core.domain.circuits.orbital.advanced_orbit"

ROCKET = "academic_core.domain.circuits.orbital.rocket"

ANT = "academic_core.domain.circuits.satcom.antennas"

SC = "academic_core.domain.circuits.orbital.spacecraft_systems"

SYS = "academic_core.domain.circuits.orbital.system_model"

MAN = "academic_core.domain.circuits.orbital.maneuvers"

_SOLVERS = (
    _Solver("moc_planar", "MoC planar (longitud mínima)", MOC, "moc_minimum_length_nozzle", (
        _p("exit_mach", "Mach de salida", "2.4"), _p("gamma", "γ", "1.4"),
        _p("throat_half_height_m", "Semialtura garganta", "1", "m"),
        _p("n_characteristics", "Características", "12", "", "int"))),
    _Solver("moc_axi", "MoC axisimétrico (fuente λ=1)", MOC, "moc_axisymmetric_nozzle", (
        _p("exit_mach", "Mach de salida", "2.4"), _p("gamma", "γ", "1.4"),
        _p("throat_radius_m", "Radio garganta", "1", "m"),
        _p("n_characteristics", "Características", "12", "", "int"),
        _p("include_source_terms", "Término fuente", "true", "", "bool"))),
    _Solver("moc_conserved", "MoC axisimétrico conservado (cierre integral λ)", MOC,
            "moc_axisymmetric_nozzle_conserved", (
        _p("exit_mach", "Mach de salida", "2.4"), _p("gamma", "γ", "1.4"),
        _p("throat_radius_m", "Radio garganta", "1", "m"),
        _p("n_characteristics", "Características", "12", "", "int"))),
    _Solver("moc_axi_diag", "MoC axisimétrico: diagnóstico streamlines", MOC,
            "moc_axisymmetric_streamline_diagnostic", (
        _p("exit_mach", "Mach de salida", "2.4"), _p("gamma", "γ", "1.4"),
        _p("throat_radius_m", "Radio garganta", "1", "m"),
        _p("n_characteristics", "Características", "12", "", "int"),
        _p("n_streamtubes", "Tubos de flujo", "12", "", "int"))),
    _Solver("ber_ebno", "BER desde E_b/N_0 (dB)", LP, "ber_from_ebno_db", (
        _p("scheme", "Esquema", "qpsk", "", "text"), _p("ebno_db", "E_b/N_0", "8.4", "dB"))),
    _Solver("req_ebno", "E_b/N_0 requerida para una BER", LP, "required_ebno_db_for_ber", (
        _p("scheme", "Esquema", "qpsk", "", "text"), _p("target_ber", "BER objetivo", "1E-4"))),
    _Solver("repetition_ber", "BER código de repetición", LP, "repetition_code_ber", (
        _p("crossover_probability", "Prob. cruce p", "0.1"),
        _p("repetitions", "Repeticiones n (impar)", "3", "", "int"))),
    _Solver("shannon_dbm", "Capacidad de Shannon desde dBm", LP, "shannon_capacity_bps_from_dbm", (
        _p("signal_power_dbm", "Potencia señal", "-80", "dBm"),
        _p("noise_density_dbm_per_hz", "Densidad de ruido kT", "-174", "dBm/Hz"),
        _p("bandwidth_hz", "Ancho de banda", "1000000", "Hz"))),
    _Solver("shannon_max", "Capacidad de Shannon (SNR lineal)", LP, "shannon_max_rate_bps", (
        _p("bandwidth_hz", "Ancho de banda", "1000000", "Hz"),
        _p("snr_linear", "SNR lineal", "63"))),
    _Solver("shannon_req_cn", "C/N requerida por eficiencia espectral", LP, "shannon_required_cn_db", (
        _p("spectral_efficiency", "Eficiencia espectral η", "2", "bit/s/Hz"),)),
    _Solver("decoder_fail", "Fallo de decodificador por bloques", LP,
            "block_decoder_failure_probability", (
        _p("block_length", "Longitud n", "7", "", "int"),
        _p("correction_capability", "Corrección t", "1", "", "int"),
        _p("crossover_probability", "Prob. cruce p", "0.1"))),
    _Solver("decoder_ok", "Decodificación correcta (bloques)", LP,
            "block_decoder_success_probability", (
        _p("block_length", "Longitud n", "7", "", "int"),
        _p("correction_capability", "Corrección t", "1", "", "int"),
        _p("crossover_probability", "Prob. cruce p", "0.1"))),
    _Solver("dmin", "Distancia mínima Hamming desde G", LP,
            "minimum_distance_from_generator_matrix", (
        _p("generator_rows", "Filas de G (una por línea)", "100101\n010011\n001110", "", "rows"),)),
    _Solver("linear_codeword", "Palabra lineal desde ejemplos", LP,
            "linear_codeword_from_examples", (
        _p("message", "Mensaje", "0010", "", "text"),
        _p("examples", "Ejemplos msg:cód (uno por línea)", "0001:0000111\n0011:1100110", "", "pairs"))),
    _Solver("rice_ber", "BER media Rice (BPSK)", LP, "rice_average_ber_bpsk", (
        _p("average_ebno_db", "E_b/N_0 media", "10", "dB"), _p("rice_k", "Factor K (lineal)", "10"))),
    _Solver("loo_ber", "BER media Loo (modelo declarado)", LP, "loo_average_ber_bpsk", (
        _p("average_ebno_db", "E_b/N_0 media", "10", "dB"),
        _p("direct_mean_power_db", "Potencia directa media", "0", "dB"),
        _p("shadowing_std_db", "Desv. sombreado", "6", "dB"))),
    _Solver("efield", "Campo E pico desde ganancia directriz", ANT,
            "electric_field_amplitude_from_directive_gain", (
        _p("total_power_w", "Potencia total", "16000", "W"),
        _p("directive_gain_db", "Ganancia directriz", "6", "dB"),
        _p("distance_m", "Distancia", "8000", "m"))),
    _Solver("sun_temp", "Tª antena por el Sol (S·A_e/2k)", LP, "sun_noise_temperature_k", (
        _p("solar_flux_density_w_m2_hz", "Flujo solar S", "1E-21", "W/m²/Hz"),
        _p("effective_area_m2", "Área efectiva", "50", "m²"))),
    _Solver("solar_flux", "Flujo solar RJ desde T_b", LP, "solar_flux_density_w_m2_hz", (
        _p("brightness_temperature_k", "T brillo disco", "10000", "K"),
        _p("frequency_ghz", "Frecuencia", "10", "GHz"))),
    _Solver("f107_flux", "Flujo desde índice F10.7", LP, "f107_flux_density_w_m2_hz", (
        _p("f107_sfu", "F10.7", "150", "sfu"),)),
    _Solver("sun_temp_f107", "Tª Sol desde F10.7", LP, "sun_noise_temperature_from_f107", (
        _p("f107_sfu", "F10.7", "150", "sfu"),
        _p("frequency_ghz", "Frecuencia", "2.8", "GHz"),
        _p("effective_area_m2", "Área efectiva", "50", "m²"))),
    _Solver("paris", "Vida de Paris (Y constante)", ADV, "fatigue_paris_life", (
        _p("initial_crack_m", "Grieta inicial", "0.001", "m"),
        _p("critical_crack_m", "Grieta crítica", "0.01", "m"),
        _p("stress_range_mpa", "Δσ", "200", "MPa"),
        _p("paris_coefficient", "Coef. C", "3E-11"),
        _p("paris_exponent", "Exponente m", "3.2"),
        _p("geometry_factor", "Factor Y", "1.12"),
        _p("threshold_delta_k_mpa_sqrt_m", "Umbral ΔKth (vacío = ninguno)", "", "MPa√m", "decimal", True))),
    _Solver("paris_variable", "Vida de Paris con Y(a)", ADV, "fatigue_paris_life_variable_y", (
        _p("initial_crack_m", "Grieta inicial", "0.001", "m"),
        _p("critical_crack_m", "Grieta crítica", "0.02", "m"),
        _p("stress_range_mpa", "Δσ", "200", "MPa"),
        _p("paris_coefficient", "Coef. C", "3E-11"),
        _p("paris_exponent", "Exponente m", "3.2"),
        _p("y_coefficients", "Y(a): coeficientes ascendentes", "(1.1, 3, 50)", "", "mesh"),
        _p("threshold_delta_k_mpa_sqrt_m", "Umbral ΔKth (vacío = ninguno)", "", "MPa√m", "decimal", True))),
    _Solver("walker", "Vida de Walker (R, γ)", ADV, "fatigue_walker_life", (
        _p("initial_crack_m", "Grieta inicial", "0.001", "m"),
        _p("critical_crack_m", "Grieta crítica", "0.02", "m"),
        _p("stress_range_mpa", "Δσ", "200", "MPa"),
        _p("paris_coefficient", "Coef. C", "3E-11"),
        _p("paris_exponent", "Exponente m", "3.2"),
        _p("mean_stress_ratio", "Cociente R", "0.3"),
        _p("walker_exponent", "Exponente de Walker γ", "0.5"),
        _p("geometry_factor", "Factor Y", "1.12"),
        _p("threshold_delta_k_mpa_sqrt_m", "Umbral ΔKth (vacío = ninguno)", "", "MPa√m", "decimal", True))),
    _Solver("critical_crack", "Grieta crítica desde K_c", ADV, "critical_crack_length_m", (
        _p("fracture_toughness_mpa_sqrt_m", "K_c", "50", "MPa√m"),
        _p("max_stress_mpa", "Tensión máxima", "400", "MPa"),
        _p("geometry_factor", "Factor Y", "1.1"))),
    _Solver("y_center", "Y grieta centrada en placa finita", ADV,
            "geometry_factor_center_crack_finite_width", (
        _p("crack_half_length_m", "Semilongitud a", "0.04", "m"),
        _p("plate_width_m", "Ancho W", "0.1", "m"))),
    _Solver("plastic_bar", "Barra elastoplástica 1D (historia)", ADV,
            "elastoplastic_bar_stress_history", (
        _p("youngs_modulus_pa", "Módulo E", "200000000000", "Pa"),
        _p("yield_stress_pa", "Tensión de fluencia inicial", "250000000", "Pa"),
        _p("hardening_modulus_pa", "Endurecimiento H", "2000000000", "Pa"),
        _p("total_strains", "Deformaciones totales (tupla)", "(0, 0.001, 0.002, 0.01, 0, -0.01)", "", "mesh"))),
    _Solver("shell_buckling", "Pandeo clásico de cilindro (axial)", ADV,
            "axial_shell_buckling_stress_pa", (
        _p("youngs_modulus_pa", "Módulo E", "200000000000", "Pa"),
        _p("poisson_ratio", "Poisson ν", "0.3"),
        _p("thickness_m", "Espesor t", "0.002", "m"),
        _p("radius_m", "Radio R", "1", "m"),
        _p("knockdown_factor", "Knockdown (0–1]", "1"))),
    _Solver("weld_torsion", "Grupo soldado: cortante + torsor", ADV, "weld_rectangular_group", (
        _p("width_m", "Ancho b", "0.1", "m"), _p("depth_m", "Profundidad d", "0.08", "m"),
        _p("throat_m", "Garganta g", "0.004", "m"),
        _p("shear_force_n", "Cortante Vy", "10000", "N"),
        _p("in_plane_moment_n_m", "Momento en el plano", "800", "N·m"),
        _p("allowable_shear_pa", "Admisible (vacío = ninguno)", "", "Pa", "decimal", True))),
    _Solver("weld_bending", "Grupo soldado: axil + flexión fuera del plano", ADV,
            "weld_rectangular_group_bending", (
        _p("width_m", "Ancho b", "0.12", "m"), _p("depth_m", "Profundidad d", "0.08", "m"),
        _p("throat_m", "Garganta g", "0.005", "m"),
        _p("axial_tension_n", "Tracción axial", "20000", "N"),
        _p("bending_moment_x_n_m", "Momento Mx", "3000", "N·m"),
        _p("bending_moment_y_n_m", "Momento My", "1500", "N·m"),
        _p("allowable_tensile_pa", "Admisible (vacío = ninguno)", "", "Pa", "decimal", True))),
    _Solver("bolt_tension", "Grupo atornillado a tracción excéntrica", ADV,
            "bolted_joint_tension_group", (
        _p("bolt_offsets_m", "Offsets y (m)", "(-0.05,-0.05,0.05,0.05)", "", "mesh"),
        _p("axial_force_n", "Carga axial", "8000", "N"),
        _p("overturning_moment_n_m", "Momento de vuelco", "400", "N·m"))),
    _Solver("bolt_shear", "Grupo atornillado a cortante + torsor", ADV,
            "bolted_joint_shear_group", (
        _p("bolt_positions_m", "Posiciones (x,y)", "((0.05,0.05),(-0.05,0.05),(-0.05,-0.05),(0.05,-0.05))", "", "mesh"),
        _p("shear_force_x_n", "Cortante Fx", "1000", "N"),
        _p("shear_force_y_n", "Cortante Fy", "0", "N"),
        _p("torque_n_m", "Torsor", "0", "N·m"))),
    _Solver("bolt_prying", "Palanca (placa rígida declarada)", ADV, "bolted_joint_prying", (
        _p("bolt_offsets_m", "Offsets y (m)", "(-0.05,-0.05,0.05,0.05)", "", "mesh"),
        _p("axial_force_n", "Carga axial", "0", "N"),
        _p("overturning_moment_n_m", "Momento de vuelco", "400", "N·m"),
        _p("prying_arm_a_m", "Brazo a tornillo-borde", "0.02", "m"),
        _p("load_arm_b_m", "Brazo b tornillo-carga", "0.05", "m"))),
    _Solver("bolt_prying_flex", "Palanca flexible (viga de brida)", ADV,
            "bolted_joint_prying_flexible", (
        _p("external_load_per_bolt_n", "Carga por tornillo", "10000", "N"),
        _p("bolt_stiffness_n_m", "Rigidez del tornillo kb", "400000000", "N/m"),
        _p("flange_youngs_modulus_pa", "E brida", "200000000000", "Pa"),
        _p("flange_width_m", "Ancho tributario", "0.1", "m"),
        _p("flange_thickness_m", "Espesor de brida", "0.02", "m"),
        _p("load_arm_b_m", "Brazo b (tornillo-carga)", "0.05", "m"),
        _p("prying_arm_a_m", "Brazo a (tornillo-borde)", "0.02", "m"),
        _p("stem_rotational_stiffness_n_m_rad", "Rigidez rotacional raíz kθ", "1000", "N·m/rad"))),
    _Solver("preloaded_joint", "Unión pretensada (Φ)", ADV, "preloaded_bolted_joint", (
        _p("bolt_offsets_m", "Offsets y (m)", "(-0.05,-0.05,0.05,0.05)", "", "mesh"),
        _p("axial_force_n", "Carga axial exterior", "8000", "N"),
        _p("overturning_moment_n_m", "Momento de vuelco", "0", "N·m"),
        _p("stiffness_ratio", "Φ = kb/(kb+km)", "0.25"),
        _p("preload_force_n", "Precarga/tornillo (o par abajo)", "10000", "N", "decimal", True),
        _p("tightening_torque_n_m", "Par de apriete (si no hay precarga)", "", "N·m", "decimal", True),
        _p("nominal_diameter_m", "Diámetro nominal", "", "m", "decimal", True),
        _p("nut_factor_k", "Factor de tuerca K", "0.2"),
        _p("proof_force_n", "Carga de prueba (vacío = ninguna)", "", "N", "decimal", True))),
    _Solver("bolt_preload", "Precarga de tornillo (T = K·d·F)", ADV, "bolt_preload", (
        _p("tightening_torque_n_m", "Par de apriete (o precarga abajo)", "200", "N·m", "decimal", True),
        _p("preload_n", "Precarga (o par arriba)", "", "N", "decimal", True),
        _p("nominal_diameter_m", "Diámetro nominal", "0.02", "m"),
        _p("nut_factor_k", "Factor de tuerca K", "0.2"))),
    _Solver("roc_cstar", "Cohete ideal desde c*", ROCKET,
            "ideal_rocket_from_characteristic_velocity", (
        _p("characteristic_exhaust_velocity_m_s", "c*", "1200", "m/s"),
        _p("mass_flow_kg_s", "Gasto ṁ", "75", "kg/s"),
        _p("thrust_coefficient", "Coef. empuje Cf", "1.5"),
        _p("throat_area_m2", "Garganta At", "0.025", "m²"),
        _p("gravity_m_s2", "g0", "9.8", "m/s²"))),
    _Solver("ramjet_isp", "Isp de ramjet desde eficiencia", ROCKET,
            "ramjet_specific_impulse_from_efficiency", (
        _p("overall_efficiency", "Eficiencia global η", "0.4"),
        _p("heat_of_combustion_j_kg", "Calor de combustión", "120000000", "J/kg"),
        _p("flight_speed_m_s", "Velocidad de vuelo", "1000", "m/s"),
        _p("gravity_m_s2", "g0", "10", "m/s²"))),
    _Solver("propellant_burned", "Propelente quemado (F·t/Ve)", ROCKET, "propellant_mass_burned", (
        _p("thrust_n", "Empuje", "25000000", "N"),
        _p("exhaust_velocity_m_s", "Vel. escape Ve", "2980", "m/s"),
        _p("burn_time_s", "Duración", "150", "s"))),
    _Solver("mass_flow", "Gasto desde empuje e Isp", ROCKET,
            "mass_flow_from_thrust_and_specific_impulse", (
        _p("thrust_n", "Empuje", "135000", "N"),
        _p("specific_impulse_s", "Isp", "183.67", "s"),
        _p("gravity_m_s2", "g0", "9.8", "m/s²"))),
    _Solver("delta_v_burnout", "Δv desde masa al quemado", ROCKET, "delta_v_from_burnout_mass", (
        _p("burnout_mass_kg", "Masa al quemado", "1000", "kg"),
        _p("propellant_consumed_kg", "Propelente consumido", "720", "kg"),
        _p("exhaust_velocity_m_s", "Vel. escape", "3000", "m/s"))),
    _Solver("injector", "Empuje desde inyectores", ROCKET, "injector_thrust", (
        _p("injector_count", "Nº inyectores", "800", "", "int"),
        _p("injector_diameter_m", "Ø inyector", "0.004", "m"),
        _p("discharge_coefficient", "Cd", "0.65"),
        _p("propellant_density_kg_m3", "Densidad", "1000", "kg/m³"),
        _p("pressure_difference_pa", "Δp inyectores", "1000000", "Pa"),
        _p("exhaust_velocity_m_s", "Vel. escape", "1500", "m/s"))),
    _Solver("conical_cf", "Cf tobera cónica (modelo declarado)", ADV,
            "conical_nozzle_thrust_coefficient", (
        _p("expansion_ratio", "Relación de expansión", "10"),
        _p("gamma", "γ", "1.4"), _p("pe_over_pc", "pe/pc", "0.002"))),
    _Solver("sgp4_tle", "SGP4 desde TLE (líneas 1-2)", ADV, "sgp4_propagate_tle_lines", (
        _p("line1", "Línea 1 del TLE", "1 25544U 98067A   24001.50000000  .00016717  00000-0  10270-3 0  9000", "", "text"),
        _p("line2", "Línea 2 del TLE", "2 25544  51.6416 247.4627 0006703  69.9862  25.2906 15.49560530", "", "text"),
        _p("dt_s", "Δt desde época", "3600", "s"),
        _p("whichconst", "Constantes (wgs72/wgs84)", "wgs72", "", "text"))),
    _Solver("edelbaum", "Δv de Edelbaum (circulares)", ADV, "edelbaum_delta_v", (
        _p("r1_m", "Radio inicial r1", "7000000", "m"), _p("r2_m", "Radio final r2", "8000000", "m"),
        _p("delta_inclination_rad", "Δi", "0.5", "rad"),
        _p("mu_m3_s2", "μ", "398600441800000", "m³/s²"))),
    _Solver("low_thrust", "Espiral de bajo empuje (RK4)", ADV, "low_thrust_spiral", (
        _p("r1_m", "Radio inicial", "7000000", "m"), _p("r2_m", "Radio final", "8000000", "m"),
        _p("mu_m3_s2", "μ", "398600441800000", "m³/s²"),
        _p("thrust_n", "Empuje", "5", "N"), _p("mass_kg", "Masa", "1000", "kg"),
        _p("step_s", "Paso RK4", "600", "s"), _p("max_duration_s", "Duración máx", "300000", "s"))),
    _Solver("cw_state", "Clohessy-Wiltshire (estado relativo)", ADV, "clohessy_wiltshire_state", (
        _p("rel_r0_m", "r0 relativo (x,y,z)", "(0,1000,0)", "", "mesh"),
        _p("rel_v0_m_s", "v0 relativo (x,y,z)", "(0,0,0)", "", "mesh"),
        _p("dt_s", "Δt", "600", "s"),
        _p("mean_motion_rad_s", "Movimiento medio n", "0.0011", "rad/s"))),
    _Solver("cw_rendezvous", "Rendezvous CW (dos impulsos)", ADV, "cw_rendezvous", (
        _p("rel_r0_m", "r0 relativo", "(0,1000,0)", "", "mesh"),
        _p("rel_v0_m_s", "v0 relativo", "(0,0,0)", "", "mesh"),
        _p("rel_rf_m", "rf relativo", "(0,10000,0)", "", "mesh"),
        _p("rel_vf_m", "vf pedida", "(0,0,0)", "", "mesh"),
        _p("dt_s", "Δt", "3600", "s"),
        _p("mean_motion_rad_s", "Movimiento medio n", "0.0011", "rad/s"))),
    _Solver("walker_const", "Constelación Walker T/P/S", ADV, "walker_constellation", (
        _p("total_satellites", "Satélites T", "24", "", "int"),
        _p("num_planes", "Planos P", "6", "", "int"),
        _p("altitude_m", "Altitud", "800000", "m"),
        _p("inclination_rad", "Inclinación", "0.9599", "rad"),
        _p("pattern", "Patrón (delta/star)", "delta", "", "text"),
        _p("phasing", "Fase F", "1", "", "int"),
        _p("body_radius_m", "Radio del cuerpo", "6371000", "m"))),
    _Solver("lvdt", "LVDT (Tschauner-Hempel numérico)", ADV, "lvdt_propagate", (
        _p("ref_r0_m", "r0 referencia", "(7000000,0,0)", "", "mesh"),
        _p("ref_v0_m_s", "v0 referencia", "(0,7546,0)", "", "mesh"),
        _p("rel_r0_m", "r0 relativo", "(0,1000,0)", "", "mesh"),
        _p("rel_v0_m_s", "v0 relativo", "(0,0,0)", "", "mesh"),
        _p("dt_s", "Δt", "600", "s"),
        _p("mu_m3_s2", "μ", "398600441800000", "m³/s²"),
        _p("step_s", "Paso RK4", "60", "s"),
        _p("linearized", "Modo lineal", "true", "", "bool"))),    _Solver("mc_orbit", "Monte Carlo orbital (dispersiones)", ADV,
            "monte_carlo_orbital_propagation", (
        _p("nominal_r_m", "r nominal", "(7000000,0,0)", "", "mesh"),
        _p("nominal_v_m_s", "v nominal", "(0,7546,0)", "", "mesh"),
        _p("covariance_6x6", "Covarianza 6x6", "((10000,0,0,0,0,0),(0,10000,0,0,0,0),(0,0,10000,0,0,0),(0,0,0,0.0001,0,0),(0,0,0,0,0.0001,0),(0,0,0,0,0,0.0001))", "", "mesh"),
        _p("mu_m3_s2", "μ", "398600441800000", "m³/s²"),
        _p("dt_s", "Δt", "3600", "s"),
        _p("num_samples", "Muestras", "200", "", "int"),
        _p("seed", "Semilla", "7", "", "int"))),
    _Solver("cr3bp_points", "Puntos de Lagrange colineales (CR3BP)", ADV,
            "cr3bp_collinear_points", (
        _p("mu", "μ canónico (0–0,5)", "0.01215"),)),
    _Solver("cr3bp_prop", "Propagación CR3BP plana", ADV, "cr3bp_propagate", (
        _p("state0", "Estado (x,y,vx,vy)", "(0.5,0.5,0,0.3)", "", "mesh"),
        _p("mu", "μ canónico", "0.01215"),
        _p("duration_tu", "Duración (TU)", "2", "TU"),
        _p("step_tu", "Paso (TU)", "0.005", "TU"))),
    _Solver("cr3bp_halo", "\u00d3rbita halo CR3BP (continuaci\u00f3n Az)",
            "academic_core.domain.circuits.orbital.cr3bp_halo",
            "cr3bp_halo_orbit", (
        _p("mu", "\u03bc can\u00f3nico (0\u20130,5)", "0.0121505856"),
        _p("az_target", "Az objetivo", "0.05", "TU"))),
    _Solver("cr3bp_richardson", "Guess Richardson biomodo (halo)",
            "academic_core.domain.circuits.orbital.cr3bp_halo",
            "cr3bp_richardson_guess", (
        _p("mu", "\u03bc can\u00f3nico (0\u20130,5)", "0.0121505856"),
        _p("az", "Az objetivo", "0.05", "TU"))),
    _Solver("seq_od", "OD secuencial EKF de rangos", ADV,
            "sequential_range_orbit_determination", (
        _p("station_positions_m", "Estaciones ECI (m)", "((6371000,0,0),(0,6371000,0),(-6371000,0,0),(0,-6371000,0),(6371000,0,0),(0,6371000,0),(-6371000,0,0),(0,-6371000,0),(6371000,0,0),(0,6371000,0))", "", "mesh"),
        _p("measurement_times_s", "Tiempos (s desde epoch)", "(0,400,800,1200,1600,2000,2400,2800,3200,3600)", "", "mesh"),
        _p("measured_ranges_m", "Rangos medidos (m)", "(2039682.082,7141074.337,10981737.683,11919978.362,11401330.766,7483338.024,1297277.636,8585029.527,12427531.582,11722475.145)", "", "mesh"),
        _p("measurement_std_m", "σ rango", "5", "m"),
        _p("initial_r_m", "r inicial (epoch)", "(6564617.017,1260952.581,1591504.722)", "", "mesh"),
        _p("initial_v_m_s", "v inicial (epoch)", "(-2250.647624,4519.606329,5702.500192)", "", "mesh"),
        _p("initial_covariance_6x6", "P0 6x6", "((1000000,0,0,0,0,0),(0,1000000,0,0,0,0),(0,0,1000000,0,0,0),(0,0,0,0.25,0,0),(0,0,0,0,0.25,0),(0,0,0,0,0,0.25))", "", "mesh"),
        _p("mu_m3_s2", "μ", "398600441800000", "m³/s²"),
        _p("process_noise_covariance_6x6", "Q por predicción (vacío = 0)", "", "", "mesh", True),
        _p("initial_time_s", "Epoch inicial", "0", "s"))),    _Solver("gnc_loop", "ADCS bucle cerrado (PD + ruedas, float)", SC,
            "attitude_closed_loop_simulation", (
        _p("initial_quaternion_wxyz", "q inicial (w,x,y,z)", "(1,0,0,0)", "", "mesh"),
        _p("initial_angular_velocity_rad_s", "ω inicial", "(0,0,0)", "", "mesh"),
        _p("target_quaternion_wxyz", "q objetivo (w,x,y,z)", "(0.976296007,0.216439614,0,0)", "", "mesh"),
        _p("principal_moments_kg_m2", "Momentos principales", "(10,12,14)", "", "mesh"),
        _p("duration_s", "Duración", "30", "s"), _p("step_s", "Paso", "0.05", "s"),
        _p("kp_n_m_rad", "kp", "0.5", "N·m/rad"), _p("kd_n_m_s_rad", "kd", "3", "N·m·s/rad"),
        _p("wheel_torque_max_n_m", "Par máx. rueda", "0.2", "N·m"),
        _p("wheel_momentum_capacity_nms", "Capacidad de momento", "50", "N·m·s"),
        _p("gyro_bias_rad_s", "Sesgo de gyro", "(0.001,0,0)", "", "mesh"),
        _p("gyro_noise_std_rad_s", "σ de gyro", "0.0005", "rad/s"),
        _p("external_torque_n_m", "Par exterior", "(0,0,0)", "", "mesh"),
        _p("seed", "Semilla de ruido", "7", "", "int"))),
    _Solver("eps_profile", "EPS: perfil SOC por órbita", SC,
            "eps_orbit_power_profile", (
        _p("orbital_period_s", "Periodo", "5400", "s"),
        _p("eclipse_duration_s", "Eclipse", "1800", "s"),
        _p("solar_array_power_w", "Potencia de array", "1000", "W"),
        _p("load_sun_w", "Carga en sol", "400", "W"),
        _p("load_eclipse_w", "Carga en eclipse", "200", "W"),
        _p("battery_capacity_ah", "Capacidad", "20", "Ah"),
        _p("bus_voltage_v", "Tensión de bus", "28", "V"),
        _p("depth_of_discharge_limit", "DoD límite", "0.3"),
        _p("charge_efficiency", "η carga", "0.9"),
        _p("discharge_efficiency", "η descarga", "1"),
        _p("num_orbits", "Órbitas", "5", "", "int"),
        _p("initial_soc", "SOC inicial", "0.8"))),
    _Solver("thermal_transient", "Red térmica nodal (transitorio)", SC,
            "thermal_node_network_transient", (
        _p("node_heat_capacities_j_k", "Capacidades (J/K)", "(100,100)", "", "mesh"),
        _p("links", "Enlaces (i,j,g)", "((0,1,1))", "", "mesh"),
        _p("boundaries", "Fronteras (nodo,g,T)", "((0,2,300))", "", "mesh"),
        _p("external_power_w", "Potencia externa (W)", "(0,100)", "", "mesh"),
        _p("temperatures0_k", "T iniciales (K)", "(300,350)", "", "mesh"),
        _p("duration_s", "Duración", "5000", "s"), _p("step_s", "Paso", "10", "s"))),
    _Solver("thermal_steady", "Red térmica nodal (estacionario)", SC,
            "thermal_node_network_steady_state", (
        _p("num_nodes", "Nodos", "2", "", "int"),
        _p("links", "Enlaces (i,j,g)", "((0,1,1))", "", "mesh"),
        _p("boundaries", "Fronteras (nodo,g,T)", "((0,2,300))", "", "mesh"),
        _p("external_power_w", "Potencia externa (W)", "(0,100)", "", "mesh"))),
    _Solver("fem_modal", "Modos FEM de viga (frecuencias)", SC,
            "fem_beam_modal_frequencies", (
        _p("elements", "Elementos (E,I,ρA,L)", "((200000000000,0.000008,5,0.5),(200000000000,0.000008,5,0.5),(200000000000,0.000008,5,0.5),(200000000000,0.000008,5,0.5))", "", "mesh"),
        _p("supports", "Apoyos (fix_v,fix_θ)", "((True,True),(False,False),(False,False),(False,False),(False,False))", "", "mesh"),
        _p("num_modes", "Nº de modos (vacío = todos)", "", "", "int", True))),
    _Solver("rel_series", "Fiabilidad serie/paralelo", SC, "mission_reliability", (
        _p("failure_rates_per_hour", "Tasas λ (1/h)", "(0.001,0.002,0.0005)", "", "mesh"),
        _p("duration_h", "Duración", "1000", "h"),
        _p("mode", "Modo (series/parallel)", "series", "", "text"))),
    _Solver("fault_cuts", "Árbol de fallos: cortes mínimos", SC,
            "fault_tree_minimal_cut_sets", (
        _p("tree", "Árbol (AND/OR + hojas)", "(('AND','A',('OR','B','C')))", "", "mesh"),)),
    _Solver("fault_prob", "Árbol de fallos: P(tope)", SC,
            "fault_tree_top_probability", (
        _p("tree", "Árbol (AND/OR + hojas)", "(('AND','A',('OR','B','C')))", "", "mesh"),
        _p("event_probabilities", "Probabilidades (evento,p)", "(('A',0.1),('B',0.2),('C',0.3))", "", "mesh"))),
    _Solver("radiation_dose", "Dosis por espectro (datos)", SC, "radiation_dose_gy", (
        _p("bin_fluences_cm2", "Fluencias (cm^-2)", "(1000000000,2000000000)", "", "mesh"),
        _p("dose_factors_gy_cm2", "Factores (Gy·cm2)", "(1E-9,2E-9)", "", "mesh"),
        _p("shielding_attenuation", "Atenuación blindaje", "0.5"))),
    _Solver("solar_wind", "Presión de viento solar", SC, "solar_wind_pressure_pa", (
        _p("density_cm3", "Densidad", "5", "cm^-3"),
        _p("speed_m_s", "Velocidad", "400000", "m/s"))),
    _Solver("hinge", "Bisagra de despliegue (latch)", SC,
            "hinge_deployment_simulation", (
        _p("moment_of_inertia_kg_m2", "Inercia", "2", "kg·m²"),
        _p("spring_torque_n_m", "Par de muelle", "0.5", "N·m"),
        _p("damping_n_m_s_rad", "Amortiguamiento", "0.8", "N·m·s/rad"),
        _p("target_angle_rad", "Ángulo destino", "1.57", "rad"),
        _p("duration_s", "Duración", "30", "s"), _p("step_s", "Paso", "0.02", "s"),
        _p("initial_angle_rad", "Ángulo inicial", "0", "rad"),
        _p("initial_rate_rad_s", "Velocidad inicial", "0", "rad/s"))),
    _Solver("mission_rollup_ui", "Workbench: rollup de misión", SYS,
            "mission_rollup_from_budgets", (
        _p("mission_id", "ID de misión", "demo-leo", "", "text"),
        _p("central_body", "Cuerpo central", "Earth", "", "text"),
        _p("frame", "Marco", "ECI", "", "text"),
        _p("epoch_jd", "Epoch JD", "2460000.5"),
        _p("subsystem_names", "Subsistemas", "('bus','payload')", "", "mesh"),
        _p("dry_mass_kg", "Masas secas", "(100,50)", "", "mesh"),
        _p("wet_mass_kg", "Masas húmedas", "(150,80)", "", "mesh"),
        _p("power_demand_w", "Potencias", "(800,200)", "", "mesh"),
        _p("delta_v_capability_m_s", "Δv capacidad", "(3000,0)", "", "mesh"),
        _p("delta_v_required_m_s", "Δv requerida", "(2500,0)", "", "mesh"),
        _p("mass_capacity_kg", "Capacidad de masa", "1000", "kg"),
        _p("power_capacity_w", "Capacidad de potencia", "2000", "W"),
        _p("link_margin_db", "Margen de enlace", "3", "dB"))),
    _Solver("mission_fleet_ui", "Workbench: flota multi-misión (dicts)", SYS,
            "mission_fleet_rollup_from_dicts", (
        _p("models", "Modelos (lista de dicts mission_model_to_dict)", "[{'mission_id': 'fleet-a', 'name': 'Flota A', 'central_body': 'Earth', 'frame': 'ECI', 'epoch_jd': '2460000.5', 'mass_capacity_kg': '500', 'power_capacity_w': '2000', 'link_margin_db': '3', 'requirements': [], 'provenance': [], 'subsystems': [{'name': 'bus', 'dry_mass_kg': '100', 'wet_mass_kg': '150', 'power_demand_w': '800', 'delta_v_capability_m_s': '3000', 'delta_v_required_m_s': '2500', 'data_volume_mbit': '500', 'thermal_rejection_w': '600'}]}]", "", "mesh"),)),
    _Solver("mission_report_ui", "Workbench: informe de misión", SYS,
            "mission_report_from_budgets", (
        _p("mission_id", "ID de misión", "demo-leo", "", "text"),
        _p("central_body", "Cuerpo central", "Earth", "", "text"),
        _p("frame", "Marco", "ECI", "", "text"),
        _p("epoch_jd", "Epoch JD", "2460000.5"),
        _p("subsystem_names", "Subsistemas", "('bus','payload')", "", "mesh"),
        _p("dry_mass_kg", "Masas secas", "(100,50)", "", "mesh"),
        _p("wet_mass_kg", "Masas húmedas", "(150,80)", "", "mesh"),
        _p("power_demand_w", "Potencias", "(800,200)", "", "mesh"),
        _p("delta_v_capability_m_s", "Δv capacidad", "(3000,0)", "", "mesh"),
        _p("delta_v_required_m_s", "Δv requerida", "(2500,0)", "", "mesh"),
        _p("mass_capacity_kg", "Capacidad de masa", "1000", "kg"),
        _p("power_capacity_w", "Capacidad de potencia", "2000", "W"),
        _p("link_margin_db", "Margen de enlace", "3", "dB"))),    _Solver("mission_full_report", "Workbench: informe completo", SYS,
            "mission_full_report_from_budgets", (
        _p("mission_id", "ID de misión", "demo-leo", "", "text"),
        _p("central_body", "Cuerpo central", "Earth", "", "text"),
        _p("frame", "Marco", "ECI", "", "text"),
        _p("epoch_jd", "Epoch JD", "2460000.5"),
        _p("subsystem_names", "Subsistemas", "('bus','payload')", "", "mesh"),
        _p("dry_mass_kg", "Masas secas", "(100,50)", "", "mesh"),
        _p("wet_mass_kg", "Masas húmedas", "(150,80)", "", "mesh"),
        _p("power_demand_w", "Potencias", "(800,200)", "", "mesh"),
        _p("delta_v_capability_m_s", "Δv capacidad", "(3000,0)", "", "mesh"),
        _p("delta_v_required_m_s", "Δv requerida", "(2500,0)", "", "mesh"),
        _p("mass_capacity_kg", "Capacidad de masa", "1000", "kg"),
        _p("power_capacity_w", "Capacidad de potencia", "2000", "W"),
        _p("link_margin_db", "Margen de enlace", "3", "dB"))),
    _Solver("fine_rollup", "Workbench: rollup con presupuestos finos", SYS,
            "mission_rollup_from_fine_budgets", (
        _p("mission_id", "ID de misión", "demo-leo", "", "text"),
        _p("central_body", "Cuerpo central", "Earth", "", "text"),
        _p("frame", "Marco", "ECI", "", "text"),
        _p("epoch_jd", "Epoch JD", "2460000.5"),
        _p("subsystem_names", "Subsistemas", "('bus','payload')", "", "mesh"),
        _p("dry_mass_kg", "Masas secas", "(100,50)", "", "mesh"),
        _p("wet_mass_kg", "Masas húmedas", "(150,80)", "", "mesh"),
        _p("delta_v_required_m_s", "Δv requerida", "(2500,0)", "", "mesh"),
        _p("eps_inputs", "EPS por subsistema", "((5400,2200,1200,800,600,50,28,0.5,0.95,0.95,3,0.8),None)", "", "mesh"),
        _p("thermal_inputs", "Térmica por subsistema", "((2,((0,1,2),),((0,2,300),),(0,500)),None)", "", "mesh"),
        _p("propulsion_inputs", "Propulsión por subsistema", "(None,(200,80,3000))", "", "mesh"),
        _p("mass_capacity_kg", "Capacidad de masa", "1000", "kg"),
        _p("power_capacity_w", "Capacidad de potencia", "2000", "W"),
        _p("link_margin_db", "Margen de enlace", "3", "dB"))),
    _Solver("attitude_decimal", "Actitud Decimal (sólido rígido)", SC,
            "attitude_propagate_decimal", (
        _p("initial_quaternion_wxyz", "q inicial (w,x,y,z)", "(1,0,0,0)", "", "mesh"),
        _p("initial_angular_velocity_rad_s", "ω inicial", "(0.3,0.2,0.1)", "rad/s", "mesh"),
        _p("principal_moments_kg_m2", "Momentos principales", "(10,12,20)", "kg·m²", "mesh"),
        _p("torque_n_m", "Par (ejes cuerpo)", "(0,0,0)", "N·m", "mesh"),
        _p("duration_s", "Duración", "20", "s"),
        _p("step_s", "Paso", "0.1", "s"))),
    _Solver("attitude_pd_decimal", "ADCS PD Decimal (lazo cerrado)", SC,
            "attitude_closed_loop_decimal", (
        _p("initial_quaternion_wxyz", "q inicial (w,x,y,z)", "(1,0,0,0)", "", "mesh"),
        _p("initial_angular_velocity_rad_s", "ω inicial", "(0,0,0)", "rad/s", "mesh"),
        _p("target_quaternion_wxyz", "q objetivo (w,x,y,z)", "(0.996194698,0.087155743,0,0)", "", "mesh"),
        _p("principal_moments_kg_m2", "Momentos principales", "(10,12,14)", "kg·m²", "mesh"),
        _p("duration_s", "Duración", "60", "s"),
        _p("step_s", "Paso", "0.5", "s"),
        _p("kp_n_m_rad", "kp", "2", "N·m/rad"),
        _p("kd_n_m_s_rad", "kd", "3", "N·m·s/rad"),
        _p("wheel_torque_max_n_m", "Par máx. rueda", "0.5", "N·m"),
        _p("wheel_momentum_capacity_nms", "Cap. momento rueda", "20", "N·m·s"),
        _p("gyro_bias_rad_s", "Sesgo gyro", "(0,0,0)", "rad/s", "mesh"),
        _p("gyro_noise_std_rad_s", "σ gyro", "0"),
        _p("external_torque_n_m", "Par exterior", "(0,0,0)", "N·m", "mesh"),
        _p("seed", "Semilla", "7", "", "int"))),
    _Solver("attitude_mekf_decimal", "ADCS MEKF Decimal", SC,
            "attitude_ekf_decimal", (
        _p("initial_quaternion_wxyz", "q inicial (w,x,y,z)", "(1,0,0,0)", "", "mesh"),
        _p("initial_angular_velocity_rad_s", "ω inicial", "(0,0,0)", "", "mesh"),
        _p("target_quaternion_wxyz", "q objetivo (w,x,y,z)", "(0.976296007,0.216439614,0,0)", "", "mesh"),
        _p("principal_moments_kg_m2", "Momentos principales", "(10,12,14)", "", "mesh"),
        _p("duration_s", "Duración", "60", "s"), _p("step_s", "Paso", "0.5", "s"),
        _p("kp_n_m_rad", "kp", "0.5", "N·m/rad"), _p("kd_n_m_s_rad", "kd", "3", "N·m·s/rad"),
        _p("wheel_torque_max_n_m", "Par máx. rueda", "0.2", "N·m"),
        _p("wheel_momentum_capacity_nms", "Cap. momento rueda", "50", "N·m·s"),
        _p("gyro_bias_true_rad_s", "Sesgo verdadero de gyro", "(0.01,-0.005,0.008)", "", "mesh"),
        _p("gyro_noise_std_rad_s", "σ de gyro", "0.001", "rad/s"),
        _p("attitude_meas_std_rad", "σ de medida de actitud", "0.001", "rad"),
        _p("attitude_meas_interval_s", "Intervalo de medida", "1", "s"),
        _p("bias_random_walk_std", "σ random walk de sesgo", "0"),
        _p("initial_bias_est_rad_s", "Sesgo estimado inicial", "(0,0,0)", "", "mesh"),
        _p("initial_estimation_error_rad", "Error inicial de estimación", "0.05", "rad"),
        _p("initial_cov_theta_rad2", "Pθ inicial", "0.0025", "rad²"),
        _p("initial_cov_bias_rad2_s", "Pbias inicial", "0.000025", "(rad/s)²"),
        _p("external_torque_n_m", "Par exterior", "(0,0,0)", "", "mesh"),
        _p("seed", "Semilla", "7", "", "int"))),
    _Solver("gnc_ekf", "ADCS con EKF de actitud (MEKF)", SC,
            "attitude_ekf_closed_loop_simulation", (
        _p("initial_quaternion_wxyz", "q inicial (w,x,y,z)", "(1,0,0,0)", "", "mesh"),
        _p("initial_angular_velocity_rad_s", "ω inicial", "(0,0,0)", "", "mesh"),
        _p("target_quaternion_wxyz", "q objetivo (w,x,y,z)", "(0.976296007,0.216439614,0,0)", "", "mesh"),
        _p("principal_moments_kg_m2", "Momentos principales", "(10,12,14)", "", "mesh"),
        _p("duration_s", "Duración", "60", "s"), _p("step_s", "Paso", "0.05", "s"),
        _p("kp_n_m_rad", "kp", "0.5", "N·m/rad"), _p("kd_n_m_s_rad", "kd", "3", "N·m·s/rad"),
        _p("wheel_torque_max_n_m", "Par máx. rueda", "0.2", "N·m"),
        _p("wheel_momentum_capacity_nms", "Capacidad de momento", "50", "N·m·s"),
        _p("gyro_bias_true_rad_s", "Sesgo verdadero de gyro", "(0.01,-0.005,0.008)", "", "mesh"),
        _p("gyro_noise_std_rad_s", "σ de gyro", "0.001", "rad/s"),
        _p("attitude_meas_std_rad", "σ de medida de actitud", "0.001", "rad"),
        _p("attitude_meas_interval_s", "Intervalo de medida (vacío = sin medidas)", "1", "s", "decimal", True),
        _p("bias_random_walk_std", "σ random walk de sesgo", "0"),
        _p("initial_bias_est_rad_s", "Sesgo estimado inicial", "(0,0,0)", "", "mesh"),
        _p("initial_estimation_error_rad", "Error inicial de estimación", "0.05", "rad"),
        _p("initial_cov_theta_rad2", "Pθ inicial", "0.0025", "rad²"),
        _p("initial_cov_bias_rad2_s", "Pbias inicial", "0.000025", "(rad/s)²"),
        _p("external_torque_n_m", "Par exterior", "(0,0,0)", "", "mesh"),
        _p("seed", "Semilla", "7", "", "int"))),
    _Solver("eps_dist", "EPS: red de distribución", SC,
            "eps_distribution_network", (
        _p("bus_voltage_v", "Bus principal", "28", "V"),
        _p("loads", "Cargas (nombre,V,P,η)", "(('heater',24,240,0.9),('payload',12,120,0.85))", "", "mesh"),
        _p("harness_resistance_ohm", "Resistencia del arnés", "0.1", "Ω"),
        _p("source_capacity_w", "Capacidad de fuente (vacío = ninguna)", "500", "W", "decimal", True))),
    _Solver("fmea", "FMEA tabular (RPN)", SC, "fmea_table", (
        _p("failure_modes", "Modos (ítem,función,modo,efecto,S,O,D)", "(('reaction wheel','attitude control','bearing wear','loss of pointing',8,3,4),('battery','power storage','cell short','bus undervoltage',9,2,3),('downlink radio','telemetry','PA failure','loss of telemetry',7,4,5))", "", "mesh"),)),
    _Solver("fmea_crit", "FMEA: críticos por umbral", SC, "fmea_critical_items", (
        _p("failure_modes", "Modos (ítem,función,modo,efecto,S,O,D)", "(('reaction wheel','attitude control','bearing wear','loss of pointing',8,3,4),('battery','power storage','cell short','bus undervoltage',9,2,3),('downlink radio','telemetry','PA failure','loss of telemetry',7,4,5))", "", "mesh"),
        _p("rpn_threshold", "Umbral RPN", "100", "", "int"))),
    _Solver("trapped_dose", "Dosis atrapada (tabla suministrada)", SC,
            "trapped_dose_from_spectrum_table", (
        _p("table_energies_mev", "Energías tabla (MeV)", "(1,10,100)", "", "mesh"),
        _p("table_fluences_cm2", "Fluencias tabla (cm^-2)", "(10000000000,100000000,1000000)", "", "mesh"),
        _p("target_energies_mev", "Energías destino (MeV)", "(3.1622776601683795,31.622776601683793)", "", "mesh"),
        _p("dose_factors_gy_cm2", "Factores de dosis (Gy·cm2)", "(1E-9,2E-9)", "", "mesh"),
        _p("shielding_attenuation", "Atenuación blindaje", "0.5"))),
    _Solver("regen_budget", "Transpondedor regenerativo E2E", LP,
            "regenerative_transponder_budget", (
        _p("symbol_rate_msps", "Tasa de símbolos", "30", "Msps"),
        _p("rolloff", "Rolloff", "0.2"),
        _p("uplink_esno_db", "Es/N0 subida", "10", "dB"),
        _p("link_margin_db", "Margen de enlace", "1", "dB"),
        _p("downlink_sat_eirp_dbw", "EIRP satélite bajada", "40", "dBW"),
        _p("downlink_distance_km", "Distancia bajada", "38000", "km"),
        _p("downlink_frequency_ghz", "Frecuencia bajada", "12", "GHz"),
        _p("earth_g_over_t_dbk", "G/T terrena", "25", "dB/K"))),
    _Solver("contact_sched", "Planificador de contactos", SC, "contact_schedule", (
        _p("windows", "Ventanas (id,estación,sat,t0,t1,rate)", "(('W1','STA','SAT1',0,100,1000),('W3','STA','SAT1',120,200,500),('W2','STB','SAT1',150,250,2000))", "", "mesh"),
        _p("tasks", "Tareas (id,sat,bits,listo)", "(('T1','SAT1',150000,0),('T2','SAT1',50000,0))", "", "mesh"))),
    _Solver("contact_opt", "Contactos: óptimo exacto (≤8)", SC,
            "contact_schedule_optimal", (
        _p("windows", "Ventanas (id,estación,sat,t0,t1,rate)", "(('W1','STA','SAT',0,10,1),('W2','STA','SAT',10,20,1))", "", "mesh"),
        _p("tasks", "Tareas (id,sat,bits,listo)", "(('BIG','SAT',15,0),('S1','SAT',10,0),('S2','SAT',10,0))", "", "mesh"))),
    _Solver("contact_deadline_opt", "Contactos: óptimo con deadlines", SC,
            "contact_schedule_deadlines_optimal", (
        _p("windows", "Ventanas (id,estación,sat,t0,t1,rate)", "(('W1','STA','SAT',0,10,1),('W2','STA','SAT',10,20,1),('W3','STA','SAT',20,30,1))", "", "mesh"),
        _p("tasks", "Tareas (id,sat,bits,listo,deadline)", "(('BIG','SAT',15,0,30),('S1','SAT',10,0,10),('S2','SAT',10,0,20))", "", "mesh"))),
    _Solver("dtn_preemptive", "DTN preemptivo por prioridad", SC,
            "dtn_preemptive_schedule", (
        _p("contacts", "Contactos (id,A,B,t0,t1,rate)", "(('C1','A','B',0,100,1),)", "", "mesh"),
        _p("bundles", "Bundles (id,src,dst,bits,listo,ttl,prio)", "(('LOW','A','B',50,0,None,1),('HIGH','A','B',10,10,None,10))", "", "mesh"))),
    _Solver("dtn_guaranteed", "DTN: tasas garantizadas GPS", SC,
            "dtn_guaranteed_rate_schedule", (
        _p("contacts", "Ventanas (id,t0,t1,rate)", "(('C1',0,100,100),)", "", "mesh"),
        _p("bundles", "Bundles (id,clase,bits,listo)", "(('G1','gold',100,0),('BE1','best',1000,0))", "", "mesh"),
        _p("guaranteed_rates", "Tasas garantizadas (clase,bps)", "(('gold',10),('best',90))", "", "mesh"))),
    _Solver("dtn_route", "DTN store-and-forward", SC, "dtn_route_bundles", (
        _p("contacts", "Contactos (id,A,B,t0,t1,rate)", "(('c1','A','B',0,100,1000),('c2','B','C',50,200,1000),('c3','A','C',0,10,1000))", "", "mesh"),
        _p("bundles", "Bundles (id,src,dst,bits,listo,ttl)", "(('B1','A','C',50000,0,1000),('B2','A','C',10000,0,1000))", "", "mesh"),
        _p("max_hops", "Saltos máximos", "8", "", "int"))),
    _Solver("dtn_priority", "DTN con prioridad (QoS)", SC,
            "dtn_route_bundles_prioritized", (
        _p("contacts", "Contactos (id,A,B,t0,t1,rate)", "(('c1','A','B',0,10,1),)", "", "mesh"),
        _p("bundles", "Bundles (id,src,dst,bits,listo,ttl,prio)", "(('LOW','A','B',6,0,None,1),('HIGH','A','B',6,0,None,10))", "", "mesh"),
        _p("max_hops", "Saltos máximos", "8", "", "int"))),
    _Solver("pat_dynamics", "PAT: dinámica del lazo fino", SC,
            "optical_pat_tracking_dynamics", (
        _p("beamwidth_3db_rad", "Anchura 3dB del haz", "0.002", "rad"),
        _p("disturbance_components", "Componentes (freq,amp,fase)", "((2,0.001,0),)", "", "mesh"),
        _p("loop_bandwidth_hz", "Ancho de banda del lazo", "5", "Hz"),
        _p("sensor_bias_rad", "Sesgo del sensor", "0.0001", "rad"),
        _p("sensor_noise_std_rad_s", "σ ruido sensor", "0.001", "rad"),
        _p("seed", "Semilla", "7", "", "int"),
        _p("duration_s", "Duración", "20", "s"),
        _p("step_s", "Paso", "0.005", "s"))),
    _Solver("pat_fading", "PAT: fading atmosférico (Rytov)", SC,
            "optical_atmospheric_fading", (
        _p("wavelength_m", "Longitud de onda", "0.00000155", "m"),
        _p("path_length_m", "Camino atmosférico", "1000", "m"),
        _p("cn2_m_m23", "Cn²", "1E-14", "m^-2/3"),
        _p("optical_depth", "Profundidad óptica τ", "0.5"),
        _p("aperture_diameter_m", "Diámetro apertura RX", "0.4", "m"),
        _p("availability", "Disponibilidad", "0.999", "", "decimal", True))),
    _Solver("optical_pat", "PAT óptico (pérdida + adquisición)", SC,
            "optical_pat_budget", (
        _p("beamwidth_3db_rad", "Anchura 3dB del haz", "0.002", "rad"),
        _p("pointing_bias_rad", "Sesgo de apuntamiento", "0.0005", "rad"),
        _p("pointing_jitter_rss_rad", "Jitter RSS", "0.0005", "rad"),
        _p("uncertainty_cone_radius_rad", "Radio cono incertidumbre", "0.01", "rad"),
        _p("dwell_time_s", "Dwell por posición", "0.1", "s"),
        _p("overlap_factor", "Factor de solape", "1"))),
    _Solver("pat_fine", "PAT fino (lazo de seguimiento)", SC,
            "optical_pat_fine_tracking", (
        _p("beamwidth_3db_rad", "Anchura 3dB del haz", "0.002", "rad"),
        _p("pointing_bias_rad", "Sesgo de apuntamiento", "0.0005", "rad"),
        _p("pointing_jitter_rss_rad", "Jitter RSS", "0.0005", "rad"),
        _p("uncertainty_cone_radius_rad", "Radio cono incertidumbre", "0.01", "rad"),
        _p("dwell_time_s", "Dwell por posición", "0.1", "s"),
        _p("overlap_factor", "Factor de solape", "1"),
        _p("loop_gain", "Ganancia de lazo K", "9"),
        _p("sensor_noise_rss_rad", "Ruido RSS sensor", "0.0002", "rad"),
        _p("sensor_bias_rad", "Sesgo sensor", "0.0001", "rad"))),
    _Solver("gnss_ins", "Fusión GNSS/INS 1D (Kalman)", SC, "gnss_ins_fusion", (
        _p("x0_m", "Posición inicial", "0", "m"), _p("v0_m_s", "Velocidad inicial", "0", "m/s"),
        _p("true_accel_m_s2", "Aceleración verdadera", "0.5", "m/s²"),
        _p("bias_true_m_s2", "Sesgo verdadero", "0.05", "m/s²"),
        _p("accel_noise_std_m_s2", "σ acelerómetro", "0.02", "m/s²"),
        _p("gnss_std_m", "σ GNSS", "0.5", "m"),
        _p("gnss_every_steps", "Fix cada N pasos", "10", "", "int"),
        _p("steps", "Pasos totales", "600", "", "int"),
        _p("dt_s", "Paso", "0.1", "s"), _p("seed", "Semilla", "7", "", "int"))),
    _Solver("gnss_ins_3d", "Fusión GNSS/INS 3D (por ejes)", SC,
            "gnss_ins_fusion_3d", (
        _p("x0_m", "Posición inicial", "(0,0,0)", "m", "mesh"),
        _p("v0_m_s", "Velocidad inicial", "(10,0,5)", "m/s", "mesh"),
        _p("true_accel_m_s2", "Acel. verdadera", "(0.5,-0.2,0.1)", "m/s²", "mesh"),
        _p("bias_true_m_s2", "Sesgo verdadero", "(0.05,-0.03,0.02)", "m/s²", "mesh"),
        _p("accel_noise_std_m_s2", "σ acelerómetro", "0.02", "m/s²"),
        _p("gnss_std_m", "σ GNSS", "0.5", "m"),
        _p("gnss_every_steps", "Fix cada N pasos", "10", "", "int"),
        _p("steps", "Pasos totales", "600", "", "int"),
        _p("dt_s", "Paso", "0.1", "s"),
        _p("seed", "Semilla", "7", "", "int"))),
    _Solver("ci_budget", "Presupuesto C/I agregado", LP,
            "carrier_interference_budget", (
        _p("wanted_eirp_dbw", "PIRE deseada", "40", "dBW"),
        _p("wanted_path_loss_db", "Pérdida deseada", "200", "dB"),
        _p("rx_gain_on_axis_dbi", "Ganancia RX eje", "40", "dBi"),
        _p("d_over_lambda", "D/λ", "50"),
        _p("clear_cn0_dbhz", "C/N0 cielo claro", "80", "dBHz"),
        _p("bandwidth_hz", "Ancho de banda", "1000000", "Hz"),
        _p("interferers", "Interferentes (PIRE,pérdida,φ)", "((40,200,3),(40,200,3))", "", "mesh"),
        _p("rain_attenuation_db", "Lluvia (dato)", "0", "dB"),
        _p("required_cn0_dbhz", "C/N0 requerida", "70", "dBHz"))),
    _Solver("ins_strapdown", "INS strapdown (tasas constantes)", SC,
            "strapdown_ins_propagate", (
        _p("initial_position_m", "Posición inicial", "(0,0,0)", "m", "mesh"),
        _p("initial_velocity_m_s", "Velocidad inicial", "(0,0,0)", "m/s", "mesh"),
        _p("initial_quaternion_wxyz", "q inicial (w,x,y,z)", "(1,0,0,0)", "", "mesh"),
        _p("gyro_rate_body_rad_s", "Giro cuerpo", "(0,0,0.5)", "rad/s", "mesh"),
        _p("accel_body_m_s2", "Acel. cuerpo", "(2,0,0)", "m/s²", "mesh"),
        _p("duration_s", "Duración", "10", "s"),
        _p("step_s", "Paso", "0.01", "s"),
        _p("mu_m3_s2", "μ (0 = sin gravedad)", "0", "m³/s²"))),
    _Solver("ins_strapdown_gnss", "Strapdown+GNSS (EKF 9D)", SC,
            "strapdown_gnss_ekf", (
        _p("initial_position_m", "Posición inicial", "(0,0,0)", "m", "mesh"),
        _p("initial_velocity_m_s", "Velocidad inicial", "(0,0,0)", "m/s", "mesh"),
        _p("initial_quaternion_wxyz", "q inicial (w,x,y,z)", "(1,0,0,0)", "", "mesh"),
        _p("gyro_true_rad_s", "Giro verdadero", "(0,0,0.5)", "rad/s", "mesh"),
        _p("accel_true_body_m_s2", "Acel. verdadera cuerpo", "(2,0,0)", "m/s²", "mesh"),
        _p("bias_accel_true_m_s2", "Sesgo accel verdadero", "(0.05,-0.03,0.02)", "m/s²", "mesh"),
        _p("gyro_noise_std_rad_s", "σ gyro", "0.001", "rad/s"),
        _p("accel_noise_std_m_s2", "σ acelerómetro", "0.02", "m/s²"),
        _p("gnss_std_m", "σ GNSS", "0.5", "m"),
        _p("gnss_every_steps", "Fix cada N pasos", "10", "", "int"),
        _p("duration_s", "Duración", "60", "s"),
        _p("step_s", "Paso", "0.1", "s"),
        _p("mu_m3_s2", "μ (0 = sin gravedad)", "0", "m³/s²"),
        _p("seed", "Semilla", "7", "", "int"))),
    _Solver("ins_strapdown_attitude", "Strapdown+GNSS con actitud (EKF 15D)", SC,
            "strapdown_gnss_ekf_attitude", (
        _p("initial_position_m", "Posición inicial", "(0,0,0)", "m", "mesh"),
        _p("initial_velocity_m_s", "Velocidad inicial", "(0,0,0)", "m/s", "mesh"),
        _p("initial_quaternion_wxyz", "q inicial (w,x,y,z)", "(1,0,0,0)", "", "mesh"),
        _p("gyro_true_rad_s", "Giro verdadero", "(0,0,0.5)", "rad/s", "mesh"),
        _p("accel_true_body_m_s2", "Acel. verdadera cuerpo", "(2,0,0)", "m/s²", "mesh"),
        _p("bias_gyro_true_rad_s", "Sesgo gyro verdadero", "(0.001,-0.002,0.0005)", "rad/s", "mesh"),
        _p("bias_accel_true_m_s2", "Sesgo accel verdadero", "(0.05,-0.03,0.02)", "m/s²", "mesh"),
        _p("gyro_noise_std_rad_s", "σ gyro", "0.001", "rad/s"),
        _p("accel_noise_std_m_s2", "σ acelerómetro", "0.02", "m/s²"),
        _p("gnss_std_m", "σ GNSS", "0.5", "m"),
        _p("gnss_every_steps", "Fix cada N pasos", "10", "", "int"),
        _p("duration_s", "Duración", "60", "s"),
        _p("step_s", "Paso", "0.1", "s"),
        _p("mu_m3_s2", "μ (0 = sin gravedad)", "0", "m³/s²"),
        _p("seed", "Semilla", "7", "", "int"))),
    _Solver("ins_observability", "Observabilidad strapdown (covarianza)", SC,
            "strapdown_observability", (
        _p("initial_position_m", "Posición inicial", "(0,0,0)", "m", "mesh"),
        _p("initial_velocity_m_s", "Velocidad inicial", "(0,0,0)", "m/s", "mesh"),
        _p("initial_quaternion_wxyz", "q inicial (w,x,y,z)", "(1,0,0,0)", "", "mesh"),
        _p("gyro_true_rad_s", "Giro verdadero", "(0,0,0.5)", "rad/s", "mesh"),
        _p("accel_true_body_m_s2", "Acel. verdadera cuerpo", "(2,0,0)", "m/s²", "mesh"),
        _p("bias_gyro_true_rad_s", "Sesgo gyro verdadero", "(0.001,-0.002,0.0005)", "rad/s", "mesh"),
        _p("bias_accel_true_m_s2", "Sesgo accel verdadero", "(0.05,-0.03,0.02)", "m/s²", "mesh"),
        _p("gyro_noise_std_rad_s", "σ gyro", "0.001", "rad/s"),
        _p("accel_noise_std_m_s2", "σ acelerómetro", "0.02", "m/s²"),
        _p("gnss_std_m", "σ GNSS", "0.5", "m"),
        _p("gnss_every_steps", "Fix cada N pasos", "10", "", "int"),
        _p("duration_s", "Duración", "60", "s"),
        _p("step_s", "Paso", "0.1", "s"),
        _p("mu_m3_s2", "μ (0 = sin gravedad)", "0", "m³/s²"))),
    _Solver("acm_profile_select", "ACM con perfil versionado", LP,
            "acm_select_with_profile", (
        _p("available_esno_db", "Es/N0 disponible", "10", "dB"),
        _p("profile_name", "Perfil ACM", "dvb-s2x-tr102376-2-v1.2.1", "", "text"),
        _p("previous_modcod_name", "MODCOD previo (vacío = ninguno)", "", "", "text", True))),
    _Solver("avoidance", "Evitación de colisión (Δv óptimo)", ADV,
            "collision_avoidance_maneuver", (
        _p("state_primary", "Estado primario (r,v)", "((6867253.025,226885.181,0),(-251.504,7612.407,0))", "", "mesh"),
        _p("covariance_primary_6x6", "Covarianza primario 6x6", "((10000,0,0,0,0,0),(0,10000,0,0,0,0),(0,0,10000,0,0,0),(0,0,0,0.0001,0,0),(0,0,0,0,0.0001,0),(0,0,0,0,0,0.0001))", "", "mesh"),
        _p("state_secondary", "Estado secundario (r,v)", "((6865590.340,229182.117,-1113.451),(-248.166,7609.448,1.574))", "", "mesh"),
        _p("covariance_secondary_6x6", "Covarianza secundario 6x6", "((10000,0,0,0,0,0),(0,10000,0,0,0,0),(0,0,10000,0,0,0),(0,0,0,0.0001,0,0),(0,0,0,0,0.0001,0),(0,0,0,0,0,0.0001))", "", "mesh"),
        _p("dt_s", "Δt al encuentro", "600", "s"),
        _p("mu_m3_s2", "μ", "398600441800000", "m³/s²"),
        _p("hard_body_radius_m", "Radio duro", "10", "m"),
        _p("target_probability", "Pc objetivo", "1.668E-5"),
        _p("burn_time_s", "Instante de quemado", "0", "s"))),
    _Solver("launch_ascent", "Ascenso: Max-Q y cargas", SC,
            "launch_ascent_maxq", (
        _p("initial_mass_kg", "Masa inicial", "10000", "kg"),
        _p("propellant_mass_kg", "Propelente", "8000", "kg"),
        _p("thrust_n", "Empuje", "392270", "N"),
        _p("mass_flow_kg_s", "Gasto másico", "160", "kg/s"),
        _p("cd_area_m2", "Cd·A", "1", "m²"),
        _p("step_s", "Paso RK4", "0.5", "s"))),
    _Solver("launch_mc", "Ascenso: dispersión Monte Carlo", SC,
            "launch_ascent_monte_carlo", (
        _p("initial_mass_kg", "Masa inicial", "10000", "kg"),
        _p("propellant_mass_kg", "Propelente", "8000", "kg"),
        _p("thrust_n", "Empuje", "392270", "N"),
        _p("mass_flow_kg_s", "Gasto másico", "160", "kg/s"),
        _p("cd_area_m2", "Cd·A", "1", "m²"),
        _p("step_s", "Paso RK4", "1", "s"),
        _p("num_samples", "Muestras", "120", "", "int"),
        _p("seed", "Semilla", "7", "", "int"),
        _p("thrust_sigma_rel", "σ empuje", "0.03"),
        _p("rho0_sigma_rel", "σ ρ0", "0.10"),
        _p("cd_area_sigma_rel", "σ Cd·A", "0.05"),
        _p("wind_vertical_m_s", "Viento vertical", "0", "m/s"),
        _p("wind_horizontal_m_s", "Viento horizontal", "0", "m/s"),
        _p("wind_horizontal_sigma_m_s", "σ viento horizontal", "0", "m/s"))),
    _Solver("ascent_events", "Ascenso: eventos staging/guiado",
            "academic_core.domain.circuits.orbital.ascent",
            "ascent_event_sequence", (
        _p("stages", "Etapas (T,Isp,prop,seca)", "((1800000,280,80000,8000),(300000,320,20000,2000))", "", "mesh"),
        _p("payload_kg", "Carga útil", "3000", "kg"),
        _p("pitch_time_s", "Instante del giro", "10", "s"),
        _p("guidance", "Guiado lineal o None", "None", "", "mesh"))),
    _Solver("ascent_wind", "Ascenso: giro gravitatorio con viento",
            "academic_core.domain.circuits.orbital.ascent",
            "multistage_ascent", (
        _p("stages", "Etapas (T,Isp,prop,seca)", "((1800000,280,80000,8000),(300000,320,20000,2000))", "", "mesh"),
        _p("payload_kg", "Carga útil", "3000", "kg"),
        _p("cd", "Cd", "0.3"),
        _p("area_m2", "Área", "10", "m²"),
        _p("pitch_time_s", "Instante del giro", "10", "s"),
        _p("kick_rad", "Desvío", "0.03", "rad"),
        _p("mu_m3_s2", "μ", "398600441800000", "m³/s²"),
        _p("body_radius_m", "Radio del cuerpo", "6371000", "m"),
        _p("guidance", "Guiado lineal o None", "None", "", "mesh"),
        _p("wind_m_s", "Viento (wx,wy)", "(0,-1)", "m/s", "mesh"))),
    _Solver("bielliptic_opt", "Bielíptica: apogee óptimo", MAN,
            "bielliptic_optimize_apogee", (
        _p("r1_m", "Radio inicial", "7000000", "m"),
        _p("r2_m", "Radio final", "140000000", "m"),
        _p("mu_m3_s2", "μ", "398600441800000", "m³/s²"))),
    _Solver("traj_opt", "Optimizar estrategia de transferencia", MAN,
            "trajectory_transfer_optimize", (
        _p("r1_m", "Radio inicial", "7000000", "m"),
        _p("r2_m", "Radio final", "14000000", "m"),
        _p("mu_m3_s2", "μ", "398600441800000", "m³/s²"),
        _p("delta_inclination_rad", "Δi", "0.497", "rad"),
        _p("initial_mass_kg", "Masa inicial", "1000", "kg"),
        _p("isp_s", "Isp", "320", "s"))),
    _Solver("porkchop", "Porkchop lambertiano (búsqueda Δv)", MAN,
            "lambert_porkchop_search", (
        _p("mu_m3_s2", "μ (Sol)", "132712440018000000000", "m³/s²"),
        _p("r1_m", "Radio planeta salida", "149597870700", "m"),
        _p("r2_m", "Radio planeta llegada", "227939000000", "m"),
        _p("theta1_0_rad", "Fase inicial planeta 1", "0", "rad"),
        _p("theta2_0_rad", "Fase inicial planeta 2", "0.7736", "rad"),
        _p("departure_start_s", "Salida desde", "-1728000", "s"),
        _p("departure_end_s", "Salida hasta", "1728000", "s"),
        _p("tof_min_s", "TOF mínimo", "17890000", "s"),
        _p("tof_max_s", "TOF máximo", "26830000", "s"),
        _p("grid_step_s", "Paso de rejilla", "172800", "s"))),
    _Solver("mission_ops", "Operaciones: misión integrada", SC,
            "mission_operations_simulation", (
        _p("duration_s", "Duración", "10800", "s"), _p("step_s", "Paso", "10", "s"),
        _p("orbital_period_s", "Periodo", "3600", "s"),
        _p("eclipse_duration_s", "Eclipse", "1200", "s"),
        _p("array_power_w", "Potencia de array", "1200", "W"),
        _p("load_nominal_w", "Carga nominal", "1000", "W"),
        _p("load_safe_w", "Carga safe", "400", "W"),
        _p("battery_capacity_wh", "Capacidad batería", "1000", "Wh"),
        _p("initial_soc", "SOC inicial", "0.8"),
        _p("thermal_capacity_j_k", "Capacidad térmica", "200000", "J/K"),
        _p("thermal_sink_k", "T sumidero", "263", "K"),
        _p("thermal_k_w_k", "k sumidero", "20", "W/K"),
        _p("heater_safe_w", "Calefactor safe", "200", "W"),
        _p("contacts", "Contactos (id,estación,sat,t0,t1,rate)", "(('C1','STA','SAT1',0,3600,1000),)", "", "mesh"),
        _p("faults", "Fallos (t,subsistema,sev,duración)", "()", "", "mesh"),
        _p("telecommands", "Telecomandos (t,acción)", "()", "", "mesh"))),
    _Solver("cosim_ops", "Co-simulación EPS-térmica (payload)", SC,
            "ops_power_thermal_cosimulation", (
        _p("initial_payload_power_w", "Potencia nominal", "1000", "W"),
        _p("payload_power_floor_w", "Suelo de potencia", "200", "W"),
        _p("derate_per_k", "Derating por K", "0.02", "1/K"),
        _p("temp_ref_k", "T referencia", "300", "K"),
        _p("duration_s", "Duración", "21600", "s"),
        _p("step_s", "Paso", "60", "s"),
        _p("orbital_period_s", "Periodo", "5400", "s"),
        _p("eclipse_duration_s", "Eclipse", "2200", "s"),
        _p("array_power_w", "Array", "1200", "W"),
        _p("battery_capacity_wh", "Batería", "30000", "Wh"),
        _p("initial_soc", "SOC inicial", "0.85"),
        _p("thermal_capacity_j_k", "Cap. térmica", "80000", "J/K"),
        _p("thermal_sink_k", "T sumidero", "275", "K"),
        _p("thermal_k_w_k", "k sumidero", "20", "W/K"))),
    _Solver("cosim_ops_eps", "Co-simulación ops+EPS+térmica (payload)", SC,
            "ops_eps_thermal_cosimulation", (
        _p("initial_payload_power_w", "Potencia nominal", "1000", "W"),
        _p("payload_power_floor_w", "Suelo de potencia", "200", "W"),
        _p("derate_per_k", "Derating por K", "0.02", "1/K"),
        _p("temp_ref_k", "T referencia", "300", "K"),
        _p("soc_ref", "SOC referencia EPS", "0.95"),
        _p("soc_derate_per_unit", "Derating por SOC", "3", "1/ud"),
        _p("duration_s", "Duración", "21600", "s"),
        _p("step_s", "Paso", "60", "s"),
        _p("orbital_period_s", "Periodo", "5400", "s"),
        _p("eclipse_duration_s", "Eclipse", "2200", "s"),
        _p("array_power_w", "Array", "1200", "W"),
        _p("battery_capacity_wh", "Batería", "30000", "Wh"),
        _p("initial_soc", "SOC inicial", "0.85"),
        _p("bus_voltage_v", "Tensión de bus", "28", "V"),
        _p("dod_limit", "DoD límite", "0.3"),
        _p("charge_efficiency", "Eficiencia de carga", "0.9"),
        _p("discharge_efficiency", "Eficiencia de descarga", "0.95"),
        _p("thermal_capacity_j_k", "Cap. térmica", "80000", "J/K"),
        _p("thermal_sink_k", "T sumidero", "275", "K"),
        _p("thermal_k_w_k", "k sumidero", "20", "W/K"))),
    _Solver("cosim_ops_att_link", "Co-simulación ops+actitud+enlace (payload)", SC,
            "ops_attitude_link_cosimulation", (
        _p("initial_payload_power_w", "Potencia nominal", "1000", "W"),
        _p("payload_power_floor_w", "Suelo de potencia", "200", "W"),
        _p("derate_per_k", "Derating por K", "0.02", "1/K"),
        _p("temp_ref_k", "T referencia", "300", "K"),
        _p("pointing_error_deg", "Error de apuntamiento", "1", "deg"),
        _p("beamwidth_3db_deg", "Ancho de haz -3 dB", "2", "deg"),
        _p("baseline_margin_db", "Margen base", "10", "dB"),
        _p("required_margin_db", "Margen requerido", "3", "dB"),
        _p("link_derate_per_db", "Derating por dB", "0.1", "1/dB"),
        _p("duration_s", "Duración", "21600", "s"),
        _p("step_s", "Paso", "60", "s"),
        _p("orbital_period_s", "Periodo", "5400", "s"),
        _p("eclipse_duration_s", "Eclipse", "2200", "s"),
        _p("array_power_w", "Array", "1200", "W"),
        _p("battery_capacity_wh", "Batería", "30000", "Wh"),
        _p("initial_soc", "SOC inicial", "0.85"),
        _p("thermal_capacity_j_k", "Cap. térmica", "80000", "J/K"),
        _p("thermal_sink_k", "T sumidero", "275", "K"),
        _p("thermal_k_w_k", "k sumidero", "20", "W/K"))),
    _Solver("mission_mc", "Monte Carlo de misión (disponibilidad)", SC,
            "mission_monte_carlo_availability", (
        _p("num_samples", "Muestras", "12", "", "int"),
        _p("seed", "Semilla", "7", "", "int"),
        _p("ops_params", "Parámetros ops-sim (dict)", "{'duration_s':10800,'step_s':10,'orbital_period_s':3600,'eclipse_duration_s':1200,'array_power_w':1000,'load_nominal_w':1000,'load_safe_w':400,'battery_capacity_wh':1000,'initial_soc':0.8,'thermal_capacity_j_k':200000,'thermal_sink_k':263,'thermal_k_w_k':20,'heater_safe_w':200,'heat_fraction':0.8,'tau_pointing_s':60,'drift_rate_safe_rad_s':0,'drift_rate_fault_rad_s':0.001,'initial_pointing_error_rad':0.01,'telemetry_interval_s':600,'contacts':(('C1','STA','SAT1',0,3600,1000),),'faults':(),'telecommands':()}", "", "mesh"),
        _p("fault_probability", "P(fallo batería)", "0.5"))),
    _Solver("fidelity_benchmark", "Benchmark de fidelidad Kepler/RK4", ADV,
            "propagation_fidelity_benchmark", (
        _p("r0_m", "r0", "(7000000,0,0)", "", "mesh"),
        _p("v0_m_s", "v0", "(0,7546,0)", "", "mesh"),
        _p("mu_m3_s2", "μ", "398600441800000", "m³/s²"),
        _p("duration_s", "Duración", "5000", "s"),
        _p("step_s", "Paso RK4", "5", "s"),
        _p("j2", "J2 (vacío = ninguno)", "0.00108262668", "", "decimal", True),
        _p("body_radius_m", "Radio del cuerpo (vacío = ninguno)", "6371000", "m", "decimal", True),
        _p("sample_every_steps", "Muestrear cada N pasos", "10", "", "int"))),
    _Solver("monte_carlo_sensitivity", "Sensibilidad Monte Carlo (ops)", SC,
            "monte_carlo_sensitivity", (
        _p("num_samples", "Muestras", "12", "", "int"),
        _p("seed", "Semilla", "7", "", "int"),
        _p("ops_params", "Parámetros ops-sim (dict)", "{'duration_s':10800,'step_s':10,'orbital_period_s':3600,'eclipse_duration_s':1200,'array_power_w':1000,'load_nominal_w':1000,'load_safe_w':400,'battery_capacity_wh':1000,'initial_soc':0.8,'thermal_capacity_j_k':200000,'thermal_sink_k':263,'thermal_k_w_k':20,'heater_safe_w':200,'heat_fraction':0.8,'tau_pointing_s':60,'drift_rate_safe_rad_s':0,'drift_rate_fault_rad_s':0.001,'initial_pointing_error_rad':0.01,'telemetry_interval_s':600,'contacts':(('C1','STA','SAT1',0,3600,1000),),'faults':(),'telecommands':()}", "", "mesh"),
        _p("soc_jitter_std", "Jitter SOC (σ)", "0.03"))),
    _Solver("fit_ballistic", "Calibración balística (altitudes)", ADV,
            "fit_ballistic_coefficient", (
        _p("r0_m", "r0", "(6771000,0,0)", "", "mesh"),
        _p("v0_m_s", "v0", "(0,7672.598648385013,0)", "", "mesh"),
        _p("mu_m3_s2", "μ", "398600441800000", "m³/s²"),
        _p("observations", "Observaciones (t,alt)", "((600,399999.954),(1200,400000.747),(1800,399992.873),(2400,399991.391),(3000,399982.723),(3600,399977.074),(4200,399977.396),(4800,399971.946),(5400,399971.104),(6000,399972.539),(6600,399972.218),(7200,399966.89),(7800,399963.171),(8400,399953.963),(9000,399949.285),(9600,399944.673),(10200,399940.441),(10800,399939.367))", "", "mesh"),
        _p("initial_guess_kg_m2", "Bc inicial", "80", "kg/m²"),
        _p("body_radius_m", "Radio del cuerpo", "6371000", "m"),
        _p("density_reference_kg_m3", "Densidad ref.", "5E-12", "kg/m³"),
        _p("density_reference_altitude_m", "Alt. referencia", "400000", "m"),
        _p("density_scale_height_m", "Altura de escala", "50000", "m"),
        _p("step_s", "Paso RK4", "10", "s"))),
    _Solver("performance_benchmark", "Benchmarks de rendimiento", ADV,
            "engine_performance_benchmark", (
        _p("repeats", "Repeticiones (mínimo)", "2", "", "int"),)),
    _Solver("sgp4_benchmark", "SGP4 vs numérico (7 días)", ADV,
            "sgp4_numerical_comparison", (
        _p("line1", "Línea 1 del TLE", "1 25544U 98067A   24001.50000000  .00016717  00000-0  10270-3 0  9000", "", "text"),
        _p("line2", "Línea 2 del TLE", "2 25544  51.6416 247.4627 0006703  69.9862  25.2906 15.49560530", "", "text"),
        _p("whichconst", "Constantes (wgs72/wgs84)", "wgs72", "", "text"),
        _p("duration_days", "Días", "7", "", "int"),
        _p("step_s", "Paso RK4", "60", "s"))),
    _Solver("thermal_plate2d", "Placa térmica 2D (Q4)", ADV,
            "fem_thermal_plate_2d", (
        _p("nx", "Elementos x", "4", "", "int"),
        _p("ny", "Elementos y", "3", "", "int"),
        _p("dx_m", "Paso x", "0.25", "m"),
        _p("dy_m", "Paso y", "0.25", "m"),
        _p("conductivity_w_mk", "Conductividad", "200", "W/mK"),
        _p("thickness_m", "Espesor", "0.01", "m"),
        _p("dirichlet_temperatures_k", "Dirichlet (i,j,T)", "((0,0,300),(0,1,300),(0,2,300),(0,3,300),(4,0,400),(4,1,400),(4,2,400),(4,3,400))", "", "mesh"),
        _p("volumetric_heat_w_m3", "Generación volumétrica", "0", "W/m³"))),
    _Solver("thermal_plate2d_bc", "Placa 2D con conv./radiación", ADV,
            "fem_thermal_plate_2d", (
        _p("nx", "Elementos x", "4", "", "int"),
        _p("ny", "Elementos y", "3", "", "int"),
        _p("dx_m", "Paso x", "0.25", "m"),
        _p("dy_m", "Paso y", "0.25", "m"),
        _p("conductivity_w_mk", "Conductividad", "200", "W/mK"),
        _p("thickness_m", "Espesor", "0.01", "m"),
        _p("dirichlet_temperatures_k", "Dirichlet (i,j,T)", "((0,0,300),(0,1,300),(0,2,300),(0,3,300))", "", "mesh"),
        _p("volumetric_heat_w_m3", "Generación", "1000", "W/m³"),
        _p("convection_bc", "Convección (i,j,h,Tinf)", "((4,0,50,300),(4,1,50,300),(4,2,50,300),(4,3,50,300))", "", "mesh"),
        _p("radiation_bc", "Radiación (i,j,ε,Tsur)", "((0,3,0.9,300),(1,3,0.9,300),(2,3,0.9,300),(3,3,0.9,300),(4,3,0.9,300))", "", "mesh"),
        _p("edge_convection_bc", "Conv. lateral (arista,h,Tinf[,h_seg])", "(('right',50,300,(200,0,200),1),)", "", "mesh"),
        _p("edge_radiation_bc", "Rad. lateral (arista,ε,Tsur)", "()", "", "mesh"))),
    _Solver("thermal_plate2d_tr", "Placa térmica 2D transitoria", ADV,
            "fem_thermal_plate_2d_transient", (
        _p("nx", "Elementos x", "4", "", "int"),
        _p("ny", "Elementos y", "3", "", "int"),
        _p("dx_m", "Paso x", "0.25", "m"),
        _p("dy_m", "Paso y", "0.25", "m"),
        _p("conductivity_w_mk", "Conductividad", "200", "W/mK"),
        _p("thickness_m", "Espesor", "0.01", "m"),
        _p("density_kg_m3", "Densidad", "2700", "kg/m³"),
        _p("specific_heat_j_kg_k", "Calor específico", "900", "J/kgK"),
        _p("initial_temperatures_k", "T iniciales (filas)", "((350,350,350,350,350),(350,380,380,380,350),(350,380,380,380,350),(350,350,350,350,350))", "K", "mesh"),
        _p("dirichlet_temperatures_k", "Dirichlet (i,j,T)", "((0,0,350),(0,1,350),(0,2,350),(0,3,350),(4,0,350),(4,1,350),(4,2,350),(4,3,350))", "", "mesh"),
        _p("volumetric_heat_w_m3", "Generación", "0", "W/m³"),
        _p("convection_bc", "Convección (i,j,h,Tinf)", "()", "", "mesh"),
        _p("radiation_bc", "Radiación (i,j,ε,Tsur)", "()", "", "mesh"),
        _p("edge_convection_bc", "Conv. lateral (arista,h,Tinf)", "()", "", "mesh"),
        _p("edge_radiation_bc", "Rad. lateral (arista,ε,Tsur)", "()", "", "mesh"),
        _p("duration_s", "Duración", "1000", "s"),
        _p("step_s", "Paso", "50", "s"))),
    _Solver("material_lib", "Materiales: validación + derivadas", ADV,
            "material_from_data", (
        _p("designation", "Designación", "Ejemplo (datos del usuario)", "", "text"),
        _p("youngs_modulus_pa", "Módulo de Young", "200000000000", "Pa"),
        _p("poisson_ratio", "Poisson", "0.3"),
        _p("density_kg_m3", "Densidad", "7850", "kg/m³"),
        _p("thermal_expansion_per_k", "Expansión térmica α", "0.000012", "/K", "decimal", True),
        _p("yield_strength_pa", "Límite elástico", "250000000", "Pa", "decimal", True),
        _p("source", "Fuente citada", "Datos introducidos por el usuario (ejemplo)", "", "text"),
        _p("delta_t_k", "ΔT", "50", "K"))),
    _Solver("frame3d", "Pórtico espacial 3D (malla)", ADV, "fem_frame3d_analysis", (
        _p("nodes", "Nodos (x,y,z)", "", "", "mesh"),
        _p("elements", "Elementos (ni,nj,E,G,A,Iy,Iz,J)", "", "", "mesh"),
        _p("nodal_loads_n_m", "Cargas (Fx,Fy,Fz,Mx,My,Mz)", "", "", "mesh"),
        _p("supports", "Apoyos (6 bool/nodo)", "", "", "mesh"),
        _p("reference_directions", "Referencias (vacío = auto)", "", "", "mesh", True))),
    _Solver("truss3d", "Cercha espacial 3D (malla)", ADV, "fem_truss3d_analysis", (
        _p("nodes", "Nodos (x,y,z)", "", "", "mesh"),
        _p("elements", "Elementos (ni,nj,E,A)", "", "", "mesh"),
        _p("nodal_forces_n", "Cargas (Fx,Fy,Fz)", "", "", "mesh"),
        _p("supports", "Apoyos (3 bool/nodo)", "", "", "mesh"))),
    _Solver("tet4", "Tet4 lineal 3D (malla, patch)", ADV, "fem_tetrahedra_3d", (
        _p("nodes", "Nodos (x,y,z)", "", "", "mesh"),
        _p("elements", "Elementos (4 nodos)", "", "", "mesh"),
        _p("youngs_modulus_pa", "E", "200000000000", "Pa"),
        _p("poisson_ratio", "ν", "0.3"),
        _p("nodal_forces_n", "Cargas (Fx,Fy,Fz)", "", "", "mesh"),
        _p("fixed_dofs", "GDL fijos (nodo,gdl)", "", "", "mesh", True))),
    _Solver("tet10", "Tet10 cuadrático 3D (malla, voladizo)", ADV, "fem_tet10_3d", (
        _p("nodes", "Nodos (x,y,z)", "", "", "mesh"),
        _p("elements", "Elementos (10 nodos)", "", "", "mesh"),
        _p("youngs_modulus_pa", "E", "200000000000", "Pa"),
        _p("poisson_ratio", "ν", "0.3"),
        _p("nodal_forces_n", "Cargas (Fx,Fy,Fz)", "", "", "mesh"),
        _p("fixed_nodes", "Nodos fijos", "", "", "mesh", True))),
    _Solver("hex20", "Hex20 cuadrático 3D (malla, voladizo)", ADV, "fem_hex20_3d", (
        _p("nodes", "Nodos (x,y,z)", "", "", "mesh"),
        _p("elements", "Elementos (20 nodos)", "", "", "mesh"),
        _p("youngs_modulus_pa", "E", "200000000000", "Pa"),
        _p("poisson_ratio", "ν", "0.3"),
        _p("nodal_forces_n", "Cargas (Fx,Fy,Fz)", "", "", "mesh"),
        _p("fixed_nodes", "Nodos fijos", "", "", "mesh", True))),
    _Solver("axisym", "Axisimétrico (r,z) — Lamé", ADV, "fem_axisymmetric_rz", (
        _p("nodes", "Nodos (r,z)", "", "", "mesh"),
        _p("elements", "Elementos (4 nodos)", "", "", "mesh"),
        _p("youngs_modulus_pa", "E", "200000000000", "Pa"),
        _p("poisson_ratio", "ν", "0.3"),
        _p("nodal_forces_n", "Cargas (Fr,Fz)", "", "", "mesh"),
        _p("fixed_dofs", "GDL fijos (nodo,gdl)", "", "", "mesh", True))),
    _Solver("buckling", "Pandeo FEM de viga (Euler)", ADV, "fem_beam_buckling_load_n", (
        _p("elements", "Elementos (E,I,L)", "", "", "mesh"),
        _p("supports", "Apoyos (fix_v,fix_θ)", "", "", "mesh"))),
)

def _preset_frame3d():
    sect = "200000000000,77000000000,0.002,8e-06,2e-05,1.2e-05"
    return {
        "nodes": "((0,0,0),(1,0,0),(2,0,0))",
        "elements": f"((0,1,{sect}), (1,2,{sect}))",
        "nodal_loads_n_m": "((0,0,0,0,0,0),(0,0,0,0,0,0),(0,-1000,0,0,0,0))",
        "supports": "((True,True,True,True,True,True),(False,False,False,False,False,False),(False,False,False,False,False,False))",
        "reference_directions": "",
    }

def _preset_truss3d():
    return {
        "nodes": "((1,0,0),(-1,0,0),(0,1,0))",
        "elements": "((2,0,200000000000,0.001),(2,1,200000000000,0.001))",
        "nodal_forces_n": "((0,0,0),(0,0,0),(0,-10000,0))",
        "supports": "((True,True,True),(True,True,True),(False,False,True))",
    }

def _preset_tet4():
    nodes = [(0, 0, 0), (1, 0, 0), (0, 1, 0), (1, 1, 0),
             (0, 0, 1), (1, 0, 1), (0, 1, 1), (1, 1, 1)]
    kuhn = [(0, 1, 3, 7), (0, 1, 5, 7), (0, 2, 3, 7),
            (0, 2, 6, 7), (0, 4, 5, 7), (0, 4, 6, 7)]
    forces = [(0, 0, 0)] * 8
    forces[1] = (1000000 / 3, 0, 0)
    forces[7] = (1000000 / 3, 0, 0)
    forces[3] = (1000000 / 6, 0, 0)
    forces[5] = (1000000 / 6, 0, 0)
    fixed = ([(nd, 0) for nd in (0, 2, 4, 6)] + [(nd, 1) for nd in (0, 1, 4, 5)]
             + [(nd, 2) for nd in (0, 1, 2, 3)])
    return {
        "nodes": repr(tuple(nodes)),
        "elements": repr(tuple(kuhn)),
        "nodal_forces_n": repr(tuple(forces)),
        "fixed_dofs": repr(tuple(fixed)),
    }

def _preset_axisym():
    nr, nz, ri, ro, height, pressure = 8, 2, 1.0, 2.0, 2.0, 100e6

    def nid(ir, iz):
        return iz * (nr + 1) + ir

    nodes = [(ri + (ro - ri) * ir / nr, height * iz / nz)
             for iz in range(nz + 1) for ir in range(nr + 1)]
    elements = [(nid(ir, iz), nid(ir + 1, iz), nid(ir + 1, iz + 1), nid(ir, iz + 1))
                for iz in range(nz) for ir in range(nr)]
    forces = [(0.0, 0.0)] * len(nodes)
    elem_h = height / nz
    for iz in range(nz + 1):
        trib = elem_h / 2 if iz in (0, nz) else elem_h
        forces[nid(0, iz)] = (pressure * 2 * math.pi * ri * trib, 0.0)
    return {
        "nodes": repr(tuple(nodes)),
        "elements": repr(tuple(elements)),
        "nodal_forces_n": repr(tuple(forces)),
        "fixed_dofs": repr(((nid(0, 0), 1),)),
    }

def _preset_tet10():
    def nid(ix, iy, iz):
        return (ix * 2 + iy) * 2 + iz

    kuhn = [(0, 1, 3, 7), (0, 1, 5, 7), (0, 2, 3, 7),
            (0, 2, 6, 7), (0, 4, 5, 7), (0, 4, 6, 7)]
    edges = [(0, 1), (1, 2), (2, 0), (0, 3), (1, 3), (2, 3)]
    corner_index = {}
    nodes = []
    for ix in range(5):
        for iy in range(2):
            for iz in range(2):
                corner_index[(ix, iy, iz)] = len(nodes)
                nodes.append((float(ix), 0.5 * iy, 0.5 * iz))
    mid_index = {}

    def mid_node(c1, c2):
        key = (min(c1, c2), max(c1, c2))
        if key not in mid_index:
            p1, p2 = nodes[key[0]], nodes[key[1]]
            mid_index[key] = len(nodes)
            nodes.append(tuple((p1[a] + p2[a]) / 2 for a in range(3)))
        return mid_index[key]

    elements = []
    for ix in range(4):
        local = {(bx, by, bz): corner_index[(ix + bx, by, bz)]
                 for bx in (0, 1) for by in (0, 1) for bz in (0, 1)}

        def cid(bits, local=local):
            return local[(bits & 1, (bits >> 1) & 1, (bits >> 2) & 1)]

        for tet in kuhn:
            corners = [cid(b) for b in tet]
            elem = list(corners)
            elem.extend(mid_node(corners[i], corners[j]) for (i, j) in edges)
            elements.append(tuple(elem))
    tip = [i for i, p in enumerate(nodes) if p[0] == 4.0]
    forces = [(0.0, 0.0, 0.0)] * len(nodes)
    for nd in tip:
        forces[nd] = (0.0, 0.0, -10000.0 / len(tip))
    fixed = [i for i, p in enumerate(nodes) if p[0] == 0.0]
    return {
        "nodes": repr(tuple(nodes)),
        "elements": repr(tuple(elements)),
        "nodal_forces_n": repr(tuple(forces)),
        "fixed_nodes": repr(tuple(fixed)),
    }

def _preset_hex20():
    corners = [(-1, -1, -1), (1, -1, -1), (1, 1, -1), (-1, 1, -1),
               (-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1)]
    edges = [(0, 1), (1, 2), (2, 3), (3, 0), (4, 5), (5, 6),
             (6, 7), (7, 4), (0, 4), (1, 5), (2, 6), (3, 7)]
    node_index = {}
    nodes = []
    for ix in range(9):
        for iy in range(3):
            for iz in range(3):
                if (ix % 2) + (iy % 2) + (iz % 2) <= 1:
                    node_index[(ix, iy, iz)] = len(nodes)
                    nodes.append((ix * 0.5, iy * 0.25, iz * 0.25))
    elements = []
    for ex in range(4):
        cgrids = [(2 * ex + (sx + 1), sy + 1, sz + 1) for (sx, sy, sz) in corners]
        elem = [node_index[g] for g in cgrids]
        for n1, n2 in edges:
            g1, g2 = cgrids[n1], cgrids[n2]
            elem.append(node_index[tuple((g1[a] + g2[a]) // 2 for a in range(3))])
        elements.append(tuple(elem))
    tip = [v for k, v in node_index.items() if k[0] == 8]
    forces = [(0.0, 0.0, 0.0)] * len(nodes)
    for nd in tip:
        forces[nd] = (0.0, 0.0, -10000.0 / len(tip))
    fixed = [v for k, v in node_index.items() if k[0] == 0]
    return {
        "nodes": repr(tuple(nodes)),
        "elements": repr(tuple(elements)),
        "nodal_forces_n": repr(tuple(forces)),
        "fixed_nodes": repr(tuple(fixed)),
    }

def _preset_buckling():
    elements = tuple((200000000000, 0.001, 0.25) for _ in range(8))
    supports = ((True, False),) + ((False, False),) * 7 + ((True, False),)
    return {"elements": repr(elements), "supports": repr(supports)}

_PRESETS = {
    "frame3d": _preset_frame3d,
    "truss3d": _preset_truss3d,
    "tet4": _preset_tet4,
    "tet10": _preset_tet10,
    "hex20": _preset_hex20,
    "axisym": _preset_axisym,
    "buckling": _preset_buckling,
}
