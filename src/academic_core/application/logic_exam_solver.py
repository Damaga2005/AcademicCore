# SPDX-License-Identifier: MIT
"""Resolución tipo examen para Lógica digital: cálculos previos encadenados y apartados a) -> b) -> c).

Usa los motores reales de ``application.logic_table``, ``application.logic_calcs`` y
``application.statement_logic``. Propaga tablas de verdad, expresiones booleanas y parámetros
temporales entre apartados, y falla cerrado si un apartado no se puede resolver con seguridad.
"""

from __future__ import annotations

import json
import re

from academic_core.application import logic_calcs as LC
from academic_core.application import logic_table as LT
from academic_core.application import statement_logic as SL
from academic_core.application.deductive_chain import Law, deduce
from academic_core.application.exam_laws_advanced import DIGITAL_LAWS_ADVANCED
from academic_core.application.exam_laws_extended import DIGITAL_LAWS_EXTENDED
from academic_core.application.exam_laws_info_comm_comp import INFO_COMM_COMP_LAWS
from academic_core.application.exam_laws_wave2 import MIXED_LAWS_WAVE2
from academic_core.application.exam_solver import (
    ExamPartResult,
    ExamQuantity,
    ExamSolution,
    ExamStep,
    split_exam_parts,
)
from academic_core.errors import AcademicCoreError

import math

_TIMING_LAWS: tuple[Law, ...] = (
    Law("T_from_fclk", "Período de reloj desde la frecuencia", ("f_clk_mhz",), "T_clk", "T_clk", "ns", "T = 1 / f_clk",
        lambda s: 1000.0 / s["f_clk_mhz"] if s["f_clk_mhz"] > 0 else None),
    Law("tcomb_max", "Retardo combinacional máximo admisible", ("T_clk", "t_cq", "t_setup", "t_skew"), "t_comb_max", "t_comb_max", "ns", "t_comb_max = T − t_cq − t_setup − t_skew",
        lambda s: s["T_clk"] - s["t_cq"] - s["t_setup"] - s["t_skew"] if (s["T_clk"] - s["t_cq"] - s["t_setup"] - s["t_skew"]) > 0 else None),
    Law("max_levels", "Número máximo de niveles lógicos", ("t_comb_max", "t_gate"), "max_levels", "Niveles máx.", "niveles", "N_max = floor(t_comb_max / t_gate)",
        lambda s: float(math.floor(s["t_comb_max"] / s["t_gate"])) if s["t_gate"] > 0 else None),
    # CMOS potencia dinámica y retardo Elmore (DD)
    Law("p_dyn_cmos", "Potencia dinámica CMOS", ("alpha", "C_L_f", "VDD", "f_clk_hz"), "P_dyn_W", "P_din", "W", "P_din = α · C_L · V_DD² · f",
        lambda s: s["alpha"] * s["C_L_f"] * (s["VDD"] ** 2) * s["f_clk_hz"] if s["VDD"] > 0 and s["f_clk_hz"] > 0 else None),
    Law("tp_elmore", "Retardo de propagación RC (Elmore)", ("R_eq_ohm", "C_L_f"), "tp_ns", "t_p", "ns", "t_p = ln(2) · R_eq · C_L",
        lambda s: math.log(2.0) * s["R_eq_ohm"] * s["C_L_f"] * 1e9 if s["R_eq_ohm"] > 0 and s["C_L_f"] > 0 else None),
    # Capacidad de memoria (DD / Sistemes Incrustats)
    Law("mem_words", "Número de palabras direccionables", ("n_addr",), "n_words", "Palabras", "", "N = 2^(n_dir)",
        lambda s: float(2 ** int(round(s["n_addr"]))) if 1 <= s["n_addr"] <= 48 else None),
    Law("mem_bytes", "Capacidad de memoria en bytes", ("n_words", "n_data"), "cap_bytes", "Capacidad", "B", "Cap = (2^n_dir · n_datos) / 8",
        lambda s: s["n_words"] * s["n_data"] / 8.0 if s["n_data"] > 0 else None),
) + DIGITAL_LAWS_EXTENDED + DIGITAL_LAWS_ADVANCED + INFO_COMM_COMP_LAWS[10:17] + tuple(l for l in MIXED_LAWS_WAVE2 if l.id in ("amdahl", "adc_lsb", "hamming_r"))
_CLK_MHZ_RE = re.compile(r"(\d+(?:[.,]\d+)?)\s*([GM])Hz\b", re.I)
_GATE_NS_RE = re.compile(r"(?:puertas?\s+de\s+retardo|retardo\s+por\s+(?:puerta|nivel)|t_?gate\s*=)\s*(\d+(?:[.,]\d+)?)\s*(ps|ns)", re.I)

