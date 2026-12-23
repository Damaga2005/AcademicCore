"""Values of branches and defaults checked against independent oracles (NumPy, quadrature, the definitions)."""

from __future__ import annotations

import math
from fractions import Fraction

import numpy as np
import pytest

import random

from academic_core.domain.signals.audio_synthesis import AcousticAliasingEngine, AudioSynthesizer
from academic_core.domain.signals.dtmf_sequences import DTMFSequenceDialer, DTMFStreamDecoder
from academic_core.domain.signals import library
from academic_core.domain.signals.backend import BackendAdapter
from academic_core.domain.signals.biquad_sos import BiquadCascade, BiquadSection, group_delay, polynomial_group_delay
from academic_core.domain.signals.errors import SignalsError
from academic_core.domain.signals.harmonic_selection import modulated_rect_harmonic_selector
from academic_core.domain.signals.jpeg_baseline import code_block
from academic_core.domain.signals.media_compression import JPEG_LUMINANCE_TABLE
from academic_core.domain.signals.touchstone_io import parse_touchstone_s2p
from academic_core.domain.signals.symbolic_piecewise import PiecewiseSignal, sympy_module


@pytest.mark.parametrize("start,stop,step", [(2.0, 5.0, 0.5), (0.0, 1.0, 0.3), (5.0, -1.0, -1.5), (1.0, 1.0, 1.0)])
def test_arange_without_numpy_matches_numpy(start, stop, step):
    backend = BackendAdapter()
    backend.has_numpy = False
    assert backend.arange(start, stop, step) == pytest.approx(np.arange(start, stop, step).tolist(), abs=1e-12)


@pytest.mark.parametrize("radius,stable", [(0.5, True), (0.999, True), (1.0, False), (1.00000005, False), (1.2, False),
                                           (-0.5, True), (-1.00000005, False)])  # the other pole of the pair
def test_a_pole_on_or_outside_the_unit_circle_is_not_stable(radius, stable):
    section = BiquadSection(b0=1.0, b1=0.0, b2=0.0, a1=-radius, a2=0.0)  # poles at radius and 0
    assert section.is_stable is stable


def _line_response(f, fh, Tr):
    """H(f) of Pi(t/Tr) cos(2 pi fh t): Tr/2 [sinc(Tr (f - fh)) + sinc(Tr (f + fh))]."""
    return 0.5 * Tr * (np.sinc(Tr * (f - fh)) + np.sinc(Tr * (f + fh)))


@pytest.mark.parametrize("present,keep", [([1000.0, 1500.0], 1000.0), ([200.0, 600.0, 1000.0], 600.0)])
def test_the_selector_nulls_every_other_line(present, keep):
    design = modulated_rect_harmonic_selector(present, keep)
    others = [f - keep for f in present if f != keep] + [f + keep for f in present if f != keep]
    g = math.gcd(*(int(abs(v)) for v in others))  # integer lines: the widest usable 1/Tr
    assert design.Tr_s == pytest.approx(1.0 / g, rel=1e-12)
    for f in present:
        expect = design.Tr_s / 2 if f == keep else 0.0
        assert _line_response(f, keep, design.Tr_s) == pytest.approx(expect, abs=1e-12)


def test_the_selector_needs_a_line_to_remove():
    with pytest.raises(SignalsError):
        modulated_rect_harmonic_selector([1000.0], 1000.0)


def test_dequantized_coefficients_are_quantized_times_table():
    samples = [[(17 * i + 29 * j) % 256 for j in range(8)] for i in range(8)]
    block = code_block(samples, JPEG_LUMINANCE_TABLE)
    q = np.array(block.quantized)
    assert np.any(q)
    assert np.array_equal(np.array(block.dequantized), q * np.array(JPEG_LUMINANCE_TABLE))


def test_rect_pulse_covers_the_requested_interval():
    pulse = library.rect_pulse_t(A=2.0, t0=0.0, T=1.0, dt=0.25)
    assert list(pulse.axis.points()) == pytest.approx(np.arange(-1.0, 1.25, 0.25).tolist())
    assert list(pulse.values) == [0.0, 0.0, 1.0, 2.0, 2.0, 2.0, 1.0, 0.0, 0.0]


def test_modulated_rect_sampling_rate_is_the_inverse_of_dt():
    out = library.modulated_rect_t(T=1.0, f=2.0, dt=0.125)
    assert out.fm == 8.0
    for t, v in zip(out.axis.points(), out.values):
        window = 1.0 if abs(t) < 0.5 else 0.5 if abs(t) == 0.5 else 0.0
        assert v == pytest.approx(window * math.cos(2 * math.pi * 2.0 * t), abs=1e-12)


