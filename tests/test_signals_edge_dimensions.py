# SPDX-License-Identifier: MIT
"""Pruebas de borde por familia del motor de SignalsLab (SIG-GAP-04 punto 3, 2026-12-20).

Cada prueba se llama ``test_<familia>__<dimensión>`` y la matriz
``tools/signals_edge_matrix.py`` la asigna a su celda (las celdas sin prueba llevan
«no aplica» con motivo). Dimensiones: señal corta, Nyquist, aliasing, ventana degenerada,
polos en la frontera, cuantización extrema, canal/sistema mal condicionado, BER baja,
semillas.

Los valores esperados vienen de fórmulas cerradas independientes del código probado
(se indica en cada prueba). Esta auditoría encontró y corrigió dos defectos:
ventanas de Hann/Blackman simétricas de L = 2 idénticamente nulas aceptadas en silencio
(ENBW = 1 falso) y ``simulate_monte_carlo_ber`` sustituyendo ``num_symbols <= 0`` por 500.

Límites: cada prueba ejercita el borde nombrado en las instancias escritas; no recorre
todo el espacio de parámetros.
"""
from __future__ import annotations

import cmath
import math

import numpy as np
import pytest

from academic_core.domain.signals import (
    adaptive_filtering as AF, carrier_symbol_synchronization as CS, channel_coding as CC, conv, conv_view,
    discrete_transforms as DT, fir_design as FD, fixed_point_dsp as FP, iir_design as ID, iir_prototypes as IP,
    library as LIB, mimo_communications as MI, modulation as MOD, monte_carlo_ber as MC, multirate as MR,
    ofdm_modulation as OF, parameter_estimation as PE, quantize as Q, sampling as SMP, sensor_array_processing as SA,
    signal_detection as SD, spectrum as SPC, stft as ST, stochastic_processes as SPR, transfer_function as TF,
    trs_advanced as TA, welch as WE, wiener_filtering as WF, windows as W)
from academic_core.domain.signals.errors import SignalsError
from academic_core.domain.signals.model import Axis, Signal, SignalKind
from academic_core.domain.signals.template import FilterTemplate, FilterType

WK = W.WindowKind


def sig(values, fm=None):
    return Signal(kind=SignalKind.DIGITAL, axis=Axis(origin=0.0, step=1.0, count=len(values), unit="samples"),
                  values=tuple(values), fm=fm)


def qfunc(x):  # oráculo independiente: Q(x) = ½ erfc(x/√2)
    return 0.5 * math.erfc(x / math.sqrt(2.0))


# ============================================================ biblioteca de señales
def test_biblioteca__corta():
    assert LIB.cosine_n(count=1).values == (1.0,)
    for bad in (lambda: LIB.cosine_n(count=0), lambda: LIB.pulse_pL(0)):
        with pytest.raises(SignalsError):
            bad()


def test_biblioteca__nyquist():
    assert LIB.cosine_n(F=0.5, count=6).values == pytest.approx((1, -1, 1, -1, 1, -1), abs=1e-12)


def test_biblioteca__aliasing():
    """cos(2π·1,1·n) ≡ cos(2π·0,1·n): F y F + 1 son la misma secuencia."""
    a, b = LIB.cosine_n(F=1.1, count=40).values, LIB.cosine_n(F=0.1, count=40).values
    assert a == pytest.approx(b, abs=1e-12)


def test_biblioteca__semillas():
    from academic_core.domain.signals.audio_synthesis import AudioSynthesizer as A
    for gen in (A.generate_white_noise, A.generate_pink_noise):
        a = gen(duration_s=0.01, sample_rate=8000, seed=1)
        assert a == gen(duration_s=0.01, sample_rate=8000, seed=1) and a != gen(duration_s=0.01, sample_rate=8000, seed=2)


# ============================================================ LTI, convolución, TF
def test_lti__corta():
    assert conv_view.linear_convolve_discrete(sig([3.0]), sig([-2.0])).signal.values == (-6.0,)
    with pytest.raises(SignalsError):
        conv_view.linear_convolve_discrete(sig([]), sig([1.0]))


def test_lti__nyquist():
    """H(e^{jπ}) = Σ h[n](−1)ⁿ: tren de deltas con retardos enteros evaluado en ω = π."""
    h = [0.5, 0.3, -0.2, 0.1]
    taps = [(v, float(k)) for k, v in enumerate(h)]
    assert TF.delta_train_response(taps, math.pi) == pytest.approx(0.5 - 0.3 - 0.2 - 0.1, abs=1e-12)


