# SPDX-License-Identifier: MIT
"""Catálogo ampliado de 30 familias deductivas verificables para los 6 laboratorios de AcademicCore.

Cada ley es puramente determinista, con guarda de dominio (fail-closed) y fórmula explícita
para traza paso a paso en ``deductive_chain.deduce()``:
- Física / EAFO (1-10): lentes delgadas, Snell, Doppler acústico, gas ideal, Carnot,
  condensador plano, solenoide, efecto fotoeléctrico, De Broglie, decaimiento radiactivo.
- Circuitos / CEM (11-20): divisor de corriente, resonancia RLC, transformador ideal,
  dBm<->mW, Op-Amp inv/no-inv, diodo DC, BJT activa, MOSFET saturación, λ/4, reactancias.
- Matemáticas / PPE (21-24): Normal N(μ,σ), Exponencial Exp(λ), Uniforme U(a,b), vectores.
- Lógica Digital (25-26): memoria/direccionamiento, temporización síncrona setup/hold.
- Señales y Sistemas (27-28): Shannon-Hartley, cuantificación PCM (SQNR y paso Δ).
- Aeroespacial (29-30): cohete Tsiolkovsky, presupuesto de enlace RF (Link Budget completo).
"""

from __future__ import annotations

import math

from academic_core.application.deductive_chain import Law

_C0 = 299_792_458.0
_H_PLANCK = 6.62607015e-34
_E_CHARGE = 1.602176634e-19
_EPS0 = 8.8541878128e-12
_MU0 = 4.0 * math.pi * 1e-7
_R_GAS = 8.314462618
_K_BOLTZ = 1.380649e-23
_G0 = 9.80665

