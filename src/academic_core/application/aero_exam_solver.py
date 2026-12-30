# SPDX-License-Identifier: MIT
"""Resolución tipo examen para Aeroespacial: cálculos previos encadenados y apartados a) -> b) -> c).

Usa el motor orbital exacto en ``Decimal`` (``domain.circuits.orbital``) y cálculos de enlace RF
verificados. Propaga altitudes, radios, velocidades, períodos y distancias entre apartados, y
falla cerrado cuando faltan datos.
"""

from __future__ import annotations

import math
import re
from decimal import Decimal

from academic_core.application.deductive_chain import Law, deduce
from academic_core.application.exam_laws_advanced import AERO_LAWS_ADVANCED
from academic_core.application.exam_laws_extended import AERO_LAWS_EXTENDED
from academic_core.application.exam_laws_rf_photonics import RF_PHOTONICS_LAWS
from academic_core.application.exam_laws_thermo_quantum_astro import THERMO_QUANTUM_ASTRO_LAWS
from academic_core.application.exam_laws_wave2 import MIXED_LAWS_WAVE2
from academic_core.application.exam_solver import (
    ExamPartResult,
    ExamQuantity,
    ExamSolution,
    ExamStep,
    split_exam_parts,
)
from academic_core.domain.circuits.orbital import constants as C
from academic_core.domain.circuits.orbital import orbit_state as OS
from academic_core.domain.circuits.orbital.bodies import MARS, MOON

_KM_RE = re.compile(r"(\d+(?:[.,]\d+)?)\s*km\b", re.I)
_FREQ_RE = re.compile(r"(\d+(?:[.,]\d+)?)\s*([MGk])Hz\b", re.I)
_DB_RE = re.compile(r"\b(P_?tx|EIRP|G_?tx|G_?rx)\s*=\s*([-+]?\d+(?:[.,]\d+)?)\s*(dBW|dBm|dBi|dB)?", re.I)
_EL_RE = re.compile(r"(?:elevaci[oó]n|el)\s*(?:de|=)?\s*(\d+(?:[.,]\d+)?)\s*°?", re.I)
_TSYS_RE = re.compile(r"\bT_?sys\s*(?:de|=)?\s*(\d+(?:[.,]\d+)?)\s*K\b", re.I)
_RB_RE = re.compile(r"\b(?:R_?b|tasa)\s*(?:de|=)?\s*(\d+(?:[.,]\d+)?)\s*([MGk]?)bps\b", re.I)
_C_LIGHT = 299_792_458.0
_K_BOLTZ = 1.380649e-23

