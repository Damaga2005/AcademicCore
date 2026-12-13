# SPDX-License-Identifier: MIT
"""Panel «Aeroespacial avanzado»: formularios declarativos sobre los motores (capas 11–29).

Selector de solver + campos según la firma de cada función del dominio;
el cálculo es siempre el del motor (la UI solo convierte texto → Decimal/
int/tuplas y formatea el resultado dataclass). Los solvers de malla llevan
presets editables generados desde los ejemplos de regresión. Errores del
motor se muestran tal cual, sin inventar valores.
"""

from __future__ import annotations

import ast
import dataclasses
import importlib
import json
import math
import os
from datetime import datetime, timezone
from pathlib import Path
from decimal import Decimal, InvalidOperation

from PySide6.QtCore import QPointF, Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QComboBox,
    QFormLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QStackedWidget,
    QTabWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from academic_core.ui.state import UiState
from academic_core.ui.theme import apply_status_style
from academic_core.ui.workspace import Panel


def _fmt(value) -> str:
    if isinstance(value, bool):
        return "sí" if value else "no"
    if isinstance(value, Decimal):
        return f"{value:.6E}"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        return f"{value:.6E}"
    if isinstance(value, str):
        return value
    if isinstance(value, (tuple, list)):
        if not value:
            return "()"
        if all(isinstance(v, (Decimal, int, float)) and not isinstance(v, bool) for v in value):
            body = ", ".join(_fmt(v) for v in value[:6])
            suffix = ", …" if len(value) > 6 else ""
            return f"({body}{suffix})" if len(value) <= 6 else f"({body}{suffix}) ×{len(value)}"
        return f"({len(value)} elementos)"
    return str(value)


def _render(result) -> str:
    if dataclasses.is_dataclass(result) and not isinstance(result, type):
        lines = []
        for f in dataclasses.fields(result):
            v = getattr(result, f.name)
            if isinstance(v, tuple) and v and dataclasses.is_dataclass(v[0]):
                lines.append(f"{f.name}: ({len(v)} elementos)")
            else:
                lines.append(f"{f.name}: {_fmt(v)}")
        return "\n".join(lines)
    return _fmt(result)


def _history_file():
    env = os.environ.get("ACORE_DATA_DIR")
    if env:
        base = Path(env)
        base.mkdir(parents=True, exist_ok=True)
        return base / "aero_advanced_history.jsonl"
    from academic_core.config.settings import Settings
    base = Path(Settings.load().storage.location)
    return base / "aero_advanced_history.jsonl" if base.is_dir() else None


def _append_history(sid: str, text: str) -> None:
    path = _history_file()
    if path is None:
        return
    record = {"ts": datetime.now(timezone.utc).isoformat(), "solver": sid,
              "result": text[:4000]}
    try:
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, ensure_ascii=False) + "\n")
    except OSError:
        pass


def _read_history() -> list:
    path = _history_file()
    if path is None or not path.is_file():
        return []
    records = []
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            records.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return records


def _to_decimal_tree(value):
    if isinstance(value, bool):
        return value
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return Decimal(str(value))
    if isinstance(value, str):
        try:
            return Decimal(value)
        except InvalidOperation:
            return value
    if isinstance(value, (list, tuple)):
        return tuple(_to_decimal_tree(v) for v in value)
    return value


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
        _p("cd_area_sigma_rel", "σ Cd·A", "0.05"))),
    _Solver("ascent_events", "Ascenso: eventos staging/guiado",
            "academic_core.domain.circuits.orbital.ascent",
            "ascent_event_sequence", (
        _p("stages", "Etapas (T,Isp,prop,seca)", "((1800000,280,80000,8000),(300000,320,20000,2000))", "", "mesh"),
        _p("payload_kg", "Carga útil", "3000", "kg"),
        _p("pitch_time_s", "Instante del giro", "10", "s"),
        _p("guidance", "Guiado lineal o None", "None", "", "mesh"))),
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


def _fmt_num(v):
    return repr(float(v))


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


_TAB_LABELS = {
    "moc_planar": "MoC planar",
    "moc_axi": "MoC axi.",
    "moc_conserved": "MoC conservado",
    "moc_axi_diag": "MoC diag.",
    "ber_ebno": "BER",
    "req_ebno": "Eb/N0 req.",
    "repetition_ber": "Repetición",
    "shannon_dbm": "Shannon dBm",
    "shannon_max": "Shannon máx",
    "shannon_req_cn": "Shannon inv.",
    "decoder_fail": "Decod. fallo",
    "decoder_ok": "Decod. ok",
    "dmin": "dmin",
    "linear_codeword": "Cód. lineal",
    "rice_ber": "BER Rice",
    "loo_ber": "BER Loo",
    "efield": "Campo E",
    "sun_temp": "Tª Sol",
    "solar_flux": "Flujo RJ",
    "f107_flux": "F10.7",
    "sun_temp_f107": "Tª Sol F10.7",
    "paris": "Paris",
    "paris_variable": "Paris Y(a)",
    "walker": "Walker",
    "critical_crack": "Grieta crít.",
    "y_center": "Y centrada",
    "shell_buckling": "Pandeo cil.",
    "weld_torsion": "Sold. torsor",
    "weld_bending": "Sold. flexión",
    "bolt_tension": "Atorn. tracción",
    "bolt_shear": "Atorn. cortante",
    "bolt_prying": "Palanca",
    "preloaded_joint": "Pretensada",
    "bolt_preload": "Precarga",
    "roc_cstar": "c*",
    "ramjet_isp": "Ramjet",
    "propellant_burned": "Propelente",
    "mass_flow": "Gasto",
    "delta_v_burnout": "Δv quemado",
    "injector": "Inyectores",
    "conical_cf": "Cf cónica",
    "frame3d": "Pórtico 3D",
    "truss3d": "Cercha 3D",
    "tet4": "Tet4",
    "tet10": "Tet10",
    "hex20": "Hex20",
    "axisym": "Axisimétrico",
    "buckling": "Pandeo viga",
}




def _horizon_cos_psi(radius_m, earth_radius_m=6371000.0):
    """cos(ψ) del radio angular del horizonte desde radio `radius_m`."""
    return min(1.0, earth_radius_m / radius_m)


def _cap_boundary(u, cos_psi, segments=36):
    """Puntos unidad a distancia angular arccos(cos_psi) del subpunto u."""
    sin_psi = math.sqrt(max(0.0, 1.0 - cos_psi ** 2))
    seed = (0.0, 0.0, 1.0) if abs(u[2]) < 0.9 else (1.0, 0.0, 0.0)
    dot = sum(seed[i] * u[i] for i in range(3))
    e1 = tuple(seed[i] - dot * u[i] for i in range(3))
    n1 = math.sqrt(sum(v * v for v in e1)) or 1.0
    e1 = tuple(v / n1 for v in e1)
    e2 = (u[1] * e1[2] - u[2] * e1[1], u[2] * e1[0] - u[0] * e1[2],
          u[0] * e1[1] - u[1] * e1[0])
    pts = []
    for k in range(segments + 1):
        t = math.radians(360.0 * k / segments)
        pts.append(tuple(cos_psi * u[i]
                         + sin_psi * (math.cos(t) * e1[i] + math.sin(t) * e2[i])
                         for i in range(3)))
    return pts


def _latlon_to_unit(lat_deg, lon_deg):
    lat = math.radians(lat_deg)
    lon = math.radians(lon_deg)
    return (math.cos(lat) * math.cos(lon), math.cos(lat) * math.sin(lon),
            math.sin(lat))


def _angular_cos(a, b):
    return sum(a[i] * b[i] for i in range(3))


def _slerp_unit(u, v, f):
    dot = max(-1.0, min(1.0, _angular_cos(u, v)))
    omega = math.acos(dot)
    if omega < 1e-12:
        return u
    so = math.sin(omega)
    a = math.sin((1.0 - f) * omega) / so
    b = math.sin(f * omega) / so
    return tuple(a * u[i] + b * v[i] for i in range(3))


def _elevation_deg(station_unit, u, radius_m, earth_radius_m=6371000.0):
    sat = [u[i] * radius_m for i in range(3)]
    st = [station_unit[i] * earth_radius_m for i in range(3)]
    rng = [sat[i] - st[i] for i in range(3)]
    norm = math.sqrt(sum(v * v for v in rng))
    if norm <= 0:
        return 90.0
    sin_el = sum(rng[i] * station_unit[i] for i in range(3)) / norm
    return math.degrees(math.asin(max(-1.0, min(1.0, sin_el))))


def _visibility_windows(track_units, radii_m, station_unit,
                        sample_step_s, earth_radius_m=6371000.0):
    """Ventanas (t0, t1, t_peak, elev_max_deg, n_muestras) en las que el
    subpunto está sobre el horizonte de la estación; bordes refinados
    por bisección sobre slerp entre muestras (objetivo cosψ medio de
    los extremos). Paso de muestra constante como dato."""
    n = len(track_units)
    if n == 0:
        return ()
    cos_psis = [_horizon_cos_psi(r, earth_radius_m) for r in radii_m]
    flags = [_angular_cos(station_unit, track_units[i]) >= cos_psis[i]
             for i in range(n)]
    windows = []
    i = 0
    while i < n:
        if not flags[i]:
            i += 1
            continue
        start = i
        while i + 1 < n and flags[i + 1]:
            i += 1
        end = i
        t0 = start * sample_step_s
        if start > 0:
            target = 0.5 * (cos_psis[start - 1] + cos_psis[start])
            lo_f, hi_f = 0.0, 1.0
            for _ in range(80):
                mid = 0.5 * (lo_f + hi_f)
                if _angular_cos(station_unit,
                                _slerp_unit(track_units[start - 1],
                                            track_units[start], mid)) < target:
                    lo_f = mid
                else:
                    hi_f = mid
            t0 = (start - 1 + 0.5 * (lo_f + hi_f)) * sample_step_s
        t1 = end * sample_step_s
        if end < n - 1:
            target = 0.5 * (cos_psis[end] + cos_psis[end + 1])
            lo_f, hi_f = 0.0, 1.0
            for _ in range(80):
                mid = 0.5 * (lo_f + hi_f)
                if _angular_cos(station_unit,
                                _slerp_unit(track_units[end],
                                            track_units[end + 1], mid)) >= target:
                    lo_f = mid
                else:
                    hi_f = mid
            t1 = (end + 0.5 * (lo_f + hi_f)) * sample_step_s
        peak_i = max(range(start, end + 1),
                     key=lambda k: _angular_cos(station_unit,
                                                track_units[k]))
        windows.append((t0, t1, peak_i * sample_step_s,
                        _elevation_deg(station_unit, track_units[peak_i],
                                       radii_m[peak_i], earth_radius_m),
                        end - start + 1))
        i += 1
    return tuple(windows)


def _eclipse_flags(track_units, radii_m, sun_dir, earth_radius_m=6371000.0):
    """Sombra cilíndrica de la Tierra por muestra: el satélite está en
    sombra si su dirección forma un ángulo ≤ asin(R/r) con la dirección
    anti-solar (dot(u, −sol) ≥ √(1−(R/r)²)); r ≤ R cuenta como sombra."""
    anti_sun = tuple(-v for v in sun_dir)
    flags = []
    for u, r in zip(track_units, radii_m):
        if r <= earth_radius_m:
            flags.append(True)
            continue
        ratio = earth_radius_m / r
        cos_lim = math.sqrt(max(0.0, 1.0 - ratio * ratio))
        flags.append(_angular_cos(u, anti_sun) >= cos_lim)
    return tuple(flags)


def _eclipse_fraction(flags):
    return sum(1 for f in flags if f) / len(flags) if flags else 0.0


def _pass_eclipse_summary(visibility_windows, eclipse_flags):
    """Líneas de resumen en pantalla: pases sobre la estación (con la
    elevación máxima entre ventanas) y sombra de eclipse de la
    trayectoria cargada."""
    lines = []
    if visibility_windows:
        peak = max(w[3] for w in visibility_windows)
        lines.append(
            f"Pases GS: {len(visibility_windows)} (elev. máx {peak:.1f}°)")
    else:
        lines.append("Pases GS: 0 en la trayectoria cargada")
    if eclipse_flags:
        lines.append(
            f"Sombra: {_eclipse_fraction(eclipse_flags):.2f} "
            f"({sum(1 for f in eclipse_flags if f)}/{len(eclipse_flags)} muestras)")
    else:
        lines.append("Sombra: —")
    return tuple(lines)


def _orbit_plane_points(track_units, segments=36):
    """Círculo del plano orbital definido por los dos primeros puntos
    no colineales de la trayectoria (base ortonormal u0, e2)."""
    if len(track_units) < 2:
        return []
    u0 = track_units[0]
    other = None
    for u in track_units[1:]:
        d = _angular_cos(u0, u)
        cross = (u0[1] * u[2] - u0[2] * u[1], u0[2] * u[0] - u0[0] * u[2],
                 u0[0] * u[1] - u0[1] * u[0])
        if sum(v * v for v in cross) > 1e-18:
            other = u
            break
    if other is None:
        return []
    d = _angular_cos(u0, other)
    e2 = tuple(other[i] - d * u0[i] for i in range(3))
    n2 = math.sqrt(sum(v * v for v in e2))
    if n2 <= 0:
        return []
    e2 = tuple(v / n2 for v in e2)
    pts = []
    for k in range(segments + 1):
        t = math.radians(360.0 * k / segments)
        pts.append(tuple(math.cos(t) * u0[i] + math.sin(t) * e2[i]
                         for i in range(3)))
    return pts


def _solar_declination_deg(sun_dir):
    z = max(-1.0, min(1.0, sun_dir[2]))
    return math.degrees(math.asin(z))


def _eclipse_intervals(flags):
    """Intervalos (inicio, fin_exclusivo) en índices de muestra donde
    el satélite está en sombra, desde las banderas por muestra."""
    intervals = []
    start = None
    for idx, flag in enumerate(flags):
        if flag and start is None:
            start = idx
        elif not flag and start is not None:
            intervals.append((start, idx))
            start = None
    if start is not None:
        intervals.append((start, len(flags)))
    return tuple(intervals)


def _next_pass_line(visibility_windows):
    """Línea de resumen del próximo pase GS sobre la trayectoria."""
    for t0, t1, _tp, _elev, _n in visibility_windows:
        if t1 > 0:
            if t0 <= 0:
                return f"Próximo pase GS: en curso hasta {t1:.0f} s"
            return f"Próximo pase GS: en {t0:.0f} s"
    return "Próximo pase GS: sin pases"


def _subpoint_label(u):
    """Lat/lon del subpunto de una dirección unitaria, formateados."""
    lat = math.degrees(math.asin(max(-1.0, min(1.0, u[2]))))
    lon = math.degrees(math.atan2(u[1], u[0]))
    ns = "N" if lat >= 0 else "S"
    eo = "E" if lon >= 0 else "O"
    return f"{abs(lat):.1f}° {ns}, {abs(lon):.1f}° {eo}"


def _sun_elevation_circle(sun_dir, elev_deg, segments=36):
    """Puntos unidad a elevación solar dada: círculo a ángulo
    (90°−elev) del eje solar, con la misma base del terminador."""
    s = sun_dir
    seed = (0.0, 0.0, 1.0) if abs(s[2]) < 0.9 else (1.0, 0.0, 0.0)
    dot = sum(seed[i] * s[i] for i in range(3))
    a = tuple(seed[i] - dot * s[i] for i in range(3))
    na = math.sqrt(sum(v * v for v in a)) or 1.0
    a = tuple(v / na for v in a)
    b = (s[1] * a[2] - s[2] * a[1], s[2] * a[0] - s[0] * a[2],
         s[0] * a[1] - s[1] * a[0])
    ang = math.radians(90.0 - elev_deg)
    ca, sa = math.cos(ang), math.sin(ang)
    pts = []
    for k in range(segments + 1):
        t = math.radians(360.0 * k / segments)
        pts.append(tuple(ca * s[i]
                         + sa * (math.cos(t) * a[i] + math.sin(t) * b[i])
                         for i in range(3)))
    return pts