def test_the_pulse_name_states_its_delay():
    assert library.pulse_pL(3).name == "p_3[n]"
    assert library.pulse_pL(3, n0=2).name == "p_3[n - 2]"


@pytest.mark.parametrize("bilateral", [False, True])
def test_a_delayed_exponential(bilateral):
    out = library.exponential_n(a=0.5, n0=3, start=0, count=7, bilateral=bilateral)
    expect = [0.5 ** abs(n - 3) if bilateral or n >= 3 else 0.0 for n in range(7)]
    assert list(out.values) == expect


@pytest.mark.parametrize("scale", [1, 2, Fraction(3, 2)])
def test_the_integral_uses_the_scaled_limits(scale):
    sp = sympy_module()
    t, S = sp.Symbol("t"), sp.sympify(scale)
    signal = PiecewiseSignal(t, S, [(0, 1, t ** 2), (1, 3, sp.exp(-t))])  # exact route and sympy route
    expect = (S ** 3) / 3 + sp.exp(-S) - sp.exp(-3 * S)
    assert float(signal.integral()) == pytest.approx(float(expect), rel=1e-12)


def test_a_z_parameter_file_converts_exactly():
    # v1.1 order N11 N21 N12 N22, normalised to R.  z11 = -1 gives S22 = 1 exactly:
    # S22 = ((z11+1)(z22-1) - z12 z21) / ((z11+1)(z22+1) - z12 z21).
    z_file = "# HZ Z RI R 50\n1 -1 0 0.3 1e-3 -1 1 0 1\n"
    s22 = parse_touchstone_s2p(z_file).s_matrices[0].s22
    assert s22.real == 1.0 and s22.imag == 0.0


@pytest.mark.parametrize("scale", [2, Fraction(3, 2)])
def test_the_integral_of_a_polynomial_piece_away_from_the_origin(scale):
    sp = sympy_module()
    t, S = sp.Symbol("t"), sp.sympify(scale)
    signal = PiecewiseSignal(t, S, [(1, 2, t)])
    assert signal.integral() == sp.Rational(3, 2) * S ** 2  # integral of t over [S, 2S]


@pytest.mark.parametrize("call,function", [
    (lambda: polynomial_group_delay([], 0.3), "polynomial_group_delay"),
    (lambda: polynomial_group_delay([1.0, math.nan], 0.3), "polynomial_group_delay"),
    (lambda: polynomial_group_delay([1.0], math.inf), "polynomial_group_delay"),
    (lambda: group_delay([], [1.0]), "group_delay"),
    (lambda: group_delay([1.0, math.nan], [1.0]), "group_delay"),
    (lambda: group_delay([1.0], [1.0], num_points=0), "group_delay"),
    (lambda: BiquadCascade.from_tf(b=[1.0], a=[1.0]).group_delay(num_points=0), "group_delay"),
])
def test_group_delay_rejects_invalid_arguments_at_its_own_entry(call, function):
    with pytest.raises(SignalsError, match=f"\\] {function}: "):
        call()


def test_white_noise_has_the_requested_length_and_range():
    out = AudioSynthesizer.generate_white_noise(duration_s=0.01, sample_rate=8000, amplitude=0.25, seed=3)
    assert len(out) == 80 and max(abs(v) for v in out) <= 0.25 and len(set(out)) == 80


def test_pink_noise_is_kellets_filter_bank():
    from scipy.signal import lfilter
    rng = random.Random(5)
    white = np.array([rng.uniform(-1.0, 1.0) for _ in range(400)])
    bank = [(0.99886, 0.0555179), (0.99332, 0.0750759), (0.96900, 0.1538520), (0.86650, 0.3104856),
            (0.55000, 0.5329522), (-0.7616, -0.0168980)]
    total = sum(lfilter([g], [1.0, -p], white) for p, g in bank) + 0.5362 * white
    total[1:] += 0.115926 * white[:-1]
    out = AudioSynthesizer.generate_pink_noise(duration_s=0.05, sample_rate=8000, amplitude=0.5, seed=5)
    assert np.allclose(out, 0.11 * 0.5 * total, rtol=0, atol=1e-12)


