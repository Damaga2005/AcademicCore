"""Ventanas, STFT, FIR, funciones elípticas, coma fija, Fourier, histogramas, JPEG y simbólico."""

import cmath
import math

import pytest

np = pytest.importorskip("numpy")
signal = pytest.importorskip("scipy.signal")
special = pytest.importorskip("scipy.special")

from academic_core.domain.signals import empirical_distribution as ED
from academic_core.domain.signals import fir_design as FD
from academic_core.domain.signals import fourier_synth as FS
from academic_core.domain.signals import iir_prototypes as IIR
from academic_core.domain.signals import windows as W
from academic_core.domain.signals.experiment_record import make_acquisition
from academic_core.domain.signals.fir_parks_mcclellan import fir_magnitude_response
from academic_core.domain.signals.fir_window_template import design_fir_window_for_template
from academic_core.domain.signals.fixed_point_dsp import FixedPointFormat, fixed_point_sqnr_db
from academic_core.domain.signals.jpeg_baseline import (AC_LUMINANCE_CODES, DC_LUMINANCE_CODES,
                                                        entropy_code_block, huffman_codes)
from academic_core.domain.signals.library import cosine_t
from academic_core.domain.signals.minimum_phase import minimum_phase_allpass
from academic_core.domain.signals.spectrum import compute_spectrum
from academic_core.domain.signals.stft import stft_roundtrip
from academic_core.domain.signals.template import FilterTemplate


def test_kaiser_figures_and_bessel():
    # The expected figures were the engine's own approximation (-20 - 14.1*b/pi, 1 + b/pi); now they are
    # read from the transform of SciPy's window, zero-padded.
    L, pad = 1025, 1 << 19
    for beta in (0.0, 2.0, 5.0, 6.0, 9.0):
        spec = W.analyze_window(W.WindowKind.KAISER, L, beta=beta)
        mag = np.abs(np.fft.rfft(signal.windows.kaiser(L, beta), pad))
        null = next(i for i in range(1, len(mag) - 1) if mag[i] < mag[i - 1] and mag[i] <= mag[i + 1])
        assert spec.null_F_factor == pytest.approx(null / pad * L, rel=3e-3)
        assert spec.sidelobe_db == pytest.approx(20 * math.log10(mag[null:].max() / mag[0]), abs=0.05)
    assert W.analyze_window(W.WindowKind.KAISER, 33, beta=600.0).sidelobe_db < -5000   # deep, still finite
    for x in (0.0, 1.0, 12.5, 60.0, 300.0):
        assert W.bessel_i0(x) == pytest.approx(float(special.i0(x)), rel=1e-13)
    assert W.bessel_i0(2.0, terms=12) == pytest.approx(float(special.i0(2.0)), rel=1e-13)
    with pytest.raises(Exception, match="did not converge in 5 terms"):
        W.bessel_i0(20.0, terms=5)


def test_stft_roundtrip_error_statistics():
    x = cosine_t(A=1.0, f=50.0, dt=0.001, duration=0.3)
    out = stft_roundtrip(x, window_length=32, hop_size=8)
    pairs = [(float(a), float(b)) for a, b, d in zip(out.result.signal.values, x.values, out.result.denominator)
             if d > 1e-12]
    errs = [abs(a - b) for a, b in pairs]
    assert out.covered_samples == len(errs) > 250 and out.max_abs_error == max(errs) < 1e-12
    assert out.rms_error == pytest.approx(math.sqrt(sum(e * e for e in errs) / len(errs)), abs=1e-30)


def test_spectrum_size_with_zero_padding():
    x = cosine_t(A=1.0, f=50.0, dt=0.001, duration=0.008)
    n = len(x.values)
    assert compute_spectrum(x, N=n + 1, zero_padding=4).N == 4 * n
    assert compute_spectrum(x, N=4 * n + 5, zero_padding=4).N == 4 * n + 5
    res = compute_spectrum(x, N=n, shift_zero_to_center=True)
    assert list(res.values) == pytest.approx(list(np.fft.fftshift(np.fft.fft(np.array(x.values)))))
    with pytest.raises(Exception, match="truncation"):
        compute_spectrum(x, N=n - 1)


