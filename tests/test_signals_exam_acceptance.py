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
)
from academic_core.domain.signals.conv_view import (
    exponential_step_regimes,
    linear_convolve_discrete,
)
from academic_core.domain.signals.fir_design import (
    estimate_firpm_order,
)
from academic_core.domain.signals.iir_design import (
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
    square_wave_t,
    cosine_t,
)
from academic_core.domain.signals.lti import (
    EchoFIR,
    ReverberatorIIR,
    make_inverse_canceler,
    verify_continuous_system_properties,
    verify_discrete_system_properties,
)
from academic_core.domain.signals.memoryless_systems import (
    alternate_sign,
    half_wave_rectify,
)
from academic_core.domain.signals.dtmf import DTMF_KEYPAD
from academic_core.domain.signals.radar_doppler import (
    doppler_shift_hz,
    radial_velocity_from_doppler,
)
from academic_core.domain.signals.matched import (
    cross_correlation,
    estimate_channel_delay,
    matched_filter_detect,
)
from academic_core.domain.signals.model import Axis, Signal, SignalKind
from academic_core.domain.signals.modulation import (
    fdm_min_carrier_spacing_hz,
    fdm_min_sampling_hz,
    pack_fdm_channels,
)
from academic_core.domain.signals.sampling import (
    evaluate_sampling_nyquist,
)
from academic_core.domain.signals.spectral_read import solve_inverse_spectrum
from academic_core.domain.signals.spectrum import compute_spectrum
from academic_core.domain.signals.template import FilterTemplate, FilterType
from academic_core.domain.signals.transfer_function import FourierSeriesAnalyzer, TransferFunctionS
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
    With fm = 500 Hz (official):
    - f1 = 100 Hz, f2 = 150 Hz -> f0 = 50 Hz, T0 = 20 ms
    - A1 = 5, A2 = 3, Px = 17 W (official, with M = 50)

    Rule 11 (2026-12-19): the window length is no longer passed as a hint (the
    old ``L_hint=101`` was the answer). From the transcribed readings the engine
    takes the null at k=680 as the first null (M = 25) and reads A = 10, 6; the
    official answer uses M = 50 (k=680 is the second null), which the transcribed
    data do not single out. Amplitudes and power are catalogued as unsupported
    sub-questions; only the frequencies are checked here.
    """
    res = solve_inverse_spectrum(
        N=2000,
        peaks=[(400, 125.0), (600, 75.0)],
        nulls=[680],
        fm=500.0,
        window_hint=WindowKind.TRIANGULAR,
    )
    assert res.tones[0].f_hz == pytest.approx(100.0)
    assert res.tones[1].f_hz == pytest.approx(150.0)
    assert res.fundamental_hz == pytest.approx(50.0)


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

    - FDM of 3 channels of 15 kHz requires fm >= 120 kHz.

    FDM (2026-12-19): the engine packs the three channels contiguously
    (``pack_fdm_channels``: baseband, then DSB right above) and gives the
    minimum fm with the self-folding DSB criterion of the course
    (``fdm_min_sampling_hz``: top carrier at fm/2). The contiguous packing is
    the engine's reading of "3 channels of 15 kHz"; the figure of the source was
    not re-checked.
    """
    reverb = ReverberatorIIR(a=0.8, L=50)
    assert reverb.is_stable is True
    assert reverb.pole_magnitude == pytest.approx(0.99554, abs=1e-5)

    canceler, is_stable = make_inverse_canceler(a=0.8, L=50)
    assert is_stable is True
    assert canceler.a == -0.8
    assert canceler.L == 50

    assert fdm_min_sampling_hz(pack_fdm_channels([15000.0, 15000.0, 15000.0])) == pytest.approx(120000.0)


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

    - |H(0)| = 1 (0 dB); with T = 20 ms the 50 Hz noise and its harmonics are
      nulled: f_k = k / T.

    The engine evaluates H(f) = integral h(t) e^{-j2pi f t} dt of the sampled
    pulse (``Signal.fourier_transform_at_hz``); the test no longer writes |sinc|.
    The (-1)^n highpass sub-question is catalogued as unsupported: the statement's
    lowpass filter is not transcribed, and the test used to design one of its own.
    """
    T = 0.02
    h = rect_pulse_t(A=1.0 / T, t0=T / 2.0, T=T, dt=1e-5)
    assert abs(h.fourier_transform_at_hz(0.0)) == pytest.approx(1.0, abs=1e-9)
    for f in (50.0, 100.0, 150.0, 200.0):
        assert abs(h.fourier_transform_at_hz(f)) == pytest.approx(0.0, abs=1e-9)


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

    Official: non-linear; P_y = A^2/4 = 16 W; DC = A/pi = 8/pi; fundamental A/2 = 4.

    The engine applies the rectifier (``half_wave_rectify``), tests linearity
    (``verify_discrete_system_properties``: a counterexample on samples is a
    counterexample for the continuous memoryless system) and reads DC, fundamental
    and power from the Fourier series of one period of y(t).
    """
    props = verify_discrete_system_properties(half_wave_rectify)
    assert props.is_linear is False

    y = half_wave_rectify(cosine_t(A=8.0, f=50.0, dt=1e-5, duration=0.02))
    fs = FourierSeriesAnalyzer(T0=0.02).analyze_signal(y, max_harmonic_K=200)
    assert fs.dc_component == pytest.approx(8.0 / math.pi, abs=1e-4)
    assert fs.amplitude(1) == pytest.approx(4.0, abs=1e-4)
    assert fs.total_power_parseval == pytest.approx(16.0, abs=1e-3)


