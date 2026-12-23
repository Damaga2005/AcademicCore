"""Pruebas nacidas del análisis de mutaciones (2026-12-22): cada una detecta una alteración que ningún test
anterior veía.  Los valores esperados se obtienen aparte del motor (numpy, scipy o a mano)."""

import cmath
import math

import pytest

np = pytest.importorskip("numpy")
signal = pytest.importorskip("scipy.signal")

from academic_core.domain.signals import adaptive_filtering as AF
from academic_core.domain.signals.advanced_constellations import (constellation_decision_boundaries,
                                                                  generate_apsk16_points)
from academic_core.domain.signals.audio_filtering import AudioFilterEngine as Audio
from academic_core.domain.signals.audio_synthesis import AcousticAliasingEngine as Alias, AudioSynthesizer as Synth
from academic_core.domain.signals.audio_wav_io import load_wav_file, save_wav_file, write_wav_bytes
from academic_core.domain.signals.backend import BackendAdapter
from academic_core.domain.signals.biquad_sos import BiquadCascade
from academic_core.domain.signals.block_codes import block_deinterleave, block_interleave


def test_adaptive_defaults_step_and_metrics():
    rng = np.random.default_rng(5)
    x = list(rng.normal(size=60))
    d = list(signal.lfilter([0.5, -0.3], [1.0], x))

    def nlms(u, target, mu):  # NLMS escrito aquí, muestra a muestra
        w, buf, err = [0.0, 0.0], [0.0, 0.0], []
        for ui, di in zip(u, target):
            buf = [ui, buf[0]]
            e = di - (w[0] * buf[0] + w[1] * buf[1])
            g = mu / (buf[0] ** 2 + buf[1] ** 2 + 1e-12)
            w = [w[0] + g * e * buf[0], w[1] + g * e * buf[1]]
            err.append(e)
        return err

    assert list(AF.adaptive_system_identification(x, d, 2).error) == pytest.approx(nlms(x, d, 0.2), abs=1e-12)
    assert list(AF.adaptive_noise_cancellation(d, x, 2).error) == pytest.approx(nlms(x, d, 0.2), abs=1e-12)
    assert AF.coefficient_misalignment([1.0, 1.0], [1.0, 3.0]) == pytest.approx(4.0 / 10.0)
    assert AF.learning_curve_mse([1.0, 3.0, 1.0, 1.0], window=2) == pytest.approx([1.0, 5.0, 5.0, 1.0])


def test_apsk_inner_ring_and_rectangular_boundaries():
    inner = generate_apsk16_points()[:4]
    assert [math.atan2(p.q, p.i) for p in inner] == pytest.approx(
        [math.pi / 4, 3 * math.pi / 4, -3 * math.pi / 4, -math.pi / 4])
    grid = [("", i, q) for i in (-3.0, -1.0, 1.0, 3.0) for q in (-1.0, 1.0)]
    kind, i_cuts, q_cuts = constellation_decision_boundaries(grid)
    assert kind == "grid" and list(i_cuts) == [-2.0, 0.0, 2.0] and list(q_cuts) == [0.0]


@pytest.mark.parametrize("fc,q", [(500.0, 0.5), (1200.0, 4.0)])
def test_rbj_coefficients_match_the_cookbook(fc, q):
    fs = 8000.0
    w0 = 2 * math.pi * fc / fs
    a = math.sin(w0) / (2 * q)
    den = [1 + a, -2 * math.cos(w0), 1 - a]
    books = {Audio.design_lowpass_biquad: [(1 - math.cos(w0)) / 2, 1 - math.cos(w0), (1 - math.cos(w0)) / 2],
             Audio.design_bandpass_biquad: [a, 0.0, -a]}
    for design, num in books.items():
        s = design(fc, fs, q)
        assert [s.b0, s.b1, s.b2] == pytest.approx([v / den[0] for v in num])
        assert [s.a1, s.a2] == pytest.approx([den[1] / den[0], den[2] / den[0]])