_MINTERMS_RE = re.compile(r"(?:Σ|sum|m)\s*m?\s*\(\s*([\d,\s]+)\s*\)", re.I)
_DONTCARE_RE = re.compile(r"(?:d|Σd|x)\s*\(\s*([\d,\s]+)\s*\)", re.I)
_EXPR_RE = re.compile(r"\b([A-Za-z]\w*)\s*=\s*([A-Za-z0-9_'~·*+()!\s]+)")
_TIME_NS = re.compile(
    r"\b(t_?(?:cq|co|su|setup|h|hold|comb|pd|skew|cd))\s*=\s*(\d+(?:[.,]\d+)?)\s*(ps|ns|us|µs|ms)?",
    re.I,
)
_TIME_SCALE_NS = {"ps": 1e-3, "ns": 1.0, "us": 1e3, "µs": 1e3, "ms": 1e6, "": 1.0}


def _parse_int_list(raw: str) -> list[int]:
    return [int(x) for x in re.findall(r"\d+", raw)]


def _extract_table(text: str) -> LT.Table | None:
    """Extrae una tabla de verdad a partir de Σm(...) [+ d(...)] o de una expresión booleana."""
    mm = _MINTERMS_RE.search(text)
    if mm:
        ones = set(_parse_int_list(mm[1]))
        dm = _DONTCARE_RE.search(text)
        dcs = set(_parse_int_list(dm[1])) if dm else set()
        top = max(ones | dcs, default=0)
        nvars = max(2, (top).bit_length())
        if nvars > 6:
            return None
        names = tuple(chr(ord("A") + i) for i in range(nvars))
        bits = "".join("1" if i in ones else "X" if i in dcs else "0" for i in range(1 << nvars))
        return LT.Table(names, (("F", bits),), ("",), ())

    for em in _EXPR_RE.finditer(text):
        lhs, rhs = em[1], em[2].strip()
        if lhs.lower() in ("t_cq", "t_co", "t_su", "t_setup", "t_h", "t_hold", "t_comb", "t_pd", "t_skew", "f", "y", "z", "d0", "d1", "y0", "y1", "y2") and re.search(r"[+·'*~]", rhs):
            try:
                return LT.read(rhs)
            except AcademicCoreError:
                continue
    return None


