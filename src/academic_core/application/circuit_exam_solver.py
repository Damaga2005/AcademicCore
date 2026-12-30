# SPDX-License-Identifier: MIT
"""Resolución tipo examen para Circuitos: cálculos previos encadenados y apartados a) -> b) -> c).

Usa los calculadores reales de ``application.circuit_tools`` y ``application.statement_tools``.
Cuando un apartado necesita magnitudes intermedias (p. ej. Vth y Rth antes de calcular la carga
o la máxima potencia, o Γ_L antes de ROE/pérdidas de retorno, o punto Q antes de ganancia),
calcula cada paso previo y los entrega en orden. Si faltan datos, falla cerrado.
"""

from __future__ import annotations

import math
import re

from academic_core.application import circuit_tools as CT
from academic_core.application import statement_tools as ST
from academic_core.application.deductive_chain import Law, deduce
from academic_core.application.exam_laws_advanced import CIRCUIT_LAWS_ADVANCED
from academic_core.application.exam_laws_control_dsp import CONTROL_DSP_LAWS
from academic_core.application.exam_laws_extended import CIRCUIT_LAWS_EXTENDED
from academic_core.application.exam_laws_info_comm_comp import INFO_COMM_COMP_LAWS
from academic_core.application.exam_laws_rf_photonics import RF_PHOTONICS_LAWS
from academic_core.application.exam_laws_wave2 import CIRCUIT_LAWS_WAVE2
from academic_core.application.switched_circuit_transient import solve_switched_netlist_transient
from academic_core.application.exam_solver import (
    ExamPartResult,
    ExamQuantity,
    ExamSolution,
    ExamStep,
    has_local_override,
    split_exam_parts,
)

# Base deductiva multi-salto para Circuitos / RF / Potencia cuando hay pocos datos iniciales
_CIRCUIT_LAWS: tuple[Law, ...] = (
    Law("I_from_PR", "Corriente a partir de potencia y resistencia", ("P", "R"), "I", "I", "A", "I = √(P / R)",
        lambda s: math.sqrt(s["P"] / s["R"]) if s["R"] > 0 and s["P"] >= 0 else None),
    Law("V_from_IR", "Tensión por ley de Ohm", ("I", "R"), "V", "V", "V", "V = I · R",
        lambda s: s["I"] * s["R"]),
    Law("I_from_VR", "Corriente por ley de Ohm", ("V", "R"), "I", "I", "A", "I = V / R",
        lambda s: s["V"] / s["R"] if s["R"] > 0 else None),
    Law("R_from_VI", "Resistencia por ley de Ohm", ("V", "I"), "R", "R", "Ω", "R = V / I",
        lambda s: s["V"] / s["I"] if s["I"] > 0 else None),
    Law("P_from_VI", "Potencia disipada", ("V", "I"), "P", "P", "W", "P = V · I",
        lambda s: s["V"] * s["I"]),
    Law("E_J_from_Pt", "Energía disipada en julios", ("P", "t"), "E_J", "E", "J", "E = P · t",
        lambda s: s["P"] * s["t"] if s["t"] >= 0 else None),
    Law("E_Wh_from_EJ", "Energía en vatios-hora (Wh)", ("E_J",), "E_Wh", "E (Wh)", "Wh", "E_Wh = E / 3600",
        lambda s: s["E_J"] / 3600.0),
    Law("Vth_div", "Tensión de Thévenin del divisor", ("Vin", "R1", "R2"), "Vth", "V_th", "V", "V_th = V_in · R2 / (R1 + R2)",
        lambda s: s["Vin"] * s["R2"] / (s["R1"] + s["R2"]) if (s["R1"] + s["R2"]) > 0 else None),
    Law("Rth_par", "Resistencia de Thévenin (R1 ‖ R2)", ("R1", "R2"), "Rth", "R_th", "Ω", "R_th = R1·R2 / (R1 + R2)",
        lambda s: s["R1"] * s["R2"] / (s["R1"] + s["R2"]) if (s["R1"] + s["R2"]) > 0 else None),
    Law("I_L_th", "Corriente en la carga RL", ("Vth", "Rth", "RL"), "I_L", "I_L", "A", "I_L = V_th / (R_th + R_L)",
        lambda s: s["Vth"] / (s["Rth"] + s["RL"]) if (s["Rth"] + s["RL"]) > 0 else None),
    Law("V_L_th", "Tensión en la carga RL", ("I_L", "RL"), "V_L", "V_L", "V", "V_L = I_L · R_L",
        lambda s: s["I_L"] * s["RL"]),
    Law("P_L_th", "Potencia entregada a la carga", ("V_L", "I_L"), "P_L", "P_L", "W", "P_L = V_L · I_L",
        lambda s: s["V_L"] * s["I_L"]),
    Law("P_max_th", "Máxima potencia transferible (RL = Rth)", ("Vth", "Rth"), "P_max", "P_max", "W", "P_max = V_th² / (4·R_th)",
        lambda s: (s["Vth"] ** 2) / (4.0 * s["Rth"]) if s["Rth"] > 0 else None),
    Law("Gamma_rf", "Coeficiente de reflexión en carga", ("Z0", "ZL"), "Gamma_L", "Γ_L", "", "Γ_L = (Z_L − Z_0) / (Z_L + Z_0)",
        lambda s: (s["ZL"] - s["Z0"]) / (s["ZL"] + s["Z0"]) if (s["ZL"] + s["Z0"]) != 0 else None),
    Law("ROE_rf", "Relación de onda estacionaria (ROE/VSWR)", ("Gamma_L",), "ROE", "ROE", "", "ROE = (1 + |Γ_L|) / (1 − |Γ_L|)",
        lambda s: (1.0 + abs(s["Gamma_L"])) / (1.0 - abs(s["Gamma_L"])) if abs(s["Gamma_L"]) < 1.0 else None),
    Law("RL_dB_rf", "Pérdidas de retorno (Return Loss)", ("Gamma_L",), "RL_dB", "RL", "dB", "RL = −20·log10(|Γ_L|)",
        lambda s: -20.0 * math.log10(abs(s["Gamma_L"])) if abs(s["Gamma_L"]) > 0 else None),
    Law("P_ref_rf", "Potencia reflejada en la carga", ("Gamma_L", "P_inc"), "P_ref", "P_ref", "W", "P_ref = |Γ_L|² · P_inc",
        lambda s: (abs(s["Gamma_L"]) ** 2) * s["P_inc"] if s["P_inc"] >= 0 else None),
    Law("P_trans_rf", "Potencia transmitida a la carga", ("Gamma_L", "P_inc"), "P_trans", "P_trans", "W", "P_trans = (1 − |Γ_L|²) · P_inc",
        lambda s: (1.0 - abs(s["Gamma_L"]) ** 2) * s["P_inc"] if s["P_inc"] >= 0 else None),
    # Resistividad / Pouillet (CEM Parcial 2024 P1b)
    Law("R_pouillet", "Resistencia de un conductor (ley de Pouillet)", ("rho", "L_cond", "A_sec"), "R", "R", "Ω", "R = ρ · ℓ / A",
        lambda s: s["rho"] * s["L_cond"] / s["A_sec"] if s["A_sec"] > 0 else None),
    Law("L_pouillet", "Longitud de hilo necesaria (ley de Pouillet)", ("R", "A_sec", "rho"), "L_cond", "ℓ", "m", "ℓ = R · A / ρ",
        lambda s: s["R"] * s["A_sec"] / s["rho"] if s["rho"] > 0 else None),
    # Transitorios RC / RL de 1.er orden (AC)
    Law("tau_rc", "Constante de tiempo RC", ("R", "C"), "tau", "τ", "s", "τ = R · C",
        lambda s: s["R"] * s["C"] if s["R"] > 0 and s["C"] > 0 else None),
    Law("fc_rc", "Frecuencia de corte RC", ("tau",), "fc", "f_c", "Hz", "f_c = 1 / (2π·τ)",
        lambda s: 1.0 / (2.0 * math.pi * s["tau"]) if s["tau"] > 0 else None),
    Law("tau_rl", "Constante de tiempo RL", ("R", "L"), "tau", "τ", "s", "τ = L / R",
        lambda s: s["L"] / s["R"] if s["R"] > 0 and s["L"] > 0 else None),
    # MOSFET saturación y pequeña señal (AC)
    Law("id_mos", "Corriente de drenador en saturación (MOSFET)", ("K_mos", "Vgs", "Vt"), "ID", "I_D", "A", "I_D = (K/2)·(V_GS − V_T)²",
        lambda s: 0.5 * s["K_mos"] * (s["Vgs"] - s["Vt"]) ** 2 if s["Vgs"] > s["Vt"] else 0.0),
    Law("gm_mos", "Transconductancia g_m (MOSFET)", ("K_mos", "Vgs", "Vt"), "gm", "g_m", "S", "g_m = K·(V_GS − V_T)",
        lambda s: s["K_mos"] * (s["Vgs"] - s["Vt"]) if s["Vgs"] > s["Vt"] else 0.0),
    Law("av_mos_vac", "Ganancia en pequeña señal sin carga (fuente común)", ("gm", "RD"), "Av", "A_v", "", "A_v = −g_m · R_D",
        lambda s: -s["gm"] * s["RD"]),
    Law("av_mos_carga", "Ganancia en pequeña señal con carga R_L", ("gm", "RD", "RL"), "Av_carga", "A_v (con R_L)", "", "A_v = −g_m · (R_D ‖ R_L)",
        lambda s: -s["gm"] * (s["RD"] * s["RL"] / (s["RD"] + s["RL"])) if (s["RD"] + s["RL"]) > 0 else None),
    # Amplificador operacional ideal (Circuits Analògics)
    Law("av_opamp_inv", "Ganancia de AO inversor", ("R1", "R2"), "Av_inv", "A_v (inv)", "", "A_v = −R_2 / R_1",
        lambda s: -s["R2"] / s["R1"] if s["R1"] > 0 else None),
    Law("av_opamp_noinv", "Ganancia de AO no inversor", ("R1", "R2"), "Av_noinv", "A_v (no inv)", "", "A_v = 1 + R_2 / R_1",
        lambda s: 1.0 + s["R2"] / s["R1"] if s["R1"] > 0 else None),
) + CIRCUIT_LAWS_EXTENDED + CIRCUIT_LAWS_WAVE2 + CIRCUIT_LAWS_ADVANCED + CONTROL_DSP_LAWS[:15] + INFO_COMM_COMP_LAWS[17:] + RF_PHOTONICS_LAWS[6:9]

