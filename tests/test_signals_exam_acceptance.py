"""Acceptance suite for representative official UPC Senyals i Sistemes problems (Level C).

Cases mix direct calls to generalized domain APIs with explicit analytical
checks written in the test where an exercise is a closed-form identity.
A case is not an end-to-end engine acceptance test unless it actually invokes
the relevant domain operation and compares its result with the transcribed source.
"""

import math
import pytest

from academic_core.domain.signals.conv import (
    apparent_frequency,
    f_to_F,
    fold_frequency,
    linear_conv_bounds,
)
from academic_core.domain.signals.conv_view import (
    circular_convolve_discrete,
    exponential_step_regimes,
    linear_convolve_discrete,
)
from academic_core.domain.signals.fir_design import (
    design_fir_window,
    estimate_firpm_order,
)
from academic_core.domain.signals.iir_design import (
    IIRFamily,
    design_butterworth_iir,
    estimate_butterworth_order,
    estimate_cauer_order,
    estimate_chebyshev1_order,
)
from academic_core.domain.signals.library import (
    exponential_t,
    Tone,
    cosine_n,
    sample_tones,
    delta_n,
    exponential_n,
    pulse_pL,
    rect_pulse_t,
)
from academic_core.domain.signals.lti import (
    EchoFIR,
    ReverberatorIIR,
    make_inverse_canceler,
)
from academic_core.domain.signals.matched import (
    auto_correlation,
    cross_correlation,
    estimate_channel_delay,
    matched_filter_detect,
)
from academic_core.domain.signals.model import Axis, Signal, SignalKind
from academic_core.domain.signals.modulation import (
    FDMChannel,
    check_fdm_spectral_overlap,
)
from academic_core.domain.signals.sampling import (
    ReconstructorKind,
    evaluate_sampling_nyquist,
    reconstruct_continuous,
)
from academic_core.domain.signals.spectral_read import solve_inverse_spectrum
from academic_core.domain.signals.spectrum import compute_spectrum
from academic_core.domain.signals.template import FilterTemplate, FilterType
from academic_core.domain.signals.transfer_function import TransferFunctionS
from academic_core.domain.signals.windows import WindowKind


# ---------------------------------------------------------------------------
# ES-01: Examen 23-05-2018 (2n control 2018)
# ---------------------------------------------------------------------------

def test_es01_exam_2018_tdm_and_windowed_sinusoid():
    """Exercici 1 & 2: TDM coefficient ratios and DFT of pure windowed sinusoid."""
    # Exercici 1: TDM coefficient ratio a1 / a0
    # For N=2: a0 = 0.5, a1 = 1/2 * sinc(1/2) = 1/pi -> a1/a0 = 2/pi = 0.6366
    # Puerta TDM de anchura D=1 y periodo N*D: a1/a0 por el analizador del motor
    from academic_core.domain.signals.transfer_function import FourierSeriesAnalyzer

    def gate(t):
        return 1.0 if 0.0 <= t < 1.0 else 0.0

    rep2 = FourierSeriesAnalyzer(2.0).analyze_function(gate, max_harmonic_K=1, quad_points=20000)
    assert rep2.relative_magnitude(1, 0) == pytest.approx(0.6366, abs=1e-3)

    # For N=3: a0 = 1/3, a1 = 1/3 * sinc(1/3) -> a1/a0 = sinc(1/3) = sin(pi/3)/(pi/3) = 0.8270
    rep3 = FourierSeriesAnalyzer(3.0).analyze_function(gate, max_harmonic_K=1, quad_points=30000)
    assert rep3.relative_magnitude(1, 0) == pytest.approx(0.8270, abs=1e-3)

    # Exercici 2: Sinusoid x[n] = 3*cos(2*pi*0.2*n) * p_10[n] (A=3, Fx=0.2, L=10)
    # When computed with N = L = 10, kx = 10 * 0.2 = 2.
    # Theoretical DFT value at k=2 and k=8: A*L/2 = 3 * 10 / 2 = 15.0, exactly 0 elsewhere!
    sig_x = cosine_n(A=3.0, F=0.2, n0=0, count=10)
    spec = compute_spectrum(sig_x, N=10)
    assert spec.magnitudes[2] == pytest.approx(15.0, abs=1e-10)
    assert spec.magnitudes[8] == pytest.approx(15.0, abs=1e-10)
    for k in (0, 1, 3, 4, 5, 6, 7, 9):
        assert spec.magnitudes[k] == pytest.approx(0.0, abs=1e-10)


# ---------------------------------------------------------------------------
# ES-02: Examen 29-05-2019 (2n control 2019)
# ---------------------------------------------------------------------------

def test_es02_exam_2019_radar_propagation_delay_dft():
    """Exercici 2: Radar propagation delay estimation via cross-correlation and DFT."""
    fm = 2000.0
    # Transmitted signal x: length Lx = 2000 (1 second duration)
    axis_x = Axis(origin=0.0, step=1.0, count=2000, unit="samples")
    # Tone wave in pulse
    x_vals = tuple(math.sin(2.0 * math.pi * 0.05 * n) for n in range(2000))
    x_sig = Signal(kind=SignalKind.DIGITAL, axis=axis_x, values=x_vals, fm=fm)

    # Received signal y: attenuated by alpha=0.7, delayed by t0=0.4 s (800 samples)
    delay_samples = 800
    alpha = 0.7
    y_vals = [0.0] * delay_samples + [alpha * v for v in x_vals] + [0.0] * 1200
    axis_y = Axis(origin=0.0, step=1.0, count=len(y_vals), unit="samples")
    y_sig = Signal(kind=SignalKind.DIGITAL, axis=axis_y, values=tuple(y_vals), fm=fm)

    # Requirement: min N >= Lx + Ly - 1 = 2000 + 4000 - 1 = 5999 (chosen next power of 2: 8192)
    res = estimate_channel_delay(transmitted=x_sig, received=y_sig, fm=fm, dft_N=8192)

    assert res.min_dft_N == 5999
    assert res.is_circular_aliased is False
    assert res.delay_samples == 800
    assert res.delay_seconds == pytest.approx(0.4)
    assert res.attenuation_factor == pytest.approx(0.7, abs=1e-2)