def _extract_times_ns(text: str) -> dict[str, float]:
    out: dict[str, float] = {}
    for m in _TIME_NS.finditer(text):
        raw_k = m[1].lower().replace("_", "")
        val = float(m[2].replace(",", ".")) * _TIME_SCALE_NS[(m[3] or "ns").lower()]
        if raw_k in ("tcq", "tco"):
            out["t_cq"] = val
        elif raw_k in ("tsu", "tsetup"):
            out["t_setup"] = val
        elif raw_k in ("th", "thold"):
            out["t_hold"] = val
        elif raw_k in ("tcomb", "tpd"):
            out["t_comb"] = val
        elif raw_k == "tcd":
            out["t_cd"] = val
        elif raw_k == "tskew":
            out["t_skew"] = val
    if cm := _CLK_MHZ_RE.search(text):
        val = float(cm[1].replace(",", "."))
        out["f_clk_mhz"] = val * 1000.0 if cm[2].upper() == "G" else val
    if gm := _GATE_NS_RE.search(text):
        val = float(gm[1].replace(",", "."))
        out["t_gate"] = val * 1e-3 if gm[2].lower() == "ps" else val
    # Parámetros de memoria, Amdahl, ADC/DAC y Hamming desde texto libre
    if m := re.search(r"(\d+)\s*palabras?", text, re.I):
        out["N_words"] = float(m[1])
    if m := re.search(r"de\s+(\d{1,2})\s*bits?\b", text, re.I):
        out["word_bits"] = float(m[1])
        out["N_bits"] = float(m[1])
    if m := re.search(r"(\d+(?:[.,]\d+)?)\s*%\s*paralel", text, re.I):
        out["p_par"] = float(m[1].replace(",", ".")) / 100.0
    if m := re.search(r"(\d+)\s*n[uú]cleos?", text, re.I):
        out["N_cores"] = float(m[1])
    if m := re.search(r"V_?ref\s*=\s*(\d+(?:[.,]\d+)?)\s*V?", text, re.I):
        out["V_ref"] = float(m[1].replace(",", "."))
    if m := re.search(r"(\d+)\s*bits?\s+de\s+datos", text, re.I):
        out["m_data"] = float(m[1])
    if m := re.search(r"f_?max\s*=\s*(\d+(?:[.,]\d+)?)\s*MHz\b", text, re.I):
        out["f_max_MHz"] = float(m[1].replace(",", "."))
    if m := re.search(r"T_?min\s*=\s*(\d+(?:[.,]\d+)?)\s*ns\b", text, re.I):
        out["T_min"] = float(m[1].replace(",", "."))
    # Caché, paginación, CDC y potencia CMOS
    if m := re.search(r"cach[eé]\s+de\s+(\d+)\s*(KiB|KB|MiB|MB|B)\b", text, re.I):
        sc = {"b": 1.0, "kb": 1024.0, "kib": 1024.0, "mb": 1048576.0, "mib": 1048576.0}[m[2].lower()]
        out["cache_bytes"] = float(m[1]) * sc
    if m := re.search(r"bloques?\s+de\s+(\d+)\s*B\b", text, re.I):
        out["block_bytes"] = float(m[1])
    if m := re.search(r"asociatividad\s*(?:de|=)?\s*(\d+)|(\d+)[-\s]?v[ií]as", text, re.I):
        out["assoc"] = float(m[1] or m[2])
    if m := re.search(r"direcciones?\s+(?:f[ií]sicas?\s+)?de\s+(\d+)\s*bits?", text, re.I):
        out["addr_total_bits"] = float(m[1])
    if m := re.search(r"direcciones?\s+virtuales?\s+de\s+(\d+)\s*bits?", text, re.I):
        out["vaddr_bits"] = float(m[1])
    if m := re.search(r"p[aá]ginas?\s+de\s+(\d+)\s*(KiB|KB|B)\b", text, re.I):
        sc = {"b": 1.0, "kb": 1024.0, "kib": 1024.0}[m[2].lower()]
        out["page_bytes"] = float(m[1]) * sc
    if m := re.search(r"t_?hit\s*=\s*(\d+(?:[.,]\d+)?)", text, re.I):
        out["t_hit"] = float(m[1].replace(",", "."))
    if m := re.search(r"(?:tasa\s+de\s+fallos?|miss_?rate)\s*(?:de|=)?\s*(\d+(?:[.,]\d+)?)\s*(%?)", text, re.I):
        v = float(m[1].replace(",", "."))
        out["miss_rate"] = v / 100.0 if m[2] == "%" else v
    if m := re.search(r"(?:penalizaci[oó]n|miss_?penalty)\s*(?:de|=)?\s*(\d+(?:[.,]\d+)?)", text, re.I):
        out["miss_penalty"] = float(m[1].replace(",", "."))
    if m := re.search(r"(?:α|alpha)\s*=\s*(\d+(?:[.,]\d+)?)", text, re.I):
        out["alpha_sw"] = float(m[1].replace(",", "."))
    if m := re.search(r"C_?L\s*=\s*(\d+(?:[.,]\d+)?)\s*([pnuµμm]?)F\b", text, re.I):
        sc = {"": 1.0, "m": 1e-3, "u": 1e-6, "µ": 1e-6, "μ": 1e-6, "n": 1e-9, "p": 1e-12}[m[2]]
        out["C_load_F"] = float(m[1].replace(",", ".")) * sc
    if m := re.search(r"V_?DD\s*=\s*(\d+(?:[.,]\d+)?)\s*V\b", text, re.I):
        out["V_dd"] = float(m[1].replace(",", "."))
    if m := re.search(r"I_?leak\s*=\s*(\d+(?:[.,]\d+)?)\s*([nuµμm]?)A\b", text, re.I):
        sc = {"": 1.0, "m": 1e-3, "u": 1e-6, "µ": 1e-6, "μ": 1e-6, "n": 1e-9}[m[2]]
        out["I_leak_A"] = float(m[1].replace(",", ".")) * sc
    if "f_clk_mhz" in out:
        out["f_clk_hz"] = out["f_clk_mhz"] * 1e6
    return out


