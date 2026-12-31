# SPDX-License-Identifier: MIT
"""Resolución tipo examen para Señales y Sistemas: cálculos previos y apartados a) -> b) -> c).

Usa los motores reales de ``application.discrete_system`` y ``application.sampling_study``
(junto a ``statement_signals``). Propaga el sistema discreto (y[n], h[n], H(z)) y los
parámetros de muestreo entre apartados. Si un apartado no se puede resolver, falla cerrado.
"""

from __future__ import annotations

import math
import re

from academic_core.application import discrete_system as DS
from academic_core.application import sampling_study as SS
from academic_core.application.deductive_chain import Law, deduce
from academic_core.application.exam_laws_advanced import SIGNALS_LAWS_ADVANCED
from academic_core.application.exam_laws_control_dsp import CONTROL_DSP_LAWS
from academic_core.application.exam_laws_extended import SIGNALS_LAWS_EXTENDED
from academic_core.application.exam_laws_info_comm_comp import INFO_COMM_COMP_LAWS
from academic_core.application.exam_laws_wave2 import MIXED_LAWS_WAVE2
from academic_core.application.exam_solver import (
    ExamPartResult,
    ExamQuantity,
    ExamSolution,
    ExamStep,
    split_exam_parts,
)

_SIGNALS_LAWS: tuple[Law, ...] = (
    Law("f_nyq", "Frecuencia mínima de Nyquist", ("f_max_hz",), "f_nyq_hz", "f_Nyquist", "Hz", "f_N = 2 · f_max",
        lambda s: 2.0 * s["f_max_hz"] if s["f_max_hz"] > 0 else None),
    Law("sqnr_pcm", "Relación señal a ruido de cuantificación (SQNR)", ("n_bits",), "SQNR_dB", "SQNR", "dB", "SQNR = 6,02·N + 1,76 dB",
        lambda s: 6.02 * s["n_bits"] + 1.76 if s["n_bits"] >= 1 else None),
    Law("rb_from_fm", "Tasa de bits (con f_m dada)", ("f_m_hz", "n_bits", "channels"), "R_b_bps", "R_b", "bps", "R_b = f_m · N_bits · canales",
        lambda s: s["f_m_hz"] * s["n_bits"] * s["channels"] if s["f_m_hz"] > 0 else None),
    Law("rb_from_nyq", "Tasa de bits (a frecuencia de Nyquist)", ("f_nyq_hz", "n_bits", "channels"), "R_b_bps", "R_b", "bps", "R_b = f_N · N_bits · canales",
        lambda s: s["f_nyq_hz"] * s["n_bits"] * s["channels"] if "f_m_hz" not in s and s["f_nyq_hz"] > 0 else None),
    Law("snr_lin", "SNR en escala lineal", ("SNR_dB",), "SNR_lin", "SNR (lineal)", "", "SNR = 10^(SNR_dB / 10)",
        lambda s: 10.0 ** (s["SNR_dB"] / 10.0)),
    Law("shannon_B_min", "Ancho de banda mínimo de canal (Shannon)", ("R_b_bps", "SNR_lin"), "B_min_hz", "B_min", "Hz", "B_min = R_b / log2(1 + SNR)",
        lambda s: s["R_b_bps"] / math.log2(1.0 + s["SNR_lin"]) if s["SNR_lin"] > 0 else None),
    Law("shannon_C", "Capacidad de canal de Shannon", ("B_chan_hz", "SNR_lin"), "C_bps", "Capacidad C", "bps", "C = B · log2(1 + SNR)",
        lambda s: s["B_chan_hz"] * math.log2(1.0 + s["SNR_lin"]) if s["B_chan_hz"] > 0 and s["SNR_lin"] > 0 else None),
    # Análisis espectral DFT (SST Control 2)
    Law("dft_df", "Resolución en frecuencia de la DFT", ("f_m_hz", "N_dft"), "df_hz", "Δf", "Hz", "Δf = f_m / N",
        lambda s: s["f_m_hz"] / s["N_dft"] if s["N_dft"] > 0 and s["f_m_hz"] > 0 else None),
    Law("dft_F_norm", "Frecuencia digital normalizada del índice k", ("k_bin", "N_dft"), "F_norm", "F_k", "", "F_k = k / N",
        lambda s: s["k_bin"] / s["N_dft"] if s["N_dft"] > 0 else None),
    Law("dft_f_analog", "Frecuencia analógica correspondiente al pico k", ("F_norm", "f_m_hz"), "f_k_hz", "f_k", "Hz", "f_k = F_k · f_m",
        lambda s: s["F_norm"] * s["f_m_hz"] if s["f_m_hz"] > 0 else None),
) + SIGNALS_LAWS_EXTENDED + SIGNALS_LAWS_ADVANCED + CONTROL_DSP_LAWS[15:] + INFO_COMM_COMP_LAWS[:7] + tuple(l for l in MIXED_LAWS_WAVE2 if l.id in ("fir_order", "fir_gd", "am_Ptot", "fm_carson"))
_SNR_DB_RE = re.compile(r"\bSNR\s*(?:de|=)?\s*([-+]?\d+(?:[.,]\d+)?)\s*dB\b", re.I)
_NDFT_RE = re.compile(r"\bN\s*=\s*(\d+)\b")
_KBIN_RE = re.compile(r"\bk_?[a-z0-9]?\s*=\s*(\d+)\b")