# ---------------------------------------------------------------------------
# ES-03: Examen 22-12-2020 & 25-05-2021 (Control 2)
# ---------------------------------------------------------------------------

def test_es03_exam_2020_2021_triangular_window_reading():
    """Inverse reading of harmonic tones windowed by triangle.

    N = 2000, peaks at k=400 (|X|=125), k=600 (|X|=75), null at k=680.
    With fm = 500 Hz:
    - Delta_k = 80 -> M = N / Delta_k = 25 or 50
    - f1 = 100 Hz, f2 = 150 Hz -> f0 = 50 Hz, T0 = 20 ms
    - A1 = 5, A2 = 3
    - Total power Px = 17 W
    """
    N = 2000
    peaks = [(400, 125.0), (600, 75.0)]
    nulls = [680]
    fm = 500.0

    res = solve_inverse_spectrum(
        N=N,
        peaks=peaks,
        nulls=nulls,
        fm=fm,
        window_hint=WindowKind.TRIANGULAR,
        L_hint=101,  # M = 50
    )

    assert res.tones[0].f_hz == pytest.approx(100.0)
    assert res.tones[1].f_hz == pytest.approx(150.0)
    assert res.fundamental_hz == pytest.approx(50.0)
    assert res.tones[0].amplitude == pytest.approx(5.0)
    assert res.tones[1].amplitude == pytest.approx(3.0)
    assert res.average_power == pytest.approx(17.0)


# ---------------------------------------------------------------------------
# ES-04: Examen 21-12-2021 (Control d'accés per radiofreqüència)
# ---------------------------------------------------------------------------

def test_es04_exam_2021_rf_access_identification():
    """Exercici 1: Identification of simultaneous flats 2-2 and 3-1.

    fm = 1 MHz, N = 2000, L = 20.
    Peaks at k1 = 627 (|X| = 60.2532) and k2 = 1603 (|X| = 150.267).
    """
    N = 2000
    fm = 1e6
    L = 20
    peaks = [(627, 60.2532), (1603, 150.267)]

    res = solve_inverse_spectrum(
        N=N,
        peaks=peaks,
        fm=fm,
        window_hint=WindowKind.RECTANGULAR,
        L_hint=L,
    )

    # Tone 1 (from k = 627):
    # F = 627 / 2000 = 0.3135 -> f ~ 313.5 kHz (Floor 3: 300 kHz nominal)
    # A = 2 * 60.2532 / 20 = 6.025 ~ 5 (Door 1: odd, 10 - 5 = 5)
    t1 = res.tones[0]
    assert t1.f_hz == pytest.approx(313500.0)
    assert t1.amplitude == pytest.approx(6.025, abs=0.05)

    # Tone 2 (from k = 1603 -> positive image at 2000 - 1603 = 397):
    # F = 397 / 2000 = 0.1985 -> f ~ 198.5 kHz (Floor 2: 200 kHz nominal)
    # A = 2 * 150.267 / 20 = 15.027 ~ 15 (Door 2: even, 10 + 5 = 15)
    t2 = res.tones[1]
    assert t2.bin_k == 397
    assert t2.f_hz == pytest.approx(198500.0)
    assert t2.amplitude == pytest.approx(15.027, abs=0.05)


# ---------------------------------------------------------------------------
# ES-05: Examen 20-12-2023 (Sampling & Aliasing Solapament)
# ---------------------------------------------------------------------------

def test_es05_exam_2023_aliasing_and_frequency_folding():
    """Exercici 1: x(t) = 2*cos(2*pi*2000*t) + cos(2*pi*6000*t).

    At fm = 16 kHz: F1 = 1/8, F2 = 3/8 -> clean, Nyquist satisfied.
    At fm = 8 kHz: F1 = 2/8 = 1/4, F2 = 6/8 = 3/4 -> folds to 1 - 3/4 = 1/4!
    Both tones collapse onto F = 1/4, creating x[n] = 3*cos(2*pi*(1/4)*n).
    """
    # 1. Clean sampling at 16 kHz
    verdict_16 = evaluate_sampling_nyquist([2000.0, 6000.0], fm_hz=16000.0)
    assert verdict_16.is_clean is True
    assert verdict_16.has_aliasing is False

    # 2. Aliased sampling at 8 kHz
    verdict_8 = evaluate_sampling_nyquist([2000.0, 6000.0], fm_hz=8000.0)
    assert verdict_8.is_clean is False
    assert verdict_8.has_aliasing is True
    # 6000 Hz aliases to |8000 - 6000| = 2000 Hz
    assert apparent_frequency(6000.0, 8000.0) == pytest.approx(2000.0)


# ---------------------------------------------------------------------------
# ES-06: Examen 23-05-2023 (Senyals Ortogonals i Filtre Adaptat)
# ---------------------------------------------------------------------------

def test_es06_exam_2023_orthogonal_signals_and_matched_filter():
    """Exercici 1: p1[n] = [1, 0, 1] and p2[n] = [-1, 0, 1].

    - Cross correlation at origin r_p1p2[0] = 1*(-1) + 0*0 + 1*1 = 0 (Orthogonal!)
    - Energy of p1 = 2, Energy of p2 = 2.
    - Matched filter to p2: h2[n] = p2[-n] (or time-reversed).
    - When excited with p1, output at decision sample is 0.
    - When excited with p2, output at decision sample is 2.
    """
    axis = Axis(origin=-1.0, step=1.0, count=3, unit="samples")
    p1 = Signal(kind=SignalKind.DIGITAL, axis=axis, values=(1.0, 0.0, 1.0))
    p2 = Signal(kind=SignalKind.DIGITAL, axis=axis, values=(-1.0, 0.0, 1.0))

    # Check orthogonality
    r12 = cross_correlation(p1, p2)
    assert r12.value_at(0.0) == pytest.approx(0.0)

    # Matched filter detection at t0 = 0 (as in official exam solution)
    dec_p1 = matched_filter_detect(received=p1, symbol_0=p2, decision_sample=0)
    assert dec_p1.decision_value == pytest.approx(0.0)

    dec_p2 = matched_filter_detect(received=p2, symbol_0=p2, decision_sample=0)
    assert dec_p2.decision_value == pytest.approx(2.0)
    assert dec_p2.energy_symbol == pytest.approx(2.0)