def _solve_digital_deductive_part(asks: str, ctx: dict[str, float], label: str, inherited: tuple[str, ...]) -> ExamPartResult | None:
    low = asks.lower()
    targets: list[str] = []
    if re.search(r"bits?\s+de\s+direcci[oó]n|n_?addr", low):
        targets.append("addr_bits")
    if re.search(r"capacidad.*kib|\bkib\b", low):
        targets.append("mem_KiB")
    if re.search(r"amdahl|aceleraci[oó]n|speedup", low):
        targets.append("S_amdahl")
    if re.search(r"\blsb\b|resoluci[oó]n.*(?:adc|dac)", low):
        targets.append("LSB_V")
    if re.search(r"hamming|bits?\s+de\s+paridad", low):
        targets.append("r_hamming")
    if re.search(r"\btag\b|etiqueta", low):
        targets.append("tag_bits")
    if re.search(r"bits?\s+de\s+[ií]ndice|\bindex\b", low):
        targets.append("index_bits")
    if re.search(r"bits?\s+de\s+offset|desplazamiento\s+de\s+bloque", low):
        targets.append("offset_bits")
    if re.search(r"\bamat\b|tiempo\s+medio\s+de\s+acceso", low):
        targets.append("AMAT")
    if re.search(r"\bvpn\b|p[aá]gina\s+virtual", low):
        targets.append("vpn_bits")
    if re.search(r"entradas?\s+de\s+(?:la\s+)?tabla\s+de\s+p[aá]ginas", low):
        targets.append("pt_entries")
    if re.search(r"potencia\s+din[aá]mica", low):
        targets.append("P_dyn_W")
    if re.search(r"potencia\s+est[aá]tica", low):
        targets.append("P_stat_W")
    if re.search(r"potencia\s+total.*cmos|consumo\s+total", low):
        targets.append("P_cmos_W")
    if not targets:
        if re.search(r"retardo\s+combinacional|t_?comb", low) and "t_comb" not in ctx:
            targets.append("t_comb")
        if re.search(r"n[uú]mero\s+de\s+n[uú]cleos|n_?cores", low) and "N_cores" not in ctx:
            targets.append("N_cores")
        if re.search(r"tensi[oó]n\s+de\s+referencia|v_?ref", low) and "V_ref" not in ctx:
            targets.append("V_ref")
    if not targets:
        return None
    src = f"apartado {label})" if label else "motor"
    ded = deduce(ctx, targets, _TIMING_LAWS, part_source=src)
    if ded.missing or not ded.steps:
        return None
    for q in ded.quantities:
        if isinstance(q.value, (int, float)):
            ctx[q.key] = float(q.value)
    summary = "; ".join(f"{q.label} = {q.formatted()}" for q in ded.quantities if q.key in ded.reached)
    return ExamPartResult(
        label=label, asks=asks, solved=True, domain="digital",
        summary=summary, values=ded.quantities, steps=ded.steps, inherited=inherited,
    )


