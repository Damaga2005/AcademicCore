# SPDX-License-Identifier: MIT
"""Extractor universal y resolutor multi-apartado para las 80 leyes avanzadas de ingeniería.

Conecta las 80 leyes de RF/Fotónica, Control/SM/DSP, Teoría de la Información/Colas/Arquitectura
y Acústica/Termodinámica/Cuántica/Astrodinámica directamente a ``solve_exam()`` desde enunciados
en texto libre (con soporte de N apartados encadenados ``a) -> b) -> c)...`` y despeje inverso).
"""

from __future__ import annotations

import re

from academic_core.application.deductive_chain import Law, deduce
from academic_core.application.exam_laws_control_dsp import CONTROL_DSP_LAWS
from academic_core.application.exam_laws_info_comm_comp import INFO_COMM_COMP_LAWS
from academic_core.application.exam_laws_rf_photonics import RF_PHOTONICS_LAWS
from academic_core.application.exam_laws_thermo_quantum_astro import THERMO_QUANTUM_ASTRO_LAWS
from academic_core.application.exam_solver import (
    ExamPartResult,
    ExamQuantity,
    ExamSolution,
    has_local_override,
    split_exam_parts,
)

_ALL_NEW_LAWS: tuple[Law, ...] = (
    RF_PHOTONICS_LAWS + CONTROL_DSP_LAWS + INFO_COMM_COMP_LAWS + THERMO_QUANTUM_ASTRO_LAWS
)

_SI = {
    "": 1.0, "f": 1e-15, "p": 1e-12, "n": 1e-9, "u": 1e-6, "µ": 1e-6, "μ": 1e-6,
    "m": 1e-3, "c": 1e-2, "k": 1e3, "K": 1e3, "M": 1e6, "G": 1e9, "T": 1e12,
}

_NUM = r"([-+]?\d+(?:[.,]\d+)?(?:e[+-]?\d+)?)"


def _f(raw: str, pref: str = "") -> float:
    return float(raw.replace(",", ".")) * _SI.get(pref, 1.0)