_UNIT_MULT = {"p": 1e-12, "n": 1e-9, "u": 1e-6, "µ": 1e-6, "μ": 1e-6, "m": 1e-3, "": 1.0, "k": 1e3, "M": 1e6, "G": 1e9}


def _to_si(raw: str) -> float | None:
    m = re.match(r"\s*([-+]?\d+(?:[.,]\d+)?)\s*([pnuµμmkMG]?)", raw.strip())
    if not m:
        return None
    return float(m[1].replace(",", ".")) * _UNIT_MULT.get(m[2], 1.0)


def _extract_circuit_known(text: str, existing: dict[str, float]) -> dict[str, float]:
    out = dict(existing)
    for k, raw in _extract_named(text).items():
        val = _to_si(raw)
        if val is None:
            continue
        kmap = {"vin": "Vin", "r1": "R1", "r2": "R2", "rl": "RL", "r": "R", "vth": "Vth", "rth": "Rth", "z0": "Z0", "zl": "ZL", "v": "V", "i": "I"}
        if k in kmap:
            out[kmap[k]] = val
    s = text.replace(",", ".")
    if "R" not in out and (m := re.search(r"resistencia\s+de\s+(\d+(?:\.\d+)?)\s*([pnuµμmkMG]?)[Ωω]", s, re.I)):
        out["R"] = float(m[1]) * _UNIT_MULT.get(m[2], 1.0)
    if m := re.search(r"(\d+(?:\.\d+)?)\s*(k|m)?W\b", s):
        val = float(m[1]) * (1e3 if m[2] == "k" else 1e-3 if m[2] == "m" else 1.0)
        if re.search(r"incidente|p_?inc", s, re.I):
            out["P_inc"] = val
        else:
            out["P"] = val
    if m := re.search(r"(\d+(?:\.\d+)?)\s*(min(?:utos?)?|h(?:oras?)?|s(?:egundos?)?)\b", s, re.I):
        u = m[2].lower()
        sc = 60.0 if u.startswith("min") else 3600.0 if u.startswith("h") else 1.0
        out["t"] = float(m[1]) * sc
    if m := re.search(r"\bR_?D\s*=\s*(\d+(?:\.\d+)?)\s*([pnuµμmkMG]?)[Ωω]", s, re.I):
        out["RD"] = float(m[1]) * _UNIT_MULT.get(m[2], 1.0)
    if m := re.search(r"\bK'?\s*=\s*(\d+(?:\.\d+)?)\s*([mµμu]?)A/V[²2]", s, re.I):
        out["K_mos"] = float(m[1]) * _UNIT_MULT.get(m[2], 1.0)
    if m := re.search(r"\bV_?(?:GS|gs)\s*=\s*(\d+(?:\.\d+)?)\s*V\b", s):
        out["Vgs"] = float(m[1])
    if m := re.search(r"\bV_?(?:T|th|t)\s*=\s*(\d+(?:\.\d+)?)\s*V\b", s):
        out["Vt"] = float(m[1])
    if m := re.search(r"\bC\s*=\s*(\d+(?:\.\d+)?)\s*([pnuµμmkMG]?)F\b", s):
        out["C"] = float(m[1]) * _UNIT_MULT.get(m[2], 1.0)
    if m := re.search(r"\bL\s*=\s*(\d+(?:\.\d+)?)\s*([pnuµμmkMG]?)H\b", s):
        out["L"] = float(m[1]) * _UNIT_MULT.get(m[2], 1.0)
    # Parámetros Friis, Buck/Boost, transformador y adaptador λ/4 desde texto libre
    if m := re.search(r"\bF_?1\s*=\s*(\d+(?:\.\d+)?)", s):
        out["F1"] = float(m[1])
    if m := re.search(r"\bF_?2\s*=\s*(\d+(?:\.\d+)?)", s):
        out["F2"] = float(m[1])
    if m := re.search(r"\bG_?1\s*=\s*(\d+(?:\.\d+)?)", s):
        out["G1"] = float(m[1])
    if m := re.search(r"\bV_?in\s*=\s*(\d+(?:\.\d+)?)\s*V?", s, re.I):
        out["V_in"] = float(m[1])
    if m := re.search(r"\bV_?out\s*=\s*(\d+(?:\.\d+)?)\s*V?", s, re.I):
        out["V_out"] = float(m[1])
    # Divisor de corriente, transformador, OpAmp, diodo, BJT, AC/trifásica, ruido térmico, S11, 555, Zener
    if m := re.search(r"\bI_?tot\s*=\s*(\d+(?:\.\d+)?)\s*([pnuµμmkMG]?)A\b", s, re.I):
        out["I_tot"] = float(m[1]) * _UNIT_MULT.get(m[2], 1.0)
    if m := re.search(r"\bN_?1\s*=\s*(\d+(?:\.\d+)?)", s):
        out["N1"] = float(m[1])
    if m := re.search(r"\bN_?2\s*=\s*(\d+(?:\.\d+)?)", s):
        out["N2"] = float(m[1])
    if m := re.search(r"\bV_?1\s*=\s*(\d+(?:\.\d+)?)\s*V?", s):
        out["V1"] = float(m[1])
    if m := re.search(r"\bR_?f\s*=\s*(\d+(?:\.\d+)?)\s*([pnuµμmkMG]?)[Ωω]", s, re.I):
        out["Rf"] = float(m[1]) * _UNIT_MULT.get(m[2], 1.0)
    if m := re.search(r"\bR_?in\s*=\s*(\d+(?:\.\d+)?)\s*([pnuµμmkMG]?)[Ωω]", s, re.I):
        out["Rin"] = float(m[1]) * _UNIT_MULT.get(m[2], 1.0)
    if m := re.search(r"(?:β|beta)\s*=\s*(\d+(?:\.\d+)?)", s, re.I):
        out["beta_bjt"] = float(m[1])
    if m := re.search(r"\bI_?B\s*=\s*(\d+(?:\.\d+)?)\s*([pnuµμmkMG]?)A\b", s):
        out["I_B"] = float(m[1]) * _UNIT_MULT.get(m[2], 1.0)
    if m := re.search(r"\bV_?(?:gamma|γ)\s*=\s*(\d+(?:\.\d+)?)\s*V?", s, re.I):
        out["V_gamma"] = float(m[1])
    if m := re.search(r"\bV_?rms\s*=\s*(\d+(?:\.\d+)?)\s*V?", s, re.I):
        out["V_rms"] = float(m[1])
    if m := re.search(r"\bI_?rms\s*=\s*(\d+(?:\.\d+)?)\s*([mµu]?)A\b", s, re.I):
        out["I_rms"] = float(m[1]) * _UNIT_MULT.get(m[2], 1.0)
    if m := re.search(r"(?:cos\s*\(?φ\)?|fp|factor\s+de\s+potencia)\s*(?:de|=)?\s*(\d+(?:\.\d+)?)", s, re.I):
        out["pf"] = float(m[1])
    if m := re.search(r"\|?S_?11\|?\s*=\s*(\d+(?:\.\d+)?)", s, re.I):
        out["S11_mag"] = float(m[1])
    if m := re.search(r"\bV_?Z\s*=\s*(\d+(?:\.\d+)?)\s*V?", s):
        out["V_Z"] = float(m[1])
    if m := re.search(r"\bI_?Z\s*=\s*(\d+(?:\.\d+)?)\s*([mµu]?)A\b", s):
        out["I_Z"] = float(m[1]) * _UNIT_MULT.get(m[2], 1.0)
    if m := re.search(r"\bI_?L\s*=\s*(\d+(?:\.\d+)?)\s*([mµu]?)A\b", s):
        out["I_L"] = float(m[1]) * _UNIT_MULT.get(m[2], 1.0)
    if m := re.search(r"\bf\s*=\s*(\d+(?:\.\d+)?)\s*([kMG]?)Hz\b", s, re.I):
        out["f"] = float(m[1]) * _UNIT_MULT.get(m[2], 1.0)
    # Entradas inversas (f0_rlc, P_ac, S_VA, IL_dB, P_dBm) para despeje bidireccional
    if m := re.search(r"\bf_?0\s*=\s*(\d+(?:\.\d+)?)\s*([kMG]?)Hz\b", s, re.I):
        out["f0_rlc"] = float(m[1]) * _UNIT_MULT.get(m[2], 1.0)
    if m := re.search(r"\bP_?ac\s*=\s*(\d+(?:\.\d+)?)\s*([kM]?)W\b", s, re.I):
        out["P_ac"] = float(m[1]) * _UNIT_MULT.get(m[2], 1.0)
    if m := re.search(r"\bS\s*=\s*(\d+(?:\.\d+)?)\s*([kM]?)VA\b", s, re.I):
        out["S_VA"] = float(m[1]) * _UNIT_MULT.get(m[2], 1.0)
    if m := re.search(r"\bIL\s*=\s*(\d+(?:\.\d+)?)\s*dB\b", s, re.I):
        out["IL_dB"] = float(m[1])
    if m := re.search(r"([-+]?\d+(?:\.\d+)?)\s*dBm\b", s, re.I):
        out["P_dBm"] = float(m[1])
    # Semiconductores avanzados: Shockley (I_S, V_D, n) y MOSFET triodo (K_mos, V_ov, V_DS)
    if m := re.search(r"\bI_?S\s*=\s*(\d+(?:\.\d+)?(?:e[+-]?\d+)?)\s*([pnuµμm]?)A\b", s):
        out["I_S"] = float(m[1]) * _UNIT_MULT.get(m[2], 1.0)
    if m := re.search(r"\bV_?D\s*=\s*(\d+(?:\.\d+)?)\s*V\b", s):
        out["V_D"] = float(m[1])
    if m := re.search(r"\bn\s*=\s*(\d+(?:\.\d+)?)\b", s) and "I_S" in out:
        if mn := re.search(r"\bn\s*=\s*(\d+(?:\.\d+)?)\b", s):
            out["n_id"] = float(mn[1])
    elif "I_S" in out:
        out.setdefault("n_id", 1.0)
    if m := re.search(r"\bV_?ov\s*=\s*(\d+(?:\.\d+)?)\s*V\b", s, re.I):
        out["V_ov"] = float(m[1])
    if m := re.search(r"\bV_?DS\s*=\s*(\d+(?:\.\d+)?)\s*V\b", s, re.I):
        out["V_DS"] = float(m[1])
    if "K_mos" not in out and (m := re.search(r"\bK\s*=\s*(\d+(?:\.\d+)?)\s*(m?)A/V[²2]", s, re.I)):
        out["K_mos"] = float(m[1]) * (1e-3 if m[2].lower() == "m" else 1.0)
    return out