def _solve_timing_part(asks: str, times: dict[str, float], label: str, inherited: tuple[str, ...]) -> ExamPartResult | None:
    low = asks.lower()
    if not re.search(r"f_?max|frecuencia\s+m[aá]xima|per[ií]odo|t_?min|setup|hold|margen|temporizaci[oó]n|retardo\s+combinacional|niveles?\s+l[oó]gic", low):
        return None
    # Modo inverso / presupuesto temporal multi-salto: f_clk -> T_clk -> t_comb_max -> niveles máximos
    if "f_clk_mhz" in times and all(k in times for k in ("t_cq", "t_setup")) and re.search(r"per[ií]odo|retardo\s+combinacional|niveles?\s+l[oó]gic", low):
        known = dict(times)
        known.setdefault("t_skew", 0.0)
        targets: list[str] = []
        if re.search(r"per[ií]odo", low):
            targets.append("T_clk")
        if re.search(r"retardo\s+combinacional", low):
            targets.append("t_comb_max")
        if re.search(r"niveles?", low):
            targets.append("max_levels")
        if targets:
            src = f"apartado {label})" if label else "motor"
            ded = deduce(known, targets, _TIMING_LAWS, part_source=src)
            if not ded.missing and ded.steps:
                summary = "; ".join(f"{q.label} = {q.formatted()}" for q in ded.quantities if q.key in ded.reached)
                return ExamPartResult(
                    label=label, asks=asks, solved=True, domain="digital",
                    summary=summary, values=ded.quantities, steps=ded.steps, inherited=inherited,
                )
    if not all(k in times for k in ("t_cq", "t_comb", "t_setup")):
        return None

    t_cq, t_comb, t_su = times["t_cq"], times["t_comb"], times["t_setup"]
    t_skew = times.get("t_skew", 0.0)
    t_min_ns = t_cq + t_comb + t_su + t_skew
    if t_min_ns <= 0:
        return None
    f_max_mhz = 1000.0 / t_min_ns
    src = f"apartado {label})" if label else "motor"

    steps = [
        ExamStep(
            title="Período mínimo de reloj (camino crítico)",
            formula="T_min = t_cq + t_comb + t_setup + t_skew",
            substitution=f"{t_cq:g} + {t_comb:g} + {t_su:g} + {t_skew:g} ns",
            result=f"T_min = {t_min_ns:.4g} ns",
            source="cálculo previo" if re.search(r"f_?max|frecuencia", low) else src,
        ),
        ExamStep(
            title="Frecuencia máxima de reloj",
            formula="f_max = 1 / T_min",
            substitution=f"1 / ({t_min_ns:.4g} ns)",
            result=f"f_max = {f_max_mhz:.4g} MHz",
            source=src,
        ),
    ]
    qs = [
        ExamQuantity("T_min", "T_min", t_min_ns, "ns", source="cálculo previo"),
        ExamQuantity("f_max", "f_max", f_max_mhz, "MHz", source=src),
    ]
    if "t_hold" in times:
        t_cd = times.get("t_cd", t_comb)
        margin = t_cq + t_cd - times["t_hold"] - t_skew
        ok = margin >= 0
        steps.append(ExamStep(
            title="Comprobación de tiempo de mantenimiento (hold)",
            formula="t_cq + t_cd − t_hold − t_skew ≥ 0",
            substitution=f"{t_cq:g} + {t_cd:g} − {times['t_hold']:g} − {t_skew:g} = {margin:.4g} ns",
            result="Cumple hold" if ok else "Violación de hold",
            source=src,
        ))
        qs.append(ExamQuantity("hold_margin", "Margen hold", margin, "ns", source=src))

    summary = "; ".join(f"{q.label} = {q.formatted()}" for q in qs)
    return ExamPartResult(
        label=label, asks=asks, solved=True, domain="digital",
        summary=summary, values=tuple(qs), steps=tuple(steps), inherited=inherited,
    )


def _solve_boolean_part(asks: str, table: LT.Table, label: str, inherited: tuple[str, ...]) -> ExamPartResult | None:
    low = asks.lower()
    if not re.search(r"tabla|can[oó]nic|minterm|maxterm|sop|pos|suma de productos|producto de sumas|minim|simplif|karnaugh|riesgo|glitch|azares?|est[aá]tic|nand|nor", low):
        return None
    study = LT.study(table)
    src = f"apartado {label})" if label else "motor"
    steps: list[ExamStep] = [
        ExamStep(
            title="Tabla de verdad y forma canónica",
            formula=f"Variables: {', '.join(table.names)}",
            result=f"{study.sigma} · {study.pi}".strip(" ·"),
            source="cálculo previo",
        )
    ]
    qs: list[ExamQuantity] = [
        ExamQuantity("sigma", "Minterms", study.sigma, source="cálculo previo"),
        ExamQuantity("pi", "Maxterms", study.pi, source="cálculo previo"),
    ]

    want_sop = bool(re.search(r"\bsop\b|suma de productos|\bnand\b", low))
    want_pos = bool(re.search(r"\bpos\b|producto de sumas|\bnor\b", low))
    want_hazards = bool(re.search(r"riesgo|glitch|azar", low))
    form_keys = []
    if want_sop or not want_pos:
        form_keys.append("sop")
    if want_pos and "pos" in study.forms:
        form_keys.append("pos")

    for fk in form_keys:
        form = study.forms.get(fk)
        if form and form.answers:
            ans = form.answers[0]
            steps.append(ExamStep(
                title=f"Minimización exacta ({fk.upper()} — Quine-McCluskey + Petrick)",
                formula=form.seal,
                result=f"F = {ans.text} ({len(ans.groups)} términos, {ans.literals} literales)",
                source=src,
            ))
            qs.append(ExamQuantity(fk, f"Mínima {fk.upper()}", ans.text, source=src))
            if want_hazards and fk == form_keys[0]:
                glitches = form.glitches[0] if form.glitches else ()
                cures = form.cures[0] if form.cures else ()
                g_txt = f"{len(glitches)} riesgo(s) estático(s)" if glitches else "Sin riesgos estáticos"
                if cures:
                    g_txt += f"; término(s) de consenso: {', '.join(str(c) for c in cures)}"
                steps.append(ExamStep(title="Análisis de riesgos estáticos", result=g_txt, source=src))
                qs.append(ExamQuantity("hazards", "Riesgos estáticos", g_txt, source=src))

    summary = "; ".join(f"{q.label} = {q.formatted()}" for q in qs[2:] or qs)
    return ExamPartResult(
        label=label, asks=asks, solved=True, domain="digital",
        summary=summary, values=tuple(qs), steps=tuple(steps), inherited=inherited,
    )


