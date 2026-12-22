"""Values of branches and defaults checked against independent oracles (NumPy, quadrature, the definitions)."""

from __future__ import annotations

import math
from fractions import Fraction

import numpy as np
import pytest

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
