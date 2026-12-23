"""Signals fixed-point engine against DigitalLab DL-20 (`domain/digital/dsp_hw`), 2026-12-22.

DL-20 is an independent Decimal implementation written for DigitalLab.  Shared
conventions: two's complement Qm.n with m including the sign (total = m + n),
"round" = nearest with ties away from zero (Decimal ROUND_HALF_UP), "no round" =
floor, saturate or wrap.  The comparison is exhaustive over every multiple of a
quarter step for the listed formats, far past both ends of the range, and over
seeded inputs for the FIR structures.  It proves agreement on these cases only.
"""
from __future__ import annotations

import random
from decimal import Decimal
from itertools import product

import pytest

from academic_core.domain.digital import dsp_hw
from academic_core.domain.signals.fixed_point_dsp import (
    FixedPointFormat, fixed_point_fir_filter, quantize_fixed_point,
)

FORMATS = [(m, n) for m in range(1, 7) for n in range(0, 7) if 2 <= m + n <= 9]


@pytest.mark.parametrize("rounding,redondeo", [("nearest_away", True), ("floor", False)])
@pytest.mark.parametrize("overflow,saturar", [("saturate", True), ("wrap", False)])
def test_quantizer_matches_dl20_exhaustively(rounding, redondeo, overflow, saturar):
    checked = 0
    for m, n in FORMATS:
        fmt = FixedPointFormat(m + n, n)
        span = 4 << (m + n)                       # quarter steps, three full ranges each side
        for k in range(-3 * span // 2, 3 * span // 2 + 1):
            v = k / (4 << n)                      # exact binary fraction
            ours = quantize_fixed_point(v, fmt, rounding, overflow)
            theirs = dsp_hw.cuantizar_qmn(Decimal(v), m, n, redondeo=redondeo, saturar=saturar)
            assert (ours.code, ours.overflowed) == (theirs.entero, theirs.desbordamiento), (v, m, n)
            assert Decimal(ours.value) == theirs.valor
            checked += 1
    assert checked > 50_000


@pytest.mark.parametrize("estructura", ["directa", "transpuesta"])
def test_fir_matches_dl20(estructura):
    rnd = random.Random(2022)
    for m, n in product((2, 4), (3, 6, 10)):
        fmt = FixedPointFormat(m + n, n)
        for _ in range(40):
            taps = rnd.randint(1, 9)
            # DL-20 quantizes inputs and coefficients to Qm.n and the output to the same format
            h = [rnd.randint(-(1 << n), 1 << n) / (1 << (n + 1)) for _k in range(taps)]
            x = [rnd.randint(-(3 << n), 3 << n) / (1 << n) for _k in range(rnd.randint(1, 30))]
            ours = fixed_point_fir_filter(x, h, fmt, fmt, fmt, rounding="nearest_away")
            theirs, _ref = dsp_hw.fir_hardware(
                [Decimal(v) for v in x], [Decimal(v) for v in h], m, n, estructura=estructura)
            assert [Decimal(v) for v in ours.output] == list(theirs), (m, n, h, x)