def test_lti__polos():
    assert TF.poles_are_stable([1j, 0.5]) is False  # |p| = 1 no es estable (BIBO)
    assert TF.poles_are_stable([0.999999]) is True
    assert TF.residuez([1.0], [1.0, -1.0]).is_stable is False  # integrador: polo en z = 1


def test_lti__mal_condicionado():
    """(z−1)⁴: raíces múltiples, mal condicionadas (cada una se desvía ~1e-4); el motor las
    reagrupa en una raíz de multiplicidad 4."""
    roots = TF.find_polynomial_roots([1.0, -4.0, 6.0, -4.0, 1.0])
    grupos = TF.group_root_multiplicities(roots)
    assert len(grupos) == 1 and grupos[0][1] == 4 and abs(grupos[0][0] - 1) < 1e-3


def test_lti__semillas():
    """El verificador empírico de propiedades usa entradas sembradas: misma semilla, mismo
    informe; un sistema lineal e invariante pasa con cualquier semilla."""
    from academic_core.domain.signals.lti import verify_discrete_system_properties as v

    def sistema(x):
        return [x[n] + 0.5 * (x[n - 1] if n else 0.0) for n in range(len(x))]
    a = v(sistema, seed=11)
    assert a == v(sistema, seed=11)
    assert all(v(sistema, seed=s).is_linear and v(sistema, seed=s).is_time_invariant for s in (1, 2, 3))


# ============================================================ espectro y ventanas
def test_espectro__corta():
    assert SPC.compute_spectrum(sig([2.0])).values == [2.0]


def test_espectro__nyquist():
    v = SPC.compute_spectrum(sig([1, -1] * 4)).values
    assert v[4] == pytest.approx(8.0) and max(abs(x) for i, x in enumerate(v) if i != 4) < 1e-12


def test_espectro__aliasing():
    """F = 0,6 con N = 10 aparece en los bins 4 y 6, como F = 0,4."""
    m = SPC.compute_spectrum(LIB.cosine_n(F=0.6, count=10)).magnitudes
    m2 = SPC.compute_spectrum(LIB.cosine_n(F=0.4, count=10)).magnitudes
    assert m == pytest.approx(m2, abs=1e-9) and m[4] == pytest.approx(5.0) and m[6] == pytest.approx(5.0)


def test_espectro__ventana():
    """L = 1: ventana trivial [1]; Hann y Blackman simétricas de L = 2 son nulas: se rechazan."""
    s = W.analyze_window(WK.HAMMING, 1)
    assert W.get_window_samples(WK.HAMMING, 1) == [1.0] and s.coherent_gain == 1.0 and s.enbw == 1.0
    for k in (WK.HANN, WK.BLACKMAN):
        for sym in (True, False):
            with pytest.raises(SignalsError, match="degenerate"):
                W.analyze_window(k, 2, sym)
    with pytest.raises(SignalsError):
        SPC.compute_spectrum(sig([1.0, 1.0]), window=WK.HANN)
    with pytest.raises(SignalsError):
        W.analyze_window(WK.HAMMING, 0)


def test_espectro__semillas():
    from academic_core.domain.signals.dtmf_sequences import DTMFSequenceDialer as D
    a = D.dial_sequence("19", snr_db=10.0, seed=3)
    assert a == D.dial_sequence("19", snr_db=10.0, seed=3) and a != D.dial_sequence("19", snr_db=10.0, seed=4)


# ============================================================ muestreo y cuantización
def test_muestreo__corta():
    r = Q.uniform_quantize(sig([0.3]), 3)
    assert len(r.quantized_signal.values) == 1


