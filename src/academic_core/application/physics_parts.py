# SPDX-License-Identifier: MIT
"""Encadenado completo de apartados a) -> b) -> c) en enunciados pegados de Física.

Cada apartado resuelto aporta sus resultados verificados (magnitud, valor y unidad) a los apartados siguientes cuando
estos no se pueden resolver por sí solos o les faltan datos.
"""

from __future__ import annotations

from dataclasses import dataclass

from academic_core.application import physics_desk as P
from academic_core.application import physics_detect as D
from academic_core.application.deductive_chain import Law, deduce
from academic_core.application.exam_laws_advanced import PHYSICS_LAWS_ADVANCED
from academic_core.application.exam_laws_extended import PHYSICS_LAWS_EXTENDED
from academic_core.application.exam_laws_rf_photonics import RF_PHOTONICS_LAWS
from academic_core.application.exam_laws_thermo_quantum_astro import THERMO_QUANTUM_ASTRO_LAWS
from academic_core.application.exam_laws_wave2 import PHYSICS_LAWS_WAVE2
from academic_core.application.exam_solver import (
    ExamPartResult,
    ExamQuantity,
    ExamSolution,
    ExamStep,
    has_local_override,
    split_exam_parts,
)
from academic_core.application.statement_parts import Part, parts
from academic_core.errors import UnsupportedError, ValidationError

import math
import re

