"""Casos límite elegidos porque una alteración del motor pasaba sin ser detectada (mutaciones, 2026-12-22)."""

import cmath
import math
from decimal import Decimal

import pytest

np = pytest.importorskip("numpy")
signal = pytest.importorskip("scipy.signal")

D = Decimal


def test_boundaries_need_a_complete_grid():
    from academic_core.domain.signals.advanced_constellations import constellation_decision_boundaries as b

    missing = [("", -1.0, -1.0), ("", -1.0, 1.0), ("", 1.0, -1.0)]  # 2 x 2 con un punto menos
    assert b(missing)[0] != "grid"
    skewed = [("", -1.0, -1.0), ("", -1.0, 1.0), ("", 1.0, -1.0), ("", 1.0, -1.0)]  # cuatro puntos, uno repetido
    assert b(skewed)[0] != "grid"


def test_aliasing_playback_length():
    from academic_core.domain.signals.audio_synthesis import AcousticAliasingEngine as A

    res = A.simulate_aliasing(f0=300.0, fs_decimated=1000, fs_nominal=8000, duration_s=0.5)
    assert len(res.original_samples) == 4000 == len(res.aliased_playback_samples)
    step = 8  # el retenedor mantiene cada muestra tomada a 1 kHz durante 8 muestras a 8 kHz
    held = res.aliased_playback_samples
    assert all(held[i] == held[i - i % step] for i in range(200))
    assert held[8] == pytest.approx(0.8 * math.sin(2 * math.pi * 300 * 0.001), abs=1e-9)


def test_cascade_topologies_give_the_same_output():
    from academic_core.domain.signals.biquad_sos import BiquadCascade

    c = BiquadCascade.from_tf(b=[1.0, 0.5, 0.2], a=[1.0, -1.1, 0.5], fm_hz=1000.0)
    x = [1.0, 0.0, -2.0, 3.0, 0.5, 0.0]
    ref = list(signal.lfilter([1.0, 0.5, 0.2], [1.0, -1.1, 0.5], x))
    for top in ("TDF2", "DF1", "DF2", "df2"):
        assert c.filter(x, topology=top) == pytest.approx(ref), top


def test_leading_zeros_and_gain_interval_at_infinity():
    from academic_core.domain.signals.block_diagrams import open_loop_from_closed_loop, z_stable_gain_intervals
    from academic_core.domain.signals.transfer_function import TransferFunctionS, TransferFunctionZ

    g = open_loop_from_closed_loop(TransferFunctionS(num=[0.0, 2.0], den=[1.0, 5.0]))
    assert len(g.num) == 1 and g.num[0] == 2.0 and list(g.den) == [1.0, 3.0]
    # 1 + K z^-1/(1 - 0.5 z^-1) = 0 -> z = 0.5 - K: estable para -0.5 < K < 1.5
    loop = TransferFunctionZ([0.0, 1.0], [1.0, -0.5])
    ((lo, hi),) = z_stable_gain_intervals(loop)
    assert (lo, hi) == (pytest.approx(-0.5), pytest.approx(1.5))
    # K z^0: 1 + K (1 - 0.1 z^-1)/(1 - 0.9 z^-1): estable también para todo K grande
    wide = TransferFunctionZ([1.0, -0.1], [1.0, -0.9])
    intervals = z_stable_gain_intervals(wide)
    assert intervals[-1][1] == math.inf


def test_timing_with_short_records_and_exact_end():
    from academic_core.domain.signals import carrier_symbol_synchronization as S

    wave = [1.0 - abs((n % 4) - 2) / 2.0 for n in range(24)]  # 6 símbolos: se usan todos
    offset, score = S.estimate_timing_offset_ml(wave, 4, step=0.5)
    assert offset == pytest.approx(2.0) and score == pytest.approx(1.0)
    long = [9.0 if n < 4 else 0.0 for n in range(48)]  # el transitorio inicial se descarta
    assert S.estimate_timing_offset_ml(long, 4, step=1.0)[1] == 0.0
    assert [v.real for v in S.extract_symbols_at_timing([0.0, 1.0, 2.0, 3.0, 4.0], 4, 0.5)] == [0.5]