def test_muestreo__nyquist():
    """Convenio del curso (f_m ≥ 2·f_max): f_m = 2·f no es aliasing, pero el motor lo marca
    como muestreo crítico. Comprobación independiente del aviso: las muestras de
    sen(2π f n/f_m) con f_m = 2f son nulas y las de cos(2π f n/f_m + φ) valen cos φ·(−1)^n."""
    v = SMP.evaluate_sampling_nyquist([300.0, 1000.0], 2000.0)
    assert v.has_aliasing is False and v.is_clean is True
    assert v.is_critical and v.critical_tones == (1000.0,)
    assert v.critical_warning is not None and "f_m/2" in v.critical_warning
    for fm in (1999.0, 2001.0):
        w = SMP.evaluate_sampling_nyquist([1000.0], fm)
        assert not w.is_critical and w.critical_warning is None
    assert SMP.evaluate_sampling_nyquist([1000.0], 1999.0).has_aliasing is True
    assert SMP.evaluate_sampling_nyquist([0.0], 2000.0).is_critical is False
    f, fm, phi = 1000.0, 2000.0, 0.7
    assert max(abs(math.sin(2 * math.pi * f * n / fm)) for n in range(64)) < 1e-12
    for n in range(64):
        assert math.cos(2 * math.pi * f * n / fm + phi) == pytest.approx(math.cos(phi) * (-1) ** n, abs=1e-12)


def test_muestreo__aliasing():
    v = SMP.evaluate_sampling_nyquist([1200.0], 2000.0)
    assert v.aliased_tones == [(1200.0, 800.0)] and conv.apparent_frequency(1200.0, 2000.0) == pytest.approx(800.0)


def test_muestreo__cuantizacion():
    """1 bit: mid-tread {−1, 0}, mid-rise {±½}; 0 y 33 bits se rechazan; con 24 bits el error
    es ≤ Δ/2 = 2^-24."""
    assert Q.uniform_quantize(sig([-0.9, -0.1, 0.1, 0.9]), 1).quantized_signal.values == (-1.0, 0.0, 0.0, 0.0)
    assert Q.uniform_quantize(sig([-0.9, -0.1, 0.1, 0.9]), 1, mid_tread=False).quantized_signal.values == (
        -0.5, -0.5, 0.5, 0.5)
    for b in (0, 33):
        with pytest.raises(SignalsError):
            Q.uniform_quantize(sig([0.1]), b)
    x = 0.123456789
    assert abs(Q.uniform_quantize(sig([x]), 24).quantized_signal.values[0] - x) <= 2.0 ** -24 + 1e-15
    from academic_core.domain.signals.audio_dither import AudioDitherQuantizer, DitherKind
    for b in (0, 17, 4.5):  # antes se recortaba en silencio a [1, 16]
        with pytest.raises(SignalsError):
            AudioDitherQuantizer.quantize([0.1, 0.2], bits=b, dither_kind=DitherKind.NONE)
    assert set(AudioDitherQuantizer.quantize([0.3, -0.7, 0.9], bits=1).quantized_samples) <= {-1.0, 0.0}


def test_muestreo__semillas():
    from academic_core.domain.signals.audio_dither import AudioDitherQuantizer, DitherKind
    x = [0.3 * math.sin(0.05 * n) for n in range(200)]
    a = AudioDitherQuantizer.quantize(x, bits=4, dither_kind=DitherKind.TPDF, seed=1).quantized_samples
    assert a == AudioDitherQuantizer.quantize(x, bits=4, dither_kind=DitherKind.TPDF, seed=1).quantized_samples
    assert a != AudioDitherQuantizer.quantize(x, bits=4, dither_kind=DitherKind.TPDF, seed=2).quantized_samples


# ============================================================ modulación y multiplexación
def test_modulacion__corta():
    mux, rep = MOD.tdm_multiplex([[1.0], [2.0], [3.0]], 8000.0)
    assert mux == [1.0, 2.0, 3.0] and rep.aggregate_rate_hz == 24000.0
    with pytest.raises(SignalsError):
        MOD.tdm_multiplex([], 8000.0)


def test_modulacion__nyquist():
    """DSB en 3 kHz con B = 1 kHz ocupa hasta 4 kHz: f_m = 8 kHz es justo el límite."""
    assert MOD.check_fdm_spectral_overlap([MOD.FDMChannel("a", 1000.0, 3000.0)], 8000.0).is_valid


def test_modulacion__aliasing():
    r = MOD.check_fdm_spectral_overlap([MOD.FDMChannel("a", 1000.0, 3000.0)], 7000.0)
    assert not r.is_valid and r.overlaps[0][1] == "nyquist"


def test_modulacion__semillas():
    from academic_core.domain.signals.trs_digital import ModulationKind, simulate_noisy_constellation as nube
    k = list(ModulationKind)[0]
    a = nube(k, 8.0, num_symbols=200, seed=5)
    assert a == nube(k, 8.0, num_symbols=200, seed=5) and a != nube(k, 8.0, num_symbols=200, seed=6)


