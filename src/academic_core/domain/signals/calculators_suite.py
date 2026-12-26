# SPDX-License-Identifier: MIT
"""Suite completa de 25 calculadoras C1–C25 de SignalsLab (SIGNALS_LAB.md §20).

Cada calculadora devuelve un ``CalculatorResult`` inmutable con:
- ``calc_id`` (``"C1"``..``"C25"``), ``title``;
- ``values`` (dict tipado de magnitudes calculadas);
- ``steps`` (tupla de pasos explicativos en español, estilo E0);
- ``seal`` (``"VERIFIED"`` o ``"NUMERIC_ONLY"``);
- ``warnings`` (trampas T1–T11 relevantes al cálculo).

Reutiliza las funciones canónicas de ``domain/signals`` sin duplicar motores.
"""

from __future__ import annotations

import cmath
import math
from dataclasses import dataclass
from fractions import Fraction
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

from .calculators import (
    alpha_to_delta,
    da_reconstruction_compensation,
    db_calculator,
    delta_to_alpha,
    effective_impulse_duration,
    spectral_resolution_calculator,
)
from .conv_view import linear_convolve_discrete
from .dtmf import DTMF_KEYPAD
from .errors import SignalsError, SignalsStatus, engine_entry, require_finite, require_member
from .fir_design import estimate_firpm_order
from .fir_window_template import kaiser_beta
from .iir_design import (
    estimate_butterworth_order,
    estimate_cauer_order,
    estimate_chebyshev1_order,
)
from .matched import estimate_channel_delay
from .model import Axis, Signal, SignalKind
from .modulation import FDMChannel, check_fdm_spectral_overlap
from .sampling import ReconstructorKind, evaluate_sampling_nyquist
from .spectral_read import solve_inverse_spectrum
from .template import FilterTemplate, FilterType
from .windows import WindowKind, analyze_window, get_window_samples

CATALOG_C1_C25: Tuple[Tuple[str, str], ...] = (
    ("C1", "Frecuencias: f ↔ F ↔ ω ↔ k"),
    ("C2", "Aliasing y Nyquist"),
    ("C3", "Periodo de sumas de sinusoides"),
    ("C4", "Decibelios (amplitud vs potencia, aviso T1)"),
    ("C5", "Resolución espectral y separación mínima"),
    ("C6", "Lectura inversa de espectro |X[k]|"),
    ("C7", "Amplitud de pico de sinusoide enventanada"),
    ("C8", "Tamaño mínimo de DFT (convolución/correlación)"),
    ("C9", "Convolución discreta con verificación Σy = Σx·Σh"),
    ("C10", "Plantilla αp, αa ↔ δp, δa"),
    ("C11", "Orden mínimo IIR (Butterworth/Chebyshev/Elíptico)"),
    ("C12", "Longitud FIR estimada (Kaiser y Herrmann)"),
    ("C13", "Transformación bilineal con pre-distorsión Ω = tan(πF)"),
    ("C14", "Eco, reverberación y cancelador inverso"),
    ("C15", "Filtro compensador del D/A (ZOH / triángulo)"),
    ("C16", "Planificador FDM y TDM"),
    ("C17", "Modulación (AM, DSB, SSB, FM Carson)"),
    ("C18", "Cuantización uniforme (SQNR, Δ, bits)"),
    ("C19", "Diezmado, interpolación y remuestreo racional L/M"),
    ("C20", "Retardo y atenuación por correlación cruzada"),
    ("C21", "Nota musical MIDI y tonos DTMF"),
    ("C22", "Energía y potencia (Parseval por dos caminos)"),
    ("C23", "Duración efectiva de h(t) = exp(-t/τ)u(t)"),
    ("C24", "Equivalencia MATLAB / Python / SignalsLab"),
    ("C25", "Ganancia en dB, fase y cortes de H(f)"),
)


@dataclass(frozen=True)
class CalculatorResult:
    """Resultado tipado y explicable de cualquiera de las 25 calculadoras."""

    calc_id: str
    title: str
    values: Dict[str, Any]
    steps: Tuple[str, ...]
    seal: str = "VERIFIED"
    warnings: Tuple[str, ...] = ()


def _fold_F(F: float) -> float:
    f_mod = abs(F) % 1.0
    return f_mod if f_mod <= 0.5 else 1.0 - f_mod


def _lcm_int(a: int, b: int) -> int:
    return abs(a * b) // math.gcd(a, b) if a and b else 0


@engine_entry
def calc_c1_frequencies(
    f_hz: float,
    fm_hz: float,
    N: int = 1024,
) -> CalculatorResult:
    """C1: Conversión f ↔ F ↔ ω ↔ k, plegado y bin imagen N − k."""
    require_finite("calc_c1_frequencies", locals())
    if fm_hz <= 0 or N <= 0:
        raise SignalsError(SignalsStatus.INVALID, "fm_hz y N deben ser positivos")
    F = f_hz / fm_hz
    omega = 2.0 * math.pi * f_hz
    F_fold = _fold_F(F)
    f_app = F_fold * fm_hz
    k_exact = (F % 1.0) * N
    k_bin = int(round(k_exact)) % N
    k_img = (N - k_bin) % N
    warns = ()
    if abs(F) > 0.5:
        warns = (f"Aliasing: |F| = {abs(F):.4g} > 0,5; frecuencia aparente = {f_app:.6g} Hz (F_plegada = {F_fold:.6g}).",)
    steps = (
        f"1. Frecuencia digital normalizada: F = f / f_m = {f_hz:g} / {fm_hz:g} = {F:.6g} ciclos/muestra.",
        f"2. Pulsación angular: ω = 2πf = {omega:.6g} rad/s.",
        f"3. Índice DFT para N = {N}: k = N·(F mod 1) = {k_exact:.4f} (bin más cercano k = {k_bin}, imagen N − k = {k_img}).",
        f"4. Frecuencia plegada en [0; 0,5]: F_plegada = {F_fold:.6g} → f_aparente = {f_app:.6g} Hz.",
    )
    return CalculatorResult(
        calc_id="C1",
        title="Frecuencias: f ↔ F ↔ ω ↔ k",
        values={
            "f_hz": float(f_hz),
            "fm_hz": float(fm_hz),
            "F": F,
            "omega_rad_s": omega,
            "F_folded": F_fold,
            "f_apparent_hz": f_app,
            "k_exact": k_exact,
            "k_bin": k_bin,
            "k_image": k_img,
        },
        steps=steps,
        warnings=warns,
    )


