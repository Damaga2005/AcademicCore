"""Contraste con oráculos independientes: generadores, conversiones, DSP decimal, álgebra, espectro,
cuantificación, parámetros S, detección, estimación, códigos, JPEG y registro."""

import cmath
import json
import math
from decimal import Decimal
from fractions import Fraction

import pytest

np = pytest.importorskip("numpy")
signal = pytest.importorskip("scipy.signal")
linalg = pytest.importorskip("scipy.linalg")

from academic_core.domain.signals import library as L
from academic_core.domain.signals.backend import BackendAdapter
from academic_core.domain.signals.conv import db_to_power, power_to_db
from academic_core.domain.signals.dsp.dft import dtft_at
from academic_core.domain.signals.dsp.margins_d import gain_crossovers_d, phase_crossovers_d
from academic_core.domain.signals.dsp.sequences import to_sample_value
from academic_core.domain.signals.dsp.ztrans import TransferFunctionZ as Hz, feedback_z, series_z
from academic_core.domain.signals.errors import SignalsError, SignalsStatus, require_member
from academic_core.domain.signals.experiment_record import (engine_provenance_lines, export_description,
                                                            export_provenance_lines, record_result,
                                                            resolve_engine_name)
from academic_core.domain.signals.fourier_synth import FourierSeriesSynthesizer as Synth, HarmonicComponent
from academic_core.domain.signals.jpeg_baseline import (amplitude_bits, huffman_codes, magnitude_category,
                                                        quantize_block)
from academic_core.domain.signals.lti import analyze_system_properties_from_tf
from academic_core.domain.signals.mimo_communications import complex_matrix_inverse, hermitian, precoder_mrt
from academic_core.domain.signals.model import Axis, Signal, SignalKind
from academic_core.domain.signals.parameter_estimation import matrix_inverse, solve_linear_system
from academic_core.domain.signals.polar_codes import polar_encode, polar_frozen_set, polar_sc_decode
from academic_core.domain.signals.polyphase_multirate import polyphase_decomposition, polyphase_reconstruction
from academic_core.domain.signals.quantize import uniform_quantizer_staircase
from academic_core.domain.signals.s_parameters import SMatrix
from academic_core.domain.signals.sensor_array_processing import direction_vector
from academic_core.domain.signals.signal_detection import cholesky_decomposition
from academic_core.domain.signals.signal_expressions import compile_signal_expression
from academic_core.domain.signals.spectral_model import (SinusoidComponent, dirichlet_kernel,
                                                         evaluate_windowed_sinusoids_dft,
                                                         evaluate_windowed_sinusoids_dtft)
from academic_core.domain.signals.spectral_read import infer_echo_parameters
from academic_core.domain.signals.spectrum import dft_matrix, single_sided_amplitude_dbfs
from academic_core.domain.signals.symbolic_piecewise import PiecewiseSignal
from academic_core.domain.signals.touchstone_io import SParameterSweep
from academic_core.domain.signals.transfer_function import FourierSeriesAnalyzer, TransferFunctionZ
from academic_core.domain.signals.trs_noise_link import StageNoise
from academic_core.domain.signals.wiener_filtering import design_wiener_noncausal

RNG = np.random.default_rng(3)


def test_analog_generators_follow_their_definitions():
    step = L.unit_step_t(t0=0.5, dt=0.25, t_start=0.0, t_end=1.0)
    assert list(step.values) == [0.0, 0.0, 0.5, 1.0, 1.0]
    tri = L.tri_pulse_t(A=2.0, t0=0.0, T=1.0, dt=0.5, t_start=-1.5, t_end=1.5)
    assert list(tri.values) == [0.0, 0.0, 1.0, 2.0, 1.0, 0.0, 0.0]
    sine = L.sine_t(A=2.0, f=5.0, dt=0.01, duration=0.2)
    assert all(v == pytest.approx(2 * math.sin(2 * math.pi * 5 * t), abs=1e-12)
               for t, v in zip(sine.axis.points(), sine.values))
    delta = L.delta_t(t0=0.25, dt=0.05, t_start=0.0, t_end=1.0)
    assert sum(delta.values) * 0.05 == pytest.approx(1.0) and delta.values[5] == pytest.approx(20.0)


