# SPDX-License-Identifier: MIT
"""Segunda colección de 30 leyes deductivas avanzadas verificables para los 6 laboratorios (Mejoras 51-80).

Cubre:
- Física / EAFO (51-60): relatividad especial, fluidos (Bernoulli/Arquímedes), gravitación,
  guías de onda TE10, fibra óptica (NA, θ_a, V), efecto piel, Stefan-Boltzmann/Wien, péndulo/MAS.
- Circuitos / Potencia / RF (61-70): factor de potencia AC, trifásica, Buck, Boost, ruido térmico,
  Friis, parámetros S sin pérdidas, Neper<->dB, 555 astable, regulador Zener.
- PPE / Math / Digital / Señales / Aero (71-80): TLC, IC 95 %, entropía binaria, interés compuesto,
  ley de Amdahl, ADC/DAC, Hamming, FIR Hamming/retardo de grupo, AM/FM Carson, Vis-Viva/Kepler III.
"""

from __future__ import annotations

import math

from academic_core.application.deductive_chain import Law

_C0 = 299_792_458.0
_G_GRAV = 6.67430e-11
_MU0 = 4.0 * math.pi * 1e-7
_K_BOLTZ = 1.380649e-23
_SIGMA_SB = 5.670374419e-8
_WIEN_B = 2.897771955e-3
_G0 = 9.80665