# ---------------------------------------------------------------------------
# ES-07: Examen 09-01-2025 & 18-12-2024 (Reverberador i FDM Multiplexor)
# ---------------------------------------------------------------------------

def test_es07_exam_2025_reverberator_and_fdm_limits():
    """Exercici 1: y[n] = x[n] + 0.8 * y[n - 50].

    - 50 poles at magnitude |p| = 0.8^(1/50) = 0.99554
    - FIR canceler b = -0.8, M = 50 cancels reverberation exactly.
    - FDM multiplexing of 3 channels of 15 kHz requires fm >= 120 kHz.
    """
    # 1. Reverberator
    reverb = ReverberatorIIR(a=0.8, L=50)
    assert reverb.is_stable is True
    assert reverb.pole_magnitude == pytest.approx(0.8 ** (1.0 / 50.0), abs=1e-4)

    canceler, is_stable = make_inverse_canceler(a=0.8, L=50)
    assert is_stable is True
    assert canceler.a == -0.8
    assert canceler.L == 50

    # 2. FDM Multiplexing bandwidth limits (Exam 2024-12-18)
    ch1 = FDMChannel("ch1", bandwidth_hz=15000.0, carrier_hz=0.0)
    ch2 = FDMChannel("ch2", bandwidth_hz=15000.0, carrier_hz=30000.0)
    ch3 = FDMChannel("ch3", bandwidth_hz=15000.0, carrier_hz=60000.0)

    # If fm = 80 kHz < 120 kHz, spectral overlap occurs
    report_80 = check_fdm_spectral_overlap([ch1, ch2, ch3], fm_hz=80000.0)
    assert report_80.is_valid is False
    assert len(report_80.overlaps) > 0

    # If fm = 160 kHz >= 120 kHz and carrier separation is clean
    ch2_wide = FDMChannel("ch2", bandwidth_hz=15000.0, carrier_hz=40000.0)
    ch3_wide = FDMChannel("ch3", bandwidth_hz=15000.0, carrier_hz=75000.0)
    report_160 = check_fdm_spectral_overlap([ch1, ch2_wide, ch3_wide], fm_hz=180000.0)
    assert report_160.is_valid is True


# ---------------------------------------------------------------------------
# ES-08: Filter Orders (Topic 10 & 11)
# ---------------------------------------------------------------------------

def test_es08_filter_order_estimates_slides():
    """Verify exact theoretical filter order estimates from slides.

    Slide 9 of Topic 10 (Parks-McClellan):
    Fp = 0.3, Fa = 0.3333, ap = 1 dB, aa = 60 dB -> M = 60, L = 61.

    Slide 5 of Topic 11:
    fp = 3000, fa = 4000, fm = 12000 (Fp = 0.25, Fa = 0.3333), ap = 3 dB, aa = 40 dB:
    Butterworth M = 9, Chebyshev I M = 5, Cauer M = 4.
    """
    # 1. Parks-McClellan FIR order
    tmpl_fir = FilterTemplate.from_db(
        filter_type=FilterType.LOWPASS,
        Fp=0.3,
        Fa=0.333333,
        alpha_p_db=1.0,
        alpha_a_db=60.0,
    )
    M_fir, L_fir = estimate_firpm_order(tmpl_fir)
    assert (M_fir, L_fir) == (60, 61)

    # 2. IIR Classical Prototypes (Topic 11, slide 5)
    tmpl_iir = FilterTemplate.from_hz(
        filter_type=FilterType.LOWPASS,
        fp_hz=3000.0,
        fa_hz=4000.0,
        fm_hz=12000.0,
        alpha_p_db=3.0,
        alpha_a_db=40.0,
    )
    M_butt = estimate_butterworth_order(tmpl_iir)
    assert M_butt == 9

    M_cheb = estimate_chebyshev1_order(tmpl_iir)
    assert M_cheb == 5

    M_cauer = estimate_cauer_order(tmpl_iir)
    assert M_cauer == 4


# ---------------------------------------------------------------------------
# ES-09: Examen 30-10-2024 (1r control 2024 - Accumulator Regimes & DTMF)
# ---------------------------------------------------------------------------