def _detect_circuit_targets(asks: str) -> list[str]:
    low = asks.lower()
    targets: list[str] = []
    checks = (
        ("Vth", r"v_?th|tensi[oó]n\s+de\s+th[eé]venin|equivalente\s+de\s+th[eé]venin"),
        ("Rth", r"r_?th|resistencia\s+de\s+th[eé]venin|equivalente\s+de\s+th[eé]venin"),
        ("I_L", r"\bi_l\b|corriente\s+en\s+(?:la\s+)?carga"),
        ("V_L", r"v_?l\b|tensi[oó]n\s+en\s+(?:la\s+)?carga"),
        ("P_L", r"p_?l\b|potencia\s+en\s+(?:la\s+)?carga"),
        ("P_max", r"m[aá]xima\s+potencia"),
        ("V", r"\btensi[oó]n\b|\bvoltaje\b"),
        ("I", r"\bcorriente\b(?!\s+(?:de\s+drenador|en\s+(?:la\s+)?carga|en\s+zona\s+triodo|del\s+diodo|de\s+colector))|\bintensidad\b"),
        ("R", r"\bresistencia\b(?!\s+(?:de\s+canal|din[aá]mica|limitadora|de\s+th[eé]venin))"),
        ("P", r"(?<!factor\sde\s)\bpotencia\b(?!\s+(?:incidente|reflejada|transmitida|en\s+la\s+carga|m[aá]xima|aparente|activa|reactiva))"),
        ("E_Wh", r"\bwh\b|vatios[- ]?hora"),
        ("E_J", r"\benerg[ií]a\b(?!\s+en\s+wh)"),
        ("Gamma_L", r"reflexi[oó]n|gamma"),
        ("ROE", r"\broe\b|\bvswr\b|onda\s+estacionaria"),
        ("RL_dB", r"p[eé]rdidas?\s+de\s+retorno|return\s+loss"),
        ("P_ref", r"potencia\s+reflejada|p_?ref"),
        ("P_trans", r"potencia\s+transmitida|p_?trans|potencia\s+entregada\s+a\s+la\s+carga"),
        ("tau", r"constante\s+de\s+tiempo|\btau\b|τ"),
        ("ID", r"\bi_?d\b|corriente\s+de\s+drenador"),
        ("gm", r"\bg_?m\b|transconductancia"),
        ("Av_carga", r"ganancia\s+con\s+carga|a_?v.*carga"),
        ("Av", r"\ba_?v\b|ganancia\s+(?:de\s+tensi[oó]n|en\s+peque[ñn]a\s+se[ñn]al)"),
        ("f0_rlc", r"frecuencia\s+de\s+resonancia|\bf_?0\b"),
        ("Q_rlc", r"factor\s+de\s+calidad|\bq\b"),
        ("BW_rlc", r"ancho\s+de\s+banda|\bbw\b"),
        ("F_tot", r"factor\s+de\s+ruido|friis"),
        ("NF_tot_dB", r"figura\s+de\s+ruido|(?<![0-9.,]\s)\bnf\b"),
        ("D_buck", r"ciclo\s+de\s+trabajo.*buck|\bbuck\b"),
        ("D_boost", r"ciclo\s+de\s+trabajo.*boost|\bboost\b"),
        ("Z_q", r"cuarto\s+de\s+onda|λ/4|z_?λ/4|adaptador"),
        ("I_R1", r"divisor\s+de\s+corriente|corriente\s+en\s+r_?1|\bi_?1\b"),
        ("V2", r"tensi[oó]n\s+secundaria|\bv_?2\b"),
        ("Z_ref", r"impedancia\s+reflejada|z_?ref"),
        ("P_dBm", r"\bdbm\b"),
        ("Av_inv", r"inversor(?!.*no)"),
        ("Av_noninv", r"no\s+inversor"),
        ("I_D", r"corriente\s+del\s+diodo|diodo.*\bi_?d\b"),
        ("I_C", r"corriente\s+de\s+colector|\bi_?c\b"),
        ("gm_bjt", r"transconductancia\s+(?:del\s+)?bjt"),
        ("X_L", r"reactancia\s+inductiva|\bx_?l\b"),
        ("X_C", r"reactancia\s+capacitiva|\bx_?c\b"),
        ("S_VA", r"potencia\s+aparente"),
        ("P_ac", r"potencia\s+activa"),
        ("Q_var", r"potencia\s+reactiva"),
        ("S21_mag", r"\|?s_?21\|?"),
        ("IL_dB", r"p[eé]rdidas?\s+de\s+inserci[oó]n|\bil\b"),
        ("R_s_zener", r"resistencia\s+limitadora|zener"),
        ("C", r"\bcapacidad\b|condensador\s+c\b"),
        ("L", r"\binductancia\b|bobina\s+l\b"),
        ("pf", r"factor\s+de\s+potencia|cos\s*\(?φ\)?"),
        ("S11_mag", r"\|?s_?11\|?"),
        ("alpha_rlc", r"factor\s+de\s+amortiguamiento|\bα\b|\balpha\b"),
        ("w0_rlc", r"frecuencia\s+natural|\bω_?0\b"),
        ("zeta_rlc", r"coeficiente\s+de\s+amortiguamiento|\bζ\b|\bzeta\b"),
        ("wd_rlc", r"frecuencia\s+amortiguada|\bω_?d\b"),
        ("Mp_pct", r"sobreimpulso|\bm_?p\b"),
        ("tp_s", r"tiempo\s+de\s+pico|\bt_?p\b"),
        ("H_mag", r"m[oó]dulo.*\|h|\|h\(j"),
        ("H_dB", r"ganancia\s+en\s+db|bode.*db"),
        ("phase_deg", r"fase\s+de\s+transferencia|∠h|\bfase\b.*bode"),
        ("I_D_sh", r"shockley|corriente.*diodo.*shockley"),
        ("r_d", r"resistencia\s+din[aá]mica|\br_?d\b"),
        ("ID_triode", r"triodo|zona\s+[oó]hmica"),
        ("r_on", r"resistencia\s+de\s+canal|\br_?on\b"),
    )
    for key, pat in checks:
        if re.search(pat, low):
            targets.append(key)
    return targets

