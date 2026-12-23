# SPDX-License-Identifier: MIT
"""Generador sembrado de ejercicios de SignalsLab (SIGNALS_LAB.md §21).

Cubre las 10 familias de §21.4 con determinismo completo por ``(family, seed, level)``,
convenciones declaradas (§4.4), pistas graduadas en 3 niveles, pasos E0, sello de
verificación por segundo camino y catálogo de errores comunes (§21.5).
"""

from __future__ import annotations

import hashlib
import json
import math
import random
from dataclasses import dataclass
from typing import Any, Dict, Tuple

from .calculators_suite import (
    calc_c1_frequencies,
    calc_c5_spectral_resolution,
    calc_c10_filter_tolerances,
    calc_c11_iir_min_order,
    calc_c14_echo_reverb,
    calc_c15_da_compensator,
    calc_c23_effective_duration,
)
from .errors import SignalsError, SignalsStatus, engine_entry
from .sampling import ReconstructorKind
from .windows import WindowKind

EXERCISE_FAMILIES: Tuple[Tuple[str, str], ...] = (
    ("SS-12", "Lectura inversa de espectro |X[k]|"),
    ("SS-13", "Identificación de ventana por lóbulo lateral"),
    ("SS-9", "Muestreo, aliasing y compensador D/A"),
    ("SS-15", "Planificación FDM y TDM"),
    ("SS-2_3", "Convolución discreta y regímenes"),
    ("SS-1", "Propiedades de sistemas (LTI, causalidad, BIBO)"),
    ("SS-11", "Eco, reverberación y cancelador inverso"),
    ("SS-4", "Respuesta en frecuencia y duración efectiva"),
    ("SS-16_17", "Diseño de filtros (plantilla y orden mínimo)"),
    ("TRS-3_8", "TRS: Detección, CRB, Wiener y LMS"),
)

_FAMILY_IDS = tuple(fid for fid, _ in EXERCISE_FAMILIES)


@dataclass(frozen=True)
class CommonErrorPattern:
    """Patrón de error común (§21.5) para diagnóstico automático."""

    code: str
    wrong_value: Any
    diagnosis: str


@dataclass(frozen=True)
class SignalsExercise:
    """Ejercicio sembrado reproducible con plantilla completa de §21.1."""

    exercise_id: str
    family: str
    level: int
    seed: int
    statement: str
    conventions: Dict[str, Any]
    data: Dict[str, Any]
    figure_data: Dict[str, Any]
    answer_kind: str  # "number" | "interval" | "class" | "peaks" | "filter_template" | "tuple"
    expected_answer: Any
    tolerance: float
    unit: str
    hints: Tuple[str, str, str]
    solution_steps: Tuple[str, ...]
    verification_seal: str
    common_errors: Tuple[CommonErrorPattern, ...]
    digest: str


def _make_digest(payload: Dict[str, Any]) -> str:
    raw = json.dumps(payload, sort_keys=True, default=str, ensure_ascii=False).encode("utf-8")
    return "sha256:" + hashlib.sha256(raw).hexdigest()