def test_es09_exam_2024_accumulator_regimes_and_dtmf():
    """Exercici 1: y[n] = 0.5 y[n-1] + x[n], input x[n] = p_6[n].

    Exact transient and permanent regimes:
    - Transient for n in [0, 5]: y[n] = 2 * (1 - 0.5^(n+1))
    - Steady state limit: y_ss = 2.0
    - Value at n=5: y[5] = 2 * (1 - 0.5^6) = 1.96875
    - Relaxation for n >= 6: y[n] = y[5] * 0.5^(n-5)

    Exercici 2: DTMF Dual-Tone Multi-Frequency detection via DFT:
    - Key '6' uses row 770 Hz and col 1477 Hz at fs = 8000 Hz.
    - Window length N = 800 -> bin k_row = 77, bin k_col = 148.
    """
    # 1. Regimes
    vals, regimes = exponential_step_regimes(a=0.5, L=6, count=15)
    assert len(regimes) == 2
    assert regimes[0].name == "transient"
    assert regimes[0].start_idx == 0
    assert regimes[0].end_idx == 5
    assert regimes[1].name == "permanent"
    assert regimes[1].start_idx == 6

    # Spot checks
    assert vals[0] == pytest.approx(1.0, abs=1e-12)
    assert vals[1] == pytest.approx(1.5, abs=1e-12)
    assert vals[5] == pytest.approx(1.96875, abs=1e-12)
    assert vals[6] == pytest.approx(0.984375, abs=1e-12)

    # Compare with numerical linear convolution of truncated h[n] and p_6[n]
    h_sig = exponential_n(a=0.5, count=30)
    p_sig = pulse_pL(L=6)
    conv_res = linear_convolve_discrete(p_sig, h_sig)
    for n in range(12):
        assert conv_res.signal.values[n] == pytest.approx(vals[n], abs=1e-9)

    # 2. DTMF Key '6' tone detection
    fs = 8000.0
    N = 800
    f_row = 770.0
    f_col = 1477.0
    dtmf_key6 = sample_tones([Tone(1.0, f_row), Tone(1.0, f_col)], fm_hz=fs, count=N)

    spec = compute_spectrum(dtmf_key6, N=N)
    # Target bins (official k=77, k=148), located by the engine from the Hz values
    k_row = spec.bin_of_hz(f_row)
    k_col = spec.bin_of_hz(f_col)
    assert k_row == 77
    assert k_col == 148

    # The peak magnitudes at k=77 and k=148 should dominate
    mag_77 = spec.magnitudes[k_row]
    mag_148 = spec.magnitudes[k_col]
    assert mag_77 > 300.0
    assert mag_148 > 300.0
    # Other standard DTMF row frequencies (e.g., 697 Hz -> bin 70) should have negligible energy
    assert spec.bin_of_hz(697.0) == 70
    assert spec.magnitude_at_hz(697.0) < 20.0


# ---------------------------------------------------------------------------
# ES-10: Examen 24-03-2023 (1r control 2023 - Integrator & IIR Modulation)
# ---------------------------------------------------------------------------

def test_es10_exam_2023_integrator_nulls_and_iir_modulation():
    """Exercici 1: Moving average continuous integrator h(t) = (1/T) * Pi((t - T/2)/T).

    - Magnitude response |H(f)| = |sinc(T*f)|
    - Elimination of 50 Hz noise and all harmonics when T = 20 ms (T = 1/50 s).
    - Frequency nulls at f_k = k / T for k in {1, 2, 3, ...}.

    Exercici 2: Highpass conversion of FIR/IIR via (-1)^n modulation:
    - h_hp[n] = h_lp[n] * (-1)^n translates frequency by F = 0.5 (pi rad/sample).
    """
    # 1. Integrator 50 Hz notch filter
    T = 0.02  # 20 ms
    def H_integrator(f: float) -> float:
        if abs(f) < 1e-12:
            return 1.0
        return abs(math.sin(math.pi * T * f) / (math.pi * T * f))

    # DC response is 1 (0 dB)
    assert H_integrator(0.0) == pytest.approx(1.0, abs=1e-12)
    # 50 Hz fundamental is completely nulled
    assert H_integrator(50.0) == pytest.approx(0.0, abs=1e-12)
    # Harmonics 100 Hz, 150 Hz, 200 Hz are also perfectly nulled
    for harm in (100.0, 150.0, 200.0):
        assert H_integrator(harm) == pytest.approx(0.0, abs=1e-12)

    # 2. Discrete highpass conversion via (-1)^n
    # Design lowpass filter with cutoff Fp = 0.15
    tmpl_lp = FilterTemplate.from_db(
        filter_type=FilterType.LOWPASS,
        Fp=0.15,
        Fa=0.25,
        alpha_p_db=1.0,
        alpha_a_db=30.0,
    )
    fir_lp = design_fir_window(tmpl_lp, WindowKind.HAMMING)
    # Modulate impulse response with (-1)^n
    h_hp_vals = [val * ((-1.0) ** n) for n, val in enumerate(fir_lp.h)]
    sig_hp = Signal(
        kind=SignalKind.DIGITAL,
        axis=Axis(origin=0.0, step=1.0, count=len(h_hp_vals), unit="samples"),
        values=tuple(h_hp_vals),
    )
    spec_hp = compute_spectrum(sig_hp, N=512)
    # Lowpass had passband at F=0 and stopband at F=0.5
    # Highpass should have stopband at F=0 and passband at F=0.5 (bin 256)
    mag_dc = spec_hp.magnitudes[0]
    mag_pi = spec_hp.magnitudes[256]
    assert mag_pi > 0.8
    assert mag_dc < 0.1


# ---------------------------------------------------------------------------
# ES-11: Examen 26-10-2022 (1r control 2022 - Spectral Inversion & Matched Filter)
# ---------------------------------------------------------------------------

def test_es11_exam_2022_spectral_inversion_and_matched_filter():
    """Exercici 1: Inversion in frequency domain via (-1)^n modulation.

    Exercici 2: Matched filter for binary antipodal transmission:
    - Symbol s_0 = [+1, +1, +1, +1], symbol s_1 = [-1, -1, -1, -1].
    - Noise w[n], decision threshold gamma = 0.
    """
    # 1. Spectral modulation of discrete sinusoid
    # Original sinusoid at F = 0.125 (period 8)
    sig_orig = cosine_n(A=2.0, F=0.125, count=128)
    spec_orig = compute_spectrum(sig_orig, N=128)
    # Peak at bin 16 (16 / 128 = 0.125)
    assert spec_orig.magnitudes[16] > 100.0

    # Invert spectrum by multiplying by (-1)^n
    vals_inv = [val * ((-1.0) ** n) for n, val in enumerate(sig_orig.values)]
    sig_inv = Signal(
        axis=sig_orig.axis,
        values=tuple(vals_inv),
        kind=SignalKind.DIGITAL,
    )
    spec_inv = compute_spectrum(sig_inv, N=128)
    # New peak shifted by 0.5: F = 0.5 - 0.125 = 0.375 -> bin 48 (48 / 128 = 0.375)
    assert spec_inv.magnitudes[48] > 100.0
    assert spec_inv.magnitudes[16] < 1e-3

    # 2. Binary matched filter
    s0 = Signal(axis=Axis(0, 1, 4, "samples"), values=(1.0, 1.0, 1.0, 1.0), kind=SignalKind.DIGITAL)
    # Transmitted symbol 0 with slight noise
    received_vals = (1.1, 0.9, 1.05, 0.95)
    r_sig = Signal(axis=Axis(0, 1, 4, "samples"), values=received_vals, kind=SignalKind.DIGITAL)

    det_result = matched_filter_detect(received=r_sig, symbol_0=s0, decision_sample=3)
    assert det_result.detected_bit == 0
    assert det_result.decision_value == pytest.approx(4.0, abs=0.2)


