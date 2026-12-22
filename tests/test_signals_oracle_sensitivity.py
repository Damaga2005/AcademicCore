"""Pruebas nacidas del análisis de mutaciones (2026-12-22): cada una detecta una alteración que ningún test
anterior veía.  Los valores esperados se obtienen aparte del motor (numpy, scipy o a mano)."""

import cmath
import math

import pytest

np = pytest.importorskip("numpy")
signal = pytest.importorskip("scipy.signal")

from academic_core.domain.signals import adaptive_filtering as AF
from academic_core.domain.signals.advanced_constellations import (constellation_decision_boundaries,
                                                                  generate_apsk16_points)
from academic_core.domain.signals.audio_filtering import AudioFilterEngine as Audio
from academic_core.domain.signals.audio_synthesis import AcousticAliasingEngine as Alias, AudioSynthesizer as Synth
from academic_core.domain.signals.audio_wav_io import load_wav_file, save_wav_file, write_wav_bytes
from academic_core.domain.signals.backend import BackendAdapter
from academic_core.domain.signals.biquad_sos import BiquadCascade
from academic_core.domain.signals.block_codes import block_deinterleave, block_interleave


def test_adaptive_defaults_step_and_metrics():
    rng = np.random.default_rng(5)
    x = list(rng.normal(size=60))
    d = list(signal.lfilter([0.5, -0.3], [1.0], x))

    def nlms(u, target, mu):  # NLMS escrito aquí, muestra a muestra
        w, buf, err = [0.0, 0.0], [0.0, 0.0], []
        for ui, di in zip(u, target):
            buf = [ui, buf[0]]
            e = di - (w[0] * buf[0] + w[1] * buf[1])
            g = mu / (buf[0] ** 2 + buf[1] ** 2 + 1e-12)
            w = [w[0] + g * e * buf[0], w[1] + g * e * buf[1]]
            err.append(e)
        return err

    assert list(AF.adaptive_system_identification(x, d, 2).error) == pytest.approx(nlms(x, d, 0.2), abs=1e-12)
    assert list(AF.adaptive_noise_cancellation(d, x, 2).error) == pytest.approx(nlms(x, d, 0.2), abs=1e-12)
    assert AF.coefficient_misalignment([1.0, 1.0], [1.0, 3.0]) == pytest.approx(4.0 / 10.0)
    assert AF.learning_curve_mse([1.0, 3.0, 1.0, 1.0], window=2) == pytest.approx([1.0, 5.0, 5.0, 1.0])


def test_apsk_inner_ring_and_rectangular_boundaries():
    inner = generate_apsk16_points()[:4]
    assert [math.atan2(p.q, p.i) for p in inner] == pytest.approx(
        [math.pi / 4, 3 * math.pi / 4, -3 * math.pi / 4, -math.pi / 4])
    grid = [("", i, q) for i in (-3.0, -1.0, 1.0, 3.0) for q in (-1.0, 1.0)]
    kind, i_cuts, q_cuts = constellation_decision_boundaries(grid)
    assert kind == "grid" and list(i_cuts) == [-2.0, 0.0, 2.0] and list(q_cuts) == [0.0]


@pytest.mark.parametrize("fc,q", [(500.0, 0.5), (1200.0, 4.0)])
def test_rbj_coefficients_match_the_cookbook(fc, q):
    fs = 8000.0
    w0 = 2 * math.pi * fc / fs
    a = math.sin(w0) / (2 * q)
    den = [1 + a, -2 * math.cos(w0), 1 - a]
    books = {Audio.design_lowpass_biquad: [(1 - math.cos(w0)) / 2, 1 - math.cos(w0), (1 - math.cos(w0)) / 2],
             Audio.design_bandpass_biquad: [a, 0.0, -a]}
    for design, num in books.items():
        s = design(fc, fs, q)
        assert [s.b0, s.b1, s.b2] == pytest.approx([v / den[0] for v in num])
        assert [s.a1, s.a2] == pytest.approx([den[1] / den[0], den[2] / den[0]])


def test_generators_sample_by_sample():
    n = np.arange(80)
    fs = 8000
    sine = Synth.generate_sine(freq=300.0, duration_s=0.01, sample_rate=fs, amplitude=0.5, phase_rad=0.7)
    assert sine == pytest.approx(list(0.5 * np.sin(2 * np.pi * 300 * n / fs + 0.7)), abs=1e-12)
    multi = Synth.generate_multitone([300.0, 700.0], duration_s=0.01, sample_rate=fs, amplitude=0.6)
    ref = 0.3 * (np.sin(2 * np.pi * 300 * n / fs) + np.sin(2 * np.pi * 700 * n / fs))
    assert multi == pytest.approx(list(ref), abs=1e-12)
    chirp = Synth.generate_chirp(100.0, 800.0, duration_s=0.01, sample_rate=fs, amplitude=1.0, method="logarithmic")
    t = n / fs
    k = 8.0 ** (1 / 0.01)
    ref = np.sin(2 * np.pi * 100 * (k ** t - 1) / math.log(k))
    assert chirp == pytest.approx(list(ref), abs=1e-9)