_SYS_RE = re.compile(r"((?:y\[n\]|h\[n\]|H\(z\))\s*=\s*(?:\.(?=\d)|[^.;?\n])+)")
_INP_RE = re.compile(r"(x\[n\]\s*=\s*(?:\.(?=\d)|[^.;?\n])+)")
_HZ_RE = re.compile(r"(\d+(?:[.,]\d+)?)\s*([kKM]?)[hH][zZ]\b")
_BITS_RE = re.compile(r"\b(\d{1,2})\s*bits?\b", re.I)
_CHAN_RE = re.compile(r"\b(\d{1,2})\s*canal(?:es)?\b|\b(est[eé]reo|mono)\b", re.I)
_HZ_SCALE = {"": 1.0, "k": 1e3, "K": 1e3, "M": 1e6}


def _fmt_hz(hz: float) -> tuple[float, str]:
    if hz >= 1e6:
        return hz / 1e6, "MHz"
    if hz >= 1e3:
        return hz / 1e3, "kHz"
    return hz, "Hz"


def _solve_discrete_part(asks: str, sys_expr: str, label: str, inherited: tuple[str, ...]) -> ExamPartResult | None:
    low = asks.lower()
    im = _INP_RE.search(asks)
    inp_expr = im[1].split("=", 1)[1].strip() if im else ""
    st = DS.study(sys_expr, inp_expr)
    if st.error:
        return None

    src = f"apartado {label})" if label else "motor"
    steps: list[ExamStep] = []
    qs: list[ExamQuantity] = []

    props = {p["name"]: p for p in st.properties}
    # Paso previo siempre disponible: función de transferencia / polos y propiedades
    if st.formulas:
        hz_txt = "; ".join(f"{f['name']}: {f['text']}" for f in st.formulas[:2] if isinstance(f, dict) and f.get("text"))
        if hz_txt:
            steps.append(ExamStep(title="Representación del sistema", formula=sys_expr, result=hz_txt, source="cálculo previo"))

    if re.search(r"estab|bibo|causal|lineal|invariante|fase|polo|cero|h\(z\)|transferencia|propiedad", low):
        for name in ("Linealidad", "Invariancia", "Causalidad", "Estabilidad"):
            if name in props:
                p = props[name]
                steps.append(ExamStep(title=name, substitution=p.get("why", ""), result=p.get("answer", ""), source=src))
                qs.append(ExamQuantity(name.lower(), name, p.get("answer", ""), source=src))

    if re.search(r"impuls|h\[n\]|respuesta al impulso", low):
        h_lines = st.plots.get("h") or []
        if h_lines:
            h0 = h_lines[0]
            pairs = [f"h[{int(round(n))}]={v:.4g}" for n, v in list(zip(h0.x, h0.y))[:6]]
            h_txt = ", ".join(pairs)
            steps.append(ExamStep(title="Respuesta impulsional h[n]", formula=sys_expr, result=h_txt, source=src))
            qs.append(ExamQuantity("h_n", "h[n] (primeras muestras)", h_txt, source=src))

    if re.search(r"frecuenc|m[oó]dulo|ganancia|h\(e|dc|continua|nyquist|bode|filtro|paso", low):
        size_lines = st.plots.get("size") or []
        if size_lines:
            sl = size_lines[0]
            i0 = min(range(len(sl.x)), key=lambda i: abs(sl.x[i]))
            ipi = min(range(len(sl.x)), key=lambda i: abs(sl.x[i] - math.pi))
            g0, gpi = sl.y[i0], sl.y[ipi]
            steps.append(ExamStep(
                title="Respuesta en frecuencia |H(e^{jω})|",
                formula="Evaluación en ω = 0 (DC) y ω = π (Nyquist)",
                result=f"|H(e^j0)| = {g0:.4g}, |H(e^jπ)| = {gpi:.4g}",
                source=src,
            ))
            qs.append(ExamQuantity("H_dc", "|H(e^j0)|", g0, source=src))
            qs.append(ExamQuantity("H_nyq", "|H(e^jπ)|", gpi, source=src))

    if inp_expr and not st.output_error:
        out_txt = "; ".join(str(x) for x in st.output[:3]) if st.output else "Salida calculada"
        steps.append(ExamStep(title=f"Salida para x[n] = {inp_expr}", formula=sys_expr, result=out_txt, source=src))
        qs.append(ExamQuantity("y_n", "Salida y[n]", out_txt, source=src))

    if not qs:
        # Si no coincidió una pregunta específica pero sí hay estudio válido, devolver propiedades + H(0)
        for name in ("Causalidad", "Estabilidad"):
            if name in props:
                qs.append(ExamQuantity(name.lower(), name, props[name].get("answer", ""), source=src))
                steps.append(ExamStep(title=name, substitution=props[name].get("why", ""), result=props[name].get("answer", ""), source=src))

    if not qs:
        return None
    summary = "; ".join(f"{q.label} = {q.formatted()}" for q in qs[:4])
    return ExamPartResult(
        label=label, asks=asks, solved=True, domain="signals",
        summary=summary, values=tuple(qs), steps=tuple(steps), inherited=inherited,
    )