_AERO_LINK_LAWS: tuple[Law, ...] = (
    Law("slant_range", "Distancia oblicua (slant range)", ("h_m", "el_deg", "R_body_m"), "d_m", "d", "m",
        "d = −R·sin(el) + √((R·sin(el))² + 2Rh + h²)",
        lambda s: -s["R_body_m"] * math.sin(math.radians(s["el_deg"])) + math.sqrt((s["R_body_m"] * math.sin(math.radians(s["el_deg"]))) ** 2 + 2.0 * s["R_body_m"] * s["h_m"] + s["h_m"] ** 2)),
    Law("d_km", "Distancia oblicua en km", ("d_m",), "d_km", "Distancia d", "km", "d_km = d / 1000",
        lambda s: s["d_m"] / 1000.0),
    Law("lambda_rf", "Longitud de onda λ", ("f_hz",), "lam_m", "λ", "m", "λ = c / f",
        lambda s: _C_LIGHT / s["f_hz"] if s["f_hz"] > 0 else None),
    Law("fspl", "Pérdidas en espacio libre (FSPL)", ("d_m", "lam_m"), "FSPL_dB", "FSPL", "dB", "FSPL = 20·log10(4πd/λ)",
        lambda s: 20.0 * math.log10(4.0 * math.pi * s["d_m"] / s["lam_m"]) if s["d_m"] > 0 and s["lam_m"] > 0 else None),
    Law("eirp_from_ptx", "PIRE / EIRP", ("ptx", "gtx"), "eirp", "EIRP", "dBW", "EIRP = P_tx + G_tx",
        lambda s: s["ptx"] + s["gtx"]),
    Law("prx_friis", "Potencia recibida (Friis)", ("eirp", "grx", "FSPL_dB"), "P_rx", "P_rx", "dBW", "P_rx = EIRP + G_rx − FSPL",
        lambda s: s["eirp"] + s["grx"] - s["FSPL_dB"]),
    Law("n0_thermal", "Densidad espectral de ruido N0", ("T_sys_K",), "N0_dBW_Hz", "N_0", "dBW/Hz", "N_0 = 10·log10(k_B · T_sys)",
        lambda s: 10.0 * math.log10(_K_BOLTZ * s["T_sys_K"]) if s["T_sys_K"] > 0 else None),
    Law("cn0", "Relación portadora a densidad de ruido C/N0", ("P_rx", "N0_dBW_Hz"), "CN0_dBHz", "C/N_0", "dB-Hz", "C/N_0 = P_rx − N_0",
        lambda s: s["P_rx"] - s["N0_dBW_Hz"]),
    Law("ebn0", "Relación energía de bit a ruido Eb/N0", ("CN0_dBHz", "R_b_bps"), "EbN0_dB", "E_b/N_0", "dB", "E_b/N_0 = C/N_0 − 10·log10(R_b)",
        lambda s: s["CN0_dBHz"] - 10.0 * math.log10(s["R_b_bps"]) if s["R_b_bps"] > 0 else None),
) + AERO_LAWS_EXTENDED + AERO_LAWS_ADVANCED + THERMO_QUANTUM_ASTRO_LAWS[14:] + RF_PHOTONICS_LAWS[:6] + tuple(l for l in MIXED_LAWS_WAVE2 if l.id in ("orbit_a", "orbit_e", "orbit_visviva"))


def _body(text: str) -> tuple[str, Decimal, Decimal]:
    low = text.lower()
    if "luna" in low or "lunar" in low:
        return "Luna", MOON.mu_m3_s2, MOON.mean_radius_m
    if "marte" in low or "marciano" in low:
        return "Marte", MARS.mu_m3_s2, MARS.mean_radius_m
    return "Tierra", C.EARTH_MU_M3_S2, C.EARTH_RADIUS_M


def _extract_km_list(text: str) -> list[float]:
    return [float(m[1].replace(",", ".")) for m in _KM_RE.finditer(text)]