def test_aliasing_playback_is_a_zero_order_hold_of_the_decimated_tone():
    # 10.4 decimated periods: 10 samples are kept and the last one is held to the end of the nominal signal
    out = AcousticAliasingEngine.simulate_aliasing(f0=700.0, fs_decimated=1000.0, fs_nominal=8000,
                                                   duration_s=0.0104, amplitude=0.5)
    held = [0.5 * math.sin(2 * math.pi * 700.0 * min(9, n // 8) / 1000.0) for n in range(83)]
    assert out.aliased_playback_samples == pytest.approx(held, abs=1e-12)


def test_a_biquad_section_evaluates_its_transfer_function():
    section = BiquadSection(0.3, -0.2, 0.1, -0.5, 0.25)
    z = 0.7 * complex(math.cos(1.1), math.sin(1.1))
    assert section.evaluate_z(z) == pytest.approx(np.polyval([0.3, -0.2, 0.1], z) / np.polyval([1.0, -0.5, 0.25], z))


def test_a_dialled_digit_is_the_sum_of_its_two_tones():
    out = DTMFSequenceDialer.dial_sequence("1", tone_duration_ms=5.0, pause_duration_ms=2.0, sample_rate=8000,
                                           amplitude=0.8)
    tone = [0.4 * math.cos(2 * math.pi * 697 * n / 8000) + 0.4 * math.cos(2 * math.pi * 1209 * n / 8000)
            for n in range(40)]
    assert out == pytest.approx(tone + [0.0] * 16, abs=1e-12)


def test_the_decoder_reports_times_on_its_analysis_grid():
    tone = DTMFSequenceDialer.dial_sequence("5", tone_duration_ms=100.0, pause_duration_ms=100.0, sample_rate=8000)
    bursts = DTMFStreamDecoder.decode_stream([0.0] * 800 + tone, sample_rate=8000, frame_duration_ms=25.0,
                                             step_duration_ms=25.0)
    assert [b.symbol for b in bursts] == ["5"]
    for t in (bursts[0].start_time_s, bursts[0].end_time_s):
        assert t / 0.025 == pytest.approx(round(t / 0.025), abs=1e-9)
    assert bursts[0].start_time_s == pytest.approx(0.1, abs=0.025)


@pytest.mark.parametrize("k", [0, 16])
def test_inverse_reading_single_line_bins_match_numpy_dft(k):
    """En k=0 y k=N/2 hay una sola raya: A=|X|/L, y la potencia es A^2."""
    np = pytest.importorskip("numpy")
    from academic_core.domain.signals.spectral_read import solve_inverse_spectrum

    N = L = 32
    x = 7.0 * np.cos(2 * np.pi * k * np.arange(L) / N)
    peak = float(abs(np.fft.fft(x, N)[k]))
    res = solve_inverse_spectrum(N=N, peaks=[(k, peak)], L_hint=L)
    assert res.tones[0].amplitude == pytest.approx(7.0)
    assert res.average_power == pytest.approx(float(np.mean(x**2)))


def test_echo_reading_sampler_design_and_periodic_autocorrelation_match_numpy():
    np = pytest.importorskip("numpy")
    from academic_core.domain.signals.matched import echo_from_autocorrelation, periodic_autocorrelation
    from academic_core.domain.signals.sampling import periodic_sampler_design

    s = np.ones(20)
    for a in (-0.8, 0.0, 0.3, 1.5):
        x = np.concatenate([s, np.zeros(30)]) + a * np.concatenate([np.zeros(30), s])
        got = echo_from_autocorrelation(float(x @ x), float(s @ s), 30.0)
        assert (got.delay_s, got.a_abs) == pytest.approx((30.0, abs(a)))

    v = np.random.default_rng(5).normal(size=37)
    circ = np.fft.ifft(np.abs(np.fft.fft(v)) ** 2).real / v.size
    assert periodic_autocorrelation(v) == pytest.approx(list(circ))

    d = periodic_sampler_design(3000.0, 5, unit_time_s=1.0 / 40000.0)
    assert (d.max_unit_time_s, d.f_o_hz, d.stopband_edge_hz) == pytest.approx((1.0 / 30000.0, 8000.0, 5000.0))
    for bad in [lambda: echo_from_autocorrelation(0.5, 1.0, 1.0), lambda: periodic_autocorrelation([]),
                lambda: periodic_sampler_design(3000.0, 5, unit_time_s=1e-3),
                lambda: periodic_sampler_design(-1.0, 4)]:
        with pytest.raises(SignalsError):
            bad()
