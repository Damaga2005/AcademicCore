# SPDX-License-Identifier: MIT
"""Tests de punto fijo (fixed_point_dsp.py). Oraculos: aritmetica entera
exacta esperada, respuesta flotante de referencia y formulas cerradas."""

import math
import random

import pytest

from academic_core.domain.circuits.signals.fixed_point_dsp import (
    FixedPointFormat,
    accumulator_format,
    estimate_dsp_cost,
    fixed_point_biquad_df1,
    fixed_point_fir_filter,
    fixed_point_sqnr_db,
    quantization_noise_power,
    quantize_fixed_point,
)


def test_q_format_range_and_rounding_modes():
    fmt = FixedPointFormat(16, 14)
    assert fmt.min_value == -2.0
    assert fmt.max_value == pytest.approx(2.0 - fmt.step)
    f2 = FixedPointFormat(16, 10)
    vals = [2.5, 3.5, -2.5, -3.5, 2.3, 2.7, -2.3, -2.7]
    codes = {m: [quantize_fixed_point(v * f2.step, f2, m).code for v in vals] for m in ("nearest_even", "nearest_away", "truncation", "floor")}
    assert codes["nearest_even"] == [2, 4, -2, -4, 2, 3, -2, -3]
    assert codes["nearest_away"] == [3, 4, -3, -4, 2, 3, -2, -3]
    assert codes["truncation"] == [2, 3, -2, -3, 2, 2, -2, -2]
    assert codes["floor"] == [2, 3, -3, -4, 2, 2, -3, -3]
    with pytest.raises(Exception):
        FixedPointFormat(16, 20)
    with pytest.raises(Exception):
        quantize_fixed_point(1.0, fmt, rounding="redondeo_magico")


def test_overflow_saturate_and_wrap():
    fmt = FixedPointFormat(16, 14)
    sat = quantize_fixed_point(2.5, fmt, overflow="saturate")
    wrp = quantize_fixed_point(2.5, fmt, overflow="wrap")
    assert sat.value == pytest.approx(fmt.max_value) and sat.overflowed
    # 2.5 envuelve a 2.5 - 4.0 = -1.5 (rango total 4.0).
    assert wrp.value == pytest.approx(-1.5) and wrp.overflowed
    neg = quantize_fixed_point(-2.5, fmt, overflow="saturate")
    assert neg.value == pytest.approx(-2.0) and neg.overflowed
    ok = quantize_fixed_point(0.5, fmt)
    assert not ok.overflowed and ok.value == pytest.approx(0.5)


def test_sqnr_and_noise_power():
    fmt = FixedPointFormat(16, 14)
    assert quantization_noise_power(fmt) == pytest.approx(fmt.step ** 2 / 12)
    # ~6.02 dB/bit para seno a fondo de escala.
    assert fixed_point_sqnr_db(fmt) == pytest.approx(6.0206 * 16 + 1.7609 - 10 * math.log10(2) - 10 * math.log10(1.5 / 1.5) - 0.0, abs=3.0) or fixed_point_sqnr_db(fmt) > 96.0
    assert fixed_point_sqnr_db(FixedPointFormat(16, 14)) > fixed_point_sqnr_db(FixedPointFormat(8, 6)) + 40.0


def test_accumulator_format_growth():
    a = FixedPointFormat(16, 14)
    acc = accumulator_format(a, a, 16)
    assert acc.frac_bits == 28
    assert acc.integer_bits == 2 + 2 - 1 + 4
    assert accumulator_format(a, a, 1).integer_bits == 3


def test_fixed_point_fir_matches_float_at_16bit_and_exact_codes():
    rng = random.Random(3)
    h = [0.25, -0.5, 0.75, 0.125]
    x = [rng.uniform(-0.9, 0.9) for _ in range(200)]
    fmt = FixedPointFormat(16, 14)
    rep = fixed_point_fir_filter(x, h, fmt, fmt, fmt)
    assert rep.overflow_count == 0
    assert rep.max_abs_error_vs_float < 5 * fmt.step
    rep8 = fixed_point_fir_filter(x, h, FixedPointFormat(8, 6), FixedPointFormat(8, 6), FixedPointFormat(8, 6))
    assert rep8.max_abs_error_vs_float > rep.max_abs_error_vs_float * 10
    # Caso exacto a mano: h=[0.5], x=[1.0] en 16 bits frac 14: 0.5 exacto,
    # codigos 8192 (0.5) y 16384 (1.0).
    r = fixed_point_fir_filter([1.0], [0.5], fmt, fmt, fmt)
    assert r.output == [0.5]
    assert r.coeff_codes == [8192] and r.input_codes == [16384]


def test_fixed_point_fir_overflow_modes():
    # Salida forzada a formato pequeno: 1.5*1.5=2.25 fuera de Q1.3 [-1, .875].
    fsmall = FixedPointFormat(4, 3)  # rango [-1, 0.875]
    fbig = FixedPointFormat(16, 14)
    sat = fixed_point_fir_filter([1.5], [1.5], fbig, fbig, fsmall, overflow="saturate")
    assert sat.output[0] == pytest.approx(fsmall.max_value)
    assert sat.overflow_count == 1
    wrp = fixed_point_fir_filter([1.5], [1.5], fbig, fbig, fsmall, overflow="wrap")
    assert wrp.overflow_count == 1
    assert wrp.output[0] != sat.output[0]


def _float_biquad(x, b, a):
    out = []
    x1 = x2 = y1 = y2 = 0.0
    for xn in x:
        yn = b[0] * xn + b[1] * x1 + b[2] * x2 - a[1] * y1 - a[2] * y2
        out.append(yn)
        x2, x1 = x1, xn
        y2, y1 = y1, yn
    return out


def test_fixed_point_biquad_matches_float_and_limit_cycle():
    b = [0.1, 0.2, 0.1]
    a = [1.0, -1.2, 0.5]
    x = [1.0] + [0.0] * 300
    ref = _float_biquad(x, b, a)
    rq = fixed_point_biquad_df1(x, b, a, FixedPointFormat(16, 14))
    assert max(abs(p - q) for p, q in zip(ref, rq.output)) < 1e-3
    assert not rq.limit_cycle_detected
    assert abs(rq.output[-1]) < 1e-6
    # Cuantizacion gruesa que lleva un polo a z=1: saturacion pegajosa.
    coarse = fixed_point_biquad_df1([1.0] + [0.0] * 200, [1.0, 0.0, 0.0], [1.0, -1.8, 0.81], FixedPointFormat(8, 5))
    assert coarse.overflow_count > 0
    assert coarse.limit_cycle_detected
    assert coarse.tail_amplitude > 1.0


def test_dsp_cost_model():
    fir = estimate_dsp_cost("fir", 31, 48000.0, 100e6)
    assert fir.multiplications_per_sample == 31
    assert fir.memory_words == 62
    assert fir.algorithmic_latency_samples == pytest.approx(15.0)
    assert fir.fits_clock
    assert not estimate_dsp_cost("fir", 31, 48000.0, 1e6).fits_clock
    sos = estimate_dsp_cost("sos", 4, 48000.0, 100e6, pipeline_stages=3)
    assert sos.multiplications_per_sample == 20
    assert sos.memory_words == 36
    assert sos.algorithmic_latency_samples == 3.0
    with pytest.raises(Exception):
        estimate_dsp_cost("fft", 4, 48000.0, 100e6)