def _head_tangent(track_units):
    """Tangente unitaria en la cabeza perpendicular al radio (primer
    par de muestras no degenerado), o None si no hay trayectoria."""
    if len(track_units) < 2:
        return None
    u0 = track_units[0]
    for u1 in track_units[1:]:
        diff = tuple(u1[i] - u0[i] for i in range(3))
        d = sum(diff[i] * u0[i] for i in range(3))
        tang = tuple(diff[i] - d * u0[i] for i in range(3))
        norm = math.sqrt(sum(v * v for v in tang))
        if norm > 1e-12:
            return tuple(v / norm for v in tang)
    return None


def _ascending_node_unit(track_units):
    """Primer nodo ascendente (z: − → ≥0) de la trayectoria unitaria,
    refinado por bisección sobre slerp; None si no hay cruce."""
    return _equator_crossing_unit(track_units, True)


def _head_altitude_speed(track_units, radii_m, step_s,
                         earth_radius_m=6371000.0):
    """(altitud_km, velocidad-cuerda_km/s) de la cabeza; la velocidad
    es la cuerda entre las dos primeras muestras dividida por el paso
    (None si no hay paso conocido o menos de 2 muestras)."""
    if not track_units or not radii_m:
        return None
    alt_km = (radii_m[0] - earth_radius_m) / 1000.0
    if step_s is None or len(track_units) < 2:
        return (alt_km, None)
    p0 = [track_units[0][i] * radii_m[0] for i in range(3)]
    p1 = [track_units[1][i] * radii_m[1] for i in range(3)]
    chord = math.sqrt(sum((p1[i] - p0[i]) ** 2 for i in range(3)))
    return (alt_km, chord / step_s / 1000.0)


def _equator_crossing_unit(track_units, ascending=True):
    """Primer cruce ecuatorial ascendente (z: −→≥0) o descendente
    (z: +→≤0), refinado por bisección sobre slerp; None si no hay."""
    for i in range(len(track_units) - 1):
        z0, z1 = track_units[i][2], track_units[i + 1][2]
        crosses = (z0 < 0.0 <= z1) if ascending else (z0 > 0.0 >= z1)
        if not crosses:
            continue
        lo_f, hi_f = 0.0, 1.0
        for _ in range(80):
            mid = 0.5 * (lo_f + hi_f)
            zm = _slerp_unit(track_units[i], track_units[i + 1], mid)[2]
            if ascending:
                if zm < 0:
                    lo_f = mid
                else:
                    hi_f = mid
            else:
                if zm > 0:
                    lo_f = mid
                else:
                    hi_f = mid
        return _slerp_unit(track_units[i], track_units[i + 1],
                           0.5 * (lo_f + hi_f))
    return None


def _vertex_latitude(track_units):
    """Latitud extrema (vértice) de la trayectoria: muestra de máximo
    |z| refinada por búsqueda ternaria sobre slerp entre sus vecinos.
    Devuelve (punto, latitud_grados) o None sin muestras."""
    if not track_units:
        return None
    m = max(range(len(track_units)), key=lambda i: abs(track_units[i][2]))
    if m == 0 or m == len(track_units) - 1:
        pt = track_units[m]
        return pt, math.degrees(math.asin(max(-1.0, min(1.0, pt[2]))))
    sign = 1.0 if track_units[m][2] >= 0 else -1.0
    lo_f, hi_f = 0.0, 1.0
    for _ in range(80):
        f1 = lo_f + (hi_f - lo_f) / 3.0
        f2 = hi_f - (hi_f - lo_f) / 3.0
        z1 = _slerp_unit(track_units[m - 1], track_units[m + 1], f1)[2] * sign
        z2 = _slerp_unit(track_units[m - 1], track_units[m + 1], f2)[2] * sign
        if z1 < z2:
            lo_f = f1
        else:
            hi_f = f2
    pt = _slerp_unit(track_units[m - 1], track_units[m + 1],
                     0.5 * (lo_f + hi_f))
    return pt, math.degrees(math.asin(max(-1.0, min(1.0, pt[2]))))


def _orbit_period_s(track_units, sample_step_s):
    """Periodo estimado desde el paso angular medio entre muestras
    consecutivas (None sin paso o con <2 muestras)."""
    if sample_step_s is None or len(track_units) < 2:
        return None
    angles = []
    for a, b in zip(track_units, track_units[1:]):
        angles.append(math.acos(max(-1.0, min(1.0, _angular_cos(a, b)))))
    mean_angle = sum(angles) / len(angles)
    if mean_angle <= 0:
        return None
    return 2.0 * math.pi * sample_step_s / mean_angle


def _node_basis(track_units):
    """(nodo ascendente, e2 prograde en el plano orbital) o None.
    e2 sale de la componente en el plano de la diferencia del par de
    muestras que cruza el nodo (orientación prograde, no especular)."""
    node = _ascending_node_unit(track_units)
    if node is None or not track_units:
        return None
    pair = None
    for i in range(len(track_units) - 1):
        if track_units[i][2] < 0.0 <= track_units[i + 1][2]:
            pair = i
            break
    if pair is None:
        return None
    diff = tuple(track_units[pair + 1][i] - track_units[pair][i]
                 for i in range(3))
    d = sum(diff[i] * node[i] for i in range(3))
    cand = tuple(diff[i] - d * node[i] for i in range(3))
    norm = math.sqrt(sum(v * v for v in cand))
    if norm <= 1e-12:
        return None
    return node, tuple(v / norm for v in cand)


def _argument_of_latitude(track_units):
    """Argumento de latitud de la cabeza (grados [0,360)) desde el nodo
    ascendente dentro del plano orbital; None sin nodo o sin plano."""
    basis = _node_basis(track_units)
    if basis is None:
        return None
    node, e2 = basis
    head = track_units[0]
    return math.degrees(math.atan2(_angular_cos(head, e2),
                                   _angular_cos(head, node))) % 360.0


def _perigee_angles_deg(track_units, radii_m):
    """(ω, ν) en grados [0, 360) estimados desde las muestras: ω desde
    el nodo ascendente hasta la muestra de radio mínimo (perigeo por
    muestras) y ν desde ahí hasta la cabeza, prograde en el plano
    (ν con la perpendicular n×p). Identidad algebraica: ω+ν ≡ u.
    None sin base/normal o con radios desalineados."""
    if not track_units or len(radii_m) < len(track_units):
        return None
    basis = _node_basis(track_units)
    normal = _orbit_normal(track_units)
    if basis is None or normal is None:
        return None
    node, e2 = basis
    p = track_units[min(range(len(track_units)),
                        key=lambda k: radii_m[k])]
    omega = math.degrees(math.atan2(_angular_cos(p, e2),
                                    _angular_cos(p, node))) % 360.0
    q = (normal[1] * p[2] - normal[2] * p[1],
         normal[2] * p[0] - normal[0] * p[2],
         normal[0] * p[1] - normal[1] * p[0])
    head = track_units[0]
    nu = math.degrees(math.atan2(_angular_cos(head, q),
                                 _angular_cos(head, p))) % 360.0
    return (omega, nu)


def _orbit_normal(track_units):
    """Normal del plano orbital (primer par no colineal, orientada al
    movimiento), o None sin par válido."""
    for i in range(len(track_units) - 1):
        a, b = track_units[i], track_units[i + 1]
        c = (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2],
             a[0] * b[1] - a[1] * b[0])
        norm = math.sqrt(sum(v * v for v in c))
        if norm > 1e-12:
            return tuple(v / norm for v in c)
    return None


def _inclination_deg(track_units):
    """Inclinación del plano orbital en grados [0, 180], o None."""
    normal = _orbit_normal(track_units)
    if normal is None:
        return None
    return math.degrees(math.acos(max(-1.0, min(1.0, normal[2]))))


def _altitude_extremes(radii_m, earth_radius_m=6371000.0):
    """(perigeo_km, apogeo_km, excentricidad) desde los radios de la
    trayectoria: e = (rmax−rmin)/(rmax+rmin); None sin muestras."""
    if not radii_m:
        return None
    rmin, rmax = min(radii_m), max(radii_m)
    ecc = (rmax - rmin) / (rmax + rmin) if (rmax + rmin) > 0 else 0.0
    return ((rmin - earth_radius_m) / 1000.0,
            (rmax - earth_radius_m) / 1000.0, ecc)



def _beta_angle_deg(sun_dir, track_units):
    """Ángulo beta orbital en grados: asin(n·s) con n la normal del
    plano orientada al movimiento y s el Sol unitario (positivo con
    el Sol al norte del plano); None sin plano o sin Sol."""
    normal = _orbit_normal(track_units)
    if normal is None:
        return None
    norm_s = math.sqrt(sum(v * v for v in sun_dir))
    if norm_s <= 0:
        return None
    d = sum(normal[i] * sun_dir[i] for i in range(3)) / norm_s
    return math.degrees(math.asin(max(-1.0, min(1.0, d))))


def _raan_deg(track_units):
    """Ascensión recta del nodo ascendente, atan2(ny, nx) en [0, 360);
    None sin cruce ascendente."""
    node = _ascending_node_unit(track_units)
    if node is None:
        return None
    return math.degrees(math.atan2(node[1], node[0])) % 360.0


def _station_range_km(station_unit, u, radius_m,
                      earth_radius_m=6371000.0):
    """Alcance inclinado (km) entre la estación (unidad × R) y el
    satélite (unidad × r): |r·u − R·s|."""
    return math.sqrt(sum((u[i] * radius_m
                          - station_unit[i] * earth_radius_m) ** 2
                         for i in range(3))) / 1000.0





def _station_range_components_km(station_unit, u, radius_m,
                                 earth_radius_m=6371000.0):
    """(norte, este) del vector alcance en km (base norte/east de la
    estación); None con la estación en un polo (norte indefinido)."""
    s = station_unit
    nz = tuple((1.0 if i == 2 else 0.0) - s[2] * s[i] for i in range(3))
    nn = math.sqrt(sum(v * v for v in nz))
    if nn <= 1e-12:
        return None
    north = tuple(v / nn for v in nz)
    east = (north[1] * s[2] - north[2] * s[1],
            north[2] * s[0] - north[0] * s[2],
            north[0] * s[1] - north[1] * s[0])
    rng = tuple(u[i] * radius_m - s[i] * earth_radius_m for i in range(3))
    rn = sum(rng[i] * north[i] for i in range(3))
    re_ = sum(rng[i] * east[i] for i in range(3))
    return (rn / 1000.0, re_ / 1000.0)


def _station_north_range_km(station_unit, u, radius_m,
                            earth_radius_m=6371000.0):
    """Componente norte del alcance (km, con signo); None en un polo."""
    comp = _station_range_components_km(station_unit, u, radius_m,
                                        earth_radius_m)
    return None if comp is None else comp[0]


def _station_east_range_km(station_unit, u, radius_m,
                           earth_radius_m=6371000.0):
    """Componente este del alcance (km, con signo); None en un polo."""
    comp = _station_range_components_km(station_unit, u, radius_m,
                                        earth_radius_m)
    return None if comp is None else comp[1]
def _station_azimuth_deg(station_unit, u, radius_m,
                         earth_radius_m=6371000.0):
    """Acimut (grados [0, 360), desde el norte en sentido horario) del
    satélite visto desde la estación; None en el cenit (componente
    horizontal nula) o con la estación en un polo (norte indefinido)."""
    comp = _station_range_components_km(station_unit, u, radius_m,
                                        earth_radius_m)
    if comp is None:
        return None
    rn, re_ = comp[0] * 1000.0, comp[1] * 1000.0
    norm = _station_range_km(station_unit, u, radius_m,
                             earth_radius_m) * 1000.0
    if norm <= 0 or math.hypot(rn, re_) <= 1e-12 * norm:
        return None
    return math.degrees(math.atan2(re_, rn)) % 360.0


def _eclipse_margin_deg(u, radius_m, sun_dir,
                        earth_radius_m=6371000.0):
    """Margen angular (grados) al borde de la sombra cilíndrica:
    ρ−α con α=∠(u, −s) y ρ=asin(R/r). Positivo dentro de la sombra,
    negativo fuera; None con r≤0 o Sol nulo."""
    if radius_m <= 0:
        return None
    ns = math.sqrt(sum(v * v for v in sun_dir))
    if ns <= 0:
        return None
    d = sum(u[i] * -sun_dir[i] for i in range(3)) / ns
    alpha = math.degrees(math.acos(max(-1.0, min(1.0, d))))
    rho = math.degrees(math.asin(max(0.0, min(1.0,
                                              earth_radius_m / radius_m))))
    return rho - alpha



def _track_arc_length_km(track_units, radii_m):
    """Longitud (km) de la trayectoria por muestras: suma de las
    cuerdas |r_{i+1}u_{i+1} − r_i u_i| entre muestras consecutivas.
    None sin muestras o con radios desalineados; 0,0 con una."""
    if not track_units or len(radii_m) < len(track_units):
        return None
    total = 0.0
    for i in range(len(track_units) - 1):
        total += math.sqrt(sum(
            (track_units[i + 1][k] * radii_m[i + 1]
             - track_units[i][k] * radii_m[i]) ** 2
            for k in range(3)))
    return total / 1000.0


def _semimajor_axis_km(radii_m):
    """Semieje aproximado (km) desde los radios extremos por muestras:
    (rmin+rmax)/2; None sin muestras. Exacto si el perigeo y el
    apogeo están entre las muestras."""
    if not radii_m:
        return None
    return (min(radii_m) + max(radii_m)) / 2.0 / 1000.0



def _time_to_ascending_node_s(track_units, sample_step_s):
    """Segundos estimados hasta el próximo nodo ascendente suponiendo
    tasa angular media uniforme: ((360−u) mod 360)/360 · periodo.
    Estimación por muestras, no predicción de efemérides; None sin
    argumento de latitud o sin periodo."""
    u = _argument_of_latitude(track_units)
    period = _orbit_period_s(track_units, sample_step_s)
    if u is None or period is None:
        return None
    return ((360.0 - u) % 360.0) / 360.0 * period


def _head_angular_momentum_km2s(track_units, radii_m, sample_step_s):
    """|h| específico de la cabeza en km²/s desde la primera cuerda:
    |p0×p1|/Δt con p_i = r_i·u_i (Δt = paso de muestra conocido).
    None sin dos muestras/radios alineados o sin paso válido."""
    if (sample_step_s is None or sample_step_s <= 0
            or len(track_units) < 2 or len(radii_m) < 2):
        return None
    p0 = [track_units[0][i] * radii_m[0] for i in range(3)]
    p1 = [track_units[1][i] * radii_m[1] for i in range(3)]
    cx = p0[1] * p1[2] - p0[2] * p1[1]
    cy = p0[2] * p1[0] - p0[0] * p1[2]
    cz = p0[0] * p1[1] - p0[1] * p1[0]
    return math.sqrt(cx * cx + cy * cy + cz * cz) / sample_step_s / 1e6



def _eccentric_anomaly_from_nu_deg(nu_deg, ecc):
    """E (grados [0, 360)) desde ν y e:
    E=atan2(√(1−e²)·sinν, e+cosν)."""
    nu = math.radians(nu_deg)
    return math.degrees(math.atan2(
        math.sqrt(max(0.0, 1.0 - ecc * ecc)) * math.sin(nu),
        ecc + math.cos(nu))) % 360.0


def _mean_anomaly_from_nu_deg(nu_deg, ecc):
    """M (grados [0, 360)) desde ν y e: E=atan2(√(1−e²)·sinν, e+cosν)
    y M=E−e·sinE."""
    e_anom = math.radians(_eccentric_anomaly_from_nu_deg(nu_deg, ecc))
    return math.degrees(e_anom - ecc * math.sin(e_anom)) % 360.0


def _eccentric_anomaly_deg(track_units, radii_m):
    """Anomalía excéntrica de la cabeza (grados [0, 360)) desde ν por
    muestras y e por extremos; None si faltan los ángulos de
    perigeo o los radios."""
    pa = _perigee_angles_deg(track_units, radii_m)
    ext = _altitude_extremes(radii_m)
    if pa is None or ext is None:
        return None
    return _eccentric_anomaly_from_nu_deg(pa[1], ext[2])


