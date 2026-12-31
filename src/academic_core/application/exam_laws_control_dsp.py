# SPDX-License-Identifier: MIT
"""Leyes deductivas encadenables (21-40): Control, Instrumentación (SM), Electrónica de Potencia y DSP."""

from __future__ import annotations

import math

from academic_core.application.deductive_chain import Law

CONTROL_DSP_LAWS: tuple[Law, ...] = (
    # 21. Tiempo de establecimiento (criterio 2 %)
    Law("ctrl_ts2", "Tiempo de establecimiento (2 %)", ("zeta_rlc", "w0_rlc"), "ts_2pct", "t_s(2%)", "s", "t_s ≈ 4 / (ζ·ω₀)",
        lambda s: 4.0 / (s["zeta_rlc"] * s["w0_rlc"]) if s["zeta_rlc"] > 0 and s["w0_rlc"] > 0 else None),
    # 22. Tiempo de establecimiento (criterio 5 %)
    Law("ctrl_ts5", "Tiempo de establecimiento (5 %)", ("zeta_rlc", "w0_rlc"), "ts_5pct", "t_s(5%)", "s", "t_s ≈ 3 / (ζ·ω₀)",
        lambda s: 3.0 / (s["zeta_rlc"] * s["w0_rlc"]) if s["zeta_rlc"] > 0 and s["w0_rlc"] > 0 else None),
    # 23. Tiempo de subida (sistema 2º orden subamortiguado)
    Law("ctrl_tr", "Tiempo de subida t_r", ("zeta_rlc", "wd_rlc"), "tr_s", "t_r", "s", "t_r = (π − acos(ζ)) / ω_d",
        lambda s: (math.pi - math.acos(s["zeta_rlc"])) / s["wd_rlc"] if 0 <= s["zeta_rlc"] < 1 and s["wd_rlc"] > 0 else None),
    # 24. Error en régimen permanente ante escalón
    Law("ctrl_ess_step", "Error permanente ante escalón", ("K_p",), "ess_step", "e_ss", "", "e_ss = 1 / (1 + K_p)",
        lambda s: 1.0 / (1.0 + s["K_p"]) if s["K_p"] >= 0 else None),
    # 25. Error en régimen permanente ante rampa
    Law("ctrl_ess_ramp", "Error permanente ante rampa", ("K_v",), "ess_ramp", "e_ss,rampa", "", "e_ss = 1 / K_v",
        lambda s: 1.0 / s["K_v"] if s["K_v"] > 0 else None),
    # 26. Margen de fase aproximado desde ζ
    Law("ctrl_pm", "Margen de fase aproximado", ("zeta_rlc",), "PM_deg", "PM", "°", "PM ≈ 100·ζ",
        lambda s: 100.0 * s["zeta_rlc"] if 0 < s["zeta_rlc"] <= 0.7 else None),
    # 27. Puente de Wheatstone (1 galga activa)
    Law("sm_wheatstone", "Tensión de salida puente de Wheatstone (1/4 puente)", ("V_exc", "dR_ohm", "R"), "V_bridge", "V_br", "V", "V_br = V_exc·ΔR / (4R)",
        lambda s: s["V_exc"] * s["dR_ohm"] / (4.0 * s["R"]) if s["R"] > 0 and s["V_exc"] > 0 else None),
    # 28. Variación de resistencia en galga extensométrica
    Law("sm_strain", "Variación ΔR de galga extensométrica", ("R", "GF", "eps_strain"), "dR_ohm", "ΔR", "Ω", "ΔR = R·GF·ε",
        lambda s: s["R"] * s["GF"] * s["eps_strain"] if s["R"] > 0 and s["GF"] > 0 else None),
    # 29. Ganancia de amplificador de instrumentación (3 Op-Amps)
    Law("sm_ina_gain", "Ganancia de amplificador de instrumentación", ("R1", "Rg"), "G_ina", "G_INA", "", "G = 1 + 2·R1 / R_g",
        lambda s: 1.0 + 2.0 * s["R1"] / s["Rg"] if s["R1"] > 0 and s["Rg"] > 0 else None),
    # 30. ENOB (bits efectivos de ADC desde SINAD)
    Law("sm_enob", "Número efectivo de bits (ENOB)", ("SINAD_dB",), "ENOB", "ENOB", "bits", "ENOB = (SINAD − 1,76) / 6,02",
        lambda s: (s["SINAD_dB"] - 1.76) / 6.02 if s["SINAD_dB"] > 1.76 else None),
    # 31. SNR límite de ADC por jitter de reloj
    Law("sm_adc_jitter", "SNR límite por jitter de reloj", ("f_in", "t_jitter"), "SNR_jit_dB", "SNR_jit", "dB", "SNR = −20·log₁₀(2π·f_in·t_j)",
        lambda s: -20.0 * math.log10(2.0 * math.pi * s["f_in"] * s["t_jitter"]) if s["f_in"] > 0 and s["t_jitter"] > 0 else None),
    # 32. Ganancia de sobremuestreo (OSR) en ADC
    Law("sm_osr_gain", "Ganancia SQNR por sobremuestreo (OSR)", ("OSR",), "dSQNR_osr_dB", "ΔSQNR", "dB", "ΔSQNR = 10·log₁₀(OSR)",
        lambda s: 10.0 * math.log10(s["OSR"]) if s["OSR"] >= 1.0 else None),
    # 33. Rizado de corriente en bobina de convertidor Buck
    Law("pwr_buck_dil", "Rizado de corriente ΔI_L (Buck)", ("V_in", "V_out", "D_buck", "f_sw", "L"), "dI_L_buck", "ΔI_L", "A", "ΔI_L = (V_in−V_out)·D / (f_sw·L)",
        lambda s: (s["V_in"] - s["V_out"]) * s["D_buck"] / (s["f_sw"] * s["L"]) if s["V_in"] > s["V_out"] > 0 and 0 < s["D_buck"] < 1 and s["f_sw"] > 0 and s["L"] > 0 else None),
    # 34. Rizado de tensión de salida en Buck
    Law("pwr_buck_dv", "Rizado de tensión ΔV_out (Buck)", ("dI_L_buck", "f_sw", "C"), "dV_out_buck", "ΔV_out", "V", "ΔV_out = ΔI_L / (8·f_sw·C)",
        lambda s: s["dI_L_buck"] / (8.0 * s["f_sw"] * s["C"]) if s["dI_L_buck"] > 0 and s["f_sw"] > 0 and s["C"] > 0 else None),
    # 35. Inductancia crítica frontera CCM/DCM (Boost)
    Law("pwr_boost_lcrit", "Inductancia crítica CCM/DCM (Boost)", ("R_load", "D_boost", "f_sw"), "L_crit", "L_crit", "H", "L_crit = R·D·(1−D)² / (2·f_sw)",
        lambda s: s["R_load"] * s["D_boost"] * ((1.0 - s["D_boost"]) ** 2) / (2.0 * s["f_sw"]) if s["R_load"] > 0 and 0 < s["D_boost"] < 1 and s["f_sw"] > 0 else None),
    # 36. Orden mínimo de filtro Butterworth
    Law("dsp_butt_order", "Orden mínimo filtro Butterworth", ("Ap_dB", "As_dB", "fp_Hz", "fs_Hz"), "N_butt", "N_Butt", "", "N = ⌈log₁₀((10^(As/10)−1)/(10^(Ap/10)−1)) / (2·log₁₀(fs/fp))⌉",
        lambda s: float(math.ceil(math.log10((10.0 ** (s["As_dB"] / 10.0) - 1.0) / (10.0 ** (s["Ap_dB"] / 10.0) - 1.0)) / (2.0 * math.log10(s["fs_Hz"] / s["fp_Hz"]))))
        if s["As_dB"] > s["Ap_dB"] > 0 and s["fs_Hz"] > s["fp_Hz"] > 0 else None),
    # 37. Ganancia de procesado FFT
    Law("dsp_fft_gain", "Ganancia de procesado FFT", ("N_dft",), "G_fft_dB", "G_FFT", "dB", "G_FFT = 10·log₁₀(N / 2)",
        lambda s: 10.0 * math.log10(s["N_dft"] / 2.0) if s["N_dft"] >= 2 else None),
    # 38. SNR pico a la salida de filtro adaptado
    Law("dsp_matched_snr", "SNR pico de filtro adaptado", ("E_s", "N0_psd"), "SNR_mf", "SNR_MF", "", "SNR_MF = 2·E_s / N₀",
        lambda s: 2.0 * s["E_s"] / s["N0_psd"] if s["E_s"] > 0 and s["N0_psd"] > 0 else None),
    # 39. Duración útil de símbolo OFDM
    Law("dsp_ofdm_tsym", "Duración útil de símbolo OFDM", ("N_sub", "B_Hz"), "T_ofdm", "T_OFDM", "s", "T_OFDM = N_sub / B",
        lambda s: s["N_sub"] / s["B_Hz"] if s["N_sub"] >= 1 and s["B_Hz"] > 0 else None),
    # 40. Ancho de banda ocupado pulso coseno alzado
    Law("dsp_rc_bw", "Ancho de banda ocupado (coseno alzado)", ("Rs_baud", "beta_ro"), "B_rc_Hz", "B_RC", "Hz", "B_RC = (R_s/2)·(1 + β)",
        lambda s: 0.5 * s["Rs_baud"] * (1.0 + s["beta_ro"]) if s["Rs_baud"] > 0 and 0.0 <= s["beta_ro"] <= 1.0 else None),
)

__all__ = ["CONTROL_DSP_LAWS"]