def _solve_sampling_part(asks: str, ctx: dict[str, float], label: str, inherited: tuple[str, ...]) -> ExamPartResult | None:
    low = asks.lower()
    if not re.search(r"nyquist|muestre|alias|bit ?rate|tasa de bits|bits por segundo|bps|frecuencia m[ií]nima|sqnr|cuantific|shannon|capacidad|ancho de banda m[ií]nimo|resoluci[oó]n|dft|frecuencia\s+(?:normalizada|anal[oó]gica)|pico", low):
        return None

    # Si pide SQNR, Shannon, DFT o varias magnitudes encadenadas, usar el motor deductivo
    targets: list[str] = []
    if re.search(r"nyquist|frecuencia\s+m[ií]nima", low):
        targets.append("f_nyq_hz")
    if re.search(r"sqnr|cuantific", low):
        targets.append("SQNR_dB")
    if re.search(r"bit ?rate|tasa\s+de\s+bits|bits\s+por\s+segundo|\bbps\b", low):
        targets.append("R_b_bps")
    if re.search(r"ancho\s+de\s+banda\s+m[ií]nimo|shannon", low) and not re.search(r"capacidad", low):
        targets.append("B_min_hz")
    if re.search(r"capacidad", low):
        targets.append("C_bps")
    if re.search(r"resoluci[oó]n", low):
        targets.append("df_hz")
    if re.search(r"frecuencia\s+normalizada", low):
        targets.append("F_norm")
    if re.search(r"frecuencia\s+anal[oó]gica|en\s+hz\b", low) and "k_bin" in ctx:
        targets.append("f_k_hz")

    if targets and (len(targets) >= 2 or any(t in ("SQNR_dB", "B_min_hz", "C_bps", "df_hz", "F_norm", "f_k_hz") for t in targets)) and not re.search(r"alias|solap", low):
        known = dict(ctx)
        known.setdefault("channels", 1.0)
        src = f"apartado {label})" if label else "motor"
        ded = deduce(known, targets, _SIGNALS_LAWS, part_source=src)
        if not ded.missing and ded.steps:
            for q in ded.quantities:
                if isinstance(q.value, (int, float)):
                    ctx[q.key] = float(q.value)
            summary = "; ".join(f"{q.label} = {q.formatted()}" for q in ded.quantities if q.key in ded.reached)
            return ExamPartResult(
                label=label, asks=asks, solved=True, domain="signals",
                summary=summary, values=ded.quantities, steps=ded.steps, inherited=inherited,
            )

    steps: list[ExamStep] = []
    qs: list[ExamQuantity] = []
    src = f"apartado {label})" if label else "motor"

    if re.search(r"nyquist|m[ií]nima", low) and "f_max_hz" in ctx:
        f_max = ctx["f_max_hz"]
        f_nyq = 2.0 * f_max
        ctx["f_nyq_hz"] = f_nyq
        val, u = _fmt_hz(f_nyq)
        steps.append(ExamStep(
            title="Frecuencia mínima de Nyquist",
            formula="f_N = 2 · f_max",
            substitution=f"2 · {f_max:g} Hz",
            result=f"f_N = {val:.4g} {u}",
            source=src,
        ))
        qs.append(ExamQuantity("f_nyq", "f_Nyquist", val, u, source=src))

    if re.search(r"alias|solap|aparec", low) and "f_max_hz" in ctx and "f_m_hz" in ctx:
        f0, fm = ctx["f_max_hz"], ctx["f_m_hz"]
        out = SS.tones(f"cos(2π·{f0:g}t)", f"{fm:g}", "Hz")
        if not out.error:
            # Frecuencia alias plegada a [0, fm/2]
            rem = f0 % fm
            alias_hz = fm - rem if rem > fm / 2.0 else rem
            val, u = _fmt_hz(alias_hz)
            steps.append(ExamStep(
                title="Plegado espectral (aliasing)",
                formula="f_alias = |f_0 − k·f_m| ∈ [0, f_m/2]",
                substitution=f"f_0 = {f0:g} Hz, f_m = {fm:g} Hz",
                result=f"f_alias = {val:.4g} {u}",
                source=src,
            ))
            qs.append(ExamQuantity("f_alias", "f_alias", val, u, source=src))

    if re.search(r"bit ?rate|tasa|bits por segundo|bps", low) and "n_bits" in ctx:
        fm = ctx.get("f_m_hz") or ctx.get("f_nyq_hz") or (2.0 * ctx["f_max_hz"] if "f_max_hz" in ctx else None)
        if fm is not None:
            if "f_m_hz" not in ctx and "f_nyq_hz" not in ctx and "f_max_hz" in ctx:
                steps.append(ExamStep(
                    title="Frecuencia mínima de muestreo (Nyquist)",
                    formula="f_m = 2 · f_max",
                    substitution=f"2 · {ctx['f_max_hz']:g} Hz",
                    result=f"f_m = {fm:g} Hz",
                    source="cálculo previo",
                ))
            ch = int(ctx.get("channels", 1))
            nb = int(ctx["n_bits"])
            rb = fm * nb * ch
            if rb >= 1e6:
                val, u = rb / 1e6, "Mbps"
            elif rb >= 1e3:
                val, u = rb / 1e3, "kbps"
            else:
                val, u = rb, "bps"
            steps.append(ExamStep(
                title="Tasa de bits (bit rate)",
                formula="R_b = f_m · N_bits · canales",
                substitution=f"{fm:g} Hz · {nb} bits · {ch}",
                result=f"R_b = {val:.4g} {u}",
                source=src,
            ))
            qs.append(ExamQuantity("R_b", "Tasa de bits", val, u, source=src))

    if not qs:
        return None
    summary = "; ".join(f"{q.label} = {q.formatted()}" for q in qs)
    return ExamPartResult(
        label=label, asks=asks, solved=True, domain="signals",
        summary=summary, values=tuple(qs), steps=tuple(steps), inherited=inherited,
    )