# ---------------------------------------------------------------------------
# PAQUETE 6 (Mejoras 51-60): Física Avanzada, EAFO, Relatividad y Fluidos
# ---------------------------------------------------------------------------
PHYSICS_LAWS_WAVE2: tuple[Law, ...] = (
    # 51. Relatividad especial: Lorentz γ, dilatación temporal y contracción
    Law("rel_gamma", "Factor de Lorentz γ", ("v",), "gamma_rel", "γ", "",
        "γ = 1 / √(1 − (v/c)²)",
        lambda s: 1.0 / math.sqrt(1.0 - (s["v"] / _C0) ** 2) if 0.0 <= abs(s["v"]) < _C0 else None),
    Law("rel_time", "Dilatación temporal relativista", ("dt0", "gamma_rel"), "dt_rel", "Δt", "s",
        "Δt = γ · Δt₀",
        lambda s: s["gamma_rel"] * s["dt0"] if s["dt0"] >= 0 else None),
    Law("rel_length", "Contracción de longitud relativista", ("L0", "gamma_rel"), "L_rel", "L", "m",
        "L = L₀ / γ",
        lambda s: s["L0"] / s["gamma_rel"] if s["L0"] >= 0 and s["gamma_rel"] >= 1.0 else None),
    # 52. Energía relativista
    Law("rel_E0", "Energía en reposo E₀", ("m",), "E0_rel", "E₀", "J",
        "E₀ = m · c²",
        lambda s: s["m"] * (_C0 ** 2) if s["m"] >= 0 else None),
    Law("rel_Ek", "Energía cinética relativista", ("gamma_rel", "E0_rel"), "Ek_rel", "E_k", "J",
        "E_k = (γ − 1) · E₀",
        lambda s: (s["gamma_rel"] - 1.0) * s["E0_rel"] if s["gamma_rel"] >= 1.0 else None),
    # 53. Fluidos: continuidad + Bernoulli horizontal
    Law("fluid_v2", "Ecuación de continuidad", ("v1", "A1", "A2"), "v2", "v₂", "m/s",
        "v₂ = v₁ · (A₁ / A₂)",
        lambda s: s["v1"] * (s["A1"] / s["A2"]) if s["A2"] > 0 else None),
    Law("fluid_P2", "Ecuación de Bernoulli (horizontal)", ("P1", "rho_f", "v1", "v2"), "P2", "P₂", "Pa",
        "P₂ = P₁ + ½·ρ·(v₁² − v₂²)",
        lambda s: s["P1"] + 0.5 * s["rho_f"] * (s["v1"] ** 2 - s["v2"] ** 2) if s["rho_f"] > 0 else None),
    # 54. Arquímedes
    Law("buoyancy", "Empuje de Arquímedes", ("rho_f", "V_sub"), "E_buoy", "E_empuje", "N",
        "E = ρ_f · g · V_sum",
        lambda s: s["rho_f"] * _G0 * s["V_sub"] if s["rho_f"] > 0 and s["V_sub"] >= 0 else None),
    # 55. Gravitación universal: velocidad de escape y campo g
    Law("grav_vesc", "Velocidad de escape", ("M_planet", "R_planet"), "v_esc", "v_esc", "m/s",
        "v_esc = √(2·G·M / R)",
        lambda s: math.sqrt(2.0 * _G_GRAV * s["M_planet"] / s["R_planet"]) if s["M_planet"] > 0 and s["R_planet"] > 0 else None),
    # 56. Guía de onda rectangular TE10 (EAFO)
    Law("wg_fc10", "Frecuencia de corte TE₁₀ en guía rectangular", ("a_wg", "eps_r"), "fc_wg", "f_c(TE₁₀)", "Hz",
        "f_c = c / (2·a·√ε_r)",
        lambda s: _C0 / (2.0 * s["a_wg"] * math.sqrt(s["eps_r"])) if s["a_wg"] > 0 and s["eps_r"] >= 1.0 else None),
    # 57. Fibra óptica: apertura numérica NA y parámetro V (EAFO)
    Law("fiber_NA", "Apertura numérica de fibra óptica", ("n1_core", "n2_clad"), "NA_fiber", "NA", "",
        "NA = √(n₁² − n₂²)",
        lambda s: math.sqrt(s["n1_core"] ** 2 - s["n2_clad"] ** 2) if s["n1_core"] > s["n2_clad"] >= 1.0 else None),
    Law("fiber_V", "Frecuencia normalizada V de fibra", ("a_core", "lambda_m", "NA_fiber"), "V_fiber", "V", "",
        "V = (2π·a / λ) · NA",
        lambda s: (2.0 * math.pi * s["a_core"] / s["lambda_m"]) * s["NA_fiber"] if s["a_core"] > 0 and s["lambda_m"] > 0 else None),
    # 58. Efecto piel (Skin depth)
    Law("skin_depth", "Profundidad de penetración (efecto piel)", ("f", "sigma_cond"), "delta_skin", "δ", "m",
        "δ = 1 / √(π·f·μ₀·σ)",
        lambda s: 1.0 / math.sqrt(math.pi * s["f"] * _MU0 * s["sigma_cond"]) if s["f"] > 0 and s["sigma_cond"] > 0 else None),
    # 59. Stefan-Boltzmann y Wien
    Law("stefan_P", "Potencia radiada (Stefan-Boltzmann)", ("eps_rad", "A_m2", "T_K"), "P_rad", "P_rad", "W",
        "P = ε·σ_SB·A·T⁴",
        lambda s: s["eps_rad"] * _SIGMA_SB * s["A_m2"] * (s["T_K"] ** 4) if 0 < s["eps_rad"] <= 1.0 and s["A_m2"] > 0 and s["T_K"] > 0 else None),
    Law("wien_lmax", "Ley de desplazamiento de Wien", ("T_K",), "lambda_wien", "λ_max", "m",
        "λ_max = b / T",
        lambda s: _WIEN_B / s["T_K"] if s["T_K"] > 0 else None),
    # 60. Péndulo simple y oscilador masa-muelle
    Law("pendulum_T", "Período de péndulo simple", ("L_pend",), "T_pend", "T", "s",
        "T = 2π·√(L / g)",
        lambda s: 2.0 * math.pi * math.sqrt(s["L_pend"] / _G0) if s["L_pend"] > 0 else None),
)