# Base de leyes físicas para deducción multi-salto (3, 4, 5+ pasos previos con pocos datos)
_PHYSICS_LAWS: tuple[Law, ...] = (
    Law("caida_v_t", "Velocidad final en caída libre", ("g", "t", "is_free_fall"), "v", "v", "m/s", "v = g·t",
        lambda s: s["g"] * s["t"] if s["t"] >= 0 else None),
    Law("caida_h_t", "Altura en caída libre", ("g", "t", "is_free_fall"), "h", "h", "m", "h = ½·g·t²",
        lambda s: 0.5 * s["g"] * s["t"] ** 2 if s["t"] >= 0 else None),
    Law("caida_v_h", "Velocidad desde altura de caída", ("g", "h", "is_free_fall"), "v", "v", "m/s", "v = √(2·g·h)",
        lambda s: math.sqrt(2.0 * s["g"] * s["h"]) if s["g"] > 0 and s["h"] >= 0 else None),
    Law("caida_t_h", "Tiempo de caída desde altura h", ("g", "h", "is_free_fall"), "t", "t", "s", "t = √(2·h/g)",
        lambda s: math.sqrt(2.0 * s["h"] / s["g"]) if s["g"] > 0 and s["h"] >= 0 else None),
    Law("ep_mgh", "Energía potencial gravitatoria", ("m", "g", "h"), "E_p", "E_p", "J", "E_p = m·g·h",
        lambda s: s["m"] * s["g"] * s["h"]),
    Law("ek_mv2", "Energía cinética", ("m", "v"), "E_k", "E_k", "J", "E_k = ½·m·v²",
        lambda s: 0.5 * s["m"] * s["v"] ** 2),
    Law("v_from_ek", "Velocidad a partir de energía cinética", ("E_k", "m"), "v", "v", "m/s", "v = √(2·E_k/m)",
        lambda s: math.sqrt(2.0 * s["E_k"] / s["m"]) if s["m"] > 0 and s["E_k"] >= 0 else None),
    Law("p_lin", "Cantidad de movimiento (momento lineal)", ("m", "v"), "p_lin", "p", "kg·m/s", "p = m·v",
        lambda s: s["m"] * s["v"]),
    Law("F_ma", "Segunda ley de Newton", ("m", "a"), "F", "F", "N", "F = m·a",
        lambda s: s["m"] * s["a"]),
    Law("W_Fd", "Trabajo mecánico", ("F", "d"), "W", "W", "J", "W = F·d",
        lambda s: s["F"] * s["d"]),
    Law("P_util_Ep", "Potencia mecánica útil", ("E_p", "t"), "P_util", "P_útil", "W", "P_útil = E_p / t",
        lambda s: s["E_p"] / s["t"] if s["t"] > 0 else None),
    Law("P_util_Ek", "Potencia media desarrollada", ("E_k", "t"), "P_util", "P_media", "W", "P = E_k / t",
        lambda s: s["E_k"] / s["t"] if s["t"] > 0 else None),
    Law("P_util_W", "Potencia a partir de trabajo", ("W", "t"), "P_util", "P_útil", "W", "P = W / t",
        lambda s: s["W"] / s["t"] if s["t"] > 0 else None),
    Law("P_elec_eta", "Potencia eléctrica absorbida (con rendimiento)", ("P_util", "eta"), "P_elec", "P_eléc", "W", "P_eléc = P_útil / η",
        lambda s: s["P_util"] / s["eta"] if 0 < s["eta"] <= 1.0 else None),
    Law("P_util_from_elec", "Potencia útil desde potencia eléctrica", ("P_elec", "eta"), "P_util", "P_útil", "W", "P_útil = P_eléc · η",
        lambda s: s["P_elec"] * s["eta"] if 0 < s["eta"] <= 1.0 else None),
    Law("I_from_PV", "Corriente eléctrica consumida", ("P_elec", "V"), "I", "I", "A", "I = P_eléc / V",
        lambda s: s["P_elec"] / s["V"] if s["V"] > 0 else None),
    Law("I_from_PutilV", "Corriente eléctrica (sin pérdidas)", ("P_util", "V"), "I", "I", "A", "I = P / V",
        lambda s: s["P_util"] / s["V"] if s["V"] > 0 and "eta" not in s else None),
    Law("R_from_VI", "Resistencia equivalente (ley de Ohm)", ("V", "I"), "R", "R", "Ω", "R = V / I",
        lambda s: s["V"] / s["I"] if s["I"] > 0 else None),
    Law("E_elec_Pt", "Energía eléctrica consumida", ("P_elec", "t"), "E_elec", "E_eléc", "J", "E_eléc = P_eléc · t",
        lambda s: s["P_elec"] * s["t"] if s["t"] >= 0 else None),
    Law("E_elec_Wh", "Energía eléctrica en Wh", ("E_elec",), "E_Wh", "E (Wh)", "Wh", "E_Wh = E_eléc / 3600",
        lambda s: s["E_elec"] / 3600.0),
    # Electromagnetismo y Fotónica (EAFO / Física II)
    Law("v_luz_medio", "Velocidad de fase en el medio dieléctrico", ("n",), "v_luz", "v", "m/s", "v = c / n",
        lambda s: 299_792_458.0 / s["n"] if s["n"] >= 1.0 else None),
    Law("lambda_medio", "Longitud de onda en el medio", ("v_luz", "f_hz"), "lambda_m", "λ", "m", "λ = v / f",
        lambda s: s["v_luz"] / s["f_hz"] if s["f_hz"] > 0 else None),
    Law("lambda_vacio", "Longitud de onda en el vacío", ("f_hz",), "lambda_0", "λ_0", "m", "λ_0 = c / f",
        lambda s: 299_792_458.0 / s["f_hz"] if s["f_hz"] > 0 else None),
    Law("k_onda", "Constante de fase / número de onda k", ("lambda_m",), "k_rad_m", "k", "rad/m", "k = 2π / λ",
        lambda s: 2.0 * math.pi / s["lambda_m"] if s["lambda_m"] > 0 else None),
    Law("eta_medio", "Impedancia intrínseca del medio", ("n",), "eta_medio", "η", "Ω", "η = η_0 / n",
        lambda s: 376.730313668 / s["n"] if s["n"] >= 1.0 else None),
    Law("brewster", "Ángulo de Brewster", ("n1", "n2"), "theta_B", "θ_B", "°", "θ_B = arctan(n_2 / n_1)",
        lambda s: math.degrees(math.atan(s["n2"] / s["n1"])) if s["n1"] > 0 and s["n2"] > 0 else None),
    Law("critico", "Ángulo crítico de reflexión total", ("n1", "n2"), "theta_c", "θ_c", "°", "θ_c = arcsin(n_2 / n_1)",
        lambda s: math.degrees(math.asin(s["n2"] / s["n1"])) if s["n1"] > s["n2"] > 0 else None),
    Law("S_onda", "Densidad de potencia media (Poynting)", ("E0", "eta_medio"), "S_media", "⟨S⟩", "W/m²", "⟨S⟩ = E_0² / (2·η)",
        lambda s: (s["E0"] ** 2) / (2.0 * s["eta_medio"]) if s["eta_medio"] > 0 else None),
    Law("E0_from_S", "Amplitud de campo eléctrico desde ⟨S⟩", ("S_media", "eta_medio"), "E0", "E_0", "V/m", "E_0 = √(2·η·⟨S⟩)",
        lambda s: math.sqrt(2.0 * s["eta_medio"] * s["S_media"]) if s["eta_medio"] > 0 and s["S_media"] >= 0 else None),
    Law("H0_from_E0", "Amplitud de campo magnético H_0", ("E0", "eta_medio"), "H0", "H_0", "A/m", "H_0 = E_0 / η",
        lambda s: s["E0"] / s["eta_medio"] if s["eta_medio"] > 0 else None),
    Law("E_foton", "Energía del fotón", ("f_hz",), "E_foton_eV", "E_fotón", "eV", "E = h·f / q_e",
        lambda s: (6.62607015e-34 * s["f_hz"]) / 1.602176634e-19 if s["f_hz"] > 0 else None),
) + PHYSICS_LAWS_EXTENDED + PHYSICS_LAWS_WAVE2 + PHYSICS_LAWS_ADVANCED + RF_PHOTONICS_LAWS + THERMO_QUANTUM_ASTRO_LAWS[:14]

_PHYS_NUM = r"(\d+(?:[.,]\d+)?)"