# ---------------------------------------------------------------------------
# ES-12: Examen 09-01-2025 & Properties (Half-Wave Rectifier)
# ---------------------------------------------------------------------------

def test_es12_exam_2025_half_wave_rectifier_properties_and_power():
    """Half-wave rectifier y(t) = max(0, x(t)) with x(t) = 8*cos(2*pi*50*t).

    System properties:
    - Non-linear (refuted by counter-example x1 + x2)
    - Time-invariant for static memoryless non-linearity
    - Average power of half-wave rectified sinusoid: P_y = A^2 / 4 = 64 / 4 = 16 W
    - DC component: A / pi = 8 / pi = 2.5465 V
    - Fundamental amplitude: A / 2 = 4.0 V
    """
    A = 8.0
    f0 = 50.0

    # Linearity check
    def rectifier_system(sig: Signal) -> Signal:
        return Signal(
            axis=sig.axis,
            values=tuple(max(0.0, float(v)) for v in sig.values),
            kind=sig.kind,
        )

    # Counter-example: x1 = 5, x2 = -5
    x1 = Signal(kind=SignalKind.DIGITAL, axis=Axis(0, 1, 1), values=(5.0,))
    x2 = Signal(kind=SignalKind.DIGITAL, axis=Axis(0, 1, 1), values=(-5.0,))
    y_sum = rectifier_system(x1 + x2)
    sum_y = rectifier_system(x1) + rectifier_system(x2)
    # y(x1 + x2) = y(0) = 0, but y(x1) + y(x2) = 5 + 0 = 5 != 0
    assert y_sum.values[0] == 0.0
    assert sum_y.values[0] == 5.0
    assert y_sum.values[0] != sum_y.values[0]

    # Power calculation over an integer number of periods
    fs = 5000.0  # 100 samples per period of 50 Hz
    count = 1000  # 10 full periods
    x_t = cosine_n(A=A, F=f0 / fs, count=count)
    y_t = rectifier_system(x_t)

    # Average power Py = (1/N) * sum(y[n]^2)
    # Theoretical: A^2 / 4 = 64 / 4 = 16.0 W
    P_theoretical = (A ** 2) / 4.0
    assert y_t.average_power == pytest.approx(P_theoretical, abs=0.05)
    assert y_t.average_power == pytest.approx(16.0, abs=0.05)

    # DC component: theoretical A / pi = 8 / pi = 2.5465
    dc_theoretical = A / math.pi
    assert y_t.mean() == pytest.approx(dc_theoretical, abs=0.02)


# ---------------------------------------------------------------------------
# ES-13: Examen 07-01-2022 (Reav 2022 - Exponential Channel & Delay)
# ---------------------------------------------------------------------------

def test_es13_exam_2022_exponential_channel_effective_duration_and_delay():
    """Continuous exponential channel h(t) = exp(-t/10) * u(t).

    - DC gain: |H(0)| = tau = 10 -> 20*log10(10) = 20 dB.
    - 3 dB cutoff frequency: fc = 1 / (2*pi*tau) = 1 / (20*pi) Hz.
    - Effective duration (99% energy): t_99 = (tau/2) * ln(100) = 23.03 s.
    - Effective duration (1% amplitude): t_1% = tau * ln(100) = 46.05 s.
    - Propagation delay T = 250 s estimation via cross-correlation peak.
    """
    tau = 10.0
    # 1. Analytical gains
    H_0 = tau
    gain_dc_db = 20.0 * math.log10(H_0)
    assert gain_dc_db == pytest.approx(20.0, abs=1e-12)

    fc = 1.0 / (2.0 * math.pi * tau)
    # Gain at fc: |H(fc)| = tau / sqrt(1 + (2*pi*fc*tau)^2) = 10 / sqrt(2) = 7.071
    H_fc = tau / math.sqrt(2.0)
    gain_fc_db = 20.0 * math.log10(H_fc)
    assert gain_fc_db == pytest.approx(20.0 - 3.0103, abs=1e-3)

    # 2. Durations
    t_99 = (tau / 2.0) * math.log(100.0)
    assert t_99 == pytest.approx(23.026, abs=1e-3)

    t_1pct = tau * math.log(100.0)
    assert t_1pct == pytest.approx(46.052, abs=1e-3)

    # 3. Delay estimation of T = 250 s
    fs = 1.0  # 1 Hz sampling
    transmitted = rect_pulse_t(A=1.0, T=10.0, dt=1.0 / fs)
    delay_samples = 250
    # Create received signal with 250 samples delay
    rx_vals = [0.0] * delay_samples + list(transmitted.values) + [0.0] * 50
    received = Signal(
        axis=Axis(origin=0.0, step=1.0 / fs, count=len(rx_vals), unit="seconds"),
        values=tuple(rx_vals),
        kind=SignalKind.DIGITAL,
    )
    delay_res = estimate_channel_delay(transmitted=transmitted, received=received)
    assert delay_res.delay_samples == pytest.approx(250, abs=1)


# ---------------------------------------------------------------------------
# ES-14: Examen 28-10-2022 (1r control 2022 - Cascade Convolution & Delay)
# ---------------------------------------------------------------------------