_FSM_TRANS_RE = re.compile(
    r"\b([A-Za-z]\w*)\s*(?:--\s*([01])(?:/([01]))?\s*-->|,\s*([01])\s*->)\s*([A-Za-z]\w*)(?:/([01]))?",
)


def _build_sequence_detector_fsm(pattern: str, overlapping: bool = True) -> tuple[list[str], dict[tuple[str, str], tuple[str, str | None]]]:
    """Construye el autómata Mealy mínimo exacto para detectar ``pattern`` (con o sin solapamiento)."""
    n = len(pattern)
    states = [f"S{i}" for i in range(n)]
    trans: dict[tuple[str, str], tuple[str, str | None]] = {}
    for i in range(n):
        prefix = pattern[:i]
        for bit in ("0", "1"):
            cand = prefix + bit
            if cand == pattern:
                # Match completo: salida 1; si solapa, ir al mayor sufijo propio que sea prefijo de pattern
                nxt_len = 0
                if overlapping:
                    for k in range(n - 1, 0, -1):
                        if cand.endswith(pattern[:k]):
                            nxt_len = k
                            break
                trans[(f"S{i}", bit)] = (f"S{nxt_len}", "1")
            else:
                nxt_len = 0
                for k in range(min(len(cand), n - 1), 0, -1):
                    if cand.endswith(pattern[:k]):
                        nxt_len = k
                        break
                trans[(f"S{i}", bit)] = (f"S{nxt_len}", "0")
    return states, trans


def _minimize_fsm_states(
    states: list[str], transitions: dict[tuple[str, str], tuple[str, str | None]],
) -> int:
    """Minimización exacta por partición de equivalencia de Moore (estados alcanzables y equivalentes)."""
    reachable: list[str] = []
    queue = [states[0]]
    seen = {states[0]}
    while queue:
        cur = queue.pop(0)
        reachable.append(cur)
        for inp in ("0", "1"):
            nxt = transitions.get((cur, inp))
            if nxt and nxt[0] not in seen:
                seen.add(nxt[0])
                queue.append(nxt[0])
    part: dict[str, int] = {}
    sig_map: dict[tuple, int] = {}
    for st in reachable:
        sig = tuple(transitions.get((st, b), ("", None))[1] for b in ("0", "1"))
        if sig not in sig_map:
            sig_map[sig] = len(sig_map)
        part[st] = sig_map[sig]
    while True:
        new_part: dict[str, int] = {}
        new_map: dict[tuple, int] = {}
        for st in reachable:
            sig = (part[st],) + tuple(part.get(transitions.get((st, b), ("", None))[0], -1) for b in ("0", "1"))
            if sig not in new_map:
                new_map[sig] = len(new_map)
            new_part[st] = new_map[sig]
        if len(new_map) == len(sig_map):
            return len(new_map)
        part, sig_map = new_part, new_map