def _update_sampling_ctx(text: str, ctx: dict[str, float]) -> None:
    low = text.lower()
    for m in _HZ_RE.finditer(text):
        hz = float(m[1].replace(",", ".")) * _HZ_SCALE[m[2]]
        before = low[max(0, m.start() - 35):m.start()]
        if re.search(r"muestre|f_?m|f_?s", before):
            ctx["f_m_hz"] = hz
        elif "f_max_hz" not in ctx:
            ctx["f_max_hz"] = hz
        else:
            ctx["f_m_hz"] = hz
    if bm := _BITS_RE.search(text):
        ctx["n_bits"] = float(bm[1])
    if cm := _CHAN_RE.search(text):
        if cm[1]:
            ctx["channels"] = float(cm[1])
        elif cm[2]:
            ctx["channels"] = 2.0 if "est" in cm[2].lower() else 1.0
    if sm := _SNR_DB_RE.search(text):
        ctx["SNR_dB"] = float(sm[1].replace(",", "."))
    if nm := _NDFT_RE.search(text):
        ctx["N_dft"] = float(nm[1])
    if km := _KBIN_RE.search(text):
        ctx["k_bin"] = float(km[1])
    # Parámetros extendidos (Shannon B, PCM Vpp, FIR ΔF, AM Pc/m, FM Δf/fm)
    if m := re.search(r"(?:ancho\s+de\s+banda|B)\s*(?:de|=)?\s*(\d+(?:[.,]\d+)?)\s*([kKM]?)[hH][zZ]\b", text, re.I):
        ctx["B_Hz"] = float(m[1].replace(",", ".")) * _HZ_SCALE[m[2]]
        ctx["B_chan_hz"] = ctx["B_Hz"]
    if m := re.search(r"V_?pp\s*=\s*(\d+(?:[.,]\d+)?)\s*V?", text, re.I):
        ctx["V_pp"] = float(m[1].replace(",", "."))
    if "n_bits" in ctx:
        ctx["N_bits"] = ctx["n_bits"]
    if m := re.search(r"(?:ΔF|df_?norm|transici[oó]n)\s*(?:de|=)?\s*(\d+(?:[.,]\d+)?)", text, re.I):
        ctx["df_norm"] = float(m[1].replace(",", "."))
    if m := re.search(r"P_?c\s*=\s*(\d+(?:[.,]\d+)?)\s*W", text, re.I):
        ctx["P_c"] = float(m[1].replace(",", "."))
    if m := re.search(r"(?:[ií]ndice\s+m|m_?am|\bm)\s*=\s*(\d+(?:[.,]\d+)?)", text, re.I):
        if "am" in text.lower() or "P_c" in ctx:
            ctx["m_am"] = float(m[1].replace(",", "."))
    if m := re.search(r"Δf\s*=\s*(\d+(?:[.,]\d+)?)\s*([kKM]?)[hH][zZ]\b", text, re.I):
        ctx["df_fm"] = float(m[1].replace(",", ".")) * _HZ_SCALE[m[2]]
    if m := re.search(r"f_?m\s*=\s*(\d+(?:[.,]\d+)?)\s*([kKM]?)[hH][zZ]\b", text, re.I):
        ctx["fm_max"] = float(m[1].replace(",", ".")) * _HZ_SCALE[m[2]]
    # Entradas inversas para despeje bidireccional
    if m := re.search(r"\bC\s*=\s*(\d+(?:[.,]\d+)?)\s*([kKMG]?)(?:bps|b/s)\b", text, re.I):
        sc = {"": 1.0, "k": 1e3, "K": 1e3, "m": 1e6, "M": 1e6, "g": 1e9, "G": 1e9}[m[2]]
        ctx["C_bps"] = float(m[1].replace(",", ".")) * sc
    if m := re.search(r"SQNR\s*=\s*(\d+(?:[.,]\d+)?)\s*dB\b", text, re.I):
        ctx["SQNR_dB"] = float(m[1].replace(",", "."))
    if m := re.search(r"BW_?fm\s*=\s*(\d+(?:[.,]\d+)?)\s*([kKM]?)[hH][zZ]\b", text, re.I):
        ctx["BW_fm"] = float(m[1].replace(",", ".")) * _HZ_SCALE[m[2]]
    # Comunicaciones digitales: M-QAM/PSK, Eb/N0, tasa Rb
    if m := re.search(r"\b(\d+)[-\s]?(?:QAM|PSK|APSK)\b", text, re.I):
        ctx["M_mod"] = float(m[1])
    elif re.search(r"\bQPSK\b", text, re.I):
        ctx["M_mod"] = 4.0
    elif re.search(r"\bBPSK\b", text, re.I):
        ctx["M_mod"] = 2.0
    if m := re.search(r"E_?b/N_?0\s*(?:de|=)?\s*([-+]?\d+(?:[.,]\d+)?)\s*dB\b", text, re.I):
        ctx["EbN0_dB"] = float(m[1].replace(",", "."))
    if m := re.search(r"R_?b\s*=\s*(\d+(?:[.,]\d+)?)\s*([kKMG]?)(?:bps|b/s)\b", text, re.I):
        sc = {"": 1.0, "k": 1e3, "K": 1e3, "m": 1e6, "M": 1e6, "g": 1e9, "G": 1e9}[m[2]]
        ctx["Rb_bps"] = float(m[1].replace(",", ".")) * sc