def _extract_physics_known(text: str, existing: dict[str, float]) -> dict[str, float]:
    out = dict(existing)
    out.setdefault("g", 9.8)
    s = text.replace(",", ".")
    if re.search(r"deja\s+caer|ca[ií]da\s+libre|se\s+suelta|cae\s+desde", s, re.I):
        out["is_free_fall"] = 1.0
    if m := re.search(rf"{_PHYS_NUM}\s*kg\b", s, re.I):
        out["m"] = float(m[1])
    elif m := re.search(rf"{_PHYS_NUM}\s*g\b(?!\s*/)", s):
        out["m"] = float(m[1]) * 1e-3
    if m := re.search(rf"(?:altura\s+(?:de\s+)?|desde\s+|eleva[^.\d]{{0,30}}|sube[^.\d]{{0,30}}|h\s*=\s*){_PHYS_NUM}\s*(km|cm|m)\b", s, re.I):
        sc = {"km": 1e3, "m": 1.0, "cm": 1e-2}[m[2].lower()]
        out["h"] = float(m[1]) * sc
    if m := re.search(rf"{_PHYS_NUM}\s*(min(?:utos?)?|h(?:oras?)?|s(?:egundos?)?)\b", s, re.I):
        u = m[2].lower()
        sc = 60.0 if u.startswith("min") else 3600.0 if u.startswith("h") else 1.0
        out["t"] = float(m[1]) * sc
    if m := re.search(rf"{_PHYS_NUM}\s*m/s[²2]\b", s, re.I):
        out["a"] = float(m[1])
    elif m := re.search(rf"{_PHYS_NUM}\s*m/s\b", s, re.I):
        out["v"] = float(m[1])
    if m := re.search(rf"{_PHYS_NUM}\s*(k?V)\b", s):
        out["V"] = float(m[1]) * (1e3 if m[2].startswith("k") else 1.0)
    if m := re.search(rf"{_PHYS_NUM}\s*(k?W)\b", s):
        val = float(m[1]) * (1e3 if m[2].startswith("k") else 1.0)
        if re.search(r"el[eé]ctric|absorbid|consum", s, re.I):
            out["P_elec"] = val
        else:
            out["P_util"] = val
    if m := re.search(rf"(?:rendimiento|eficiencia|η)\s*(?:es\s+del|de|=)?\s*{_PHYS_NUM}\s*(%?)", s, re.I):
        val = float(m[1])
        out["eta"] = val / 100.0 if (m[2] == "%" or val > 1.0) else val
    # Parámetros EM / Óptica (EAFO)
    if m := re.search(rf"{_PHYS_NUM}\s*([kMGT])Hz\b", s, re.I):
        sc = {"k": 1e3, "m": 1e6, "g": 1e9, "t": 1e12}[m[2].lower()]
        out["f_hz"] = float(m[1]) * sc
    elif m := re.search(rf"{_PHYS_NUM}\s*Hz\b", s, re.I):
        out["f_hz"] = float(m[1])
    if m := re.search(rf"\bn_?1\s*=\s*{_PHYS_NUM}", s, re.I):
        out["n1"] = float(m[1])
    if m := re.search(rf"\bn_?2\s*=\s*{_PHYS_NUM}", s, re.I):
        out["n2"] = float(m[1])
    if m := re.search(rf"(?:[ií]ndice\s+de\s+refracci[oó]n[^.\d]{{0,20}}|\bn\s*=\s*){_PHYS_NUM}", s, re.I):
        out["n"] = float(m[1])
        out.setdefault("n1", float(m[1]))
    if m := re.search(rf"{_PHYS_NUM}\s*(m)?W/m[²2]\b", s, re.I):
        out["S_media"] = float(m[1]) * (1e-3 if m[2] else 1.0)
    if m := re.search(rf"{_PHYS_NUM}\s*V/m\b", s, re.I):
        out["E0"] = float(m[1])
    # Óptica geométrica, guías de onda, fibra óptica y relatividad (enunciados de texto libre)
    _len_u = {"km": 1e3, "m": 1.0, "cm": 1e-2, "mm": 1e-3, "µm": 1e-6, "μm": 1e-6, "um": 1e-6, "nm": 1e-9}
    if m := re.search(rf"(?:distancia\s+focal|focal|f_?lens|\bf\b)\s*(?:de|=)?\s*{_PHYS_NUM}\s*(km|cm|mm|µm|μm|um|nm|m)\b", s, re.I):
        out["f_lens"] = float(m[1]) * _len_u[m[2].lower()]
    if m := re.search(rf"(?:objeto\s+a|s_?obj|\bs\b)\s*(?:de|=)?\s*{_PHYS_NUM}\s*(km|cm|mm|µm|μm|um|nm|m)\b", s, re.I):
        out["s_obj"] = float(m[1]) * _len_u[m[2].lower()]
    if m := re.search(rf"(?:gu[ií]a[^.\d]{{0,35}}a\s*=\s*|a_?wg\s*=\s*){_PHYS_NUM}\s*(cm|mm|m)\b", s, re.I):
        out["a_wg"] = float(m[1]) * _len_u[m[2].lower()]
        out.setdefault("eps_r", 1.0)
    if m := re.search(rf"(?:ε_?r|eps_?r)\s*=\s*{_PHYS_NUM}", s, re.I):
        out["eps_r"] = float(m[1])
    if m := re.search(rf"(?:n[uú]cleo[^.\d]{{0,15}}n_?1\s*=\s*|n_?1\s*=\s*){_PHYS_NUM}", s, re.I):
        out["n1_core"] = float(m[1])
        out["n_idx"] = float(m[1])
    if m := re.search(rf"(?:revestimiento[^.\d]{{0,15}}n_?2\s*=\s*|n_?2\s*=\s*){_PHYS_NUM}", s, re.I):
        out["n2_clad"] = float(m[1])
        out["n2_idx"] = float(m[1])
    if m := re.search(rf"(?:radio[^.\d]{{0,15}}a\s*=\s*|a_?core\s*=\s*){_PHYS_NUM}\s*(cm|mm|µm|μm|um|nm|m)\b", s, re.I):
        out["a_core"] = float(m[1]) * _len_u[m[2].lower()]
    if m := re.search(rf"(?:λ|lambda)\s*=\s*{_PHYS_NUM}\s*(cm|mm|µm|μm|um|nm|m)\b", s, re.I):
        out["lambda_m"] = float(m[1]) * _len_u[m[2].lower()]
    if m := re.search(rf"\bv\s*=\s*{_PHYS_NUM}\s*c\b", s, re.I):
        out["v"] = float(m[1]) * 299_792_458.0
    if m := re.search(rf"(?:tiempo\s+propio|Δt_?0|dt_?0)\s*(?:de|=)?\s*{_PHYS_NUM}\s*s\b", s, re.I):
        out["dt0"] = float(m[1])
    if m := re.search(rf"(?:L_?0|longitud\s+propia)\s*(?:de|=)?\s*{_PHYS_NUM}\s*(km|cm|mm|m)\b", s, re.I):
        out["L0"] = float(m[1]) * _len_u[m[2].lower()]
    # Snell, Doppler, Gas ideal, Carnot, Condensador, Solenoide, Fotoeléctrico, Radiactivo, Fluidos, Piel, Wien, Péndulo
    if m := re.search(rf"(?:[aá]ngulo\s+de\s+incidencia|θ_?1|theta_?1)\s*(?:de|=)?\s*{_PHYS_NUM}\s*°?", s, re.I):
        out["theta1_deg"] = float(m[1])
    if m := re.search(rf"(\d+(?:\.\d+)?)\s*mol(?:es)?\b", s, re.I):
        out["n_mol"] = float(m[1])
    if m := re.search(rf"(?:T_?c|T_?hot|foco\s+caliente)\s*(?:de|=)?\s*{_PHYS_NUM}\s*K\b", s, re.I):
        out["T_hot"] = float(m[1])
    if m := re.search(rf"(?:T_?f|T_?cold|foco\s+fr[ií]o)\s*(?:de|=)?\s*{_PHYS_NUM}\s*K\b", s, re.I):
        out["T_cold"] = float(m[1])
    if "T_K" not in out and (m := re.search(rf"\bT\s*=\s*{_PHYS_NUM}\s*K\b", s)):
        out["T_K"] = float(m[1])
    if m := re.search(rf"\bV\s*=\s*{_PHYS_NUM}\s*m[³3]\b", s, re.I):
        out["V_m3"] = float(m[1])
    if m := re.search(rf"(?:[aá]rea|A)\s*(?:de|=)?\s*{_PHYS_NUM}\s*m[²2]\b", s, re.I):
        out["A_m2"] = float(m[1])
    if m := re.search(rf"(?:separaci[oó]n|distancia\s+entre\s+placas|d)\s*(?:de|=)?\s*{_PHYS_NUM}\s*(cm|mm|m)\b", s, re.I):
        out["d_m"] = float(m[1]) * _len_u[m[2].lower()]
    if m := re.search(rf"(?:funci[oó]n\s+de\s+trabajo|φ|phi)\s*(?:de|=)?\s*{_PHYS_NUM}\s*eV\b", s, re.I):
        out["phi_eV"] = float(m[1])
    if "f_hz" in out:
        out.setdefault("f", out["f_hz"])
    if m := re.search(rf"(?:semivida|t_?(?:1/2|half))\s*(?:de|=)?\s*{_PHYS_NUM}\s*s\b", s, re.I):
        out["t_half"] = float(m[1])
    if m := re.search(rf"(?:tras|despu[eé]s\s+de|al\s+cabo\s+de)\s+{_PHYS_NUM}\s*s\b", s, re.I):
        out["t"] = float(m[1])
    if m := re.search(rf"\bN_?0\s*=\s*{_PHYS_NUM}", s):
        out["N0"] = float(m[1])
    if m := re.search(rf"(?:p[eé]ndulo[^.\d]{{0,25}}L\s*=\s*|longitud\s+del\s+p[eé]ndulo\s*(?:de|=)?\s*){_PHYS_NUM}\s*(cm|mm|m)\b", s, re.I):
        out["L_pend"] = float(m[1]) * _len_u[m[2].lower()]
    if m := re.search(rf"(?:conductividad|σ|sigma)\s*(?:de|=)?\s*(\d+(?:\.\d+)?(?:e[+-]?\d+)?)\s*S/m\b", s, re.I):
        out["sigma_cond"] = float(m[1])
    if m := re.search(rf"(?:emisividad|ε)\s*(?:de|=)?\s*{_PHYS_NUM}", s, re.I):
        out["eps_rad"] = float(m[1])
    if m := re.search(rf"(?:densidad|ρ)\s*(?:de|=)?\s*{_PHYS_NUM}\s*kg/m[³3]\b", s, re.I):
        out["rho_f"] = float(m[1])
    if m := re.search(rf"(?:volumen\s+sumergido|V_?sum)\s*(?:de|=)?\s*{_PHYS_NUM}\s*m[³3]\b", s, re.I):
        out["V_sub"] = float(m[1])
    # Avanzadas: tiro parabólico 2D, rozamiento, choques 1D, dinámica rotacional
    if m := re.search(rf"(?:v_?0|velocidad\s+inicial)\s*(?:de|=)?\s*{_PHYS_NUM}\s*m/s\b", s, re.I):
        out["v0"] = float(m[1])
    if m := re.search(rf"(?:[aá]ngulo|inclinaci[oó]n|θ|theta)\s*(?:de|=)?\s*{_PHYS_NUM}\s*°", s, re.I):
        ang = float(m[1])
        if re.search(r"plano\s+inclinado|rampa", s, re.I):
            out["theta_plano_deg"] = ang
        else:
            out["theta_deg"] = ang
    if m := re.search(rf"(?:coeficiente\s+de\s+rozamiento|μ|mu)\s*(?:de|=)?\s*{_PHYS_NUM}", s, re.I):
        out["mu_fric"] = float(m[1])
    if m := re.search(rf"\bm_?1\s*=\s*{_PHYS_NUM}\s*kg\b", s, re.I):
        out["m1"] = float(m[1])
    if m := re.search(rf"\bm_?2\s*=\s*{_PHYS_NUM}\s*kg\b", s, re.I):
        out["m2"] = float(m[1])
    if m := re.search(rf"\bv_?1\s*=\s*([-+]?\d+(?:\.\d+)?)\s*m/s\b", s, re.I):
        out["v1_c"] = float(m[1])
    if m := re.search(rf"\bv_?2\s*=\s*([-+]?\d+(?:\.\d+)?)\s*m/s\b", s, re.I):
        out["v2_c"] = float(m[1])
    if m := re.search(rf"(?:disco|cilindro)[^.]{{0,50}}R\s*=\s*{_PHYS_NUM}\s*(cm|mm|m)\b", s, re.I):
        out["R_rot"] = float(m[1]) * _len_u[m[2].lower()]
    if m := re.search(rf"(?:par|torque|momento\s+de\s+fuerza|τ)\s*(?:de|=)?\s*{_PHYS_NUM}\s*N[·\*]?m\b", s, re.I):
        out["tau_nm"] = float(m[1])
    return out