def _mean_anomaly_deg(track_units, radii_m):
    """Anomalía media de la cabeza (grados [0, 360)) desde ν por
    muestras y e por extremos: E=atan2(√(1−e²)·sinν, e+cosν) y
    M=E−e·sinE. None si faltan los ángulos de perigeo o los radios."""
    pa = _perigee_angles_deg(track_units, radii_m)
    ext = _altitude_extremes(radii_m)
    if pa is None or ext is None:
        return None
    return _mean_anomaly_from_nu_deg(pa[1], ext[2])


def _mean_anomaly_rate_deg_s(track_units, radii_m, sample_step_s):
    """Tasa de anomalía media (°/s) por diferencia finita entre las
    dos primeras muestras, con el perigeo por muestras, la normal y
    e por extremos fijos (wrap a [−180, 180) en la diferencia de M).
    None sin dos muestras alineadas, sin normal/extremos o sin
    paso válido."""
    if (sample_step_s is None or sample_step_s <= 0
            or len(track_units) < 2 or len(radii_m) < 2):
        return None
    normal = _orbit_normal(track_units)
    ext = _altitude_extremes(radii_m)
    if normal is None or ext is None:
        return None
    n = min(len(track_units), len(radii_m))
    p = track_units[min(range(n), key=lambda k: radii_m[k])]
    q = (normal[1] * p[2] - normal[2] * p[1],
         normal[2] * p[0] - normal[0] * p[2],
         normal[0] * p[1] - normal[1] * p[0])

    def nu(u):
        return math.degrees(math.atan2(_angular_cos(u, q),
                                       _angular_cos(u, p))) % 360.0

    m0 = _mean_anomaly_from_nu_deg(nu(track_units[0]), ext[2])
    m1 = _mean_anomaly_from_nu_deg(nu(track_units[1]), ext[2])
    d = (m1 - m0 + 540.0) % 360.0 - 180.0
    return d / sample_step_s



def _revolutions_per_day(track_units, sample_step_s):
    """Revoluciones por día desde el periodo medio por muestras:
    86400/periodo; None sin periodo."""
    period = _orbit_period_s(track_units, sample_step_s)
    if period is None:
        return None
    return 86400.0 / period


def _time_since_perigee_s(track_units, radii_m, sample_step_s):
    """Segundos estimados desde el último perigeo suponiendo tasa
    angular media uniforme: (M mod 360)/360 · periodo. Estimación
    por muestras; None sin anomalía media o sin periodo."""
    mean_anom = _mean_anomaly_deg(track_units, radii_m)
    period = _orbit_period_s(track_units, sample_step_s)
    if mean_anom is None or period is None:
        return None
    return (mean_anom % 360.0) / 360.0 * period



def _time_to_descending_node_s(track_units, sample_step_s):
    """Segundos estimados hasta el próximo nodo descendente con
    tasa angular media uniforme: ((180−u) mod 360)/360 · periodo.
    Estimación por muestras; None sin argumento de latitud o
    sin periodo."""
    u = _argument_of_latitude(track_units)
    period = _orbit_period_s(track_units, sample_step_s)
    if u is None or period is None:
        return None
    return ((180.0 - u) % 360.0) / 360.0 * period


def _time_to_perigee_s(track_units, radii_m, sample_step_s):
    """Segundos estimados hasta el próximo perigeo: (periodo −
    tiempo desde el último perigeo) mod periodo, con la misma
    estimación por muestras; None si falta alguno de los dos."""
    since = _time_since_perigee_s(track_units, radii_m, sample_step_s)
    period = _orbit_period_s(track_units, sample_step_s)
    if since is None or period is None:
        return None
    return (period - since) % period



def _time_to_apogee_s(track_units, radii_m, sample_step_s):
    """Segundos estimados hasta el próximo apogeo con tasa angular
    media uniforme: ((180−M) mod 360)/360 · periodo. Estimación por
    muestras; None sin anomalía media o sin periodo."""
    mean_anom = _mean_anomaly_deg(track_units, radii_m)
    period = _orbit_period_s(track_units, sample_step_s)
    if mean_anom is None or period is None:
        return None
    return ((180.0 - mean_anom) % 360.0) / 360.0 * period


def _time_since_apogee_s(track_units, radii_m, sample_step_s):
    """Segundos estimados desde el último apogeo con tasa angular
    media uniforme: ((M−180) mod 360)/360 · periodo. Estimación por
    muestras; None sin anomalía media o sin periodo."""
    mean_anom = _mean_anomaly_deg(track_units, radii_m)
    period = _orbit_period_s(track_units, sample_step_s)
    if mean_anom is None or period is None:
        return None
    return ((mean_anom - 180.0) % 360.0) / 360.0 * period



def _flight_path_angle_deg(track_units, radii_m):
    """Ángulo de vuelo por cuerda (grados) de la primera muestra:
    asin((v·u0)/|v|) con v=p1−p0 la cuerda del primer intervalo.
    Es la dirección media del intervalo (en circular constante
    vale −Δ/2, no la instantánea 0); None sin dos muestras
    alineadas o con cuerda nula."""
    if len(track_units) < 2 or len(radii_m) < 2:
        return None
    p0 = [track_units[0][i] * radii_m[0] for i in range(3)]
    p1 = [track_units[1][i] * radii_m[1] for i in range(3)]
    v = [p1[i] - p0[i] for i in range(3)]
    norm = math.sqrt(sum(x * x for x in v))
    if norm <= 0:
        return None
    d = sum(v[i] * track_units[0][i] for i in range(3)) / norm
    return math.degrees(math.asin(max(-1.0, min(1.0, d))))


def _subsolar_label(sun_dir):
    """Lat/lon del punto subsolar (dirección solar normalizada);
    None con Sol nulo."""
    norm = math.sqrt(sum(v * v for v in sun_dir))
    if norm <= 0:
        return None
    return _subpoint_label(tuple(v / norm for v in sun_dir))



def _head_radial_transverse_km_s(track_units, radii_m, sample_step_s):
    """(v_r, v_t) en km/s por cuerda del primer intervalo: componentes
    de v=p1−p0 paralela/perpendicular a u0 divididas por el paso.
    Dirección media del intervalo, como el ángulo de vuelo por
    cuerda; None sin dos muestras/radios o sin paso válido."""
    if (sample_step_s is None or sample_step_s <= 0
            or len(track_units) < 2 or len(radii_m) < 2):
        return None
    p0 = [track_units[0][i] * radii_m[0] for i in range(3)]
    p1 = [track_units[1][i] * radii_m[1] for i in range(3)]
    v = [p1[i] - p0[i] for i in range(3)]
    dot = sum(v[i] * track_units[0][i] for i in range(3))
    norm2 = sum(x * x for x in v)
    vt2 = max(0.0, norm2 - dot * dot)
    return (dot / sample_step_s / 1000.0,
            math.sqrt(vt2) / sample_step_s / 1000.0)



def _station_range_rate_km_s(station_unit, track_units, radii_m,
                             sample_step_s):
    """Velocidad radial GS media (km/s) del primer intervalo por
    muestras: (alcance1−alcance0)/Δt con alcances inclinados de las
    dos primeras muestras. None sin dos muestras/radios alineados
    o sin paso válido."""
    if (sample_step_s is None or sample_step_s <= 0
            or len(track_units) < 2 or len(radii_m) < 2):
        return None
    r0 = _station_range_km(station_unit, track_units[0], radii_m[0])
    r1 = _station_range_km(station_unit, track_units[1], radii_m[1])
    return (r1 - r0) / sample_step_s



def _earth_angular_radius_deg(radius_m, earth_radius_m=6371000.0):
    """Radio angular aparente de la Tierra desde el satélite (grados):
    asin(R/r); None con r≤0."""
    if radius_m <= 0:
        return None
    return math.degrees(math.asin(max(0.0, min(1.0,
                                              earth_radius_m / radius_m))))


def _satellite_sun_elevation_deg(u, sun_dir):
    """Elevación del Sol sobre el horizonte local de la muestra
    (grados): asin(u·s) con s unitario; None con Sol nulo."""
    ns = math.sqrt(sum(v * v for v in sun_dir))
    if ns <= 0:
        return None
    d = sum(u[i] * sun_dir[i] for i in range(3)) / ns
    return math.degrees(math.asin(max(-1.0, min(1.0, d))))



def _subpoint_rates_deg_s(track_units, sample_step_s):
    """(dlat/dt, dlon/dt) del subpunto en °/s entre las dos primeras
    muestras (diferencia finita hacia adelante; dlon con wrap a
    [−180, 180); sin sentido junto a los polos). None sin dos
    muestras o sin paso válido."""
    if (sample_step_s is None or sample_step_s <= 0
            or len(track_units) < 2):
        return None

    def latlon(u):
        lat = math.degrees(math.asin(max(-1.0, min(1.0, u[2]))))
        lon = math.degrees(math.atan2(u[1], u[0]))
        return lat, lon

    lat0, lon0 = latlon(track_units[0])
    lat1, lon1 = latlon(track_units[1])
    dlon = (lon1 - lon0 + 540.0) % 360.0 - 180.0
    return ((lat1 - lat0) / sample_step_s, dlon / sample_step_s)



def _kepler_period_s(radii_m, mu_km3_s2=398600.4418):
    """Periodo kepleriano (s) desde el semieje por muestras:
    2π√(a³/μ) con μ por defecto 398600,4418 km³/s² (el de los
    presets de μ de este panel). None sin semieje positivo o μ≤0."""
    sma_km = _semimajor_axis_km(radii_m)
    if sma_km is None or sma_km <= 0 or mu_km3_s2 <= 0:
        return None
    return 2.0 * math.pi * math.sqrt(sma_km ** 3 / mu_km3_s2)



def _vis_viva_speed_km_s(head_radius_m, radii_m,
                         mu_km3_s2=398600.4418):
    """Velocidad vis-viva (km/s) en la cabeza: √(μ(2/r−1/a)) con a
    el semieje por muestras y μ por defecto el de los presets del
    panel; None sin semieje válido o con radicando ≤0."""
    sma_km = _semimajor_axis_km(radii_m)
    if sma_km is None or sma_km <= 0 or mu_km3_s2 <= 0 \
            or head_radius_m <= 0:
        return None
    inside = mu_km3_s2 * (2.0 / (head_radius_m / 1000.0) - 1.0 / sma_km)
    if inside <= 0:
        return None
    return math.sqrt(inside)


def _specific_orbital_energy_km2s2(radii_m, mu_km3_s2=398600.4418):
    """Energía orbital específica (km²/s²) desde el semieje por
    muestras: −μ/(2a); None sin semieje positivo o con μ≤0."""
    sma_km = _semimajor_axis_km(radii_m)
    if sma_km is None or sma_km <= 0 or mu_km3_s2 <= 0:
        return None
    return -mu_km3_s2 / (2.0 * sma_km)



def _semilatus_rectum_km(track_units, radii_m, sample_step_s,
                        mu_km3_s2=398600.4418):
    """Semilato recto estimado (km): p=h²/μ con el |h| por cuerda de
    la primera muestra; en circular constante vale r·(sinΔ/Δ)² por
    el sesgo de cuerda de h (declarado). None sin |h| o con μ≤0."""
    h = _head_angular_momentum_km2s(track_units, radii_m, sample_step_s)
    if h is None or mu_km3_s2 <= 0:
        return None
    return h * h / mu_km3_s2



def _circular_speed_km_s(radius_m, mu_km3_s2=398600.4418):
    """Velocidad circular (km/s) a ese radio: √(μ/r) con r en km y
    μ por defecto el de los presets del panel; None con r≤0 o μ≤0."""
    if radius_m <= 0 or mu_km3_s2 <= 0:
        return None
    return math.sqrt(mu_km3_s2 / (radius_m / 1000.0))


def _escape_speed_km_s(radius_m, mu_km3_s2=398600.4418):
    """Velocidad de escape (km/s) a ese radio: √(2μ/r); None con
    r≤0 o μ≤0."""
    if radius_m <= 0 or mu_km3_s2 <= 0:
        return None
    return math.sqrt(2.0 * mu_km3_s2 / (radius_m / 1000.0))



def _semiminor_axis_km(radii_m):
    """Semieje menor (km) por muestras: a·√(1−e²) con a y e de los
    radios extremos; None sin radios."""
    sma_km = _semimajor_axis_km(radii_m)
    ext = _altitude_extremes(radii_m)
    if sma_km is None or ext is None:
        return None
    return sma_km * math.sqrt(max(0.0, 1.0 - ext[2] * ext[2]))


def _focus_offset_km(radii_m):
    """Desplazamiento focal (km) por muestras: c=a·e con a y e de
    los radios extremos; None sin radios."""
    sma_km = _semimajor_axis_km(radii_m)
    ext = _altitude_extremes(radii_m)
    if sma_km is None or ext is None:
        return None
    return sma_km * ext[2]



def _true_anomaly_rate_deg_s(track_units, radii_m, sample_step_s):
    """Tasa de anomalía verdadera (°/s) por diferencia finita entre
    las dos primeras muestras, con el perigeo por muestras (radio
    mínimo global) y la normal fijos: ν con base (p, n×p) y
    diferencia con wrap a [−180, 180). None sin dos muestras
    alineadas, sin normal o sin paso válido."""
    if (sample_step_s is None or sample_step_s <= 0
            or len(track_units) < 2 or len(radii_m) < 2):
        return None
    normal = _orbit_normal(track_units)
    if normal is None:
        return None
    n = min(len(track_units), len(radii_m))
    p = track_units[min(range(n), key=lambda k: radii_m[k])]
    q = (normal[1] * p[2] - normal[2] * p[1],
         normal[2] * p[0] - normal[0] * p[2],
         normal[0] * p[1] - normal[1] * p[0])

    def nu(u):
        return math.degrees(math.atan2(_angular_cos(u, q),
                                       _angular_cos(u, p))) % 360.0

    d = (nu(track_units[1]) - nu(track_units[0]) + 540.0) % 360.0 - 180.0
    return d / sample_step_s



def _eccentric_anomaly_rate_deg_s(track_units, radii_m, sample_step_s):
    """Tasa de anomalía excéntrica (°/s) por diferencia finita entre
    las dos primeras muestras, con el perigeo por muestras, la
    normal y e por extremos fijos (wrap a [−180, 180) en la
    diferencia de E). None sin dos muestras alineadas, sin
    normal/extremos o sin paso válido."""
    if (sample_step_s is None or sample_step_s <= 0
            or len(track_units) < 2 or len(radii_m) < 2):
        return None
    normal = _orbit_normal(track_units)
    ext = _altitude_extremes(radii_m)
    if normal is None or ext is None:
        return None
    n = min(len(track_units), len(radii_m))
    p = track_units[min(range(n), key=lambda k: radii_m[k])]
    q = (normal[1] * p[2] - normal[2] * p[1],
         normal[2] * p[0] - normal[0] * p[2],
         normal[0] * p[1] - normal[1] * p[0])

    def nu(u):
        return math.degrees(math.atan2(_angular_cos(u, q),
                                       _angular_cos(u, p))) % 360.0

    e0 = _eccentric_anomaly_from_nu_deg(nu(track_units[0]), ext[2])
    e1 = _eccentric_anomaly_from_nu_deg(nu(track_units[1]), ext[2])
    d = (e1 - e0 + 540.0) % 360.0 - 180.0
    return d / sample_step_s



def _argument_of_latitude_rate_deg_s(track_units, sample_step_s):
    """Tasa del argumento de latitud (°/s) por diferencia finita
    entre las dos primeras muestras, con la base nodal fija de la
    trayectoria completa y wrap a [−180, 180) en la diferencia.
    None sin dos muestras, sin base nodal o sin paso válido."""
    if (sample_step_s is None or sample_step_s <= 0
            or len(track_units) < 2):
        return None
    basis = _node_basis(track_units)
    if basis is None:
        return None
    node, e2 = basis

    def u_of(u):
        return math.degrees(math.atan2(_angular_cos(u, e2),
                                       _angular_cos(u, node))) % 360.0

    d = (u_of(track_units[1]) - u_of(track_units[0]) + 540.0) % 360.0 - 180.0
    return d / sample_step_s