# ============================================================ FIR
def test_fir__corta():
    """L = 1 por ventana: h[0] = 2·F_c (sinc en el origen)."""
    assert FD.design_fir_window(0.25, 1, WK.HAMMING).b_coefficients == pytest.approx([0.5])


def test_fir__nyquist():
    for fc in (0.0, 0.5):
        with pytest.raises(SignalsError):
            FD.design_fir_window(fc, 11, WK.HAMMING)
    with pytest.raises(SignalsError, match="odd length"):  # tipo II: cero obligado en F = ½
        FD.design_fir_window(0.25, 10, WK.HAMMING, FilterType.HIGHPASS)


def test_fir__ventana():
    with pytest.raises(SignalsError, match="degenerate"):
        FD.design_fir_window(0.25, 2, WK.HANN)


# ============================================================ IIR
def _tmpl(fp, fa, ap=1.0, aa=40.0):
    return FilterTemplate.from_db(filter_type=FilterType.LOWPASS, Fp=fp, Fa=fa, alpha_p_db=ap, alpha_a_db=aa)


def test_iir__nyquist():
    """Borde de parada en F = ½: la bilineal lleva los ceros de Butterworth a z = −1."""
    r = ID.design_butterworth_iir(_tmpl(0.4, 0.5))
    assert r.is_stable and IP.iir_magnitude_response(r, [0.5])[0] < 1e-6


def test_iir__polos():
    """Transición estrecha a baja frecuencia: polos a 1,3·10⁻³ del círculo, todos dentro."""
    r = ID.design_butterworth_iir(_tmpl(0.001, 0.002))
    assert r.is_stable and 0.99 < r.max_pole_modulus < 1.0


def test_iir__mal_condicionado():
    """Orden 65 (plantilla de P11): en SOS sigue estable y cumple la plantilla medida."""
    t = FilterTemplate.from_db(filter_type=FilterType.LOWPASS, Fp=3700 / 16000, Fa=4000 / 16000,
                               alpha_p_db=1.0, alpha_a_db=60.0)
    r = ID.design_butterworth_iir(t)
    assert r.order == 65 and r.is_stable and r.max_pole_modulus < 1
    hp, ha = IP.iir_magnitude_response(r, [t.Fp, t.Fa])  # pico 1 (Butterworth): α en dB respecto a 1
    assert hp >= 10 ** (-1.0 / 20) - 1e-9 and ha <= 10 ** (-60.0 / 20) + 1e-12


# ============================================================ STFT y Welch
def test_stft__corta():
    with pytest.raises(SignalsError):
        ST.compute_stft(sig([1.0] * 10), window_length=64)
    with pytest.raises(SignalsError):
        WE.estimate_psd_welch(sig([1.0] * 10), segment_length=128)


def test_stft__nyquist():
    r = WE.estimate_psd_welch(sig([(-1.0) ** n for n in range(512)], fm=1000.0), segment_length=64)
    k = max(range(len(r.psd_v2_per_hz)), key=r.psd_v2_per_hz.__getitem__)
    assert r.freqs_hz[k] == pytest.approx(500.0)


def test_stft__ventana():
    """Ventana de 1 muestra: válida; salto mayor que la ventana: no COLA; Hann L = 2: rechazada."""
    assert ST.compute_stft(sig([1.0] * 10), window_length=1, hop_size=1) is not None
    rep = ST.cola_report(WK.HANN, 16, 32)
    assert rep.is_constant is False and rep.min_sum == 0.0
    with pytest.raises(SignalsError):
        ST.compute_stft(sig([1.0] * 10), window_length=2, hop_size=1, window_kind=WK.HANN)


# ============================================================ multirrate
def test_multirrate__corta():
    assert len(MR.downsample(sig([1.0, 2.0]), 4).values) == 1
    with pytest.raises(SignalsError):
        MR.downsample(sig([1.0, 2.0]), 0)


def test_multirrate__nyquist():
    assert MR.upsample(sig([1.0] * 4), 2, anti_image=False).values == (1.0, 0.0) * 4


def test_multirrate__aliasing():
    """F = 0,4 diezmada por 2 sin filtro: 0,8 se pliega a 0,2."""
    y = MR.downsample(sig([math.cos(2 * math.pi * 0.4 * n) for n in range(40)]), 2, anti_alias=False).values
    assert y == pytest.approx([math.cos(2 * math.pi * 0.2 * m) for m in range(20)], abs=1e-9)