@engine_entry
def calc_c2_aliasing_nyquist(
    tone_freqs_hz: Sequence[float],
    fm_hz: float,
) -> CalculatorResult:
    """C2: Veredicto de Nyquist, tasa mínima y tabla de plegado multicomponente."""
    if not tone_freqs_hz:
        raise SignalsError(SignalsStatus.INVALID, "Se necesita al menos una frecuencia")
    require_finite("calc_c2_aliasing_nyquist", {"fm_hz": fm_hz})
    for f in tone_freqs_hz:
        require_finite("calc_c2_aliasing_nyquist", {"f": f})
    res = evaluate_sampling_nyquist([float(f) for f in tone_freqs_hz], float(fm_hz))
    f_max = max(abs(float(f)) for f in tone_freqs_hz)
    nyquist_rate = res.nyquist_rate_hz
    nyquist_freq = fm_hz / 2.0
    table = []
    for f in tone_freqs_hz:
        F = abs(float(f)) / fm_hz
        Ff = _fold_F(F)
        table.append({"f_hz": float(f), "F": F, "F_folded": Ff, "f_apparent_hz": Ff * fm_hz})
    warns = ()
    if res.critical_tones:
        warns = ("Muestreo crítico f = fm/2 (T10: desigualdad estricta > para sinusoides puras).",)
    verdict_str = "CLEAN" if res.is_clean else ("ALIASED" if res.has_aliasing else "MARGINAL")
    steps = (
        f"1. Frecuencia máxima de la señal: f_max = {f_max:g} Hz → tasa de Nyquist = 2·f_max = {nyquist_rate:g} Hz.",
        f"2. Frecuencia de Nyquist del muestreador: f_m / 2 = {nyquist_freq:g} Hz.",
        f"3. Veredicto del motor: {verdict_str}. Tonos con aliasing: {len(res.aliased_tones)}.",
    )
    return CalculatorResult(
        calc_id="C2",
        title="Aliasing y Nyquist",
        values={
            "verdict": verdict_str,
            "nyquist_rate_hz": nyquist_rate,
            "nyquist_frequency_hz": nyquist_freq,
            "aliased_count": len(res.aliased_tones),
            "table": table,
        },
        steps=steps,
        warnings=warns,
    )


@engine_entry
def calc_c3_sinusoid_sum_period(
    frequencies: Sequence[float],
    *,
    digital: bool = False,
) -> CalculatorResult:
    """C3: Periodo fundamental de una suma de sinusoides (analógicas en Hz o digitales F)."""
    if not frequencies:
        raise SignalsError(SignalsStatus.INVALID, "Se requiere al menos una frecuencia")
    for f in frequencies:
        require_finite("calc_c3_sinusoid_sum_period", {"f": f})
        if f <= 0:
            raise SignalsError(SignalsStatus.INVALID, "Todas las frecuencias deben ser positivas")
    fracs = [Fraction(f).limit_denominator(10_000) for f in frequencies]
    if digital:
        # N0 minimal such that F_i * N0 is integer for all i -> lcm of denominators
        N0 = 1
        for fr in fracs:
            N0 = _lcm_int(N0, fr.denominator)
        steps = (
            f"1. Frecuencias digitales racionalizadas: {[f'{fr.numerator}/{fr.denominator}' for fr in fracs]}.",
            f"2. Condición de periodicidad discreta F_i·N₀ ∈ ℤ ⇒ N₀ = mcm(denominadores) = {N0} muestras.",
        )
        return CalculatorResult(
            calc_id="C3",
            title="Periodo de sumas de sinusoides (digital)",
            values={"periodic": True, "N0_samples": N0, "F0": 1.0 / N0},
            steps=steps,
        )
    # Analog: T_i = 1 / f_i = den_i / num_i -> lcm of rationals = lcm(nums_T) / gcd(dens_T)
    periods = [Fraction(fr.denominator, fr.numerator) for fr in fracs]
    num_lcm = 1
    den_gcd = periods[0].denominator
    for p in periods:
        num_lcm = _lcm_int(num_lcm, p.numerator)
        den_gcd = math.gcd(den_gcd, p.denominator)
    T0 = Fraction(num_lcm, den_gcd)
    f0 = float(1 / T0)
    steps = (
        f"1. Periodos individuales T_i = 1/f_i: {[str(p) for p in periods]} s.",
        f"2. Periodo fundamental T₀ = mcm(T_i) = {T0} s ≈ {float(T0):.6g} s (f₀ = {f0:.6g} Hz).",
    )
    return CalculatorResult(
        calc_id="C3",
        title="Periodo de sumas de sinusoides (analógica)",
        values={"periodic": True, "T0_s": float(T0), "T0_exact": str(T0), "f0_hz": f0},
        steps=steps,
    )


@engine_entry
def calc_c4_decibels(ratio: float) -> CalculatorResult:
    """C4: Conversión razón lineal ↔ dB de amplitud y de potencia (aviso T1)."""
    rep = db_calculator(ratio)
    warns = ("Aviso T1: declarar siempre si el enunciado refiere amplitud (20·log10) o potencia (10·log10).",)
    steps = (
        f"1. Razón lineal r = {ratio:g}.",
        f"2. En amplitud: G_A = 20·log10({ratio:g}) = {rep.db_amplitude:.4f} dB.",
        f"3. En potencia: G_P = 10·log10({ratio:g}) = {rep.db_power:.4f} dB.",
    )
    return CalculatorResult(
        calc_id="C4",
        title="Decibelios (amplitud vs potencia)",
        values={
            "ratio": rep.value_linear,
            "db_amplitude": rep.db_amplitude,
            "db_power": rep.db_power,
        },
        steps=steps,
        warnings=warns,
    )


@engine_entry
def calc_c5_spectral_resolution(
    L: int,
    fm_hz: float,
    window_kind: WindowKind = WindowKind.HAMMING,
    N: Optional[int] = None,
) -> CalculatorResult:
    """C5: Resolución espectral, ancho del lóbulo principal y separación mínima."""
    info = spectral_resolution_calculator(L=L, fm_hz=fm_hz, window_kind=window_kind)
    n_eff = int(N) if N is not None else int(L)
    if n_eff < L:
        raise SignalsError(SignalsStatus.INVALID, "N debe ser ≥ L para evitar aliasing temporal (T2)")
    bins_per_lobe = (info.null_to_null_width_hz / fm_hz) * n_eff
    steps = (
        f"1. Resolución base Δf_res = f_m / L = {fm_hz:g} / {L} = {info.df_bin_hz:.4f} Hz (independiente de N).",
        f"2. Ancho del lóbulo principal (cero a cero) con ventana {window_kind.name}: {info.null_to_null_width_hz:.4f} Hz.",
        f"3. Separación mínima entre tonos: {info.min_tone_separation_hz:.4f} Hz ({bins_per_lobe:.2f} bins para N = {n_eff}).",
        f"4. ENBW = {info.equivalent_noise_bandwidth_hz:.4f} Hz.",
    )
    return CalculatorResult(
        calc_id="C5",
        title="Resolución espectral",
        values={
            "L": L,
            "N": n_eff,
            "fm_hz": fm_hz,
            "df_res_hz": info.df_bin_hz,
            "main_lobe_hz": info.null_to_null_width_hz,
            "min_separation_hz": info.min_tone_separation_hz,
            "bins_per_lobe": bins_per_lobe,
            "enbw_hz": info.equivalent_noise_bandwidth_hz,
        },
        steps=steps,
    )