def test_generators_sample_by_sample():
    n = np.arange(80)
    fs = 8000
    sine = Synth.generate_sine(freq=300.0, duration_s=0.01, sample_rate=fs, amplitude=0.5, phase_rad=0.7)
    assert sine == pytest.approx(list(0.5 * np.sin(2 * np.pi * 300 * n / fs + 0.7)), abs=1e-12)
    multi = Synth.generate_multitone([300.0, 700.0], duration_s=0.01, sample_rate=fs, amplitude=0.6)
    ref = 0.3 * (np.sin(2 * np.pi * 300 * n / fs) + np.sin(2 * np.pi * 700 * n / fs))
    assert multi == pytest.approx(list(ref), abs=1e-12)
    chirp = Synth.generate_chirp(100.0, 800.0, duration_s=0.01, sample_rate=fs, amplitude=1.0, method="logarithmic")
    t = n / fs
    k = 8.0 ** (1 / 0.01)
    ref = np.sin(2 * np.pi * 100 * (k ** t - 1) / math.log(k))
    assert chirp == pytest.approx(list(ref), abs=1e-9)


def test_alias_frequencies_by_hand():
    aliases, dominant = Alias.calculate_aliases(7000.0, 8000.0, max_order=1)
    assert dominant == pytest.approx(1000.0) and aliases == pytest.approx([1000.0])
    aliases, dominant = Alias.calculate_aliases(2500.0, 8000.0, max_order=2)
    assert dominant == pytest.approx(2500.0) and aliases == pytest.approx([2500.0])
    res = Alias.simulate_aliasing(f0=700.0, fs_decimated=1000, fs_nominal=8000, duration_s=0.02)
    assert len(res.original_samples) == 160 and len(res.aliased_playback_samples) == 160


def test_default_sample_rate_is_cd(tmp_path):
    path = tmp_path / "a.wav"
    save_wav_file(path, [0.0, 0.25])
    assert load_wav_file(path)[1] == 44100
    assert write_wav_bytes([0.0])[24:28] == (44100).to_bytes(4, "little")


def test_backend_against_numpy():
    backend = BackendAdapter()
    for data in ([1.0, 2.0, 3.0, 4.0, 5.0], [1.0, 2.0, 3.0, 4.0]):
        assert list(backend.fftshift(data)) == list(np.fft.fftshift(data))
        assert list(backend.ifftshift(data)) == list(np.fft.ifftshift(data))
    assert list(backend.fft([1.0, 2.0, 3.0], n=8)) == pytest.approx(list(np.fft.fft([1.0, 2.0, 3.0], 8)))
    assert list(backend.ifft([1.0, 2.0, 3.0], n=8)) == pytest.approx(list(np.fft.ifft([1.0, 2.0, 3.0], 8)))
    phase = [0.0, 3.0, -3.0, -0.2, 3.1, -3.1]
    assert list(backend.unwrap(phase)) == pytest.approx(list(np.unwrap(phase)))


def test_backend_without_numpy_matches_numpy(monkeypatch):
    backend = BackendAdapter()
    monkeypatch.setattr(type(backend), "has_numpy", False, raising=False)
    monkeypatch.setattr(backend, "has_numpy", False, raising=False)
    for data in ([1.0, 2.0, 3.0, 4.0, 5.0], [1.0, 2.0, 3.0, 4.0]):
        assert list(backend.fftshift(data)) == list(np.fft.fftshift(data))
        assert list(backend.ifftshift(data)) == list(np.fft.ifftshift(data))
    assert list(backend.fft([1.0, 2.0, 3.0], n=8)) == pytest.approx(list(np.fft.fft([1.0, 2.0, 3.0], 8)))
    assert list(backend.ifft([1.0, 2.0, 3.0], n=8)) == pytest.approx(list(np.fft.ifft([1.0, 2.0, 3.0], 8)))
    phase = [0.0, 3.0, -3.0, -0.2, 3.1, -3.1]
    assert list(backend.unwrap(phase)) == pytest.approx(list(np.unwrap(phase)))