def _solve_fsm_prose_part(asks: str, full_text: str, label: str, inherited: tuple[str, ...]) -> ExamPartResult | None:
    """Analiza y simula una máquina de estados finitos (FSM Mealy/Moore) desde transiciones o descripción verbal."""
    low = asks.lower()
    full_low = full_text.lower()
    if not re.search(r"\bfsm\b|m[aá]quina\s+de\s+estados|biestables|secuencia\s+de\s+estados|salida\s+para\s+la\s+entrada|simula|detector\s+de\s+(?:la\s+)?secuencia|contador\s+(?:ascendente|descendente|binario|m[oó]d)|paridad|divisible\s+por|m[uú]ltiplo\s+de", low):
        return None
    transitions: dict[tuple[str, str], tuple[str, str | None]] = {}
    states_order: list[str] = []
    for m in _FSM_TRANS_RE.finditer(full_text):
        st_from = m[1]
        inp = m[2] or m[4]
        out_bit = m[3] or m[6]
        st_to = m[5]
        if st_from not in states_order:
            states_order.append(st_from)
        if st_to not in states_order:
            states_order.append(st_to)
        transitions[(st_from, inp)] = (st_to, out_bit)

    # Transiciones descritas en prosa española: "en S0 si x=1 pasa a S1 con salida 0"
    if len(transitions) < 2:
        prose_re = re.compile(
            r"(?:en|desde)\s+([A-Za-z]\w*)\s+(?:si\s+x\s*=\s*|con\s+(?:entrada\s+)?x?\s*=?\s*)([01])\s+"
            r"(?:pasa|va|transita)\s+a\s+([A-Za-z]\w*)(?:\s+con\s+salida\s+([01]))?",
            re.I,
        )
        for pm in prose_re.finditer(full_text):
            st_from, inp, st_to, out_bit = pm[1], pm[2], pm[3], pm[4]
            if st_from not in states_order:
                states_order.append(st_from)
            if st_to not in states_order:
                states_order.append(st_to)
            transitions[(st_from, inp)] = (st_to, out_bit)

    # Síntesis verbal automática cuando no hay transiciones explícitas:
    if len(transitions) < 2:
        if det_m := re.search(r"detector\s+de\s+(?:la\s+)?secuencia\s+([01]{2,8})", full_text, re.I):
            pat = det_m[1]
            overlapping = not bool(re.search(r"sin\s+solapamiento|no\s+solapad", full_low))
            states_order, transitions = _build_sequence_detector_fsm(pat, overlapping=overlapping)
        elif re.search(r"(?:detector|comprobador)\s+de\s+paridad", full_low):
            odd = bool(re.search(r"impar", full_low))
            states_order = ["PAR", "IMPAR"]
            transitions = {
                ("PAR", "0"): ("PAR", "0" if odd else "1"),
                ("PAR", "1"): ("IMPAR", "1" if odd else "0"),
                ("IMPAR", "0"): ("IMPAR", "1" if odd else "0"),
                ("IMPAR", "1"): ("PAR", "0" if odd else "1"),
            }
        elif div_m := re.search(r"(?:m[uú]ltiplo\s+de|divisible\s+(?:por|entre))\s*(\d+)", full_low):
            k_div = int(div_m[1])
            if 2 <= k_div <= 16:
                states_order = [f"R{r}" for r in range(k_div)]
                for r in range(k_div):
                    for b in ("0", "1"):
                        nr = (2 * r + int(b)) % k_div
                        transitions[(f"R{r}", b)] = (f"R{nr}", "1" if nr == 0 else "0")
        elif cnt_m := re.search(r"contador\s+(?:(?:ascendente/descendente|up[- /]?down|binario)\s+)?m[oó]d(?:ulo)?\s*[- ]?(\d+)", full_text, re.I):
            mod_n = int(cnt_m[1])
            up_down = bool(re.search(r"ascendente/descendente|up[- /]?down", full_low))
            if 2 <= mod_n <= 64:
                states_order = [f"S{i}" for i in range(mod_n)]
                for i in range(mod_n):
                    transitions[(f"S{i}", "1")] = (f"S{(i + 1) % mod_n}", None)
                    transitions[(f"S{i}", "0")] = (f"S{(i - 1) % mod_n}" if up_down else f"S{i}", None)
    if len(transitions) < 2:
        return None

    n_states = len(states_order)
    n_ff = max(1, math.ceil(math.log2(n_states)))
    has_trans_out = any(v[1] is not None for v in transitions.values())
    fsm_kind = "Mealy" if has_trans_out else "Moore"
    src = f"apartado {label})" if label else "motor"

    steps: list[ExamStep] = [
        ExamStep(
            title=f"Estructura de la FSM ({fsm_kind})",
            formula="N_FF = ⌈log₂(N_estados)⌉",
            result=f"{n_states} estados ({', '.join(states_order)}), mínimo {n_ff} biestable(s)",
            source="cálculo previo" if re.search(r"entrada\s+[01]{2,}|secuencia|simula", low) else src,
        ),
    ]
    qs: list[ExamQuantity] = [
        ExamQuantity("fsm_states", "Número de estados", float(n_states), source=src),
        ExamQuantity("fsm_ff", "Biestables mínimos", float(n_ff), "FF", source=src),
        ExamQuantity("fsm_type", "Tipo de FSM", fsm_kind, source=src),
    ]

    if seq_m := re.search(r"(?:entrada|secuencia)\s*(?:de\s+bits\s*)?(?:x\s*=\s*)?([01]{2,})", asks, re.I):
        seq = seq_m[1]
        cur = states_order[0]
        trace = [cur]
        outs: list[str] = []
        for bit in seq:
            nxt = transitions.get((cur, bit))
            if nxt is None:
                return None
            cur, ob = nxt
            trace.append(cur)
            if ob is not None:
                outs.append(ob)
        trace_str = " → ".join(trace)
        out_str = "".join(outs)
        steps.append(ExamStep(
            title=f"Simulación FSM para entrada {seq}",
            formula=f"Inicio en {states_order[0]}",
            result=f"Estados: {trace_str}" + (f"; Salida: {out_str}" if out_str else ""),
            source=src,
        ))
        qs.append(ExamQuantity("fsm_trace", "Secuencia de estados", trace_str, source=src))
        if out_str:
            qs.append(ExamQuantity("fsm_out", "Secuencia de salida", out_str, source=src))

    if re.search(r"minimiz|equivalen|reduc", low):
        n_min = _minimize_fsm_states(states_order, transitions)
        steps.append(ExamStep(
            title="Minimización exacta de estados (partición de equivalencia)",
            formula="Refinamiento de clases de equivalencia sobre estados alcanzables",
            result=f"{n_states} estados → {n_min} estados mínimos",
            source=src,
        ))
        qs.append(ExamQuantity("fsm_min_states", "Estados mínimos", float(n_min), source=src))

    summary = "; ".join(f"{q.label} = {q.formatted()}" for q in qs[-2:] if qs)
    return ExamPartResult(
        label=label, asks=asks, solved=True, domain="digital",
        summary=summary, values=tuple(qs), steps=tuple(steps), inherited=inherited,
    )


