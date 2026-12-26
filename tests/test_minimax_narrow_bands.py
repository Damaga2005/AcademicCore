"""Parks-McClellan con una banda muy estrecha: antes esa banda se quedaba sin puntos de partida y el diseño no convergía."""

from __future__ import annotations

import random

import numpy as np
import pytest

from academic_core.domain.signals.backend import backend
from academic_core.domain.signals.fir_parks_mcclellan import design_fir_parks_mcclellan_bands as design

HUM = [(0.0, 0.045, 1.0, 1.0), (0.049, 0.051, 0.0, 10.0), (0.0555, 0.5, 1.0, 1.0)]      # quitar 50 Hz con fm = 1 kHz


def _errors(h, bands, count=4000):
    """El error pesado de |H| en cada banda, con la definición y en una malla que no es la del diseño."""
    n = np.arange(len(h)) - (len(h) - 1) / 2
    for lo, hi, want, weight in bands:
        F = np.linspace(lo, hi, count)
        yield weight * (np.cos(2 * np.pi * np.outer(F, n)) @ np.array(h) - want)


@pytest.mark.parametrize("taps", [61, 201, 243, 265, 401])
def test_the_hum_filter_converges(taps):
    r = design(HUM, taps)
    assert r.converged
    errors = [e for e in _errors(r.h, HUM)]
    top = max(np.abs(e).max() for e in errors)
    # teorema de la alternancia: si el error toca ±máximo, alternando, K + 1 veces, no hay ninguno mejor
    touches = [np.sign(v) for e in errors for v in e if abs(v) > 0.98 * top]
    alternations = 1 + sum(a != b for a, b in zip(touches, touches[1:], strict=False))
    assert alternations >= (taps + 1) // 2 + 1


def test_the_same_without_numpy(monkeypatch):
    bands = [(0.0, 0.1, 1.0, 1.0), (0.16, 0.165, 0.0, 10.0), (0.3, 0.5, 1.0, 2.0)]
    fast = design(bands, 21)
    monkeypatch.setattr(backend, "has_numpy", False)
    slow = design(bands, 21)
    assert fast.converged and slow.converged
    assert list(fast.h) == pytest.approx(list(slow.h), abs=1e-9)


def test_at_random():
    """Diseños cortos con bandas de todo ancho: convergen, y lo que dice cada banda es lo que se mide."""
    rng = random.Random(9)
    for _ in range(40):
        taps, a, g, w = rng.randint(5, 60) | 1, rng.uniform(0.03, 0.3), rng.uniform(0.01, 0.04), 10 ** rng.uniform(-3, -1.2)
        bands = [(0.0, a, 0.0, 5.0), (a + g, a + g + w, 1.0, 1.0), (a + 2 * g + w, 0.5, 0.0, 9.0)]
        r = design(bands, taps)
        assert r.converged, (bands, taps)
        for band, e in zip(r.band_errors, _errors(r.h, bands), strict=True):
            assert band.max_weighted_error == pytest.approx(np.abs(e).max(), rel=0.02, abs=1e-6)
