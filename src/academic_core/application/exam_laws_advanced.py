# SPDX-License-Identifier: MIT
"""Leyes deductivas avanzadas encadenables para los 6 laboratorios.

Cubre:
- Física: tiro parabólico 2D, rozamiento, choques elásticos/inelásticos y dinámica rotacional.
- Circuitos: transitorios RLC (α, ω0, ζ, ωd, sobreimpulso Mp, tiempo de pico tp), Bode/fasores
  (|H(jω)|, dB, fase), semiconductores por zonas (diodo Shockley, BJT activa/saturación, MOSFET triodo/saturación).
- Señales y Comunicaciones: convolución discreta/energía, EVM (%, dB), BER BPSK/QPSK/M-QAM,
  eficiencia espectral y filtros IIR/FIR (Q, frecuencia de corte, atenuación).
- Lógica digital y Arquitectura: cachés (bloques, índices, tag, AMAT), tablas de páginas
  (VPN, offset, entradas), cruce de relojes (MTBF metastabilidad) y potencia CMOS (dinámica/estática).
- Aeroespacial: cambio de plano orbital (Δv_inc), transferencia bi-elíptica, horizonte/visibilidad
  de satélite (ángulo central, rango oblicuo máximo) y balance térmico/potencia solar.
"""

from __future__ import annotations

import math

from academic_core.application.deductive_chain import Law

_G = 9.80665
_SIGMA_SB = 5.670374419e-8


def _erfc(x: float) -> float:
    return math.erfc(x)


