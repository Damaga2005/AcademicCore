# SPDX-License-Identifier: MIT
"""Leyes deductivas encadenables (1-20): RF, Antenas, Microondas, Líneas de Transmisión y Fotónica."""

from __future__ import annotations

import math

from academic_core.application.deductive_chain import Law

_C = 299_792_458.0
_H = 6.62607015e-34
_Q = 1.602176634e-19
_T0 = 290.0

RF_PHOTONICS_LAWS: tuple[Law, ...] = (
    # 1. Área efectiva de antena
    Law("rf_ae", "Área efectiva de antena A_e", ("lambda_m", "G_lin"), "A_eff", "A_e", "m²", "A_e = (λ² / 4π)·G",
        lambda s: (s["lambda_m"] ** 2) * s["G_lin"] / (4.0 * math.pi) if s["lambda_m"] > 0 and s["G_lin"] > 0 else None),
    # 2. Ganancia de antena parabólica
    Law("rf_dish_gain", "Ganancia lineal de antena parabólica", ("eta_ant", "D_ant", "lambda_m"), "G_dish", "G_parab", "", "G = η·(πD/λ)²",
        lambda s: s["eta_ant"] * (math.pi * s["D_ant"] / s["lambda_m"]) ** 2 if 0 < s["eta_ant"] <= 1 and s["D_ant"] > 0 and s["lambda_m"] > 0 else None),
    # 3. Ancho de haz a -3 dB (HPBW)
    Law("rf_hpbw", "Ancho de haz a -3 dB (parabólica)", ("lambda_m", "D_ant"), "HPBW_deg", "θ_3dB", "°", "θ_3dB ≈ 70·λ / D",
        lambda s: 70.0 * s["lambda_m"] / s["D_ant"] if s["lambda_m"] > 0 and s["D_ant"] > 0 else None),
    # 4. Distancia de campo lejano (Fraunhofer)
    Law("rf_fraunhofer", "Distancia de campo lejano (Fraunhofer)", ("D_ant", "lambda_m"), "R_ff", "R_ff", "m", "R_ff = 2D² / λ",
        lambda s: 2.0 * (s["D_ant"] ** 2) / s["lambda_m"] if s["D_ant"] > 0 and s["lambda_m"] > 0 else None),
    # 5. Ecuación de transmisión de Friis
    Law("rf_friis_pr", "Potencia recibida (Friis espacio libre)", ("P_tx_W", "G_tx_lin", "G_rx_lin", "lambda_m", "d_m"), "P_rx_W", "P_r", "W", "P_r = P_t·G_t·G_r·(λ/(4πd))²",
        lambda s: s["P_tx_W"] * s["G_tx_lin"] * s["G_rx_lin"] * (s["lambda_m"] / (4.0 * math.pi * s["d_m"])) ** 2
        if s["P_tx_W"] > 0 and s["G_tx_lin"] > 0 and s["G_rx_lin"] > 0 and s["lambda_m"] > 0 and s["d_m"] > 0 else None),
    # 6. Ecuación de alcance radar
    Law("rf_radar_pr", "Potencia recibida en radar monostático", ("P_tx_W", "G_lin", "lambda_m", "sigma_rcs", "d_m"), "P_radar_W", "P_r,radar", "W", "P_r = P_t·G²·λ²·σ / ((4π)³·R⁴)",
        lambda s: s["P_tx_W"] * (s["G_lin"] ** 2) * (s["lambda_m"] ** 2) * s["sigma_rcs"] / (((4.0 * math.pi) ** 3) * (s["d_m"] ** 4))
        if s["P_tx_W"] > 0 and s["G_lin"] > 0 and s["lambda_m"] > 0 and s["sigma_rcs"] > 0 and s["d_m"] > 0 else None),
    # 7. Impedancia característica cable coaxial
    Law("rf_coax_z0", "Impedancia característica cable coaxial", ("eps_r", "b_coax", "a_coax"), "Z0_coax", "Z₀", "Ω", "Z₀ = (60/√ε_r)·ln(b/a)",
        lambda s: (60.0 / math.sqrt(s["eps_r"])) * math.log(s["b_coax"] / s["a_coax"]) if s["eps_r"] >= 1 and s["b_coax"] > s["a_coax"] > 0 else None),
    # 8. Permitividad efectiva microstrip
    Law("rf_mstrip_eeff", "Permitividad efectiva microstrip", ("eps_r", "h_sub", "W_strip"), "eps_eff", "ε_eff", "", "ε_eff = (ε_r+1)/2 + (ε_r-1)/(2√(1+12h/W))",
        lambda s: 0.5 * (s["eps_r"] + 1.0) + 0.5 * (s["eps_r"] - 1.0) / math.sqrt(1.0 + 12.0 * s["h_sub"] / s["W_strip"])
        if s["eps_r"] >= 1 and s["h_sub"] > 0 and s["W_strip"] > 0 else None),
    # 9. Impedancia línea bifilar
    Law("rf_twowire_z0", "Impedancia característica línea bifilar", ("eps_r", "D_sep", "d_wire"), "Z0_2w", "Z₀", "Ω", "Z₀ = (120/√ε_r)·acosh(D/d)",
        lambda s: (120.0 / math.sqrt(s["eps_r"])) * math.acosh(s["D_sep"] / s["d_wire"]) if s["eps_r"] >= 1 and s["D_sep"] > s["d_wire"] > 0 else None),
    # 10. Longitud de onda guiada en guía de ondas
    Law("wg_lambda_g", "Longitud de onda guiada λ_g", ("lambda_m", "fc_wg", "f"), "lambda_g", "λ_g", "m", "λ_g = λ / √(1 − (f_c/f)²)",
        lambda s: s["lambda_m"] / math.sqrt(1.0 - (s["fc_wg"] / s["f"]) ** 2) if s["lambda_m"] > 0 and s["f"] > s["fc_wg"] > 0 else None),
    # 11. Velocidad de fase en guía de ondas
    Law("wg_vp", "Velocidad de fase en guía de ondas", ("v_luz", "fc_wg", "f"), "vp_wg", "v_p", "m/s", "v_p = v / √(1 − (f_c/f)²)",
        lambda s: s["v_luz"] / math.sqrt(1.0 - (s["fc_wg"] / s["f"]) ** 2) if s["v_luz"] > 0 and s["f"] > s["fc_wg"] > 0 else None),
    # 12. Velocidad de grupo en guía de ondas
    Law("wg_vg", "Velocidad de grupo en guía de ondas", ("v_luz", "fc_wg", "f"), "vg_wg", "v_g", "m/s", "v_g = v · √(1 − (f_c/f)²)",
        lambda s: s["v_luz"] * math.sqrt(1.0 - (s["fc_wg"] / s["f"]) ** 2) if s["v_luz"] > 0 and s["f"] > s["fc_wg"] > 0 else None),
    # 13. Ángulo de aceptación de fibra óptica
    Law("fib_theta_a", "Ángulo de aceptación de fibra óptica", ("NA_fiber",), "theta_acc_deg", "θ_a", "°", "θ_a = asin(NA)",
        lambda s: math.degrees(math.asin(s["NA_fiber"])) if 0 < s["NA_fiber"] <= 1.0 else None),
    # 14. Número aproximado de modos en fibra multimodo
    Law("fib_modes", "Número aproximado de modos en fibra SI", ("V_fiber",), "M_modes", "M", "modos", "M ≈ V² / 2",
        lambda s: 0.5 * (s["V_fiber"] ** 2) if s["V_fiber"] > 2.405 else None),
    # 15. Dispersión intermodal por unidad de longitud
    Law("fib_disp", "Dispersión intermodal Δτ/L", ("n1_core", "n2_clad"), "disp_s_m", "Δτ/L", "s/m", "Δτ/L = n1·(n1−n2)/(c·n2)",
        lambda s: s["n1_core"] * (s["n1_core"] - s["n2_clad"]) / (_C * s["n2_clad"]) if s["n1_core"] > s["n2_clad"] > 0 else None),
    # 16. Rango espectral libre Fabry-Perot (FSR)
    Law("opt_fsr", "Rango espectral libre (Fabry-Perot)", ("n_idx", "L_cav"), "FSR_Hz", "FSR", "Hz", "FSR = c / (2·n·L)",
        lambda s: _C / (2.0 * s["n_idx"] * s["L_cav"]) if s["n_idx"] > 0 and s["L_cav"] > 0 else None),
    # 17. Finesse de cavidad Fabry-Perot
    Law("opt_finesse", "Finesse de cavidad óptica", ("R_mirror",), "finesse", "F", "", "F = π·√R / (1 − R)",
        lambda s: math.pi * math.sqrt(s["R_mirror"]) / (1.0 - s["R_mirror"]) if 0 < s["R_mirror"] < 1 else None),
    # 18. Responsividad de fotodiodo
    Law("opt_resp", "Responsividad de fotodiodo R_λ", ("eta_q", "lambda_m"), "resp_AW", "R_λ", "A/W", "R_λ = η_q·q·λ / (h·c)",
        lambda s: s["eta_q"] * _Q * s["lambda_m"] / (_H * _C) if 0 < s["eta_q"] <= 1 and s["lambda_m"] > 0 else None),
    # 19. Corriente de ruido shot en fotodiodo
    Law("opt_ishot", "Corriente RMS de ruido shot", ("I_ph", "B_Hz"), "i_shot", "i_shot", "A", "i_shot = √(2·q·I_ph·B)",
        lambda s: math.sqrt(2.0 * _Q * s["I_ph"] * s["B_Hz"]) if s["I_ph"] >= 0 and s["B_Hz"] > 0 else None),
    # 20. Temperatura equivalente de ruido desde factor F
    Law("rf_te_noise", "Temperatura equivalente de ruido T_e", ("F_tot",), "T_eq_noise_K", "T_e", "K", "T_e = T₀·(F − 1)",
        lambda s: _T0 * (s["F_tot"] - 1.0) if s["F_tot"] >= 1.0 else None),
)

__all__ = ["RF_PHOTONICS_LAWS"]