def _detect_physics_targets(asks: str) -> list[str]:
    low = asks.lower()
    targets: list[str] = []
    checks = (
        ("E_p", r"energ[ií]a\s+potencial|trabajo\s+de\s+elevaci[oó]n"),
        ("E_k", r"energ[ií]a\s+cin[eé]tica(?!\s+rotacional)"),
        ("v", r"velocidad(?!\s+(?:de\s+fase|de\s+la\s+luz|de\s+propagaci[oó]n|angular))"),
        ("v_luz", r"velocidad\s+(?:de\s+fase|de\s+la\s+luz|de\s+propagaci[oó]n)"),
        ("t", r"cu[aá]nto\s+tarda|tiempo\s+(?:de\s+ca[ií]da|que\s+tarda)"),
        ("h", r"altura"),
        ("p_lin", r"momento\s+lineal|cantidad\s+de\s+movimiento"),
        ("P_util", r"potencia\s+(?:mec[aá]nica|[uú]til|media|desarrollada)"),
        ("P_elec", r"potencia\s+(?:el[eé]ctrica|absorbida|consumida)"),
        ("I", r"corriente|intensidad"),
        ("R", r"resistencia"),
        ("E_Wh", r"\bwh\b|vatios[- ]?hora"),
        ("E_elec", r"energ[ií]a\s+el[eé]ctrica"),
        ("lambda_m", r"longitud\s+de\s+onda"),
        ("k_rad_m", r"n[uú]mero\s+de\s+onda|constante\s+de\s+fase|\bk\b"),
        ("eta_medio", r"impedancia\s+intr[ií]nseca"),
        ("theta_B", r"brewster"),
        ("theta_c", r"[aá]ngulo\s+cr[ií]tico|reflexi[oó]n\s+total"),
        ("E0", r"campo\s+el[eé]ctrico|\be_?0\b"),
        ("H0", r"campo\s+magn[eé]tico|\bh_?0\b"),
        ("S_media", r"densidad\s+de\s+potencia|poynting"),
        ("E_foton_eV", r"energ[ií]a\s+del\s+fot[oó]n"),
        ("s_img", r"posici[oó]n\s+de\s+la\s+imagen|\bs'"),
        ("M_lens", r"aumento\s+(?:lateral)?|\bm\b(?=\s*[,.)])"),
        ("P_diop", r"potencia\s+[oó]ptica|dioptr[ií]as"),
        ("fc_wg", r"frecuencia\s+de\s+corte|te_?10"),
        ("NA_fiber", r"apertura\s+num[eé]rica|\bna\b"),
        ("V_fiber", r"frecuencia\s+normalizada|par[aá]metro\s+v"),
        ("gamma_rel", r"factor\s+de\s+lorentz|γ"),
        ("dt_rel", r"dilataci[oó]n\s+temporal|Δt(?!_?0)"),
        ("L_rel", r"contracci[oó]n\s+de\s+longitud"),
        ("theta2_deg", r"snell|[aá]ngulo\s+refractado|θ_?2"),
        ("P_Pa", r"presi[oó]n"),
        ("U_gas", r"energ[ií]a\s+interna"),
        ("eta_carnot", r"carnot|rendimiento\s+m[aá]ximo"),
        ("C_F", r"\bcapacidad\b"),
        ("U_cap", r"energ[ií]a\s+(?:almacenada|del\s+condensador)"),
        ("Ek_photo_eV", r"fotoel[eé]ctric|energ[ií]a\s+cin[eé]tica\s+m[aá]xima"),
        ("lambda_dB", r"de\s+broglie"),
        ("N_t", r"desintegraci[oó]n|radiactiv|n\(t\)"),
        ("E_buoy", r"empuje|arqu[ií]medes"),
        ("delta_skin", r"efecto\s+piel|skin\s+depth|profundidad\s+de\s+penetraci[oó]n"),
        ("P_rad", r"stefan|potencia\s+radiada"),
        ("lambda_wien", r"wien|λ_?max"),
        ("T_pend", r"per[ií]odo.*p[eé]ndulo|p[eé]ndulo.*per[ií]odo"),
        ("t", r"\btiempo\s+transcurrido|\bcu[aá]nto\s+tiempo|\bt\b(?=\s+para)"),
        ("t_half", r"semivida|per[ií]odo\s+de\s+semidesintegraci[oó]n"),
        ("L_pend", r"longitud\s+del\s+p[eé]ndulo"),
        ("t_vuelo", r"tiempo\s+de\s+vuelo"),
        ("h_max", r"altura\s+m[aá]xima"),
        ("R_alcance", r"\balcance\b"),
        ("F_roz", r"fuerza\s+de\s+rozamiento"),
        ("a_plano", r"aceleraci[oó]n\s+(?:neta|en\s+el\s+plano)"),
        ("v_inel", r"velocidad\s+final.*inel[aá]stic|choque\s+inel[aá]stic.*velocidad"),
        ("dEk_coll", r"energ[ií]a\s+(?:disipada|perdida).*choque"),
        ("v1_el", r"choque\s+el[aá]stico.*v_?1'|velocidad(?:es)?\s+final(?:es)?.*el[aá]stico"),
        ("v2_el", r"choque\s+el[aá]stico.*v_?2'|velocidad(?:es)?\s+final(?:es)?.*el[aá]stico"),
        ("I_rot", r"momento\s+de\s+inercia"),
        ("alpha_rot", r"aceleraci[oó]n\s+angular"),
        ("omega_rot", r"velocidad\s+angular"),
        ("L_ang", r"momento\s+angular"),
        ("Ek_rot", r"energ[ií]a\s+cin[eé]tica\s+rotacional"),
    )
    for key, pat in checks:
        if re.search(pat, low):
            targets.append(key)
    if not targets and re.search(r"\bpotencia\b", low):
        targets.append("P_util")
    return targets