def _station_azimuth_rate_deg_s(station_unit, track_units, radii_m,
                                sample_step_s):
    """Tasa de acimut GS (°/s) por diferencia finita entre las dos
    primeras muestras (wrap a [−180, 180) en la diferencia); None
    sin dos muestras/radios, sin paso válido o con acimut
    indefinido en alguna de las dos."""
    if (sample_step_s is None or sample_step_s <= 0
            or len(track_units) < 2 or len(radii_m) < 2):
        return None
    az0 = _station_azimuth_deg(station_unit, track_units[0], radii_m[0])
    az1 = _station_azimuth_deg(station_unit, track_units[1], radii_m[1])
    if az0 is None or az1 is None:
        return None
    d = (az1 - az0 + 540.0) % 360.0 - 180.0
    return d / sample_step_s



def _station_elevation_rate_deg_s(station_unit, track_units, radii_m,
                                  sample_step_s):
    """Tasa de elevación GS (°/s) por diferencia finita entre las
    dos primeras muestras; None sin dos muestras/radios alineados
    o sin paso válido."""
    if (sample_step_s is None or sample_step_s <= 0
            or len(track_units) < 2 or len(radii_m) < 2):
        return None
    el0 = _elevation_deg(station_unit, track_units[0], radii_m[0])
    el1 = _elevation_deg(station_unit, track_units[1], radii_m[1])
    return (el1 - el0) / sample_step_s



def _central_angle_deg(a, b):
    """Ángulo central (grados) entre dos direcciones unidad."""
    d = sum(a[i] * b[i] for i in range(3))
    return math.degrees(math.acos(max(-1.0, min(1.0, d))))


def _horizon_margin_deg(station_unit, u, radius_m,
                        earth_radius_m=6371000.0):
    """Margen al horizonte geométrico (grados): ψ_hor−ψ con
    ψ_hor=acos(R/r) y ψ el ángulo central estación-cabeza.
    Positivo sobre el horizonte; None con r≤0."""
    if radius_m <= 0:
        return None
    psi_hor = math.degrees(math.acos(max(0.0, min(1.0,
                                                  earth_radius_m / radius_m))))
    return psi_hor - _central_angle_deg(station_unit, u)



def _central_angle_rate_deg_s(station_unit, track_units, sample_step_s):
    """Tasa del ángulo central GS (°/s) por diferencia finita entre
    las dos primeras muestras; None sin dos muestras o sin paso
    válido."""
    if sample_step_s is None or sample_step_s <= 0 or len(track_units) < 2:
        return None
    d = (_central_angle_deg(station_unit, track_units[1])
         - _central_angle_deg(station_unit, track_units[0]))
    return d / sample_step_s


def _horizon_margin_rate_deg_s(station_unit, track_units, radii_m,
                               sample_step_s):
    """Tasa del margen al horizonte (°/s) por diferencia finita
    entre las dos primeras muestras (cada una con su radio); None
    sin dos muestras/radios alineados o sin paso válido."""
    if (sample_step_s is None or sample_step_s <= 0
            or len(track_units) < 2 or len(radii_m) < 2):
        return None
    m0 = _horizon_margin_deg(station_unit, track_units[0], radii_m[0])
    m1 = _horizon_margin_deg(station_unit, track_units[1], radii_m[1])
    if m0 is None or m1 is None:
        return None
    return (m1 - m0) / sample_step_s



def _station_horizontal_distance_km(station_unit, u, radius_m,
                                    earth_radius_m=6371000.0):
    """Distancia horizontal (km) estación-cabeza: norma de las
    componentes norte/este del vector alcance (0 en el cenit);
    None con la estación en un polo (norte indefinido)."""
    comp = _station_range_components_km(station_unit, u, radius_m,
                                        earth_radius_m)
    if comp is None:
        return None
    return math.hypot(comp[0], comp[1])


def _station_zenith_angle_deg(station_unit, u, radius_m,
                              earth_radius_m=6371000.0):
    """Ángulo cenital (grados) de la cabeza desde la estación:
    90° − elevación."""
    return 90.0 - _elevation_deg(station_unit, u, radius_m,
                                 earth_radius_m)



def _station_vertical_range_km(station_unit, u, radius_m,
                               earth_radius_m=6371000.0):
    """Componente vertical del alcance (km) a lo largo de la
    vertical local de la estación: (r·(u·s) − R)/1000. Cero a la
    altura de la estación; negativa bajo su plano tangente."""
    d = sum(u[i] * station_unit[i] for i in range(3))
    return (radius_m * d - earth_radius_m) / 1000.0



def _station_north_rate_km_s(station_unit, track_units, radii_m,
                             sample_step_s):
    """Tasa de la componente norte del alcance (km/s) por
    diferencia finita entre las dos primeras muestras; None sin
    dos muestras/radios, sin paso válido o en un polo."""
    if (sample_step_s is None or sample_step_s <= 0
            or len(track_units) < 2 or len(radii_m) < 2):
        return None
    c0 = _station_range_components_km(station_unit, track_units[0],
                                      radii_m[0])
    c1 = _station_range_components_km(station_unit, track_units[1],
                                      radii_m[1])
    if c0 is None or c1 is None:
        return None
    return (c1[0] - c0[0]) / sample_step_s


def _station_east_rate_km_s(station_unit, track_units, radii_m,
                            sample_step_s):
    """Tasa de la componente este del alcance (km/s) por
    diferencia finita entre las dos primeras muestras; None sin
    dos muestras/radios, sin paso válido o en un polo."""
    if (sample_step_s is None or sample_step_s <= 0
            or len(track_units) < 2 or len(radii_m) < 2):
        return None
    c0 = _station_range_components_km(station_unit, track_units[0],
                                      radii_m[0])
    c1 = _station_range_components_km(station_unit, track_units[1],
                                      radii_m[1])
    if c0 is None or c1 is None:
        return None
    return (c1[1] - c0[1]) / sample_step_s



def _station_vertical_rate_km_s(station_unit, track_units, radii_m,
                                sample_step_s):
    """Tasa de la componente vertical del alcance (km/s) por
    diferencia finita entre las dos primeras muestras; None sin
    dos muestras/radios alineados o sin paso válido."""
    if (sample_step_s is None or sample_step_s <= 0
            or len(track_units) < 2 or len(radii_m) < 2):
        return None
    v0 = _station_vertical_range_km(station_unit, track_units[0],
                                    radii_m[0])
    v1 = _station_vertical_range_km(station_unit, track_units[1],
                                    radii_m[1])
    return (v1 - v0) / sample_step_s



def _subpoint_ground_speed_km_s(track_units, sample_step_s,
                                earth_radius_m=6371000.0):
    """Velocidad superficial del subpunto (km/s) por cuerda
    esférica entre las dos primeras muestras: |u1−u0|·R/Δt.
    None sin dos muestras o sin paso válido."""
    if sample_step_s is None or sample_step_s <= 0 or len(track_units) < 2:
        return None
    chord = math.sqrt(sum((track_units[1][i] - track_units[0][i]) ** 2
                          for i in range(3)))
    return chord * earth_radius_m / sample_step_s / 1000.0



def _subpoint_angular_speed_deg_s(track_units, sample_step_s):
    """Velocidad angular del subpunto (°/s) entre las dos primeras
    muestras: ángulo central/Δt; None sin dos muestras o sin
    paso válido."""
    if sample_step_s is None or sample_step_s <= 0 or len(track_units) < 2:
        return None
    return _central_angle_deg(track_units[0],
                              track_units[1]) / sample_step_s


def _subpoint_arc_length_km(track_units, earth_radius_m=6371000.0):
    """Longitud de arco (km) del subpunto entre las dos primeras
    muestras: R·ángulo central en radianes; None sin dos muestras."""
    if len(track_units) < 2:
        return None
    return math.radians(_central_angle_deg(track_units[0],
                                           track_units[1])) \
        * earth_radius_m / 1000.0



def _subpoint_total_angle_deg(track_units):
    """Recorrido angular total del subpunto (grados): suma de los
    ángulos centrales entre muestras consecutivas; None sin dos
    muestras."""
    if len(track_units) < 2:
        return None
    return sum(_central_angle_deg(track_units[i], track_units[i + 1])
               for i in range(len(track_units) - 1))


def _subpoint_total_arc_km(track_units, earth_radius_m=6371000.0):
    """Arco total del subpunto (km): R × recorrido angular total
    en radianes; None sin dos muestras."""
    total_deg = _subpoint_total_angle_deg(track_units)
    if total_deg is None:
        return None
    return math.radians(total_deg) * earth_radius_m / 1000.0



def _orbit_normal_ra_dec_deg(track_units):
    """(RA, Dec) en grados de la normal del plano orbital (momento
    angular unitario): RA=atan2(ny,nx) en [0,360) o None en los
    polos (|nz|≈1), Dec=asin(nz); None sin normal."""
    normal = _orbit_normal(track_units)
    if normal is None:
        return None
    dec = math.degrees(math.asin(max(-1.0, min(1.0, normal[2]))))
    if abs(normal[2]) >= 1.0 - 1e-12:
        return (None, dec)
    ra = math.degrees(math.atan2(normal[1], normal[0])) % 360.0
    return (ra, dec)



def _orbit_fraction_completed(track_units):
    """Fracción orbital cubierta por las muestras: recorrido
    angular total/360; None sin dos muestras."""
    total = _subpoint_total_angle_deg(track_units)
    if total is None:
        return None
    return total / 360.0


def _track_time_span_s(track_units, sample_step_s):
    """Span temporal (s) de la trayectoria de muestras:
    (n−1)·paso; None sin dos muestras o sin paso válido."""
    if (sample_step_s is None or sample_step_s <= 0
            or len(track_units) < 2):
        return None
    return (len(track_units) - 1) * sample_step_s



def _angular_momentum_vector_km2s(track_units, radii_m, sample_step_s):
    """Vector momento angular específico (km²/s) de la primera
    cuerda: (p0×p1)/Δt con p_i = r_i·u_i en km; None sin dos
    muestras/radios alineados o sin paso válido."""
    if (sample_step_s is None or sample_step_s <= 0
            or len(track_units) < 2 or len(radii_m) < 2):
        return None
    p0 = [track_units[0][i] * radii_m[0] / 1000.0 for i in range(3)]
    p1 = [track_units[1][i] * radii_m[1] / 1000.0 for i in range(3)]
    return ((p0[1] * p1[2] - p0[2] * p1[1]) / sample_step_s,
            (p0[2] * p1[0] - p0[0] * p1[2]) / sample_step_s,
            (p0[0] * p1[1] - p0[1] * p1[0]) / sample_step_s)



def _velocity_vector_km_s(track_units, radii_m, sample_step_s):
    """Vector velocidad por cuerda (km/s) del primer intervalo:
    (p1−p0)/Δt con p_i = r_i·u_i en km; None sin dos
    muestras/radios alineados o sin paso válido."""
    if (sample_step_s is None or sample_step_s <= 0
            or len(track_units) < 2 or len(radii_m) < 2):
        return None
    p0 = [track_units[0][i] * radii_m[0] / 1000.0 for i in range(3)]
    p1 = [track_units[1][i] * radii_m[1] / 1000.0 for i in range(3)]
    return tuple((p1[i] - p0[i]) / sample_step_s for i in range(3))



def _specific_kinetic_energy_km2s2(track_units, radii_m, sample_step_s):
    """Energía cinética específica (km²/s²) por cuerda: |v|²/2 con
    v el vector velocidad del primer intervalo; None sin v."""
    v = _velocity_vector_km_s(track_units, radii_m, sample_step_s)
    if v is None:
        return None
    return sum(x * x for x in v) / 2.0


def _specific_potential_energy_km2s2(radius_m, mu_km3_s2=398600.4418):
    """Energía potencial específica (km²/s²): −μ/r con μ por
    defecto el de los presets del panel; None con r≤0 o μ≤0."""
    if radius_m <= 0 or mu_km3_s2 <= 0:
        return None
    return -mu_km3_s2 / (radius_m / 1000.0)



def _total_specific_energy_km2s2(track_units, radii_m, sample_step_s,
                                 mu_km3_s2=398600.4418):
    """Energía específica total (km²/s²) de la cabeza: cinética por
    cuerda del primer intervalo + potencial −μ/r en la cabeza;
    None si falta alguna de las dos."""
    ke = _specific_kinetic_energy_km2s2(track_units, radii_m,
                                        sample_step_s)
    if ke is None or not radii_m:
        return None
    pe = _specific_potential_energy_km2s2(radii_m[0], mu_km3_s2)
    if pe is None:
        return None
    return ke + pe



def _eclipse_margin_rate_deg_s(track_units, radii_m, sun_dir,
                              sample_step_s):
    """Tasa del margen de eclipse (°/s) por diferencia finita
    entre las dos primeras muestras; None sin dos muestras/radios
    alineados o sin paso válido."""
    if (sample_step_s is None or sample_step_s <= 0
            or len(track_units) < 2 or len(radii_m) < 2):
        return None
    m0 = _eclipse_margin_deg(track_units[0], radii_m[0], sun_dir)
    m1 = _eclipse_margin_deg(track_units[1], radii_m[1], sun_dir)
    if m0 is None or m1 is None:
        return None
    return (m1 - m0) / sample_step_s


def _time_to_eclipse_entry_s(track_units, radii_m, sun_dir,
                             sample_step_s):
    """Segundos estimados hasta entrar en sombra por extrapolación
    lineal del margen (aproximación declarada): 0,0 si ya está en
    sombra; None si no se acerca (tasa ≤0 fuera de sombra) o sin
    datos válidos."""
    if (sample_step_s is None or sample_step_s <= 0
            or len(track_units) < 2 or len(radii_m) < 2):
        return None
    m0 = _eclipse_margin_deg(track_units[0], radii_m[0], sun_dir)
    rate = _eclipse_margin_rate_deg_s(track_units, radii_m, sun_dir,
                                      sample_step_s)
    if m0 is None or rate is None:
        return None
    if m0 >= 0:
        return 0.0
    if rate <= 0:
        return None
    return -m0 / rate



def _time_to_eclipse_exit_s(track_units, radii_m, sun_dir,
                            sample_step_s):
    """Segundos estimados hasta salir de sombra por extrapolación
    lineal del margen (aproximación declarada): 0,0 si ya está
    fuera de sombra; None si no se aleja (tasa ≥0 en sombra) o sin
    datos válidos."""
    if (sample_step_s is None or sample_step_s <= 0
            or len(track_units) < 2 or len(radii_m) < 2):
        return None
    m0 = _eclipse_margin_deg(track_units[0], radii_m[0], sun_dir)
    rate = _eclipse_margin_rate_deg_s(track_units, radii_m, sun_dir,
                                      sample_step_s)
    if m0 is None or rate is None:
        return None
    if m0 < 0:
        return 0.0
    if rate >= 0:
        return None
    return -m0 / rate



def _mean_motion_rad_s_kepler(radii_m, mu_km3_s2=398600.4418):
    """Movimiento medio kepleriano (rad/s): √(μ/a³) con a el
    semieje por muestras y μ por defecto el de los presets del
    panel; None sin semieje positivo o con μ≤0."""
    sma_km = _semimajor_axis_km(radii_m)
    if sma_km is None or sma_km <= 0 or mu_km3_s2 <= 0:
        return None
    return math.sqrt(mu_km3_s2 / sma_km ** 3)


def _mean_motion_deg_s_kepler(radii_m, mu_km3_s2=398600.4418):
    """Movimiento medio kepleriano en °/s; None sin movimiento
    medio en rad/s."""
    rad_s = _mean_motion_rad_s_kepler(radii_m, mu_km3_s2)
    if rad_s is None:
        return None
    return math.degrees(rad_s)



def _kepler_to_sample_period_ratio(track_units, radii_m, sample_step_s):
    """Razón periodo Kepler/periodo por muestras (adimensional):
    1,0 si ambas vías concuerdan; None si falta alguna."""
    t_kep = _kepler_period_s(radii_m)
    t_samp = _orbit_period_s(track_units, sample_step_s)
    if t_kep is None or t_samp is None or t_samp <= 0:
        return None
    return t_kep / t_samp



def _mean_motion_deg_s_sample(track_units, sample_step_s):
    """Movimiento medio por muestras (°/s): 360/periodo muestral;
    None sin periodo por muestras."""
    period = _orbit_period_s(track_units, sample_step_s)
    if period is None:
        return None
    return 360.0 / period