# ---------------------------------------------------------------------------
# PAQUETE 7 (Mejoras 61-70): Circuitos Avanzados, Potencia, RF y Electrónica
# ---------------------------------------------------------------------------
CIRCUIT_LAWS_WAVE2: tuple[Law, ...] = (
    # 61. Triángulo de potencias AC
    Law("ac_S", "Potencia aparente AC", ("V_rms", "I_rms"), "S_VA", "S", "VA",
        "S = V_rms · I_rms",
        lambda s: s["V_rms"] * s["I_rms"] if s["V_rms"] >= 0 and s["I_rms"] >= 0 else None),
    Law("ac_P", "Potencia activa AC", ("S_VA", "pf"), "P_ac", "P", "W",
        "P = S · cos(φ)",
        lambda s: s["S_VA"] * s["pf"] if 0.0 <= s["pf"] <= 1.0 else None),
    Law("ac_Q", "Potencia reactiva AC", ("S_VA", "pf"), "Q_var", "Q", "var",
        "Q = S · √(1 − cos²(φ))",
        lambda s: s["S_VA"] * math.sqrt(max(0.0, 1.0 - s["pf"] ** 2)) if 0.0 <= s["pf"] <= 1.0 else None),
    # 62. Potencia trifásica equilibrada
    Law("three_phase_P", "Potencia activa trifásica equilibrada", ("V_line", "I_line", "pf"), "P_3ph", "P_3φ", "W",
        "P_3φ = √3 · V_L · I_L · cos(φ)",
        lambda s: math.sqrt(3.0) * s["V_line"] * s["I_line"] * s["pf"] if s["V_line"] >= 0 and s["I_line"] >= 0 and 0.0 <= s["pf"] <= 1.0 else None),
    # 63. Convertidor Buck DC-DC
    Law("buck_D", "Ciclo de trabajo Buck", ("V_out", "V_in"), "D_buck", "D (Buck)", "",
        "D = V_out / V_in",
        lambda s: s["V_out"] / s["V_in"] if 0 < s["V_out"] < s["V_in"] else None),
    # 64. Convertidor Boost DC-DC
    Law("boost_D", "Ciclo de trabajo Boost", ("V_out", "V_in"), "D_boost", "D (Boost)", "",
        "D = 1 − V_in / V_out",
        lambda s: 1.0 - (s["V_in"] / s["V_out"]) if 0 < s["V_in"] < s["V_out"] else None),
    # 65. Ruido térmico Johnson-Nyquist
    Law("thermal_vn", "Tensión eficaz de ruido térmico", ("T_K", "R", "B_Hz"), "v_noise", "v_n", "V",
        "v_n = √(4·k_B·T·R·B)",
        lambda s: math.sqrt(4.0 * _K_BOLTZ * s["T_K"] * s["R"] * s["B_Hz"]) if s["T_K"] > 0 and s["R"] >= 0 and s["B_Hz"] >= 0 else None),
    # 66. Fórmula de Friis (2 etapas en cascada)
    Law("friis_F", "Factor de ruido total de Friis (2 etapas)", ("F1", "F2", "G1"), "F_tot", "F_tot", "",
        "F_tot = F₁ + (F₂ − 1) / G₁",
        lambda s: s["F1"] + (s["F2"] - 1.0) / s["G1"] if s["F1"] >= 1.0 and s["F2"] >= 1.0 and s["G1"] > 0 else None),
    Law("friis_NF", "Figura de ruido total NF (dB)", ("F_tot",), "NF_tot_dB", "NF_tot", "dB",
        "NF = 10·log₁₀(F_tot)",
        lambda s: 10.0 * math.log10(s["F_tot"]) if s["F_tot"] >= 1.0 else None),
    # 67. Parámetros S sin pérdidas
    Law("sparam_S21", "Transmisión |S₂₁| en red sin pérdidas", ("S11_mag",), "S21_mag", "|S₂₁|", "",
        "|S₂₁| = √(1 − |S₁₁|²)",
        lambda s: math.sqrt(1.0 - s["S11_mag"] ** 2) if 0.0 <= s["S11_mag"] <= 1.0 else None),
    Law("sparam_IL", "Pérdidas de inserción (IL)", ("S21_mag",), "IL_dB", "IL", "dB",
        "IL = −20·log₁₀(|S₂₁|)",
        lambda s: -20.0 * math.log10(s["S21_mag"]) if 0.0 < s["S21_mag"] <= 1.0 else None),
    # 68. Neper a dB
    Law("np_to_db", "Conversión Neper a dB", ("alpha_Np",), "alpha_dB", "α", "dB",
        "α(dB) = 8.68589 · α(Np)",
        lambda s: 8.685889638 * s["alpha_Np"]),
    # 69. Temporizador 555 astable
    Law("ne555_f", "Frecuencia de 555 astable", ("RA", "RB", "C"), "f_555", "f_555", "Hz",
        "f = 1.44 / ((R_A + 2·R_B)·C)",
        lambda s: 1.44 / ((s["RA"] + 2.0 * s["RB"]) * s["C"]) if (s["RA"] + 2.0 * s["RB"]) > 0 and s["C"] > 0 else None),
    # 70. Regulador Zener
    Law("zener_Rs", "Resistencia limitadora Zener", ("V_in", "V_Z", "I_Z", "I_L"), "R_s_zener", "R_s", "Ω",
        "R_s = (V_in − V_Z) / (I_Z + I_L)",
        lambda s: (s["V_in"] - s["V_Z"]) / (s["I_Z"] + s["I_L"]) if s["V_in"] > s["V_Z"] and (s["I_Z"] + s["I_L"]) > 0 else None),
)