# ============================================================ procesos estocásticos (TRS-1)
def test_procesos__corta():
    with pytest.raises(SignalsError):
        SPR.estimate_autocorrelation([1.0, 2.0], 5)
    assert SPR.estimate_autocorrelation([1.0], 0).biased == [0.0]


def test_procesos__nyquist():
    """S(½) de AR(1) = σ²/(1 + a)²."""
    assert SPR.theoretical_psd_ar1(0.5, 1.0, [0.5]) == pytest.approx([1 / 2.25])


def test_procesos__polos():
    """Polo en z = 1 (a = 1): no estacionario, se rechaza; a = 0,999: r(0) = σ²/(1 − a²)."""
    with pytest.raises(SignalsError):
        SPR.generate_ar1_process(1.0, 1.0, 10, 1)
    with pytest.raises(SignalsError):
        SPR.theoretical_autocorrelation_ar1(-1.0, 1.0, 2)
    assert SPR.theoretical_autocorrelation_ar1(0.999, 1.0, 1)[0] == pytest.approx(1 / (1 - 0.999 ** 2))


def test_procesos__mal_condicionado():
    sing = SPR.covariance_properties([1.0, 1.0, 1.0])  # rango 1
    assert sing.is_positive_semidefinite and abs(sing.min_eigenvalue) < 1e-12
    assert SPR.covariance_properties([1.0, 2.0]).is_positive_semidefinite is False


def test_procesos__semillas():
    a = SPR.generate_ar1_process(0.5, 1.0, 50, 7)
    assert a == SPR.generate_ar1_process(0.5, 1.0, 50, 7) and a != SPR.generate_ar1_process(0.5, 1.0, 50, 8)


# ============================================================ detección (TRS-2)
def test_deteccion__corta():
    r = SD.binary_performance_analytic([0.0], [1.0], 0.5)
    assert r.pe == pytest.approx(qfunc(1.0), rel=1e-12)  # d/(2σ) = 1
    with pytest.raises(SignalsError):
        SD.binary_performance_analytic([1.0], [1.0], 0.5)


def test_deteccion__mal_condicionado():
    for bad in (lambda: SD.cholesky_decomposition([[1.0, 1.0], [1.0, 1.0]]),
                lambda: SD.binary_performance_colored([0, 0], [1, 1], [[1.0, 1.0], [1.0, 1.0]])):
        with pytest.raises(SignalsError):
            bad()


def test_deteccion__ber_baja():
    """d = 20, σ = 0,5: P_fa = Q(20) ≈ 2,75·10⁻⁸⁹ sin subdesbordar a 0; Q⁻¹(10⁻¹⁵) por erfc."""
    r = SD.binary_performance_ml([0.0] * 4, [10.0] * 4, 0.5)
    assert r.pfa == pytest.approx(qfunc(20.0), rel=1e-9) and r.pfa > 0
    x = SD.q_inverse(1e-15)
    assert qfunc(x) == pytest.approx(1e-15, rel=1e-6)
    with pytest.raises(SignalsError):
        SD.q_inverse(0.0)


def test_deteccion__semillas():
    a = SD.simulate_detection_mc([[0.0], [1.0]], 0.5, 200, 3)
    assert a == SD.simulate_detection_mc([[0.0], [1.0]], 0.5, 200, 3)
    assert a != SD.simulate_detection_mc([[0.0], [1.0]], 0.5, 200, 4)


# ============================================================ estimación (TRS-3)
def test_estimacion__corta():
    for x in ([1.0], [1.0, -1.0]):
        with pytest.raises(SignalsError):
            PE.estimate_frequency_ml(x, 0.1)


def test_estimacion__nyquist():
    r = PE.estimate_frequency_ml([math.cos(2 * math.pi * 0.49 * n) for n in range(64)], 0.01)
    assert r.freq_norm == pytest.approx(0.49, abs=1e-6)


def test_estimacion__polos():
    """r = [1, 1, 1] (proceso perfectamente predecible): reflexión −1 (polo en el círculo) y
    error de predicción 0."""
    r = PE.levinson_durbin([1.0, 1.0, 1.0], 2)
    assert r.reflection_coeffs[0] == pytest.approx(-1.0) and r.residual_variance == pytest.approx(0.0, abs=1e-15)