_NAMED_VAL = re.compile(
    r"\b(V_?(?:in|dd|th|cc|s|fs|g|ref)|R_?(?:1|2|th|L|D|S|g)?|Z_?(?:0|L)|C|L|f|I_?(?:D|L)?|K|V_?(?:th|t|T))\s*=\s*"
    r"([-+]?\d+(?:[.,]\d+)?\s*(?:[pnuµμmkMG]?Hz|[pnuµμmkMG]?[ΩωVFHA]|mA/V[²2]|mm[²2]|dB|m)?)",
    re.I,
)


def _extract_named(text: str) -> dict[str, str]:
    found: dict[str, str] = {}
    for m in _NAMED_VAL.finditer(text):
        key = m[1].replace("_", "").lower()
        val = m[2].strip().replace(",", ".")
        found[key] = val
    return found


def _steps_from_tool(tool_id: str, out: CT.Result, source: str) -> list[ExamStep]:
    steps: list[ExamStep] = []
    for st in out.steps:
        if isinstance(st, dict):
            steps.append(ExamStep(
                title=str(st.get("title") or st.get("label") or tool_id),
                formula=str(st.get("formula") or out.formula),
                substitution=str(st.get("before") or ""),
                result=str(st.get("after") or ""),
                source=source,
            ))
        else:
            steps.append(ExamStep(title=tool_id, formula=out.formula, result=str(st), source=source))
    if not steps and out.values:
        steps.append(ExamStep(
            title=tool_id,
            formula=out.formula,
            result="; ".join(f"{v['name']} = {v['value']}" for v in out.values[:5]),
            source=source,
        ))
    return steps