def solve_exam_digital(text: str) -> ExamSolution:
    """Resuelve un ejercicio de Lógica digital (uno o varios apartados encadenados) con traza paso a paso."""
    stem, found_parts = split_exam_parts(text)
    ctx_table = _extract_table(stem or text)
    ctx_times = _extract_times_ns(stem or text)
    inherited_notes: list[str] = []
    if ctx_table is not None:
        inherited_notes.append(f"Tabla {', '.join(ctx_table.names)}")

    results: list[ExamPartResult] = []
    for p in found_parts:
        local_table = _extract_table(p.asks)
        if local_table is not None:
            ctx_table = local_table
        ctx_times.update(_extract_times_ns(p.asks))
        inh = tuple(inherited_notes)

        res = (
            _solve_fsm_prose_part(p.asks, p.text, p.label, inh)
            or _solve_timing_part(p.asks, ctx_times, p.label, inh)
            or _solve_digital_deductive_part(p.asks, ctx_times, p.label, inh)
        )
        if res is None and ctx_table is not None:
            res = _solve_boolean_part(p.asks, ctx_table, p.label, inh)
        if res is None:
            # Respaldo: statement_logic -> logic_calcs
            for cand in (p.asks, p.text):
                entries = list(SL.digital(cand))
                if not entries:
                    continue
                target = entries[0].go
                if target.startswith("tell:digital|"):
                    tool, raw_vals = json.loads(target.removeprefix("tell:digital|"))
                    out = LC.run(tool, json.loads(raw_vals))
                    if not out.error:
                        src = f"apartado {p.label})" if p.label else "motor"
                        vals = getattr(out, "values", ()) or ()
                        qs = tuple(
                            ExamQuantity(f"r_{i}", str(r.get("name") or r.get("label") or tool), str(r.get("value") or ""), source=src)
                            for i, r in enumerate(vals[:6]) if isinstance(r, dict)
                        )
                        if not qs and getattr(out, "headline", ""):
                            qs = (ExamQuantity("headline", tool, str(out.headline), source=src),)
                        if qs:
                            steps = tuple(ExamStep(title=tool, result=f"{q.label} = {q.formatted()}", source=src) for q in qs)
                            res = ExamPartResult(
                                label=p.label, asks=p.asks, solved=True, domain="digital",
                                summary="; ".join(f"{q.label} = {q.formatted()}" for q in qs[:3]),
                                values=qs, steps=steps, inherited=inh,
                            )
                            break
        if res is None:
            res = ExamPartResult(
                label=p.label, asks=p.asks, solved=False, domain="digital",
                inherited=inh, error="No se pudo resolver este apartado en el motor de Lógica digital.",
            )
        else:
            for q in res.values[:3]:
                inherited_notes.append(f"{q.label} = {q.formatted()}")
        results.append(res)

    return ExamSolution("digital", tuple(results))


__all__ = ["solve_exam_digital"]