@dataclass(frozen=True)
class ChainedPart:
    index: int
    label: str
    asks: str
    reading: D.Reading | None
    solved: P.Solved | None
    inherited: tuple[str, ...] = ()
    pre_steps: tuple[ExamStep, ...] = ()


# Puentes entre temas de Física para resolver cálculos previos dentro de un mismo apartado:
# (patrón en el texto, tema previo a intentar si faltan magnitudes en el tema objetivo)
_BRIDGE_PROMPTS: tuple[tuple[str, str], ...] = (
    ("caida", "¿Qué velocidad final tiene al caer?"),
    ("mrua", "¿Qué aceleración y velocidad final tiene?"),
    ("ley_de_ohm", "¿Qué corriente circula por el circuito?"),
    ("ondas", "¿Qué frecuencia tiene la onda?"),
)


def _steps_from_solved(solved: P.Solved, source: str = "motor") -> list[ExamStep]:
    out: list[ExamStep] = []
    for st in solved.steps:
        lines = st.get("lines") or ()
        formula = str(lines[0]) if lines else ""
        subst = str(lines[1]) if len(lines) > 1 else str(st.get("after", ""))
        out.append(ExamStep(
            title=str(st.get("title", "Paso")),
            formula=formula,
            substitution=subst,
            result=str(st.get("after", "") or (lines[-1] if lines else "")),
            source=source,
        ))
    return out