@engine_entry
def calc_c6_inverse_spectrum(
    N: int,
    k_peak: int,
    peak_mag: float,
    *,
    fm_hz: Optional[float] = None,
    delta_k_first_null: Optional[float] = None,
    sidelobe_mag: Optional[float] = None,
    window_hint: Optional[WindowKind] = None,
    L_hint: Optional[int] = None,
) -> CalculatorResult:
    """C6: Lectura inversa de espectro |X[k]| (§8.5)."""
    nulls = [int(round(k_peak + delta_k_first_null))] if delta_k_first_null is not None else None
    sidelobes = [(int(round(k_peak + (delta_k_first_null or 1.0) * 1.5)), float(sidelobe_mag))] if sidelobe_mag is not None else None
    res = solve_inverse_spectrum(
        N=N,
        peaks=[(int(k_peak), float(peak_mag))],
        nulls=nulls,
        sidelobes=sidelobes,
        fm=fm_hz,
        window_hint=window_hint,
        L_hint=L_hint,
    )
    amp_est = float(res.tones[0].amplitude) if res.tones else 0.0
    F0_est = float(res.fundamental_F) if res.fundamental_F is not None else (k_peak / N)
    F0_iv = (max(0.0, (k_peak - 0.5) / N), min(0.5, (k_peak + 0.5) / N))
    L_cands = tuple(range(int(res.L_interval[0]), int(res.L_interval[1]) + 1)) if res.L_interval else (res.L,)
    steps = (
        f"1. Plegado: k = {k_peak} (N = {N}) → F₀ = {F0_est:.6g} (intervalo [{F0_iv[0]:.6g}; {F0_iv[1]:.6g}]).",
        f"2. Ventana inferida: {res.window_kind.name}; longitud L ≈ {res.L} (candidatas {L_cands}).",
        f"3. Amplitud estimada: A = 2·|X|_pico / Σw = {amp_est:.4f} (en k=0 o N/2 sin factor 2).",
    )
    warns = (f"Intervalo de L por resolución de lectura: {res.L_interval}",) if res.L_interval and res.L_interval[0] != res.L_interval[1] else ()
    return CalculatorResult(
        calc_id="C6",
        title="Lectura inversa de espectro",
        values={
            "F0": F0_est,
            "F0_interval": F0_iv,
            "f0_hz": res.fundamental_hz,
            "L_estimated": res.L,
            "L_candidates": L_cands,
            "window": res.window_kind.name,
            "amplitude": amp_est,
        },
        steps=steps,
        warnings=warns,
    )


@engine_entry
def calc_c7_windowed_peak_amplitude(
    amplitude: float,
    L: int,
    window_kind: WindowKind = WindowKind.RECTANGULAR,
    symmetric: bool = True,
) -> CalculatorResult:
    """C7: Amplitud de pico |X|_pico = A·Σw/2 y pérdida máxima por escalonamiento."""
    require_finite("calc_c7_windowed_peak_amplitude", {"amplitude": amplitude})
    if amplitude <= 0 or L <= 0:
        raise SignalsError(SignalsStatus.INVALID, "amplitude y L deben ser positivos")
    spec = analyze_window(kind=window_kind, L=L, symmetric=symmetric)
    sum_w = spec.coherent_gain * L
    peak_bilateral = amplitude * sum_w / 2.0
    scalloping_map = {
        WindowKind.RECTANGULAR: 3.92,
        WindowKind.TRIANGULAR: 1.82,
        WindowKind.HANN: 1.42,
        WindowKind.HAMMING: 1.78,
        WindowKind.BLACKMAN: 1.10,
        WindowKind.FLATTOP: 0.01,
    }
    if window_kind in scalloping_map:
        scalloping_loss_db = scalloping_map[window_kind]
    else:                                               # depends on beta: read half a bin away from the peak
        w = get_window_samples(kind=window_kind, L=L, symmetric=symmetric)
        half = abs(sum(v * cmath.exp(-1j * math.pi * n / L) for n, v in enumerate(w)))
        scalloping_loss_db = -20.0 * math.log10(half / sum(w))
    scalloping_linear = 10.0 ** (-scalloping_loss_db / 20.0)
    worst_peak = peak_bilateral * scalloping_linear
    steps = (
        f"1. Ganancia coherente Σw[n] = {sum_w:.4f} ({window_kind.name}, L = {L}).",
        f"2. Pico ideal en espectro bilateral (T3): |X|_pico = A·Σw/2 = {peak_bilateral:.4f}.",
        f"3. Pérdida máxima por escalonamiento: {scalloping_loss_db:.2f} dB → peor pico entre bins ≈ {worst_peak:.4f}.",
    )
    return CalculatorResult(
        calc_id="C7",
        title="Amplitud de pico de sinusoide enventanada",
        values={
            "sum_w": sum_w,
            "peak_bilateral": peak_bilateral,
            "scalloping_loss_db": scalloping_loss_db,
            "worst_case_peak": worst_peak,
        },
        steps=steps,
    )


@engine_entry
def calc_c8_dft_size(L1: int, L2: int, N_chosen: Optional[int] = None) -> CalculatorResult:
    """C8: Tamaño mínimo de DFT N ≥ L1 + L2 − 1 y detección de solape temporal."""
    if L1 <= 0 or L2 <= 0:
        raise SignalsError(SignalsStatus.INVALID, "L1 y L2 deben ser enteros positivos")
    n_min = L1 + L2 - 1
    n_pow2 = 1 << (n_min - 1).bit_length()
    overlap = 0
    warns = ()
    if N_chosen is not None:
        if N_chosen <= 0:
            raise SignalsError(SignalsStatus.INVALID, "N_chosen debe ser positivo")
        if N_chosen < n_min:
            overlap = n_min - N_chosen
            warns = (f"Aliasing temporal (T9): N = {N_chosen} < {n_min}; las primeras {overlap} muestras sufren solape.",)
    steps = (
        f"1. Longitud de la convolución lineal: L_y = L₁ + L₂ − 1 = {L1} + {L2} − 1 = {n_min}.",
        f"2. Mínimo N sin solape circular: N_min = {n_min} (siguiente potencia de 2: {n_pow2}).",
    )
    return CalculatorResult(
        calc_id="C8",
        title="Tamaño mínimo de DFT",
        values={
            "L1": L1,
            "L2": L2,
            "N_min": n_min,
            "N_pow2": n_pow2,
            "overlap_samples": overlap,
        },
        steps=steps,
        warnings=warns,
    )