# ---------------------------------------------------------------------------
# PAQUETE 1 (Mejoras 1-10): Física y EAFO
# ---------------------------------------------------------------------------
PHYSICS_LAWS_EXTENDED: tuple[Law, ...] = (
    # 1. Óptica geométrica: lentes delgadas, potencia y aumento
    Law("lens_s_prime", "Ecuación de Gauss para lentes delgadas", ("f_lens", "s_obj"), "s_img", "s'", "m",
        "1/s' = 1/f − 1/s",
        lambda s: 1.0 / (1.0 / s["f_lens"] - 1.0 / s["s_obj"]) if s["f_lens"] != 0 and s["s_obj"] != 0 and abs(1.0 / s["f_lens"] - 1.0 / s["s_obj"]) > 1e-12 else None),
    Law("lens_mag", "Aumento lateral de lente delgada", ("s_img", "s_obj"), "M_lens", "M", "",
        "M = −s' / s",
        lambda s: -s["s_img"] / s["s_obj"] if s["s_obj"] != 0 else None),
    Law("lens_diopters", "Potencia óptica en dioptrías", ("f_lens",), "P_diop", "P_óptica", "D",
        "P = 1 / f",
        lambda s: 1.0 / s["f_lens"] if s["f_lens"] != 0 else None),
    # 2. Ley de Snell
    Law("snell_theta2", "Ley de Snell (ángulo refractado)", ("n_idx", "n2_idx", "theta1_deg"), "theta2_deg", "θ₂", "°",
        "θ₂ = arcsin((n₁/n₂)·sin(θ₁))",
        lambda s: math.degrees(math.asin((s["n_idx"] / s["n2_idx"]) * math.sin(math.radians(s["theta1_deg"]))))
        if s["n2_idx"] > 0 and abs((s["n_idx"] / s["n2_idx"]) * math.sin(math.radians(s["theta1_deg"]))) <= 1.0 else None),
    # 3. Efecto Doppler acústico (fuente acercándose, observador en reposo o móvil)
    Law("doppler_obs", "Efecto Doppler acústico", ("f_src", "v_snd", "v_obs", "v_src"), "f_obs", "f'", "Hz",
        "f' = f·(v + v_o) / (v − v_s)",
        lambda s: s["f_src"] * (s["v_snd"] + s["v_obs"]) / (s["v_snd"] - s["v_src"]) if s["v_snd"] > s["v_src"] else None),
    # 4. Gas ideal (P·V = n·R·T y energía interna monoatómica)
    Law("ideal_gas_P", "Ley de los gases ideales (presión)", ("n_mol", "T_K", "V_m3"), "P_Pa", "P", "Pa",
        "P = n·R·T / V",
        lambda s: s["n_mol"] * _R_GAS * s["T_K"] / s["V_m3"] if s["V_m3"] > 0 and s["T_K"] > 0 else None),
    Law("ideal_gas_U", "Energía interna de gas ideal monoatómico", ("n_mol", "T_K"), "U_gas", "U", "J",
        "U = (3/2)·n·R·T",
        lambda s: 1.5 * s["n_mol"] * _R_GAS * s["T_K"] if s["T_K"] > 0 else None),
    # 5. Rendimiento de Carnot
    Law("carnot_eta", "Rendimiento máximo de Carnot", ("T_hot", "T_cold"), "eta_carnot", "η_Carnot", "",
        "η_C = 1 − T_f / T_c",
        lambda s: 1.0 - s["T_cold"] / s["T_hot"] if 0 < s["T_cold"] < s["T_hot"] else None),
    # 6. Condensador plano (C, Q, U_C)
    Law("cap_parallel", "Capacidad de condensador de placas paralelas", ("eps_r", "A_m2", "d_m"), "C_F", "C", "F",
        "C = ε₀·ε_r·A / d",
        lambda s: _EPS0 * s["eps_r"] * s["A_m2"] / s["d_m"] if s["d_m"] > 0 and s["A_m2"] > 0 and s["eps_r"] >= 1.0 else None),
    Law("cap_energy", "Energía almacenada en condensador", ("C_F", "V"), "U_cap", "U_C", "J",
        "U_C = ½·C·V²",
        lambda s: 0.5 * s["C_F"] * (s["V"] ** 2) if s["C_F"] >= 0 else None),
    # 7. Solenoide ideal y energía magnética
    Law("solenoid_B", "Campo magnético en solenoide ideal", ("n_turns_m", "I"), "B_T", "B", "T",
        "B = μ₀·n·I",
        lambda s: _MU0 * s["n_turns_m"] * s["I"] if s["n_turns_m"] > 0 else None),
    Law("inductor_energy", "Energía magnética en bobina", ("L_H", "I"), "U_ind", "U_L", "J",
        "U_L = ½·L·I²",
        lambda s: 0.5 * s["L_H"] * (s["I"] ** 2) if s["L_H"] >= 0 else None),
    # 8. Efecto fotoeléctrico
    Law("photoelec_Ek", "Energía cinética máxima fotoeléctrica", ("f", "phi_eV"), "Ek_photo_eV", "E_k,max", "eV",
        "E_k,max = h·f/e − φ",
        lambda s: (_H_PLANCK * s["f"] / _E_CHARGE) - s["phi_eV"] if (_H_PLANCK * s["f"] / _E_CHARGE) >= s["phi_eV"] else None),
    # 9. Longitud de onda de De Broglie
    Law("de_broglie", "Longitud de onda de De Broglie", ("m", "v"), "lambda_dB", "λ_dB", "m",
        "λ = h / (m·v)",
        lambda s: _H_PLANCK / (s["m"] * s["v"]) if s["m"] > 0 and s["v"] > 0 else None),
    # 10. Decaimiento radiactivo
    Law("radio_lambda", "Constante de desintegración desde semivida", ("t_half",), "lam_dec", "λ_dec", "s⁻¹",
        "λ = ln(2) / t_{1/2}",
        lambda s: math.log(2.0) / s["t_half"] if s["t_half"] > 0 else None),
    Law("radio_Nt", "Ley de desintegración radiactiva", ("N0", "lam_dec", "t"), "N_t", "N(t)", "",
        "N(t) = N₀·e^(−λ·t)",
        lambda s: s["N0"] * math.exp(-s["lam_dec"] * s["t"]) if s["N0"] >= 0 and s["t"] >= 0 else None),
)