def test_delta_outside_the_interval_is_refused():
    with pytest.raises(SignalsError):
        L.delta_t(t0=5.0, t_start=-1.0, t_end=1.0)


def test_digital_generators_follow_their_definitions():
    assert list(L.unit_step_n(n0=1, start=-1, count=4).values) == [0.0, 0.0, 1.0, 1.0]
    assert list(L.tooth_n(4, n0=0, padding_left=1, padding_right=1).values) == [0, 1.0, 0.75, 0.5, 0.25, 0]
    s = L.sine_n(A=3.0, F=0.125, count=8)
    assert list(s.values) == pytest.approx([3 * math.sin(2 * math.pi * 0.125 * n) for n in range(8)], abs=1e-12)


def test_axis_index_and_parity():
    axis = Axis(origin=-1.0, step=0.5, count=5)
    assert axis.index_of(0.0) == 2 and axis.index_of(0.25) is None and axis.index_of(9.0) is None
    odd = Signal(SignalKind.DIGITAL, Axis(-2.0, 1.0, 5), (-2.0, -1.0, 0.0, 1.0, 2.0))
    even = Signal(SignalKind.DIGITAL, Axis(-1.0, 1.0, 3), (1.0, 0.0, 1.0))
    assert odd.is_odd() and not even.is_odd()


def test_backend_and_decibels():
    backend = BackendAdapter()
    for data in ([1, 2, 3, 4], [1, 2, 3, 4, 5]):
        assert list(backend.ifftshift(data)) == list(np.fft.ifftshift(data))
        assert list(backend.as_array(data, dtype=float)) == [float(v) for v in data]
    assert db_to_power(30.0, 0.001) == pytest.approx(1.0)
    assert db_to_power(power_to_db(7.3, 2.0), 2.0) == pytest.approx(7.3)
    require_member(SignalKind.DIGITAL, SignalKind, "kind")
    with pytest.raises(SignalsError):
        require_member("nope", SignalKind, "kind")
    assert SignalsStatus.INVALID.value == "INVALID"


def test_decimal_dtft_matches_numpy():
    x = [1, -2, 3, 5]
    got = dtft_at(x, Decimal("0.7"))
    ref = sum(v * cmath.exp(-0.7j * n) for n, v in enumerate(x))
    assert complex(float(got.re), float(got.im)) == pytest.approx(ref, rel=1e-12)


def test_digital_crossovers_match_the_analytic_loop():
    # L(z) = 2 z^-1/(1 - 0.5 z^-1) = 2/(z - 0.5): |L| = 1 en cos θ = (0.25 + 1 - 4) / 1 < -1 -> sin cruce
    none = Hz(num_w=(Decimal(0), Decimal(2)), den_w=(Decimal(1), Decimal("-0.5")), roc_radius=None)
    assert gain_crossovers_d(none) == ()
    loop = Hz(num_w=(Decimal(0), Decimal(1)), den_w=(Decimal(1), Decimal("-0.5")), roc_radius=None)
    # |1/(e^jθ - 0.5)| = 1  <=>  cos θ = 0.25
    (crossing,) = gain_crossovers_d(loop)
    theta = float(crossing[-1] if isinstance(crossing, tuple) else crossing)
    assert theta == pytest.approx(math.acos(0.25), rel=1e-9)
    phase = phase_crossovers_d(loop)
    last = phase[-1][-1] if isinstance(phase[-1], tuple) else phase[-1]
    assert float(last) == pytest.approx(math.pi, rel=1e-9)  # L(-1) = -2/3 es real negativo