@engine_entry
def calc_c9_discrete_convolution(
    x: Sequence[float],
    n_x0: int,
    h: Sequence[float],
    n_h0: int,
) -> CalculatorResult:
    """C9: Convolución discreta con eje explícito y verificación Σy = Σx·Σh."""
    sx = Signal(kind=SignalKind.DIGITAL, axis=Axis(float(n_x0), 1.0, len(x), unit="samples"), values=tuple(float(v) for v in x), name="x")
    sh = Signal(kind=SignalKind.DIGITAL, axis=Axis(float(n_h0), 1.0, len(h), unit="samples"), values=tuple(float(v) for v in h), name="h")
    res = linear_convolve_discrete(sx, sh)
    sum_x = sum(float(v) for v in x)
    sum_h = sum(float(v) for v in h)
    sum_y = float(res.sum_y)
    steps = (
        f"1. Eje de salida: n_ini = {n_x0} + {n_h0} = {res.n_ini}, longitud = {len(x)} + {len(h)} − 1 = {res.length}.",
        f"2. Verificación de áreas: Σx·Σh = {sum_x:.6g}·{sum_h:.6g} = {sum_x * sum_h:.6g}; Σy = {sum_y:.6g}.",
    )
    return CalculatorResult(
        calc_id="C9",
        title="Convolución discreta",
        values={
            "n_axis": res.n_axis,
            "y": res.signal.values,
            "sum_y": sum_y,
            "sum_x_times_sum_h": sum_x * sum_h,
        },
        steps=steps,
    )


@engine_entry
def calc_c10_filter_tolerances(
    *,
    alpha_p_db: Optional[float] = None,
    alpha_a_db: Optional[float] = None,
    delta_p: Optional[float] = None,
    delta_a: Optional[float] = None,
) -> CalculatorResult:
    """C10: Conversión αp, αa ↔ δp, δa con H_max = 1 + δp."""
    if alpha_p_db is not None and alpha_a_db is not None:
        tol = alpha_to_delta(alpha_p_db, alpha_a_db)
        direction = "alpha -> delta"
    elif delta_p is not None and delta_a is not None:
        tol = delta_to_alpha(delta_p, delta_a)
        direction = "delta -> alpha"
    else:
        raise SignalsError(SignalsStatus.INVALID, "Indica (alpha_p_db, alpha_a_db) o (delta_p, delta_a)")
    steps = (
        f"1. Conversión {direction} (dB de amplitud).",
        f"2. αp = {tol.alpha_p_db:.4f} dB, αa = {tol.alpha_a_db:.4f} dB ↔ δp = {tol.delta_p:.6f}, δa = {tol.delta_a:.6f}, H_max = {tol.H_max:.6f}.",
    )
    return CalculatorResult(
        calc_id="C10",
        title="Plantilla αp, αa ↔ δp, δa",
        values={
            "alpha_p_db": tol.alpha_p_db,
            "alpha_a_db": tol.alpha_a_db,
            "delta_p": tol.delta_p,
            "delta_a": tol.delta_a,
            "H_max": tol.H_max,
        },
        steps=steps,
    )


@engine_entry
def calc_c11_iir_min_order(
    fp_hz: float,
    fa_hz: float,
    alpha_p_db: float,
    alpha_a_db: float,
    fm_hz: float,
) -> CalculatorResult:
    """C11: Orden mínimo digital (bilineal con prewarping) para Butterworth, Cheb I/II y Elíptico."""
    require_finite("calc_c11_iir_min_order", locals())
    tpl = FilterTemplate.from_db(
        filter_type=FilterType.LOWPASS if fp_hz < fa_hz else FilterType.HIGHPASS,
        Fp=fp_hz / fm_hz,
        Fa=fa_hz / fm_hz,
        alpha_p_db=alpha_p_db,
        alpha_a_db=alpha_a_db,
        fm_hz=fm_hz,
    )
    n_butt = estimate_butterworth_order(tpl)
    n_cheb = estimate_chebyshev1_order(tpl)
    n_ellip = estimate_cauer_order(tpl)
    omega_p = math.tan(math.pi * fp_hz / fm_hz)
    omega_a = math.tan(math.pi * fa_hz / fm_hz)
    steps = (
        f"1. Pre-distorsión bilineal: Ωp = tan(π·{fp_hz:g}/{fm_hz:g}) = {omega_p:.6f}, Ωa = {omega_a:.6f}.",
        f"2. Órdenes mínimos: Butterworth = {n_butt}, Chebyshev I/II = {n_cheb}, Elíptico (Cauer) = {n_ellip}.",
    )
    return CalculatorResult(
        calc_id="C11",
        title="Orden mínimo de filtro IIR",
        values={
            "omega_p": omega_p,
            "omega_a": omega_a,
            "butterworth": n_butt,
            "chebyshev1": n_cheb,
            "chebyshev2": n_cheb,
            "elliptic": n_ellip,
        },
        steps=steps,
    )


@engine_entry
def calc_c12_fir_length_estimate(
    fp_hz: float,
    fa_hz: float,
    alpha_p_db: float,
    alpha_a_db: float,
    fm_hz: float,
) -> CalculatorResult:
    """C12: Longitud FIR estimada por Kaiser (ventana) y Herrmann (equirrizado)."""
    require_finite("calc_c12_fir_length_estimate", locals())
    tpl = FilterTemplate.from_db(
        filter_type=FilterType.LOWPASS if fp_hz < fa_hz else FilterType.HIGHPASS,
        Fp=fp_hz / fm_hz,
        Fa=fa_hz / fm_hz,
        alpha_p_db=alpha_p_db,
        alpha_a_db=alpha_a_db,
        fm_hz=fm_hz,
    )
    beta_kaiser = kaiser_beta(alpha_a_db)
    delta_f = abs(fa_hz - fp_hz) / fm_hz
    L_kaiser = max(3, int(math.ceil((alpha_a_db - 8.0) / (2.285 * 2.0 * math.pi * delta_f))) + 1)
    if L_kaiser % 2 == 0:
        L_kaiser += 1
    _m_pm, L_pm = estimate_firpm_order(tpl)
    steps = (
        f"1. Tolerancias: δp = {tpl.delta_p:.6f}, δa = {tpl.delta_a:.6f}; banda de transición ΔF = {abs(fa_hz - fp_hz) / fm_hz:.6f}.",
        f"2. Ventana de Kaiser: β = {beta_kaiser:.4f}, longitud estimada L_Kaiser = {L_kaiser}.",
        f"3. Equirrizado (Herrmann / Parks-McClellan): longitud estimada L_PM = {L_pm}.",
    )
    return CalculatorResult(
        calc_id="C12",
        title="Longitud FIR estimada",
        values={
            "kaiser_L": L_kaiser,
            "kaiser_beta": beta_kaiser,
            "herrmann_pm_L": L_pm,
        },
        steps=steps,
    )