def _quantities_from_solved(solved: P.Solved, source: str = "") -> list[ExamQuantity]:
    return [
        ExamQuantity(
            key=r.key,
            label=r.name,
            value=r.value,
            unit=r.unit,
            source=source,
        )
        for r in solved.rows
        if r.value is not None and not r.given
    ]


def _try_solve(reading: D.Reading | None) -> P.Solved | None:
    if reading is None:
        return None
    try:
        return P.solve(reading.op, reading.entry, reading.case)
    except (ValidationError, UnsupportedError):
        return None


def format_results(solved: P.Solved) -> list[str]:
    """Extrae los resultados numéricos hallados (no dados) de un apartado para pasárselos a los siguientes."""
    return [
        f"{r.name} = {P.shown(r.value, 6)} {r.unit}".strip()
        for r in solved.rows
        if r.value is not None and not r.given
    ][:6]


def enrich_text(base: str, previous_items: list[str]) -> str:
    """Añade al enunciado del apartado los resultados obtenidos en apartados previos."""
    return f"{base} Datos anteriores: {'; '.join(previous_items)}." if previous_items else base


def _is_clean_physics_prompt(asks: str, full_text: str) -> bool:
    """Falla cerrado en ruido OCR, volcados tipo test con varias preguntas mezcladas o fragmentos sin pregunta."""
    from academic_core.application.exam_extract import is_ocr_garbage

    if sum(1 for c in asks if c.isalpha()) < 8:
        return False
    if is_ocr_garbage(full_text):
        return False
    low = full_text.lower()
    if re.search(r"\btest\s*[.:]\s*selec", low):
        return False
    # Volcado de varios problemas o examen completo sin separar (> 1500 chars o >= 14 números) -> evitar falsos positivos y bloqueos SymPy
    if len(full_text) > 1500:
        return False
    if len(re.findall(r"\d+(?:[.,]\d+)?", full_text)) >= 14 and len(full_text) > 700:
        return False
    return True