# Reglas (clave_SI, regex_con_grupo_valor_y_opcional_prefijo)
_EXTRACT_RULES: tuple[tuple[str, str, bool], ...] = (
    # RF / Antenas / Fotónica
    ("D_ant", rf"(?:di[aá]metro(?:\s+de\s+antena)?|D_?ant)\s*(?:de|=)?\s*{_NUM}\s*(cm|mm|m)?\b", True),
    ("lambda_m", rf"(?:longitud\s+de\s+onda|λ|lambda)\s*(?:de|=)?\s*{_NUM}\s*(nm|um|µm|mm|cm|m)?\b", True),
    ("eta_ant", rf"(?:eficiencia\s+(?:de\s+antena|de\s+apertura)|η_?ant)\s*(?:de|=)?\s*{_NUM}", False),
    ("G_lin", rf"\bG_?lin\s*=\s*{_NUM}", False),
    ("P_tx_W", rf"\bP_?t(?:x)?\s*=\s*{_NUM}\s*([mkM]?)W\b", True),
    ("G_tx_lin", rf"\bG_?t(?:x)?\s*=\s*{_NUM}", False),
    ("G_rx_lin", rf"\bG_?r(?:x)?\s*=\s*{_NUM}", False),
    ("sigma_rcs", rf"(?:RCS|σ_?rcs)\s*(?:de|=)?\s*{_NUM}", False),
    ("eps_r", rf"(?:ε_?r|eps_?r|permitividad\s+relativa)\s*(?:de|=)?\s*{_NUM}", False),
    ("b_coax", rf"\bb_?coax\s*=\s*{_NUM}\s*(mm|cm|m)?\b", True),
    ("a_coax", rf"\ba_?coax\s*=\s*{_NUM}\s*(mm|cm|m)?\b", True),
    ("h_sub", rf"\bh_?sub\s*=\s*{_NUM}\s*(mm|cm|m)?\b", True),
    ("W_strip", rf"\bW_?strip\s*=\s*{_NUM}\s*(mm|cm|m)?\b", True),
    ("D_sep", rf"\bD_?sep\s*=\s*{_NUM}\s*(mm|cm|m)?\b", True),
    ("d_wire", rf"\bd_?wire\s*=\s*{_NUM}\s*(mm|cm|m)?\b", True),
    ("fc_wg", rf"\bf_?c\s*=\s*{_NUM}\s*([kMG]?)Hz\b", True),
    ("f", rf"\bf\s*=\s*{_NUM}\s*([kMG]?)Hz\b", True),
    ("v_luz", rf"\bv_?luz\s*=\s*{_NUM}", False),
    ("NA_fiber", rf"\bNA\s*=\s*{_NUM}", False),
    ("V_fiber", rf"\bV_?fib(?:ra|er)?\s*=\s*{_NUM}", False),
    ("n1_core", rf"\bn_?1\s*=\s*{_NUM}", False),
    ("n2_clad", rf"\bn_?2\s*=\s*{_NUM}", False),
    ("n_idx", rf"\bn\s*=\s*{_NUM}\b", False),
    ("L_cav", rf"(?:cavidad|L_?cav)\s*(?:de|=)?\s*{_NUM}\s*(mm|cm|m)?\b", True),
    ("R_mirror", rf"(?:reflectividad|R_?m(?:irror)?)\s*(?:de|=)?\s*{_NUM}", False),
    ("eta_q", rf"(?:eficiencia\s+cu[aá]ntica|η_?q)\s*(?:de|=)?\s*{_NUM}", False),
    ("I_ph", rf"\bI_?ph\s*=\s*{_NUM}\s*([nuµμm]?)A\b", True),
    ("B_Hz", rf"\bB\s*=\s*{_NUM}\s*([kMG]?)Hz\b", True),
    ("F_tot", rf"\bF(?:_?tot)?\s*=\s*{_NUM}\b", False),
    # Control / SM / Potencia / DSP
    ("zeta_rlc", rf"(?:ζ|zeta)\s*=\s*{_NUM}", False),
    ("w0_rlc", rf"(?:ω_?0|w_?0|ω_?n|w_?n)\s*=\s*{_NUM}", False),
    ("wd_rlc", rf"(?:ω_?d|w_?d)\s*=\s*{_NUM}", False),
    ("K_p", rf"\bK_?p\s*=\s*{_NUM}", False),
    ("K_v", rf"\bK_?v\s*=\s*{_NUM}", False),
    ("V_exc", rf"\bV_?exc\s*=\s*{_NUM}\s*V?\b", False),
    ("R", rf"\bR\s*=\s*{_NUM}\s*([kM]?)[Ωω]", True),
    ("GF", rf"(?:factor\s+de\s+galga|GF)\s*(?:de|=)?\s*{_NUM}", False),
    ("eps_strain", rf"(?:deformaci[oó]n|ε_?strain|strain)\s*(?:de|=)?\s*{_NUM}", False),
    ("R1", rf"\bR_?1\s*=\s*{_NUM}\s*([kM]?)[Ωω]", True),
    ("Rg", rf"\bR_?g\s*=\s*{_NUM}\s*([kM]?)[Ωω]", True),
    ("SINAD_dB", rf"\bSINAD\s*=\s*{_NUM}\s*dB\b", False),
    ("f_in", rf"\bf_?in\s*=\s*{_NUM}\s*([kMG]?)Hz\b", True),
    ("t_jitter", rf"(?:jitter|t_?j(?:itter)?)\s*(?:de|=)?\s*{_NUM}\s*([fpnuµμm]?)s\b", True),
    ("OSR", rf"\bOSR\s*=\s*{_NUM}", False),
    ("V_in", rf"\bV_?in\s*=\s*{_NUM}\s*V\b", False),
    ("V_out", rf"\bV_?out\s*=\s*{_NUM}\s*V\b", False),
    ("D_buck", rf"\bD_?buck\s*=\s*{_NUM}", False),
    ("D_boost", rf"\bD_?boost\s*=\s*{_NUM}", False),
    ("f_sw", rf"\bf_?sw\s*=\s*{_NUM}\s*([kMG]?)Hz\b", True),
    ("L", rf"\bL\s*=\s*{_NUM}\s*([nuµμm]?)H\b", True),
    ("C", rf"\bC\s*=\s*{_NUM}\s*([pnuµμm]?)F\b", True),
    ("R_load", rf"\bR_?(?:load|L)\s*=\s*{_NUM}\s*([kM]?)[Ωω]", True),
    ("Ap_dB", rf"\bA_?p\s*=\s*{_NUM}\s*dB\b", False),
    ("As_dB", rf"\bA_?s\s*=\s*{_NUM}\s*dB\b", False),
    ("fp_Hz", rf"\bf_?p\s*=\s*{_NUM}\s*([kMG]?)Hz\b", True),
    ("fs_Hz", rf"\bf_?s\s*=\s*{_NUM}\s*([kMG]?)Hz\b", True),
    ("N_dft", rf"\bN_?(?:fft|dft)\s*=\s*{_NUM}", False),
    ("E_s", rf"\bE_?s\s*=\s*{_NUM}\s*([muµn]?)J\b", True),
    ("N0_psd", rf"\bN_?0\s*=\s*{_NUM}", False),
    ("N_sub", rf"(?:subportadoras|N_?sub)\s*(?:de|=)?\s*{_NUM}", False),
    ("Rs_baud", rf"\bR_?s\s*=\s*{_NUM}\s*([kMG]?)(?:Bd|baud|sym/s)\b", True),
    ("beta_ro", rf"(?:roll[- ]?off|β_?ro)\s*(?:de|=)?\s*{_NUM}", False),
    # Información / Colas / Arquitectura / Embebidos
    ("H_X", rf"\bH\(X\)\s*=\s*{_NUM}", False),
    ("H_X_given_Y", rf"\bH\(X\|Y\)\s*=\s*{_NUM}", False),
    ("L_avg", rf"\bL_?avg\s*=\s*{_NUM}", False),
    ("p_err", rf"(?:probabilidad\s+de\s+error|p_?err)\s*(?:de|=)?\s*{_NUM}", False),
    ("p_erase", rf"(?:probabilidad\s+de\s+borrado|p_?e(?:rase)?)\s*(?:de|=)?\s*{_NUM}", False),
    ("k_code", rf"\bk_?c(?:ode)?\s*=\s*{_NUM}", False),
    ("n_code", rf"\bn_?c(?:ode)?\s*=\s*{_NUM}", False),
    ("d_min", rf"\bd_?min\s*=\s*{_NUM}", False),
    ("lam_q", rf"(?:tasa\s+de\s+llegadas?|λ_?q|λ)\s*(?:de|=)?\s*{_NUM}\s*(?:clientes/s|req/s|paq/s|s⁻¹)?", False),
    ("mu_q", rf"(?:tasa\s+de\s+servicio|μ_?q|μ)\s*(?:de|=)?\s*{_NUM}\s*(?:clientes/s|req/s|paq/s|s⁻¹)?", False),
    ("IC_instr", rf"\bIC\s*=\s*{_NUM}", False),
    ("CPI", rf"\bCPI\s*=\s*{_NUM}", False),
    ("f_clk_hz", rf"\bf_?clk\s*=\s*{_NUM}\s*([kMG]?)Hz\b", True),
    ("k_stages", rf"(?:etapas|k_?stages)\s*(?:de|=)?\s*{_NUM}", False),
    ("stalls_cpi", rf"(?:paradas|stalls)\s*(?:de|=)?\s*{_NUM}", False),
    ("p_par", rf"\bp_?par\s*=\s*{_NUM}", False),
    ("N_cores", rf"(\d+)\s*n[uú]cleos?", False),
    ("n_tasks", rf"(\d+)\s*tareas?\s+(?:peri[oó]dicas?|RMS)", False),
    ("baud_rate", rf"(?:baud(?:ios)?|baud_?rate)\s*(?:de|=)?\s*{_NUM}", False),
    ("n_data_b", rf"\bn_?data\s*=\s*{_NUM}", False),
    ("n_stop_b", rf"\bn_?stop\s*=\s*{_NUM}", False),
    ("n_bytes", rf"(\d+)\s*bytes?\b", False),
    ("f_spi_hz", rf"\bf_?spi\s*=\s*{_NUM}\s*([kMG]?)Hz\b", True),
    ("Cap_mAh", rf"{_NUM}\s*mAh\b", False),
    ("I_avg_mA", rf"\bI_?avg\s*=\s*{_NUM}\s*mA\b", False),
    ("T_amb_C", rf"\bT_?A\s*=\s*{_NUM}\s*°?C\b", False),
    ("P_diss_W", rf"\bP_?diss\s*=\s*{_NUM}\s*W\b", False),
    ("R_th_JA", rf"\bR_?(?:θ|th)_?JA\s*=\s*{_NUM}", False),
    ("T_jmax_C", rf"\bT_?J,?max\s*=\s*{_NUM}\s*°?C\b", False),
    # Acústica / Termo / Cuántica / Estado sólido / Astrodinámica
    ("I_ac", rf"\bI_?ac\s*=\s*{_NUM}", False),
    ("r1_m", rf"\br_?1\s*=\s*{_NUM}\s*m\b", False),
    ("r2_m", rf"\br_?2\s*=\s*{_NUM}\s*m\b", False),
    ("V_room", rf"(?:volumen\s+de\s+la\s+sala|V_?room)\s*(?:de|=)?\s*{_NUM}\s*m[³3]?", False),
    ("A_abs", rf"(?:absorci[oó]n\s+equivalente|A_?abs)\s*(?:de|=)?\s*{_NUM}", False),
    ("k_th", rf"\bk_?th\s*=\s*{_NUM}", False),
    ("A_m2", rf"\bA\s*=\s*{_NUM}\s*m[²2]\b", False),
    ("dT_K", rf"(?:ΔT|dT)\s*=\s*{_NUM}\s*[K°C]?", False),
    ("L_th", rf"\bL_?th\s*=\s*{_NUM}\s*(cm|mm|m)?\b", True),
    ("T1_K", rf"\bT_?1\s*=\s*{_NUM}\s*K\b", False),
    ("V1_m3", rf"\bV_?1\s*=\s*{_NUM}\s*m[³3]?", False),
    ("V2_m3", rf"\bV_?2\s*=\s*{_NUM}\s*m[³3]?", False),
    ("gamma_ad", rf"(?:γ_?ad|gamma)\s*=\s*{_NUM}", False),
    ("T_cold", rf"\bT_?(?:cold|f)\s*=\s*{_NUM}\s*K\b", False),
    ("T_hot", rf"\bT_?(?:hot|c)\s*=\s*{_NUM}\s*K\b", False),
    ("n_q", rf"\bn_?q\s*=\s*{_NUM}", False),
    ("m_q", rf"\bm_?q\s*=\s*{_NUM}", False),
    ("L_well", rf"\bL_?well\s*=\s*{_NUM}\s*(nm|pm|m)?\b", True),
    ("dx_m", rf"(?:Δx|dx)\s*=\s*{_NUM}\s*(nm|pm|m)?\b", True),
    ("n_i", rf"\bn_?i\s*=\s*{_NUM}", False),
    ("N_D", rf"\bN_?D\s*=\s*{_NUM}", False),
    ("N_A", rf"\bN_?A\s*=\s*{_NUM}", False),
    ("mdot_kgs", rf"(?:ṁ|mdot|flujo\s+m[aá]sico)\s*(?:de|=)?\s*{_NUM}\s*kg/s", False),
    ("Isp_s", rf"\bI_?sp\s*=\s*{_NUM}\s*s?\b", False),
    ("h_sat_km", rf"\bh\s*=\s*{_NUM}\s*km\b", False),
    ("T_orb_s", rf"\bT_?orb\s*=\s*{_NUM}\s*s\b", False),
    ("rho_refl", rf"\bρ_?refl\s*=\s*{_NUM}", False),
    ("S_solar", rf"\bS_?solar\s*=\s*{_NUM}", False),
    ("A_sail", rf"\bA_?sail\s*=\s*{_NUM}\s*m[²2]?", False),
)