def _solar_zenith_angle_deg(u, sun_dir):
    """Cenit solar en la muestra (grados): ángulo entre la
    dirección de la muestra y el Sol; None con Sol nulo."""
    ns = math.sqrt(sum(v * v for v in sun_dir))
    if ns <= 0:
        return None
    d = sum(u[i] * sun_dir[i] for i in range(3)) / ns
    return math.degrees(math.acos(max(-1.0, min(1.0, d))))



def _position_vector_km(u, radius_m):
    """Vector posición (km) de una muestra: r·u/1000."""
    return tuple(u[i] * radius_m / 1000.0 for i in range(3))


def _range_vector_km(station_unit, u, radius_m,
                     earth_radius_m=6371000.0):
    """Vector alcance (km) estación→muestra:
    r·u − R·s (todo en km)."""
    return tuple((u[i] * radius_m - station_unit[i] * earth_radius_m)
                 / 1000.0 for i in range(3))



def _station_direction_from_head(station_unit, u, radius_m,
                                 earth_radius_m=6371000.0):
    """Dirección unitaria cabeza→estación: (R·s−r·u)/|R·s−r·u|;
    None si el vector es nulo (satélite en el punto de la
    estación)."""
    v = [station_unit[i] * earth_radius_m - u[i] * radius_m
         for i in range(3)]
    norm = math.sqrt(sum(x * x for x in v))
    if norm <= 0:
        return None
    return tuple(x / norm for x in v)



def _station_direction_rate(station_unit, track_units, radii_m,
                            sample_step_s):
    """Tasa de la dirección a la estación (1/s) por diferencia
    finita entre las dos primeras muestras; None sin dos
    muestras/radios, sin paso válido o con dirección indefinida
    en alguna de las dos."""
    if (sample_step_s is None or sample_step_s <= 0
            or len(track_units) < 2 or len(radii_m) < 2):
        return None
    d0 = _station_direction_from_head(station_unit, track_units[0],
                                      radii_m[0])
    d1 = _station_direction_from_head(station_unit, track_units[1],
                                      radii_m[1])
    if d0 is None or d1 is None:
        return None
    return tuple((d1[i] - d0[i]) / sample_step_s for i in range(3))



def _range_vector_rate_km_s(station_unit, track_units, radii_m,
                            sample_step_s):
    """Tasa del vector alcance (km/s) por diferencia finita entre
    las dos primeras muestras; None sin dos muestras/radios
    alineados o sin paso válido. Con la estación fija en el marco
    coincide con el vector velocidad por cuerda."""
    if (sample_step_s is None or sample_step_s <= 0
            or len(track_units) < 2 or len(radii_m) < 2):
        return None
    r0 = _range_vector_km(station_unit, track_units[0], radii_m[0])
    r1 = _range_vector_km(station_unit, track_units[1], radii_m[1])
    return tuple((r1[i] - r0[i]) / sample_step_s for i in range(3))



def _station_sun_angle_deg(station_unit, sun_dir):
    """Ángulo (grados) estación-Sol: acos(s·ŝ); None con Sol nulo."""
    ns = math.sqrt(sum(v * v for v in sun_dir))
    if ns <= 0:
        return None
    d = sum(station_unit[i] * sun_dir[i] for i in range(3)) / ns
    return math.degrees(math.acos(max(-1.0, min(1.0, d))))


def _head_station_sun_angle_deg(station_unit, u, radius_m, sun_dir,
                                earth_radius_m=6371000.0):
    """Ángulo (grados) en la cabeza entre la dirección a la
    estación y el Sol; None sin dirección a la estación o con
    Sol nulo."""
    direction = _station_direction_from_head(station_unit, u, radius_m,
                                             earth_radius_m)
    ns = math.sqrt(sum(v * v for v in sun_dir))
    if direction is None or ns <= 0:
        return None
    d = sum(direction[i] * sun_dir[i] for i in range(3)) / ns
    return math.degrees(math.acos(max(-1.0, min(1.0, d))))



def _station_direction_from_head_azimuth_deg(station_unit, u, radius_m,
                                             earth_radius_m=6371000.0):
    """Acimut (grados [0, 360), desde el norte horario en la
    cabeza) de la estación vista desde la muestra; None sin
    dirección a la estación, en el polo de la muestra o nadir/
    cenit (componente horizontal nula)."""
    direction = _station_direction_from_head(station_unit, u, radius_m,
                                             earth_radius_m)
    if direction is None:
        return None
    nz = tuple((1.0 if i == 2 else 0.0) - u[2] * u[i] for i in range(3))
    nn = math.sqrt(sum(v * v for v in nz))
    if nn <= 1e-12:
        return None
    north = tuple(v / nn for v in nz)
    east = (north[1] * u[2] - north[2] * u[1],
            north[2] * u[0] - north[0] * u[2],
            north[0] * u[1] - north[1] * u[0])
    hn = sum(direction[i] * north[i] for i in range(3))
    he = sum(direction[i] * east[i] for i in range(3))
    if math.hypot(hn, he) <= 1e-12:
        return None
    return math.degrees(math.atan2(he, hn)) % 360.0


def _station_direction_from_head_elevation_deg(station_unit, u, radius_m,
                                               earth_radius_m=6371000.0):
    """Elevación (grados) de la estación sobre el horizonte local
    de la muestra: asin(dir·u); None sin dirección a la estación."""
    direction = _station_direction_from_head(station_unit, u, radius_m,
                                             earth_radius_m)
    if direction is None:
        return None
    d = sum(direction[i] * u[i] for i in range(3))
    return math.degrees(math.asin(max(-1.0, min(1.0, d))))



def _orbit_normal_sun_angle_deg(track_units, sun_dir):
    """Ángulo (grados) entre la normal del plano orbital y el Sol:
    acos(n·ŝ); None sin normal o con Sol nulo."""
    normal = _orbit_normal(track_units)
    ns = math.sqrt(sum(v * v for v in sun_dir))
    if normal is None or ns <= 0:
        return None
    d = sum(normal[i] * sun_dir[i] for i in range(3)) / ns
    return math.degrees(math.acos(max(-1.0, min(1.0, d))))


def _sun_to_orbit_plane_angle_deg(track_units, sun_dir):
    """Ángulo (grados) entre el Sol y el plano orbital:
    asin(|n·ŝ|) en [0, 90]; None sin normal o con Sol nulo."""
    normal = _orbit_normal(track_units)
    ns = math.sqrt(sum(v * v for v in sun_dir))
    if normal is None or ns <= 0:
        return None
    d = abs(sum(normal[i] * sun_dir[i] for i in range(3))) / ns
    return math.degrees(math.asin(max(0.0, min(1.0, d))))



def _station_direction_from_head_azimuth_rate_deg_s(station_unit,
                                                    track_units, radii_m,
                                                    sample_step_s):
    """Tasa del acimut de la estación desde la cabeza (°/s) por
    diferencia finita entre las dos primeras muestras (wrap a
    [−180, 180)); None sin dos muestras/radios, sin paso válido
    o con acimut indefinido en alguna de las dos."""
    if (sample_step_s is None or sample_step_s <= 0
            or len(track_units) < 2 or len(radii_m) < 2):
        return None
    a0 = _station_direction_from_head_azimuth_deg(
        station_unit, track_units[0], radii_m[0])
    a1 = _station_direction_from_head_azimuth_deg(
        station_unit, track_units[1], radii_m[1])
    if a0 is None or a1 is None:
        return None
    return ((a1 - a0 + 540.0) % 360.0 - 180.0) / sample_step_s


def _station_direction_from_head_elevation_rate_deg_s(station_unit,
                                                      track_units,
                                                      radii_m,
                                                      sample_step_s):
    """Tasa de la elevación de la estación desde la cabeza (°/s)
    por diferencia finita entre las dos primeras muestras; None
    sin dos muestras/radios alineados o sin paso válido."""
    if (sample_step_s is None or sample_step_s <= 0
            or len(track_units) < 2 or len(radii_m) < 2):
        return None
    e0 = _station_direction_from_head_elevation_deg(
        station_unit, track_units[0], radii_m[0])
    e1 = _station_direction_from_head_elevation_deg(
        station_unit, track_units[1], radii_m[1])
    if e0 is None or e1 is None:
        return None
    return (e1 - e0) / sample_step_s