def _quantities_from_tool(out: CT.Result, source: str) -> list[ExamQuantity]:
    return [
        ExamQuantity(key=v["key"], label=v["name"], value=v["value"].replace("\u202f", " "), source=source)
        for v in out.values
    ]


def _run_tool(tool_id: str, values: dict[str, str]) -> CT.Result | None:
    blank = {f["name"]: "" for f in CT.form(CT.home(tool_id), tool_id, None)}
    given = {k: values.get(k, "") for k in blank}
    out = CT.run(tool_id, given)
    return None if out.error else out


def _solve_thevenin_chain(asks: str, params: dict[str, str], label: str, inherited: tuple[str, ...]) -> ExamPartResult | None:
    """Cadena: (Vin, R1, R2) -> Vth (divisor) + Rth (paralelo) -> carga / máxima potencia (thevenin-carga)."""
    low = asks.lower()
    if not re.search(r"th[eé]venin|m[aá]xima potencia|potencia en (?:la )?carga|corriente en (?:la )?carga|tensi[oó]n en (?:la )?carga|r_?l", low):
        return None
    steps: list[ExamStep] = []
    qs: list[ExamQuantity] = []

    vth = params.get("vth")
    rth = params.get("rth")
    if not vth and all(k in params for k in ("vin", "r1", "r2")):
        d_out = _run_tool("divisor", {"vin": params["vin"], "r1": params["r1"], "r2": params["r2"]})
        if d_out is None:
            return None
        vout = next((v["value"].replace("\u202f", " ") for v in d_out.values if v["key"] in ("Vo", "Vout", "vout")), None)
        if not vout:
            return None
        vth = vout
        params["vth"] = vth
        steps.extend(_steps_from_tool("divisor", d_out, source="cálculo previo"))
        qs.append(ExamQuantity("Vth", "V_th", vth, source="cálculo previo"))

    if not rth and all(k in params for k in ("r1", "r2")):
        p_out = _run_tool("serie-paralelo", {"elemento": "R", "conexion": "paralelo", "valores": f"{params['r1']}; {params['r2']}"})
        if p_out is None:
            return None
        req = next((v["value"].replace("\u202f", " ") for v in p_out.values if v["key"] in ("Req", "R_eq", "Rp", "equivalente", "X_eq")), None)
        if not req and p_out.values:
            req = p_out.values[0]["value"].replace("\u202f", " ")
        if not req:
            return None
        rth = req
        params["rth"] = rth
        steps.extend(_steps_from_tool("serie-paralelo", p_out, source="cálculo previo"))
        qs.append(ExamQuantity("Rth", "R_th", rth, source="cálculo previo"))

    if not (vth and rth):
        return None

    src = f"apartado {label})" if label else "motor"
    if re.search(r"m[aá]xima potencia", low):
        rl = rth
    else:
        rl = params.get("rl", "")

    if rl:
        t_out = _run_tool("thevenin-carga", {"vth": vth, "rth": rth, "rl": rl})
        if t_out is None:
            return None
        steps.extend(_steps_from_tool("thevenin-carga", t_out, source=src))
        qs.extend(_quantities_from_tool(t_out, source=src))
        for q in _quantities_from_tool(t_out, source=src):
            params[q.key.lower()] = str(q.value)
    summary = "; ".join(f"{q.label} = {q.formatted()}" for q in qs[-4:])
    return ExamPartResult(
        label=label, asks=asks, solved=True, domain="circuits",
        summary=summary, values=tuple(qs), steps=tuple(steps), inherited=inherited,
    )


def _solve_rf_chain(asks: str, params: dict[str, str], label: str, inherited: tuple[str, ...]) -> ExamPartResult | None:
    """Cadena RF: (Z0, ZL/RL) -> Gamma_L (rebotes) -> ROE/VSWR y pérdidas de retorno RL_dB."""
    low = asks.lower()
    if not re.search(r"reflexi[oó]n|roe|vswr|onda estacionaria|p[eé]rdidas? de retorno|return loss", low):
        return None
    z0 = params.get("z0")
    zl = params.get("zl") or params.get("rl")
    if not (z0 and zl) and "gamma_l" not in params:
        return None

    steps: list[ExamStep] = []
    qs: list[ExamQuantity] = []
    src = f"apartado {label})" if label else "motor"

    gamma_val: float | None = None
    if "gamma_l" in params:
        try:
            gamma_val = float(str(params["gamma_l"]).replace(",", "."))
        except ValueError:
            gamma_val = None
    if gamma_val is None and z0 and zl:
        r_out = _run_tool("rebotes", {"z0": z0, "rg": z0, "rl": zl})
        if r_out is None:
            return None
        g_str = next((v["value"].replace("\u202f", " ") for v in r_out.values if v["key"] == "Gamma_L"), None)
        if g_str is None:
            return None
        gamma_val = float(g_str.replace(",", ".").replace("−", "-"))
        params["gamma_l"] = str(gamma_val)
        step_src = "cálculo previo" if re.search(r"roe|vswr|onda estacionaria|retorno|return", low) else src
        steps.extend(_steps_from_tool("rebotes", r_out, source=step_src))
        qs.append(ExamQuantity("Gamma_L", "Γ_L", gamma_val, source=step_src))

    if gamma_val is None:
        return None

    abs_g = abs(gamma_val)
    if re.search(r"roe|vswr|onda estacionaria", low):
        if abs_g >= 1.0:
            roe_str = "∞"
            qs.append(ExamQuantity("ROE", "ROE (VSWR)", roe_str, source=src))
        else:
            roe = (1.0 + abs_g) / (1.0 - abs_g)
            params["roe"] = f"{roe:.6g}"
            qs.append(ExamQuantity("ROE", "ROE (VSWR)", roe, source=src))
            roe_str = f"{roe:.4g}"
        steps.append(ExamStep(
            title="Relación de onda estacionaria (ROE / VSWR)",
            formula="ROE = (1 + |Γ_L|) / (1 − |Γ_L|)",
            substitution=f"|Γ_L| = {abs_g:.4g}",
            result=f"ROE = {roe_str}",
            source=src,
        ))
    if re.search(r"p[eé]rdidas? de retorno|return loss", low) and abs_g > 0:
        rl_db = -20.0 * math.log10(abs_g)
        params["rl_db"] = f"{rl_db:.6g}"
        qs.append(ExamQuantity("RL_dB", "Pérdidas de retorno", rl_db, "dB", source=src))
        steps.append(ExamStep(
            title="Pérdidas de retorno",
            formula="RL = −20·log10(|Γ_L|)",
            substitution=f"|Γ_L| = {abs_g:.4g}",
            result=f"RL = {rl_db:.4g} dB",
            source=src,
        ))

    summary = "; ".join(f"{q.label} = {q.formatted()}" for q in qs)
    return ExamPartResult(
        label=label, asks=asks, solved=True, domain="circuits",
        summary=summary, values=tuple(qs), steps=tuple(steps), inherited=inherited,
    )