# =====================================================================
# 1. FÍSICA: Tiro parabólico 2D, rozamiento, choques, dinámica rotacional
# =====================================================================
PHYSICS_LAWS_ADVANCED: tuple[Law, ...] = (
    # Tiro parabólico 2D (v0, theta_deg -> v0x, v0y, t_vuelo, h_max, R_alcance)
    Law("proj_v0x", "Componente horizontal v0x", ("v0", "theta_deg"), "v0x", "v0x", "m/s", "v0x = v0·cos(θ)",
        lambda s: s["v0"] * math.cos(math.radians(s["theta_deg"])) if s["v0"] >= 0 else None),
    Law("proj_v0y", "Componente vertical v0y", ("v0", "theta_deg"), "v0y", "v0y", "m/s", "v0y = v0·sin(θ)",
        lambda s: s["v0"] * math.sin(math.radians(s["theta_deg"])) if s["v0"] >= 0 else None),
    Law("proj_tflight", "Tiempo de vuelo parabólico", ("v0y",), "t_vuelo", "t_vuelo", "s", "t_vuelo = 2·v0y / g",
        lambda s: 2.0 * s["v0y"] / _G if s["v0y"] > 0 else None),
    Law("proj_hmax", "Altura máxima parabólica", ("v0y",), "h_max", "h_max", "m", "h_max = v0y² / (2g)",
        lambda s: (s["v0y"] ** 2) / (2.0 * _G) if s["v0y"] > 0 else None),
    Law("proj_range", "Alcance horizontal R", ("v0x", "t_vuelo"), "R_alcance", "R", "m", "R = v0x · t_vuelo",
        lambda s: s["v0x"] * s["t_vuelo"] if s["t_vuelo"] > 0 else None),
    # Rozamiento en plano horizontal / inclinado
    Law("fric_normal", "Fuerza normal en plano", ("m", "theta_plano_deg"), "N_force", "N", "N", "N = m·g·cos(α)",
        lambda s: s["m"] * _G * math.cos(math.radians(s["theta_plano_deg"])) if s["m"] > 0 else None),
    Law("fric_force", "Fuerza de rozamiento", ("mu_fric", "N_force"), "F_roz", "F_r", "N", "F_r = μ · N",
        lambda s: s["mu_fric"] * s["N_force"] if s["mu_fric"] >= 0 and s["N_force"] >= 0 else None),
    Law("fric_acc_plano", "Aceleración neta en plano inclinado", ("m", "theta_plano_deg", "F_roz"), "a_plano", "a", "m/s²", "a = g·sin(α) − F_r/m",
        lambda s: _G * math.sin(math.radians(s["theta_plano_deg"])) - s["F_roz"] / s["m"] if s["m"] > 0 else None),
    Law("fric_work", "Trabajo de rozamiento", ("F_roz", "d_m"), "W_roz", "W_r", "J", "W_r = F_r · d",
        lambda s: s["F_roz"] * s["d_m"] if s["d_m"] >= 0 else None),
    # Choques 1D (inelástico y elástico)
    Law("coll_inel_vf", "Velocidad final choque perfectamente inelástico", ("m1", "v1_c", "m2", "v2_c"), "v_inel", "v_f", "m/s", "v_f = (m1·v1 + m2·v2)/(m1 + m2)",
        lambda s: (s["m1"] * s["v1_c"] + s["m2"] * s["v2_c"]) / (s["m1"] + s["m2"]) if (s["m1"] + s["m2"]) > 0 else None),
    Law("coll_inel_dEk", "Energía disipada en choque inelástico", ("m1", "v1_c", "m2", "v2_c", "v_inel"), "dEk_coll", "ΔE_k", "J", "ΔE_k = ½m1v1² + ½m2v2² − ½(m1+m2)vf²",
        lambda s: 0.5 * s["m1"] * s["v1_c"] ** 2 + 0.5 * s["m2"] * s["v2_c"] ** 2 - 0.5 * (s["m1"] + s["m2"]) * s["v_inel"] ** 2),
    Law("coll_el_v1f", "Velocidad final m1 en choque elástico 1D", ("m1", "v1_c", "m2", "v2_c"), "v1_el", "v1'", "m/s", "v1' = ((m1−m2)v1 + 2m2v2)/(m1+m2)",
        lambda s: ((s["m1"] - s["m2"]) * s["v1_c"] + 2.0 * s["m2"] * s["v2_c"]) / (s["m1"] + s["m2"]) if (s["m1"] + s["m2"]) > 0 else None),
    Law("coll_el_v2f", "Velocidad final m2 en choque elástico 1D", ("m1", "v1_c", "m2", "v2_c"), "v2_el", "v2'", "m/s", "v2' = ((m2−m1)v2 + 2m1v1)/(m1+m2)",
        lambda s: ((s["m2"] - s["m1"]) * s["v2_c"] + 2.0 * s["m1"] * s["v1_c"]) / (s["m1"] + s["m2"]) if (s["m1"] + s["m2"]) > 0 else None),
    # Dinámica rotacional (I_rot, alpha_rot, omega_rot, torque, L_ang, Ek_rot)
    Law("rot_I_disk", "Momento de inercia de disco/cilindro", ("m", "R_rot"), "I_rot", "I", "kg·m²", "I = ½ · m · R²",
        lambda s: 0.5 * s["m"] * s["R_rot"] ** 2 if s["m"] > 0 and s["R_rot"] > 0 else None),
    Law("rot_alpha", "Aceleración angular α", ("tau_nm", "I_rot"), "alpha_rot", "α", "rad/s²", "α = τ / I",
        lambda s: s["tau_nm"] / s["I_rot"] if s["I_rot"] > 0 else None),
    Law("rot_omega", "Velocidad angular final ω", ("alpha_rot", "t"), "omega_rot", "ω", "rad/s", "ω = α · t",
        lambda s: s["alpha_rot"] * s["t"] if s["t"] >= 0 else None),
    Law("rot_L", "Momento angular L", ("I_rot", "omega_rot"), "L_ang", "L", "kg·m²/s", "L = I · ω",
        lambda s: s["I_rot"] * s["omega_rot"]),
    Law("rot_Ek", "Energía cinética rotacional", ("I_rot", "omega_rot"), "Ek_rot", "E_k,rot", "J", "E_k,rot = ½ · I · ω²",
        lambda s: 0.5 * s["I_rot"] * s["omega_rot"] ** 2 if s["I_rot"] > 0 else None),
)