def test_series_and_feedback_match_scipy_polynomials():
    a = Hz(num_w=(Decimal(1), Decimal("0.5")), den_w=(Decimal(1), Decimal("-0.3")), roc_radius=None)
    b = Hz(num_w=(Decimal(2),), den_w=(Decimal(1), Decimal("0.4")), roc_radius=None)
    w = np.linspace(0.1, 3.0, 7)

    def resp(h):
        return signal.freqz([float(v) for v in h.num_w], [float(v) for v in h.den_w], worN=w)[1]

    assert np.allclose(resp(series_z(a, b)), resp(a) * resp(b))
    assert np.allclose(resp(feedback_z(a)), resp(a) / (1 + resp(a)))


def test_sample_values_are_exact_or_refused():
    assert to_sample_value(3) == Decimal(3) and to_sample_value(Fraction(1, 8)) == Decimal("0.125")
    for bad in (True, float("nan"), Decimal("Infinity"), "x"):
        with pytest.raises(Exception):
            to_sample_value(bad)


def test_provenance_and_records():
    record = record_result(power_to_db, power_to_db(10.0), power=10.0)
    assert resolve_engine_name("conv.power_to_db") is power_to_db
    lines = export_provenance_lines("a,b\n1,2\n", record)
    import hashlib

    assert any(hashlib.sha256(b"a,b\n1,2\n").hexdigest() in line for line in lines)
    assert lines[: len(engine_provenance_lines())] == engine_provenance_lines()
    body = export_description(record).split("\n")[1]
    assert json.loads(body[body.index("{"):])["function"].endswith("conv:power_to_db")
    with pytest.raises(SignalsError):
        resolve_engine_name("os.system")


def test_fourier_grid_and_parseval():
    period, grid = Synth.period_grid(50.0, n_periods=2.0, num_points=4)
    assert period == 0.02 and grid == pytest.approx([0.0, 0.01, 0.02, 0.03, 0.04])
    h = HarmonicComponent(k=1, freq_hz=1.0, a_k=3.0, b_k=4.0, magnitude=5.0, phase_rad=0.0, power=12.5)
    assert Synth.partial_power(2.0, [h]) == pytest.approx(16.5)  # a0^2 + (a^2+b^2)/2
    analyzer = FourierSeriesAnalyzer(2 * math.pi)
    report = analyzer.analyze_function(lambda t: 1 + 2 * math.cos(t) - math.sin(3 * t), max_harmonic_K=5)
    t = [0.0, 0.4, 2.0]
    assert analyzer.synthesize(report, t) == pytest.approx([1 + 2 * math.cos(x) - math.sin(3 * x) for x in t], abs=1e-8)


def test_jpeg_primitives_follow_t81():
    assert [magnitude_category(v) for v in (0, 1, -1, 2, 3, -4, 255, -1024)] == [0, 1, 1, 2, 2, 3, 8, 11]
    # T.81 F.1.2.1.1: negativos en complemento a uno de la categoría
    assert [amplitude_bits(v, magnitude_category(v)) for v in (-3, -2, 2, 3, 0)] == ["00", "01", "10", "11", ""]
    # Tabla K.3 (DC luminancia): categoría 0 -> 00, 1 -> 010, ..., 11 -> 111111110
    codes = huffman_codes([0, 1, 5, 1, 1, 1, 1, 1, 1, 0, 0, 0, 0, 0, 0, 0], list(range(12)))
    assert codes[0] == (0b00, 2) and codes[1] == (0b010, 3) and codes[11] == (0b111111110, 9)
    block = [[float(i * 8 + j) - 20.0 for j in range(8)] for i in range(8)]
    table = [[2] * 8 for _ in range(8)]
    out = quantize_block(block, table)
    assert out[0][1] == -10 and out[0][0] == -10 and out[7][7] == 22


def test_system_properties_from_tf():
    stable = analyze_system_properties_from_tf(TransferFunctionZ([1.0], [1.0, -0.5]))
    unstable = analyze_system_properties_from_tf(TransferFunctionZ([1.0], [1.0, -1.5]))
    assert stable.is_causal and stable.is_stable and not unstable.is_stable


