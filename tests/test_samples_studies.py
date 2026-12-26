# SPDX-License-Identifier: MIT
"""Los cinco estudios de «Procesar muestras» y sus motores. Oráculo principal: SciPy (ventanas, ``upfirdn``, ``welch``, ``correlate``)."""

from __future__ import annotations

import math

import numpy as np
import pytest
from scipy import signal as sg

from academic_core.application import noise_spectrum_study as NS
from academic_core.application import pulse_detection_study as PD
from academic_core.application import quantization_study as QS
from academic_core.application import rate_change_study as RS
from academic_core.application import window_study as WS
from academic_core.domain.signals import pcm as P
from academic_core.domain.signals import pulse_compression as C
from academic_core.domain.signals import rate_change as R
from academic_core.domain.signals import window_measure as W
from academic_core.domain.signals.model import Axis, Signal, SignalKind
from academic_core.domain.signals.welch import estimate_psd_welch


def kpi(s, name):
    return next(k["value"] for k in s.kpi if k["name"] == name)


# ---------------------------------------------------------------- cuantificar

@pytest.mark.parametrize("law", [k for k, _n in P.LAWS])
def test_the_laws(law):
    x = np.linspace(-1, 1, 2001)
    y = P.compress(x, law)
    assert np.allclose(P.expand(y, law), x, atol=1e-12) and np.all(np.diff(y) > 0) and abs(y[-1] - 1) < 1e-12
    away = (np.abs(x) > 0.02) & (np.abs(x) < 0.99)                          # en el centro la rejilla es gruesa para la derivada
    assert np.allclose(np.gradient(y, x)[away], P.slope(x, law)[away], rtol=0.01)
    for bits in (1, 3, 8):
        c = P.quantize(x * 1.2, bits, -1, 1, law)
        assert c.index.min() == 0 and c.index.max() == 2 ** bits - 1 and np.all(np.diff(c.index) >= 0)
        assert c.clipped == np.sum(np.abs(x * 1.2) > 1)
        assert len(set(np.round(P.quantize(P.expand(np.linspace(-1, 1, 4001), law), bits, -1, 1, law).values, 14))) == 2 ** bits


def test_the_codes_by_hand():
    c = P.quantize(np.array([-1, -0.51, -0.01, 0.0, 0.3, 0.99, 1]), 2, -1, 1, "rise")
    assert c.index.tolist() == [0, 0, 1, 2, 2, 3, 3] and np.allclose(c.values, [-0.75, -0.75, -0.25, 0.25, 0.25, 0.75, 0.75]) and c.step == 0.5
    c = P.quantize(np.array([-1, -0.26, -0.24, 0.0, 0.3, 0.74, 1]), 2, -1, 1, "tread")
    assert np.allclose(c.values, [-1, -0.5, 0, 0, 0.5, 0.5, 0.5])
    assert np.allclose(P.quantize(np.array([0.1, 4.9]), 1, 0, 5).values, [1.25, 3.75])
    for bits, low, high, law in ((0, -1, 1, "rise"), (25, -1, 1, "rise"), (4, 1, 1, "rise"), (4, -1, 1, "x")):
        with pytest.raises(Exception, match="."):
            P.quantize(np.zeros(2), bits, low, high, law)


def test_the_sqnr_of_the_books():
    """6,02·B + 1,76 con un tono a fondo; y en la ley µ, la fórmula cerrada para señal uniforme, que el motor no usa."""
    for bits in (8, 12, 16):
        s = QS.study("rise", "tone", str(bits), "1", "1", "8000")
        assert float(kpi(s, "SQNR medida").split()[0].replace(",", ".")) == pytest.approx(6.0206 * bits + 1.761, abs=0.5)
    x = np.random.default_rng(3).uniform(-0.3, 0.3, 200000)
    c = P.quantize(x, 8, -1, 1, "mu")
    ex, ex2, mu = 0.15, 0.03, 255
    noise = (2 / 256) ** 2 / 12 * (math.log(256) / mu) ** 2 * (1 + 2 * mu * ex + mu ** 2 * ex2)
    assert c.predicted == pytest.approx(noise, rel=0.01) and np.mean((c.values - x) ** 2) == pytest.approx(noise, rel=0.03)