# ---------------------------------------------------------------------------
# PAQUETE 2 (Mejoras 11-20): Circuitos, Electrónica y CEM
# ---------------------------------------------------------------------------
CIRCUIT_LAWS_EXTENDED: tuple[Law, ...] = (
    # 11. Divisor de corriente
    Law("cdiv_I1", "Divisor de corriente (rama R1)", ("I_tot", "R1", "R2"), "I_R1", "I₁", "A",
        "I₁ = I_tot · R₂ / (R₁ + R₂)",
        lambda s: s["I_tot"] * s["R2"] / (s["R1"] + s["R2"]) if (s["R1"] + s["R2"]) > 0 else None),
    # 12. Resonancia RLC serie (f0, Q, BW)
    Law("rlc_f0", "Frecuencia de resonancia RLC", ("L", "C"), "f0_rlc", "f₀", "Hz",
        "f₀ = 1 / (2π√(L·C))",
        lambda s: 1.0 / (2.0 * math.pi * math.sqrt(s["L"] * s["C"])) if s["L"] > 0 and s["C"] > 0 else None),
    Law("rlc_Q", "Factor de calidad Q en RLC serie", ("L", "C", "R"), "Q_rlc", "Q", "",
        "Q = (1/R)·√(L/C)",
        lambda s: (1.0 / s["R"]) * math.sqrt(s["L"] / s["C"]) if s["R"] > 0 and s["L"] > 0 and s["C"] > 0 else None),
    Law("rlc_BW", "Ancho de banda RLC a −3 dB", ("f0_rlc", "Q_rlc"), "BW_rlc", "BW", "Hz",
        "BW = f₀ / Q",
        lambda s: s["f0_rlc"] / s["Q_rlc"] if s["Q_rlc"] > 0 else None),
    # 13. Transformador ideal
    Law("trafo_V2", "Tensión secundaria en transformador ideal", ("V1", "N1", "N2"), "V2", "V₂", "V",
        "V₂ = V₁ · (N₂ / N₁)",
        lambda s: s["V1"] * (s["N2"] / s["N1"]) if s["N1"] > 0 else None),
    Law("trafo_Zref", "Impedancia reflejada al primario", ("N1", "N2", "ZL"), "Z_ref", "Z_ref", "Ω",
        "Z_ref = (N₁ / N₂)² · Z_L",
        lambda s: ((s["N1"] / s["N2"]) ** 2) * s["ZL"] if s["N2"] > 0 else None),
    # 14. Conversión dBm <-> W
    Law("w_to_dbm", "Potencia en dBm", ("P",), "P_dBm", "P", "dBm",
        "P(dBm) = 10·log₁₀(P / 1 mW)",
        lambda s: 10.0 * math.log10(s["P"] * 1000.0) if s["P"] > 0 else None),
    Law("dbm_to_w", "Potencia en vatios desde dBm", ("P_dBm",), "P", "P", "W",
        "P(W) = 10^((P_dBm − 30) / 10)",
        lambda s: 10.0 ** ((s["P_dBm"] - 30.0) / 10.0)),
    # 15. Amplificador operacional inversor y no inversor
    Law("opamp_inv", "Ganancia de Op-Amp inversor", ("Rf", "Rin"), "Av_inv", "A_v (inv)", "",
        "A_v = −R_f / R_in",
        lambda s: -s["Rf"] / s["Rin"] if s["Rin"] > 0 else None),
    Law("opamp_noninv", "Ganancia de Op-Amp no inversor", ("Rf", "Rin"), "Av_noninv", "A_v (no inv)", "",
        "A_v = 1 + R_f / R_in",
        lambda s: 1.0 + s["Rf"] / s["Rin"] if s["Rin"] > 0 else None),
    # 16. Diodo en continua
    Law("diode_ID", "Corriente de diodo en continua", ("V", "V_gamma", "R"), "I_D", "I_D", "A",
        "I_D = (V − V_γ) / R",
        lambda s: (s["V"] - s["V_gamma"]) / s["R"] if s["R"] > 0 and s["V"] >= s["V_gamma"] else None),
    # 17. BJT en activa
    Law("bjt_IC", "Corriente de colector BJT (activa)", ("beta_bjt", "I_B"), "I_C", "I_C", "A",
        "I_C = β · I_B",
        lambda s: s["beta_bjt"] * s["I_B"] if s["beta_bjt"] > 0 and s["I_B"] >= 0 else None),
    Law("bjt_gm", "Transconductancia BJT (T ≈ 300 K)", ("I_C",), "gm_bjt", "g_m", "S",
        "g_m = I_C / V_T (V_T = 25.85 mV)",
        lambda s: s["I_C"] / 0.025852 if s["I_C"] > 0 else None),
    # 18. MOSFET saturación (ya conectado, añadimos ganancia con RD)
    Law("mosfet_Av", "Ganancia en fuente común MOSFET", ("gm_mos", "RD"), "Av_mos", "A_v", "",
        "A_v = −g_m · R_D",
        lambda s: -s["gm_mos"] * s["RD"] if s["RD"] > 0 else None),
    # 19. Transformador de cuarto de onda λ/4
    Law("qwave_Zq", "Impedancia de adaptador λ/4", ("Z0", "ZL"), "Z_q", "Z_λ/4", "Ω",
        "Z_λ/4 = √(Z₀ · Z_L)",
        lambda s: math.sqrt(s["Z0"] * s["ZL"]) if s["Z0"] > 0 and s["ZL"] > 0 else None),
    # 20. Reactancias inductiva/capacitiva e impedancia serie
    Law("react_XL", "Reactancia inductiva", ("f", "L"), "X_L", "X_L", "Ω",
        "X_L = 2π·f·L",
        lambda s: 2.0 * math.pi * s["f"] * s["L"] if s["f"] >= 0 and s["L"] >= 0 else None),
    Law("react_XC", "Reactancia capacitiva", ("f", "C"), "X_C", "X_C", "Ω",
        "X_C = 1 / (2π·f·C)",
        lambda s: 1.0 / (2.0 * math.pi * s["f"] * s["C"]) if s["f"] > 0 and s["C"] > 0 else None),
)