def test_estimacion__mal_condicionado():
    with pytest.raises(SignalsError):
        PE.solve_linear_system([[1.0, 2.0], [2.0, 4.0]], [1.0, 2.0])


def test_estimacion__semillas():
    a = PE.amplitude_estimation_mc([1.0, 1.0], 1.0, 0.5, 50, 9)
    assert a == PE.amplitude_estimation_mc([1.0, 1.0], 1.0, 0.5, 50, 9)
    assert a != PE.amplitude_estimation_mc([1.0, 1.0], 1.0, 0.5, 50, 10)


# ============================================================ Wiener (TRS-4)
def test_wiener__corta():
    with pytest.raises(SignalsError):
        WF.design_wiener_filter([1.0, 2.0], [1.0, 2.0], 5)


def test_wiener__mal_condicionado():
    with pytest.raises(SignalsError):
        WF.design_wiener_from_correlations([1.0, 1.0], [1.0, 1.0], 1.0)


# ============================================================ adaptativo (TRS-5)
def test_adaptativo__corta():
    r = AF.lms_filter([1.0], [1.0], 4, 0.1)
    assert r.output == [0.0] and r.coeffs_final == pytest.approx([0.1, 0.0, 0.0, 0.0])


def test_adaptativo__polos():
    """Frontera de estabilidad en media μ = 2/λmax (análoga a un polo en el círculo): se rechaza."""
    mu_max, _ = AF.lms_stability_bound([[1.0, 0.0], [0.0, 1.0]])
    assert mu_max == pytest.approx(2.0)
    with pytest.raises(SignalsError):
        AF.lms_misadjustment(mu_max, [[1.0, 0.0], [0.0, 1.0]])


def test_adaptativo__mal_condicionado():
    """Dispersión de autovalores 10⁶: la cota usa λmax (oráculo: numpy.linalg.eigvalsh)."""
    R = [[1.0, 0.0], [0.0, 1e-6]]
    mu_max, _ = AF.lms_stability_bound(R)
    assert mu_max == pytest.approx(2.0 / max(np.linalg.eigvalsh(np.array(R))), rel=1e-9)


# ============================================================ transformadas y compresión
def test_transformadas__corta():
    assert DT.dct_ii([3.0]) == pytest.approx([3.0])
    for bad in (lambda: DT.dct_ii([]), lambda: DT.wavelet_dwt([1.0, 2.0, 3.0], "haar", 1)):
        with pytest.raises(SignalsError):
            bad()


# ============================================================ sensores
def test_sensores__corta():
    assert SA.steering_vector([[0.0, 0.0]], 0.3, 1.0) == [1 + 0j]


def test_sensores__aliasing():
    """Separación d = λ: lóbulo de difracción (aliasing espacial) en 90° con la misma ganancia."""
    pos = [[0.0, 0.0], [1.0, 0.0]]
    w = SA.steering_vector(pos, 0.0, 1.0)
    assert SA.array_response(w, pos, math.pi / 2, 1.0) == pytest.approx(SA.array_response(w, pos, 0.0, 1.0))


def test_sensores__mal_condicionado():
    """Covarianza de rango 1 (tres sensores con la misma señal): MVDR regularizado, pesos finitos."""
    r = SA.mvdr_beamformer([[1.0, 2.0, 3.0, 4.0]] * 3, [[0, 0], [0.5, 0], [1.0, 0]], 0.0, 1.0)
    assert all(math.isfinite(abs(w)) for w in r.weights)


# ============================================================ sincronización
def test_sincronizacion__corta():
    with pytest.raises(SignalsError):
        CS.estimate_cfo_kay([1 + 0j])


def test_sincronizacion__nyquist():
    x = [cmath.exp(2j * math.pi * 0.45 * n) for n in range(32)]
    assert CS.estimate_cfo_kay(x) == pytest.approx(0.45, abs=1e-9)


def test_sincronizacion__aliasing():
    """Un CFO de 0,6 ciclos/muestra es indistinguible de −0,4."""
    x = [cmath.exp(2j * math.pi * 0.6 * n) for n in range(32)]
    assert CS.estimate_cfo_kay(x) == pytest.approx(-0.4, abs=1e-9)


# ============================================================ codificación de canal
G = [[1, 1, 1], [1, 0, 1]]


def test_codificacion__corta():
    assert CC.viterbi_decode(CC.convolutional_encode([1], G), G).decoded_bits == [1]
    assert CC.viterbi_decode([], G).decoded_bits == []