class _GlobeWidget(QWidget):
    """Globo mínimo del workbench: esfera wireframe con retícula lat/lon y la
    trayectoria SGP4 de ejemplo (TLE ISS de los presets), en proyección
    ortográfica con rotación lenta. Tierra esférica, sin rotación terrestre
    ni texturas: es un instrumento de orientación, no un efemérides."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(360, 360)
        self.setAccessibleName("Globo 3D mínimo (wireframe ortográfico)")
        self._view = 0.0
        self._tilt = 0.41
        self._last_pos = None
        self._track_radii = []
        self._station_latlon = (40.4168, -3.7038)  # Madrid (preset declarado)
        self._track_step_s = 300.0
        self._station_unit = _latlon_to_unit(*self._station_latlon)
        try:
            from academic_core.domain.circuits.orbital.ground import sun_position
            sun = sun_position(Decimal("2460300.5"))
            self._sun_dir = tuple(float(v) for v in sun.unit_eci)
        except Exception:
            self._sun_dir = (1.0, 0.0, 0.0)
        self.track_points = []
        try:
            from academic_core.domain.circuits.orbital.advanced_orbit import (
                sgp4_propagate_tle_lines,
            )
            line1 = "1 25544U 98067A   24001.50000000  .00016717  00000-0  10270-3 0  9000"
            line2 = "2 25544  51.6416 247.4627 0006703  69.9862  25.2906 15.49560530"
            for k in range(19):
                res = sgp4_propagate_tle_lines(
                    line1=line1, line2=line2, dt_s=Decimal(300 * k),
                    whichconst="wgs72")
                pos = tuple(float(v) for v in res.position_m)
                norm = math.sqrt(sum(v * v for v in pos))
                self._track_radii.append(norm)
                self.track_points.append(tuple(v / norm for v in pos))
        except Exception:
            self.track_points = []
        self._refresh_visibility(sample_step_s=300.0)
        self._refresh_eclipse()
        self._timer = QTimer(self)
        self._timer.setInterval(50)
        self._timer.timeout.connect(self._advance)
        self._timer.start()

    def _apply_drag(self, dx, dy):
        self._view += dx * 0.01
        self._tilt = max(-1.2, min(1.2, self._tilt + dy * 0.01))
        self.update()

    def mousePressEvent(self, event):  # noqa: N802 (qt)
        self._last_pos = event.pos()

    def mouseMoveEvent(self, event):  # noqa: N802 (qt)
        if self._last_pos is not None and event.buttons() & Qt.MouseButton.LeftButton:
            pos = event.pos()
            self._apply_drag(pos.x() - self._last_pos.x(), pos.y() - self._last_pos.y())
            self._last_pos = pos

    def set_track_from_result(self, result):
        try:
            positions = [tuple(float(v) for v in p) for p in result.position_m]
        except Exception:
            return
        pts = []
        radii = []
        for pos in positions:
            norm = math.sqrt(sum(v * v for v in pos))
            if norm > 0:
                pts.append(tuple(v / norm for v in pos))
                radii.append(norm)
        if pts:
            self.track_points = pts
            self._track_radii = radii
            self._track_step_s = None
            self._refresh_visibility()
            self._refresh_eclipse()
            self.update()

    def _footprint_points(self, index=0):
        if not self.track_points:
            return []
        u = self.track_points[index]
        r_head = self._track_radii[index] if self._track_radii else 7000000.0
        return _cap_boundary(u, _horizon_cos_psi(r_head))

    def set_station(self, lat_deg, lon_deg):
        self._station_latlon = (float(lat_deg), float(lon_deg))
        self._station_unit = _latlon_to_unit(lat_deg, lon_deg)
        self._refresh_visibility(sample_step_s=300.0)
        self.update()

    def _refresh_eclipse(self):
        if not self.track_points:
            self._eclipse_flags = ()
            return
        radii = self._track_radii or [7000000.0] * len(self.track_points)
        self._eclipse_flags = _eclipse_flags(
            self.track_points, radii, self._sun_dir)

    def _draw_shadow_runs(self, painter, cx, cy, radius):
        painter.setPen(QPen(QColor(130, 130, 130), 3))
        run = []
        flags = getattr(self, "_eclipse_flags", ())
        for idx, u in enumerate(self.track_points):
            r = self._rotate(u)
            shaded = idx < len(flags) and flags[idx] and r[2] > 0
            if shaded:
                run.append((cx + radius * r[0], cy - radius * r[1]))
            else:
                if len(run) >= 2:
                    self._stroke(painter, run, cx, cy, radius)
                run = []
        if len(run) >= 2:
            self._stroke(painter, run, cx, cy, radius)

    def _refresh_visibility(self, sample_step_s=None):
        if not self.track_points:
            self._visible_flags = []
            self._visibility_windows = ()
            return
        radii = self._track_radii or [7000000.0] * len(self.track_points)
        self._visible_flags = [
            _angular_cos(self._station_unit, u) >= _horizon_cos_psi(r)
            for u, r in zip(self.track_points, radii)]
        self._visibility_windows = (
            _visibility_windows(self.track_points, radii,
                                self._station_unit, sample_step_s)
            if sample_step_s else ())

    def _draw_visible_runs(self, painter, cx, cy, radius, color):
        pen = QPen(QColor(color), 2)
        painter.setPen(pen)
        run = []
        flags = getattr(self, "_visible_flags", [])
        for idx, u in enumerate(self.track_points):
            r = self._rotate(u)
            visible = idx < len(flags) and flags[idx] and r[2] > 0
            if visible:
                run.append((cx + radius * r[0], cy - radius * r[1]))
            else:
                if len(run) >= 2:
                    self._stroke(painter, run, cx, cy, radius)
                run = []
        if len(run) >= 2:
            self._stroke(painter, run, cx, cy, radius)

    def _station_cap_points(self):
        if not self.track_points:
            return []
        r_head = self._track_radii[0] if self._track_radii else 7000000.0
        return _cap_boundary(self._station_unit,
                             _horizon_cos_psi(r_head))

    def _station_visible(self):
        if not self.track_points:
            return False
        r_head = self._track_radii[0] if self._track_radii else 7000000.0
        return _angular_cos(self._station_unit, self.track_points[0]) \
            >= _horizon_cos_psi(r_head)

    def _station_segment(self, cx, cy, radius):
        if not self.track_points or not self._station_visible():
            return None
        s = self._rotate(self._station_unit)
        h = self._rotate(self.track_points[0])
        if s[2] <= 0 or h[2] <= 0:
            return None
        return ((cx + radius * s[0], cy - radius * s[1]),
                (cx + radius * h[0], cy - radius * h[1]))

    def _terminator_points(self):
        return _sun_elevation_circle(self._sun_dir, 0.0)

    def _night_sample_points(self, cx, cy, radius):
        pts = []
        for lat_deg in range(-87, 88, 6):
            lat = math.radians(lat_deg)
            for lon_deg in range(0, 360, 8):
                lon = math.radians(lon_deg)
                direction = (math.cos(lat) * math.cos(lon),
                             math.cos(lat) * math.sin(lon), math.sin(lat))
                if sum(direction[i] * self._sun_dir[i] for i in range(3)) >= -0.02:
                    continue
                r = self._rotate(direction)
                if r[2] > 0:
                    pts.append((cx + radius * r[0], cy - radius * r[1]))
        return pts

    def _draw_night_shading(self, painter, cx, cy, radius):
        painter.setPen(QPen(QColor(18, 22, 38, 120)))
        painter.setBrush(QColor(18, 22, 38, 120))
        dot = max(1.6, radius * 0.052)
        for x, y in self._night_sample_points(cx, cy, radius):
            painter.drawEllipse(QPointF(x, y), dot, dot)
        painter.setBrush(Qt.BrushStyle.NoBrush)

    def _draw_sun_arrow(self, painter, cx, cy, radius, tokens):
        s = self._rotate(self._sun_dir)
        if s[2] <= 0:
            return
        from academic_core.ui.theme import current_tokens  # noqa: F401 (tokens llega por parámetro)
        color = getattr(tokens, "accent", None) or QColor(220, 160, 40)
        painter.setPen(QPen(QColor(color), 2))
        ex, ey = cx + 0.82 * radius * s[0], cy - 0.82 * radius * s[1]
        painter.drawLine(QPointF(cx, cy), QPointF(ex, ey))
        painter.drawText(int(ex) + 4, int(ey), "Sol")
    def _advance(self):
        self._view += 0.01
        self.update()

    def _rotate(self, v):
        cv, sv = math.cos(self._view), math.sin(self._view)
        x = cv * v[0] - sv * v[1]
        y = sv * v[0] + cv * v[1]
        tilt = self._tilt
        ct, st = math.cos(tilt), math.sin(tilt)
        return (x, ct * y - st * v[2], st * y + ct * v[2])

    def _draw_front(self, painter, pts3d, cx, cy, radius):
        run = []
        for v in pts3d:
            r = self._rotate(v)
            if r[2] <= 0:
                if len(run) >= 2:
                    self._stroke(painter, run, cx, cy, radius)
                run = []
                continue
            run.append((cx + radius * r[0], cy - radius * r[1]))
        if len(run) >= 2:
            self._stroke(painter, run, cx, cy, radius)

    @staticmethod
    def _stroke(painter, pts, _cx, _cy, _radius):
        path = QPainterPath()
        path.moveTo(QPointF(*pts[0]))
        for pt in pts[1:]:
            path.lineTo(QPointF(*pt))
        painter.drawPath(path)

    def paintEvent(self, event):  # noqa: N802 (qt)
        from academic_core.ui.theme import current_tokens

        p = QPainter(self)
        tokens = current_tokens()
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        cx, cy = self.width() / 2.0, self.height() / 2.0
        radius = min(self.width(), self.height()) / 2.0 - 14
        if radius <= 10:
            p.end()
            return
        p.setPen(QColor(tokens.secondary))
        p.drawEllipse(QPointF(cx, cy), radius, radius)
        p.setPen(QPen(QColor(tokens.secondary), 1))
        for lat_deg in (-60, -30, 0, 30, 60):
            lat = math.radians(lat_deg)
            circle = [(math.cos(lat) * math.cos(math.radians(lon)),
                       math.cos(lat) * math.sin(math.radians(lon)),
                       math.sin(lat)) for lon in range(0, 361, 10)]
            self._draw_front(p, circle, cx, cy, radius)
        for lon_deg in range(0, 180, 30):
            lon = math.radians(lon_deg)
            meridian = [(math.cos(math.radians(lat)) * math.cos(lon),
                         math.cos(math.radians(lat)) * math.sin(lon),
                         math.sin(math.radians(lat))) for lat in range(-90, 91, 10)]
            self._draw_front(p, meridian, cx, cy, radius)
        color = getattr(tokens, "accent", None) or QColor(220, 60, 60)
        p.setPen(QPen(QColor(color), 2))
        p.setPen(QPen(QColor(tokens.secondary), 1))
        if self.track_points:
            _n = len(self.track_points)
            for _idx in sorted({0, _n // 4, _n // 2, (3 * _n) // 4, _n - 1}):
                self._draw_front(p, self._footprint_points(_idx), cx, cy, radius)
        for _node_u, _mk in ((_ascending_node_unit(self.track_points), "x"),
                             (_equator_crossing_unit(self.track_points, False), "o")):
            if _node_u is not None:
                _nr2 = self._rotate(_node_u)
                if _nr2[2] > 0:
                    _nx2, _ny2 = cx + radius * _nr2[0], cy - radius * _nr2[1]
                    p.setPen(QPen(QColor(color), 2))
                    if _mk == "x":
                        p.drawLine(QPointF(_nx2 - 5, _ny2 - 5), QPointF(_nx2 + 5, _ny2 + 5))
                        p.drawLine(QPointF(_nx2 - 5, _ny2 + 5), QPointF(_nx2 + 5, _ny2 - 5))
                    else:
                        p.drawEllipse(QPointF(_nx2, _ny2), 4, 4)
        _cap_pen = QPen(QColor(tokens.secondary), 1)
        _cap_pen.setStyle(Qt.PenStyle.DashLine)
        p.setPen(_cap_pen)
        self._draw_front(p, self._station_cap_points(), cx, cy, radius)
        _seg = self._station_segment(cx, cy, radius)
        if _seg is not None:
            p.setPen(QPen(QColor(color), 2))
            p.drawLine(QPointF(*_seg[0]), QPointF(*_seg[1]))
            p.setPen(QPen(QColor(tokens.secondary), 1))
        _st = self._rotate(self._station_unit)
        if _st[2] > 0:
            _sx, _sy = cx + radius * _st[0], cy - radius * _st[1]
            p.drawEllipse(QPointF(_sx, _sy), 3, 3)
            p.drawText(int(_sx) + 5, int(_sy), "GS")
        _plane_pen = QPen(QColor(tokens.secondary), 1)
        _plane_pen.setStyle(Qt.PenStyle.DashLine)
        p.setPen(_plane_pen)
        self._draw_front(p, _orbit_plane_points(self.track_points), cx, cy, radius)
        _term_pen = QPen(QColor(tokens.secondary), 1)
        _term_pen.setStyle(Qt.PenStyle.DashLine)
        p.setPen(_term_pen)
        self._draw_front(p, self._terminator_points(), cx, cy, radius)
        _tw_pen = QPen(QColor(tokens.secondary), 1)
        _tw_pen.setStyle(Qt.PenStyle.DotLine)
        p.setPen(_tw_pen)
        self._draw_front(p, _sun_elevation_circle(self._sun_dir, -6.0), cx, cy, radius)
        self._draw_night_shading(p, cx, cy, radius)
        self._draw_sun_arrow(p, cx, cy, radius, tokens)
        _sub = self._rotate(self._sun_dir)
        if _sub[2] > 0:
            p.setPen(QPen(QColor(color), 2))
            p.drawEllipse(QPointF(cx + radius * _sub[0], cy - radius * _sub[1]), 3, 3)
        if self.track_points:
            self._draw_front(p, self.track_points, cx, cy, radius)
            self._draw_visible_runs(p, cx, cy, radius, color)
            self._draw_shadow_runs(p, cx, cy, radius)
            _node_unit = _ascending_node_unit(self.track_points)
            if _node_unit is not None:
                _nr = self._rotate(_node_unit)
                if _nr[2] > 0:
                    _nx, _ny = cx + radius * _nr[0], cy - radius * _nr[1]
                    p.setPen(QPen(QColor(color), 2))
                    p.drawLine(QPointF(_nx - 5, _ny - 5), QPointF(_nx + 5, _ny + 5))
                    p.drawLine(QPointF(_nx - 5, _ny + 5), QPointF(_nx + 5, _ny - 5))
            p.setPen(QPen(QColor(color), 2))
            for _a, _b in _eclipse_intervals(getattr(self, "_eclipse_flags", ())):
                for _mi in (_a, _b - 1):
                    _mr = self._rotate(self.track_points[_mi])
                    if _mr[2] > 0:
                        _mx, _my = cx + radius * _mr[0], cy - radius * _mr[1]
                        p.drawLine(QPointF(_mx - 4, _my), QPointF(_mx + 4, _my))
                        p.drawLine(QPointF(_mx, _my - 4), QPointF(_mx, _my + 4))
            p.setPen(QPen(QColor(tokens.secondary), 1))
            _summary = _pass_eclipse_summary(
                getattr(self, "_visibility_windows", ()),
                getattr(self, "_eclipse_flags", ()))
            _intervals = _eclipse_intervals(getattr(self, "_eclipse_flags", ()))
            _step_txt = f" ({_intervals[0][0] * self._track_step_s:.0f} s)" if _intervals and getattr(self, "_track_step_s", None) else ""
            _summary = _summary + (
                f"Decl. solar: {_solar_declination_deg(self._sun_dir):.1f}°",
                f"Eclipse: {len(_intervals)} intervalo(s){_step_txt}",
                _next_pass_line(getattr(self, "_visibility_windows", ())),
                f"Subpunto: {_subpoint_label(self.track_points[0])}" if self.track_points else "Subpunto: —")
            _node_unit = _ascending_node_unit(self.track_points)
            _summary = _summary + (
                f"Nodo asc.: {_subpoint_label(_node_unit)}" if _node_unit is not None else "Nodo asc.: —",)
            _dnode = _equator_crossing_unit(self.track_points, False)
            _summary = _summary + (
                f"Nodo desc.: {_subpoint_label(_dnode)}" if _dnode is not None else "Nodo desc.: —",)
            _vert = _vertex_latitude(self.track_points)
            if _vert is not None:
                _summary = _summary + (f"Lat. máx: {_vert[1]:.1f}°",)
            _period = _orbit_period_s(self.track_points,
                                      getattr(self, "_track_step_s", None))
            if _period is not None:
                _summary = _summary + (f"Periodo ≈ {_period / 60.0:.0f} min",)
            _arg_lat = _argument_of_latitude(self.track_points)
            if _arg_lat is not None:
                _summary = _summary + (f"Arg. lat.: {_arg_lat:.0f}°",)
            _inc_deg = _inclination_deg(self.track_points)
            if _inc_deg is not None:
                _summary = _summary + (f"Inclinación: {_inc_deg:.1f}°",)
            _ext = _altitude_extremes(self._track_radii)
            if _ext is not None:
                _summary = _summary + (
                    f"Perigeo/Apogeo: {_ext[0]:.0f}/{_ext[1]:.0f} km (e={_ext[2]:.3f})",)
            _beta = _beta_angle_deg(self._sun_dir, self.track_points)
            if _beta is not None:
                _summary = _summary + (f"Beta: {_beta:.1f}°",)
            _raan = _raan_deg(self.track_points)
            if _raan is not None:
                _summary = _summary + (f"AR nodo: {_raan:.1f}°",)
            if self.track_points and self._track_radii:
                _summary = _summary + (f"Alcance GS: {_station_range_km(self._station_unit, self.track_points[0], self._track_radii[0]):.0f} km",)
            _pa = _perigee_angles_deg(self.track_points, self._track_radii)
            if _pa is not None and _ext is not None and _ext[2] >= 0.01:
                _summary = _summary + (f"ω/ν perigeo: {_pa[0]:.0f}°/{_pa[1]:.0f}° (e≥0,01)",)
            if self.track_points and self._track_radii:
                _az = _station_azimuth_deg(self._station_unit,
                                             self.track_points[0],
                                             self._track_radii[0])
                if _az is not None:
                    _summary = _summary + (f"Acimut GS: {_az:.0f}°",)
                _marg = _eclipse_margin_deg(self.track_points[0],
                                            self._track_radii[0],
                                            self._sun_dir)
                if _marg is not None:
                    _summary = _summary + (f"Margen sombra: {_marg:+.1f}°",)
            _arc = _track_arc_length_km(self.track_points, self._track_radii)
            if _arc is not None:
                _summary = _summary + (f"Trayectoria: {_arc:.0f} km",)
            _sma = _semimajor_axis_km(self._track_radii)
            if _sma is not None:
                _summary = _summary + (f"Semieje ≈ {_sma:.0f} km",)
            _tnode = _time_to_ascending_node_s(self.track_points, getattr(self, "_track_step_s", None))
            if _tnode is not None:
                _summary = _summary + (f"Nodo asc. en: {_tnode:.0f} s",)
            _hmom = _head_angular_momentum_km2s(self.track_points, self._track_radii, getattr(self, "_track_step_s", None))
            if _hmom is not None:
                _summary = _summary + (f"h cabeza: {_hmom:.0f} km²/s",)
            if _ext is not None and _ext[2] >= 0.01:
                _ma = _mean_anomaly_deg(self.track_points,
                                        self._track_radii)
                if _ma is not None:
                    _summary = _summary + (f"Anomalía media: {_ma:.0f}°",)
            _rev = _revolutions_per_day(self.track_points, getattr(self, "_track_step_s", None))
            if _rev is not None:
                _summary = _summary + (f"Rev/día: {_rev:.1f}",)
            if _ext is not None and _ext[2] >= 0.01:
                _tper = _time_since_perigee_s(self.track_points, self._track_radii, getattr(self, "_track_step_s", None))
                if _tper is not None:
                    _summary = _summary + (f"Desde perigeo: {_tper:.0f} s",)
            _tdesc = _time_to_descending_node_s(self.track_points, getattr(self, "_track_step_s", None))
            if _tdesc is not None:
                _summary = _summary + (f"Nodo desc. en: {_tdesc:.0f} s",)
            if _ext is not None and _ext[2] >= 0.01:
                _tper2 = _time_to_perigee_s(self.track_points, self._track_radii, getattr(self, "_track_step_s", None))
                if _tper2 is not None:
                    _summary = _summary + (f"Perigeo en: {_tper2:.0f} s",)
            if _ext is not None and _ext[2] >= 0.01:
                _tap = _time_to_apogee_s(self.track_points, self._track_radii, getattr(self, "_track_step_s", None))
                if _tap is not None:
                    _summary = _summary + (f"Apogeo en: {_tap:.0f} s",)
                _tsap = _time_since_apogee_s(self.track_points, self._track_radii, getattr(self, "_track_step_s", None))
                if _tsap is not None:
                    _summary = _summary + (f"Desde apogeo: {_tsap:.0f} s",)
            _fpa = _flight_path_angle_deg(self.track_points, self._track_radii)
            if _fpa is not None:
                _summary = _summary + (f"Ángulo vuelo: {_fpa:+.1f}°",)
            _subsol = _subsolar_label(self._sun_dir)
            if _subsol is not None:
                _summary = _summary + (f"Subsolar: {_subsol}",)
            _rvt = _head_radial_transverse_km_s(self.track_points, self._track_radii, getattr(self, "_track_step_s", None))
            if _rvt is not None:
                _summary = _summary + (f"Vr/Vt cuerda: {_rvt[0]:+.2f}/{_rvt[1]:.2f} km/s",)
            if self.track_points and self._track_radii:
                _el_head = _elevation_deg(self._station_unit, self.track_points[0], self._track_radii[0])
                _summary = _summary + (f"Elev. GS: {_el_head:+.1f}°",)
            _rr = _station_range_rate_km_s(self._station_unit, self.track_points, self._track_radii, getattr(self, "_track_step_s", None))
            if _rr is not None:
                _summary = _summary + (f"Vel. radial GS: {_rr:+.2f} km/s",)
            if self.track_points and self._track_radii:
                _ear = _earth_angular_radius_deg(self._track_radii[0])
                if _ear is not None:
                    _summary = _summary + (f"Radio ang. Tierra: {_ear:.1f}°",)
                _selev = _satellite_sun_elevation_deg(self.track_points[0], self._sun_dir)
                if _selev is not None:
                    _summary = _summary + (f"Elev. solar sat.: {_selev:+.1f}°",)
            _rates = _subpoint_rates_deg_s(self.track_points, getattr(self, "_track_step_s", None))
            if _rates is not None:
                _summary = _summary + (f"Tasa lat/lon: {_rates[0] * 60:+.2f}/{_rates[1] * 60:+.2f} °/min",)
            _kep = _kepler_period_s(self._track_radii)
            if _kep is not None:
                _summary = _summary + (f"Periodo Kepler: {_kep / 60.0:.1f} min",)
            if self.track_points and self._track_radii:
                _vv = _vis_viva_speed_km_s(self._track_radii[0], self._track_radii)
                if _vv is not None:
                    _summary = _summary + (f"v vis-viva: {_vv:.2f} km/s",)
                _eps = _specific_orbital_energy_km2s2(self._track_radii)
                if _eps is not None:
                    _summary = _summary + (f"Energía espec.: {_eps:.1f} km²/s²",)
            _paxis = _semilatus_rectum_km(self.track_points, self._track_radii, getattr(self, "_track_step_s", None))
            if _paxis is not None:
                _summary = _summary + (f"Semilato recto: {_paxis:.0f} km",)
            if self.track_points and self._track_radii:
                _vcirc = _circular_speed_km_s(self._track_radii[0])
                _vesc = _escape_speed_km_s(self._track_radii[0])
                if _vcirc is not None and _vesc is not None:
                    _summary = _summary + (f"v circ/esc: {_vcirc:.2f}/{_vesc:.2f} km/s",)
            _baxis = _semiminor_axis_km(self._track_radii)
            _coff = _focus_offset_km(self._track_radii)
            if _baxis is not None and _coff is not None:
                _summary = _summary + (f"Semieje menor/foco: {_baxis:.0f}/{_coff:.0f} km",)
            if _ext is not None and _ext[2] >= 0.01:
                _nur = _true_anomaly_rate_deg_s(self.track_points, self._track_radii, getattr(self, "_track_step_s", None))
                if _nur is not None:
                    _summary = _summary + (f"Tasa ν: {_nur:.4f} °/s",)
            if _ext is not None and _ext[2] >= 0.01:
                _mr = _mean_anomaly_rate_deg_s(self.track_points, self._track_radii, getattr(self, "_track_step_s", None))
                if _mr is not None:
                    _summary = _summary + (f"Tasa M: {_mr:.4f} °/s",)
            if _ext is not None and _ext[2] >= 0.01:
                _eanom = _eccentric_anomaly_deg(self.track_points, self._track_radii)
                if _eanom is not None:
                    _summary = _summary + (f"Anomalía excéntrica: {_eanom:.0f}°",)
            if _ext is not None and _ext[2] >= 0.01:
                _er = _eccentric_anomaly_rate_deg_s(self.track_points, self._track_radii, getattr(self, "_track_step_s", None))
                if _er is not None:
                    _summary = _summary + (f"Tasa E: {_er:.4f} °/s",)
            _urat = _argument_of_latitude_rate_deg_s(self.track_points, getattr(self, "_track_step_s", None))
            if _urat is not None:
                _summary = _summary + (f"Tasa u: {_urat:.4f} °/s",)
            _azr = _station_azimuth_rate_deg_s(self._station_unit, self.track_points, self._track_radii, getattr(self, "_track_step_s", None))
            if _azr is not None:
                _summary = _summary + (f"Tasa acimut GS: {_azr:+.4f} °/s",)
            _elr = _station_elevation_rate_deg_s(self._station_unit, self.track_points, self._track_radii, getattr(self, "_track_step_s", None))
            if _elr is not None:
                _summary = _summary + (f"Tasa elev. GS: {_elr:+.4f} °/s",)
            if self.track_points and self._track_radii:
                _psi = _central_angle_deg(self._station_unit, self.track_points[0])
                _hmarg = _horizon_margin_deg(self._station_unit, self.track_points[0], self._track_radii[0])
                _summary = _summary + (f"Ángulo central GS: {_psi:.1f}°", f"Margen horizonte: {_hmarg:+.1f}°")
            _psir = _central_angle_rate_deg_s(self._station_unit, self.track_points, getattr(self, "_track_step_s", None))
            if _psir is not None:
                _summary = _summary + (f"Tasa ψ GS: {_psir:+.4f} °/s",)
            _hmr = _horizon_margin_rate_deg_s(self._station_unit, self.track_points, self._track_radii, getattr(self, "_track_step_s", None))
            if _hmr is not None:
                _summary = _summary + (f"Tasa margen hor.: {_hmr:+.4f} °/s",)
            if self.track_points and self._track_radii:
                _hdist = _station_horizontal_distance_km(self._station_unit, self.track_points[0], self._track_radii[0])
                if _hdist is not None:
                    _summary = _summary + (f"Dist. horiz. GS: {_hdist:.0f} km",)
                _zang = _station_zenith_angle_deg(self._station_unit, self.track_points[0], self._track_radii[0])
                _summary = _summary + (f"Áng. cenital GS: {_zang:.1f}°",)
            if self.track_points and self._track_radii:
                _vrange = _station_vertical_range_km(self._station_unit, self.track_points[0], self._track_radii[0])
                _summary = _summary + (f"Altura vert. GS: {_vrange:+.0f} km",)
            if self.track_points and self._track_radii:
                _nrange = _station_north_range_km(self._station_unit, self.track_points[0], self._track_radii[0])
                _erange = _station_east_range_km(self._station_unit, self.track_points[0], self._track_radii[0])
                if _nrange is not None and _erange is not None:
                    _summary = _summary + (f"Alcance N/E: {_nrange:+.0f}/{_erange:+.0f} km",)
            _nr = _station_north_rate_km_s(self._station_unit, self.track_points, self._track_radii, getattr(self, "_track_step_s", None))
            _er = _station_east_rate_km_s(self._station_unit, self.track_points, self._track_radii, getattr(self, "_track_step_s", None))
            if _nr is not None and _er is not None:
                _summary = _summary + (f"Tasa N/E GS: {_nr:+.2f}/{_er:+.2f} km/s",)
            _vr = _station_vertical_rate_km_s(self._station_unit, self.track_points, self._track_radii, getattr(self, "_track_step_s", None))
            if _vr is not None:
                _summary = _summary + (f"Tasa vert. GS: {_vr:+.2f} km/s",)
            _gspeed = _subpoint_ground_speed_km_s(self.track_points, getattr(self, "_track_step_s", None))
            if _gspeed is not None:
                _summary = _summary + (f"Vel. superficie: {_gspeed:.2f} km/s",)
            _angsp = _subpoint_angular_speed_deg_s(self.track_points, getattr(self, "_track_step_s", None))
            if _angsp is not None:
                _summary = _summary + (f"Vel. angular subp.: {_angsp:.4f} °/s",)
            _arc1 = _subpoint_arc_length_km(self.track_points)
            if _arc1 is not None:
                _summary = _summary + (f"Arco 1er intervalo: {_arc1:.0f} km",)
            _totang = _subpoint_total_angle_deg(self.track_points)
            _totarc = _subpoint_total_arc_km(self.track_points)
            if _totang is not None and _totarc is not None:
                _summary = _summary + (f"Recorrido subp.: {_totang:.1f}°", f"Arco total subp.: {_totarc:.0f} km")
            _radec = _orbit_normal_ra_dec_deg(self.track_points)
            if _radec is not None:
                _ra_txt = f"{_radec[0]:.0f}° " if _radec[0] is not None else ""
                _summary = _summary + (f"Momento ang.: {_ra_txt}Dec {_radec[1]:+.1f}°",)
            _ofrac = _orbit_fraction_completed(self.track_points)
            _span = _track_time_span_s(self.track_points, getattr(self, "_track_step_s", None))
            if _ofrac is not None and _span is not None:
                _summary = _summary + (f"Fracción orbital: {_ofrac:.3f}", f"Span muestras: {_span:.0f} s")
            _hvec = _angular_momentum_vector_km2s(self.track_points, self._track_radii, getattr(self, "_track_step_s", None))
            if _hvec is not None:
                _summary = _summary + (f"h vec.: {_hvec[0]:.0f}/{_hvec[1]:.0f}/{_hvec[2]:.0f} km²/s",)
            _vvec = _velocity_vector_km_s(self.track_points, self._track_radii, getattr(self, "_track_step_s", None))
            if _vvec is not None:
                _summary = _summary + (f"v vec.: {_vvec[0]:+.2f}/{_vvec[1]:+.2f}/{_vvec[2]:+.2f} km/s",)
            _ke = _specific_kinetic_energy_km2s2(self.track_points, self._track_radii, getattr(self, "_track_step_s", None))
            if _ke is not None and self._track_radii:
                _pe = _specific_potential_energy_km2s2(self._track_radii[0])
                if _pe is not None:
                    _summary = _summary + (f"Energías eC/eP: {_ke:.1f}/{_pe:.1f} km²/s²",)
            _etot = _total_specific_energy_km2s2(self.track_points, self._track_radii, getattr(self, "_track_step_s", None))
            if _etot is not None:
                _summary = _summary + (f"Energía total: {_etot:.1f} km²/s²",)
            _emr = _eclipse_margin_rate_deg_s(self.track_points, self._track_radii, self._sun_dir, getattr(self, "_track_step_s", None))
            if _emr is not None:
                _summary = _summary + (f"Tasa margen eclipse: {_emr:+.4f} °/s",)
            _tentry = _time_to_eclipse_entry_s(self.track_points, self._track_radii, self._sun_dir, getattr(self, "_track_step_s", None))
            if _tentry is not None and _tentry > 0:
                _summary = _summary + (f"Sombra en: {_tentry:.0f} s",)
            _texit = _time_to_eclipse_exit_s(self.track_points, self._track_radii, self._sun_dir, getattr(self, "_track_step_s", None))
            if _texit is not None and _texit > 0:
                _summary = _summary + (f"Sombra sale en: {_texit:.0f} s",)
            _nmean = _mean_motion_deg_s_kepler(self._track_radii)
            if _nmean is not None:
                _summary = _summary + (f"Mov. medio Kepler: {_nmean:.4f} °/s",)
            _pratio = _kepler_to_sample_period_ratio(self.track_points, self._track_radii, getattr(self, "_track_step_s", None))
            if _pratio is not None:
                _summary = _summary + (f"T. Kepler/muestras: {_pratio:.3f}",)
            _nsamp = _mean_motion_deg_s_sample(self.track_points, getattr(self, "_track_step_s", None))
            if _nsamp is not None:
                _summary = _summary + (f"Mov. medio muestras: {_nsamp:.4f} °/s",)
            if self.track_points:
                _szen = _solar_zenith_angle_deg(self.track_points[0], self._sun_dir)
                if _szen is not None:
                    _summary = _summary + (f"Cenit solar: {_szen:.1f}°",)
            if self.track_points and self._track_radii:
                _posv = _position_vector_km(self.track_points[0], self._track_radii[0])
                _rngv = _range_vector_km(self._station_unit, self.track_points[0], self._track_radii[0])
                _summary = _summary + (f"Posición cabeza: {_posv[0]:.0f}/{_posv[1]:.0f}/{_posv[2]:.0f} km", f"Alcance vec.: {_rngv[0]:+.0f}/{_rngv[1]:+.0f}/{_rngv[2]:+.0f} km")
            if self.track_points and self._track_radii:
                _sdir = _station_direction_from_head(self._station_unit, self.track_points[0], self._track_radii[0])
                if _sdir is not None:
                    _summary = _summary + (f"Dir. a estación: {_sdir[0]:+.2f}/{_sdir[1]:+.2f}/{_sdir[2]:+.2f}",)
            _sdr = _station_direction_rate(self._station_unit, self.track_points, self._track_radii, getattr(self, "_track_step_s", None))
            if _sdr is not None:
                _summary = _summary + (f"Tasa dir. estación: {_sdr[0]:+.4f}/{_sdr[1]:+.4f}/{_sdr[2]:+.4f} /s",)
            _rvr = _range_vector_rate_km_s(self._station_unit, self.track_points, self._track_radii, getattr(self, "_track_step_s", None))
            if _rvr is not None:
                _summary = _summary + (f"Tasa alcance vec.: {_rvr[0]:+.2f}/{_rvr[1]:+.2f}/{_rvr[2]:+.2f} km/s",)
            _ssang = _station_sun_angle_deg(self._station_unit, self._sun_dir)
            if _ssang is not None:
                _summary = _summary + (f"Ángulo est.-Sol: {_ssang:.1f}°",)
            if self.track_points and self._track_radii:
                _hsang = _head_station_sun_angle_deg(self._station_unit, self.track_points[0], self._track_radii[0], self._sun_dir)
                if _hsang is not None:
                    _summary = _summary + (f"Ángulo cab.-Sol: {_hsang:.1f}°",)
            if self.track_points and self._track_radii:
                _saz = _station_direction_from_head_azimuth_deg(self._station_unit, self.track_points[0], self._track_radii[0])
                if _saz is not None:
                    _summary = _summary + (f"Az. estación (cabeza): {_saz:.0f}°",)
                _sel = _station_direction_from_head_elevation_deg(self._station_unit, self.track_points[0], self._track_radii[0])
                if _sel is not None:
                    _summary = _summary + (f"Elev. estación (cabeza): {_sel:+.1f}°",)
            _nsang = _orbit_normal_sun_angle_deg(self.track_points, self._sun_dir)
            _psang = _sun_to_orbit_plane_angle_deg(self.track_points, self._sun_dir)
            if _nsang is not None and _psang is not None:
                _summary = _summary + (f"Áng. normal/plano-Sol: {_nsang:.1f}/{_psang:.1f}°",)
            _azr2 = _station_direction_from_head_azimuth_rate_deg_s(self._station_unit, self.track_points, self._track_radii, getattr(self, "_track_step_s", None))
            if _azr2 is not None:
                _summary = _summary + (f"Tasa az. estación (cabeza): {_azr2:+.4f} °/s",)
            _elr2 = _station_direction_from_head_elevation_rate_deg_s(self._station_unit, self.track_points, self._track_radii, getattr(self, "_track_step_s", None))
            if _elr2 is not None:
                _summary = _summary + (f"Tasa elev. estación (cabeza): {_elr2:+.4f} °/s",)
            _hv = _head_altitude_speed(self.track_points, self._track_radii,
                                       getattr(self, "_track_step_s", None))
            if _hv is not None:
                _alt_txt = f"Alt.: {_hv[0]:.0f} km"
                if _hv[1] is not None:
                    _alt_txt += f" · {_hv[1]:.2f} km/s"
                _summary = _summary + (_alt_txt,)
            for _si, _line in enumerate(_summary):
                p.drawText(8, int(self.height()) - 8 - (len(_summary) - 1 - _si) * 14, _line)
            head = self._rotate(self.track_points[0])
            if head[2] > 0:
                p.drawEllipse(QPointF(cx + radius * head[0], cy - radius * head[1]), 3, 3)
            if self._track_radii:
                for _ext_i, _ext_c in ((min(range(len(self._track_radii)), key=lambda k: self._track_radii[k]), tokens.secondary),
                                     (max(range(len(self._track_radii)), key=lambda k: self._track_radii[k]), color)):
                    _er = self._rotate(self.track_points[_ext_i])
                    if _er[2] > 0:
                        p.setPen(QPen(QColor(_ext_c), 2))
                        p.drawEllipse(QPointF(cx + radius * _er[0], cy - radius * _er[1]), 5, 5)
            _tang = _head_tangent(self.track_points)
            _head_r = self._rotate(self.track_points[0])
            if _tang is not None and _head_r[2] > 0:
                _tip_src = tuple(self.track_points[0][i] + 0.15 * _tang[i]
                                 for i in range(3))
                _tip = self._rotate(_tip_src)
                p.setPen(QPen(QColor(color), 2))
                p.drawLine(QPointF(cx + radius * _head_r[0],
                                   cy - radius * _head_r[1]),
                           QPointF(cx + radius * _tip[0],
                                   cy - radius * _tip[1]))
        p.end()

class _PlotWidget(QWidget):
    """Dibujo simple de polilíneas (x,y) con caja de ejes y etiquetas min/max."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(160)
        self.setAccessibleName("Gráfico del resultado")
        self.data = None  # (polilíneas, xlabel, ylabel); polilínea = (puntos, estilo)

    def set_data(self, data) -> None:
        self.data = data
        self.update()

    def paintEvent(self, event):  # noqa: N802 (qt)
        from academic_core.ui.theme import current_tokens

        p = QPainter(self)
        tokens = current_tokens()
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        if not self.data or not any(pts for pts, _s in self.data[0]):
            p.setPen(QColor(tokens.secondary))
            p.drawText(self.rect(), int(Qt.AlignmentFlag.AlignCenter),
                       "Sin datos para dibujar.")
            p.end()
            return
        polylines, xlabel, ylabel = self.data
        all_pts = [pt for pts, _s in polylines for pt in pts]
        xmin = min(x for x, _y in all_pts)
        xmax = max(x for x, _y in all_pts)
        ymin = min(y for _x, y in all_pts)
        ymax = max(y for _x, y in all_pts)
        if xmax == xmin:
            xmax = xmin + 1.0
        if ymax == ymin:
            ymax = ymin + 1.0
        pad_x = 0.05 * (xmax - xmin)
        pad_y = 0.05 * (ymax - ymin)
        xmin -= pad_x
        xmax += pad_x
        ymin -= pad_y
        ymax += pad_y
        left, right, top, bottom = 52, self.width() - 10, 10, self.height() - 24
        if right <= left or bottom <= top:
            p.end()
            return

        def to_px(x, y):
            return QPointF(left + (x - xmin) / (xmax - xmin) * (right - left),
                           bottom - (y - ymin) / (ymax - ymin) * (bottom - top))

        p.setPen(QColor(tokens.secondary))
        p.drawRect(int(left), int(top), int(right - left), int(bottom - top))
        p.drawText(int(left), int(bottom + 16), f"{xmin:.4g}")
        p.drawText(int(right - 52), int(bottom + 16), f"{xmax:.4g}")
        p.drawText(int(left - 48), int(bottom - 4), f"{ymin:.4g}")
        p.drawText(int(left - 48), int(top + 10), f"{ymax:.4g}")
        p.drawText(int((left + right) / 2 - 30), int(bottom + 16), xlabel)
        for pts, style in polylines:
            if len(pts) < 2:
                continue
            if style == "primary":
                color = getattr(tokens, "accent", None) or QColor(40, 90, 200)
                pen = QPen(QColor(color), 2)
            else:
                pen = QPen(QColor(tokens.secondary), 1)
            p.setPen(pen)
            px_pts = [to_px(x, y) for x, y in pts]
            path = QPainterPath()
            path.moveTo(px_pts[0])
            for pt in px_pts[1:]:
                path.lineTo(pt)
            p.drawPath(path)
        p.end()