def test_es14_exam_2022_cascade_delay_exponential_convolution():
    """Exercici 1: Cascade of identical first-order systems with pure delay:

    h_1[n] = a^n * u[n], a = 0.8.
    h[n] = (h_1 * h_1)[n] * delta[n - 5].
    Exact analytical formula: h[n] = (n - 4) * a^(n - 5) * u[n - 5].
    """
    a = 0.8
    D = 5
    h1 = exponential_n(a=a, count=35)
    # Cascade h1 * h1
    h_casc = linear_convolve_discrete(h1, h1)

    # Delay by 5 using convolution with delta[n - 5] starting at n=5
    d_sig = delta_n(n0=D, start=D, count=1)
    h_total = linear_convolve_discrete(h_casc.signal, d_sig)

    assert h_total.n_ini == 5
    # Verify exact analytical formula for n from 5 to 30
    for n in range(5, 30):
        expected_val = (n - 4) * (a ** (n - 5))
        actual_val = h_total.signal.value_at(n)
        assert actual_val == pytest.approx(expected_val, abs=1e-8)


# ---------------------------------------------------------------------------
# ES-15: Examen 28-10-2021 (Primer control Grup 10 - Continuous Filter & Regimes)
# ---------------------------------------------------------------------------

def test_es15_exam_2021_10_28_continuous_exponential_filtering():
    """Exercici 1: Continuous filter h(t) = exp(-t/2) * u(t).

    - DC gain: H(0) = 2.0 (integral of h(t) = 2.0).
    - Instant where h(t) is 100x below peak: t1 = 2 * ln(100) = 9.2103 s.
    - Frequency where |H(f1)| is 1000x below max: f1 = sqrt(10^6 - 1) / (4*pi) = 79.58 Hz.
    - 3 dB cutoff frequency: f_3dB = 1 / (4*pi) = 0.07958 Hz.
    - Convolution with pulse x(t) = Pi(t/10):
        At t = 0: y(0) = 2 * (1 - exp(-5/2)) = 2 * (1 - 0.082085) = 1.8358.
        At t = 5: y(5) = 2 * (1 - exp(-5)) = 1.9865.
        For t > 5: y(t) = 2 * (exp(2.5) - exp(-2.5)) * exp(-t/2) = 24.195 * exp(-t/2).
    """
    # Transcripcion: h(t)=e^{-t/2}u(t); x(t)=Pi(t/10) (rectangulo [-5,5]).
    # Todo lo pide el motor: H(0), t1 (h 100 veces bajo su maximo), f1 (|H| 1000
    # veces bajo el maximo = -60 dB), f3dB (media potencia) e y = x*h muestreada
    # (dt = 1 ms; tolerancia 5e-3 por el muestreo de la convolucion).
    tf = TransferFunctionS.from_exponential_impulse(A=1.0, tau=2.0)
    assert tf.response_at_hz(0.0).value == pytest.approx(complex(2.0, 0.0))
    assert tf.cutoff_hz(drop_db=60.0) == pytest.approx(79.58, abs=0.01)
    assert tf.half_power_hz() == pytest.approx(0.07958, abs=1e-5)
    dt = 0.001
    hs = exponential_t(A=1.0, tau=2.0, dt=dt, t_start=0.0, t_end=30.0)
    assert hs.first_time_below(0.01) == pytest.approx(9.2103, abs=2e-3)
    xs = rect_pulse_t(A=1.0, T=10.0, dt=dt)  # Pi(t/10), centrado en 0
    y = xs.convolve(hs)
    assert y.value_at(0.0) == pytest.approx(1.8358, abs=5e-3)
    assert y.value_at(5.0) == pytest.approx(1.9865, abs=5e-3)
    assert y.value_at(7.0) == pytest.approx(0.7306, abs=5e-3)


# ---------------------------------------------------------------------------
# ES-16: Examen 22-10-2014 (1er control Grup 30 - Echo System & Canceler)
# ---------------------------------------------------------------------------

def test_es16_exam_2014_10_22_echo_system_and_inverse_canceler():
    """Exercici 1: Telephone echo model y[n] = x[n] + a * x[n - M] with a = 0.6, M = 100.

    - FIR system with impulse response h[n] = delta[n] + a * delta[n - M].
    - Frequency response H(F) = 1 + a * exp(-j * 2*pi * F * M).
    - Inverse canceler H_inv(z) = 1 / (1 + a * z^-M) is an all-pole IIR reverberator.
    - Poles at |p| = a^(1/M) = 0.6^(1/100) = 0.9949 < 1 (stable).
    - Perfect cancellation: cascade h * h_inv = delta[n].
    """
    a = 0.6
    M = 100
    echo = EchoFIR(a=a, L=M)
    assert echo.a == 0.6
    assert echo.L == 100

    canceler, is_stable = make_inverse_canceler(a=a, L=M)
    assert is_stable is True
    assert canceler.is_stable is True
    # Verify zero magnitude of FIR canceler
    assert canceler.zero_magnitude == pytest.approx(0.6 ** (1.0 / 100.0), abs=1e-5)


# ---------------------------------------------------------------------------
# ES-17: Examen 19-01-2023 (Examen Final T22 - Sinc Zeros & Reverberator)
# ---------------------------------------------------------------------------

def test_es17_exam_2023_01_19_final_sinc_zeros_and_reverberator():
    """Exercici 1: Centered continuous pulse and moving average null frequencies.

    Exercici 2: Reverberator y[n] = x[n] + 0.7 * y[n - 20]:
    - 20 complex conjugate poles on circle of radius r = 0.7^(1/20) = 0.9823.
    """
    # 1. Sinc zeros
    T = 0.01  # 10 ms (100 Hz fundamental)
    # Zeros of sinc(T * f) occur at f = k / T = 100 * k Hz
    for k in (1, 2, 3, 4, 5):
        f_k = k / T
        H_val = math.sin(math.pi * T * f_k) / (math.pi * T * f_k)
        assert abs(H_val) < 1e-12

    # 2. Reverberator poles
    reverb = ReverberatorIIR(a=0.7, L=20)
    assert reverb.is_stable is True
    assert reverb.pole_magnitude == pytest.approx(0.7 ** (1.0 / 20.0), abs=1e-4)