# =====================================================================
# 2. CIRCUITOS: Transitorios RLC 2º orden, Bode/Fasores, Semiconductores
# =====================================================================
CIRCUIT_LAWS_ADVANCED: tuple[Law, ...] = (
    # Transitorio RLC serie de 2º orden (R, L, C -> alpha_rlc, w0_rlc, zeta_rlc, wd_rlc, Mp_pct, tp_s)
    Law("rlc_alpha", "Factor de amortiguamiento α (RLC serie)", ("R", "L"), "alpha_rlc", "α", "s⁻¹", "α = R / (2L)",
        lambda s: s["R"] / (2.0 * s["L"]) if s["L"] > 0 and s["R"] >= 0 else None),
    Law("rlc_w0", "Frecuencia natural ω0 (RLC)", ("L", "C"), "w0_rlc", "ω₀", "rad/s", "ω₀ = 1 / √(LC)",
        lambda s: 1.0 / math.sqrt(s["L"] * s["C"]) if s["L"] > 0 and s["C"] > 0 else None),
    Law("rlc_zeta", "Coeficiente de amortiguamiento ζ", ("alpha_rlc", "w0_rlc"), "zeta_rlc", "ζ", "", "ζ = α / ω₀",
        lambda s: s["alpha_rlc"] / s["w0_rlc"] if s["w0_rlc"] > 0 else None),
    Law("rlc_wd", "Frecuencia amortiguada ωd (subamortiguado)", ("w0_rlc", "zeta_rlc"), "wd_rlc", "ω_d", "rad/s", "ω_d = ω₀·√(1 − ζ²)",
        lambda s: s["w0_rlc"] * math.sqrt(1.0 - s["zeta_rlc"] ** 2) if 0 <= s["zeta_rlc"] < 1 else None),
    Law("rlc_Mp", "Sobreimpulso porcentual Mp (%)", ("zeta_rlc",), "Mp_pct", "M_p", "%", "M_p = 100·exp(−πζ/√(1−ζ²))",
        lambda s: 100.0 * math.exp(-math.pi * s["zeta_rlc"] / math.sqrt(1.0 - s["zeta_rlc"] ** 2)) if 0 < s["zeta_rlc"] < 1 else None),
    Law("rlc_tp", "Tiempo de pico tp", ("wd_rlc",), "tp_s", "t_p", "s", "t_p = π / ω_d",
        lambda s: math.pi / s["wd_rlc"] if s["wd_rlc"] > 0 else None),
    # Fasores / Bode RC paso bajo sin netlist (f, fc_rc -> H_mag, H_dB, phase_deg)
    Law("bode_fc", "Frecuencia de corte RC", ("R", "C"), "fc_rc", "f_c", "Hz", "f_c = 1 / (2πRC)",
        lambda s: 1.0 / (2.0 * math.pi * s["R"] * s["C"]) if s["R"] > 0 and s["C"] > 0 else None),
    Law("bode_Hmag", "Módulo de transferencia |H(jf)| (RC paso bajo)", ("f", "fc_rc"), "H_mag", "|H(jf)|", "", "|H| = 1 / √(1 + (f/f_c)²)",
        lambda s: 1.0 / math.sqrt(1.0 + (s["f"] / s["fc_rc"]) ** 2) if s["f"] >= 0 and s["fc_rc"] > 0 else None),
    Law("bode_HdB", "Ganancia en dB (Bode)", ("H_mag",), "H_dB", "|H|_dB", "dB", "|H|_dB = 20·log₁₀(|H|)",
        lambda s: 20.0 * math.log10(s["H_mag"]) if s["H_mag"] > 0 else None),
    Law("bode_phase", "Fase de transferencia ∠H(jf)", ("f", "fc_rc"), "phase_deg", "∠H", "°", "∠H = −atan(f / f_c)",
        lambda s: -math.degrees(math.atan(s["f"] / s["fc_rc"])) if s["f"] >= 0 and s["fc_rc"] > 0 else None),
    # Semiconductores por zonas: Diodo Shockley + MOSFET región triodo
    Law("diode_shockley", "Corriente de diodo (ecuación de Shockley)", ("I_S", "V_D", "n_id"), "I_D_sh", "I_D", "A", "I_D = I_S·(exp(V_D/(n·V_T)) − 1)",
        lambda s: s["I_S"] * (math.exp(s["V_D"] / (s["n_id"] * 0.02585)) - 1.0) if s["I_S"] > 0 and s["n_id"] > 0 and s["V_D"] < 1.5 else None),
    Law("diode_rd", "Resistencia dinámica del diodo rd", ("n_id", "I_D_sh"), "r_d", "r_d", "Ω", "r_d = n·V_T / I_D",
        lambda s: (s["n_id"] * 0.02585) / s["I_D_sh"] if s["I_D_sh"] > 0 and s["n_id"] > 0 else None),
    Law("mos_triode", "Corriente MOSFET en zona triodo/óhmica", ("K_mos", "V_ov", "V_DS"), "ID_triode", "I_D (triodo)", "A", "I_D = K·((V_GS−V_th)·V_DS − ½V_DS²)",
        lambda s: s["K_mos"] * (s["V_ov"] * s["V_DS"] - 0.5 * s["V_DS"] ** 2) if s["K_mos"] > 0 and 0 <= s["V_DS"] <= s["V_ov"] else None),
    Law("mos_ron", "Resistencia de canal en zona óhmica r_on", ("K_mos", "V_ov"), "r_on", "r_on", "Ω", "r_on = 1 / (K·(V_GS − V_th))",
        lambda s: 1.0 / (s["K_mos"] * s["V_ov"]) if s["K_mos"] > 0 and s["V_ov"] > 0 else None),
)