def _plot_moc(_page, result, _kwargs):
    pts = [(float(p.x_m), float(p.y_m)) for p in result.wall_points]
    axis = [(pts[0][0], 0.0), (pts[-1][0], 0.0)] if pts else []
    lines = [(pts, "primary")]
    if axis:
        lines.append((axis, "secondary"))
    return lines, "x (m)", "y = radio/altura (m)"


def _plot_deformed(_page, result, kwargs):
    nodes = [(float(p[0]), float(p[1]), float(p[2])) for p in kwargs["nodes"]]
    elements = kwargs["elements"]
    disps = result.displacements
    if len(disps[0]) >= 6:
        disp = [(float(d[0]), float(d[1]), float(d[2])) for d in disps]
    else:
        disp = [(float(d[0]), float(d[1]), float(d[2])) for d in disps]
    # Ejes 2D: los dos de mayor rango entre nodos+desplazamientos.
    combined = [tuple(nodes[i][a] + disp[i][a] for a in range(3)) for i in range(len(nodes))]
    ranges = []
    for a in range(3):
        vals = [p[a] for p in nodes] + [p[a] for p in combined]
        ranges.append(max(vals) - min(vals))
    axes = sorted(range(3), key=lambda a: -ranges[a])[:2]
    span = max(ranges[a] for a in axes) or 1.0
    max_disp = max((math.sqrt(sum(v * v for v in d)) for d in disp), default=0.0)
    scale = (0.25 * span / max_disp) if max_disp > 0 else 1.0
    undeformed = []
    deformed = []
    for el in elements:
        ni, nj = int(el[0]), int(el[1])
        undeformed.append([(nodes[ni][axes[0]], nodes[ni][axes[1]]),
                           (nodes[nj][axes[0]], nodes[nj][axes[1]])])
        deformed.append([(nodes[ni][axes[0]] + scale * disp[ni][axes[0]],
                          nodes[ni][axes[1]] + scale * disp[ni][axes[1]]),
                         (nodes[nj][axes[0]] + scale * disp[nj][axes[0]],
                          nodes[nj][axes[1]] + scale * disp[nj][axes[1]])])
    lines = [(pts, "secondary") for pts in undeformed]
    lines += [(pts, "primary") for pts in deformed]
    names = ("x", "y", "z")
    return lines, names[axes[0]], names[axes[1]]


