"""Acceptance suite for representative official UPC Senyals i Sistemes problems (Level C).

Cases mix direct calls to generalized domain APIs with explicit analytical
checks written in the test where an exercise is a closed-form identity.
A case is not an end-to-end engine acceptance test unless it actually invokes
the relevant domain operation and compares its result with the transcribed source.
"""

import cmath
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
    triangle_wave_t,
    modulated_rect_t,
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
from academic_core.domain.signals.line_spectrum import LineSpectrum
from academic_core.domain.signals.radar_doppler import (
    doppler_shift_hz,
    radial_velocity_from_doppler,
)
from academic_core.domain.signals.matched import (
    correlate_via_dft_flip,
    delay_from_correlation_onset,
    delay_estimation_plan,
    cross_correlation,
    estimate_channel_delay,
    matched_filter_detect,
)
from academic_core.domain.signals.harmonic_selection import modulated_rect_harmonic_selector
from academic_core.domain.signals.model import Axis, Signal, SignalKind
from academic_core.domain.signals.modulation import (
    FDMChannel,
    fdm_guard_bands_hz,
    fdm_min_carrier_spacing_hz,
    fdm_min_sampling_hz,
    pack_fdm_channels,
)
from academic_core.domain.signals.sampling import (
    max_input_bandwidth_after_product_hz,
    evaluate_sampling_nyquist,
)
from academic_core.domain.signals.spectral_read import solve_inverse_spectrum
from academic_core.domain.signals.spectrum import compute_spectrum
from academic_core.domain.signals.template import FilterTemplate, FilterType
from academic_core.domain.signals.transfer_function import FourierSeriesAnalyzer, TransferFunctionS, TransferFunctionZ, fourier_series_t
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
    """UPC 2on control 29-5-2019 Ej2 (PDF oficial con solucion): x(t) real de 1 s
    con contenido hasta 1 kHz; y(t)=alpha x(t-t0); retardo maximo 1 s; metodo de
    4 pasos con G[0]=X[0], G[k]=X[N-k], z=IDFT{Y G}, maximo de z.
    Oficial: b) fm=2000; c) 2000 muestras de x y 4000 de y; d) G es la DFT de
    x girado circularmente (x[-m]), y Y G da la correlacion circular, que es la
    lineal si N es suficiente; e) Nmin=5999; f) t0 = posicion del maximo / 2000.

    Regla 11 (2026-12-19): el enunciado no da ningun retardo ni atenuacion (la
    prueba antigua los inventaba). El motor da fm, longitudes y Nmin
    (``delay_estimation_plan``, igual que ES-66), la regla de f)
    (``delay_from_peak_index``, evaluada en posiciones: transcripcion de la forma
    oficial) y aplica los 4 pasos (``correlate_via_dft_flip``): G es el giro
    circular de X y la condicion circular = lineal vale justo desde N = Nmin.
    """
    plan = delay_estimation_plan(transmitted_duration_s=1.0, max_delay_s=1.0, bandwidth_hz=1000.0)
    assert plan.fm_hz == pytest.approx(2000.0)
    assert (plan.transmitted_samples, plan.received_samples) == (2000, 4000)
    assert plan.min_dft_N == 5999
    for pos in (0, 1, 800, 2000):
        assert plan.delay_from_peak_index(pos) == pytest.approx(pos / 2000.0)
    x_len = [0.0] * plan.transmitted_samples
    y_len = [0.0] * plan.received_samples
    assert correlate_via_dft_flip(x_len, y_len, plan.min_dft_N).circular_equals_linear is True
    assert correlate_via_dft_flip(x_len, y_len, plan.min_dft_N - 1).circular_equals_linear is False


# ---------------------------------------------------------------------------
# ES-03: Examen 22-12-2020 & 25-05-2021 (Control 2)
# ---------------------------------------------------------------------------