def test_quantization_notes():
    assert any("Satura" in n for n in QS.study("rise", "tone", "8", "1", "1,2", "1").notes)
    assert any("dither" in n for n in QS.study("rise", "tone", "4", "1", "0,1", "1").notes)
    s = QS.study("a", "gauss", "8", "1", "0,02", "8000")
    assert "gana 18,8" in next(r["text"] for r in s.steps if r["title"] == "Frente al uniforme")


# ---------------------------------------------------------------- cambiar fm

@pytest.mark.parametrize("a, b, keep, atten", [(44100, 48000, 20000, 60), (48000, 44100, 20000, 60), (48000, 8000, 3400, 80), (8000, 48000, 3400, 40), (3, 2, 0.8, 100), (10, 25, 4, 22)])
def test_resampling_against_upfirdn(a, b, keep, atten):
    L, M = R.ratio(a, b)
    assert L / M == pytest.approx(b / a) and math.gcd(L, M) == 1
    c = R.design(a, L, M, keep, atten)
    x = np.random.default_rng(1).normal(size=700)
    y, d = R.resample(x, c), (len(c.h) - 1) // 2
    full = sg.fftconvolve(np.kron(x, np.eye(1, L)[0]), c.h)[d::M][:len(y)]
    assert np.max(np.abs(y - full)) < 1e-10 and len(y) == math.ceil(700 * L / M)
    if d % M == 0:
        assert np.allclose(y, sg.upfirdn(c.h, x, L, M)[d // M:][:len(y)], atol=1e-10)
    f, G = c.spectrum()
    assert 20 * math.log10(G[f >= c.stop].max()) <= -atten and np.all(np.abs(G[f <= keep] - 1) <= 10 ** (-atten / 20))
    w, H = sg.freqz(c.h, worN=512, fs=c.fast)
    assert np.allclose(np.abs(H) / L, c.gain(w), atol=1e-9)


def test_where_tones_fold():
    assert [R.folded(f, 8000) for f in (1000, 5000, 9000, 8000, 4000)] == [1000, 3000, 1000, 0, 4000]
    s = RS.study("48000", "8000", "3400", "60", "1000; 5000; 3700")
    assert s.table[1][1] == "3 kHz (alias)" and s.table[1][2] == "se quita" and s.table[2][2] == "a medias" and s.notes


@pytest.mark.parametrize("args, text", [(("1", "1", "0,1", "60", ""), "iguales"), (("8000", "4000", "2000", "60", ""), "mitad"), (("8000", "8000,1", "10", "60", ""), "cociente"), (("44100", "48000", "22000", "100", ""), "coeficientes"), (("8000", "4000", "1000", "60", "5000"), "Cada tono"), (("", "4000", "1000", "60", ""), "Falta")])
def test_wrong_rates(args, text):
    assert text in RS.study(*args).error


# ---------------------------------------------------------------- ventanas

def test_windows_against_scipy():
    for L in (16, 63, 256):
        for name, ref in {"rect": np.ones(L), "hann": sg.windows.hann(L), "hamming": sg.windows.hamming(L), "blackman": sg.windows.blackman(L), "harris": sg.windows.blackmanharris(L), "flattop": sg.windows.flattop(L), "kaiser": sg.windows.kaiser(L, 7.0)}.items():
            assert np.allclose(W.window(name, L, 7.0), ref, atol=1e-8), name


def test_what_is_measured_is_what_the_books_say():
    """Harris (1978): lóbulo lateral, ancho de ruido, pérdida entre bins y ancho a −3 dB."""
    for name, side, noise, scallop, half in (("rect", 13, 1.0, 3.92, 0.89), ("triangular", 27, 1.33, 1.82, 1.28), ("hann", 32, 1.50, 1.42, 1.44), ("hamming", 43, 1.36, 1.78, 1.30), ("blackman", 58, 1.73, 1.10, 1.68), ("harris", 92, 2.00, 0.83, 1.90)):
        m = W.measure(W.window(name, 1024))
        assert m.side == pytest.approx(side, abs=0.7) and m.noise == pytest.approx(noise, abs=0.012) and m.scallop == pytest.approx(scallop, abs=0.05) and m.half == pytest.approx(half, abs=0.04), name


def test_two_tones():
    s = WS.study("rect", "256", "8000", "1000", "1250", "60", "")
    assert kpi(s, "¿Se ven los dos?") == "No" and "Blackman" in s.notes[0]
    s = WS.study("hann", "256", "8000", "1000", "1005", "0", "")
    assert "ninguna ventana" in s.notes[0] and "Rectangular" in s.notes[0]
    assert WS.study("hann", "64", "1", "0,2", "0,2", "0", "").error == "Las dos frecuencias son iguales"
    assert "8 a 4096" in WS.study("hann", "4", "1", "0,2", "0,3", "0", "").error


# ---------------------------------------------------------------- densidad espectral

def _signal(x, fm=1000.0):
    return Signal(kind=SignalKind.DIGITAL, axis=Axis(origin=0.0, step=1.0, count=len(x), unit="samples"), values=tuple(map(float, x)), fm=fm, name="x")


def test_welch_against_scipy_and_the_power_of_a_level():
    x = np.random.default_rng(5).normal(size=4000) + 2.0
    r = estimate_psd_welch(_signal(x), 256, 0.5)
    f, p = sg.welch(x, 1000.0, sg.windows.hann(256), 256, 128, detrend=False)
    assert np.allclose(r.freqs_hz, f) and np.allclose(r.psd_v2_per_hz, p)
    level = estimate_psd_welch(_signal(np.full(1024, 3.0)), 256, 0.5)
    assert level.integrated_power == pytest.approx(9.0, rel=1e-9)              # antes perdía un tercio


def test_the_averages_against_many_runs():
    """La dispersión prevista, contra la de 400 estimaciones independientes."""
    w = sg.windows.hann(64)
    for hop in (64, 32, 16):
        n = 64 + 15 * hop
        rng = np.random.default_rng(hop)
        v = [np.mean([abs(np.fft.rfft(x[i:i + 64] * w)[10]) ** 2 for i in range(0, n - 63, hop)]) for x in rng.normal(size=(400, n))]
        assert np.std(v) / np.mean(v) == pytest.approx(1 / math.sqrt(NS._averages(w, hop, 16)), rel=0.12)


@pytest.mark.parametrize("args, text", [(("hann", "1", "100", "200", "0", "", "", "1"), "más largo"), (("hann", "1", "100", "50", "95", "", "", "1"), "solape"), (("hann", "1", "100", "50", "0", "", "", "0"), "ni tono ni ruido"), (("x", "1", "100", "50", "0", "", "", "1"), "ventana")])
def test_wrong_spectra(args, text):
    assert text in NS.study(*args).error


# ---------------------------------------------------------------- detectar un eco

def test_the_codes_of_the_pulses():
    m = np.array(C._mls())
    assert len(m) == 31 and abs(m.sum()) == 1 and [int(np.dot(m, np.roll(m, k))) for k in range(1, 31)] == [-1] * 30
    b = C.pulse("barker", 13)
    r = np.correlate(b, b, "full")
    assert r[12] == 13 and np.max(np.abs(np.delete(r, 12))) == 1
    assert C.measure(b).side == pytest.approx(20 * math.log10(13)) and C.measure(np.ones(20)).width == pytest.approx(20)
    y = np.random.default_rng(1).normal(size=300)
    assert np.allclose(C.correlate(y, b), sg.correlate(y, b, "valid"))


def test_the_hits_against_the_theory():
    """Los dos extremos: sin ruido acierta siempre, y con todo ruido, lo que tocaría al azar."""
    s = C.pulse("barker", 13)
    assert C.hits(s, 100, 300, 1e-6, 1) == (1.0, 1.0)
    good, _bare = C.hits(s, 100, 300, 1e3, 1, runs=2000)
    assert good == pytest.approx(3 / 288, abs=0.012)                          # al azar entre las 288 posiciones


def test_the_distance():
    s = PD.study("barker", "26", "10000000", "3000", "300000000", "10")
    assert kpi(s, "Distancia medida") == "3 km" and kpi(s, "Resolución") == "30 m" and kpi(s, "Señal a ruido en el pico") == "24,15 dB"
    assert "60 000" in PD.study("barker", "26", "10000000", "1000000", "300000000", "0").error
    assert any("antes de terminar" in n for n in PD.study("rect", "100", "10000000", "150", "300000000", "20").notes)


@pytest.mark.parametrize("module", [QS, RS, WS, NS, PD])
def test_the_examples(module):
    assert "PySide6" not in open(module.__file__, encoding="utf-8").read()
    for _id, _name, *args in module.EXAMPLES:
        s = module.study(*args)
        assert s.error == "" and s.checks and all(c["ok"] for c in s.checks) and s.figures and s.steps and s.table
        assert all(len(r) == len(s.heads) for r in s.table)
