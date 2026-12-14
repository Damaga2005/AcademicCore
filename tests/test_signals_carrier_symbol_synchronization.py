# SPDX-License-Identifier: MIT
"""Tests de sincronizacion (carrier_symbol_synchronization.py).

Oraculos: CFO/fase/verdad de generacion sembrada y curva S de Gardner
(error medio cero en el offset optimo conocido por construccion).
"""

import cmath
import math
import random

import pytest

from academic_core.domain.circuits.signals.carrier_symbol_synchronization import (
    estimate_cfo_kay,
    estimate_timing_offset_ml,
    extract_symbols_at_timing,
    gardner_error,
    gardner_timing_recovery,
    rrc_pulse_train,
    simulate_pll,
)


def _interp(v, pos):
    if pos <= 0:
        return v[0]
    if pos >= len(v) - 1:
        return v[-1]
    lo = int(math.floor(pos))
    fr = pos - lo
    return v[lo] * (1.0 - fr) + v[lo + 1] * fr


def test_kay_cfo_estimator_accuracy():
    rng = random.Random(4)
    for F in (0.01, -0.03, 0.08):
        x = [cmath.exp(complex(0, 2 * math.pi * F * n + 0.7)) + complex(rng.gauss(0, 0.08), rng.gauss(0, 0.08)) for n in range(1024)]
        assert estimate_cfo_kay(x) == pytest.approx(F, abs=0.002)


def test_pll_locks_to_cfo():
    rng = random.Random(5)
    x = [cmath.exp(complex(0, 2 * math.pi * 0.01 * n + 0.5)) + complex(rng.gauss(0, 0.03), rng.gauss(0, 0.03)) for n in range(3000)]
    res = simulate_pll(x, initial_freq_norm=0.004, kp=0.08, ki=0.002)
    assert res.converged
    assert res.estimated_freq_norm[-1] == pytest.approx(0.01, abs=0.001)
    tail_phase = sum(res.residual_phase_rad[-300:]) / 300
    assert abs(tail_phase) < 0.05


def _shifted_bpsk(n_symbols=240, shift=2.4, seed=4):
    rng = random.Random(seed)
    syms = [complex(rng.choice([-1.0, 1.0]), 0) for _ in range(n_symbols)]
    train = rrc_pulse_train(syms, 8, 0.35, 10)
    shifted = [_interp(train, n - shift) for n in range(len(train) + 4)]
    return syms, shifted


def test_timing_ml_finds_offset_and_symbols():
    syms, shifted = _shifted_bpsk(120)
    off, _score = estimate_timing_offset_ml(shifted, 8, step=0.05)
    # Distancia circular modulo 8 al optimo conocido 2.4.
    dist = min(abs(off - 2.4), 8.0 - abs(off - 2.4))
    assert dist < 0.6
    extracted = extract_symbols_at_timing(shifted, 8, off)
    # El primer centro verdadero esta en 42.4: con offset~2.4 es el indice 5.
    dec = [1 if v.real > 0 else -1 for v in extracted[5:65]]
    orig = [int(s.real) for s in syms[:60]]
    errors = sum(a != b for a, b in zip(dec, orig))
    assert errors == 0


def test_gardner_error_zero_crossing_and_recovery():
    syms, shifted = _shifted_bpsk(240)
    real = [v.real for v in shifted]
    # Curva S: media del error negativa antes del optimo y positiva despues.
    def mean_e(off):
        vals = [gardner_error(real, 8, off, k) for k in range(20, 120)]
        return sum(vals) / len(vals)

    assert mean_e(1.4) < 0.0 < mean_e(3.4)
    assert abs(mean_e(2.4)) < abs(mean_e(0.4))
    symbols, offsets = gardner_timing_recovery(real, 8, initial_offset=0.9, gain=0.05)
    assert len(offsets) > 150
    final_off = sum(offsets[-20:]) / 20
    dist = min(abs(final_off - 2.4), 8.0 - abs(final_off - 2.4))
    assert dist < 0.35
    with pytest.raises(Exception):
        gardner_error(real, 1, 0.0, 0)