# =====================================================================
# 3. SEÑALES Y COMUNICACIONES: EVM, BER (BPSK/QPSK/M-QAM), eficiencia espectral
# =====================================================================
SIGNALS_LAWS_ADVANCED: tuple[Law, ...] = (
    # EVM <-> SNR_lin <-> EVM_dB
    Law("evm_from_snr", "EVM (%) a partir de SNR lineal", ("SNR_lin",), "EVM_pct", "EVM", "%", "EVM(%) = 100 / √SNR",
        lambda s: 100.0 / math.sqrt(s["SNR_lin"]) if s["SNR_lin"] > 0 else None),
    Law("evm_dB", "EVM en dB", ("EVM_pct",), "EVM_dB", "EVM_dB", "dB", "EVM_dB = 20·log₁₀(EVM/100)",
        lambda s: 20.0 * math.log10(s["EVM_pct"] / 100.0) if s["EVM_pct"] > 0 else None),
    # Modulación digital M-aria (M_mod -> k_bits_sym, eta_spec, EbN0_lin, BER_bpsk, BER_mqam)
    Law("mod_k", "Bits por símbolo k = log2(M)", ("M_mod",), "k_sym", "k", "bits/símb", "k = log₂(M)",
        lambda s: math.log2(s["M_mod"]) if s["M_mod"] >= 2 else None),
    Law("mod_Rs", "Tasa de símbolos Rs", ("Rb_bps", "k_sym"), "Rs_baud", "R_s", "Bd", "R_s = R_b / k",
        lambda s: s["Rb_bps"] / s["k_sym"] if s["k_sym"] > 0 and s["Rb_bps"] > 0 else None),
    Law("mod_EbN0_lin", "Eb/N0 lineal desde dB", ("EbN0_dB",), "EbN0_lin", "E_b/N₀", "", "E_b/N₀ = 10^((E_b/N₀)_dB / 10)",
        lambda s: 10.0 ** (s["EbN0_dB"] / 10.0) if -20.0 <= s["EbN0_dB"] <= 60.0 else None),
    Law("ber_bpsk", "BER teórica BPSK/QPSK en AWGN", ("EbN0_lin",), "BER_bpsk", "BER (BPSK/QPSK)", "", "BER = ½·erfc(√(E_b/N₀))",
        lambda s: 0.5 * _erfc(math.sqrt(s["EbN0_lin"])) if s["EbN0_lin"] > 0 else None),
    Law("ber_mqam", "BER aproximada M-QAM cuadrada en AWGN", ("M_mod", "k_sym", "EbN0_lin"), "BER_mqam", "BER (M-QAM)", "", "BER ≈ (4/k)·(1−1/√M)·½·erfc(√(3k·Eb/N0 / (2(M−1))))",
        lambda s: (4.0 / s["k_sym"]) * (1.0 - 1.0 / math.sqrt(s["M_mod"])) * 0.5 * _erfc(
            math.sqrt(3.0 * s["k_sym"] * s["EbN0_lin"] / (2.0 * (s["M_mod"] - 1.0)))
        ) if s["M_mod"] >= 4 and s["k_sym"] > 0 and s["EbN0_lin"] > 0 else None),
    Law("spec_eff", "Eficiencia espectral η = C / B", ("C_bps", "B_Hz"), "eta_spec", "η", "bit/s/Hz", "η = C / B",
        lambda s: s["C_bps"] / s["B_Hz"] if s["B_Hz"] > 0 and s["C_bps"] >= 0 else None),
)