def _solve_orbit_part(asks: str, ctx: dict[str, float], body_name: str, mu: Decimal, r_body: Decimal, label: str, inherited: tuple[str, ...]) -> ExamPartResult | None:
    low = asks.lower()
    if not re.search(r"velocidad|per[ií]odo|semieje|excentricidad|energ[ií]a|radio orbital|[oó]rbita", low) or re.search(r"hohmann|transferencia|delta[- ]?v|Δv", low):
        return None
    if "h1_km" not in ctx:
        return None

    hp_km = ctx["h1_km"]
    ha_km = ctx.get("h_a_km", hp_km)
    if ha_km < hp_km:
        hp_km, ha_km = ha_km, hp_km
    rp = r_body + Decimal(str(hp_km)) * Decimal(1000)
    ra = r_body + Decimal(str(ha_km)) * Decimal(1000)
    el = OS.ellipse_from_apsides(rp, ra, mu, r_body)

    a_km = float(el.a_m) / 1000.0
    e_val = float(el.e)
    vp_kms = float(el.vp_m_s) / 1000.0
    va_kms = float(el.va_m_s) / 1000.0
    t_min = float(el.period_s) / 60.0

    ctx["r1_km"] = float(rp) / 1000.0
    ctx["v1_kms"] = vp_kms
    ctx["T_min"] = t_min

    src = f"apartado {label})" if label else "motor"
    steps = [
        ExamStep(
            title=f"Geometría orbital ({body_name})",
            formula="r_p = R + h_p, r_a = R + h_a, a = (r_p + r_a)/2",
            substitution=f"h_p = {hp_km:g} km, h_a = {ha_km:g} km",
            result=f"a = {a_km:.2f} km, e = {e_val:.5f}",
            source="cálculo previo",
        ),
        ExamStep(
            title="Velocidad orbital (ecuación vis-viva)",
            formula="v = √(μ·(2/r − 1/a))",
            result=f"v_p = {vp_kms:.4f} km/s" + (f", v_a = {va_kms:.4f} km/s" if abs(vp_kms - va_kms) > 1e-4 else ""),
            source=src,
        ),
        ExamStep(
            title="Período orbital (3.ª ley de Kepler)",
            formula="T = 2π·√(a³/μ)",
            result=f"T = {t_min:.2f} min ({float(el.period_s):.1f} s)",
            source=src,
        ),
    ]
    qs = (
        ExamQuantity("a_km", "Semieje mayor a", a_km, "km", source="cálculo previo"),
        ExamQuantity("e", "Excentricidad e", e_val, source="cálculo previo"),
        ExamQuantity("v_p", "Velocidad orbital", vp_kms, "km/s", source=src),
        ExamQuantity("T_min", "Período T", t_min, "min", source=src),
    )
    summary = f"a = {a_km:.2f} km; v = {vp_kms:.4f} km/s; T = {t_min:.2f} min"
    return ExamPartResult(
        label=label, asks=asks, solved=True, domain="aerospace",
        summary=summary, values=qs, steps=tuple(steps), inherited=inherited,
    )


def _solve_hohmann_part(asks: str, ctx: dict[str, float], body_name: str, mu: Decimal, r_body: Decimal, label: str, inherited: tuple[str, ...]) -> ExamPartResult | None:
    low = asks.lower()
    if not re.search(r"hohmann|transferencia|delta[- ]?v|Δv|impulso|maniobra", low):
        return None
    if not ("h1_km" in ctx and "h2_km" in ctx):
        return None

    h1_km, h2_km = ctx["h1_km"], ctx["h2_km"]
    r1 = r_body + Decimal(str(h1_km)) * Decimal(1000)
    r2 = r_body + Decimal(str(h2_km)) * Decimal(1000)
    e1 = OS.ellipse_from_apsides(r1, r1, mu, r_body)
    e2 = OS.ellipse_from_apsides(r2, r2, mu, r_body)
    rp_t, ra_t = (r1, r2) if r1 <= r2 else (r2, r1)
    et = OS.ellipse_from_apsides(rp_t, ra_t, mu, r_body)

    v1 = float(e1.vp_m_s)
    v2 = float(e2.vp_m_s)
    vt1 = float(et.vp_m_s) if r1 <= r2 else float(et.va_m_s)
    vt2 = float(et.va_m_s) if r1 <= r2 else float(et.vp_m_s)
    dv1 = abs(vt1 - v1) / 1000.0
    dv2 = abs(v2 - vt2) / 1000.0
    dv_tot = dv1 + dv2
    t_trans_min = (float(et.period_s) / 2.0) / 60.0

    src = f"apartado {label})" if label else "motor"
    steps = [
        ExamStep(
            title=f"Órbitas circulares inicial y destino ({body_name})",
            formula="v_c = √(μ/r)",
            substitution=f"h_1 = {h1_km:g} km, h_2 = {h2_km:g} km",
            result=f"v_1 = {v1/1000:.4f} km/s, v_2 = {v2/1000:.4f} km/s",
            source="cálculo previo",
        ),
        ExamStep(
            title="Elipse de transferencia de Hohmann",
            formula="a_t = (r_1 + r_2)/2, v_t = √(μ(2/r − 1/a_t))",
            result=f"a_t = {float(et.a_m)/1000:.2f} km, v_t1 = {vt1/1000:.4f} km/s, v_t2 = {vt2/1000:.4f} km/s",
            source="cálculo previo",
        ),
        ExamStep(
            title="Impulsos Δv y tiempo de transferencia",
            formula="Δv_1 = |v_t1 − v_1|, Δv_2 = |v_2 − v_t2|, t_trans = π·√(a_t³/μ)",
            result=f"Δv_1 = {dv1:.4f} km/s, Δv_2 = {dv2:.4f} km/s, Δv_total = {dv_tot:.4f} km/s, t = {t_trans_min:.2f} min",
            source=src,
        ),
    ]
    qs = (
        ExamQuantity("dv1_kms", "Δv_1", dv1, "km/s", source=src),
        ExamQuantity("dv2_kms", "Δv_2", dv2, "km/s", source=src),
        ExamQuantity("dv_total_kms", "Δv_total", dv_tot, "km/s", source=src),
        ExamQuantity("t_trans_min", "Tiempo de transferencia", t_trans_min, "min", source=src),
    )
    summary = f"Δv_1 = {dv1:.4f} km/s; Δv_2 = {dv2:.4f} km/s; Δv_total = {dv_tot:.4f} km/s; t = {t_trans_min:.2f} min"
    return ExamPartResult(
        label=label, asks=asks, solved=True, domain="aerospace",
        summary=summary, values=qs, steps=tuple(steps), inherited=inherited,
    )


