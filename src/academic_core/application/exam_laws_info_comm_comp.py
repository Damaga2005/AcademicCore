# SPDX-License-Identifier: MIT
"""Leyes deductivas encadenables (41-60): Teoría de la Información, Codificación, Colas (PPE), Arquitectura y Embebidos."""

from __future__ import annotations

import math

from academic_core.application.deductive_chain import Law

INFO_COMM_COMP_LAWS: tuple[Law, ...] = (
    # 41. Información mutua I(X;Y) = H(X) - H(X|Y)
    Law("info_mutual", "Información mutua I(X;Y)", ("H_X", "H_X_given_Y"), "I_XY", "I(X;Y)", "bits", "I(X;Y) = H(X) − H(X|Y)",
        lambda s: s["H_X"] - s["H_X_given_Y"] if s["H_X"] >= s["H_X_given_Y"] >= 0 else None),
    # 42. Eficiencia de código fuente η = H / L_avg
    Law("info_code_eff", "Eficiencia de codificación fuente", ("H_X", "L_avg"), "eta_code", "η_cod", "", "η = H(X) / L_avg",
        lambda s: s["H_X"] / s["L_avg"] if s["H_X"] >= 0 and s["L_avg"] >= s["H_X"] and s["L_avg"] > 0 else None),
    # 43. Capacidad de canal binario simétrico (BSC)
    Law("info_bsc_cap", "Capacidad de canal binario simétrico (BSC)", ("p_err",), "C_bsc", "C_BSC", "bits/uso", "C = 1 − H₂(p)",
        lambda s: 1.0 - (-s["p_err"] * math.log2(s["p_err"]) - (1.0 - s["p_err"]) * math.log2(1.0 - s["p_err"]))
        if 0.0 < s["p_err"] < 1.0 else (1.0 if s["p_err"] in (0.0, 1.0) else None)),
    # 44. Capacidad de canal binario con borrado (BEC)
    Law("info_bec_cap", "Capacidad de canal con borrado (BEC)", ("p_erase",), "C_bec", "C_BEC", "bits/uso", "C = 1 − p_e",
        lambda s: 1.0 - s["p_erase"] if 0.0 <= s["p_erase"] <= 1.0 else None),
    # 45. Tasa de código de bloque lineal R_c = k / n
    Law("code_rate", "Tasa de código de bloque R_c", ("k_code", "n_code"), "R_code", "R_c", "", "R_c = k / n",
        lambda s: s["k_code"] / s["n_code"] if 0 < s["k_code"] <= s["n_code"] else None),
    # 46. Capacidad de corrección de errores t = floor((d_min - 1) / 2)
    Law("code_tcorr", "Errores corregibles t", ("d_min",), "t_corr", "t", "errores", "t = ⌊(d_min − 1) / 2⌋",
        lambda s: float(int((s["d_min"] - 1.0) // 2.0)) if s["d_min"] >= 1 else None),
    # 47. Capacidad de detección de errores e_det = d_min - 1
    Law("code_edet", "Errores detectables e_det", ("d_min",), "e_det", "e_det", "errores", "e_det = d_min − 1",
        lambda s: s["d_min"] - 1.0 if s["d_min"] >= 1 else None),
    # 48. Factor de utilización cola M/M/1
    Law("mm1_rho", "Utilización ρ en cola M/M/1", ("lam_q", "mu_q"), "rho_q", "ρ", "", "ρ = λ / μ",
        lambda s: s["lam_q"] / s["mu_q"] if 0 <= s["lam_q"] < s["mu_q"] else None),
    # 49. Número medio de clientes en sistema M/M/1
    Law("mm1_L", "Clientes medios en sistema M/M/1", ("rho_q",), "L_q", "L", "clientes", "L = ρ / (1 − ρ)",
        lambda s: s["rho_q"] / (1.0 - s["rho_q"]) if 0 <= s["rho_q"] < 1.0 else None),
    # 50. Ley de Little: tiempo medio en sistema W = L / λ
    Law("mm1_W", "Tiempo medio en sistema (Ley de Little)", ("L_q", "lam_q"), "W_q", "W", "s", "W = L / λ",
        lambda s: s["L_q"] / s["lam_q"] if s["lam_q"] > 0 and s["L_q"] >= 0 else None),
    # 51. Tiempo de ejecución de CPU
    Law("arch_tcpu", "Tiempo de ejecución de CPU", ("IC_instr", "CPI", "f_clk_hz"), "T_cpu_s", "T_CPU", "s", "T_CPU = IC · CPI / f_clk",
        lambda s: s["IC_instr"] * s["CPI"] / s["f_clk_hz"] if s["IC_instr"] > 0 and s["CPI"] > 0 and s["f_clk_hz"] > 0 else None),
    # 52. Rendimiento MIPS
    Law("arch_mips", "Rendimiento en MIPS", ("f_clk_hz", "CPI"), "MIPS", "MIPS", "MIPS", "MIPS = f_clk / (CPI · 10⁶)",
        lambda s: s["f_clk_hz"] / (s["CPI"] * 1e6) if s["f_clk_hz"] > 0 and s["CPI"] > 0 else None),
    # 53. Aceleración de cauce segmentado (pipeline) con stalls
    Law("arch_pipe", "Aceleración de pipeline con paradas", ("k_stages", "stalls_cpi"), "S_pipe", "S_pipe", "×", "S = k / (1 + stalls)",
        lambda s: s["k_stages"] / (1.0 + s["stalls_cpi"]) if s["k_stages"] >= 1 and s["stalls_cpi"] >= 0 else None),
    # 54. Ley de Gustafson (aceleración escalada)
    Law("arch_gustafson", "Aceleración escalada (Ley de Gustafson)", ("p_par", "N_cores"), "S_gust", "S_Gust", "×", "S = N − (1−p)·(N−1)",
        lambda s: s["N_cores"] - (1.0 - s["p_par"]) * (s["N_cores"] - 1.0) if 0 <= s["p_par"] <= 1 and s["N_cores"] >= 1 else None),
    # 55. Cota de planificación RMS (Liu & Layland)
    Law("rt_rms_bound", "Cota de utilización RMS (Liu-Layland)", ("n_tasks",), "U_rms", "U_RMS", "", "U_RMS = n·(2^(1/n) − 1)",
        lambda s: s["n_tasks"] * (2.0 ** (1.0 / s["n_tasks"]) - 1.0) if s["n_tasks"] >= 1 else None),
    # 56. Tasa útil efectiva UART
    Law("emb_uart", "Tasa útil de datos UART", ("baud_rate", "n_data_b", "n_stop_b"), "R_uart_bps", "R_UART", "bps", "R = baud · d / (1 + d + s)",
        lambda s: s["baud_rate"] * s["n_data_b"] / (1.0 + s["n_data_b"] + s["n_stop_b"]) if s["baud_rate"] > 0 and s["n_data_b"] >= 5 and s["n_stop_b"] >= 1 else None),
    # 57. Tiempo de transferencia bus SPI
    Law("emb_spi", "Tiempo de transferencia bus SPI", ("n_bytes", "f_spi_hz"), "t_spi_s", "t_SPI", "s", "t_SPI = 8·N_bytes / f_SPI",
        lambda s: 8.0 * s["n_bytes"] / s["f_spi_hz"] if s["n_bytes"] > 0 and s["f_spi_hz"] > 0 else None),
    # 58. Autonomía de batería en horas
    Law("emb_battery", "Autonomía de batería", ("Cap_mAh", "I_avg_mA"), "t_bat_h", "t_bat", "h", "t = Cap_mAh / I_mA",
        lambda s: s["Cap_mAh"] / s["I_avg_mA"] if s["Cap_mAh"] > 0 and s["I_avg_mA"] > 0 else None),
    # 59. Temperatura de unión térmica T_J
    Law("th_tj", "Temperatura de unión T_J", ("T_amb_C", "P_diss_W", "R_th_JA"), "T_j_C", "T_J", "°C", "T_J = T_A + P·R_θJA",
        lambda s: s["T_amb_C"] + s["P_diss_W"] * s["R_th_JA"] if s["P_diss_W"] >= 0 and s["R_th_JA"] > 0 else None),
    # 60. Potencia máxima disipable térmicamente
    Law("th_pmax", "Potencia máxima disipable (límite térmico)", ("T_jmax_C", "T_amb_C", "R_th_JA"), "P_max_th_W", "P_max", "W", "P_max = (T_J,max − T_A) / R_θJA",
        lambda s: (s["T_jmax_C"] - s["T_amb_C"]) / s["R_th_JA"] if s["T_jmax_C"] > s["T_amb_C"] and s["R_th_JA"] > 0 else None),
)

__all__ = ["INFO_COMM_COMP_LAWS"]