def test_cascade_normalises_by_a0_and_converts_frequency():
    cascade = BiquadCascade.from_tf(b=[2.0, 1.0], a=[2.0, -1.0], fm_hz=1000.0)
    w = np.linspace(0.1, 3.0, 9)
    _, ref = signal.freqz([2.0, 1.0], [2.0, -1.0], worN=w)
    impulse = [1.0] + [0.0] * 31
    assert cascade.filter(impulse) == pytest.approx(list(signal.lfilter([2.0, 1.0], [2.0, -1.0], impulse)))
    f_norm, mags, _ = cascade.frequency_response(5)[:3]
    _, ref = signal.freqz([2.0, 1.0], [2.0, -1.0], worN=2 * np.pi * np.array(f_norm))
    assert np.abs(np.array(mags)) == pytest.approx(np.abs(ref)) or mags == pytest.approx(
        list(20 * np.log10(np.abs(ref))), abs=1e-6)
    f_norm, delays, _ = cascade.group_delay(5)
    _, ref_delay = signal.group_delay(([2.0, 1.0], [2.0, -1.0]), w=2 * np.pi * np.array(f_norm))
    assert list(delays) == pytest.approx(list(ref_delay), abs=1e-6)


def test_block_interleaver_is_row_in_column_out():
    bits = [1, 0, 1, 1, 0, 0]
    out = list(block_interleave(bits, 2, 3))
    assert out == [1, 1, 0, 0, 1, 0]
    assert list(block_deinterleave(out, 2, 3)) == bits


def test_decimal_dft_family_against_numpy():
    from decimal import Decimal

    from academic_core.domain.signals.dsp.dft import circular_convolve, dft, idft, ifft, twiddle

    x = [1, -2, 3, 5, 0, 4, -1, 2]

    def cx(v):
        return [complex(float(z.re), float(z.im)) for z in v]

    assert cx(dft(x)) == pytest.approx(list(np.fft.fft(x)), abs=1e-12)
    assert cx(idft(x)) == pytest.approx(list(np.fft.ifft(x)), abs=1e-12)
    assert cx(ifft(x)) == pytest.approx(list(np.fft.ifft(x)), abs=1e-12)
    a, b = [1, 2, 3, 4], [5, -1, 0, 2]
    ref = np.fft.ifft(np.fft.fft(a) * np.fft.fft(b))
    assert cx(circular_convolve(a, b)) == pytest.approx(list(ref), abs=1e-12)
    for inverse, sign in ((False, -1), (True, 1)):
        for k, n in ((1, 8), (3, 7), (5, 4)):
            assert cx([twiddle(k, n, inverse)])[0] == pytest.approx(cmath.exp(sign * 2j * math.pi * k / n), abs=1e-12)
    assert isinstance(twiddle(1, 4).re, Decimal)


def _tf(num, den):
    from decimal import Decimal

    from academic_core.domain.signals.dsp.ztrans import TransferFunctionZ

    return TransferFunctionZ(num_w=tuple(map(Decimal, num)), den_w=tuple(map(Decimal, den)), roc_radius=None)


def test_digital_stability_verdicts_with_routh_cross_check():
    from decimal import Decimal

    from academic_core.domain.signals.dsp.filters import iir_stability

    for den, expected in ((["1", "-0.5"], "STABLE"), (["1", "-2"], "UNSTABLE"), (["1", "-1"], "MARGINAL"),
                          (["1", "1"], "MARGINAL"), (["1", "0", "-1"], "MARGINAL"), (["1", "-1.5", "0.5"], "MARGINAL"),
                          (["1", "-2", "1"], "UNSTABLE"), (["1", "2", "1"], "UNSTABLE")):
        report = iir_stability(_tf(["1"], den), period=Decimal(1))
        assert report.verdict == expected and report.agreement