def test_codificacion__ber_baja():
    """Hamming(7,4): un error por palabra se corrige siempre (los 7 errores simples)."""
    code = CC.HammingCode(3)
    data = [1, 0, 1, 1]
    word = CC.hamming_encode(code, data)
    for i in range(len(word)):
        bad = list(word)
        bad[i] ^= 1
        assert CC.hamming_decode(code, bad)[0] == data


def test_codificacion__semillas():
    a = CC.turbo_interleaver(64, seed=1)
    assert sorted(a) == list(range(64)) and a == CC.turbo_interleaver(64, seed=1) and a != CC.turbo_interleaver(64, seed=2)


# ============================================================ OFDM
def test_ofdm__corta():
    with pytest.raises(SignalsError):
        OF.ofdm_modulate([[1 + 0j]], 0) and OF.ofdm_demodulate([1 + 0j], 1, 0)
    out = OF.ofdm_demodulate(OF.ofdm_modulate([[1 + 0j, -1 + 0j]], 0), 2, 0)
    assert out[0] == pytest.approx([1 + 0j, -1 + 0j], abs=1e-12)


def test_ofdm__mal_condicionado():
    """Subportadora nula: ZF imposible (se rechaza); MMSE da 0 en ella y 1/(1+σ²) en la otra."""
    with pytest.raises(SignalsError):
        OF.equalize_symbol([1 + 0j, 1 + 0j], [1 + 0j, 0j], 0.1, "zf")
    assert OF.equalize_symbol([1 + 0j, 1 + 0j], [1 + 0j, 0j], 0.1, "mmse") == pytest.approx([1 / 1.1, 0])


def test_ofdm__ber_baja():
    """QPSK a 30 dB: P_b = Q(√(2·1000)) ≈ 10⁻²¹⁹; en 1 280 bits se esperan 0 errores."""
    r = OF.simulate_ofdm_ber(snr_db=30.0, n_symbols=10)
    assert r.bit_errors == 0 and r.total_bits == 1280


def test_ofdm__semillas():
    a = OF.simulate_ofdm_ber(snr_db=5.0, n_symbols=5, seed=3)
    assert a == OF.simulate_ofdm_ber(snr_db=5.0, n_symbols=5, seed=3)
    assert a != OF.simulate_ofdm_ber(snr_db=5.0, n_symbols=5, seed=4)


# ============================================================ MIMO
def test_mimo__corta():
    assert MI.mimo_capacity([[1 + 0j]], 0.0) == pytest.approx(1.0)  # log2(1 + 1)


def test_mimo__mal_condicionado():
    """H de rango 1: ZF imposible; capacidad = log2(1 + (SNR/2)·4) (λ = 4) a 10 dB."""
    H = [[1 + 0j, 1 + 0j], [1 + 0j, 1 + 0j]]
    with pytest.raises(SignalsError):
        MI.precoder_zf(H)
    assert MI.mimo_capacity(H, 10.0) == pytest.approx(math.log2(1 + 10.0 / 2 * 4), rel=1e-9)


def test_mimo__semillas():
    a = MI.generate_rayleigh_channel(2, 2, 5)
    assert a == MI.generate_rayleigh_channel(2, 2, 5) and a != MI.generate_rayleigh_channel(2, 2, 6)


# ============================================================ deterioros y Monte Carlo de BER
def test_deterioros__ber_baja():
    """0 errores en 4 000 bits: el IC de Wilson al 95 % es [0, z²/(n + z²)] (fórmula cerrada)."""
    r = MC.simulate_monte_carlo_ber("QPSK", TA.ChannelImpairments(eb_n0_db=20.0), num_symbols=2000, seed=1)
    z = 1.959963984540054
    assert r.bit_errors == 0 and r.ber_ci_lower_95 == 0.0
    assert r.ber_ci_upper_95 == pytest.approx(z * z / (r.num_bits + z * z), rel=1e-6)


def test_deterioros__semillas():
    imp = TA.ChannelImpairments(eb_n0_db=4.0)
    a = MC.simulate_monte_carlo_ber("QPSK", imp, num_symbols=500, seed=1)
    assert a == MC.simulate_monte_carlo_ber("QPSK", imp, num_symbols=500, seed=1)
    # el resultado solo guarda recuentos: dos semillas pueden coincidir por azar (1 y 2 dan
    # 15 errores); entre cinco semillas los recuentos no son todos iguales
    errores = {MC.simulate_monte_carlo_ber("QPSK", imp, num_symbols=500, seed=s).bit_errors for s in range(1, 6)}
    assert len(errores) > 1