@pytest.mark.parametrize("N,kind,cut", [(21, "LOWPASS", 0.2), (21, "HIGHPASS", 0.3), (16, "LOWPASS", 0.25)])
def test_frequency_sampling_reproduces_the_samples(N, kind, cut):
    res = FD.design_fir_frequency_sampling(cut, N, getattr(FD.FilterType, kind))
    H = np.fft.fft(res.b_coefficients)
    kb = int(round(cut * N))
    low = np.array([1.0 if k <= kb or k >= N - kb else 0.0 for k in range(N)])
    want = low if kind == "LOWPASS" else 1 - low
    if N % 2 == 0:
        want[N // 2] = 0.0
    assert np.abs(H) == pytest.approx(want, abs=1e-12)
    assert list(res.b_coefficients) == pytest.approx(list(res.b_coefficients[::-1]), abs=1e-12)


def test_fir_magnitude_and_template_design():
    b, F = [1.0, 0.5, -0.25], [0.0, 0.13, 0.5]
    ref = np.abs(signal.freqz(b, 1, worN=2 * np.pi * np.array(F))[1])
    assert fir_magnitude_response(b, F) == pytest.approx(list(ref))
    template = FilterTemplate.from_tolerances(FD.FilterType.LOWPASS, 0.15, 0.25, 0.1, 0.1)
    assert template.href == pytest.approx(1.1)
    assert template.alpha_p_db == pytest.approx(-20 * math.log10(0.9 / 1.1))
    assert template.alpha_a_db == pytest.approx(-20 * math.log10(0.1 / 1.1))
    out = design_fir_window_for_template(template, W.WindowKind.RECTANGULAR, max_taps=201)
    taps = out.design.b_coefficients if hasattr(out, "design") else out[0].b_coefficients
    start = out.start_length if hasattr(out, "start_length") else out[3]
    assert start == int(math.ceil(0.9 / 0.1)) + (1 - int(math.ceil(0.9 / 0.1)) % 2)
    f, h = signal.freqz(taps, 1, worN=4096)
    mag = np.abs(h)
    assert np.all(mag[f <= 2 * np.pi * 0.15] <= 1.1 + 1e-9) and np.all(mag[f >= 2 * np.pi * 0.25] <= 0.1 + 1e-9)


def test_elliptic_functions_against_scipy():
    for phi, m in ((0.4, 0.3), (-0.4, 0.3), (1.2, 0.9), (math.pi / 2, 0.5), (1.5, 0.2)):
        assert IIR.elliptic_f_incomplete(phi, m) == pytest.approx(float(special.ellipkinc(phi, m)), abs=1e-9)
    for m in (0.1, 0.7, 0.95):
        K = float(special.ellipk(m))
        for u in (0.3 * K, 0.8 * K, 1.4 * K, -0.6 * K, 2.7 * K, 5.2 * K):
            sn, cn, dn = special.ellipj(u, m)[:3]
            assert IIR.jacobi_sncndn(u, m) == pytest.approx((sn, cn, dn), abs=1e-8), (u, m)


def test_fixed_point_sqnr_and_quantisation_step():
    fmt = FixedPointFormat(total_bits=12, frac_bits=8)
    q = 2.0 ** -8
    assert fixed_point_sqnr_db(fmt) == pytest.approx(10 * math.log10((fmt.max_value ** 2 / 2) / (q * q / 12)))
    info = make_acquisition(1000.0, 500, "generated", quantization_bits=8, full_scale=2.0)
    assert info.quantization_step == 4.0 / 256 and info.duration_s == 0.5


def test_presets_against_their_fourier_coefficients():
    P = FS.WaveformPreset
    T = 1.0
    t = (np.arange(20000) + 0.5) / 20000
    waves = {P.SQUARE: np.sign(np.sin(2 * np.pi * t)), P.TRIANGLE: 2 / np.pi * np.arcsin(np.sin(2 * np.pi * t)),
             P.SAWTOOTH: 2 * ((t + 0.5) % 1.0) - 1, P.HALF_WAVE_RECTIFIED: np.clip(np.sin(2 * np.pi * t), 0, None),
             P.FULL_WAVE_RECTIFIED: np.abs(np.sin(np.pi * 2 * t))}
    for preset, wave in waves.items():
        a0, hs = FS.FourierSeriesSynthesizer.get_preset_harmonics(preset, f0=1 / T, max_harmonics_K=6, amplitude=3.0)
        k_unit = 1
        assert a0 == pytest.approx(3 * wave.mean(), abs=1e-4), preset
        for h in hs:
            base = 2 * np.pi * h.k * t * k_unit
            assert h.a_k == pytest.approx(3 * 2 * np.mean(wave * np.cos(base)), abs=2e-3), (preset, h.k)
            assert h.b_k == pytest.approx(3 * 2 * np.mean(wave * np.sin(base)), abs=2e-3), (preset, h.k)
    report = FS.FourierSeriesSynthesizer.analyze_gibbs(P.SQUARE, f0=100.0, num_harmonics_K=31)
    assert report.measured_overshoot_pct == pytest.approx(8.95, abs=0.1)
    assert report.measured_peak_time_sec == pytest.approx(1 / (100 * 2 * 32), abs=1e-4)


def test_time_bandwidth_of_a_gaussian_is_minimal():
    fs = 1000.0
    n = np.arange(401) - 200
    g = np.exp(-0.5 * (n / 30.0) ** 2)
    out = FS.GaborUncertaintyEngine.calculate_uncertainty(list(g), fs)
    # para g(t)^2 gaussiana: Δt = σ/√2 y Δf = 1/(2√2 π σ)
    sigma = 30.0 / fs
    assert out.delta_t_sec == pytest.approx(sigma / math.sqrt(2), rel=1e-3)
    assert out.delta_f_hz == pytest.approx(1 / (2 * math.sqrt(2) * math.pi * sigma), rel=1e-2)
    assert out.theoretical_minimum == pytest.approx(1 / (4 * math.pi)) and out.is_optimal_gaussian


def test_histograms_and_equalisation():
    assert ED.gaussian_pdf(1.5, 0.5, 4.0) == pytest.approx(math.exp(-1 / 8) / math.sqrt(8 * math.pi))
    values = [-1.0, 0.0, 0.4, 1.0, 1.7, 2.0, 3.0]
    hist = ED.histogram_density(values, 4, 0.0, 2.0)
    ref = np.histogram([v for v in values if 0 <= v <= 2], bins=4, range=(0, 2))
    assert list(hist.counts) == list(ref[0]) and hist.n_out_of_range == 2
    eq = ED.histogram_equalization([0, 0, 0, 1, 1, 2, 3, 3], 4)
    assert eq.p == pytest.approx([3 / 8, 2 / 8, 1 / 8, 2 / 8]) and eq.mapping == [1, 2, 2, 3]


def test_jpeg_entropy_and_huffman_tables():
    assert huffman_codes([0, 2, 1] + [0] * 13, [5, 6, 7]) == {5: (0, 2), 6: (1, 2), 7: (4, 3)}
    with pytest.raises(Exception, match="more codes than fit"):
        huffman_codes([3] + [0] * 15, [1, 2, 3])
    block = [[0] * 8 for _ in range(8)]
    block[0][0] = 5
    block[7][7] = 1  # último del zigzag: 62 ceros = tres ZRL y una carrera de 14
    symbols, bits = entropy_code_block(block, 2)
    assert symbols == ("(2)(3)", "(15,0)", "(15,0)", "(15,0)", "(14,1)(1)")
    zrl = format(AC_LUMINANCE_CODES[0xF0][0], f"0{AC_LUMINANCE_CODES[0xF0][1]}b")
    last = format(AC_LUMINANCE_CODES[0xE1][0], f"0{AC_LUMINANCE_CODES[0xE1][1]}b")
    dc = format(DC_LUMINANCE_CODES[2][0], f"0{DC_LUMINANCE_CODES[2][1]}b")
    assert bits == dc + "11" + zrl * 3 + last + "1"


def test_minimum_phase_and_all_pass_parts():
    out = minimum_phase_allpass([[2.0, -4.0]], [[4.0, -1.0]])  # H = (2 - 4 z^-1)/(4 - z^-1): cero en 2
    w = np.linspace(0.0, 3.0, 7)
    H = signal.freqz([2.0, -4.0], [4.0, -1.0], worN=w)[1]
    factors = [signal.freqz(list(map(np.real, p.b)), list(map(np.real, p.a)), worN=w)[1]
               for p in (out.min_phase, out.all_pass)]
    assert factors[0] * factors[1] == pytest.approx(H) and np.abs(factors[1]) == pytest.approx(np.ones(7))


def test_symbolic_degree_roc_and_harmonics():
    sp = pytest.importorskip("sympy")
    from academic_core.domain.signals.symbolic_sequences import roc_radius
    from academic_core.domain.signals.symbolic_systems import is_harmonic_of

    z = sp.Symbol("z")
    assert roc_radius(sp.StrictLessThan(3 / sp.Abs(z), 1), z) == 3
    two = sp.And(sp.StrictLessThan(3 / sp.Abs(z), 1), sp.StrictLessThan(5 / sp.Abs(z), 1))
    assert roc_radius(two, z) == 5
    t = sp.Symbol("t", real=True)
    assert is_harmonic_of(sp.cos(t), sp.cos(3 * t), t) and is_harmonic_of(sp.cos(t), sp.sin(2 * t), t)
    assert not is_harmonic_of(sp.cos(t), sp.cos(t), t) and not is_harmonic_of(sp.cos(2 * t), sp.cos(3 * t), t)


def test_the_kaiser_scalloping_is_read_from_the_window():
    from academic_core.domain.signals.calculators_suite import calc_c7_windowed_peak_amplitude
    L = 64
    w = signal.windows.kaiser(L, 5.0)
    drop = abs(np.sum(w * np.exp(-1j * np.pi * np.arange(L) / L))) / w.sum()
    got = calc_c7_windowed_peak_amplitude(1.0, L, W.WindowKind.KAISER).values["scalloping_loss_db"]
    assert got == pytest.approx(-20 * math.log10(drop), abs=1e-9) and abs(got - 1.5) > 0.05