def test_complex_algebra_matches_numpy():
    A = RNG.normal(size=(4, 4)) + 1j * RNG.normal(size=(4, 4))
    assert np.allclose(complex_matrix_inverse(A.tolist()), np.linalg.inv(A))
    assert np.allclose(hermitian(A.tolist()), A.conj().T)
    H = A[:1]
    W = np.array(precoder_mrt(H.tolist(), total_power=2.0))
    assert np.allclose(W, H.conj().T * math.sqrt(2.0) / np.linalg.norm(H))
    R = A.real @ A.real.T + np.eye(4)
    assert np.allclose(matrix_inverse(R.tolist()), np.linalg.inv(R))
    b = RNG.normal(size=4)
    assert np.allclose(solve_linear_system(R.tolist(), b.tolist()), np.linalg.solve(R, b))
    assert np.allclose(cholesky_decomposition(R.tolist()), linalg.cholesky(R, lower=True))


def test_polar_code_against_generator_matrix():
    n, k = 8, 4
    frozen = polar_frozen_set(n, k)
    assert frozen == [0, 1, 2, 4]  # Arikan, N=8, K=4
    F = np.array([[1, 0], [1, 1]])
    G = np.kron(np.kron(F, F), F)
    for word in range(2 ** k):
        bits = [(word >> i) & 1 for i in range(k)]
        u = np.zeros(n, dtype=int)
        u[[i for i in range(n) if i not in frozen]] = bits
        x = list(polar_encode(bits, n, frozen))
        assert x == list(u @ G % 2)
        info, decoded = polar_sc_decode([10.0 if c == 0 else -10.0 for c in x], frozen)
        assert list(info) == bits and list(decoded) == x


def test_polyphase_and_staircase():
    h = list(range(11))
    branches = polyphase_decomposition(h, 3)
    assert branches == [h[0::3], h[1::3], h[2::3]] and polyphase_reconstruction(branches) == h
    delta, steps = uniform_quantizer_staircase(2, v_max=1.0, mid_tread=False)
    assert delta == 0.5 and [s[2] for s in steps] == [-0.75, -0.25, 0.25, 0.75]
    assert [s[1] for s in steps[:-1]] == [-0.5, 0.0, 0.5]


def test_s_parameter_derived_quantities():
    s = SMatrix(0.2 + 0j, 2.0 + 0j, 0.1j, 0.5j)
    assert s.vswr_port1 == pytest.approx(1.5) and s.vswr_port2 == pytest.approx(3.0)
    assert s.return_loss_port2_db == pytest.approx(-20 * math.log10(0.5))
    sweep = SParameterSweep([1e9], [s])
    assert sweep.s11_complex == [0.2 + 0j] and sweep.s21_complex == [2.0 + 0j]
    assert sweep.s21_db == pytest.approx([20 * math.log10(2.0)])
    assert sweep.s12_db == pytest.approx([-20.0]) and sweep.s22_db == pytest.approx([20 * math.log10(0.5)])
    assert sweep.s11_forward_db == pytest.approx([20 * math.log10(0.2)])
    assert abs(sweep.s11_db[0]) == pytest.approx(-20 * math.log10(0.2))


def test_stage_noise():
    stage = StageNoise("lna", gain_db=20.0, noise_figure_db=3.0)
    assert stage.noise_factor == pytest.approx(10 ** 0.3)
    assert stage.equivalent_temp_k == pytest.approx(290.0 * (10 ** 0.3 - 1))


def test_direction_expression_and_knots():
    assert direction_vector(math.pi / 6) == pytest.approx((math.sqrt(3) / 2, 0.5))
    func, variable, _ = compile_signal_expression("2*delta(n) + 1")
    assert variable == "n" and func(0) == pytest.approx(3.0) and func(4) == pytest.approx(1.0)
    import sympy

    t = sympy.Symbol("t")
    pw = PiecewiseSignal(t, sympy.Integer(1), [(0, 2, t), (2, 3, sympy.Integer(1))])
    assert pw.knots() == [0, 2, 3]