def _solve_filter_chain(asks: str, params: dict[str, str], label: str, inherited: tuple[str, ...]) -> ExamPartResult | None:
    """Cadena filtro RC/RL: (R, C/L) -> f_c (corte) y, si hay frecuencia f, ganancia en dB y fase."""
    low = asks.lower()
    if not re.search(r"filtro|frecuencia de corte|f_?c|atenuaci[oó]n|ganancia|fase|bode", low):
        return None
    r_val = params.get("r") or params.get("r1")
    c_val = params.get("c")
    l_val = params.get("l")
    if not r_val or not (bool(c_val) ^ bool(l_val)):
        return None
    tipo = ("pa-" if re.search(r"paso\s*-?\s*alto", low) else "pb-") + ("rc" if c_val else "rl")
    vals: dict[str, str] = {"tipo": tipo, "r": r_val}
    if c_val:
        vals["c"] = c_val
    else:
        vals["l"] = l_val
    if "f" in params:
        vals["f"] = params["f"]
    out = _run_tool("filtro-rc", vals)
    if out is None:
        return None
    src = f"apartado {label})" if label else "motor"
    qs = tuple(_quantities_from_tool(out, source=src))
    for q in qs:
        params[q.key.lower()] = str(q.value)
    steps = tuple(_steps_from_tool("filtro-rc", out, source=src))
    summary = "; ".join(f"{q.label} = {q.formatted()}" for q in qs[:4])
    return ExamPartResult(
        label=label, asks=asks, solved=True, domain="circuits",
        summary=summary, values=qs, steps=steps, inherited=inherited,
    )


def _rlc_step_interval(
    v0: float, i0: float, r_val: float, l_val: float, c_val: float, vs: float, dt: float,
) -> tuple[float, float, str]:
    """Evolución exacta de un RLC serie en un tramo Δt con continuidad v_C(t_k^+) y i_L(t_k^+)."""
    alpha = r_val / (2.0 * l_val)
    w0 = 1.0 / math.sqrt(l_val * c_val)
    dv0 = i0 / c_val
    u0 = v0 - vs
    if alpha < w0 * (1.0 - 1e-9):
        wd = math.sqrt(w0 ** 2 - alpha ** 2)
        b1 = u0
        b2 = (dv0 + alpha * u0) / wd
        e = math.exp(-alpha * dt)
        c_t, s_t = math.cos(wd * dt), math.sin(wd * dt)
        v_end = vs + e * (b1 * c_t + b2 * s_t)
        dv_end = e * ((-alpha * b1 + wd * b2) * c_t + (-alpha * b2 - wd * b1) * s_t)
        regime = "subamortiguado"
    elif alpha > w0 * (1.0 + 1e-9):
        disc = math.sqrt(alpha ** 2 - w0 ** 2)
        s1, s2 = -alpha + disc, -alpha - disc
        a1 = (dv0 - s2 * u0) / (s1 - s2)
        a2 = u0 - a1
        e1, e2 = math.exp(s1 * dt), math.exp(s2 * dt)
        v_end = vs + a1 * e1 + a2 * e2
        dv_end = a1 * s1 * e1 + a2 * s2 * e2
        regime = "sobreamortiguado"
    else:
        a1 = u0
        a2 = dv0 + alpha * u0
        e = math.exp(-alpha * dt)
        v_end = vs + e * (a1 + a2 * dt)
        dv_end = e * (a2 - alpha * (a1 + a2 * dt))
        regime = "críticamente amortiguado"
    return v_end, c_val * dv_end, regime


def _solve_multiswitch_transient_part(
    asks: str, full_text: str, work_si: dict[str, float], label: str, inherited: tuple[str, ...],
) -> ExamPartResult | None:
    """Transitorio RC o RLC (2.º orden) a tramos con conmutación múltiple y cambio de R/V_s sin netlist."""
    if not re.search(r"v\s*\(\s*\d|i\s*\(\s*\d|conmuta|interruptor", full_text, re.I):
        return None
    if "R" not in work_si or "C" not in work_si:
        return None
    r_val, c_val = work_si["R"], work_si["C"]
    l_val = work_si.get("L")
    if r_val <= 0 or c_val <= 0 or (l_val is not None and l_val <= 0):
        return None

    s = full_text.replace(",", ".")
    v0 = 0.0
    if m0 := re.search(r"v_?c?\s*\(\s*0\s*\)\s*=\s*([-+]?\d+(?:\.\d+)?)\s*V?", s, re.I):
        v0 = float(m0[1])
    i0 = 0.0
    if mi0 := re.search(r"i_?l?\s*\(\s*0\s*\)\s*=\s*([-+]?\d+(?:\.\d+)?)\s*([mµu]?)A\b", s, re.I):
        i0 = float(mi0[1]) * _UNIT_MULT.get(mi0[2], 1.0)
    vs0 = work_si.get("V")
    if ms0 := re.search(r"V_?s(?:0|1)?\s*=\s*([-+]?\d+(?:\.\d+)?)\s*V\b", s, re.I):
        vs0 = float(ms0[1])
    if vs0 is None:
        return None

    # Detectar eventos de conmutación: (t_k, V_s_k, R_k) — admite cambio de fuente V_s y/o cambio de resistencia R
    t_scale = {"s": 1.0, "ms": 1e-3, "us": 1e-6, "µs": 1e-6}
    events: list[tuple[float, float, float]] = [(0.0, vs0, r_val)]
    for em in re.finditer(
        r"(?:en\s+t\s*=\s*|a\s+los\s+)(\d+(?:\.\d+)?)\s*(ms|us|µs|s)\b([^.;]{0,90})",
        s,
        re.I,
    ):
        tk = float(em[1]) * t_scale[em[2].lower()]
        clause = em[3]
        vk = events[-1][1]
        rk = events[-1][2]
        changed = False
        if vm := re.search(r"(?:V_?s\d?\s*=\s*|cambia\s+a\s+|conmuta\s+a\s+)([-+]?\d+(?:\.\d+)?)\s*V\b", clause, re.I):
            vk = float(vm[1])
            changed = True
        if rm := re.search(r"R_?\d?\s*=\s*(\d+(?:\.\d+)?)\s*([kM]?)[Ωω]", clause, re.I):
            rk = float(rm[1]) * _UNIT_MULT.get(rm[2], 1.0)
            changed = True
        if tk > 0 and changed:
            events.append((tk, vk, rk))
    events.sort(key=lambda item: item[0])

    # Instantes pedidos en asks: v(0.1 s), v_C(2 ms), i(0.2 s), i_L(2 ms)
    eval_reqs: list[tuple[str, float]] = []
    for qm in re.finditer(r"\b([vi])(?:_?[cl])?\s*\(\s*(\d+(?:\.\d+)?)\s*(ms|us|µs|s)?\s*\)", asks.replace(",", "."), re.I):
        tk = float(qm[2]) * t_scale[(qm[3] or "s").lower()]
        if tk > 0:
            eval_reqs.append((qm[1].lower(), tk))
    if not eval_reqs:
        return None

    def _eval_at(t_target: float) -> tuple[float, float, list[ExamStep]]:
        v_cur, i_cur = v0, i0
        local_steps: list[ExamStep] = []
        for idx, (t_start, v_inf, r_cur) in enumerate(events):
            t_next = events[idx + 1][0] if idx + 1 < len(events) else float("inf")
            if t_target <= t_start:
                break
            dt = min(t_target, t_next) - t_start
            if l_val is not None:
                v_end, i_end, regime = _rlc_step_interval(v_cur, i_cur, r_cur, l_val, c_val, v_inf, dt)
                local_steps.append(ExamStep(
                    title=f"Tramo RLC {idx + 1} ({regime}): t ∈ [{t_start:g}, {min(t_target, t_next):g}] s (V_s={v_inf:g} V, R={r_cur:g} Ω)",
                    formula="L·C·v'' + R·C·v' + v = V_s (continuidad v_C, i_L)",
                    substitution=f"v(t_k)={v_cur:.4g} V, i(t_k)={i_cur:.4g} A, Δt={dt:.4g} s",
                    result=f"v_C = {v_end:.5g} V, i_L = {i_end:.5g} A",
                    source="cálculo previo",
                ))
            else:
                tau = r_cur * c_val
                v_end = v_inf + (v_cur - v_inf) * math.exp(-dt / tau)
                i_end = (v_inf - v_end) / r_cur
                local_steps.append(ExamStep(
                    title=f"Tramo RC {idx + 1}: t ∈ [{t_start:g}, {min(t_target, t_next):g}] s (V_s={v_inf:g} V, R={r_cur:g} Ω)",
                    formula="v(t) = V_s + (v(t_k) − V_s)·exp(−Δt/τ)",
                    substitution=f"τ = {tau:.4g} s, v(t_k) = {v_cur:.4g} V, Δt = {dt:.4g} s",
                    result=f"v = {v_end:.5g} V",
                    source="cálculo previo",
                ))
            v_cur, i_cur = v_end, i_end
            if t_target <= t_next:
                return v_cur, i_cur, local_steps
        return v_cur, i_cur, local_steps

    src = f"apartado {label})" if label else "motor"
    all_steps: list[ExamStep] = []
    if l_val is None:
        all_steps.append(ExamStep(title="Constante de tiempo RC", formula="τ = R · C", substitution=f"R = {r_val:g} Ω, C = {c_val:g} F", result=f"τ = {r_val * c_val:.4g} s", source="cálculo previo"))
    qs: list[ExamQuantity] = []
    for kind, t_eval in eval_reqs:
        v_val, i_val, st_list = _eval_at(t_eval)
        all_steps.extend(st_list)
        if kind == "v":
            qs.append(ExamQuantity(f"v_{t_eval:g}", f"v({t_eval:g} s)", v_val, "V", source=src))
        else:
            qs.append(ExamQuantity(f"i_{t_eval:g}", f"i({t_eval:g} s)", i_val, "A", source=src))

    summary = "; ".join(f"{q.label} = {q.formatted()}" for q in qs)
    return ExamPartResult(
        label=label, asks=asks, solved=True, domain="circuits",
        summary=summary, values=tuple(qs), steps=tuple(all_steps), inherited=inherited,
    )