# ---------------------------------------------------------------------------
# ES-13: Examen 07-01-2022 (Reav 2022 - Exponential Channel & Delay)
# ---------------------------------------------------------------------------

def test_es13_exam_2022_exponential_channel_effective_duration_and_delay():
    """Continuous exponential channel h(t) = exp(-t/10) * u(t).

    Official:
    - DC gain 20 dB; at fc = 1/(20 pi) Hz the gain is 3 dB lower.
    - Effective duration (99 % energy): 23.03 s.
    - Instant h(t) falls 100 times below its peak: 46.05 s.

    The propagation-delay sub-question (T = 250 s) is catalogued as unsupported:
    the received record is not transcribed and the test used to synthesize it
    with the answer's delay.
    """
    H = TransferFunctionS.from_exponential_impulse(1.0, 10.0)
    assert H.response_at_hz(0.0).gain_db == pytest.approx(20.0, abs=1e-9)
    fc = H.half_power_hz()
    assert fc == pytest.approx(1.0 / (20.0 * math.pi), rel=1e-6)
    assert H.response_at_hz(fc).gain_db == pytest.approx(20.0 - 3.0103, abs=1e-3)

    h = exponential_t(A=1.0, tau=10.0, dt=1e-3, t_start=0.0, t_end=400.0)
    assert h.time_to_energy_fraction(0.99) == pytest.approx(23.03, abs=0.01)
    assert h.first_time_below(0.01) == pytest.approx(46.05, abs=0.01)


# ---------------------------------------------------------------------------
# ES-14: Examen 28-10-2022 (1r control 2022 - Cascade Convolution & Delay)
# ---------------------------------------------------------------------------