def test_windowed_sinusoid_spectra_match_a_direct_sum():
    comps = [SinusoidComponent(2.0, 0.11, 0.4), SinusoidComponent(1.0, 0.3)]
    n = np.arange(16)
    x = 2 * np.cos(2 * np.pi * 0.11 * n + 0.4) + np.cos(2 * np.pi * 0.3 * n)
    for F in (0.0, 0.11, 0.27, 0.5, 1.0):
        assert dirichlet_kernel(F, 16) == pytest.approx(np.exp(-2j * np.pi * F * n).sum(), abs=1e-9)
    grid = [0.0, 0.11, 0.45]
    ref = [np.sum(x * np.exp(-2j * np.pi * F * n)) for F in grid]
    assert evaluate_windowed_sinusoids_dtft(comps, 16, grid) == pytest.approx(ref, abs=1e-9)
    assert evaluate_windowed_sinusoids_dft(comps, 16, 32) == pytest.approx(list(np.fft.fft(x, 32)), abs=1e-9)


def test_echo_reading_recovers_the_generator():
    N, L_true, a = 512, 8, 0.6
    mag = np.abs(np.fft.fft(np.r_[1.0, np.zeros(L_true - 1), a], N))
    peaks = [k for k in range(1, N // 2) if mag[k] > mag[k - 1] and mag[k] >= mag[k + 1]]
    res = infer_echo_parameters(N, peaks[1] - peaks[0], float(mag.max()), float(mag.min()))
    assert res.a_abs == pytest.approx(a, rel=1e-6) and res.L_est == L_true
    assert res.L_interval[0] <= L_true <= res.L_interval[1]


def test_dft_matrix_and_dbfs():
    x = RNG.normal(size=8)
    assert np.allclose(np.array(dft_matrix(8)) @ x, np.fft.fft(x))
    fs, n = 8000.0, 1024
    tone = [0.5 * math.sin(2 * math.pi * 64 * fs / n * k / fs) for k in range(n)]
    out = single_sided_amplitude_dbfs(tone, fs)
    freqs, levels = out.freqs_hz, out.mags_db
    top = int(np.argmax(levels))
    assert freqs[top] == pytest.approx(64 * fs / n) and levels[top] == pytest.approx(20 * math.log10(0.5), abs=0.01)


def test_noncausal_wiener_recovers_a_two_sided_filter():
    x = RNG.normal(size=4000)
    w_true = [-0.5, 1.0, 0.25]  # pesos de x[n-1], x[n], x[n+1]
    d = 0.25 * np.roll(x, -1) + x - 0.5 * np.roll(x, 1)
    res = design_wiener_noncausal(list(x), list(d), 1)
    assert list(res.coeffs) == pytest.approx(w_true, abs=5e-3) and res.mmse_empirical < 1e-3


def test_audio_playback_reports_whether_it_could_play(monkeypatch):
    import io
    import sys
    import types
    import wave

    from academic_core.domain.signals.audio_playback import AudioPlaybackService

    played = []
    fake = types.SimpleNamespace(SND_MEMORY=4, SND_ASYNC=1, SND_PURGE=64,
                                 PlaySound=lambda data, flags: played.append((data, flags)))
    monkeypatch.setitem(sys.modules, "winsound", fake)
    assert AudioPlaybackService.play_samples([0.0, 0.5, -0.5], sample_rate=8000, normalize=False) is True
    data, flags = played[0]
    with wave.open(io.BytesIO(data)) as wav:  # lectura con la biblioteca estándar, no con el motor
        assert (wav.getframerate(), wav.getnframes()) == (8000, 3) and flags == 5
    assert AudioPlaybackService.play_wav_bytes(b"") is False
    monkeypatch.setitem(sys.modules, "winsound", None)  # plataforma sin winsound
    assert AudioPlaybackService.play_wav_bytes(data) is False