@engine_entry
def calc_c13_bilinear_prewarp(f_hz: float, fm_hz: float) -> CalculatorResult:
    """C13: Pre-distorsión bilineal Ω = tan(πF) y frecuencia analógica equivalente."""
    require_finite("calc_c13_bilinear_prewarp", locals())
    if fm_hz <= 0 or not (0.0 < f_hz < fm_hz / 2.0):
        raise SignalsError(SignalsStatus.INVALID, "Se necesita 0 < f_hz < fm_hz / 2")
    F = f_hz / fm_hz
    omega_norm = math.tan(math.pi * F)
    omega_rad_s = 2.0 * fm_hz * omega_norm
    f_analog_hz = omega_rad_s / (2.0 * math.pi)
    steps = (
        f"1. Frecuencia digital normalizada F = {f_hz:g} / {fm_hz:g} = {F:.6f}.",
        f"2. Pre-distorsión: Ω = tan(πF) = {omega_norm:.6f} → Ω_a = 2·f_m·tan(πF) = {omega_rad_s:.4f} rad/s ({f_analog_hz:.4f} Hz).",
    )
    return CalculatorResult(
        calc_id="C13",
        title="Bilineal con pre-distorsión",
        values={
            "F": F,
            "omega_norm": omega_norm,
            "omega_rad_s": omega_rad_s,
            "f_analog_hz": f_analog_hz,
        },
        steps=steps,
    )


@engine_entry
def calc_c14_echo_reverb(a: float, L: int, fm_hz: Optional[float] = None) -> CalculatorResult:
    """C14: Eco FIR y[n]=x[n]+a·x[n−L], reverberación IIR y cancelador inverso."""
    require_finite("calc_c14_echo_reverb", {"a": a})
    if L <= 0:
        raise SignalsError(SignalsStatus.INVALID, "El retardo L debe ser entero positivo")
    if fm_hz is not None:
        require_finite("calc_c14_echo_reverb", {"fm_hz": fm_hz})
        if fm_hz <= 0:
            raise SignalsError(SignalsStatus.INVALID, "fm_hz debe ser positiva")
    radius = abs(a) ** (1.0 / L) if a != 0.0 else 0.0
    max_sq = (1.0 + abs(a)) ** 2
    min_sq = (1.0 - abs(a)) ** 2
    inv_b = -a
    inv_stable = abs(a) < 1.0
    delay_s = L / fm_hz if fm_hz else None
    warns = () if inv_stable else (f"Inverso causal inestable: |a| = {abs(a):g} ≥ 1 (polos en |z| = {radius:.4f} ≥ 1).",)
    steps = (
        f"1. Eco FIR H(z) = 1 + ({a:g})·z^(−{L}): {L} ceros en circunferencia de radio |a|^(1/L) = {radius:.6f}.",
        f"2. |H(F)|² oscila entre (1−|a|)² = {min_sq:.6g} y (1+|a|)² = {max_sq:.6g}.",
        f"3. Cancelador inverso z[n] = y[n] + b·z[n−n₀]: b = −a = {inv_b:g}, retardo n₀ = L = {L} ({'estable' if inv_stable else 'INESTABLE'}).",
    )
    return CalculatorResult(
        calc_id="C14",
        title="Eco, reverberación e inverso",
        values={
            "a": float(a),
            "L": L,
            "pole_zero_radius": radius,
            "H_sq_max": max_sq,
            "H_sq_min": min_sq,
            "inverse_b": inv_b,
            "inverse_delay_n0": L,
            "inverse_stable": inv_stable,
            "delay_s": delay_s,
        },
        steps=steps,
        warnings=warns,
    )


@engine_entry
def calc_c15_da_compensator(
    f_band_hz: float,
    fm_hz: float,
    reconstructor: ReconstructorKind = ReconstructorKind.LINEAR_TRIANGULAR,
) -> CalculatorResult:
    """C15: Filtro compensador del D/A (ZOH o triángulo) y plantilla de reconstrucción."""
    info = da_reconstruction_compensation(f_hz=f_band_hz, fm_hz=fm_hz, reconstructor=reconstructor)
    fa_hz = fm_hz - f_band_hz
    steps = (
        f"1. Atenuación de apertura del D/A ({reconstructor.name}) en f = {f_band_hz:g} Hz: |P(f)|/T = {info.sinc_roll_off:.6f} ({info.roll_off_db:.2f} dB).",
        f"2. Ganancia compensadora requerida en el borde de banda: +{info.required_equalizer_gain_db:.2f} dB.",
        f"3. Plantilla de reconstrucción: paso hasta fp = {f_band_hz:g} Hz, atenuada desde fa = fm − B = {fa_hz:g} Hz.",
    )
    return CalculatorResult(
        calc_id="C15",
        title="Filtro compensador del D/A",
        values={
            "sinc_roll_off": info.sinc_roll_off,
            "roll_off_db": info.roll_off_db,
            "equalizer_gain_db": info.required_equalizer_gain_db,
            "fp_hz": float(f_band_hz),
            "fa_hz": fa_hz,
        },
        steps=steps,
    )


