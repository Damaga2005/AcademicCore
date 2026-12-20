"""Independent oracles for the fixed-point contract ``FIXED_POINT_CONVENTIONS``.

DigitalLab DL-20 (the hardware owner of quantization) has no implementation
yet, so the contract cannot be checked against a second engine of the
project.  These tests check it against oracles that share no code with
``fixed_point_dsp``:

* rounding: exact rational arithmetic (``fractions.Fraction``: the float
  value is converted exactly, then rounded by definition of each mode);
* two's complement wrap: numpy's integer casts (int64 → int8/int16/int32,
  hardware truncation of the bit pattern) and an ``int.to_bytes`` /
  ``from_bytes`` bit-pattern oracle for any B in 2..64;
* saturation: ``numpy.clip`` to [-2^(B-1), 2^(B-1)-1];
* FIR: numpy int64 convolution of the same integer codes, then the
  rational-rounding oracle for the output shift.

Limits: seeded random and named boundary inputs only; this is not a proof
for every input, and it does not stand in for a hardware (HDL) check.
"""
from __future__ import annotations

import math
import random
from fractions import Fraction

import numpy as np
import pytest

from academic_core.domain.signals.errors import SignalsError
from academic_core.domain.signals.fixed_point_dsp import (
    FIXED_POINT_CONVENTIONS,
    FixedPointFormat,
    _round_shift,
    fixed_point_fir_filter,
    quantize_fixed_point,
)

MODES = FIXED_POINT_CONVENTIONS["rounding"]


def oracle_round(q: Fraction, mode: str) -> int:
    fl = math.floor(q)
    frac = q - fl
    if mode == "floor":
        return fl
    if mode == "truncation":
        return fl if q >= 0 else math.ceil(q)
    if mode == "nearest_even":
        if frac != Fraction(1, 2):
            return fl + (1 if frac > Fraction(1, 2) else 0)
        return fl if fl % 2 == 0 else fl + 1
    if mode == "nearest_away":
        if frac != Fraction(1, 2):
            return fl + (1 if frac > Fraction(1, 2) else 0)
        return fl + 1 if q > 0 else fl
    raise AssertionError(mode)


def oracle_wrap_bits(code: int, bits: int) -> int:
    nbytes = 8 + 1  # wide enough for any code we generate
    pattern = (code & ((1 << bits) - 1)).to_bytes(nbytes, "little")
    unsigned = int.from_bytes(pattern, "little")
    return unsigned - (1 << bits) if unsigned >> (bits - 1) else unsigned


def _values(n=600, seed=20261220):
    rng = random.Random(seed)
    vals = [rng.uniform(-300.0, 300.0) for _ in range(n)]
    # exact ties, ties ± 1 ulp, and the classic floor(v + 0.5) trap
    for k in range(-20, 21):
        t = k + 0.5
        vals += [t, math.nextafter(t, math.inf), math.nextafter(t, -math.inf)]
    vals += [0.49999999999999994, -0.49999999999999994, 0.0, -0.0, 4503599627370495.5, -4503599627370495.5]
    return vals


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("frac_bits", [0, 1, 3, 7])
def test_quantize_rounding_matches_rational_oracle(mode, frac_bits):
    fmt = FixedPointFormat(total_bits=64, frac_bits=frac_bits)
    for v in _values():
        exact = Fraction(v) * (1 << frac_bits)
        expected = oracle_round(exact, mode)
        if not fmt.min_code <= expected <= fmt.max_code:
            continue
        got = quantize_fixed_point(v, fmt, rounding=mode, overflow="saturate")
        assert got.code == expected, (v, mode, frac_bits)
        assert not got.overflowed
        assert Fraction(got.value) == Fraction(expected, 1 << frac_bits)


@pytest.mark.parametrize("mode", MODES)
def test_round_shift_matches_rational_oracle(mode):
    rng = random.Random(7)
    ints = [rng.randrange(-(1 << 40), 1 << 40) for _ in range(800)]
    for shift in (1, 2, 5, 13):
        # exact ties and their neighbours, positive and negative
        ints += [(2 * k + 1) << (shift - 1) for k in range(-6, 6)]
        ints += [((2 * k + 1) << (shift - 1)) + d for k in range(-6, 6) for d in (-1, 1)]
    for shift in (1, 2, 5, 13):
        for v in ints:
            assert _round_shift(v, shift, mode) == oracle_round(Fraction(v, 1 << shift), mode), (v, shift, mode)