def test_prewarped_design_keeps_the_analog_gain_at_the_match_frequency():
    from academic_core.domain.circuits.control.tf import make_tf
    from academic_core.domain.signals.dsp.filters import bilinear_design

    proto = make_tf((D(1), D(3)), (D(1), D(2), D(5)))  # (s + 3)/(s^2 + 2s + 5)
    wd, wa, fs = 2.0, 3.0, 4.0
    h = bilinear_design(proto, D(4), prewarp={"omega_d": D(2), "omega_a_ref": D(3)}).digital
    z = cmath.exp(1j * wd / fs)
    got = sum(float(c) * z ** -i for i, c in enumerate(h.num_w)) / sum(float(c) * z ** -i for i, c in enumerate(h.den_w))
    s = 1j * wa
    assert got == pytest.approx((s + 3) / (s * s + 2 * s + 5), rel=1e-9)


def test_group_delay_of_an_asymmetric_fir():
    from academic_core.domain.signals.dsp.filters import fir_group_delay_at

    taps = [1.0, 0.6, -0.3, 0.1]
    for theta in (0.4, 1.3, 2.2):
        ref = signal.group_delay((taps, [1.0]), w=[theta])[1][0]
        got = fir_group_delay_at(tuple(D(str(v)) for v in taps), D(str(theta)))[0]
        assert float(got) == pytest.approx(ref, rel=1e-6)


def test_every_phase_crossover_is_found_and_only_those():
    from academic_core.domain.signals.dsp.margins_d import phase_crossovers_d
    from academic_core.domain.signals.dsp.ztrans import TransferFunctionZ as H

    for delays in (3, 5, 6):  # 0.5 z^-n: fase -nθ, cruza -180° en θ = (2k+1)π/n
        loop = H(num_w=(D(0),) * delays + (D("0.5"),), den_w=(D(1),), roc_radius=None)
        found = sorted(float(c[2]) for c in phase_crossovers_d(loop))
        expected = [(2 * k + 1) * math.pi / delays for k in range(delays) if (2 * k + 1) <= delays]
        assert found == pytest.approx(expected, abs=1e-6), delays


def test_truncated_sinc_reports_its_tail_bound():
    from academic_core.domain.signals.dsp.sampling import reconstruct
    from academic_core.domain.signals.dsp.sequences import sample_signal

    seq = sample_signal("constant", {"value": D(2)}, D(1), 40)
    report = reconstruct(seq, D("20.5"), lobes=4)
    excluded = 40 - report.lobes_used
    assert float(report.tail_bound) == pytest.approx(2 * excluded / (math.pi * 4))
    full = reconstruct(seq, D("20.5"), lobes=64)
    assert float(full.tail_bound) == 0.0 and not full.truncated


def test_step_sampler_and_loop_polynomials():
    from academic_core.domain.signals.dsp import ztrans as Z
    from academic_core.domain.signals.dsp.sequences import sample_signal

    seq = sample_signal("step", {"value": D(3)}, D(1), 4)
    assert [float(v) for v in seq.values] == [3.0, 3.0, 3.0, 3.0]
    spike = sample_signal("impulse", {"index": 1}, D(1), 3)
    assert [float(v) for v in spike.values] == [0.0, 1.0, 0.0]
    padded = Z.TransferFunctionZ(num_w=(D(1),), den_w=(D(1), D("-0.5"), D(0), D(0)), roc_radius=None)
    assert len(padded.den_poly().coeffs) == 2
    loop = Z.TransferFunctionZ(num_w=(D(0), D(0), D("0.5")), den_w=(D(1), D("-0.5"), D(0)), roc_radius=None)
    w = np.linspace(0.1, 3.0, 5)

    def resp(h):
        return signal.freqz([float(v) for v in h.num_w], [float(v) for v in h.den_w], worN=w)[1]

    ref = resp(loop)
    assert resp(Z.sensitivity_z(loop)) == pytest.approx(1 / (1 + ref))
    assert resp(Z.complementary_z(loop)) == pytest.approx(ref / (1 + ref))


def test_elliptic_integral_outside_the_first_quadrant():
    special = pytest.importorskip("scipy.special")
    from academic_core.domain.signals.iir_prototypes import elliptic_f_incomplete as F

    K = float(special.ellipk(0.6))
    assert F(2.0, 0.6) == pytest.approx(K) and F(-2.0, 0.6) == pytest.approx(-K)