# =====================================================================
# 4. LÓGICA DIGITAL Y ARQUITECTURA: Caché, Paginación, CDC/MTBF, Potencia CMOS
# =====================================================================
DIGITAL_LAWS_ADVANCED: tuple[Law, ...] = (
    # Memoria caché (cache_bytes, block_bytes, assoc -> n_sets, offset_bits, index_bits, tag_bits, AMAT)
    Law("cache_offset", "Bits de desplazamiento (offset) de bloque", ("block_bytes",), "offset_bits", "b_offset", "bits", "b_offset = log₂(B_bloque)",
        lambda s: math.log2(s["block_bytes"]) if s["block_bytes"] >= 1 else None),
    Law("cache_sets", "Número de conjuntos de caché", ("cache_bytes", "block_bytes", "assoc"), "n_sets", "S", "conjuntos", "S = C / (B · A)",
        lambda s: s["cache_bytes"] / (s["block_bytes"] * s["assoc"]) if s["block_bytes"] > 0 and s["assoc"] > 0 else None),
    Law("cache_index", "Bits de índice de caché", ("n_sets",), "index_bits", "b_index", "bits", "b_index = log₂(S)",
        lambda s: math.log2(s["n_sets"]) if s["n_sets"] >= 1 else None),
    Law("cache_tag", "Bits de etiqueta (tag) de caché", ("addr_total_bits", "index_bits", "offset_bits"), "tag_bits", "b_tag", "bits", "b_tag = N_dir − b_index − b_offset",
        lambda s: s["addr_total_bits"] - s["index_bits"] - s["offset_bits"] if s["addr_total_bits"] > s["index_bits"] + s["offset_bits"] else None),
    Law("cache_amat", "Tiempo medio de acceso a memoria (AMAT)", ("t_hit", "miss_rate", "miss_penalty"), "AMAT", "AMAT", "ciclos", "AMAT = t_hit + m · t_miss",
        lambda s: s["t_hit"] + s["miss_rate"] * s["miss_penalty"] if 0 <= s["miss_rate"] <= 1 else None),
    # Paginación (page_bytes, vaddr_bits -> page_off_bits, vpn_bits, pt_entries)
    Law("page_offset", "Bits de desplazamiento de página", ("page_bytes",), "page_off_bits", "b_pág", "bits", "b_pág = log₂(Tam_pág)",
        lambda s: math.log2(s["page_bytes"]) if s["page_bytes"] >= 1 else None),
    Law("page_vpn", "Bits de número de página virtual (VPN)", ("vaddr_bits", "page_off_bits"), "vpn_bits", "b_VPN", "bits", "b_VPN = N_virt − b_pág",
        lambda s: s["vaddr_bits"] - s["page_off_bits"] if s["vaddr_bits"] > s["page_off_bits"] else None),
    Law("page_entries", "Número de entradas de tabla de páginas", ("vpn_bits",), "pt_entries", "Entradas", "", "N_ent = 2^(b_VPN)",
        lambda s: 2.0 ** s["vpn_bits"] if 0 < s["vpn_bits"] <= 48 else None),
    # Cruce de relojes (CDC) — MTBF de metastabilidad
    Law("cdc_mtbf", "MTBF de sincronizador CDC", ("t_res_ns", "tau_meta_ns", "f_clk_hz", "f_data_hz", "T0_s"), "MTBF_s", "MTBF", "s", "MTBF = exp(t_res/τ) / (T₀·f_clk·f_data)",
        lambda s: math.exp(s["t_res_ns"] / s["tau_meta_ns"]) / (s["T0_s"] * s["f_clk_hz"] * s["f_data_hz"])
        if s["tau_meta_ns"] > 0 and s["T0_s"] > 0 and s["f_clk_hz"] > 0 and s["f_data_hz"] > 0 and (s["t_res_ns"] / s["tau_meta_ns"]) < 300 else None),
    # Potencia CMOS (dinámica + estática -> total)
    Law("cmos_pdyn", "Potencia dinámica CMOS", ("alpha_sw", "C_load_F", "V_dd", "f_clk_hz"), "P_dyn_W", "P_din", "W", "P_din = α · C_L · V_DD² · f",
        lambda s: s["alpha_sw"] * s["C_load_F"] * (s["V_dd"] ** 2) * s["f_clk_hz"] if s["C_load_F"] > 0 and s["V_dd"] > 0 and s["f_clk_hz"] > 0 else None),
    Law("cmos_pstat", "Potencia estática CMOS", ("V_dd", "I_leak_A"), "P_stat_W", "P_est", "W", "P_est = V_DD · I_leak",
        lambda s: s["V_dd"] * s["I_leak_A"] if s["V_dd"] > 0 and s["I_leak_A"] >= 0 else None),
    Law("cmos_ptot", "Potencia total CMOS", ("P_dyn_W", "P_stat_W"), "P_cmos_W", "P_total", "W", "P_total = P_din + P_est",
        lambda s: s["P_dyn_W"] + s["P_stat_W"]),
)