# ---------------------------------------------------------------------------
# PAQUETE 3 (Mejoras 21-30): PPE/Math, Digital, Señales y Aeroespacial
# ---------------------------------------------------------------------------
PPE_LAWS_EXTENDED: tuple[Law, ...] = (
    # 21. Distribución Normal N(μ, σ)
    Law("norm_z", "Tipificación normal Z", ("x_norm", "mu_norm", "sigma_norm"), "Z_norm", "Z", "",
        "Z = (x − μ) / σ",
        lambda s: (s["x_norm"] - s["mu_norm"]) / s["sigma_norm"] if s["sigma_norm"] > 0 else None),
    Law("norm_cdf", "Probabilidad acumulada Normal P(X ≤ x)", ("Z_norm",), "P_norm_le", "P(X ≤ x)", "",
        "P(X ≤ x) = ½·(1 + erf(Z / √2))",
        lambda s: 0.5 * (1.0 + math.erf(s["Z_norm"] / math.sqrt(2.0)))),
    # 22. Distribución Exponencial Exp(λ)
    Law("exp_mean", "Media de Exponencial(λ)", ("lam_exp",), "E_exp", "E[X]", "",
        "E[X] = 1 / λ",
        lambda s: 1.0 / s["lam_exp"] if s["lam_exp"] > 0 else None),
    Law("exp_surv", "Supervivencia P(X > t) en Exponencial(λ)", ("lam_exp", "t_exp"), "P_exp_gt", "P(X > t)", "",
        "P(X > t) = e^(−λ·t)",
        lambda s: math.exp(-s["lam_exp"] * s["t_exp"]) if s["lam_exp"] > 0 and s["t_exp"] >= 0 else None),
    # 23. Distribución Uniforme U(a, b)
    Law("unif_mean", "Media de Uniforme U(a, b)", ("a_unif", "b_unif"), "E_unif", "E[X]", "",
        "E[X] = (a + b) / 2",
        lambda s: 0.5 * (s["a_unif"] + s["b_unif"]) if s["b_unif"] > s["a_unif"] else None),
    Law("unif_var", "Varianza de Uniforme U(a, b)", ("a_unif", "b_unif"), "Var_unif", "Var(X)", "",
        "Var(X) = (b − a)² / 12",
        lambda s: ((s["b_unif"] - s["a_unif"]) ** 2) / 12.0 if s["b_unif"] > s["a_unif"] else None),
)

DIGITAL_LAWS_EXTENDED: tuple[Law, ...] = (
    # 25. Memoria y direccionamiento
    Law("mem_addr_bits", "Bits de dirección de memoria", ("N_words",), "addr_bits", "n_addr", "bits",
        "n_addr = ⌈log₂(N_palabras)⌉",
        lambda s: float(math.ceil(math.log2(s["N_words"]))) if s["N_words"] >= 2 else None),
    Law("mem_kib", "Capacidad total de memoria en KiB", ("N_words", "word_bits"), "mem_KiB", "Capacidad", "KiB",
        "Capacidad = N_palabras · ancho_bits / (8 · 1024)",
        lambda s: (s["N_words"] * s["word_bits"]) / (8.0 * 1024.0) if s["N_words"] > 0 and s["word_bits"] > 0 else None),
    # 26. Temporización síncrona (Setup / f_max)
    Law("sync_Tmin", "Período mínimo de reloj (setup)", ("t_cq", "t_comb", "t_setup"), "T_min", "T_min", "ns",
        "T_min = t_cq + t_comb + t_setup",
        lambda s: s["t_cq"] + s["t_comb"] + s["t_setup"] if s["t_cq"] >= 0 and s["t_comb"] >= 0 and s["t_setup"] >= 0 else None),
    Law("sync_fmax", "Frecuencia máxima de reloj", ("T_min",), "f_max_MHz", "f_max", "MHz",
        "f_max = 1000 / T_min(ns)",
        lambda s: 1000.0 / s["T_min"] if s["T_min"] > 0 else None),
)