def _solve_link_part(asks: str, ctx: dict[str, float], r_body: Decimal, label: str, inherited: tuple[str, ...]) -> ExamPartResult | None:
    low = asks.lower()
    if not re.search(r"fspl|p[eé]rdidas? en espacio libre|enlace|potencia recibida|p_?rx|distancia oblicua|slant|c/n0|eb/n0", low):
        return None
    if "f_hz" not in ctx:
        return None

    known: dict[str, float] = {"f_hz": ctx["f_hz"], "R_body_m": float(r_body)}
    if "d_km" in ctx and ctx["d_km"] > 0:
        known["d_m"] = ctx["d_km"] * 1000.0
    elif "h1_km" in ctx:
        known["h_m"] = ctx["h1_km"] * 1000.0
        known["el_deg"] = ctx.get("el_deg", 90.0)
    else:
        return None
    for k in ("eirp", "ptx", "gtx", "grx", "T_sys_K", "R_b_bps"):
        if k in ctx:
            known[k] = ctx[k]
    if "eirp" in known and "grx" not in known:
        known["grx"] = 0.0

    targets: list[str] = []
    if re.search(r"distancia\s+oblicua|slant", low):
        targets.append("d_km")
    if re.search(r"fspl|espacio\s+libre", low):
        targets.append("FSPL_dB")
    if re.search(r"p_?rx|potencia\s+recibida", low):
        targets.append("P_rx")
    if re.search(r"c/n0|c/n_0", low):
        targets.append("CN0_dBHz")
    if re.search(r"eb/n0|e_b/n_0", low):
        targets.append("EbN0_dB")
    if not targets:
        targets.append("FSPL_dB")

    src = f"apartado {label})" if label else "motor"
    ded = deduce(known, targets, _AERO_LINK_LAWS, part_source=src)
    if ded.missing or not ded.steps:
        return None
    summary = "; ".join(f"{q.label} = {q.formatted()}" for q in ded.quantities if q.key in ded.reached)
    return ExamPartResult(
        label=label, asks=asks, solved=True, domain="aerospace",
        summary=summary, values=ded.quantities, steps=ded.steps, inherited=inherited,
    )