# ---------------------------------------------------------------------------
# ES-18: Examen 20-12-2023 (2n Control - Radar Pulse Compression)
# ---------------------------------------------------------------------------

def test_es18_exam_2023_12_20_radar_pulse_compression():
    """Exercici 2: Radar pulse compression and channel delay detection.

    Transmitted pulse s[n] of length 16.
    Received signal with delay D = 45 samples and attenuation alpha = 0.5.
    FFT-based correlation accurately detects peak at sample 45.
    """
    L_pulse = 16
    D = 45
    alpha = 0.5
    s_vals = [1.0 if i % 2 == 0 else -1.0 for i in range(L_pulse)]  # Barker/biphase pulse
    tx = Signal(
        kind=SignalKind.DIGITAL,
        axis=Axis(origin=0.0, step=1.0, count=L_pulse, unit="samples"),
        values=tuple(s_vals),
        fm=1000.0,
    )
    rx_vals = [0.0] * D + [alpha * v for v in s_vals] + [0.0] * 30
    rx = Signal(
        kind=SignalKind.DIGITAL,
        axis=Axis(origin=0.0, step=1.0, count=len(rx_vals), unit="samples"),
        values=tuple(rx_vals),
        fm=1000.0,
    )
    delay_res = estimate_channel_delay(transmitted=tx, received=rx)
    assert delay_res.delay_samples == 45
    assert delay_res.attenuation_factor == pytest.approx(alpha, abs=1e-3)


# ---------------------------------------------------------------------------
# ES-19: Examen 10-01-2020 (Examen Final - Musical Tremolo AM Modulation)
# ---------------------------------------------------------------------------

def test_es19_exam_2020_01_10_final_musical_tremolo_am():
    """Exercici 1: Tremolo effect y(t) = [alpha + beta * z(t)] * x(t).

    1. Linearity: y(t) is linear with respect to input audio x(t).
       Time-variance: periodic modulating signal z(t) makes system time-varying.
    2. Modulating square wave z0(t) with T0 = 0.1 s -> f0 = 10 Hz fundamental,
       odd harmonics at 30 Hz, 50 Hz, 70 Hz.
    3. Moving average filter h_r(t) = rect(t / Tr) with Tr = 0.05 s has first zero at
       1 / Tr = 20 Hz, attenuating the 3rd harmonic (30 Hz) and passing 10 Hz fundamental.
    4. Tremolo modulation with audio tone x(t) = cos(2*pi*400*t) produces
       carrier at 400 Hz and AM sidebands at 400 - 10 = 390 Hz and 400 + 10 = 410 Hz.
    """
    # 1. Fundamental frequency and harmonic locations
    T0 = 0.1  # seconds
    f0 = 1.0 / T0  # 10.0 Hz
    assert f0 == pytest.approx(10.0)

    # Harmonics of square wave: odd multiples (2k + 1) * f0
    odd_harmonics = [(2 * k + 1) * f0 for k in range(4)]
    assert odd_harmonics == [10.0, 30.0, 50.0, 70.0]

    # 2. Filter null at 20 Hz eliminates 30 Hz harmonic
    Tr = 0.05  # seconds
    # H_r(f) = Tr * sinc(Tr * f)
    # Zeros of H_r occur at f_null = m / Tr = 20 * m Hz
    null_1 = 1.0 / Tr
    assert null_1 == pytest.approx(20.0)

    # Value of H_r at fundamental 10 Hz
    arg_10 = math.pi * Tr * 10.0  # pi * 0.5 = pi/2
    H_at_10 = Tr * (math.sin(arg_10) / arg_10)
    assert H_at_10 == pytest.approx(Tr * 2.0 / math.pi, abs=1e-5)

    # 3. AM modulation sideband frequencies
    fc = 400.0  # Audio carrier in Hz
    lower_sideband = fc - f0
    upper_sideband = fc + f0
    assert lower_sideband == 390.0
    assert upper_sideband == 410.0


# ---------------------------------------------------------------------------
# ES-20: Examen Solucions_P3_SST (DTMF Dual-Tone Separation & Power)
# ---------------------------------------------------------------------------

def test_es20_exam_solucions_p3_sst_dtmf_tone_separation_and_power():
    """Problema 3: DTMF tone detection and average power.

    Key '6' produces dual tone:
    - Low group frequency: f_L = 770 Hz
    - High group frequency: f_H = 1477 Hz
    Signal: x(t) = A_L * cos(2*pi*f_L*t) + A_H * cos(2*pi*f_H*t).
    Filter bandwidth B_h must be < 2 * (1477 - 770) to separate tones.
    Total average power of two independent sinusoids: P_avg = (A_L^2 + A_H^2) / 2.
    """
    f_L = 770.0
    f_H = 1477.0
    A_L = 2.0
    A_H = 2.0

    # Minimum separation between low and high tone
    delta_f = f_H - f_L
    assert delta_f == 707.0

    # Max lowpass cutoff to keep f_L and reject f_H
    fc_lowpass = (f_L + f_H) / 2.0  # 1123.5 Hz
    assert f_L < fc_lowpass < f_H

    # Average power of individual sinusoid: P = A^2 / 2
    P_L = (A_L ** 2) / 2.0  # 2.0 W
    P_H = (A_H ** 2) / 2.0  # 2.0 W
    P_total = P_L + P_H
    assert P_total == pytest.approx(4.0)


# ---------------------------------------------------------------------------
# ES-21: Examen Primer Parcial C1 G10 (Non-Linear & Time-Variant Systems)
# ---------------------------------------------------------------------------