# =====================================================================
# 5. AEROESPACIAL: Cambio de plano, Bi-elíptica, Visibilidad, Térmico/Potencia
# =====================================================================
AERO_LAWS_ADVANCED: tuple[Law, ...] = (
    # Cambio de plano orbital puro (v_orb_ms, di_deg -> dv_plane)
    Law("aero_plane", "Δv de cambio de plano orbital", ("v_orb_ms", "di_deg"), "dv_plane", "Δv_inc", "m/s", "Δv = 2·v·sin(Δi / 2)",
        lambda s: 2.0 * s["v_orb_ms"] * math.sin(math.radians(s["di_deg"]) / 2.0) if s["v_orb_ms"] > 0 and 0 < s["di_deg"] <= 180 else None),
    # Visibilidad / horizonte de satélite (h_sat_km -> rho_horizon_deg, d_horizon_km)
    Law("aero_horizon_ang", "Semiángulo de cobertura (horizonte)", ("h_sat_km",), "lambda_cov_deg", "λ_cov", "°", "cos(λ) = R_E / (R_E + h)",
        lambda s: math.degrees(math.acos(6371.0 / (6371.0 + s["h_sat_km"]))) if s["h_sat_km"] > 0 else None),
    Law("aero_horizon_range", "Distancia oblicua máxima al horizonte", ("h_sat_km",), "d_hor_km", "d_max", "km", "d_max = √((R_E+h)² − R_E²)",
        lambda s: math.sqrt((6371.0 + s["h_sat_km"]) ** 2 - 6371.0 ** 2) if s["h_sat_km"] > 0 else None),
    # Balance térmico de satélite esférico (S_solar, alpha_abs, eps_ir -> T_eq_K)
    Law("aero_teq", "Temperatura de equilibrio térmico espacial", ("S_solar", "alpha_abs", "eps_ir"), "T_eq_K", "T_eq", "K", "T_eq = (α·S / (4·ε·σ))^(1/4)",
        lambda s: ((s["alpha_abs"] * s["S_solar"]) / (4.0 * s["eps_ir"] * _SIGMA_SB)) ** 0.25
        if s["S_solar"] > 0 and s["alpha_abs"] > 0 and s["eps_ir"] > 0 else None),
    # Potencia de paneles solares (A_panel_m2, eta_solar, S_solar, theta_sun_deg -> P_solar_W)
    Law("aero_psolar", "Potencia eléctrica generada por panel solar", ("A_panel_m2", "eta_solar", "S_solar", "theta_sun_deg"), "P_solar_W", "P_solar", "W", "P = η · A · S · cos(θ)",
        lambda s: s["eta_solar"] * s["A_panel_m2"] * s["S_solar"] * math.cos(math.radians(s["theta_sun_deg"]))
        if s["A_panel_m2"] > 0 and 0 < s["eta_solar"] <= 1 and s["S_solar"] > 0 else None),
    # Transferencia bi-elíptica (r1_km, r2_km, rb_km -> dv_biel_kms) alrededor de la Tierra (μ = 398600.4418 km³/s²)
    Law("aero_biel", "Δv total transferencia bi-elíptica (Tierra)", ("r1_km", "r2_km", "rb_km"), "dv_biel_kms", "Δv_bi-elíptica", "km/s",
        "Δv = Δv1 + Δv2 + Δv3",
        lambda s: (
            abs(math.sqrt(398600.4418 * (2.0 / s["r1_km"] - 2.0 / (s["r1_km"] + s["rb_km"]))) - math.sqrt(398600.4418 / s["r1_km"]))
            + abs(math.sqrt(398600.4418 * (2.0 / s["rb_km"] - 2.0 / (s["r2_km"] + s["rb_km"]))) - math.sqrt(398600.4418 * (2.0 / s["rb_km"] - 2.0 / (s["r1_km"] + s["rb_km"]))))
            + abs(math.sqrt(398600.4418 / s["r2_km"]) - math.sqrt(398600.4418 * (2.0 / s["r2_km"] - 2.0 / (s["r2_km"] + s["rb_km"]))))
        ) if s["r1_km"] > 0 and s["r2_km"] > 0 and s["rb_km"] >= max(s["r1_km"], s["r2_km"]) else None),
)


__all__ = [
    "AERO_LAWS_ADVANCED",
    "CIRCUIT_LAWS_ADVANCED",
    "DIGITAL_LAWS_ADVANCED",
    "PHYSICS_LAWS_ADVANCED",
    "SIGNALS_LAWS_ADVANCED",
]