def _solve_single_physics(text: str, accumulated: list[str], override: bool, asks: str = "") -> tuple[D.Reading | None, P.Solved | None, tuple[str, ...], list[ExamStep]]:
    """Resuelve un apartado de Física con herencia de apartados previos y 1 nivel de cálculo previo entre temas."""
    inherited: tuple[str, ...] = ()
    pre_steps: list[ExamStep] = []
    if not _is_clean_physics_prompt(asks or text, text):
        return None, None, inherited, pre_steps
    # Sin magnitudes físicas con unidad en el texto ni datos físicos conocidos/heredados, fallar cerrado
    # (evita falsos positivos en ecuaciones diferenciales o texto puramente conceptual)
    if not any(a.unit for a in D.amounts(text)) and not accumulated and not _extract_physics_known(text, {}):
        return None, None, inherited, pre_steps

    guesses = D.detect(text)
    if accumulated and not override and (not guesses or (guesses[0].missing and not guesses[0].back)):
        chained = D.detect(enrich_text(text, accumulated))
        if chained and (not guesses or not chained[0].missing or chained[0].back):
            guesses = chained
            inherited = tuple(accumulated)

    reading = guesses[0] if guesses else None
    solved = _try_solve(reading)

    # Si se detectó un tema de Física al que le falta algún dato, intentar deducir la magnitud previa con un tema puente
    if solved is None and reading is not None and reading.missing and (D.amounts(text) or accumulated):
        base_context = enrich_text(text, accumulated) if (accumulated and not override) else text
        for _tag, probe in _BRIDGE_PROMPTS:
            pre_guesses = D.detect(f"{base_context} {probe}")
            if not pre_guesses or (pre_guesses[0].missing and not pre_guesses[0].back):
                continue
            # Evitar bucle si el puente detecta el mismo tema/operación que ya falló
            if reading is not None and pre_guesses[0].op == reading.op and pre_guesses[0].case == reading.case:
                continue
            pre_solved = _try_solve(pre_guesses[0])
            if pre_solved is None:
                continue
            pre_items = format_results(pre_solved)
            if not pre_items:
                continue
            re_guesses = D.detect(enrich_text(base_context, pre_items))
            if re_guesses and (not re_guesses[0].missing or re_guesses[0].back):
                re_solved = _try_solve(re_guesses[0])
                if re_solved is not None:
                    pre_steps = _steps_from_solved(pre_solved, source="cálculo previo")
                    reading, solved = re_guesses[0], re_solved
                    if accumulated and not override and not inherited:
                        inherited = tuple(accumulated)
                    break

    return reading, solved, inherited, pre_steps


def solve_chained_parts(text: str) -> list[ChainedPart]:
    """Parte un enunciado en apartados a), b), c)... y los resuelve en cadena propagando resultados verificados."""
    found_parts: tuple[Part, ...] = parts(text)
    if not found_parts:
        return []
    accumulated: list[str] = []
    out: list[ChainedPart] = []
    for idx, p in enumerate(found_parts):
        reading, solved, inherited, pre_steps = _solve_single_physics(p.text, accumulated, has_local_override(p.asks))
        if solved is not None:
            accumulated.extend(format_results(solved))
        out.append(ChainedPart(idx, p.label, p.asks, reading, solved, inherited, tuple(pre_steps)))
    return out