def _update_aero_ctx(text: str, ctx: dict[str, float]) -> None:
    kms = _extract_km_list(text)
    low = text.lower()
    if kms:
        if re.search(r"distancia|slant", low) and "h1_km" in ctx:
            ctx["d_km"] = kms[0]
        elif len(kms) >= 2 and re.search(r"hohmann|transferencia|hasta|a\s+\d", low):
            ctx["h1_km"], ctx["h2_km"] = kms[0], kms[1]
        elif len(kms) >= 2 and re.search(r"perigeo|apogeo", low):
            ctx["h1_km"], ctx["h_a_km"] = kms[0], kms[1]
        elif "h1_km" not in ctx:
            ctx["h1_km"] = kms[0]
        else:
            ctx["h2_km"] = kms[0]
    if fm := _FREQ_RE.search(text):
        scale = {"k": 1e3, "m": 1e6, "g": 1e9}[fm[2].lower()]
        ctx["f_hz"] = float(fm[1].replace(",", ".")) * scale
    if em := _EL_RE.search(text):
        ctx["el_deg"] = float(em[1].replace(",", "."))
    for dm in _DB_RE.finditer(text):
        ctx[dm[1].replace("_", "").lower()] = float(dm[2].replace(",", "."))
    if tm := _TSYS_RE.search(text):
        ctx["T_sys_K"] = float(tm[1].replace(",", "."))
    if rm := _RB_RE.search(text):
        sc = {"": 1.0, "k": 1e3, "m": 1e6, "g": 1e9}[rm[2].lower()]
        ctx["R_b_bps"] = float(rm[1].replace(",", ".")) * sc
        ctx["Rb_bps"] = ctx["R_b_bps"]
    # Propulsión Tsiolkovsky y FSPL directo en texto libre
    if m := re.search(r"I_?sp\s*=\s*(\d+(?:[.,]\d+)?)\s*s?", text, re.I):
        ctx["Isp_s"] = float(m[1].replace(",", "."))
    if m := re.search(r"m_?0\s*=\s*(\d+(?:[.,]\d+)?)\s*kg?", text, re.I):
        ctx["m0_kg"] = float(m[1].replace(",", "."))
    if m := re.search(r"m_?f\s*=\s*(\d+(?:[.,]\d+)?)\s*kg?", text, re.I):
        ctx["mf_kg"] = float(m[1].replace(",", "."))
    if m := re.search(r"FSPL\s*=\s*(\d+(?:[.,]\d+)?)\s*dB?", text, re.I):
        ctx["FSPL_dB"] = float(m[1].replace(",", "."))
    if "eirp" in ctx:
        ctx["EIRP_dBW"] = ctx["eirp"]
    if "grx" in ctx:
        ctx["G_rx_dBi"] = ctx["grx"]
    # Entradas inversas (Δv, Eb/N0, C/N0, Prx) para despeje bidireccional
    if m := re.search(r"(?:Δv|dv|delta[- ]?v)\s*=\s*(\d+(?:[.,]\d+)?)\s*(km/s|m/s)\b", text, re.I):
        val = float(m[1].replace(",", "."))
        ctx["dv_rocket"] = val * 1000.0 if m[2].lower() == "km/s" else val
    if m := re.search(r"E_?b/N_?0\s*=\s*([-+]?\d+(?:[.,]\d+)?)\s*dB\b", text, re.I):
        ctx["EbN0_dB"] = float(m[1].replace(",", "."))
    if m := re.search(r"C/N_?0\s*=\s*([-+]?\d+(?:[.,]\d+)?)\s*dBHz\b", text, re.I):
        ctx["CN0_dBHz"] = float(m[1].replace(",", "."))
    if m := re.search(r"P_?rx\s*=\s*([-+]?\d+(?:[.,]\d+)?)\s*dBW\b", text, re.I):
        ctx["Prx_dBW"] = float(m[1].replace(",", "."))
    # Cambio de plano, visibilidad, equilibrio térmico, potencia solar y bi-elíptica
    if m := re.search(r"(?:v_?orb|velocidad\s+orbital)\s*(?:de|=)?\s*(\d+(?:[.,]\d+)?)\s*(km/s|m/s)\b", text, re.I):
        val = float(m[1].replace(",", "."))
        ctx["v_orb_ms"] = val * 1000.0 if m[2].lower() == "km/s" else val
    if m := re.search(r"(?:Δi|cambio\s+de\s+inclinaci[oó]n|inclinaci[oó]n)\s*(?:de|=)?\s*(\d+(?:[.,]\d+)?)\s*°", text, re.I):
        ctx["di_deg"] = float(m[1].replace(",", "."))
    if "h1_km" in ctx:
        ctx.setdefault("h_sat_km", ctx["h1_km"])
    if m := re.search(r"(?:constante\s+solar|flujo\s+solar|S)\s*(?:de|=)?\s*(\d+(?:[.,]\d+)?)\s*W/m[²2]\b", text, re.I):
        ctx["S_solar"] = float(m[1].replace(",", "."))
    if m := re.search(r"(?:absortividad|α)\s*(?:de|=)?\s*(\d+(?:[.,]\d+)?)", text, re.I):
        ctx["alpha_abs"] = float(m[1].replace(",", "."))
    if m := re.search(r"(?:emisividad|ε)\s*(?:de|=)?\s*(\d+(?:[.,]\d+)?)", text, re.I):
        ctx["eps_ir"] = float(m[1].replace(",", "."))
    if m := re.search(r"(?:[aá]rea\s+de\s+panel(?:es)?|A_?panel|A)\s*(?:de|=)?\s*(\d+(?:[.,]\d+)?)\s*m[²2]\b", text, re.I):
        ctx["A_panel_m2"] = float(m[1].replace(",", "."))
    if m := re.search(r"(?:eficiencia|rendimiento|η)\s*(?:de|=)?\s*(\d+(?:[.,]\d+)?)\s*(%?)", text, re.I):
        v = float(m[1].replace(",", "."))
        ctx["eta_solar"] = v / 100.0 if m[2] == "%" else v
    if m := re.search(r"(?:incidencia\s+solar|θ_?sol)\s*(?:de|=)?\s*(\d+(?:[.,]\d+)?)\s*°", text, re.I):
        ctx["theta_sun_deg"] = float(m[1].replace(",", "."))
    elif "A_panel_m2" in ctx:
        ctx.setdefault("theta_sun_deg", 0.0)
    if m := re.search(r"r_?1\s*=\s*(\d+(?:[.,]\d+)?)\s*km\b", text, re.I):
        ctx["r1_km"] = float(m[1].replace(",", "."))
    if m := re.search(r"r_?2\s*=\s*(\d+(?:[.,]\d+)?)\s*km\b", text, re.I):
        ctx["r2_km"] = float(m[1].replace(",", "."))
    if m := re.search(r"r_?b\s*=\s*(\d+(?:[.,]\d+)?)\s*km\b", text, re.I):
        ctx["rb_km"] = float(m[1].replace(",", "."))