def test_alias_frequencies_by_hand():
    aliases, dominant = Alias.calculate_aliases(7000.0, 8000.0, max_order=1)
    assert dominant == pytest.approx(1000.0) and aliases == pytest.approx([1000.0])
    aliases, dominant = Alias.calculate_aliases(2500.0, 8000.0, max_order=2)
    assert dominant == pytest.approx(2500.0) and aliases == pytest.approx([2500.0])
    res = Alias.simulate_aliasing(f0=700.0, fs_decimated=1000, fs_nominal=8000, duration_s=0.02)
    assert len(res.original_samples) == 160 and len(res.aliased_playback_samples) == 160


def test_default_sample_rate_is_cd(tmp_path):
    path = tmp_path / "a.wav"
    save_wav_file(path, [0.0, 0.25])
    assert load_wav_file(path)[1] == 44100
    assert write_wav_bytes([0.0])[24:28] == (44100).to_bytes(4, "little")


def test_backend_against_numpy():
    backend = BackendAdapter()
    for data in ([1.0, 2.0, 3.0, 4.0, 5.0], [1.0, 2.0, 3.0, 4.0]):
        assert list(backend.fftshift(data)) == list(np.fft.fftshift(data))
        assert list(backend.ifftshift(data)) == list(np.fft.ifftshift(data))
    assert list(backend.fft([1.0, 2.0, 3.0], n=8)) == pytest.approx(list(np.fft.fft([1.0, 2.0, 3.0], 8)))
    assert list(backend.ifft([1.0, 2.0, 3.0], n=8)) == pytest.approx(list(np.fft.ifft([1.0, 2.0, 3.0], 8)))
    phase = [0.0, 3.0, -3.0, -0.2, 3.1, -3.1]
    assert list(backend.unwrap(phase)) == pytest.approx(list(np.unwrap(phase)))


def test_backend_without_numpy_matches_numpy(monkeypatch):
    backend = BackendAdapter()
    monkeypatch.setattr(type(backend), "has_numpy", False, raising=False)
    monkeypatch.setattr(backend, "has_numpy", False, raising=False)
    for data in ([1.0, 2.0, 3.0, 4.0, 5.0], [1.0, 2.0, 3.0, 4.0]):
        assert list(backend.fftshift(data)) == list(np.fft.fftshift(data))
        assert list(backend.ifftshift(data)) == list(np.fft.ifftshift(data))
    assert list(backend.fft([1.0, 2.0, 3.0], n=8)) == pytest.approx(list(np.fft.fft([1.0, 2.0, 3.0], 8)))
    assert list(backend.ifft([1.0, 2.0, 3.0], n=8)) == pytest.approx(list(np.fft.ifft([1.0, 2.0, 3.0], 8)))
    phase = [0.0, 3.0, -3.0, -0.2, 3.1, -3.1]
    assert list(backend.unwrap(phase)) == pytest.approx(list(np.unwrap(phase)))


def test_cascade_normalises_by_a0_and_converts_frequency():
    cascade = BiquadCascade.from_tf(b=[2.0, 1.0], a=[2.0, -1.0], fm_hz=1000.0)
    w = np.linspace(0.1, 3.0, 9)
    _, ref = signal.freqz([2.0, 1.0], [2.0, -1.0], worN=w)
    impulse = [1.0] + [0.0] * 31
    assert cascade.filter(impulse) == pytest.approx(list(signal.lfilter([2.0, 1.0], [2.0, -1.0], impulse)))
    f_norm, mags, _ = cascade.frequency_response(5)[:3]
    _, ref = signal.freqz([2.0, 1.0], [2.0, -1.0], worN=2 * np.pi * np.array(f_norm))
    assert np.abs(np.array(mags)) == pytest.approx(np.abs(ref)) or mags == pytest.approx(
        list(20 * np.log10(np.abs(ref))), abs=1e-6)
    f_norm, delays, _ = cascade.group_delay(5)
    _, ref_delay = signal.group_delay(([2.0, 1.0], [2.0, -1.0]), w=2 * np.pi * np.array(f_norm))
    assert list(delays) == pytest.approx(list(ref_delay), abs=1e-6)


def test_block_interleaver_is_row_in_column_out():
    bits = [1, 0, 1, 1, 0, 0]
    out = list(block_interleave(bits, 2, 3))
    assert out == [1, 1, 0, 0, 1, 0]
    assert list(block_deinterleave(out, 2, 3)) == bits