def _solve_circuit_part(
    asks: str, full_text: str, params: dict[str, str], known_si: dict[str, float], accumulated_notes: list[str], label: str
) -> ExamPartResult:
    override = has_local_override(asks)
    local = _extract_named(asks)
    work_params = dict(params)
    work_params.update(local)
    work_si = _extract_circuit_known(asks, {} if override else known_si)
    if override:
        for k, v in _extract_circuit_known(full_text, {}).items():
            work_si.setdefault(k, v)
    inherited = tuple(accumulated_notes) if (accumulated_notes and not override) else ()
    src = f"apartado {label})" if label else "motor"

    if (mna_sw := solve_switched_netlist_transient(asks, full_text, label, inherited)) is not None:
        return mna_sw
    if (sw_res := _solve_multiswitch_transient_part(asks, full_text, work_si, label, inherited)) is not None:
        return sw_res

    # 1) Si el apartado pide varias magnitudes encadenadas (p.ej. R, P, t -> I, V, E_Wh; o Z0, ZL, P_inc -> Γ, ROE, P_ref, P_trans),
    #    resolverlas todas de una vez con el motor deductivo encadenado
    targets = _detect_circuit_targets(asks)
    if len(targets) >= 2 and any(t in ("E_J", "E_Wh", "P_ref", "P_trans", "I", "V", "I_L", "P_L", "H_dB") for t in targets):
        ded = deduce(work_si, targets, _CIRCUIT_LAWS, part_source=src)
        if not ded.missing and ded.steps:
            if not override:
                for q in ded.quantities:
                    if isinstance(q.value, (int, float)):
                        known_si[q.key] = float(q.value)
            for q in ded.quantities:
                if q.key in ded.reached:
                    accumulated_notes.append(f"{q.label} = {q.formatted()}")
            summary = "; ".join(f"{q.label} = {q.formatted()}" for q in ded.quantities if q.key in ded.reached)
            return ExamPartResult(
                label=label, asks=asks, solved=True, domain="circuits",
                summary=summary, values=ded.quantities, steps=ded.steps, inherited=inherited,
            )

    # 2) Cadenas multi-paso con calculadoras reales de circuit_tools
    for solver in (_solve_thevenin_chain, _solve_rf_chain, _solve_filter_chain):
        res = solver(asks, work_params, label, inherited)
        if res is not None:
            if not override:
                params.update(work_params)
                known_si.update(work_si)
            for q in res.values:
                accumulated_notes.append(f"{q.label} = {q.formatted()}")
                if isinstance(q.value, (int, float)):
                    known_si[q.key] = float(q.value)
            return res

    # 3) Respaldo deductivo multi-salto para cadenas de 2-5 pasos con pocos datos
    if targets:
        unknown_targets = [t for t in targets if t not in work_si] or targets
        ded = deduce(work_si, unknown_targets, _CIRCUIT_LAWS, part_source=src)
        if not ded.missing and ded.steps:
            if not override:
                for q in ded.quantities:
                    if isinstance(q.value, (int, float)):
                        known_si[q.key] = float(q.value)
            for q in ded.quantities:
                if q.key in ded.reached:
                    accumulated_notes.append(f"{q.label} = {q.formatted()}")
            summary = "; ".join(f"{q.label} = {q.formatted()}" for q in ded.quantities if q.key in ded.reached)
            return ExamPartResult(
                label=label, asks=asks, solved=True, domain="circuits",
                summary=summary, values=ded.quantities, steps=ded.steps, inherited=inherited,
            )

    # 4) Respaldo general: statement_tools.read sobre el enunciado
    candidates = [full_text]
    if accumulated_notes and not override:
        candidates.append(f"{full_text} Datos previos: {'; '.join(accumulated_notes)}.")
    for cand in candidates:
        got = ST.read(cand)
        if got is None:
            continue
        recipe, values = got
        out = CT.run(recipe.tool, values)
        if out.error:
            continue
        qs = tuple(_quantities_from_tool(out, source=src))
        steps = tuple(_steps_from_tool(recipe.tool, out, source=src))
        if not override:
            params.update(local)
            for q in qs:
                params[q.key.lower()] = str(q.value)
        for q in qs[:4]:
            accumulated_notes.append(f"{q.label} = {q.formatted()}")
        summary = "; ".join(f"{q.label} = {q.formatted()}" for q in qs[:4])
        return ExamPartResult(
            label=label, asks=asks, solved=True, domain="circuits",
            summary=summary, values=qs, steps=steps, inherited=inherited,
        )

    return ExamPartResult(
        label=label, asks=asks, solved=False, domain="circuits",
        inherited=inherited, error="No se pudo resolver este apartado en el motor de Circuitos.",
    )