def _solve_aero_extended_part(asks: str, ctx: dict[str, float], label: str, inherited: tuple[str, ...]) -> ExamPartResult | None:
    low = asks.lower()
    targets: list[str] = []
    if re.search(r"tsiolkovsky|cohete|impulso\s+Δv|Δv\s+de\s+tsiolkovsky", low) and "dv_rocket" not in ctx:
        targets.append("dv_rocket")
    if "FSPL_dB" in ctx or "Prx_dBW" in ctx or "CN0_dBHz" in ctx or "EbN0_dB" in ctx:
        if re.search(r"p_?rx|potencia\s+recibida", low) and "Prx_dBW" not in ctx:
            targets.append("Prx_dBW")
        if re.search(r"c/n0|c/n_0", low) and "CN0_dBHz" not in ctx:
            targets.append("CN0_dBHz")
        if re.search(r"eb/n0|e_b/n_0", low) and "EbN0_dB" not in ctx:
            targets.append("EbN0_dB")
    if re.search(r"cambio\s+de\s+plano|cambio\s+de\s+inclinaci[oó]n|Δv_?inc", low):
        targets.append("dv_plane")
    if re.search(r"cobertura|horizonte.*([aá]ngulo|semi[aá]ngulo)", low):
        targets.append("lambda_cov_deg")
    if re.search(r"horizonte.*distancia|distancia.*horizonte|rango\s+oblicuo\s+m[aá]ximo", low):
        targets.append("d_hor_km")
    if re.search(r"temperatura\s+de\s+equilibrio|equilibrio\s+t[eé]rmico", low):
        targets.append("T_eq_K")
    if re.search(r"potencia.*panel|panel(?:es)?\s+solar", low):
        targets.append("P_solar_W")
    if re.search(r"bi[- ]?el[ií]ptic", low):
        targets.append("dv_biel_kms")
    # Objetivos inversos (masa inicial m0, masa final mf, Isp, EIRP mínima, tasa Rb máxima)
    if not targets:
        if re.search(r"masa\s+inicial|\bm_?0\b", low) and "m0_kg" not in ctx:
            targets.append("m0_kg")
        if re.search(r"masa\s+final|\bm_?f\b", low) and "mf_kg" not in ctx:
            targets.append("mf_kg")
        if re.search(r"impulso\s+espec[ií]fico|\bi_?sp\b", low) and "Isp_s" not in ctx:
            targets.append("Isp_s")
        if re.search(r"\beirp\b", low) and "EIRP_dBW" not in ctx:
            targets.append("EIRP_dBW")
        if re.search(r"tasa\s+de\s+bits|\br_?b\b", low) and "Rb_bps" not in ctx:
            targets.append("Rb_bps")
    if not targets:
        return None
    src = f"apartado {label})" if label else "motor"
    ded = deduce(ctx, targets, _AERO_LINK_LAWS, part_source=src)
    if ded.missing or not ded.steps:
        return None
    for q in ded.quantities:
        if isinstance(q.value, (int, float)):
            ctx[q.key] = float(q.value)
    summary = "; ".join(f"{q.label} = {q.formatted()}" for q in ded.quantities if q.key in ded.reached)
    return ExamPartResult(
        label=label, asks=asks, solved=True, domain="aerospace",
        summary=summary, values=ded.quantities, steps=ded.steps, inherited=inherited,
    )