def test_es03_exam_2020_2021_triangular_window_reading():
    """2on control grup 40, 25-05-2021 (230088), Exercici 1 (PDF oficial
    aportado por el usuario; mismo ejercicio en el Control 2 de 230913).

    Enunciado: ventana triangular w_L[n] = p_L1[n] * p_L1[n] / L1 con
    L = 2 L1 - 1; DFT N = 2000; figura |X[k]|: k=400 |X|=125, k=600 |X|=75,
    k=680 |X|=0, con un lobulo secundario dibujado entre el lobulo de k=600
    y el cero de k=680 (k=680 es el 2.o cero: ``null_order=2``, lectura de la
    figura); fm = 500 Hz.
    Oficial: f1=100 Hz, f2=150 Hz, f0=50 Hz; L1=50, L=99; A1=5, A2=3; Px=17.

    Regla 11 (2026-12-19): antes A1, A2 y Px eran subpregunta no soportada
    (el motor tomaba k=680 como primer cero). Con el PDF se transcribe el
    orden del cero y la convencion de longitud del enunciado
    (``triangular_length_offset=-1``: L = 2 L1 - 1); el motor da todo.
    """
    res = solve_inverse_spectrum(
        N=2000,
        peaks=[(400, 125.0), (600, 75.0)],
        nulls=[680],
        null_order=2,
        fm=500.0,
        window_hint=WindowKind.TRIANGULAR,
        triangular_length_offset=-1,
    )
    assert res.tones[0].f_hz == pytest.approx(100.0)
    assert res.tones[1].f_hz == pytest.approx(150.0)
    assert res.fundamental_hz == pytest.approx(50.0)
    assert res.L == 99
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
    # x[n] = 3 cos(2 pi n / 4): amplitud leida por el motor de su propia DFT
    xn = sample_tones([Tone(2.0, 2000.0), Tone(1.0, 6000.0)], fm_hz=8000.0, count=8)
    k, mag = compute_spectrum(xn, N=8).positive_frequency_peak()
    tone = solve_inverse_spectrum(N=8, peaks=[(k, mag)], fm=8000.0, L_hint=8).tones[0]
    assert (tone.f_hz, tone.amplitude) == pytest.approx((2000.0, 3.0))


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
    # y_ss = 2.0: ganancia en continua del sistema del enunciado
    acc = TransferFunctionZ.from_difference_equation("y[n] = x[n] + 0.5*y[n-1]")
    assert acc.response_at(0.0).value == pytest.approx(2.0, abs=1e-12)


# ---------------------------------------------------------------------------
# ES-10: Examen 24-03-2023 (1r control 2023 - Integrator & IIR Modulation)
# ---------------------------------------------------------------------------

def test_es10_exam_2023_integrator_nulls_and_iir_modulation():
    """1er control 24-03-2023 (230088), PDF oficial aportado por el usuario.

    Ej1: y(t) = (1/T) int_{-T/2}^{T/2} x(t - tau) d tau, T = 20 ms ->
    h(t) = (1/T) Pi(t/T); oficial H(f) = sinc(fT): |H(0)| = 1, ceros en
    f = k/T (50 Hz y armonicos). (Antes la prueba usaba la version causal
    (t - T/2); el enunciado es la centrada.)

    Ej2 (antes subpregunta no soportada): figura y[n] = x[n] + a y[n-1],
    a = -1/2. Oficial: h[n] = (-1/2)^n u[n]; |H|^2 = 4/(5 + 4 cos 2piF):
    |H(0)|^2 = 4/9, |H(0.25)|^2 = 4/5, |H(0.5)|^2 = 4 -> pasa-altos;
    x[n] = 6 - 2 sin(2pi n/2) -> y[n] = 4. h1[n] = h[n] cos(2pi n/2):
    |H1|^2 = 4/(5 - 4 cos 2piF) (4, 4/5, 4/9) -> pasa-bajos; sin modulador:
    y[n] = x[n] + (1/2) y[n-1] (b = 1/2); x[n] = 2 + 6 cos(2pi n/2) ->
    y[n] = 4 + 4 cos(pi n) = 8 sum delta[n - 2k].
    El motor: ``from_difference_equation``, ``impulse_response``,
    ``response_at``, ``passband_character``, ``modulated_by_cosine``,
    ``response_to_tones``. Tolerancia 1e-12 (aritmetica en coma flotante).
    """
    T = 0.02
    h = rect_pulse_t(A=1.0 / T, t0=0.0, T=T, dt=1e-5)
    assert abs(h.fourier_transform_at_hz(0.0)) == pytest.approx(1.0, abs=1e-9)
    for f in (50.0, 100.0, 150.0, 200.0):
        assert abs(h.fourier_transform_at_hz(f)) == pytest.approx(0.0, abs=1e-9)

    H = TransferFunctionZ.from_difference_equation("y[n] = x[n] - 0.5*y[n-1]")  # figura con a = -1/2
    assert H.impulse_response(5) == pytest.approx([1.0, -0.5, 0.25, -0.125, 0.0625], abs=1e-12)
    assert H.response_at(0.0).mag_squared == pytest.approx(4 / 9, abs=1e-12)
    assert H.response_at(0.25).mag_squared == pytest.approx(4 / 5, abs=1e-12)
    assert H.response_at(0.5).mag_squared == pytest.approx(4.0, abs=1e-12)
    assert H.passband_character() == "highpass"
    y3 = H.response_to_tones([(6.0, 0.0, "cos"), (-2.0, 1 / 2, "sin")])
    assert [y3.value_at(n) for n in range(6)] == pytest.approx([4.0] * 6, abs=1e-12)

    H1 = H.modulated_by_cosine(1 / 2)
    assert H1.response_at(0.0).mag_squared == pytest.approx(4.0, abs=1e-12)
    assert H1.response_at(0.25).mag_squared == pytest.approx(4 / 5, abs=1e-12)
    assert H1.response_at(0.5).mag_squared == pytest.approx(4 / 9, abs=1e-12)
    assert H1.passband_character() == "lowpass"
    assert len(H1.a) == 2 and H1.a[1] == pytest.approx(-0.5, abs=1e-12)  # y[n] = x[n] + (1/2) y[n-1]
    assert len(H1.b) == 1
    y6 = H1.response_to_tones([(2.0, 0.0, "cos"), (6.0, 1 / 2, "cos")])
    assert [y6.value_at(n) for n in range(6)] == pytest.approx([8.0, 0.0] * 3, abs=1e-12)