def _plot_axisym(_page, result, kwargs):
    nodes = [(float(p[0]), float(p[1])) for p in kwargs["nodes"]]
    elements = kwargs["elements"]
    disps = [(float(d[0]), float(d[1])) for d in result.displacements]
    max_disp = max((math.hypot(*d) for d in disps), default=0.0)
    span = max(max(p[0] for p in nodes) - min(p[0] for p in nodes),
               max(p[1] for p in nodes) - min(p[1] for p in nodes)) or 1.0
    scale = (0.25 * span / max_disp) if max_disp > 0 else 1.0
    lines = []
    for style, factor in (("secondary", 0.0), ("primary", scale)):
        for el in elements:
            idx = [int(el[0]), int(el[1]), int(el[2]), int(el[3]), int(el[0])]
            pts = [(nodes[i][0] + factor * disps[i][0],
                    nodes[i][1] + factor * disps[i][1]) for i in idx]
            lines.append((pts, style))
    return lines, "r (m)", "z (m)"


def _plot_sgp4(page, _result, _kwargs):
    from academic_core.domain.circuits.orbital.advanced_orbit import (
        sgp4_propagate_tle_lines,
    )

    line1 = page._field_text("line1")
    line2 = page._field_text("line2")
    whichconst = page._field_text("whichconst") or "wgs72"
    pts = []
    for t_min in range(0, 5401, 300):
        res = sgp4_propagate_tle_lines(line1=line1, line2=line2,
                                       dt_s=Decimal(t_min * 60), whichconst=whichconst)
        if res.decayed:
            break
        pts.append((float(res.position_m[0]) / 1000.0,
                    float(res.position_m[1]) / 1000.0))
    return [(pts, "primary")], "x inercial (km)", "y inercial (km)"


_PLOTTERS = {
    "moc_planar": _plot_moc,
    "moc_axi": _plot_moc,
    "moc_conserved": _plot_moc,
    "moc_axi_diag": _plot_moc,
    "frame3d": _plot_deformed,
    "truss3d": _plot_deformed,
    "axisym": _plot_axisym,
    "sgp4_tle": _plot_sgp4,
}

class _SolverPage(QWidget):
    """Formulario + cálculo + resultado de un solver (una mini-pestaña)."""

    def __init__(self, spec, parent=None):
        super().__init__(parent)
        self.spec = spec
        self.history_callback = None
        self.globe_callback = None
        self.last_result = None
        self._fields = {}
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        form = QFormLayout()
        form.setContentsMargins(0, 0, 0, 0)
        preset = _PRESETS.get(spec.sid, lambda: {})()
        params = spec.params if isinstance(spec.params, tuple) else (spec.params,)
        for param in params:
            label = QLabel(param.label + (f" ({param.unit})" if param.unit else ""))
            label.setProperty("role", "key")
            default = preset.get(param.name, param.default)
            if param.kind in ("mesh", "rows", "pairs"):
                edit = QPlainTextEdit(default)
                edit.setMinimumHeight(64)
                edit.setAccessibleName(param.label)
            else:
                edit = QLineEdit(default)
                edit.setAccessibleName(param.label)
                edit.returnPressed.connect(self.calculate)
            label.setBuddy(edit)
            form.addRow(label, edit)
            self._fields[param.name] = edit
        layout.addLayout(form)
        self.btn_calc = QPushButton("Calcular")
        self.btn_calc.setProperty("class", "subtle")
        self.btn_calc.setAccessibleName(f"Calcular {spec.title}")
        self.btn_calc.clicked.connect(self.calculate)
        layout.addWidget(self.btn_calc)
        self.status = QLabel("EN ESPERA")
        self.status.setAccessibleName("Estado del cálculo avanzado")
        apply_status_style(self.status, UiState.IDLE)
        layout.addWidget(self.status)
        self.result_text = QTextEdit()
        self.result_text.setReadOnly(True)
        self.result_text.setMinimumHeight(110)
        self.result_text.setAccessibleName(f"Resultado de {spec.title}")
        self.result_text.setPlaceholderText("El resultado del motor aparecerá aquí.")
        layout.addWidget(self.result_text)
        self.plot_widget = _PlotWidget()
        self.plot_widget.setVisible(spec.sid in _PLOTTERS)
        layout.addWidget(self.plot_widget)
        self.plot_data = None

    def _field_text(self, name: str) -> str:
        edit = self._fields[name]
        if isinstance(edit, QPlainTextEdit):
            return edit.toPlainText()
        return edit.text()

    @staticmethod
    def _convert(param, text: str):
        text = text.strip()
        if param.optional and text == "":
            return () if param.kind == "mesh" else None
        if param.kind == "decimal":
            try:
                return Decimal(text)
            except InvalidOperation as exc:
                raise ValueError(f"{param.label}: número no válido") from exc
        if param.kind == "int":
            try:
                return int(text)
            except ValueError as exc:
                raise ValueError(f"{param.label}: entero no válido") from exc
        if param.kind == "text":
            return text
        if param.kind == "bool":
            low = text.lower()
            if low in ("true", "1", "sí", "si", "yes"):
                return True
            if low in ("false", "0", "no"):
                return False
            raise ValueError(f"{param.label}: escribe true/false")
        if param.kind == "rows":
            return tuple(text.replace(",", " ").split())
        if param.kind == "pairs":
            pairs = []
            for line in text.replace(";", "\n").splitlines():
                line = line.strip()
                if not line:
                    continue
                if ":" not in line:
                    raise ValueError(f"{param.label}: formato mensaje:código por línea")
                msg, code = line.split(":", 1)
                pairs.append((msg.strip(), code.strip()))
            return tuple(pairs)
        return _to_decimal_tree(ast.literal_eval(text))

    def calculate(self) -> None:
        try:
            kwargs = {p.name: self._convert(p, self._field_text(p.name))
                      for p in self.spec.params}
            func = getattr(importlib.import_module(self.spec.module), self.spec.attr)
            result = func(**kwargs)
        except Exception as exc:
            self.last_result = None
            self.result_text.setText(f"error: {exc}")
            apply_status_style(self.status, UiState.ERROR)
            self.status.setText("ERROR")
            return
        self.last_result = result
        rendered = _render(result)
        self.result_text.setText(rendered)
        if self.history_callback is not None:
            try:
                self.history_callback(self.spec.sid, rendered)
            except Exception:
                pass
        if self.spec.sid == "sgp4_tle" and self.globe_callback is not None:
            try:
                self.globe_callback(result)
            except Exception:
                pass
        plotter = _PLOTTERS.get(self.spec.sid)
        if plotter is not None:
            try:
                self.plot_data = plotter(self, result, kwargs)
            except Exception:
                self.plot_data = None
            self.plot_widget.set_data(self.plot_data)
        apply_status_style(self.status, UiState.SUCCESS)
        self.status.setText("ÉXITO")


_GROUPS = (
    ("MoC", ("moc_planar", "moc_axi", "moc_conserved", "moc_axi_diag")),
    ("Enlace y BER", ("ber_ebno", "req_ebno", "repetition_ber", "decoder_fail",
                     "decoder_ok", "dmin", "linear_codeword", "rice_ber", "loo_ber")),
    ("Shannon", ("shannon_dbm", "shannon_max", "shannon_req_cn")),
    ("Antena y Sol", ("efield", "sun_temp", "solar_flux", "f107_flux", "sun_temp_f107")),
    ("Fatiga", ("paris", "paris_variable", "walker", "critical_crack", "y_center")),
    ("Estructuras y uniones", ("plastic_bar", "shell_buckling", "weld_torsion", "weld_bending",
                               "bolt_tension", "bolt_shear", "bolt_prying", "bolt_prying_flex",
                               "preloaded_joint", "bolt_preload")),
    ("Propulsión", ("roc_cstar", "ramjet_isp", "propellant_burned", "mass_flow",
                    "delta_v_burnout", "injector", "conical_cf", "launch_ascent", "launch_mc", "ascent_events")),
    ("Órbita avanzada", ("sgp4_tle", "edelbaum", "low_thrust", "cw_state", "mc_orbit",
                     "cr3bp_points", "cr3bp_prop", "seq_od",
                     "cw_rendezvous", "walker_const", "lvdt", "avoidance", "bielliptic_opt", "traj_opt", "porkchop", "fidelity_benchmark", "fit_ballistic", "thermal_plate2d", "thermal_plate2d_bc", "thermal_plate2d_tr", "material_lib", "performance_benchmark", "sgp4_benchmark")),
    ("Misión y sistemas", ("gnc_loop", "eps_profile", "thermal_transient", "thermal_steady",
                     "fem_modal", "rel_series", "fault_cuts", "fault_prob",
                     "radiation_dose", "solar_wind", "hinge", "mission_rollup_ui",
                     "mission_report_ui", "mission_full_report", "fine_rollup", "gnc_ekf", "attitude_decimal", "attitude_pd_decimal", "attitude_mekf_decimal", "eps_dist", "fmea", "fmea_crit", "trapped_dose", "regen_budget", "contact_sched", "contact_opt", "contact_deadline_opt", "dtn_route", "dtn_priority", "dtn_preemptive", "dtn_guaranteed", "optical_pat", "pat_fine", "pat_dynamics", "pat_fading", "gnss_ins", "gnss_ins_3d", "ins_strapdown", "ins_strapdown_gnss", "ins_strapdown_attitude", "ins_observability", "ci_budget", "acm_profile_select", "mission_ops", "cosim_ops", "mission_mc", "monte_carlo_sensitivity")),
    ("FEM (mallas)", ("frame3d", "truss3d", "tet4", "tet10", "hex20", "axisym", "buckling")),
)


class _GroupPage(QWidget):
    """Selector de solver dentro de una familia + sus páginas apiladas."""

    def __init__(self, specs, pages, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        self.combo = QComboBox()
        self.combo.setAccessibleName("Solver del grupo")
        for spec in specs:
            self.combo.addItem(spec.title, spec.sid)
        self.stack = QStackedWidget()
        for spec in specs:
            self.stack.addWidget(pages[spec.sid])
        self.combo.currentIndexChanged.connect(self.stack.setCurrentIndex)
        layout.addWidget(self.combo)
        layout.addWidget(self.stack, 1)

    @property
    def current_page(self):
        return self.stack.currentWidget()

    def select_solver(self, sid: str) -> None:
        idx = self.combo.findData(sid)
        if idx >= 0:
            self.combo.setCurrentIndex(idx)


class AeroAdvancedPanel(Panel):
    """Una mini-pestaña por familia de solvers (MoC, Enlace, Fatiga, FEM…)."""

    def __init__(self, parent=None):
        super().__init__("Aeroespacial avanzado", parent)
        self.tabs = QTabWidget()
        self.tabs.setAccessibleName("Familias de solvers aeroespaciales")
        self._pages = {}
        self._groups = {}
        specs_by_id = {s.sid: s for s in _SOLVERS}
        for group_title, sids in _GROUPS:
            specs = [specs_by_id[sid] for sid in sids]
            pages = {}
            for spec in specs:
                page = _SolverPage(spec)
                page.history_callback = _append_history
                pages[spec.sid] = page
                self._pages[spec.sid] = page
            group_page = _GroupPage(specs, pages)
            self._groups[group_title] = group_page
            self.tabs.addTab(group_page, group_title)
        self.globe_widget = _GlobeWidget()
        self.tabs.addTab(self.globe_widget, "Globo 3D")
        for _page in self._pages.values():
            _page.globe_callback = self.globe_widget.set_track_from_result
        self.add(self.tabs)

    @property
    def _current_page(self):
        widget = self.tabs.currentWidget()
        page = getattr(widget, "current_page", None)
        return page if page is not None else self._pages["sgp4_tle"]

    @property
    def _fields(self):
        return self._current_page._fields

    @property
    def last_result(self):
        return self._current_page.last_result

    @last_result.setter
    def last_result(self, value):
        self._current_page.last_result = value

    @property
    def result_text(self):
        return self._current_page.result_text

    def history_records(self) -> list:
        """Historial persistente de cálculos del panel avanzado (JSONL)."""
        return _read_history()

    def select_solver(self, sid: str) -> None:
        for group_page in self._groups.values():
            if sid in {spec.sid for spec in _SOLVERS
                       if self._pages[spec.sid] in group_page.stack.children()}:
                self.tabs.setCurrentWidget(group_page)
                group_page.select_solver(sid)
                return
        # Respaldo: buscar por las páginas registradas.
        page = self._pages.get(sid)
        if page is not None:
            for group_page in self._groups.values():
                if group_page.stack.currentWidget() is page or page in group_page.stack.children():
                    self.tabs.setCurrentWidget(group_page)
                    group_page.select_solver(sid)
                    return

    def calculate(self) -> None:
        self._current_page.calculate()