def solve_exam_aero(text: str) -> ExamSolution:
    """Resuelve un ejercicio de Aeroespacial (uno o varios apartados encadenados) con traza paso a paso."""
    stem, found_parts = split_exam_parts(text)
    body_name, mu, r_body = _body(text)
    ctx: dict[str, float] = {}
    _update_aero_ctx(stem or text, ctx)
    inherited_notes: list[str] = [f"Cuerpo: {body_name}"]

    results: list[ExamPartResult] = []
    for p in found_parts:
        _update_aero_ctx(p.asks, ctx)
        inh = tuple(inherited_notes)
        res = (
            _solve_aero_extended_part(p.asks, ctx, p.label, inh)
            or _solve_hohmann_part(p.asks, ctx, body_name, mu, r_body, p.label, inh)
            or _solve_orbit_part(p.asks, ctx, body_name, mu, r_body, p.label, inh)
            or _solve_link_part(p.asks, ctx, r_body, p.label, inh)
        )
        if res is None:
            res = ExamPartResult(
                label=p.label, asks=p.asks, solved=False, domain="aerospace",
                inherited=inh, error="No se pudo resolver este apartado en el motor Aeroespacial.",
            )
        else:
            for q in res.values[:3]:
                inherited_notes.append(f"{q.label} = {q.formatted()}")
        results.append(res)

    return ExamSolution("aerospace", tuple(results))


__all__ = ["solve_exam_aero"]