# ---------------------------------------------------------------------------
# ES-11: Examen 26-10-2022 (1r control 2022 - Spectral Inversion & Matched Filter)
# ---------------------------------------------------------------------------

def test_es11_exam_2022_spectral_inversion_and_matched_filter():
    """SIN SOLUCION OFICIAL (excluido, 2026-12-19). Inversion de banda por
    (-1)^n: el enunciado aparece en el 1er control G10 26-10-2022 Ej2.7 (UPC),
    pero el PDF aportado solo trae el enunciado; el filtro adaptado antipodal
    s0=[1,1,1,1] no se ha localizado en ninguno de los PDF aportados. Queda como
    comprobacion del motor, no como validacion regla 11.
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

    Ej1.7 (UPC final 7-1-2022, PDF oficial): x(t)=Pi((t-25)/100); la figura de
    r_yx marca su inicio en t1=150 s (y el maximo en 250 s). Oficial: T = 250 s
    y final efectivo t3 = T + 50 + 100 = 400 s, con la duracion efectiva de h
    redondeada por la propia solucion a "50 s aproximadamente" (ap. 1b: 46 s).
    Regla 11 (2026-12-19): el motor deduce T y t3 de los soportes de r_x y h
    (``delay_from_correlation_onset``); tolerancia de 5 s en t3 por ese redondeo
    oficial (46 -> 50), T exacto al paso de 0.5 s.
    """
    H = TransferFunctionS.from_exponential_impulse(1.0, 10.0)
    assert H.response_at_hz(0.0).gain_db == pytest.approx(20.0, abs=1e-9)
    fc = H.half_power_hz()
    assert fc == pytest.approx(1.0 / (20.0 * math.pi), rel=1e-6)
    assert H.response_at_hz(fc).gain_db == pytest.approx(20.0 - 3.0103, abs=1e-3)

    h = exponential_t(A=1.0, tau=10.0, dt=1e-3, t_start=0.0, t_end=400.0)
    assert h.time_to_energy_fraction(0.99) == pytest.approx(23.03, abs=0.01)
    assert h.first_time_below(0.01) == pytest.approx(46.05, abs=0.01)

    x = rect_pulse_t(A=1.0, t0=25.0, T=100.0, dt=0.5)
    hc = exponential_t(A=1.0, tau=10.0, dt=0.5, t_start=0.0, t_end=200.0)
    reading = delay_from_correlation_onset(onset_s=150.0, transmitted=x, channel_h=hc)
    assert reading.delay_s == pytest.approx(250.0, abs=0.5)
    assert reading.effective_end_s == pytest.approx(400.0, abs=5.0)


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
    # cancelacion perfecta: h * h_inv = delta[n]
    # El inverso de este eco es el recursivo 1/(1 + a z^-M), de polos |p| = a^(1/M)
    inverso = ReverberatorIIR(a=-a, L=M)
    assert inverso.is_stable is True and inverso.pole_magnitude == pytest.approx(0.9949, abs=1e-4)
    out = inverso.process(echo.process([1.0] + [0.0] * 499))
    assert out == pytest.approx([1.0] + [0.0] * 499, abs=1e-12)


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
    """SIN FUENTE (excluido, 2026-12-19). El nombre atribuia el caso al parcial
    del 20-12-2023, pero ese examen (PDF aportado) no tiene ningun ejercicio de
    radar (Ej1 muestreo, Ej2 DSF, Ej3 correlaciones: ES-78..ES-80); el ES-18 del
    catalogo canonico («100 veces inferior») tampoco aparece en los PDF. D=45 y
    alpha=0.5 son datos elegidos por la prueba: comprobacion del motor, no
    validacion regla 11.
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

def _tremolo_2020_statement_chain():
    """UPC Final 10-1-2020 Ej1, transcrito del enunciado: y=(alpha+beta z)x,
    beta=alpha-1, alpha=0.5, x=cos(2pi 400 t), z=z0*h, z0 triangular de
    periodo To=0.1 s entre +1 (t=0) y -1 (t=To/2), h=Pi(t/Tr)cos(2pi fh t)
    con Tr, fh a elegir para quitar las componentes de z0 por encima de 20 Hz
    (se conserva la fundamental). Solo encadena llamadas al motor."""
    alpha, To, fx = 0.5, 0.1, 400.0
    z0 = triangle_wave_t(A=1.0, T0=To, dt=1e-5)
    z0_rep = FourierSeriesAnalyzer(T0=To).analyze_signal(z0, max_harmonic_K=9)
    design = modulated_rect_harmonic_selector(z0_rep.nonzero_harmonic_frequencies_hz(rel_tol=1e-4),
                                              keep_hz=z0_rep.f0)
    h = modulated_rect_t(T=design.Tr_s, f=design.fh_hz, dt=1e-5)
    z_rep = z0_rep.through_impulse_response(h)

    def tremolo(z_signal, kind, fm):
        pts = list(z_signal.axis.points())
        vals = tuple((alpha + (alpha - 1.0) * v) * math.cos(2.0 * math.pi * fx * t)
                     for v, t in zip(z_signal.values, pts))
        return Signal(kind=kind, axis=z_signal.axis, values=vals, fm=fm)

    return alpha, To, z0_rep, design, h, z_rep, dict(z_rep.c_k), tremolo


def test_es19_exam_2020_01_10_final_musical_tremolo_am():
    """UPC Final 10-1-2020 Ej1 (PDF oficial con solucion): apartados 1-8.

    Oficial: 1) lineal y variante; 2) z0 triangular: Zo(f)=sum sinc^2(k/2)
    delta(f -+ k 10) (k impar: 10, 30, 50, ... Hz); 3-4) fh=10 Hz, Tr=0.05 s,
    H(+-10)=Tr/2=1/40 (opcion 1; Tr=0.1 tambien vale); 5) z(t)=0.0203cos(2pi10t);
    6) rayas en 400 Hz (peso 1/4) y 390/410 Hz; 7) Ty=0.1 s; 8) fx <= 3990 Hz.

    Regla 11 (2026-12-19): reescrito con el enunciado real (antes se usaba una
    cuadrada en vez de la triangular). ERRATA OFICIAL en el apartado 6: el peso
    de las rayas 390/410 Hz es -0.0051/2 = -0.00254, no -0.0051 (Z(f-400)/4 con
    Z(10)=0.01015); se aserta el valor correcto y queda catalogado.
    """
    alpha, To, z0_rep, design, h, z_rep, zc, tremolo = _tremolo_2020_statement_chain()
    # 1) linealidad e invariancia del sistema del enunciado (con la z del enunciado)
    def z_of_t(t):
        return sum((c * cmath.exp(2j * math.pi * k * t / To)).real for k, c in zc.items())
    props = verify_continuous_system_properties(
        lambda x: (lambda t: (alpha + (alpha - 1.0) * z_of_t(t)) * x(t)))
    assert props.is_linear is True and props.is_time_invariant is False
    # 2) Zo(f): deltas en multiplos impares de 10 Hz con area sinc^2(k/2)
    assert z0_rep.f0 == pytest.approx(10.0)
    assert z0_rep.nonzero_harmonic_frequencies_hz(rel_tol=1e-4)[:4] == pytest.approx([10.0, 30.0, 50.0, 70.0])
    for k in (1, 3, 5, 7):
        official = (math.sin(math.pi * k / 2.0) / (math.pi * k / 2.0)) ** 2
        assert dict(z0_rep.c_k)[k].real == pytest.approx(official, abs=1e-6)
    # 3-4) filtro: fh, Tr y H(10)
    assert design.fh_hz == pytest.approx(10.0)
    assert design.Tr_s == pytest.approx(0.05)
    assert abs(h.fourier_transform_at_hz(10.0)) == pytest.approx(1.0 / 40.0, abs=1e-8)
    # 5) z(t) = 0.0203 cos(2 pi 10 t) (oficial redondeado a 4 decimales)
    assert z_rep.nonzero_harmonic_frequencies_hz(rel_tol=1e-3) == pytest.approx([10.0])
    assert z_rep.amplitude(1) == pytest.approx(0.0203, abs=5e-5)
    # 6) Y(f): 1/4 en 400 Hz y rayas en 390/410 Hz
    za = fourier_series_t(zc, T0=To, dt=1e-5, periods=1)
    y_rep = FourierSeriesAnalyzer(T0=To).analyze_signal(tremolo(za, SignalKind.ANALOG_MODEL, 1e5),
                                                        max_harmonic_K=45)
    assert y_rep.nonzero_harmonic_frequencies_hz(rel_tol=1e-3) == pytest.approx([390.0, 400.0, 410.0])
    yc = dict(y_rep.c_k)
    assert yc[40].real == pytest.approx(0.25, abs=1e-6)
    assert yc[39].real == pytest.approx(-0.0051 / 2.0, abs=5e-5)  # errata oficial x2 (ver docstring)
    assert yc[41].real == pytest.approx(-0.0051 / 2.0, abs=5e-5)
    # 7) Ty, sobre la implementacion digital a fm = 8 kHz
    fm = 8000.0
    y = tremolo(fourier_series_t(zc, T0=To, dt=1.0 / fm, periods=3), SignalKind.DIGITAL, fm)
    assert y.fundamental_period(max_period_samples=1200) == pytest.approx(0.1)
    # 8) ancho de banda maximo de x(t)
    f_mod = max(z_rep.nonzero_harmonic_frequencies_hz(rel_tol=1e-3))
    assert max_input_bandwidth_after_product_hz(fm, f_mod) == pytest.approx(3990.0)


# ---------------------------------------------------------------------------
# ES-20: Examen Solucions_P3_SST (DTMF Dual-Tone Separation & Power)
# ---------------------------------------------------------------------------

def test_es20_exam_solucions_p3_sst_dtmf_tone_separation_and_power():
    """Solucions P3 SST, examen parcial 30/10/2024 (Tardor 2024), Problema 3.1
    (PDF oficial aportado por el usuario).

    Enunciado: x_d(t) = (cos(2pi f_f t) + cos(2pi f_c t)) Pi(t/T), T -> inf,
    digito 6 (tabla DTMF: f_f = 770 Hz, f_c = 1477 Hz); x_i = x_d cos(2pi f_i t)
    con f_i = 1477 Hz; h(t) paso bajo ideal de ancho de banda B_h.
    Oficial: X_i(f) = (1/2)delta(f) + (1/4)[delta(f+-707) + delta(f+-2247) +
    delta(f+-2954)]; B_h < 707 Hz; Y_i(f) = (1/2)delta(f); P_yi = 1/4.

    Regla 11 (2026-12-19): antes subpregunta no soportada (sin fuente). El motor
    (``line_spectrum``) multiplica las rayas, da la cota de B_h, la salida y la
    potencia. Rayas y frecuencias exactas (Fraction); tolerancia 1e-12.
    """
    f_f, f_c = DTMF_KEYPAD["6"]
    assert (f_f, f_c) == (770.0, 1477.0)
    x_d = LineSpectrum.from_tones([(1.0, f_f, "cos"), (1.0, f_c, "cos")])
    x_i = x_d.times(LineSpectrum.from_tones([(1.0, 1477.0, "cos")]))
    assert x_i.dc == pytest.approx(0.5, abs=1e-12)
    for f in (707, 2247, 2954):
        assert x_i.coefficient_at(f) == pytest.approx(0.25, abs=1e-12)
        assert x_i.coefficient_at(-f) == pytest.approx(0.25, abs=1e-12)
    assert len(x_i.lines) == 7
    assert x_i.max_dc_only_lowpass_bandwidth() == 707  # B_h < 707 Hz
    y_i = x_i.dc_only()
    assert y_i.lines == ((0, pytest.approx(0.5, abs=1e-12)),)
    assert y_i.average_power == pytest.approx(0.25, abs=1e-12)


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

    The engine gives the separation. The particular carriers are not unique
    ("e.g." in the official answer): sub-question excluded as non-unique; the
    engine checks that the official example meets the statement (guards of
    2 kHz between consecutive bands) and that a closer plan does not.
    """
    assert fdm_min_carrier_spacing_hz(4000.0, 2000.0) == pytest.approx(10000.0)
    oficial = [FDMChannel(n, 4000.0, fc) for n, fc in (("1", 50e3), ("2", 60e3), ("3", 70e3))]
    assert min(fdm_guard_bands_hz(oficial)) >= 2000.0
    junto = [FDMChannel(n, 4000.0, fc) for n, fc in (("1", 50e3), ("2", 59e3), ("3", 70e3))]
    assert min(fdm_guard_bands_hz(junto)) < 2000.0