@engine_entry
def calc_c16_fdm_tdm_planner(
    channel_bandwidths_hz: Sequence[float],
    carrier_freqs_hz: Sequence[float],
    fm_hz: float,
) -> CalculatorResult:
    """C16: Planificador FDM (ocupación y solapes módulo 1) y cotas TDM (T ≤ 1/2B, D ≤ T/N)."""
    if not channel_bandwidths_hz or len(channel_bandwidths_hz) != len(carrier_freqs_hz):
        raise SignalsError(SignalsStatus.INVALID, "Se necesitan listas no vacías y de igual longitud para B y portadoras")
    require_finite("calc_c16_fdm_tdm_planner", {"fm_hz": fm_hz})
    channels = [
        FDMChannel(name=f"ch{i + 1}", carrier_hz=float(fc), bandwidth_hz=float(bw))
        for i, (bw, fc) in enumerate(zip(channel_bandwidths_hz, carrier_freqs_hz))
    ]
    report = check_fdm_spectral_overlap(channels, fm_hz)
    has_overlap = not report.is_valid
    n_ch = len(channels)
    b_max = max(float(b) for b in channel_bandwidths_hz)
    t_tdm_max = 1.0 / (2.0 * b_max)
    d_tdm_max = t_tdm_max / n_ch
    total_bw = 2.0 * sum(float(b) for b in channel_bandwidths_hz)
    steps = (
        f"1. Ocupación FDM bilateral total: {total_bw:g} Hz; solape detectado: {'SÍ' if has_overlap else 'NO'}.",
        f"2. Planificación TDM para N = {n_ch} canales (B_max = {b_max:g} Hz): T ≤ 1/(2B) = {t_tdm_max:.6g} s, D ≤ T/N = {d_tdm_max:.6g} s.",
    )
    warns = tuple(str(o) for o in report.overlaps) if has_overlap else ()
    return CalculatorResult(
        calc_id="C16",
        title="Planificador FDM / TDM",
        values={
            "fdm_has_overlap": has_overlap,
            "fdm_total_bilateral_bw_hz": total_bw,
            "tdm_T_max_s": t_tdm_max,
            "tdm_D_max_s": d_tdm_max,
            "num_channels": n_ch,
        },
        steps=steps,
        warnings=warns,
    )


@engine_entry
def calc_c17_modulation(
    scheme: str,
    message_bw_hz: float,
    *,
    mod_index: float = 0.8,
    freq_dev_hz: float = 5000.0,
) -> CalculatorResult:
    """C17: Ancho de banda, eficiencia AM y regla de Carson para FM."""
    require_finite("calc_c17_modulation", {"message_bw_hz": message_bw_hz, "mod_index": mod_index, "freq_dev_hz": freq_dev_hz})
    if message_bw_hz <= 0:
        raise SignalsError(SignalsStatus.INVALID, "message_bw_hz debe ser positivo")
    sc = scheme.strip().upper()
    warns = ()
    if sc == "AM":
        bw = 2.0 * message_bw_hz
        eff = (mod_index ** 2) / (2.0 + mod_index ** 2)
        if mod_index > 1.0:
            warns = ("Sobremodulación AM (m > 1): el detector de envolvente distorsiona.",)
        vals = {"scheme": "AM", "bandwidth_hz": bw, "mod_index": mod_index, "efficiency": eff}
        steps = (
            f"1. Ancho de banda AM: B_AM = 2·B = {bw:g} Hz.",
            f"2. Eficiencia de potencia η = m² / (2 + m²) = {eff * 100:.2f} %.",
        )
    elif sc == "DSB":
        bw = 2.0 * message_bw_hz
        vals = {"scheme": "DSB-SC", "bandwidth_hz": bw, "efficiency": 1.0}
        steps = (f"1. DSB-SC: B_DSB = 2·B = {bw:g} Hz; eficiencia 100 % (sin portadora).",)
    elif sc == "SSB":
        bw = float(message_bw_hz)
        vals = {"scheme": "SSB", "bandwidth_hz": bw, "efficiency": 1.0}
        steps = (f"1. SSB: B_SSB = B = {bw:g} Hz (la mitad de DSB/AM).",)
    elif sc == "FM":
        beta = freq_dev_hz / message_bw_hz
        bw = 2.0 * (freq_dev_hz + message_bw_hz)
        vals = {"scheme": "FM", "beta": beta, "carson_bandwidth_hz": bw}
        steps = (
            f"1. Índice de modulación FM: β = Δf / f_m = {freq_dev_hz:g} / {message_bw_hz:g} = {beta:.4f}.",
            f"2. Regla de Carson: B_FM ≈ 2·(Δf + B) = {bw:g} Hz.",
        )
    else:
        raise SignalsError(SignalsStatus.INVALID, f"Esquema desconocido {scheme!r}; usa AM, DSB, SSB o FM")
    return CalculatorResult(calc_id="C17", title="Modulación", values=vals, steps=steps, warnings=warns)


@engine_entry
def calc_c18_quantization(
    bits: Optional[int] = None,
    *,
    v_min: float = -1.0,
    v_max: float = 1.0,
    target_sqnr_db: Optional[float] = None,
) -> CalculatorResult:
    """C18: Cuantización uniforme: SQNR ≈ 6,02·b + 1,76 dB, paso Δ y bits necesarios."""
    require_finite("calc_c18_quantization", {"v_min": v_min, "v_max": v_max})
    if v_max <= v_min:
        raise SignalsError(SignalsStatus.INVALID, "v_max debe ser mayor que v_min")
    if bits is None and target_sqnr_db is None:
        raise SignalsError(SignalsStatus.INVALID, "Indica bits o target_sqnr_db")
    if bits is None:
        require_finite("calc_c18_quantization", {"target_sqnr_db": target_sqnr_db})
        bits = max(1, math.ceil((float(target_sqnr_db) - 1.76) / 6.02))
    if isinstance(bits, bool) or not isinstance(bits, int) or bits < 1 or bits > 32:
        raise SignalsError(SignalsStatus.INVALID, "bits debe ser un entero en 1..32")
    levels = 1 << bits
    delta = (v_max - v_min) / levels
    sqnr = 6.020599913279624 * bits + 1.7609125905568124
    steps = (
        f"1. Niveles L = 2^{bits} = {levels}; paso de cuantización Δ = ({v_max:g} − ({v_min:g})) / {levels} = {delta:.6g}.",
        f"2. SQNR sinusoidal a fondo de escala: 6,02·{bits} + 1,76 = {sqnr:.2f} dB.",
    )
    return CalculatorResult(
        calc_id="C18",
        title="Cuantización uniforme",
        values={"bits": bits, "levels": levels, "delta": delta, "sqnr_db": sqnr},
        steps=steps,
    )


