# SPDX-License-Identifier: MIT
"""Leyes deductivas encadenables (61-80): Acústica, Termodinámica, Cuántica/Estado Sólido y Astrodinámica."""

from __future__ import annotations

import math

from academic_core.application.deductive_chain import Law

_H = 6.62607015e-34
_HBAR = _H / (2.0 * math.pi)
_Q = 1.602176634e-19
_R_GAS = 8.314462618
_G0 = 9.80665
_RE_KM = 6371.0
_MU_E_KM3 = 398_600.4418
_C = 299_792_458.0
_VT = 0.025852

THERMO_QUANTUM_ASTRO_LAWS: tuple[Law, ...] = (
    # 61. Nivel de intensidad sonora (dB)
    Law("ac_li_db", "Nivel de intensidad sonora L_I", ("I_ac",), "L_I_dB", "L_I", "dB", "L_I = 10·log₁₀(I / 10⁻¹²)",
        lambda s: 10.0 * math.log10(s["I_ac"] / 1e-12) if s["I_ac"] > 0 else None),
    # 62. Atenuación acústica por divergencia esférica
    Law("ac_att_dist", "Atenuación sonora por distancia", ("r1_m", "r2_m"), "dL_dist_dB", "ΔL", "dB", "ΔL = 20·log₁₀(r₂ / r₁)",
        lambda s: 20.0 * math.log10(s["r2_m"] / s["r1_m"]) if s["r1_m"] > 0 and s["r2_m"] > 0 else None),
    # 63. Tiempo de reverberación de Sabine T60
    Law("ac_sabine", "Tiempo de reverberación (Sabine)", ("V_room", "A_abs"), "T60_s", "T₆₀", "s", "T₆₀ = 0,161·V / A",
        lambda s: 0.161 * s["V_room"] / s["A_abs"] if s["V_room"] > 0 and s["A_abs"] > 0 else None),
    # 64. Conducción térmica (Ley de Fourier)
    Law("th_fourier", "Flujo de calor por conducción (Fourier)", ("k_th", "A_m2", "dT_K", "L_th"), "Qdot_W", "Q̇", "W", "Q̇ = k·A·ΔT / L",
        lambda s: s["k_th"] * s["A_m2"] * s["dT_K"] / s["L_th"] if s["k_th"] > 0 and s["A_m2"] > 0 and s["L_th"] > 0 else None),
    # 65. Temperatura final en expansión/compresión adiabática
    Law("th_adiab_t2", "Temperatura final proceso adiabático", ("T1_K", "V1_m3", "V2_m3", "gamma_ad"), "T2_K", "T₂", "K", "T₂ = T₁·(V₁/V₂)^(γ−1)",
        lambda s: s["T1_K"] * ((s["V1_m3"] / s["V2_m3"]) ** (s["gamma_ad"] - 1.0)) if s["T1_K"] > 0 and s["V1_m3"] > 0 and s["V2_m3"] > 0 and s["gamma_ad"] > 1 else None),
    # 66. Trabajo en proceso isotérmico de gas ideal
    Law("th_iso_w", "Trabajo isotérmico de gas ideal", ("n_mol", "T_K", "V1_m3", "V2_m3"), "W_iso_J", "W_iso", "J", "W = n·R·T·ln(V₂/V₁)",
        lambda s: s["n_mol"] * _R_GAS * s["T_K"] * math.log(s["V2_m3"] / s["V1_m3"]) if s["n_mol"] > 0 and s["T_K"] > 0 and s["V1_m3"] > 0 and s["V2_m3"] > 0 else None),
    # 67. Variación de entropía isotérmica
    Law("th_iso_ds", "Variación de entropía isotérmica", ("n_mol", "V1_m3", "V2_m3"), "dS_iso", "ΔS", "J/K", "ΔS = n·R·ln(V₂/V₁)",
        lambda s: s["n_mol"] * _R_GAS * math.log(s["V2_m3"] / s["V1_m3"]) if s["n_mol"] > 0 and s["V1_m3"] > 0 and s["V2_m3"] > 0 else None),
    # 68. COP de refrigerador de Carnot
    Law("th_cop_r", "COP ideal de refrigerador de Carnot", ("T_cold", "T_hot"), "COP_ref", "COP_R", "", "COP_R = T_f / (T_c − T_f)",
        lambda s: s["T_cold"] / (s["T_hot"] - s["T_cold"]) if 0 < s["T_cold"] < s["T_hot"] else None),
    # 69. Energía en pozo cuántico infinito 1D (en eV)
    Law("qm_well_e", "Energía en pozo cuántico infinito 1D", ("n_q", "m_q", "L_well"), "E_well_eV", "E_n", "eV", "E_n = n²h² / (8·m·L²)",
        lambda s: ((s["n_q"] ** 2) * (_H ** 2) / (8.0 * s["m_q"] * (s["L_well"] ** 2))) / _Q if s["n_q"] >= 1 and s["m_q"] > 0 and s["L_well"] > 0 else None),
    # 70. Principio de incertidumbre de Heisenberg (Δp_min)
    Law("qm_heisenberg", "Incertidumbre mínima de momento (Heisenberg)", ("dx_m",), "dp_min", "Δp_min", "kg·m/s", "Δp_min = ℏ / (2·Δx)",
        lambda s: _HBAR / (2.0 * s["dx_m"]) if s["dx_m"] > 0 else None),
    # 71. Ley de acción de masas en semiconductor tipo n
    Law("sc_mass_action", "Portadores minoritarios (acción de masas)", ("n_i", "N_D"), "p0_sc", "p₀", "cm⁻³", "p₀ = n_i² / N_D",
        lambda s: (s["n_i"] ** 2) / s["N_D"] if s["n_i"] > 0 and s["N_D"] > 0 else None),
    # 72. Potencial de contacto (built-in) unión pn
    Law("sc_vbi", "Potencial interno de unión pn (V_bi)", ("N_A", "N_D", "n_i"), "V_bi", "V_bi", "V", "V_bi = V_T·ln(N_A·N_D / n_i²)",
        lambda s: _VT * math.log((s["N_A"] * s["N_D"]) / (s["n_i"] ** 2)) if s["N_A"] > 0 and s["N_D"] > 0 and s["n_i"] > 0 else None),
    # 73. Conductividad por arrastre de semiconductor
    Law("sc_sigma", "Conductividad de semiconductor σ", ("n0_sc", "mu_n", "p0_sc", "mu_p"), "sigma_sc", "σ", "S/cm", "σ = q·(n₀μ_n + p₀μ_p)",
        lambda s: _Q * (s["n0_sc"] * s["mu_n"] + s["p0_sc"] * s["mu_p"]) if s["n0_sc"] >= 0 and s["p0_sc"] >= 0 else None),
    # 74. Tensión de efecto Hall
    Law("sc_hall", "Tensión de efecto Hall V_H", ("I_H", "B_H", "n_hall", "t_H"), "V_hall", "V_H", "V", "V_H = I·B / (n·q·t)",
        lambda s: (s["I_H"] * s["B_H"]) / (s["n_hall"] * _Q * s["t_H"]) if s["n_hall"] > 0 and s["t_H"] > 0 else None),
    # 75. Empuje de cohete desde flujo másico e Isp
    Law("astro_thrust", "Empuje de motor cohete", ("mdot_kgs", "Isp_s"), "F_thrust_N", "F_emp", "N", "F = ṁ · I_sp · g₀",
        lambda s: s["mdot_kgs"] * s["Isp_s"] * _G0 if s["mdot_kgs"] > 0 and s["Isp_s"] > 0 else None),
    # 76. Aceleración de arrastre atmosférico orbital
    Law("astro_drag", "Aceleración de arrastre atmosférico", ("rho_atm", "v_orb_ms", "C_D", "A_sc", "m_sc"), "a_drag", "a_drag", "m/s²", "a_drag = ½·ρ·v²·C_D·A / m",
        lambda s: 0.5 * s["rho_atm"] * (s["v_orb_ms"] ** 2) * s["C_D"] * s["A_sc"] / s["m_sc"]
        if s["rho_atm"] >= 0 and s["v_orb_ms"] >= 0 and s["C_D"] > 0 and s["A_sc"] > 0 and s["m_sc"] > 0 else None),
    # 77. Gravedad a altitud orbital h
    Law("astro_gh", "Aceleración gravitatoria a altitud h", ("h_sat_km",), "g_h_ms2", "g(h)", "m/s²", "g(h) = g₀·(R_E / (R_E + h))²",
        lambda s: _G0 * ((_RE_KM / (_RE_KM + s["h_sat_km"])) ** 2) if s["h_sat_km"] >= 0 else None),
    # 78. Período orbital circular (3ª ley de Kepler desde altitud)
    Law("astro_torb", "Período orbital circular T", ("h_sat_km",), "T_orb_s", "T_orb", "s", "T = 2π·√((R_E + h)³ / μ_E)",
        lambda s: 2.0 * math.pi * math.sqrt(((_RE_KM + s["h_sat_km"]) ** 3) / _MU_E_KM3) if s["h_sat_km"] >= 0 else None),
    # 79. Radio orbital síncrono desde período T
    Law("astro_rsync", "Radio orbital desde período T", ("T_orb_s",), "r_sync_km", "r_orb", "km", "r = (μ_E·(T / 2π)²)^(1/3)",
        lambda s: (_MU_E_KM3 * ((s["T_orb_s"] / (2.0 * math.pi)) ** 2)) ** (1.0 / 3.0) if s["T_orb_s"] > 0 else None),
    # 80. Fuerza de presión de radiación solar (vela solar)
    Law("astro_srp", "Fuerza de presión de radiación solar", ("rho_refl", "S_solar", "A_sail"), "F_srp_N", "F_SRP", "N", "F = (1 + ρ)·(S / c)·A",
        lambda s: (1.0 + s["rho_refl"]) * (s["S_solar"] / _C) * s["A_sail"] if 0 <= s["rho_refl"] <= 1 and s["S_solar"] > 0 and s["A_sail"] > 0 else None),
)

__all__ = ["THERMO_QUANTUM_ASTRO_LAWS"]