_TARGET_RULES: tuple[tuple[str, str], ...] = (
    ("A_eff", r"[aá]rea\s+efectiva|\ba_?e\b"),
    ("G_dish", r"ganancia.*parab[oó]lic|\bg_?dish\b"),
    ("HPBW_deg", r"ancho\s+de\s+haz|\bhpbw\b|θ_?3db"),
    ("R_ff", r"campo\s+lejano|fraunhofer|\br_?ff\b"),
    ("P_rx_W", r"potencia\s+recibida.*friis|\bp_?rx_?w\b"),
    ("P_radar_W", r"potencia.*radar|ecuaci[oó]n\s+radar"),
    ("Z0_coax", r"impedancia.*coaxial|\bz0_?coax\b"),
    ("eps_eff", r"permitividad\s+efectiva|microstrip"),
    ("Z0_2w", r"bifilar|\bz0_?2w\b"),
    ("lambda_g", r"longitud\s+de\s+onda\s+guiada|λ_?g"),
    ("vp_wg", r"velocidad\s+de\s+fase.*gu[ií]a|\bv_?p_?wg\b"),
    ("vg_wg", r"velocidad\s+de\s+grupo|\bv_?g\b"),
    ("theta_acc_deg", r"[aá]ngulo\s+de\s+aceptaci[oó]n|θ_?a"),
    ("M_modes", r"n[uú]mero\s+de\s+modos|\bm_?modes\b"),
    ("disp_s_m", r"dispersi[oó]n\s+intermodal|Δτ/L"),
    ("FSR_Hz", r"rango\s+espectral\s+libre|fabry[- ]?perot|\bfsr\b"),
    ("finesse", r"\bfinesse\b"),
    ("resp_AW", r"responsividad|\br_?λ\b"),
    ("i_shot", r"ruido\s+shot|\bi_?shot\b"),
    ("T_eq_noise_K", r"temperatura\s+(?:equivalente\s+)?de\s+ruido|\bt_?e\b"),
    ("ts_2pct", r"tiempo\s+de\s+establecimiento.*2\s*%|\bt_?s_?2"),
    ("ts_5pct", r"tiempo\s+de\s+establecimiento.*5\s*%|\bt_?s_?5"),
    ("tr_s", r"tiempo\s+de\s+subida|\bt_?r\b"),
    ("ess_step", r"error\s+(?:en\s+r[eé]gimen\s+)?permanente.*escal[oó]n|\be_?ss\b"),
    ("ess_ramp", r"error\s+(?:en\s+r[eé]gimen\s+)?permanente.*rampa"),
    ("PM_deg", r"margen\s+de\s+fase|\bpm\b"),
    ("V_bridge", r"puente\s+de\s+wheatstone|tensi[oó]n\s+del\s+puente|\bv_?br\b"),
    ("dR_ohm", r"variaci[oó]n\s+de\s+resistencia|ΔR"),
    ("G_ina", r"amplificador\s+de\s+instrumentaci[oó]n|\bg_?ina\b"),
    ("ENOB", r"\benob\b|bits?\s+efectivos"),
    ("SNR_jit_dB", r"snr.*jitter|jitter.*snr"),
    ("dSQNR_osr_dB", r"ganancia.*sobremuestreo|\bosr\b.*sqnr"),
    ("dI_L_buck", r"rizado\s+de\s+corriente|ΔI_?L"),
    ("dV_out_buck", r"rizado\s+de\s+tensi[oó]n|ΔV_?out"),
    ("L_crit", r"inductancia\s+cr[ií]tica|\bl_?crit\b"),
    ("N_butt", r"orden.*butterworth|\bn_?butt\b"),
    ("G_fft_dB", r"ganancia.*fft|\bg_?fft\b"),
    ("SNR_mf", r"filtro\s+adaptado|\bsnr_?mf\b"),
    ("T_ofdm", r"duraci[oó]n.*ofdm|\bt_?ofdm\b"),
    ("B_rc_Hz", r"coseno\s+alzado|\bb_?rc\b"),
    ("I_XY", r"informaci[oó]n\s+mutua|I\(X;Y\)"),
    ("eta_code", r"eficiencia\s+de\s+codificaci[oó]n"),
    ("C_bsc", r"capacidad.*bsc|canal\s+binario\s+sim[eé]trico"),
    ("C_bec", r"capacidad.*bec|canal.*borrado"),
    ("R_code", r"tasa\s+de\s+c[oó]digo|\br_?c\b"),
    ("t_corr", r"errores?\s+corregibles?"),
    ("e_det", r"errores?\s+detectables?"),
    ("rho_q", r"utilizaci[oó]n.*(?:cola|m/m/1)|\bρ\b"),
    ("L_q", r"clientes?\s+medios?.*sistema|longitud\s+media.*cola"),
    ("W_q", r"tiempo\s+medio\s+en\s+(?:el\s+)?sistema|ley\s+de\s+little"),
    ("T_cpu_s", r"tiempo\s+de\s+(?:ejecuci[oó]n|cpu)"),
    ("MIPS", r"\bmips\b"),
    ("S_pipe", r"aceleraci[oó]n.*pipeline"),
    ("S_gust", r"gustafson"),
    ("U_rms", r"cota.*rms|liu[- ]?layland"),
    ("R_uart_bps", r"tasa.*[uú]til.*uart|uart.*tasa"),
    ("t_spi_s", r"tiempo.*spi"),
    ("t_bat_h", r"autonom[ií]a.*bater[ií]a"),
    ("T_j_C", r"temperatura\s+de\s+uni[oó]n|\bt_?j\b"),
    ("P_max_th_W", r"potencia\s+m[aá]xima\s+disipable"),
    ("L_I_dB", r"nivel\s+de\s+intensidad\s+sonora|\bl_?i\b"),
    ("dL_dist_dB", r"atenuaci[oó]n\s+sonora"),
    ("T60_s", r"reverberaci[oó]n|sabine|\bt_?60\b"),
    ("Qdot_W", r"flujo\s+de\s+calor|conducci[oó]n.*fourier"),
    ("T2_K", r"temperatura\s+final.*adiab[aá]tic"),
    ("W_iso_J", r"trabajo.*isot[eé]rmic"),
    ("dS_iso", r"entrop[ií]a.*isot[eé]rmic"),
    ("COP_ref", r"\bcop\b.*(?:refrigerador|carnot)"),
    ("E_well_eV", r"pozo\s+cu[aá]ntico"),
    ("dp_min", r"heisenberg|incertidumbre.*momento"),
    ("p0_sc", r"portadores?\s+minoritarios?|acci[oó]n\s+de\s+masas"),
    ("V_bi", r"potencial\s+(?:interno|de\s+contacto)|\bv_?bi\b"),
    ("sigma_sc", r"conductividad.*semiconductor"),
    ("V_hall", r"efecto\s+hall|tensi[oó]n\s+hall"),
    ("F_thrust_N", r"empuje.*cohete"),
    ("a_drag", r"arrastre\s+atmosf[eé]rico"),
    ("g_h_ms2", r"gravedad\s+a\s+altitud"),
    ("T_orb_s", r"per[ií]odo\s+orbital"),
    ("r_sync_km", r"radio\s+orbital\s+s[ií]ncrono|\br_?sync\b"),
    ("F_srp_N", r"presi[oó]n\s+de\s+radiaci[oó]n\s+solar|vela\s+solar"),
)