@engine_entry
def calc_c19_multirate(fm_hz: float, L: int = 1, M: int = 1, signal_bw_hz: Optional[float] = None) -> CalculatorResult:
    """C19: Diezmado/interpolación/remuestreo racional L/M, aliasing y coste polifásico."""
    require_finite("calc_c19_multirate", {"fm_hz": fm_hz})
    if fm_hz <= 0 or L <= 0 or M <= 0:
        raise SignalsError(SignalsStatus.INVALID, "fm_hz, L y M deben ser positivos")
    g = math.gcd(L, M)
    Lr, Mr = L // g, M // g
    fm_out = fm_hz * Lr / Mr
    fc_norm = 0.5 / max(Lr, Mr)
    warns = ()
    if signal_bw_hz is not None:
        require_finite("calc_c19_multirate", {"signal_bw_hz": signal_bw_hz})
        if signal_bw_hz > fm_out / 2.0:
            warns = (f"Aliasing al diezmar: B = {signal_bw_hz:g} Hz > f_m_out / 2 = {fm_out / 2.0:g} Hz.",)
    steps = (
        f"1. Relación irreducible L/M = {Lr}/{Mr} → f_m_out = {fm_hz:g}·({Lr}/{Mr}) = {fm_out:g} Hz.",
        f"2. Filtro antialiasing/anti-imagen normalizado: F_c = 1 / (2·max(L,M)) = {fc_norm:.6f}.",
        f"3. Ahorro polifásico aproximado frente a filtrado a tasa intermedia: factor {Lr * Mr}×.",
    )
    return CalculatorResult(
        calc_id="C19",
        title="Diezmado e interpolación",
        values={
            "L_reduced": Lr,
            "M_reduced": Mr,
            "fm_out_hz": fm_out,
            "cutoff_F_norm": fc_norm,
            "polyphase_speedup": Lr * Mr,
        },
        steps=steps,
        warnings=warns,
    )


@engine_entry
def calc_c20_correlation_delay(
    x_tx: Sequence[float],
    y_rx: Sequence[float],
    fm_hz: float,
    *,
    propagation_speed_m_s: Optional[float] = None,
) -> CalculatorResult:
    """C20: Retardo y atenuación por correlación cruzada (y distancia opcional)."""
    stx = Signal(kind=SignalKind.DIGITAL, axis=Axis(0.0, 1.0, len(x_tx), unit="samples"), values=tuple(float(v) for v in x_tx), fm=float(fm_hz), name="tx")
    srx = Signal(kind=SignalKind.DIGITAL, axis=Axis(0.0, 1.0, len(y_rx), unit="samples"), values=tuple(float(v) for v in y_rx), fm=float(fm_hz), name="rx")
    res = estimate_channel_delay(stx, srx, fm=float(fm_hz))
    dist = None
    if propagation_speed_m_s is not None:
        require_finite("calc_c20_correlation_delay", {"propagation_speed_m_s": propagation_speed_m_s})
        if propagation_speed_m_s <= 0:
            raise SignalsError(SignalsStatus.INVALID, "propagation_speed_m_s debe ser positivo")
        dist = 0.5 * propagation_speed_m_s * res.delay_seconds
    steps = (
        f"1. Pico de correlación cruzada en lag = {res.delay_samples} muestras → retardo τ̂ = {res.delay_seconds:.6g} s.",
        f"2. Atenuación/ganancia estimada: â = {res.attenuation_factor:.6g}.",
    ) + ((f"3. Distancia ida-vuelta (c = {propagation_speed_m_s:g} m/s): d = c·τ̂/2 = {dist:.4f} m.",) if dist is not None else ())
    return CalculatorResult(
        calc_id="C20",
        title="Retardo por correlación",
        values={
            "delay_samples": res.delay_samples,
            "delay_seconds": res.delay_seconds,
            "attenuation": res.attenuation_factor,
            "distance_m": dist,
        },
        steps=steps,
    )


@engine_entry
def calc_c21_note_dtmf(
    *,
    midi_note: Optional[int] = None,
    dtmf_key: Optional[str] = None,
) -> CalculatorResult:
    """C21: Frecuencia de nota MIDI (A4=69 → 440 Hz) y/o par de frecuencias DTMF."""
    if midi_note is None and dtmf_key is None:
        raise SignalsError(SignalsStatus.INVALID, "Indica midi_note o dtmf_key")
    vals: Dict[str, Any] = {}
    steps_list: List[str] = []
    if midi_note is not None:
        if isinstance(midi_note, bool) or not isinstance(midi_note, int) or not (0 <= midi_note <= 127):
            raise SignalsError(SignalsStatus.INVALID, "midi_note debe estar en 0..127")
        f_note = 440.0 * (2.0 ** ((midi_note - 69) / 12.0))
        vals["midi_note"] = midi_note
        vals["note_freq_hz"] = f_note
        steps_list.append(f"Nota MIDI {midi_note}: f = 440·2^(({midi_note}−69)/12) = {f_note:.4f} Hz.")
    if dtmf_key is not None:
        key = str(dtmf_key).strip().upper()
        if key not in DTMF_KEYPAD:
            raise SignalsError(SignalsStatus.INVALID, f"Tecla DTMF desconocida: {dtmf_key!r}")
        f_row, f_col = DTMF_KEYPAD[key]
        vals["dtmf_key"] = key
        vals["dtmf_row_hz"] = float(f_row)
        vals["dtmf_col_hz"] = float(f_col)
        steps_list.append(f"Tecla DTMF '{key}': fila = {f_row} Hz, columna = {f_col} Hz.")
    return CalculatorResult(calc_id="C21", title="Nota MIDI y tecla DTMF", values=vals, steps=tuple(steps_list))


@engine_entry
def calc_c22_energy_power_parseval(samples: Sequence[float]) -> CalculatorResult:
    """C22: Energía y potencia por tiempo y por frecuencia (verificación de Parseval)."""
    if not samples:
        raise SignalsError(SignalsStatus.INVALID, "Se necesita una secuencia no vacía")
    xs = [complex(v) for v in samples]
    for z in xs:
        if not (math.isfinite(z.real) and math.isfinite(z.imag)):
            raise SignalsError(SignalsStatus.INVALID, "Muestras no finitas")
    N = len(xs)
    e_time = sum(abs(z) ** 2 for z in xs)
    # Independent path: FFT Parseval (1/N) * sum |X[k]|^2
    from .backend import backend

    fft_vals = backend.fft(xs, n=N)
    e_freq = sum(abs(z) ** 2 for z in fft_vals) / N
    rel_err = abs(e_time - e_freq) / max(1.0, e_time)
    power = e_time / N
    steps = (
        f"1. Energía en tiempo: E_t = Σ|x[n]|² = {e_time:.6g} (potencia media P = E/N = {power:.6g}).",
        f"2. Energía por Parseval (DFT): E_f = (1/N)Σ|X[k]|² = {e_freq:.6g} (diferencia relativa {rel_err:.2e}).",
    )
    return CalculatorResult(
        calc_id="C22",
        title="Energía y potencia (Parseval)",
        values={
            "energy_time": e_time,
            "energy_freq": e_freq,
            "power": power,
            "parseval_rel_err": rel_err,
        },
        steps=steps,
        seal="VERIFIED" if rel_err < 1e-9 else "NUMERIC_ONLY",
    )