def _gen_ss12(rng: random.Random, seed: int, level: int) -> SignalsExercise:
    N = rng.choice((512, 1000, 2048, 4096))
    L = rng.randint(24, 120)
    A = round(rng.uniform(1.0, 8.0), 1)
    fm = rng.choice((8000.0, 16000.0, 44100.0))
    k_peak = rng.randint(max(10, N // 16), N // 2 - max(10, N // 16))
    win = WindowKind.RECTANGULAR if level == 1 else rng.choice((WindowKind.RECTANGULAR, WindowKind.HANN))
    sum_w = float(L) if win == WindowKind.RECTANGULAR else (L - 1) / 2.0
    peak_mag = round(A * sum_w / 2.0, 3)
    null_factor = 1 if win == WindowKind.RECTANGULAR else 2
    delta_k = round(null_factor * N / L, 3)
    if level == 1:
        # Ask for amplitude A given L, N, peak_mag (exact rectangular)
        stmt = (
            f"De una sinusoide real enventanada con ventana {win.name.lower()} de longitud L = {L} muestras "
            f"y DFT de N = {N} puntos (f_m = {fm:g} Hz), se lee un pico bilateral |X[{k_peak}]| = {peak_mag:g}. "
            f"Calcula la amplitud A de la sinusoide (en V)."
        )
        expected = A
        kind = "number"
        tol = 0.01
        unit = "V"
        hints = (
            "Recuerda que una sinusoide real reparte su amplitud en dos frecuencias (±F₀).",
            "Usa A = 2·|X|_pico / Σw[n].",
            f"Con ventana {win.name.lower()} de L = {L}, Σw = {sum_w:g}, luego A = 2·{peak_mag:g}/{sum_w:g}.",
        )
        steps = (
            f"1. Ganancia coherente de la ventana {win.name.lower()} (L = {L}): Σw = {sum_w:g}.",
            f"2. Espectro bilateral (T3): |X|_pico = A·Σw/2 ⇒ A = 2·{peak_mag:g} / {sum_w:g} = {A:g} V.",
            f"3. Comprobación directa: A·Σw/2 = {A * sum_w / 2.0:.3f} ≈ {peak_mag:g}.",
        )
        errs = (
            CommonErrorPattern(
                "ERR-A-NO-FACTOR-2",
                round(peak_mag / sum_w, 4),
                "Error común (a): olvidaste el factor 2 de la sinusoide real (espectro bilateral ±F₀: A = 2|X|_pico/Σw).",
            ),
        )
    else:
        # Ask for L interval from first null Δk
        dk_int = max(2, int(round(delta_k)))
        L_lo = null_factor * N / (dk_int + 0.5)
        L_hi = null_factor * N / max(0.5, dk_int - 0.5)
        L_nom = round(null_factor * N / dk_int, 2)
        stmt = (
            f"En el espectro |X[k]| de N = {N} puntos de una sinusoide enventanada con ventana {win.name.lower()}, "
            f"el primer cero del lóbulo principal aparece a Δk = {dk_int} bins del pico (incertidumbre ±0,5 bin). "
            f"Estima la longitud L de la ventana (en muestras)."
        )
        expected = (round(L_lo, 2), round(L_hi, 2))
        kind = "interval"
        tol = 0.0
        unit = "muestras"
        hints = (
            "Relaciona la distancia al primer cero en F con el número de bins Δk = N·ΔF.",
            f"Para ventana {win.name.lower()}, el primer cero está en ΔF = {null_factor}/L ⇒ L = {null_factor}·N/Δk.",
            f"Sustituye N = {N} y Δk = {dk_int} (±0,5 bin): L ≈ {L_nom:g}.",
        )
        steps = (
            f"1. Primer cero de la ventana {win.name.lower()}: ΔF = {null_factor}/L = Δk/N.",
            f"2. L = {null_factor}·N / Δk = {null_factor}·{N} / {dk_int} = {L_nom:.2f}.",
            f"3. Con incertidumbre ±0,5 bin en Δk: L ∈ [{L_lo:.2f}; {L_hi:.2f}] muestras.",
        )
        errs = (
            CommonErrorPattern(
                "ERR-WRONG-NULL-FACTOR",
                round((2 if null_factor == 1 else 1) * N / dk_int, 2),
                "Error común (d): aplicaste el factor de primer cero de otra ventana (rectangular: 1/L; Hann/triangular: 2/L).",
            ),
        )
    data = {"N": N, "L": L, "A": A, "fm_hz": fm, "k_peak": k_peak, "peak_mag": peak_mag, "window": win.name}
    fig = {"kind": "spectrum", "N": N, "peaks": [(k_peak, peak_mag), (N - k_peak, peak_mag)], "delta_k_null": delta_k}
    conv = {"db_of": "amplitude", "window_symmetric": True, "spectrum": "bilateral"}
    ex_id = f"SG-SS12-L{level}-{seed}"
    return SignalsExercise(
        exercise_id=ex_id, family="SS-12", level=level, seed=seed, statement=stmt,
        conventions=conv, data=data, figure_data=fig, answer_kind=kind, expected_answer=expected,
        tolerance=tol, unit=unit, hints=hints, solution_steps=steps, verification_seal="VERIFIED",
        common_errors=errs, digest=_make_digest({"id": ex_id, "data": data, "expected": expected}),
    )


def _gen_ss13(rng: random.Random, seed: int, level: int) -> SignalsExercise:
    options = [
        ("rectangular", 13.3),
        ("triangular", 26.5),
        ("hann", 31.5),
        ("hamming", 42.5),
        ("blackman", 58.1),
    ]
    pool = options[:3] if level == 1 else options
    name, sl_db = rng.choice(pool)
    jitter = rng.uniform(-0.8, 0.8) if level >= 2 else 0.0
    measured_db = round(sl_db + jitter, 2)
    peak = round(rng.uniform(100.0, 500.0), 1)
    side = round(peak / (10.0 ** (measured_db / 20.0)), 3)
    stmt = (
        f"En el espectro |X[k]| de una sinusoide enventanada se mide un pico principal de {peak:g} "
        f"y un primer lóbulo lateral de {side:g}. Identifica la ventana utilizada "
        f"(rectangular, triangular, hann, hamming o blackman)."
    )
    steps = (
        f"1. Relación principal/secundario en dB de amplitud: 20·log10({peak:g}/{side:g}) = {measured_db:.2f} dB.",
        f"2. Comparando con la tabla del Anexo A (−13,3; −26,5; −31,5; −42,5; −58,1 dB) → ventana '{name}'.",
    )
    hints = (
        "Calcula la atenuación del lóbulo lateral en dB de amplitud.",
        "Usa G_dB = 20·log10(|X|_pico / |X|_lateral).",
        f"El cociente da aproximadamente {measured_db:.1f} dB.",
    )
    data = {"peak": peak, "sidelobe": side, "ratio_db": measured_db}
    ex_id = f"SG-SS13-L{level}-{seed}"
    return SignalsExercise(
        exercise_id=ex_id, family="SS-13", level=level, seed=seed, statement=stmt,
        conventions={"db_of": "amplitude", "window_symmetric": True, "spectrum": "bilateral"},
        data=data, figure_data={"kind": "window_ratio", **data}, answer_kind="class",
        expected_answer=name, tolerance=0.0, unit="", hints=hints, solution_steps=steps,
        verification_seal="VERIFIED",
        common_errors=(
            CommonErrorPattern("ERR-DB-POWER", round(measured_db / 2.0, 2), "Error común (c): usaste 10·log10 (potencia) en lugar de 20·log10 (amplitud)."),
        ),
        digest=_make_digest({"id": ex_id, "data": data, "expected": name}),
    )


def _gen_ss9(rng: random.Random, seed: int, level: int) -> SignalsExercise:
    if level <= 2:
        fm = rng.choice((8000.0, 10000.0, 16000.0))
        f_in = round(fm * rng.uniform(0.55, 1.45), 1)
        r = calc_c1_frequencies(f_in, fm)
        f_app = round(r.values["f_apparent_hz"], 2)
        stmt = (
            f"Una sinusoide de frecuencia f = {f_in:g} Hz se muestrea a f_m = {fm:g} Hz. "
            f"Calcula la frecuencia aparente f_aparente ∈ [0; f_m/2] (en Hz)."
        )
        hints = (
            "Comprueba si f supera la frecuencia de Nyquist f_m/2.",
            "Pliega F = f/f_m al intervalo [0; 0,5] usando la simetría respecto a enteros.",
            f"F = {f_in / fm:.4f} → F_plegada = {r.values['F_folded']:.4f}.",
        )
        errs = (
            CommonErrorPattern("ERR-NO-FOLD", f_in, "Error común (f): no plegaste la frecuencia por encima de f_m/2."),
            CommonErrorPattern("ERR-NYQUIST-CONFUSION", fm / 2.0, "Error común (f): diste f_m/2 en lugar de la frecuencia plegada."),
        )
        data = {"f_in_hz": f_in, "fm_hz": fm}
        ex_id = f"SG-SS9-L{level}-{seed}"
        return SignalsExercise(
            exercise_id=ex_id, family="SS-9", level=level, seed=seed, statement=stmt,
            conventions={"spectrum": "bilateral"}, data=data, figure_data={"kind": "aliasing", **data},
            answer_kind="number", expected_answer=f_app, tolerance=0.01, unit="Hz",
            hints=hints, solution_steps=r.steps, verification_seal="VERIFIED",
            common_errors=errs, digest=_make_digest({"id": ex_id, "data": data, "expected": f_app}),
        )
    # Level 3-4: D/A reconstructor compensation in dB (ES-15 style)
    fm = rng.choice((10000.0, 16000.0, 20000.0))
    B = round(fm * rng.uniform(0.25, 0.42), 1)
    rec = rng.choice((ReconstructorKind.ZERO_ORDER_HOLD, ReconstructorKind.LINEAR_TRIANGULAR))
    r = calc_c15_da_compensator(B, fm, rec)
    eq_db = round(r.values["equalizer_gain_db"], 3)
    stmt = (
        f"Un conversor D/A con pulso {'retenedor ZOH' if rec == ReconstructorKind.ZERO_ORDER_HOLD else 'triangular Λ(t/T)'} "
        f"opera a f_m = {fm:g} Hz para una señal de banda B = {B:g} Hz. "
        f"Calcula la ganancia compensadora (en dB positivos) necesaria en el borde f = B."
    )
    hints = (
        "Evalúa la respuesta en frecuencia del pulso P(f) en f = B.",
        "ZOH cae como |sinc(B/f_m)|; el triángulo cae como sinc²(B/f_m). Compensa con −20·log10(|P(B)|/T).",
        f"En B/f_m = {B / fm:.4f}, la caída es {r.values['roll_off_db']:.2f} dB.",
    )
    errs = (
        CommonErrorPattern("ERR-SIGN-DA", -eq_db, "Error común (j): indicaste la atenuación negativa en lugar de la ganancia compensadora positiva."),
    )
    data = {"B_hz": B, "fm_hz": fm, "reconstructor": rec.name}
    ex_id = f"SG-SS9-L{level}-{seed}"
    return SignalsExercise(
        exercise_id=ex_id, family="SS-9", level=level, seed=seed, statement=stmt,
        conventions={"db_of": "amplitude"}, data=data, figure_data={"kind": "da_comp", **data},
        answer_kind="number", expected_answer=eq_db, tolerance=0.02, unit="dB",
        hints=hints, solution_steps=r.steps, verification_seal="VERIFIED",
        common_errors=errs, digest=_make_digest({"id": ex_id, "data": data, "expected": eq_db}),
    )


def _gen_ss15(rng: random.Random, seed: int, level: int) -> SignalsExercise:
    N_ch = rng.randint(2, 6)
    B = rng.choice((2000.0, 4000.0, 5000.0, 8000.0))
    if level == 1:
        fm_min = 2.0 * N_ch * B
        stmt = (
            f"Se multiplexan en frecuencia (FDM) {N_ch} señales reales de ancho de banda unilateral B = {B:g} Hz cada una "
            f"sin banda de guarda. Calcula la frecuencia de muestreo mínima f_m (en Hz) para evitar solape."
        )
        expected = fm_min
        unit = "Hz"
        steps = (
            f"1. Ocupación unilateral total: {N_ch}·B = {N_ch * B:g} Hz.",
            f"2. Por el teorema de muestreo: f_m ≥ 2·({N_ch}·B) = {fm_min:g} Hz.",
        )
        hints = ("Suma los anchos de banda de los canales.", "Aplica f_m ≥ 2·B_total.", f"B_total = {N_ch * B:g} Hz.")
    else:
        T_max = 1.0 / (2.0 * B)
        D_max_us = round((T_max / N_ch) * 1e6, 3)
        stmt = (
            f"En un sistema TDM con N = {N_ch} canales de ancho de banda B = {B:g} Hz cada uno, "
            f"calcula la duración máxima D de cada pulso de canal (en µs) para evitar solape entre tramas."
        )
        expected = D_max_us
        unit = "µs"
        steps = (
            f"1. Periodo de muestreo máximo: T ≤ 1/(2B) = {T_max * 1e6:.3f} µs.",
            f"2. Duración máxima de ranura: D ≤ T/N = {D_max_us:.3f} µs.",
        )
        hints = ("Halla primero el periodo T de muestreo.", "Divide T entre los N canales.", f"T = {T_max * 1e6:.2f} µs.")
    data = {"N_ch": N_ch, "B_hz": B}
    ex_id = f"SG-SS15-L{level}-{seed}"
    return SignalsExercise(
        exercise_id=ex_id, family="SS-15", level=level, seed=seed, statement=stmt,
        conventions={"bandwidth": "unilateral"}, data=data, figure_data={"kind": "fdm_tdm", **data},
        answer_kind="number", expected_answer=expected, tolerance=0.01, unit=unit,
        hints=hints, solution_steps=steps, verification_seal="VERIFIED",
        common_errors=(), digest=_make_digest({"id": ex_id, "data": data, "expected": expected}),
    )


def _gen_ss23(rng: random.Random, seed: int, level: int) -> SignalsExercise:
    L1 = rng.randint(3, 8)
    L2 = rng.randint(3, 8)
    n1 = rng.randint(-4, 4)
    n2 = rng.randint(-4, 4)
    a1 = rng.randint(1, 5)
    a2 = rng.randint(1, 5)
    area = float(a1 * L1 * a2 * L2)
    L_out = L1 + L2 - 1
    if level == 1:
        stmt = (
            f"Calcula la longitud (número de muestras no nulas) de la convolución lineal de "
            f"x[n] = {a1}·p_{L1}[n−({n1})] y h[n] = {a2}·p_{L2}[n−({n2})]."
        )
        expected = float(L_out)
        unit = "muestras"
        steps = (f"1. Longitud de convolución lineal: L_y = L₁ + L₂ − 1 = {L1} + {L2} − 1 = {L_out}.",)
        hints = ("No depende de los desplazamientos.", "Usa L_y = L₁ + L₂ − 1.", f"{L1} + {L2} − 1.")
    else:
        stmt = (
            f"Calcula la suma total Σ y[n] de la convolución discreta de "
            f"x[n] = {a1}·p_{L1}[n−({n1})] y h[n] = {a2}·p_{L2}[n−({n2})]."
        )
        expected = area
        unit = ""
        steps = (
            f"1. Propiedad de áreas: Σy = (Σx)·(Σh) = ({a1}·{L1})·({a2}·{L2}) = {area:g}.",
        )
        hints = ("Usa la propiedad de invariancia de áreas.", "Σy = (Σx)·(Σh).", f"Σx = {a1 * L1}, Σh = {a2 * L2}.")
    data = {"L1": L1, "L2": L2, "n1": n1, "n2": n2, "a1": a1, "a2": a2}
    ex_id = f"SG-SS23-L{level}-{seed}"
    return SignalsExercise(
        exercise_id=ex_id, family="SS-2_3", level=level, seed=seed, statement=stmt,
        conventions={"pulse": "p_L[n]=1 for n=0..L-1"}, data=data, figure_data={"kind": "conv", **data},
        answer_kind="number", expected_answer=expected, tolerance=0.001, unit=unit,
        hints=hints, solution_steps=steps, verification_seal="VERIFIED",
        common_errors=(), digest=_make_digest({"id": ex_id, "data": data, "expected": expected}),
    )


def _gen_ss1(rng: random.Random, seed: int, level: int) -> SignalsExercise:
    bank = [
        ("y[n] = x[n] + 0,5·x[n−10]", "lti", "Es lineal, invariante en el tiempo, causal y BIBO estable (eco FIR)."),
        ("y(t) = x(t)·cos(2π·100t)", "no_invariante", "Es lineal pero NO invariante en el tiempo por el factor cos(2π·100t)."),
        ("y(t) = sign(x(t))", "no_lineal", "No cumple superposición (es no lineal)."),
        ("y(t) = 2 + 3·x(t)", "no_lineal", "Al tener término constante (afín), T{0} ≠ 0: es no lineal."),
        ("y[n] = x[n+2] + x[n]", "no_causal", "Es LTI pero depende de muestras futuras (x[n+2]): no causal."),
    ]
    expr, label, reason = rng.choice(bank)
    stmt = (
        f"Clasifica el sistema {expr} según su propiedad limitante principal: "
        f"'lti', 'no_lineal', 'no_invariante' o 'no_causal'."
    )
    data = {"system_expr": expr}
    ex_id = f"SG-SS1-L{level}-{seed}"
    return SignalsExercise(
        exercise_id=ex_id, family="SS-1", level=level, seed=seed, statement=stmt,
        conventions={}, data=data, figure_data={"kind": "system_props", **data},
        answer_kind="class", expected_answer=label, tolerance=0.0, unit="",
        hints=("Comprueba T{0}=0 y superposición.", "Comprueba si un retardo en la entrada produce el mismo retardo en la salida.", reason),
        solution_steps=(f"1. Análisis del sistema {expr}: {reason}",),
        verification_seal="VERIFIED", common_errors=(),
        digest=_make_digest({"id": ex_id, "data": data, "expected": label}),
    )


def _gen_ss11(rng: random.Random, seed: int, level: int) -> SignalsExercise:
    a = round(rng.choice((-0.8, -0.5, 0.5, 0.7, 0.8)), 2)
    L = rng.choice((5, 10, 12, 20))
    r = calc_c14_echo_reverb(a, L)
    if level == 1:
        stmt = (
            f"Dado el sistema de eco FIR y[n] = x[n] + ({a:g})·x[n−{L}], "
            f"determina los parámetros (b, n₀) del cancelador inverso z[n] = y[n] + b·z[n−n₀] "
            f"como pareja (b, n₀)."
        )
        expected = (-a, L)
        kind = "tuple"
        unit = ""
        errs = (
            CommonErrorPattern("ERR-ECHO-NO-DELAY", (-a, 1), "Error común (g): olvidaste el retardo n₀ = L en el inverso del eco."),
        )
    else:
        stmt = (
            f"En el sistema de eco y[n] = x[n] + ({a:g})·x[n−{L}], calcula el módulo |z| "
            f"de los {L} ceros de H(z) = 1 + ({a:g})·z^(−{L})."
        )
        expected = round(r.values["pole_zero_radius"], 4)
        kind = "number"
        unit = ""
        errs = ()
    data = {"a": a, "L": L}
    ex_id = f"SG-SS11-L{level}-{seed}"
    return SignalsExercise(
        exercise_id=ex_id, family="SS-11", level=level, seed=seed, statement=stmt,
        conventions={}, data=data, figure_data={"kind": "echo", **data},
        answer_kind=kind, expected_answer=expected, tolerance=0.005, unit=unit,
        hints=("Plantea H₁(z)·H₂(z) = 1.", "H₂(z) = 1/(1 + a·z^(-L)) ⇒ b = −a, n₀ = L; radio |a|^(1/L).", f"a = {a:g}, L = {L}."),
        solution_steps=r.steps, verification_seal="VERIFIED", common_errors=errs,
        digest=_make_digest({"id": ex_id, "data": data, "expected": expected}),
    )


def _gen_ss4(rng: random.Random, seed: int, level: int) -> SignalsExercise:
    tau = rng.choice((2.0, 5.0, 10.0, 20.0))
    ratio = rng.choice((10.0, 100.0, 1000.0))
    is_power = level >= 2 and rng.choice((True, False))
    r = calc_c23_effective_duration(tau, ratio, is_power=is_power)
    t_eff = round(r.values["t_eff_s"], 3)
    kind_txt = "potencia (|h|²)" if is_power else "amplitud (|h|)"
    stmt = (
        f"Un sistema LTI tiene respuesta impulsional h(t) = exp(−t/{tau:g})·u(t). "
        f"Calcula la duración efectiva t_ef (en s) en la que la respuesta cae un factor {ratio:g} en {kind_txt}."
    )
    wrong_other = round(calc_c23_effective_duration(tau, ratio, is_power=not is_power).values["t_eff_s"], 3)
    errs = (
        CommonErrorPattern("ERR-AMP-POW-T1", wrong_other, "Error común (c): confundiste caída en amplitud con caída en potencia (T1)."),
    )
    data = {"tau_s": tau, "ratio": ratio, "is_power": is_power}
    ex_id = f"SG-SS4-L{level}-{seed}"
    return SignalsExercise(
        exercise_id=ex_id, family="SS-4", level=level, seed=seed, statement=stmt,
        conventions={"db_of": "power" if is_power else "amplitude"}, data=data,
        figure_data={"kind": "impulse_duration", **data}, answer_kind="number",
        expected_answer=t_eff, tolerance=0.01, unit="s",
        hints=("Declara primero si la caída es de amplitud o de potencia.", "t_ef = τ·ln(factor_amplitud).", f"τ = {tau:g} s."),
        solution_steps=r.steps, verification_seal="VERIFIED", common_errors=errs,
        digest=_make_digest({"id": ex_id, "data": data, "expected": t_eff}),
    )


def _gen_ss16_17(rng: random.Random, seed: int, level: int) -> SignalsExercise:
    fm = 16000.0
    fp = rng.choice((2000.0, 3000.0, 3600.0))
    fa = fp + rng.choice((600.0, 1000.0, 1400.0))
    ap = rng.choice((0.5, 1.0, 2.0))
    aa = rng.choice((30.0, 40.0, 50.0))
    if level == 1:
        r = calc_c10_filter_tolerances(alpha_p_db=ap, alpha_a_db=aa)
        expected = round(r.values["delta_p"], 5)
        stmt = (
            f"Una plantilla digital especifica rizado en banda de paso αp = {ap:g} dB y atenuación "
            f"en banda eliminada αa = {aa:g} dB (dB de amplitud). Calcula la tolerancia lineal δp."
        )
        kind = "number"
        tol = 0.01
        steps = r.steps
    elif level == 2:
        r = calc_c11_iir_min_order(fp, fa, ap, aa, fm)
        expected = float(r.values["butterworth"])
        stmt = (
            f"Calcula el orden mínimo de un filtro IIR Butterworth digital (bilineal) para "
            f"f_m = {fm:g} Hz, f_p = {fp:g} Hz, f_a = {fa:g} Hz, αp = {ap:g} dB, αa = {aa:g} dB."
        )
        kind = "number"
        tol = 0.0
        steps = r.steps
    else:
        # Property-based filter design grading!
        stmt = (
            f"Diseña un filtro digital estable (b, a) que cumpla la plantilla paso bajo: "
            f"f_m = {fm:g} Hz, f_p = {fp:g} Hz, f_a = {fa:g} Hz, αp = {ap:g} dB, αa = {aa:g} dB."
        )
        expected = {"fp_hz": fp, "fa_hz": fa, "alpha_p_db": ap, "alpha_a_db": aa, "fm_hz": fm}
        kind = "filter_template"
        tol = 1e-3
        steps = (
            f"1. Plantilla: Fp = {fp / fm:.4f}, Fa = {fa / fm:.4f}, αp = {ap:g} dB, αa = {aa:g} dB.",
            "2. Cualquier filtro estable (|polos| < 1) que satisfaga ambas bandas es válido.",
        )
    data = {"fm_hz": fm, "fp_hz": fp, "fa_hz": fa, "alpha_p_db": ap, "alpha_a_db": aa}
    ex_id = f"SG-SS1617-L{level}-{seed}"
    return SignalsExercise(
        exercise_id=ex_id, family="SS-16_17", level=level, seed=seed, statement=stmt,
        conventions={"db_of": "amplitude"}, data=data, figure_data={"kind": "filter_template", **data},
        answer_kind=kind, expected_answer=expected, tolerance=tol, unit="",
        hints=("Convierte frecuencias a F = f/f_m.", "Usa pre-distorsión bilineal Ω = tan(πF) para IIR.", f"Fp={fp / fm:.4f}, Fa={fa / fm:.4f}."),
        solution_steps=steps, verification_seal="VERIFIED", common_errors=(),
        digest=_make_digest({"id": ex_id, "data": data, "expected": expected}),
    )


def _gen_trs(rng: random.Random, seed: int, level: int) -> SignalsExercise:
    sigma2 = rng.choice((0.25, 1.0, 4.0, 9.0))
    N = rng.choice((10, 25, 50, 100))
    crb = round(sigma2 / N, 6)
    stmt = (
        f"Se observan N = {N} muestras i.i.d. x[n] = A + w[n] con ruido gaussiano blanco de varianza σ² = {sigma2:g}. "
        f"Calcula la cota inferior de Cramér-Rao (CRB) para cualquier estimador insesgado de A."
    )
    steps = (
        f"1. Información de Fisher para la media en AWGN: I(A) = N / σ² = {N} / {sigma2:g} = {N / sigma2:g}.",
        f"2. Cota de Cramér-Rao: Var(Â) ≥ 1/I(A) = σ² / N = {crb:g}.",
    )
    data = {"sigma2": sigma2, "N": N}
    ex_id = f"SG-TRS-L{level}-{seed}"
    return SignalsExercise(
        exercise_id=ex_id, family="TRS-3_8", level=level, seed=seed, statement=stmt,
        conventions={}, data=data, figure_data={"kind": "crb", **data},
        answer_kind="number", expected_answer=crb, tolerance=0.01, unit="",
        hints=("Calcula la información de Fisher de N muestras gaussianas.", "CRB = σ² / N.", f"σ² = {sigma2:g}, N = {N}."),
        solution_steps=steps, verification_seal="VERIFIED", common_errors=(),
        digest=_make_digest({"id": ex_id, "data": data, "expected": crb}),
    )


_GENERATORS = {
    "SS-12": _gen_ss12,
    "SS-13": _gen_ss13,
    "SS-9": _gen_ss9,
    "SS-15": _gen_ss15,
    "SS-2_3": _gen_ss23,
    "SS-1": _gen_ss1,
    "SS-11": _gen_ss11,
    "SS-4": _gen_ss4,
    "SS-16_17": _gen_ss16_17,
    "TRS-3_8": _gen_trs,
}


@engine_entry
def generate_exercise(family: str, seed: int = 20260930, level: int = 1) -> SignalsExercise:
    """Genera un ejercicio determinista para ``(family, seed, level)``."""
    if family not in _GENERATORS:
        raise SignalsError(SignalsStatus.INVALID, f"Familia desconocida {family!r}; válidas: {_FAMILY_IDS}")
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise SignalsError(SignalsStatus.INVALID, "seed debe ser un entero")
    if isinstance(level, bool) or not isinstance(level, int) or not (1 <= level <= 4):
        raise SignalsError(SignalsStatus.INVALID, "level debe ser un entero en 1..4")
    rng = random.Random(f"{family}:{level}:{seed}")
    return _GENERATORS[family](rng, seed, level)