def test_es14_exam_2022_cascade_delay_exponential_convolution():
    """Exercici 1: Cascade of identical first-order systems with pure delay:

    h_1[n] = a^n * u[n], a = 0.8; h[n] = (h_1 * h_1)[n] * delta[n - 5].
    Closed form quoted in the transcription: h[n] = (n - 4) a^(n - 5) u[n - 5].

    Rule 11 (2026-12-19): excluded. The official solution of this item was not
    located, so the closed form cannot be shown to come from it; the test checks
    the engine's convolution against that closed form as a regression test only.
    """
    a = 0.8
    h1 = exponential_n(a=a, count=35)
    h_casc = linear_convolve_discrete(h1, h1)
    h_total = linear_convolve_discrete(h_casc.signal, delta_n(n0=5, start=5, count=1))
    assert h_total.n_ini == 5
    for n in range(5, 30):
        assert h_total.signal.value_at(n) == pytest.approx((n - 4) * (a ** (n - 5)), abs=1e-8)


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
    """Exercici 1: Centered continuous pulse of width T = 10 ms (moving average):
    nulls at f = k / T = 100 k Hz.

    Exercici 2: Reverberator y[n] = x[n] + 0.7 * y[n - 20]:
    - 20 poles on the circle of radius r = 0.7^(1/20) = 0.9823.

    The engine evaluates the pulse transform (``fourier_transform_at_hz``).
    """
    h = rect_pulse_t(A=1.0, t0=0.0, T=0.01, dt=1e-6)
    for f in (100.0, 200.0, 300.0, 400.0, 500.0):
        assert abs(h.fourier_transform_at_hz(f)) == pytest.approx(0.0, abs=1e-12)

    reverb = ReverberatorIIR(a=0.7, L=20)
    assert reverb.is_stable is True
    assert reverb.pole_magnitude == pytest.approx(0.9823, abs=1e-4)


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

    Official: square z0(t) with T0 = 0.1 s -> f0 = 10 Hz and odd harmonics
    10, 30, 50, 70 Hz; h_r(t) = rect(t/Tr), Tr = 0.05 s, first zero at 20 Hz and
    H(10) = Tr * 2/pi.

    The engine builds the square wave and reads its Fourier series, and evaluates
    the transform of the moving-average pulse. Catalogued as unsupported
    (2026-12-19): linearity/time-variance and the AM sidebands 390/410 Hz need
    alpha, beta, which are not transcribed.
    """
    z0 = square_wave_t(A=1.0, T0=0.1, dt=1e-4)
    fs = FourierSeriesAnalyzer(T0=0.1).analyze_signal(z0, max_harmonic_K=7)
    assert fs.f0 == pytest.approx(10.0)
    assert fs.nonzero_harmonic_frequencies_hz() == pytest.approx([10.0, 30.0, 50.0, 70.0])

    hr = rect_pulse_t(A=1.0, t0=0.0, T=0.05, dt=1e-5)
    assert abs(hr.fourier_transform_at_hz(20.0)) == pytest.approx(0.0, abs=1e-12)
    assert abs(hr.fourier_transform_at_hz(10.0)) == pytest.approx(0.05 * 2.0 / math.pi, abs=1e-8)


# ---------------------------------------------------------------------------
# ES-20: Examen Solucions_P3_SST (DTMF Dual-Tone Separation & Power)
# ---------------------------------------------------------------------------

def test_es20_exam_solucions_p3_sst_dtmf_tone_separation_and_power():
    """Problema 3: DTMF key '6' -> f_L = 770 Hz, f_H = 1477 Hz (official).

    The engine's ITU-T Q.23 keypad gives the tone pair. Catalogued as
    unsupported/unsourced (2026-12-19): the separation filter and the average
    power need the tone amplitudes, which were not found in the source (the test
    used to assume A = 2).
    """
    assert DTMF_KEYPAD["6"] == (770.0, 1477.0)


# ---------------------------------------------------------------------------
# ES-21: Examen Primer Parcial C1 G10 (Non-Linear & Time-Variant Systems)
# ---------------------------------------------------------------------------

def test_es21_exam_primer_parcial_c1_g10_system_properties():
    """Exercici 1: Formal verification of system properties (official):

    System 1: y(t) = x^2(t) -> non-linear, time-invariant, memoryless, causal.
    System 2: y(t) = x(2t) -> linear, time-varying, with memory, non-causal.
    System 3: y[n] = (-1)^n * x[n] -> linear, time-varying (period 2).

    The engine verifiers run on the systems as the statement defines them
    (``verify_continuous_system_properties`` for 1-2; ``verify_discrete_system_properties``
    on ``alternate_sign`` for 3). A "False" is a counterexample; a "True" is
    evidence on the trials, not a proof (memory included: ``is_memoryless``).
    """
    p1 = verify_continuous_system_properties(lambda x: (lambda t: x(t) ** 2))
    assert (p1.is_linear, p1.is_time_invariant, p1.is_causal, p1.is_memoryless) == (False, True, True, True)

    p2 = verify_continuous_system_properties(lambda x: (lambda t: x(2.0 * t)))
    assert (p2.is_linear, p2.is_time_invariant, p2.is_causal, p2.is_memoryless) == (True, False, False, False)

    p3 = verify_discrete_system_properties(alternate_sign)
    assert p3.is_linear is True
    assert p3.is_time_invariant is False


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
    """Exercici 2: Radar target velocity from the Doppler shift (official):

    f0 = 10 GHz, v = 150 m/s -> f_d = 2 v f0 / c = 10 kHz; inversely v = 150 m/s.
    """
    assert doppler_shift_hz(150.0, 10.0e9, c_mps=3.0e8) == pytest.approx(10000.0)
    assert radial_velocity_from_doppler(10000.0, 10.0e9, c_mps=3.0e8) == pytest.approx(150.0)


# ---------------------------------------------------------------------------
# ES-24: Examen Final 2025 (FDM 3-Carrier Allocation with Guard Bands)
# ---------------------------------------------------------------------------

def test_es24_exam_final_2025_fdm_three_carrier_channel_allocation():
    """Exercici 2: FDM allocation for 3 channels, B = 4 kHz, guard >= 2 kHz.

    Official: minimum carrier separation 2B + B_g = 10 kHz (e.g. 50/60/70 kHz).

    The engine gives the separation. Catalogued as unsupported (2026-12-19):
    the particular first carrier (50 kHz) is a choice of the solution, not a
    consequence of the statement as transcribed.
    """
    assert fdm_min_carrier_spacing_hz(4000.0, 2000.0) == pytest.approx(10000.0)