def _solve_signals_extended_part(asks: str, ctx: dict[str, float], label: str, inherited: tuple[str, ...]) -> ExamPartResult | None:
    low = asks.lower()
    targets: list[str] = []
    if re.search(r"capacidad.*shannon|shannon.*capacidad|capacidad\s+c\b", low):
        targets.append("C_bps")
    if re.search(r"paso\s+de\s+cuantificaci[oó]n|Δ\b", low):
        targets.append("Delta_V")
    if re.search(r"orden\s+n|orden.*fir", low):
        targets.append("N_fir")
    if re.search(r"retardo\s+de\s+grupo|τ_?g", low):
        targets.append("tau_g")
    if re.search(r"potencia\s+total.*am|p_?am", low):
        targets.append("P_am")
    if re.search(r"carson|ancho\s+de\s+banda\s+fm|bw_?fm", low):
        targets.append("BW_fm")
    if re.search(r"\bsqnr\b", low) and not re.search(r"nyquist|tasa\s+de\s+bits|alias", low):
        targets.append("SQNR_dB")
    # Objetivos inversos (cuando piden SNR_dB, B_Hz, N_bits, df_fm, etc. a partir de la salida)
    if re.search(r"\bsnr\b.*db|relaci[oó]n\s+se[ñn]al[- ]?ruido", low) and "SNR_dB" not in ctx:
        targets.append("SNR_dB")
    if re.search(r"ancho\s+de\s+banda|\bb\b", low) and "B_Hz" not in ctx and "C_bps" in ctx:
        targets.append("B_Hz")
    if re.search(r"n[uú]mero\s+de\s+bits|\bn_?bits\b", low) and "N_bits" not in ctx:
        targets.append("N_bits")
    if re.search(r"desviaci[oó]n\s+de\s+frecuencia|Δf", low) and "df_fm" not in ctx:
        targets.append("df_fm")
    if re.search(r"\bevm\b.*%|evm\s+en\s+porcentaje|\bevm\b(?!.*db)", low):
        targets.append("EVM_pct")
    if re.search(r"\bevm\b.*db|evm_?db", low):
        targets.append("EVM_dB")
    if re.search(r"\bber\b", low):
        targets.append("BER_mqam" if ctx.get("M_mod", 2) >= 4 and "qam" in low else "BER_bpsk")
    if re.search(r"tasa\s+de\s+s[ií]mbolos|\br_?s\b|baudios", low):
        targets.append("Rs_baud")
    if re.search(r"eficiencia\s+espectral", low):
        targets.append("eta_spec")
    targets = [t for t in targets if t not in ctx]
    if not targets:
        return None
    src = f"apartado {label})" if label else "motor"
    ded = deduce(ctx, targets, _SIGNALS_LAWS, part_source=src)
    if ded.missing or not ded.steps:
        return None
    for q in ded.quantities:
        if isinstance(q.value, (int, float)):
            ctx[q.key] = float(q.value)
    summary = "; ".join(f"{q.label} = {q.formatted()}" for q in ded.quantities if q.key in ded.reached)
    return ExamPartResult(
        label=label, asks=asks, solved=True, domain="signals",
        summary=summary, values=ded.quantities, steps=ded.steps, inherited=inherited,
    )