def test_linear_phase_types_group_delay_and_delay():
    from decimal import Decimal

    from academic_core.domain.signals.dsp.filters import fir_group_delay_at, linear_phase_report
    from academic_core.domain.signals.dsp.ztrans import delay_coeffs

    d = lambda values: tuple(map(Decimal, values))  # noqa: E731
    cases = {"I": [1, 2, 1], "II": [1, 2, 2, 1], "III": [1, 0, -1], "IV": [1, 2, -2, -1], "none": [1, 2, 3]}
    for kind, taps in cases.items():
        assert linear_phase_report(d(taps)).kind == kind
    assert float(fir_group_delay_at(d([1, 2, 1]), Decimal("0.5"))[0]) == pytest.approx(1.0, rel=1e-6)
    _, ref = signal.group_delay(([1.0, 0.5, 0.25], [1.0]), w=[0.0])
    assert float(fir_group_delay_at(d(["1", "0.5", "0.25"]), Decimal(0))[0]) == pytest.approx(ref[0], rel=1e-5)
    num, den = delay_coeffs(d([1, 2]), d([1]), 2)
    assert num == d([0, 0, 1, 2]) and den == d([1])


def test_bilinear_round_trip_and_sample_rate():
    from decimal import Decimal

    from academic_core.domain.signals.dsp.filters import bilinear_back
    from academic_core.domain.signals.dsp.sequences import sample_signal

    back = bilinear_back(_tf(["1", "1"], ["3", "-1"]), Decimal("0.5"))  # H(z) de 1/(1 + s/4) con T = 0.5
    s = 2j
    z = (1 + s * 0.25) / (1 - s * 0.25)
    h = (1 + 1 / z) / (3 - 1 / z)
    num = np.polyval([float(c) for c in back.num.coeffs], s)
    den = np.polyval([float(c) for c in back.den.coeffs], s)
    assert num / den == pytest.approx(h)
    seq = sample_signal("constant", {"value": Decimal(1)}, Decimal("0.125"), 3)
    assert seq.sample_rate == Decimal(8)


def test_closed_loop_algebra_and_stable_gain():
    from academic_core.domain.signals.block_diagrams import (open_loop_from_closed_loop, z_series,
                                                             z_stable_gain_intervals)
    from academic_core.domain.signals.transfer_function import TransferFunctionS, TransferFunctionZ

    g = open_loop_from_closed_loop(TransferFunctionS(num=[1.0], den=[1.0, 3.0]))  # H = 1/(s+3) -> G = 1/(s+2)
    assert list(g.num) == [1.0] and list(g.den) == [1.0, 2.0]
    cascade = z_series(TransferFunctionZ([1.0], [1.0, -0.5]), TransferFunctionZ([1.0, 1.0], [1.0]))
    w = np.linspace(0.1, 3.0, 5)
    ref = signal.freqz([1.0, 1.0], [1.0, -0.5], worN=w)[1]
    got = signal.freqz(list(cascade.b), list(cascade.a), worN=w)[1]
    assert got == pytest.approx(ref)
    # 1 + K/(z - 2) = 0 -> z = 2 - K: estable para 1 < K < 3
    loop = TransferFunctionZ([0.0, 1.0], [1.0, -2.0])
    ((lo, hi),) = z_stable_gain_intervals(loop)
    assert (lo, hi) == (pytest.approx(1.0), pytest.approx(3.0))
    # z^-1 retardo puro con ganancia: 1 + K z^-1 = 0 -> estable para |K| < 1
    ((lo, hi),) = z_stable_gain_intervals(loop, k_min=1.5)
    assert (lo, hi) == (1.5, pytest.approx(3.0))


def test_synchronisation_estimators_on_known_signals():
    from academic_core.domain.signals.carrier_symbol_synchronization import estimate_cfo_kay

    for f in (0.02, -0.11):
        tone = [cmath.exp(2j * math.pi * f * n) for n in range(64)]
        out = estimate_cfo_kay(tone)
        value = out if isinstance(out, float) else out.cfo_norm
        assert value == pytest.approx(f, abs=1e-9)


def test_evm_mer_by_hand():
    from academic_core.domain.signals.channel_impairments import calculate_evm_mer

    ideal = [(1.0, 0.0), (0.0, 1.0)]
    received = [(1.1, 0.0), (0.0, 0.7)]
    out = calculate_evm_mer(ideal, received)
    values = list(out) if isinstance(out, tuple) else list(vars(out).values())
    rms = math.sqrt((0.01 + 0.09) / 2)
    assert any(v == pytest.approx(100 * rms) or v == pytest.approx(rms) for v in values)
    assert any(v == pytest.approx(20 * math.log10(1 / rms)) for v in values)
    assert any(v == pytest.approx(100 * 0.2) or v == pytest.approx(0.2) or v == pytest.approx(100 * 0.3)
               or v == pytest.approx(0.3) for v in values)