_COMPILED_EXTRACT: tuple[tuple[str, re.Pattern[str], bool], ...] = tuple(
    (key, re.compile(pat, re.I), has_pref) for key, pat, has_pref in _EXTRACT_RULES
)
_COMPILED_TARGETS: tuple[tuple[str, re.Pattern[str]], ...] = tuple(
    (key, re.compile(pat, re.I)) for key, pat in _TARGET_RULES
)
_ANY_TARGET_RE = re.compile("|".join(f"(?:{pat})" for _, pat in _TARGET_RULES), re.I)


def extract_universal_known(text: str, base: dict[str, float]) -> dict[str, float]:
    out = dict(base)
    for key, pat, has_pref in _COMPILED_EXTRACT:
        if m := pat.search(text):
            pref = (m[2] or "") if has_pref and m.lastindex and m.lastindex >= 2 else ""
            # Unidades de longitud 'cm'/'mm'/'nm'/'pm'/'um' -> prefijo 'c'/'m'/'n'/'p'/'u'
            if pref in ("cm", "mm", "nm", "pm", "um", "µm", "μm"):
                pref = pref[0]
            elif pref == "m":
                pref = ""
            out[key] = _f(m[1], pref)
    return out


def detect_universal_targets(asks: str) -> list[str]:
    if not _ANY_TARGET_RE.search(asks):
        return []
    return [key for key, pat in _COMPILED_TARGETS if pat.search(asks)]