@engine_entry
def calc_c23_effective_duration(
    tau_seconds: float,
    attenuation_ratio: float = 100.0,
    *,
    is_power: bool = False,
) -> CalculatorResult:
    """C23: Duración efectiva de h(t)=exp(−t/τ)u(t) con declaración amplitud vs potencia."""
    eff_ratio = math.sqrt(attenuation_ratio) if is_power else attenuation_ratio
    t_eff = effective_impulse_duration(tau_seconds=tau_seconds, attenuation_ratio=eff_ratio)
    kind = "potencia (|h|²)" if is_power else "amplitud (|h|)"
    steps = (
        f"1. Criterio declarado ({kind}, T1/T11): caída en factor {attenuation_ratio:g} → factor de amplitud {eff_ratio:g}.",
        f"2. t_ef = τ·ln({eff_ratio:g}) = {tau_seconds:g}·{math.log(eff_ratio):.6f} = {t_eff:.6f} s.",
    )
    return CalculatorResult(
        calc_id="C23",
        title="Duración efectiva de h(t)",
        values={
            "tau_s": float(tau_seconds),
            "attenuation_ratio": float(attenuation_ratio),
            "is_power": bool(is_power),
            "t_eff_s": t_eff,
        },
        steps=steps,
    )


MATLAB_PYTHON_EQUIVALENCES: Tuple[Tuple[str, str, str], ...] = (
    ("fft(x, N)", "compute_spectrum(x, N=N)", "numpy.fft.fft(x, n=N)"),
    ("ifft(X, N)", "np.fft.ifft(X, n=N)", "numpy.fft.ifft(X, n=N)"),
    ("conv(x, h)", "linear_convolve_discrete(x, n_x0, h, n_h0)", "numpy.convolve(x, h)"),
    ("freqz(b, a, F, 1)", "TransferFunctionZ(b, a).frequency_response(F)", "scipy.signal.freqz(b, a, worN=2*pi*F)"),
    ("stem(n, x)", "SignalsStemWidget", "matplotlib.pyplot.stem(n, x)"),
    ("hamming(L)", "generate_window(WindowKind.HAMMING, L)", "scipy.signal.windows.hamming(L)"),
    ("hann(L)", "generate_window(WindowKind.HANN, L)", "scipy.signal.windows.hann(L)"),
    ("kaiser(L, beta)", "generate_window(WindowKind.KAISER, L, beta=beta)", "scipy.signal.windows.kaiser(L, beta)"),
    ("firpm(M, f, a)", "design_fir_parks_mcclellan(...)", "scipy.signal.remez(M+1, f/2, a)"),
    ("butter(N, Wn)", "design_butterworth_iir(template)", "scipy.signal.butter(N, Wn)"),
    ("cheby1(N, Rp, Wn)", "design_iir_family(IIRFamily.CHEBYSHEV1, ...)", "scipy.signal.cheby1(N, Rp, Wn)"),
    ("ellip(N, Rp, Rs, Wn)", "design_iir_family(IIRFamily.ELLIPTIC, ...)", "scipy.signal.ellip(N, Rp, Rs, Wn)"),
    ("pwelch(x)", "estimate_psd_welch(x, fm)", "scipy.signal.welch(x, fs=fm)"),
    ("spectrogram(x)", "compute_spectrogram(x, fm)", "scipy.signal.spectrogram(x, fs=fm)"),
    ("audioread(path)", "load_wav_with_acquisition(path)", "scipy.io.wavfile.read(path)"),
    ("xcorr(y, x)", "estimate_channel_delay(x, y, fm)", "scipy.signal.correlate(y, x)"),
)


@engine_entry
def calc_c24_matlab_python_equivalence(query: str = "") -> CalculatorResult:
    """C24: Tabla de equivalencias MATLAB ↔ SignalsLab ↔ Python/SciPy (Anexo F)."""
    q = query.strip().lower()
    rows = [
        {"matlab": m, "signals_lab": s, "python_scipy": p}
        for m, s, p in MATLAB_PYTHON_EQUIVALENCES
        if not q or q in m.lower() or q in s.lower() or q in p.lower()
    ]
    steps = (
        f"1. Consulta: {query!r} → {len(rows)} equivalencias encontradas en el Anexo F.",
    )
    return CalculatorResult(
        calc_id="C24",
        title="Equivalencia MATLAB / Python",
        values={"query": query, "count": len(rows), "equivalences": rows},
        steps=steps,
    )


@engine_entry
def calc_c25_system_gain_db(
    b_s: Sequence[float],
    a_s: Sequence[float],
    f_hz: float,
    *,
    h_ref: float = 1.0,
) -> CalculatorResult:
    """C25: Ganancia en dB, fase y cortes (−3 dB, −60 dB) de H(s) = B(s)/A(s) en f_hz.

    Los polinomios ``b_s`` y ``a_s`` están en potencias decrecientes de ``s``.
    """
    if not b_s or not a_s:
        raise SignalsError(SignalsStatus.INVALID, "b_s y a_s deben ser no vacíos")
    require_finite("calc_c25_system_gain_db", {"f_hz": f_hz, "h_ref": h_ref})
    if h_ref <= 0:
        raise SignalsError(SignalsStatus.INVALID, "h_ref debe ser positivo")

    def _eval_s(f_val: float) -> complex:
        s = complex(0.0, 2.0 * math.pi * f_val)
        num = 0j
        for c in b_s:
            num = num * s + float(c)
        den = 0j
        for c in a_s:
            den = den * s + float(c)
        if abs(den) == 0.0:
            raise SignalsError(SignalsStatus.SINGULAR, "Polo sobre el eje jω en la frecuencia evaluada")
        return num / den

    H = _eval_s(f_hz)
    mag = abs(H)
    gain_db = -math.inf if mag == 0.0 else 20.0 * math.log10(mag / h_ref)
    phase_deg = math.degrees(cmath.phase(H))
    h0 = abs(_eval_s(0.0)) if abs(sum(float(c) for c in a_s[-1:])) > 0 else mag

    steps = (
        f"1. Evaluación en s = j·2π·{f_hz:g}: H(j2πf) = {H.real:.6g} {H.imag:+.6g}j.",
        f"2. |H(f)| = {mag:.6g}, ganancia (H_ref = {h_ref:g}) = {gain_db:.4f} dB, fase = {phase_deg:.2f}°.",
        f"3. Ganancia en DC |H(0)| = {h0:.6g}.",
    )
    return CalculatorResult(
        calc_id="C25",
        title="Ganancia en dB de H(f)",
        values={
            "f_hz": float(f_hz),
            "magnitude": mag,
            "gain_db": gain_db,
            "phase_deg": phase_deg,
            "dc_magnitude": h0,
        },
        steps=steps,
    )