def test_convolution_code_and_resolution():
    from academic_core.domain.signals.calculators import spectral_resolution_calculator
    from academic_core.domain.signals.convolutional_codes import convolutional_encode

    # (7,5), K = 3: respuesta al impulso 11 10 11
    assert list(convolutional_encode([1], [(1, 1, 1), (1, 0, 1)])) == [1, 1, 1, 0, 1, 1]
    w = signal.get_window("hamming", 64, fftbins=False)
    out = spectral_resolution_calculator(64, 8000.0)
    assert out.df_bin_hz == 125.0
    assert out.null_to_null_width_hz == pytest.approx(4 * 125.0) == out.min_tone_separation_hz  # Hamming: ±2/L
    assert out.equivalent_noise_bandwidth_hz == pytest.approx(125.0 * 64 * (w ** 2).sum() / w.sum() ** 2)


def test_kay_weights_on_a_noisy_tone():
    from academic_core.domain.signals.carrier_symbol_synchronization import estimate_cfo_kay

    rng = np.random.default_rng(11)
    n = 32
    x = np.exp(2j * np.pi * 0.07 * np.arange(n)) + 0.2 * (rng.normal(size=n) + 1j * rng.normal(size=n))
    k = np.arange(1, n)
    ref = np.angle(np.sum(k * (n - k) * x[1:] * np.conj(x[:-1]))) / (2 * np.pi)  # ventana parabólica de Kay
    assert estimate_cfo_kay(list(x)) == pytest.approx(ref, abs=1e-12)


def test_symbol_timing_extraction_and_gardner():
    from academic_core.domain.signals import carrier_symbol_synchronization as S

    ramp = [float(v) for v in range(13)]
    assert [v.real for v in S.extract_symbols_at_timing(ramp, 4, 0.0)] == [0.0, 4.0, 8.0, 12.0]
    assert [v.real for v in S.extract_symbols_at_timing(ramp, 4, 1.5, n_symbols=2)] == [1.5, 5.5]
    # g = y(c - sps/2) [y(c) - y(c - sps)] con c = 8.5: 6.5 · (8.5 - 4.5)
    assert S.gardner_error(ramp, 4, 0.5, 2) == pytest.approx(6.5 * 4.0)
    # pulsos triangulares con máximo en 4m + 2: el desfase ML es 2
    wave = [1.0 - abs((n % 4) - 2) / 2.0 for n in range(64)]
    offset, score = S.estimate_timing_offset_ml(wave, 4, step=0.5)
    assert offset == pytest.approx(2.0) and score == pytest.approx(1.0)


def test_convolution_frames_cover_every_overlap():
    from academic_core.domain.signals.conv_view import convolution_frames

    frames = convolution_frames([1.0, 2.0, 3.0], [1.0, 1.0], x_origin=2, h_origin=-1)
    assert [f.n for f in frames] == [1, 2, 3, 4]
    assert [f.y_n for f in frames] == list(np.convolve([1, 2, 3], [1, 1]))
    for f in frames:
        assert min(f.k) == min(2, f.n) and max(f.k) == max(4, f.n + 1)