def solve_exam_universal_advanced(text: str, domain: str = "auto") -> ExamSolution | None:
    """Resuelve N apartados encadenados sobre las 80 leyes avanzadas de ingeniería desde texto libre."""
    if not _ANY_TARGET_RE.search(text):
        return None
    stem, found_parts = split_exam_parts(text)
    if not any(_ANY_TARGET_RE.search(p.asks) for p in found_parts):
        return None
    known = extract_universal_known(stem or text, {})
    inherited_notes: list[str] = []
    results: list[ExamPartResult] = []
    any_solved = False

    for p in found_parts:
        override = has_local_override(p.asks)
        work_known = extract_universal_known(p.asks, {} if override else known)
        if override:
            for k, v in extract_universal_known(stem or text, {}).items():
                work_known.setdefault(k, v)
        targets = detect_universal_targets(p.asks)
        unknown_targets = [t for t in targets if t not in work_known] or targets
        inh = tuple(inherited_notes) if (inherited_notes and not override) else ()
        src = f"apartado {p.label})" if p.label else "motor"

        if not unknown_targets:
            results.append(ExamPartResult(p.label, p.asks, False, domain, inherited=inh, error="Sin objetivos avanzados detectados."))
            continue
        ded = deduce(work_known, unknown_targets, _ALL_NEW_LAWS, part_source=src)
        if ded.missing or not ded.steps:
            results.append(ExamPartResult(p.label, p.asks, False, domain, inherited=inh, error=f"Faltan datos para {', '.join(ded.missing)}."))
            continue
        any_solved = True
        if not override:
            known.update(work_known)
            for q in ded.quantities:
                if isinstance(q.value, (int, float)):
                    known[q.key] = float(q.value)
        for q in ded.quantities:
            if q.key in ded.reached:
                inherited_notes.append(f"{q.label} = {q.formatted()}")
        summary = "; ".join(f"{q.label} = {q.formatted()}" for q in ded.quantities if q.key in ded.reached)
        results.append(ExamPartResult(
            label=p.label, asks=p.asks, solved=True, domain=domain,
            summary=summary, values=ded.quantities, steps=ded.steps, inherited=inh,
        ))

    return ExamSolution(domain, tuple(results)) if any_solved else None


__all__ = ["detect_universal_targets", "extract_universal_known", "solve_exam_universal_advanced"]