_SPICE_LINE_RE = re.compile(
    r"^\s*([RVLICDMQEXGFHUSTZ]\w*)\s+([A-Za-z0-9_]+)\s+([A-Za-z0-9_]+)(?:\s+([A-Za-z0-9_]+))?(?:\s+([A-Za-z0-9_]+))?\s+([^\s;#]+)\s*$",
    re.I,
)


def parse_spice_line(line: str) -> tuple[str, tuple[str, ...], str] | None:
    """Analiza una línea SPICE de 2, 3 o 4 terminales -> (ref, nodos, valor/modelo) o None."""
    toks = line.strip().split()
    if len(toks) < 4:
        return None
    ref = toks[0]
    if not re.fullmatch(r"[RVLICDMQEXGFHUSTZ]\w*", ref, re.I):
        return None
    lead = ref[0].upper()
    if lead in ("Q", "M", "U") and len(toks) >= 5:
        return ref.upper(), (toks[1], toks[2], toks[3]), " ".join(toks[4:])
    if lead in ("E", "F", "G", "H", "T") and len(toks) >= 6:
        return ref.upper(), (toks[1], toks[2], toks[3], toks[4]), " ".join(toks[5:])
    return ref.upper(), (toks[1], toks[2]), " ".join(toks[3:])


def _extract_netlist(text: str) -> str:
    """Extrae una netlist SPICE (bloque NETLIST: o >= 2 líneas válidas de componentes con nodos)."""
    lines: list[str] = []
    # Admitir netlists en bloque multilínea o separadas por ';' tras 'NETLIST:'
    if m := re.search(r"(?is)\bNETLIST\s*:\s*(.+?)(?:\n\s*\n|$)", text):
        block = m[1].replace(";", "\n")
        for raw in block.splitlines():
            s = raw.strip()
            if _SPICE_LINE_RE.match(s):
                lines.append(s)
    if len(lines) < 2:
        lines = []
        for raw in text.replace(";", "\n").splitlines():
            s = raw.strip()
            if _SPICE_LINE_RE.match(s):
                lines.append(s)
    return "\n".join(lines) if len(lines) >= 2 else ""


def _pick_netlist_ask(asks: str) -> str:
    low = asks.lower()
    if re.search(r"th[eé]venin", low):
        return "Thevenin"
    if re.search(r"\bnorton\b", low):
        return "Norton"
    if re.search(r"frecuencia\s+de\s+corte|\bfc\b", low):
        return "fc"
    if re.search(r"\bbode\b", low):
        return "Bode"
    if re.search(r"funci[oó]n\s+de\s+transferencia|\bh\s*\(", low):
        return "H"
    if re.search(r"impedancia|\bz_", low):
        return "Z"
    if re.search(r"\bpotencias?\b|\bdisipa", low):
        return "P"
    if re.search(r"\bcorrientes?\b|\bintensidad(?:es)?\b|\bcorrents?\b", low):
        return "I"
    return "V"


def _netlist_nodes_and_branches(netlist: str) -> tuple[list[str], list[str]]:
    nodes: list[str] = []
    branches: list[str] = []
    for raw in netlist.splitlines():
        m = _SPICE_LINE_RE.match(raw.strip())
        if not m:
            continue
        comp, n1, n2 = m[1], m[2], m[3]
        if comp not in branches:
            branches.append(comp)
        for nd in (n1, n2):
            if nd not in ("0", "gnd", "GND") and nd not in nodes:
                nodes.append(nd)
    return nodes, branches


def _solve_netlist_part(netlist: str, asks: str, label: str, inherited: tuple[str, ...]) -> ExamPartResult | None:
    """Resuelve una netlist general (procedente de figura o enunciado) con el solver MNA exacto ``circuit_desk``."""
    if not netlist:
        return None
    from academic_core.application import circuit_desk as CD

    nodes, branches = _netlist_nodes_and_branches(netlist)
    kind = _pick_netlist_ask(asks)
    queries: list[str] = []
    # Si el enunciado pide explícitamente V(2), I(R1), P(R2), Thevenin(2,0)...
    if m_exp := re.search(r"\b(V|I|P|Thevenin|Norton|Z|H)\s*\(\s*([^)]+)\s*\)", asks, re.I):
        queries.append(f"{m_exp[1]}({m_exp[2].strip()})")
    elif kind == "V":
        queries = [f"V({n})" for n in nodes[:6]]
    elif kind == "I":
        queries = [f"I({b})" for b in branches[:6]]
    elif kind == "P":
        queries = [f"P({b})" for b in branches[:6]]
    elif kind in ("Thevenin", "Norton") and nodes:
        queries = [f"{kind}({nodes[-1]},0)"]
    else:
        queries = [kind]

    src = f"apartado {label})" if label else "MNA (circuit_desk)"
    vals: list[ExamQuantity] = []
    steps: list[ExamStep] = []
    parts_txt: list[str] = []
    for qstr in queries:
        ans = CD.answer(netlist, qstr)
        if ans.error:
            continue
        val_obj: float | str = ans.value if isinstance(ans.value, (int, float)) else str(ans.text)
        vals.append(ExamQuantity(key=qstr, label=qstr, value=val_obj, unit=str(ans.unit or ""), source=src))
        parts_txt.append(f"{qstr} = {ans.text}")
        if not steps and ans.steps:
            for i, st in enumerate(ans.steps[:6]):
                steps.append(ExamStep(
                    title=str(getattr(st, "title", None) or getattr(st, "head", None) or f"Paso {i+1}"),
                    result=str(getattr(st, "body", None) or str(st)),
                    source=src,
                ))
        else:
            steps.append(ExamStep(title=f"Análisis exacto {qstr}", result=str(ans.text), source=src))

    if not vals:
        return None
    return ExamPartResult(
        label=label, asks=asks, solved=True, domain="circuits",
        summary="; ".join(parts_txt), values=tuple(vals), steps=tuple(steps), inherited=inherited,
    )


def solve_exam_circuits(text: str) -> ExamSolution:
    """Resuelve un ejercicio completo de Circuitos (uno o varios apartados encadenados) con traza paso a paso."""
    netlist = _extract_netlist(text)
    stem, found_parts = split_exam_parts(text)
    params = _extract_named(stem or text)
    known_si = _extract_circuit_known(stem or text, {})
    accumulated_notes: list[str] = []
    results: list[ExamPartResult] = []
    for p in found_parts:
        res = _solve_circuit_part(p.asks, p.text, params, known_si, accumulated_notes, p.label)
        if not res.solved and netlist:
            nres = _solve_netlist_part(netlist, p.asks, p.label, res.inherited)
            if nres is not None:
                res = nres
        results.append(res)
    return ExamSolution("circuits", tuple(results))


__all__ = ["solve_exam_circuits"]