def _solve_monte_carlo_part(asks: str, ctx: dict[str, float], label: str, inherited: tuple[str, ...]) -> ExamPartResult | None:
    """Simulación Monte Carlo determinista (NumPy, semilla fija) de BER en canal AWGN (BPSK/QPSK/16-QAM)."""
    low = asks.lower()
    if not re.search(r"monte\s*carlo", low) or "EbN0_dB" not in ctx:
        return None
    import numpy as np

    ebn0_db = ctx["EbN0_dB"]
    ebn0_lin = 10.0 ** (ebn0_db / 10.0)
    m_mod = int(ctx.get("M_mod", 2))
    n_bits = 40_000
    if nm := re.search(r"\bN\s*=\s*(\d+)\s*(?:bits|s[ií]mbolos|muestras)?", asks, re.I):
        n_bits = max(1_000, min(200_000, int(nm[1])))

    rng = np.random.default_rng(42)
    src = f"apartado {label})" if label else "motor"
    if m_mod <= 4:
        # BPSK / QPSK tienen la misma BER por bit en AWGN (canales I/Q ortogonales)
        bits = rng.integers(0, 2, size=n_bits)
        tx = 2.0 * bits - 1.0
        sigma = math.sqrt(1.0 / (2.0 * ebn0_lin))
        rx = tx + rng.normal(0.0, sigma, size=n_bits)
        errors = int(np.sum((rx >= 0.0) != (bits == 1)))
        ber_teo = 0.5 * math.erfc(math.sqrt(ebn0_lin))
        mod_name = "QPSK" if m_mod == 4 else "BPSK"
    else:
        # 16-QAM cuadrada con mapeo Gray por eje (2 bits I + 2 bits Q)
        n_sym = max(1_000, n_bits // 4)
        n_bits = n_sym * 4
        levels = np.array([-3.0, -1.0, 1.0, 3.0])
        gray_bits = np.array([[0, 0], [0, 1], [1, 1], [1, 0]])
        idx_i = rng.integers(0, 4, size=n_sym)
        idx_q = rng.integers(0, 4, size=n_sym)
        # Es_avg = 10, k = 4 => Eb = Es/4 = 2.5 => N0 = Eb / ebn0_lin, sigma_axis = sqrt(N0 / 2)
        sigma = math.sqrt(2.5 / (2.0 * ebn0_lin))
        rx_i = levels[idx_i] + rng.normal(0.0, sigma, size=n_sym)
        rx_q = levels[idx_q] + rng.normal(0.0, sigma, size=n_sym)
        dec_i = np.argmin(np.abs(rx_i[:, None] - levels[None, :]), axis=1)
        dec_q = np.argmin(np.abs(rx_q[:, None] - levels[None, :]), axis=1)
        errors = int(np.sum(gray_bits[idx_i] != gray_bits[dec_i]) + np.sum(gray_bits[idx_q] != gray_bits[dec_q]))
        ber_teo = (4.0 / 4.0) * (1.0 - 0.25) * 0.5 * math.erfc(math.sqrt(3.0 * 4.0 * ebn0_lin / 30.0))
        mod_name = "16-QAM"

    ber_mc = errors / n_bits
    ctx["BER_mc"] = ber_mc
    steps = (
        ExamStep(title=f"Configuración Monte Carlo AWGN ({mod_name})", formula=f"Eb/N0 = {ebn0_db:g} dB, N = {n_bits} bits (seed=42)", result=f"Errores detectados = {errors}", source="cálculo previo"),
        ExamStep(title="Estimación BER Monte Carlo vs teórica", formula="BER_MC = errores / N", result=f"BER_MC = {ber_mc:.4e} (teórica = {ber_teo:.4e})", source=src),
    )
    qs = (
        ExamQuantity("BER_mc", "BER Monte Carlo", ber_mc, source=src),
        ExamQuantity("BER_teo", "BER teórica", ber_teo, source=src),
        ExamQuantity("n_errors", "Errores", float(errors), "bits", source="cálculo previo"),
    )
    return ExamPartResult(
        label=label, asks=asks, solved=True, domain="signals",
        summary=f"BER_MC = {ber_mc:.4e}; BER_teo = {ber_teo:.4e}",
        values=qs, steps=steps, inherited=inherited,
    )


def solve_exam_signals(text: str) -> ExamSolution:
    """Resuelve un ejercicio de Señales y Sistemas (uno o varios apartados encadenados) con traza paso a paso."""
    stem, found_parts = split_exam_parts(text)
    sm = _SYS_RE.search(stem or text)
    sys_expr = sm[1].strip() if sm else ""
    ctx: dict[str, float] = {}
    _update_sampling_ctx(stem or text, ctx)
    inherited_notes: list[str] = [sys_expr] if sys_expr else []

    results: list[ExamPartResult] = []
    for p in found_parts:
        if lm := _SYS_RE.search(p.asks):
            sys_expr = lm[1].strip()
        _update_sampling_ctx(p.asks, ctx)
        inh = tuple(inherited_notes)

        res: ExamPartResult | None = None
        if sys_expr:
            res = _solve_discrete_part(p.asks, sys_expr, p.label, inh)
        if res is None:
            res = (
                _solve_monte_carlo_part(p.asks, ctx, p.label, inh)
                or _solve_signals_extended_part(p.asks, ctx, p.label, inh)
                or _solve_sampling_part(p.asks, ctx, p.label, inh)
            )
        if res is None:
            res = ExamPartResult(
                label=p.label, asks=p.asks, solved=False, domain="signals",
                inherited=inh, error="No se pudo resolver este apartado en el motor de Señales y Sistemas.",
            )
        else:
            for q in res.values[:3]:
                inherited_notes.append(f"{q.label} = {q.formatted()}")
        results.append(res)

    return ExamSolution("signals", tuple(results))


__all__ = ["solve_exam_signals"]