# ---------------------------------------------------------------------------
# PAQUETE 8 (Mejoras 71-80): PPE/Math, Digital, Señales y Aeroespacial
# ---------------------------------------------------------------------------
MIXED_LAWS_WAVE2: tuple[Law, ...] = (
    # 71. Teorema del Límite Central (error estándar)
    Law("clt_se", "Error estándar de la media muestral (TLC)", ("sigma", "n_samp"), "se_mean", "σ_x̄", "",
        "σ_x̄ = σ / √n",
        lambda s: s["sigma"] / math.sqrt(s["n_samp"]) if s["sigma"] >= 0 and s["n_samp"] >= 1 else None),
    # 72. Margen de error IC 95 %
    Law("ci95_me", "Margen de error del IC 95 %", ("se_mean",), "ME_95", "ME (95%)", "",
        "ME = 1.96 · σ_x̄",
        lambda s: 1.9599639845 * s["se_mean"] if s["se_mean"] >= 0 else None),
    # 73. Entropía de Shannon binaria
    Law("binary_entropy", "Entropía binaria de Shannon H(p)", ("p_bin",), "H_bin", "H(p)", "bits",
        "H(p) = −p·log₂(p) − (1−p)·log₂(1−p)",
        lambda s: (0.0 if s["p_bin"] in (0.0, 1.0) else -(s["p_bin"] * math.log2(s["p_bin"]) + (1.0 - s["p_bin"]) * math.log2(1.0 - s["p_bin"])))
        if 0.0 <= s["p_bin"] <= 1.0 else None),
    # 74. Crecimiento exponencial / tiempo de duplicación
    Law("doubling_time", "Tiempo de duplicación exponencial", ("r_rate",), "t_double", "t₂", "",
        "t₂ = ln(2) / r",
        lambda s: math.log(2.0) / s["r_rate"] if s["r_rate"] > 0 else None),
    # 75. Ley de Amdahl
    Law("amdahl", "Aceleración máxima (Ley de Amdahl)", ("p_par", "N_cores"), "S_amdahl", "Speedup", "×",
        "S = 1 / ((1 − p) + p / N)",
        lambda s: 1.0 / ((1.0 - s["p_par"]) + s["p_par"] / s["N_cores"]) if 0.0 <= s["p_par"] <= 1.0 and s["N_cores"] >= 1 else None),
    # 76. Resolución LSB de ADC/DAC
    Law("adc_lsb", "Resolución LSB de ADC/DAC", ("V_ref", "N_bits"), "LSB_V", "LSB", "V",
        "LSB = V_ref / 2^N",
        lambda s: s["V_ref"] / (2.0 ** s["N_bits"]) if s["V_ref"] > 0 and 1 <= s["N_bits"] <= 32 else None),
    # 77. Bits de paridad de código Hamming
    Law("hamming_r", "Bits de paridad mínimos de Hamming", ("m_data",), "r_hamming", "r_paridad", "bits",
        "2^r ≥ m + r + 1",
        lambda s: float(next(r for r in range(1, 32) if (1 << r) >= int(round(s["m_data"])) + r + 1)) if s["m_data"] >= 1 else None),
    # 78. Filtro FIR Hamming (orden y retardo de grupo)
    Law("fir_order", "Orden estimado de filtro FIR (ventana Hamming)", ("df_norm",), "N_fir", "N_FIR", "",
        "N ≈ ⌈3.3 / ΔF⌉",
        lambda s: float(math.ceil(3.3 / s["df_norm"])) if 0 < s["df_norm"] < 0.5 else None),
    Law("fir_gd", "Retardo de grupo de FIR fase lineal", ("N_fir",), "tau_g", "τ_g", "muestras",
        "τ_g = (N − 1) / 2",
        lambda s: 0.5 * (s["N_fir"] - 1.0) if s["N_fir"] >= 1 else None),
    # 79. Modulación AM y FM (Carson)
    Law("am_Ptot", "Potencia total en modulación AM", ("P_c", "m_am"), "P_am", "P_AM", "W",
        "P_t = P_c · (1 + m² / 2)",
        lambda s: s["P_c"] * (1.0 + 0.5 * (s["m_am"] ** 2)) if s["P_c"] >= 0 and s["m_am"] >= 0 else None),
    Law("fm_carson", "Ancho de banda FM (Regla de Carson)", ("df_fm", "fm_max"), "BW_fm", "BW_FM", "Hz",
        "BW = 2 · (Δf + f_m)",
        lambda s: 2.0 * (s["df_fm"] + s["fm_max"]) if s["df_fm"] >= 0 and s["fm_max"] > 0 else None),
    # 80. Órbita elíptica: semieje mayor, excentricidad, Vis-Viva
    Law("orbit_a", "Semieje mayor de órbita elíptica", ("r_p", "r_a"), "a_orb", "a", "km",
        "a = (r_p + r_a) / 2",
        lambda s: 0.5 * (s["r_p"] + s["r_a"]) if 0 < s["r_p"] <= s["r_a"] else None),
    Law("orbit_e", "Excentricidad orbital", ("r_p", "r_a"), "e_orb", "e", "",
        "e = (r_a − r_p) / (r_a + r_p)",
        lambda s: (s["r_a"] - s["r_p"]) / (s["r_a"] + s["r_p"]) if 0 < s["r_p"] <= s["r_a"] else None),
    Law("orbit_visviva", "Ecuación Vis-Viva (velocidad orbital)", ("mu_km3", "r_km", "a_orb"), "v_visviva", "v", "km/s",
        "v = √(μ·(2/r − 1/a))",
        lambda s: math.sqrt(s["mu_km3"] * (2.0 / s["r_km"] - 1.0 / s["a_orb"])) if s["mu_km3"] > 0 and s["r_km"] > 0 and s["a_orb"] > 0 and (2.0 / s["r_km"] - 1.0 / s["a_orb"]) >= 0 else None),
)

__all__ = [
    "CIRCUIT_LAWS_WAVE2",
    "MIXED_LAWS_WAVE2",
    "PHYSICS_LAWS_WAVE2",
]