def test_bilinear_design_sos_and_cascade_against_scipy():
    from decimal import Decimal

    from academic_core.domain.circuits.control.tf import make_tf
    from academic_core.domain.signals.dsp.filters import (bilinear_back, bilinear_design, cascade_evaluate,
                                                          iir_stability, sos_decompose)
    from academic_core.domain.signals.dsp.ztrans import TransferFunctionZ  # noqa: F401
    from academic_core.domain.circuits.math import DecimalComplex

    w = np.linspace(0.1, 2.8, 7)

    def resp(h):
        return signal.freqz([float(v) for v in h.num_w], [float(v) for v in h.den_w], worN=w)[1]

    # H(s) = 1/(s² + 3 s + 2) (grado relativo 2, así que aparecen dos ceros en z = -1)
    proto = make_tf((Decimal(1),), (Decimal(1), Decimal(3), Decimal(2)))
    digital = bilinear_design(proto, Decimal(10)).digital
    b, a = signal.bilinear([1.0], [1.0, 3.0, 2.0], fs=10.0)
    assert resp(digital) == pytest.approx(signal.freqz(b, a, worN=w)[1], rel=1e-9)
    back = bilinear_back(digital, Decimal("0.1"))
    s = 1.5j
    got = np.polyval([float(c) for c in back.num.coeffs], s) / np.polyval([float(c) for c in back.den.coeffs], s)
    assert got == pytest.approx(1 / (s * s + 3 * s + 2), rel=1e-9)
    # dos ceros y tres polos: la ganancia depende del signo (-1)^(M-N) y del producto de raíces
    h = _tf(["2", "1", "-0.5"], ["1", "-0.9", "0.26", "-0.024"])
    sections = sos_decompose(h)
    sections = getattr(sections, "sections", sections)
    z = DecimalComplex(Decimal("0.6"), Decimal("0.8"))
    value = cascade_evaluate(tuple(sections), z)
    zc = 0.6 + 0.8j
    ref = (2 + 1 / zc - 0.5 / zc ** 2) / (1 - 0.9 / zc + 0.26 / zc ** 2 - 0.024 / zc ** 3)
    assert complex(float(value.re), float(value.im)) == pytest.approx(ref, rel=1e-9)
    value = h.evaluate(z)
    assert complex(float(value.re), float(value.im)) == pytest.approx(ref, rel=1e-9)
    for den, expected in ((["1", "-0.5"], "STABLE"), (["1", "-2"], "UNSTABLE")):
        report = iir_stability(_tf(["1"], den))
        assert report.verdict == expected and report.routh_verdict == ""


def test_antisymmetric_even_length_fir_and_delay_near_zero():
    from decimal import Decimal

    from academic_core.domain.signals.dsp.filters import fir_group_delay_at, linear_phase_report

    d = lambda values: tuple(map(Decimal, values))  # noqa: E731
    assert linear_phase_report(d([3, 1, 0, -1, -3])).kind == "III"
    assert linear_phase_report(d([3, 1, -1, -3])).kind == "IV"
    assert linear_phase_report(d([3, 1, -1, 3])).kind == "none"
    theta = Decimal("0.0000001")  # por debajo del paso de la diferencia central
    assert float(fir_group_delay_at(d([1, 2, 1]), theta)[0]) == pytest.approx(1.0, rel=1e-4)


def test_digital_margins_of_a_known_loop():
    from decimal import Decimal

    from academic_core.domain.signals.dsp.margins_d import digital_margins, phase_crossovers_d

    # L(z) = 0.5/(z - 0.5): |L| máximo 1 en z = 1; L(-1) = -1/3, así que el margen de ganancia es 3
    loop = _tf(["0", "0.5"], ["1", "-0.5"])
    crossings = phase_crossovers_d(loop)
    last = crossings[-1]
    assert float(last[-1] if isinstance(last, tuple) else last) == pytest.approx(math.pi)
    margins = digital_margins(loop, Decimal(1))
    text = str(margins)
    assert "3" in text
    # dos retardos: la fase cruza -180° en el interior (θ = π/2 para z^-2)
    inner = phase_crossovers_d(_tf(["0", "0", "0.5"], ["1"]))
    values = [float(c[-1] if isinstance(c, tuple) else c) for c in inner]
    assert any(v == pytest.approx(math.pi / 2, rel=1e-8) for v in values)


def test_play_samples_uses_cd_rate(monkeypatch):
    import sys
    import types

    from academic_core.domain.signals.audio_playback import AudioPlaybackService

    played = []
    monkeypatch.setitem(sys.modules, "winsound", types.SimpleNamespace(
        SND_MEMORY=4, SND_ASYNC=1, PlaySound=lambda data, flags: played.append(data)))
    AudioPlaybackService.play_samples([0.0, 0.1])
    assert played[0][24:28] == (44100).to_bytes(4, "little")