def solve_exam_physics(text: str) -> ExamSolution:
    """Resuelve un ejercicio completo de Física (uno o varios apartados encadenados) con traza paso a paso."""
    stem, found_parts = split_exam_parts(text)
    accumulated: list[str] = []
    known_si = _extract_physics_known(stem or text, {})
    results: list[ExamPartResult] = []
    for p in found_parts:
        override = has_local_override(p.asks)
        if not _is_clean_physics_prompt(p.asks, p.text):
            results.append(ExamPartResult(
                label=p.label, asks=p.asks, solved=False, domain="physics",
                error="Enunciado no resoluble con seguridad (ruido OCR, tipo test o sin datos físicos limpios).",
            ))
            continue
        local_known = _extract_physics_known(p.asks, {} if override else known_si)
        if override:
            # Mantener constantes/datos del enunciado base que el override no reescribe
            for k, v in _extract_physics_known(stem, {}).items():
                local_known.setdefault(k, v)
        targets = _detect_physics_targets(p.asks)

        # 1) Si el apartado pide una cadena multi-salto entre temas (energía -> potencia -> corriente / Wh),
        #    probar primero el motor deductivo encadenado si resuelve todos los objetivos pedidos.
        src = f"apartado {p.label})" if p.label else "motor"
        ded_res: ExamPartResult | None = None
        if targets and any(t in ("P_util", "P_elec", "I", "E_elec", "E_Wh", "p_lin", "v_luz", "lambda_m", "k_rad_m", "eta_medio", "theta_B", "theta_c", "E0", "H0", "S_media", "E_foton_eV", "s_img", "M_lens", "P_diop", "fc_wg", "NA_fiber", "V_fiber", "gamma_rel", "dt_rel", "L_rel", "theta2_deg", "P_Pa", "U_gas", "eta_carnot", "C_F", "U_cap", "Ek_photo_eV", "lambda_dB", "N_t", "E_buoy", "delta_skin", "P_rad", "lambda_wien", "T_pend", "t_vuelo", "h_max", "R_alcance", "F_roz", "a_plano", "v_inel", "dEk_coll", "v1_el", "v2_el", "I_rot", "alpha_rot", "omega_rot", "L_ang", "Ek_rot") for t in targets):
            ded = deduce(local_known, targets, _PHYSICS_LAWS, part_source=src)
            if not ded.missing and ded.steps:
                inh = tuple(accumulated) if (accumulated and not override) else ()
                summary = "; ".join(f"{q.label} = {q.formatted()}" for q in ded.quantities if q.key in ded.reached)
                if not override:
                    for q in ded.quantities:
                        if isinstance(q.value, (int, float)):
                            known_si[q.key] = float(q.value)
                for q in ded.quantities:
                    if q.key in ded.reached:
                        accumulated.append(f"{q.label} = {q.formatted()}")
                ded_res = ExamPartResult(
                    label=p.label, asks=p.asks, solved=True, domain="physics",
                    summary=summary, values=ded.quantities, steps=ded.steps, inherited=inh,
                )

        if ded_res is not None:
            results.append(ded_res)
            continue

        # 2) Motor simbólico-numérico principal de Física (despeje_de_formulas + puentes)
        reading, solved, inherited, pre_steps = _solve_single_physics(p.text, accumulated, override, asks=p.asks)
        if solved is not None:
            qs = tuple(_quantities_from_solved(solved, source=src))
            steps = tuple(pre_steps + _steps_from_solved(solved, source=src))
            summary = "; ".join(f"{q.label} = {q.formatted()}" for q in qs[:4])
            accumulated.extend(format_results(solved))
            # Sincronizar magnitudes halladas con el estado deductivo para apartados posteriores
            _sync_map = {
                "velocidad_final_m_s": "v", "altura_en_caida_m": "h", "tiempo_s": "t",
                "energia_cinetica_J": "E_k", "energia_potencial_J": "E_p",
            }
            if not override:
                known_si.update(local_known)
                for q in qs:
                    if q.key in _sync_map and isinstance(q.value, (int, float)):
                        known_si[_sync_map[q.key]] = float(q.value)
            results.append(ExamPartResult(
                label=p.label, asks=p.asks, solved=True, domain="physics",
                summary=summary, values=qs, steps=steps, inherited=inherited,
            ))
            continue

        # 3) Respaldo deductivo multi-salto si el motor principal no pudo con 1 solo salto
        if targets:
            unknown_targets = [t for t in targets if t not in local_known] or targets
            ded = deduce(local_known, unknown_targets, _PHYSICS_LAWS, part_source=src)
            if not ded.missing and ded.steps:
                inh = tuple(accumulated) if (accumulated and not override) else ()
                summary = "; ".join(f"{q.label} = {q.formatted()}" for q in ded.quantities if q.key in ded.reached)
                if not override:
                    for q in ded.quantities:
                        if isinstance(q.value, (int, float)):
                            known_si[q.key] = float(q.value)
                for q in ded.quantities:
                    if q.key in ded.reached:
                        accumulated.append(f"{q.label} = {q.formatted()}")
                results.append(ExamPartResult(
                    label=p.label, asks=p.asks, solved=True, domain="physics",
                    summary=summary, values=ded.quantities, steps=ded.steps, inherited=inh,
                ))
                continue

        results.append(ExamPartResult(
            label=p.label, asks=p.asks, solved=False, domain="physics",
            inherited=inherited, error="No se pudo resolver este apartado con los datos disponibles.",
        ))
    return ExamSolution("physics", tuple(results))


__all__ = [
    "ChainedPart",
    "enrich_text",
    "format_results",
    "solve_chained_parts",
    "solve_exam_physics",
]