def test_ldpc_stops_as_soon_as_the_syndrome_is_zero():
    from academic_core.domain.signals.ldpc_codes import LdpcCode, ldpc_decode_bp

    import dataclasses

    H = [[1, 1, 0], [0, 1, 1]]
    fields = {f.name for f in dataclasses.fields(LdpcCode)}
    kwargs = {"H": H, "n": 3}
    for name in fields - set(kwargs):
        kwargs[name] = {"k": 1, "name": "rep3", "G": [[1, 1, 1]]}.get(name)
    decoded, iterations, ok = ldpc_decode_bp(LdpcCode(**kwargs), [4.0, -1.0, 3.0])
    assert (list(decoded), iterations, ok) == ([0, 0, 0], 1, True)


def test_last_sample_survives_a_rounded_time_map():
    from academic_core.domain.signals.model import Axis, Signal, SignalKind

    x = Signal(kind=SignalKind.ANALOG_MODEL, axis=Axis(origin=0.0, step=0.1, count=4, unit="s"),
               values=(1.0, 2.0, 3.0, 4.0), name="x")
    y = x.affine_time(1.0, 0.0)
    got = dict(zip((round(t, 6) for t in y.axis.points()), y.values))
    assert [got[t] for t in (0.0, 0.1, 0.2, 0.3)] == pytest.approx([1.0, 2.0, 3.0, 4.0])


def test_narrow_fdm_bandwidth_below_one_hertz():
    from academic_core.domain.signals.modulation import FDMChannel, fdm_total_bandwidth_hz

    assert fdm_total_bandwidth_hz([FDMChannel(name="a", bandwidth_hz=0.1, carrier_hz=0.2)]) == pytest.approx(0.3)


def test_monte_carlo_rates_are_ratios_of_the_counts():
    from academic_core.domain.signals.channel_impairments import ChannelImpairments
    from academic_core.domain.signals.monte_carlo_ber import simulate_monte_carlo_ber

    out = simulate_monte_carlo_ber("QPSK", ChannelImpairments(eb_n0_db=3.0), num_symbols=1000, seed=4)
    assert out.symbol_errors > 0 and out.ser_emp == out.symbol_errors / 1000
    assert out.ber_emp == out.bit_errors / 2000