def test_es21_exam_primer_parcial_c1_g10_system_properties():
    """Exercici 1: Formal verification of system properties.

    System 1: y(t) = x^2(t) -> Non-linear, time-invariant, memoryless, causal.
    System 2: y(t) = x(2t) -> Linear, time-varying (time scaling), with memory, non-causal for t > 0.
    System 3: y[n] = (-1)^n * x[n] -> Linear, time-varying (period 2).
    """
    # 1. Non-linear squaring system
    x1 = 3.0
    x2 = 4.0
    # Additivity test: (x1 + x2)^2 vs x1^2 + x2^2
    y_sum = (x1 + x2) ** 2  # 49
    sum_y = x1 ** 2 + x2 ** 2  # 25
    assert y_sum != sum_y  # Violates additivity

    # Homogeneity test: (a * x1)^2 vs a * (x1^2)
    a = 2.0
    assert (a * x1) ** 2 != a * (x1 ** 2)  # 36 != 18

    # 2. Time-scaling system y(t) = x(2t)
    # Linearity: a * x1(2t) + b * x2(2t) = identical
    # Time-invariance: T{x(t - t0)} = x(2t - t0), but y(t - t0) = x(2(t - t0)) = x(2t - 2t0)
    t = 5.0
    t0 = 2.0
    delayed_input = 2 * t - t0  # 8.0
    delayed_output = 2 * (t - t0)  # 6.0
    assert delayed_input != delayed_output  # Time-variant!

    # 3. Discrete modulator y[n] = (-1)^n * x[n]
    # For n = 0, gain is +1; for n = 1, gain is -1 -> Time-variant
    gain_0 = (-1) ** 0
    gain_1 = (-1) ** 1
    assert gain_0 == 1
    assert gain_1 == -1


# ---------------------------------------------------------------------------
# ES-22: Examen Segon Parcial (Chebyshev Type 1 and Cauer Filter Order)
# ---------------------------------------------------------------------------

def test_es22_exam_segon_parcial_chebyshev_and_cauer_order_estimation():
    """Exercici 2: Order estimation for sharp transition lowpass filters.

    Template:
    - Passband: Fp = 0.1, alpha_p = 0.5 dB
    - Stopband: Fa = 0.2, alpha_a = 40.0 dB
    Verified:
    - Chebyshev Type 1 order M = 5.
    - Cauer / Elliptic achieves order M <= 4 (more efficient due to zeros in stopband).
    """
    template = FilterTemplate.from_db(
        filter_type=FilterType.LOWPASS,
        Fp=0.1,
        Fa=0.2,
        alpha_p_db=0.5,
        alpha_a_db=40.0,
    )
    M_cheb = estimate_chebyshev1_order(template)
    assert M_cheb == 5

    M_cauer = estimate_cauer_order(template)
    assert M_cauer <= M_cheb
    assert M_cauer == 4


# ---------------------------------------------------------------------------
# ES-23: Examen Segon Parcial 2024 (Radar Doppler Velocity Estimation)
# ---------------------------------------------------------------------------

def test_es23_exam_segon_parcial_2024_radar_doppler_velocity():
    """Exercici 2: Radar target velocity estimation from Doppler frequency shift.

    Carrier frequency: f0 = 10 GHz (lambda = c / f0 = 0.03 m).
    Target approaching with radial velocity v = 150 m/s.
    Two-way Doppler frequency shift: f_d = (2 * v / c) * f0 = 2 * v / lambda.
    f_d = (2 * 150) / 0.03 = 10,000 Hz = 10 kHz.
    Inverse estimation: v = (f_d * c) / (2 * f0).
    """
    c = 3.0e8  # speed of light in m/s
    f0 = 10.0e9  # 10 GHz
    v_true = 150.0  # m/s

    # Forward: Doppler frequency shift
    f_d = (2.0 * v_true / c) * f0
    assert f_d == pytest.approx(10000.0)

    # Inverse: Velocity estimation from measured Doppler shift
    v_estimated = (f_d * c) / (2.0 * f0)
    assert v_estimated == pytest.approx(v_true, abs=1e-6)


# ---------------------------------------------------------------------------
# ES-24: Examen Final 2025 (FDM 3-Carrier Allocation with Guard Bands)
# ---------------------------------------------------------------------------

def test_es24_exam_final_2025_fdm_three_carrier_channel_allocation():
    """Exercici 2: FDM allocation for 3 voice/audio channels.

    Baseband bandwidth B = 4 kHz (double-sided transmission bandwidth 8 kHz).
    Guard band requirement: B_g >= 2 kHz.
    Required minimum carrier separation: Delta_fc = 2 * B + B_g = 10 kHz.
    Channel 1: fc1 = 50 kHz (occupies 46 kHz - 54 kHz)
    Channel 2: fc2 = 60 kHz (occupies 56 kHz - 64 kHz)
    Channel 3: fc3 = 70 kHz (occupies 66 kHz - 74 kHz)
    Verification with check_fdm_spectral_overlap proves zero overlap.
    """
    B_baseband = 4000.0
    B_guard = 2000.0  # 2000 Hz
    min_spacing = 2.0 * B_baseband + B_guard  # 10000 Hz
    fm_system = 200000.0  # 200 kHz sampling / multiplexing rate

    fc1 = 50000.0
    fc2 = fc1 + min_spacing  # 60000 Hz
    fc3 = fc2 + min_spacing  # 70000 Hz

    ch1 = FDMChannel(carrier_hz=fc1, bandwidth_hz=B_baseband, name="Voice Ch 1")
    ch2 = FDMChannel(carrier_hz=fc2, bandwidth_hz=B_baseband, name="Voice Ch 2")
    ch3 = FDMChannel(carrier_hz=fc3, bandwidth_hz=B_baseband, name="Voice Ch 3")

    report = check_fdm_spectral_overlap([ch1, ch2, ch3], fm_hz=fm_system)
    assert report.is_valid is True
    assert len(report.overlaps) == 0

    # Negative test: if fc2 is shifted to 56 kHz (spacing < 10 kHz), overlap occurs
    ch2_bad = FDMChannel(carrier_hz=56000.0, bandwidth_hz=B_baseband, name="Voice Ch 2 Overlapping")
    report_bad = check_fdm_spectral_overlap([ch1, ch2_bad], fm_hz=fm_system)
    assert report_bad.is_valid is False
    assert len(report_bad.overlaps) > 0