SIGNALS_LAWS_EXTENDED: tuple[Law, ...] = (
    # 27. Teorema de Shannon-Hartley
    Law("snr_lin", "SNR lineal desde dB", ("SNR_dB",), "SNR_lin", "SNR", "",
        "SNR = 10^(SNR_dB / 10)",
        lambda s: 10.0 ** (s["SNR_dB"] / 10.0)),
    Law("shannon_cap", "Capacidad de canal Shannon-Hartley", ("B_Hz", "SNR_lin"), "C_bps", "C", "bps",
        "C = B · log₂(1 + SNR)",
        lambda s: s["B_Hz"] * math.log2(1.0 + s["SNR_lin"]) if s["B_Hz"] > 0 and s["SNR_lin"] >= 0 else None),
    # 28. Cuantificación PCM (SQNR y paso Δ)
    Law("pcm_sqnr", "Relación señal a ruido de cuantificación PCM", ("N_bits",), "SQNR_dB", "SQNR", "dB",
        "SQNR = 6.02·N + 1.76 dB",
        lambda s: 6.02 * s["N_bits"] + 1.76 if s["N_bits"] >= 1 else None),
    Law("pcm_delta", "Paso de cuantificación uniforme Δ", ("V_pp", "N_bits"), "Delta_V", "Δ", "V",
        "Δ = V_pp / 2^N",
        lambda s: s["V_pp"] / (2.0 ** s["N_bits"]) if s["V_pp"] > 0 and 1 <= s["N_bits"] <= 32 else None),
)

AERO_LAWS_EXTENDED: tuple[Law, ...] = (
    # 29. Ecuación del cohete de Tsiolkovsky
    Law("tsiolkovsky_dv", "Ecuación del cohete de Tsiolkovsky", ("Isp_s", "m0_kg", "mf_kg"), "dv_rocket", "Δv", "m/s",
        "Δv = I_sp · g₀ · ln(m₀ / m_f)",
        lambda s: s["Isp_s"] * _G0 * math.log(s["m0_kg"] / s["mf_kg"]) if s["Isp_s"] > 0 and s["m0_kg"] > s["mf_kg"] > 0 else None),
    # 30. Presupuesto de enlace RF completo (Link Budget)
    Law("link_Prx", "Potencia recibida en enlace RF", ("EIRP_dBW", "FSPL_dB", "G_rx_dBi"), "Prx_dBW", "P_rx", "dBW",
        "P_rx = EIRP − FSPL + G_rx",
        lambda s: s["EIRP_dBW"] - s["FSPL_dB"] + s["G_rx_dBi"]),
    Law("link_CN0", "Relación portadora a densidad de ruido C/N₀", ("Prx_dBW", "T_sys_K"), "CN0_dBHz", "C/N₀", "dBHz",
        "C/N₀ = P_rx − 10·log₁₀(k_B·T_sys)",
        lambda s: s["Prx_dBW"] - 10.0 * math.log10(_K_BOLTZ * s["T_sys_K"]) if s["T_sys_K"] > 0 else None),
    Law("link_EbN0", "Energía por bit a densidad de ruido E_b/N₀", ("CN0_dBHz", "Rb_bps"), "EbN0_dB", "E_b/N₀", "dB",
        "E_b/N₀ = C/N₀ − 10·log₁₀(R_b)",
        lambda s: s["CN0_dBHz"] - 10.0 * math.log10(s["Rb_bps"]) if s["Rb_bps"] > 0 else None),
)


def vector_dot_and_angle(u: list[float], v: list[float]) -> dict[str, float]:
    """Mejora 24: norma euclidiana, producto escalar y ángulo entre dos vectores en R^n."""
    if len(u) != len(v) or not u:
        raise ValueError("Los vectores deben tener la misma dimensión no nula.")
    nu = math.sqrt(sum(a * a for a in u))
    nv = math.sqrt(sum(b * b for b in v))
    dot = sum(a * b for a, b in zip(u, v))
    if nu == 0 or nv == 0:
        raise ValueError("Vector nulo: ángulo indefinido.")
    cos_t = max(-1.0, min(1.0, dot / (nu * nv)))
    return {
        "norm_u": nu,
        "norm_v": nv,
        "dot": dot,
        "angle_deg": math.degrees(math.acos(cos_t)),
    }


__all__ = [
    "AERO_LAWS_EXTENDED",
    "CIRCUIT_LAWS_EXTENDED",
    "DIGITAL_LAWS_EXTENDED",
    "PHYSICS_LAWS_EXTENDED",
    "PPE_LAWS_EXTENDED",
    "SIGNALS_LAWS_EXTENDED",
    "vector_dot_and_angle",
]