@pytest.mark.parametrize("up,down", [(5, 3), (7, 2)])
def test_rational_resampling_with_long_filters_on_a_time_axis(up, down):
    from academic_core.domain.signals.model import Axis, Signal, SignalKind
    from academic_core.domain.signals.multirate import resample_rational, upsample

    n = np.arange(200)
    x = Signal(kind=SignalKind.ANALOG_MODEL, axis=Axis(origin=0.5, step=0.01, count=200, unit="s"),
               values=tuple(np.cos(2 * np.pi * 0.02 * n)), fm=100.0, name="x")
    taps = max(11, 4 * max(up, down) + 1)
    h = signal.firwin(taps, min(1 / up, 1 / down), window="hamming") * up
    ref = signal.upfirdn(h, x.values, up=up)[(taps - 1) // 2:][: 200 * up]
    out = resample_rational(x, up, down)
    first = (-50 * up) % down
    assert out.values == pytest.approx(list(ref[first::down]), abs=2e-3)
    assert out.axis.step == pytest.approx(0.01 * down / up) and out.fm == pytest.approx(100 * up / down)
    taps = max(9, 4 * up + 1)
    h = signal.firwin(taps, 1 / up, window="hamming") * up
    assert upsample(x, up).values == pytest.approx(
        list(signal.upfirdn(h, x.values, up=up)[(taps - 1) // 2:][: 200 * up]), abs=2e-3)


def test_leading_derivative_term_is_kept():
    from academic_core.domain.signals.transfer_function import TransferFunctionZ

    h = TransferFunctionZ([1.0, 0.5], [1.0, -1.2, 0.72])
    mags = np.abs(signal.freqz(h.b, h.a, worN=np.linspace(0, math.pi, 40001))[1])
    ext = h.frequency_response_extrema()
    assert ext.max_magnitude == pytest.approx(mags.max(), rel=1e-6) and 0 < ext.max_F < 0.5


def test_certified_sum_tail_with_a_loose_tolerance():
    from academic_core.domain.signals.transfer_function import TransferFunctionZ

    out = TransferFunctionZ([1.0], [1.0, -0.999]).sum_abs_impulse_response_certified(tol=0.5)
    assert out.lower_bound < 1000.0 and out.upper_bound >= 1000.0 * (1 - 1e-9)


def test_noncausal_wiener_recovers_a_two_sided_filter_exactly():
    from academic_core.domain.signals.wiener_filtering import design_wiener_noncausal

    rng = np.random.default_rng(2)
    x = rng.normal(size=4000)
    x -= x.mean()
    d = np.convolve(x, [0.2, -0.4, 1.0, 0.5, -0.3], mode="same")
    out = design_wiener_noncausal(list(x), list(d), 2)
    # y[t] = Σ w[k] x[t + k - 2]: los pesos son la respuesta invertida
    assert out.coeffs == pytest.approx([-0.3, 0.5, 1.0, -0.4, 0.2], abs=2e-3) and out.mmse_empirical < 1e-4


def test_zero_window_and_nearly_singular_covariance():
    from academic_core.domain.signals.fourier_synth import FourierSeriesSynthesizer as F
    from academic_core.domain.signals.fourier_synth import GaborUncertaintyEngine, WaveformPreset
    from academic_core.domain.signals.stochastic_processes import covariance_properties

    out = GaborUncertaintyEngine.calculate_uncertainty([0.0, 0.0], 1000.0)
    assert out.theoretical_minimum == pytest.approx(1 / (4 * math.pi)) and not out.is_optimal_gaussian
    assert covariance_properties([1e6, 1e6 * (1 + 1e-10)]).is_positive_semidefinite
    assert not covariance_properties([1.0, 1.0001]).is_positive_semidefinite
    rep = F.analyze_gibbs(WaveformPreset.SQUARE, f0=100.0, num_harmonics_K=5)
    assert (rep.measured_peak_time_sec * 100 * 1200) == pytest.approx(round(rep.measured_peak_time_sec * 120000), abs=1e-6)


def test_grid_detection_rejects_incomplete_and_accepts_asymmetric_grids():
    from academic_core.domain.signals.advanced_constellations import constellation_decision_boundaries as b

    points = [("", i, q) for i in (0.0, 2.0, 4.0) for q in (1.0, 2.0)]
    assert b(points)[0] == "grid" and b(points)[2] == [1.5]
    incomplete = points[1:] + [points[1]]  # falta (0, 1) y (0, 2) está repetido
    assert b(incomplete)[0] != "grid"


def test_angle_without_numpy(monkeypatch):
    from academic_core.domain.signals.backend import BackendAdapter

    backend = BackendAdapter()
    monkeypatch.setattr(type(backend), "has_numpy", False, raising=False)
    monkeypatch.setattr(backend, "has_numpy", False, raising=False)
    values = [2.0, -2.0, 1j, -1 - 1j]
    assert list(backend.angle(values)) == pytest.approx([cmath.phase(v) for v in values])


def test_sixteen_qam_simulation_uses_the_square_constellation():
    from academic_core.domain.signals.channel_impairments import ChannelImpairments
    from academic_core.domain.signals.monte_carlo_ber import simulate_monte_carlo_ber

    out = simulate_monte_carlo_ber("16-QAM", ChannelImpairments(eb_n0_db=8.0), num_symbols=20000, seed=7)
    q = 0.5 * math.erfc(math.sqrt(3 * 4 * 10 ** 0.8 / 15 / 2))
    assert out.ber_emp == pytest.approx(0.75 * q, rel=0.08)


def test_poles_and_zeros_at_the_origin_count():
    from academic_core.domain.signals.transfer_function import TransferFunctionZ

    h = TransferFunctionZ([1.0, 1.0], [1.0, -0.9, 0.2, 0.1])  # N = 3, M = 1: dos ceros en z = 0
    assert sorted(z.real for z in h.zeros()) == pytest.approx([-1.0, 0.0, 0.0])


def test_odd_length_centred_spectrum():
    from academic_core.domain.signals.model import Axis, Signal, SignalKind
    from academic_core.domain.signals.spectrum import compute_spectrum

    x = Signal(kind=SignalKind.DIGITAL, axis=Axis(origin=0.0, step=1.0, count=5, unit="samples"),
               values=(1.0, 2.0, 0.0, -1.0, 3.0), name="x")
    res = compute_spectrum(x, shift_zero_to_center=True)
    assert list(res.k_bins) == [-2, -1, 0, 1, 2]
    assert list(res.values) == pytest.approx(list(np.fft.fftshift(np.fft.fft(x.values))))


def test_noncausal_wiener_error_is_orthogonal_to_the_regressors():
    from academic_core.domain.signals.wiener_filtering import design_wiener_noncausal

    rng = np.random.default_rng(8)
    x, d = rng.normal(size=14), rng.normal(size=14)
    out = design_wiener_noncausal(list(x), list(d), 2)
    xc, dc = x - x.mean(), d - d.mean()
    X = np.array([[xc[t + k] for k in range(-2, 3)] for t in range(2, 12)])
    assert np.array(out.coeffs) == pytest.approx(np.linalg.lstsq(X, dc[2:12], rcond=None)[0], rel=1e-8)


def test_playback_holds_every_decimated_sample():
    from academic_core.domain.signals.audio_synthesis import AcousticAliasingEngine as A

    res = A.simulate_aliasing(f0=300.0, fs_decimated=1000, fs_nominal=8000, duration_s=0.5)
    assert res.aliased_playback_samples[80] == pytest.approx(0.8 * math.sin(2 * math.pi * 300 * 0.010), abs=1e-9)


def test_ldpc_success_flag_is_the_syndrome_of_the_returned_word():
    import dataclasses
    import random

    from academic_core.domain.signals.ldpc_codes import LdpcCode, ldpc_decode_bp

    H = [[1, 1, 0, 1, 0, 0], [0, 1, 1, 0, 1, 0], [1, 0, 1, 0, 0, 1]]
    kwargs = {"H": H, "n": 6}
    for f in dataclasses.fields(LdpcCode):
        kwargs.setdefault(f.name, {"k": 3, "name": "c63", "G": [[1, 0, 0, 1, 0, 1]]}.get(f.name))
    rng = random.Random(1)
    flags = set()
    for _ in range(400):
        word, _it, ok = ldpc_decode_bp(LdpcCode(**kwargs), [rng.uniform(-4, 4) for _ in range(6)], max_iterations=1)
        assert ok == all(sum(h * b for h, b in zip(row, word)) % 2 == 0 for row in H)
        flags.add(ok)
    assert flags == {True, False}


def test_biquad_section_poles():
    from academic_core.domain.signals.biquad_sos import BiquadSection

    for a1, a2 in ((-0.9, 0.2), (-1.2, 0.72)):
        got = BiquadSection(b0=1.0, b1=0.0, b2=0.0, a1=a1, a2=a2).poles
        key = lambda z: (z.real, z.imag)  # noqa: E731
        assert sorted(got, key=key) == pytest.approx(sorted(np.roots([1.0, a1, a2]).astype(complex), key=key))


def test_sixteen_qam_is_centred_on_the_origin():
    from academic_core.domain.signals.channel_impairments import ChannelImpairments
    from academic_core.domain.signals.monte_carlo_ber import simulate_monte_carlo_ber

    # 3 dB de desbalance I/Q no alcanzan el umbral de una 16-QAM centrada; una descentrada sí fallaría
    out = simulate_monte_carlo_ber("16-QAM", ChannelImpairments(eb_n0_db=40.0, iq_gain_imbalance_db=2.0),
                                   num_symbols=2000, seed=3)
    assert out.bit_errors == 0


def test_entry_guard_rejects_non_finite_values():
    from academic_core.domain.signals.errors import SignalsError, require_finite

    for bad in (float("nan"), float("inf"), complex(float("nan"), 0), [1.0, [float("-inf")]],
                np.array([1.0, np.nan]), np.array([1.0, np.inf])):
        with pytest.raises(SignalsError, match="no es finito"):
            require_finite("f", {"x": bad})
    require_finite("f", {"x": [1.0, 2], "snr_db": float("inf"), "label": "nan"})
    with pytest.raises(SignalsError, match="> 0"):
        require_finite("f", {"fm": 0.0}, positive=("fm",))
    with pytest.raises(SignalsError, match="vacio"):
        require_finite("f", {"x": []}, nonempty=("x",))


def test_dft_flip_tolerance_scales_with_the_record_amplitude():
    """The rounding residue of the IFFT grows with the signal: real records must come back real at any scale."""
    import random

    import numpy as np

    from academic_core.domain.signals.matched import correlate_via_dft_flip

    rng = random.Random(3)
    x = [1e8 * rng.gauss(0, 1) for _ in range(37)]
    y = [1e8 * rng.gauss(0, 1) for _ in range(29)]
    result = correlate_via_dft_flip(x, y, 80)
    assert all(isinstance(v, float) for v in result.z)
    linear = np.correlate(y, x, mode="full")[len(x) - 1:]
    assert np.allclose(result.z[:len(linear)], linear, rtol=0, atol=1e-6 * np.abs(linear).max())