def test_deterioros__corta():
    for bad in (0, -5, 2.5):
        with pytest.raises(SignalsError):
            MC.simulate_monte_carlo_ber("QPSK", TA.ChannelImpairments(), num_symbols=bad)
    assert MC.simulate_monte_carlo_ber("QPSK", TA.ChannelImpairments(), num_symbols=1).num_symbols == 500  # mínimo documentado


# ============================================================ DSP en punto fijo
F = FP.FixedPointFormat


def test_punto_fijo__corta():
    with pytest.raises(SignalsError):
        FP.fixed_point_fir_filter([], [0.5], F(16, 15), F(16, 15), F(16, 15))


def test_punto_fijo__cuantizacion():
    """Q(2,1): paso ½; Q(8,7): satura a 127/128 o envuelve; 1 bit total se rechaza."""
    assert FP.quantize_fixed_point(0.7, F(2, 1)).value == 0.5
    sat = FP.quantize_fixed_point(5.0, F(8, 7))
    assert sat.value == 127 / 128 and sat.overflowed
    assert FP.quantize_fixed_point(1.5, F(8, 7), overflow="wrap").value == -0.5
    with pytest.raises(SignalsError):
        FP.quantize_fixed_point(0.7, F(1, 0))


def test_punto_fijo__polos():
    """Biquad con polo doble en z = 1 (a = [1, −2, 1]): la salida crece hasta saturar y el
    informe cuenta los desbordamientos."""
    r = FP.fixed_point_biquad_df1([1.0] + [0.0] * 10, [1.0, 0.0, 0.0], [1.0, -2.0, 1.0], F(16, 13))
    assert r.overflow_count > 0 and max(r.output) == pytest.approx(4 - 2 ** -13)


# ============================================================ celdas antes «no aplica» (3.ª pasada)
def test_modulacion__ber_baja():
    """BER analítica de trs_digital en la cola (hasta ~1e-45) frente a erfc de mpmath a 50
    dígitos: positiva, decreciente y con error relativo < 1e-9 (sin desbordamiento a 0)."""
    mpmath = pytest.importorskip("mpmath")
    mpmath.mp.dps = 50
    from academic_core.domain.signals.trs_digital import ModulationKind, compute_ber
    prev = 1.0
    for ebn0 in (8.0, 12.0, 15.0, 20.0):
        g = mpmath.mpf(10) ** (mpmath.mpf(ebn0) / 10)
        ref = float(mpmath.erfc(mpmath.sqrt(g)) / 2)  # BPSK: Q(√(2Eb/N0)) = ½ erfc(√(Eb/N0))
        b = compute_ber(ModulationKind.BPSK, ebn0)
        assert 0.0 < b < prev and b == pytest.approx(ref, rel=1e-9)
        prev = b
    assert compute_ber(ModulationKind.BPSK, 20.0) < 1e-40


def test_multirrate__ventana():
    """El filtro antialias usa Hamming de L ≥ 9 (nunca degenerada): con M = 2 (L = 9) una
    constante atraviesa el diezmador con ganancia 1 lejos de los bordes."""
    y = MR.downsample(sig([1.0] * 64), 2).values
    assert all(v == pytest.approx(1.0, abs=1e-12) for v in y[5:-5])


def test_procesos__ventana():
    """La escena AR(1) usa Welch con Hann de 256: n_samples < 256 se rechaza y en el
    límite (256) la DEP es finita y positiva."""
    with pytest.raises(SignalsError):
        SPR.stochastic_scene_ar1(0.5, 1.0, n_samples=255)
    sc = SPR.stochastic_scene_ar1(0.5, 1.0, n_samples=256)
    assert all(math.isfinite(v) and v > 0 for v in sc.psd_welch_one_sided)


def test_adaptativo__ventana():
    """La única «ventana» es la media móvil de la curva de aprendizaje: window < 1 se
    rechaza y window = 1 devuelve los errores al cuadrado."""
    with pytest.raises(SignalsError):
        AF.learning_curve_mse([1.0, 2.0], window=0)
    assert AF.learning_curve_mse([1.0, -2.0, 3.0], window=1) == pytest.approx([1.0, 4.0, 9.0])