@pytest.mark.parametrize("bits,dtype", [(8, np.int8), (16, np.int16), (32, np.int32)])
def test_wrap_is_numpy_twos_complement_cast(bits, dtype):
    fmt = FixedPointFormat(total_bits=bits, frac_bits=0)
    rng = random.Random(bits)
    codes = [rng.randrange(-(1 << 40), 1 << 40) for _ in range(500)]
    codes += [fmt.max_code, fmt.max_code + 1, fmt.min_code, fmt.min_code - 1, 1 << bits, -(1 << bits)]
    for c in codes:
        got = quantize_fixed_point(float(c), fmt, rounding="floor", overflow="wrap")
        cast = int(np.array([c], dtype=np.int64).astype(dtype)[0])
        assert got.code == cast == oracle_wrap_bits(c, bits)
        assert got.overflowed == (not fmt.min_code <= c <= fmt.max_code)


@pytest.mark.parametrize("bits", [2, 3, 5, 12, 24, 53])
def test_wrap_and_saturate_any_width(bits):
    fmt = FixedPointFormat(total_bits=bits, frac_bits=0)
    rng = random.Random(1000 + bits)
    span = 1 << min(bits + 4, 52)
    for _ in range(400):
        c = rng.randrange(-span, span)
        w = quantize_fixed_point(float(c), fmt, rounding="floor", overflow="wrap")
        s = quantize_fixed_point(float(c), fmt, rounding="floor", overflow="saturate")
        assert w.code == oracle_wrap_bits(c, bits)
        assert s.code == int(np.clip(c, fmt.min_code, fmt.max_code))


def test_format_ranges_are_twos_complement():
    for bits in (2, 8, 16, 32, 64):
        fmt = FixedPointFormat(total_bits=bits, frac_bits=0)
        assert (fmt.min_code, fmt.max_code) == (-(2 ** (bits - 1)), 2 ** (bits - 1) - 1)
    for bits, dtype in ((8, np.int8), (16, np.int16), (32, np.int32), (64, np.int64)):
        info = np.iinfo(dtype)
        fmt = FixedPointFormat(total_bits=bits, frac_bits=0)
        assert (fmt.min_code, fmt.max_code) == (int(info.min), int(info.max))


@pytest.mark.parametrize("bad", [math.nan, math.inf, -math.inf])
def test_quantize_rejects_non_finite(bad):
    with pytest.raises(SignalsError):
        quantize_fixed_point(bad, FixedPointFormat(16, 8))


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("overflow", ["saturate", "wrap"])
def test_fir_matches_numpy_integer_convolution(mode, overflow):
    rng = random.Random(42)
    cf = FixedPointFormat(16, 14)
    xf = FixedPointFormat(16, 12)
    of = FixedPointFormat(16, 12)
    coeffs = [rng.uniform(-0.9, 0.9) for _ in range(9)]
    x = [rng.uniform(-7.0, 7.0) for _ in range(120)]
    rep = fixed_point_fir_filter(x, coeffs, input_fmt=xf, coeff_fmt=cf, output_fmt=of,
                                 rounding=mode, overflow=overflow)
    cc = [oracle_round(Fraction(c) * (1 << cf.frac_bits), mode) for c in coeffs]
    xc = [oracle_round(Fraction(v) * (1 << xf.frac_bits), mode) for v in x]
    assert rep.coeff_codes == cc and rep.input_codes == xc
    acc = np.convolve(np.array(xc, dtype=np.int64), np.array(cc, dtype=np.int64))[: len(x)]
    shift = cf.frac_bits + xf.frac_bits - of.frac_bits
    for got, a in zip(rep.output, acc):
        code = oracle_round(Fraction(int(a), 1 << shift), mode)
        if overflow == "saturate":
            code = int(np.clip(code, of.min_code, of.max_code))
        else:
            code = oracle_wrap_bits(code, of.total_bits)
        assert Fraction(got) == Fraction(code, 1 << of.frac_bits)
