# SPDX-License-Identifier: MIT
"""«Escuchar»: espectrograma, cambio de f_m, teclas de teléfono, barridos, tonos y WAV."""

from __future__ import annotations

import math
import random
import struct

import numpy as np
import pytest

from academic_core.application import audio_study as S
from academic_core.domain.signals import sound_map as M
from academic_core.domain.signals.audio_wav_io import load_wav_bytes, write_wav_bytes
from academic_core.domain.signals.dtmf import DTMF_KEYPAD
from academic_core.domain.signals.errors import SignalsError
from academic_core.domain.signals.model import Axis, Signal, SignalKind
from academic_core.domain.signals.stft import compute_spectrogram
from academic_core.domain.signals.windows import WindowKind, get_window_samples


def _kpi(s, name):
    return next(k["value"] for k in s.kpi if k["name"] == name)


def _strongest(x, rate):
    X = np.abs(np.fft.rfft(np.asarray(x) * np.hanning(len(x))))
    return X.argmax() * rate / len(x)


# ---- el motor ---- #

@pytest.mark.parametrize("kind", [WindowKind.HANN, WindowKind.RECTANGULAR, WindowKind.BLACKMAN])
def test_the_map_is_the_engines(kind):
    """Mismo espectrograma que ``compute_spectrogram``, que lo hace muestra a muestra, salvo la escala."""
    x = np.random.default_rng(1).normal(0, 1, 1000)
    slow = compute_spectrogram(Signal(kind=SignalKind.DIGITAL, axis=Axis(origin=0.0, step=1 / 8000, count=1000, unit="s"), values=tuple(x.tolist()), fm=8000.0), window_length=128, hop_size=32, window_kind=kind)
    fast = M.sound_map(x, 8000, 128, 32, kind)
    want = np.array(slow.power_db_matrix) + 20 * math.log10(2 / sum(get_window_samples(kind, 128)))
    want[:, [0, -1]] -= 20 * math.log10(2)
    assert np.allclose(fast.level, want, atol=1e-6) and np.allclose(fast.times, slow.time_points_sec) and np.allclose(fast.freqs, slow.freqs_hz)


def test_a_cosine_reads_its_amplitude():
    n = np.arange(2048)
    for F, A in ((0.0, 0.5), (0.125, 0.25), (0.5, 1.0)):
        m = M.sound_map(A * np.cos(2 * np.pi * F * n), 1.0, 256, 64)
        assert m.level[3, round(F * 256)] == pytest.approx(20 * math.log10(A), abs=1e-4) and m.freqs[round(F * 256)] == F


def test_resampling_keeps_what_fits():
    for rate, to in ((8000, 48000), (44100, 48000), (48000, 8000)):
        t, u = np.arange(rate) / rate, np.arange(to) / to
        x = np.cos(2 * np.pi * 440 * t + 1) + (0.5 * np.cos(2 * np.pi * 6000 * t) if rate > to else 0)
        assert np.allclose(M.resample(x, rate, to), np.cos(2 * np.pi * 440 * u + 1), atol=1e-9)     # los 6 kHz no caben en 8000 Hz, y no se pliegan
    assert np.allclose(M.resample([1.0, 2.0], 5, 5), [1, 2])


def test_keys_at_random():
    """120 marcaciones al azar, con ruido y otros niveles, a cuatro f_m. La señal se hace aquí, con las frecuencias de la norma escritas aparte."""
    rows, columns = (697, 770, 852, 941), (1209, 1336, 1477, 1633)
    pad = {c: (rows[i // 4], columns[i % 4]) for i, c in enumerate("123A456B789C*0#D")}
    rng, noise = random.Random(8), np.random.default_rng(8)
    for _ in range(120):
        rate = rng.choice((8000, 11025, 44100, 48000))
        typed = "".join(rng.choice(list(pad)) for _ in range(rng.randint(1, 9)))
        n = np.arange(round(rate * rng.uniform(0.06, 0.15)))
        quiet, twist = np.zeros(round(rate * rng.uniform(0.04, 0.1))), 10 ** (rng.uniform(-4, 4) / 20)
        x = np.concatenate([quiet, *(part for c in typed for part in (np.cos(2 * np.pi * pad[c][0] * n / rate + rng.random()) + twist * np.cos(2 * np.pi * pad[c][1] * n / rate), quiet))]) * rng.choice((0.01, 0.3))
        x = x + noise.normal(0, float(np.sqrt(np.mean(x * x))) / 6, len(x))
        assert "".join(k.key for k in M.find_keys(x, rate)) == typed, (rate, typed)


def test_what_is_not_a_key():
    rng, n = np.random.default_rng(2), np.arange(8000)
    for x in (rng.normal(0, 1, 40000), np.cos(2 * np.pi * 440 * n / 8000), np.cos(2 * np.pi * 697 * n / 8000), np.zeros(8000), np.ones(10)):
        assert M.find_keys(x, 8000) == []
    assert M.find_keys(np.cos(n), 2000) == []                                # a 2000 Hz los agudos no caben


def test_the_engine_refuses():
    for wrong in (lambda: M.sound_map([1.0] * 9, 1, 4, 1), lambda: M.sound_map([1.0] * 9, 1, 16, 1), lambda: M.sound_map([1.0] * 99, 0, 16, 1), lambda: M.sound_map([1.0] * 99, 1, 16, 0)):
        with pytest.raises(SignalsError):
            wrong()


# ---- barridos y tonos ---- #

@pytest.mark.parametrize("example", S.SWEEPS, ids=[e[0] for e in S.SWEEPS])
def test_every_sweep(example):
    s = S.sweep(*example[2:])
    assert not s.error and s.checks and all(c["ok"] for c in s.checks) and not s.notes


def test_sweeps_at_random_go_where_they_should():
    """La raya, contra la frecuencia instantánea de la fase desenrollada de una señal hecha aparte."""
    rng = random.Random(4)
    for _ in range(25):
        a, b, T, rate = rng.randint(50, 9000), rng.randint(50, 9000), rng.choice((1, 2, 3)), rng.choice((6000, 8000, 16000))
        if a == b:
            continue
        s = S.sweep(str(a), str(b), str(T), str(rate), "128")
        assert not s.error and all(c["ok"] for c in s.checks), (a, b, T, rate)
        for t in (0.2 * T, 0.7 * T):
            f = (a + (b - a) * t / T) % rate
            f = min(f, rate - f)
            i = int(np.argmin(np.abs(s.map.times - t)))
            if 0.1 * rate < f < 0.4 * rate:
                assert abs(M.ridge(s.map)[i] - f) < 2 * rate / 128 + abs(b - a) / T * 0.02


def test_the_table_of_a_sweep_that_folds():
    s = S.sweep(*S.SWEEPS[1][2:])
    assert [r[1:] for r in s.table] == [["100 Hz", "100 Hz"], ["4 kHz", "4 kHz"], ["8 kHz", "0 Hz"], ["12 kHz", "4 kHz"]] and _kpi(s, "Se pliega") == "desde 983,2 ms"
    assert _kpi(S.sweep("5000", "9000", "1", "8000"), "Se pliega") == "desde el principio"
    assert "la tabla enseña" in S.sweep("1", "20000", "5", "1000").notes[0]


#: Fuente, frecuencia, f_m y lo que da la solución. Son los de las pruebas que ya había; en ES-60 el enunciado va en F, y aquí se toma f_m = 1000 Hz.
OFFICIAL = [("2023-12-20 Ej1", "6000", "8000", "2 kHz"), ("2021 Problema 3g, F = 0,52", "520", "1000", "480 Hz"), ("2021 Problema 3g, F = 0,66", "660", "1000", "340 Hz"), ("2021 Problema 3g, F = 0,78", "780", "1000", "220 Hz")]


@pytest.mark.parametrize("source,f,fm,official", OFFICIAL, ids=[o[0] for o in OFFICIAL])
def test_official_aliases(source, f, fm, official):
    s = S.tone(f, fm)
    assert _kpi(s, "Suena a") == official
    assert abs(_strongest(s.x, s.rate) - {"kHz": 1000, "Hz": 1}[official.split()[1]] * float(official.split()[0])) <= 1


def test_tones():
    s = S.tone("7000", "8000")
    assert [r[0] for r in s.table[:3]] == ["1 kHz", "7 kHz (la tuya)", "9 kHz"] and s.table[1][1] == "f_m − 1 kHz" and s.checks[0]["ok"]
    assert "dos muestras por periodo" in S.tone("4000", "8000").steps[0]["text"]
    assert "no se oye" in S.tone("8000", "8000").notes[0] and S.moment(S.tone("8000", "8000"), 0.5).peaks[0][0] == "0 Hz"
    assert S.moment(S.tone("4000", "8000"), 0.5).peaks[0][0] == "4 kHz"


# ---- teclas y WAV ---- #

def test_every_dialing():
    assert _kpi(S.keys(*S.KEYS[0][2:]), "Teclas reconocidas") == "934012345" and _kpi(S.keys(*S.KEYS[1][2:]), "Teclas reconocidas") == "112"
    stuck = S.keys(*S.KEYS[2][2:])
    assert _kpi(stuck, "Teclas reconocidas") == "123" and "suenan como una" in stuck.notes[0]
    assert "no se leen todas" in S.keys("12345", "60", "40", "−10", "8000").notes[0]
    everything = S.keys("".join(DTMF_KEYPAD), "80", "50", "", "8000")
    assert not everything.notes and len(everything.table) == 16


def test_a_recording(tmp_path):
    s = S.keys(*S.KEYS[0][2:])
    path = tmp_path / "a.wav"
    path.write_bytes(S.sound(s))
    got = S.recording(str(path))
    assert _kpi(got, "Teclas") == "934012345" and _kpi(got, "f_m") == "48 kHz" and got.before is None
    low = S.recording(str(path), "8000")
    assert _kpi(low, "Teclas") == "934012345" and low.rate == 8000 and "1 de cada 6" in low.steps[0]["text"] and low.before is not None
    assert "la f_m más cercana es 9,6 kHz" in S.recording(str(path), "10000").notes[0]


def test_what_folds_in_a_recording(tmp_path):
    n = np.arange(48000)
    path = tmp_path / "a.wav"
    path.write_bytes(write_wav_bytes((0.5 * np.cos(2 * np.pi * 7000 * n / 48000)).tolist(), sample_rate=48000, normalize=False))
    s = S.recording(str(path), "8000")
    assert _strongest(s.x, s.rate) == pytest.approx(1000, abs=1) and "un 100 % de la energía" in s.steps[0]["text"]


def _wav(channels, bits, values, form=1):
    data = b"".join(values)
    head = struct.pack("<4sI4s4sIHHIIHH4sI", b"RIFF", 36 + len(data), b"WAVE", b"fmt ", 16, form, channels, 8000, 8000 * channels * bits // 8, channels * bits // 8, bits, b"data", len(data))
    return head + data


def test_other_files(tmp_path):
    path = tmp_path / "a.wav"
    tone = [math.cos(2 * math.pi * n / 8) / 2 for n in range(4000)]
    path.write_bytes(_wav(2, 16, [struct.pack("<hh", round(32767 * v), 0) for v in tone]))
    s = S.recording(str(path))
    assert _strongest(s.x, 8000) == 1000 and np.max(np.abs(s.x)) == pytest.approx(0.25, abs=1e-3)       # la media de los dos canales
    path.write_bytes(_wav(1, 24, [round(8388607 * v).to_bytes(3, "little", signed=True) for v in tone]))
    assert _strongest(S.recording(str(path)).x, 8000) == 1000
    for spoilt, said in ((b"", "no es un WAV"), (b"RIFFxxxxWAVE", "no es un WAV"), (b"\x00" * 200, "no es un WAV"), (_wav(1, 32, [struct.pack("<f", v) for v in tone], 3), "no es un WAV"),
                         (_wav(1, 16, []), "no tiene sonido"), (_wav(1, 16, [b"\x00\x00"] * 900), "en silencio"), (_wav(1, 16, [b"\x10\x20"] * 100), "ventana más corta")):
        path.write_bytes(spoilt)
        assert said in S.recording(str(path)).error, said
    path.write_bytes(_wav(1, 16, [struct.pack("<h", round(32767 * v)) for v in tone * 70]))
    long = S.recording(str(path))
    assert len(long.x) == 30 * 8000 and "los primeros 30 s" in long.notes[0]
    assert "f_m va de" in S.recording(str(path), "9000").error
    assert "Elige un archivo" in S.recording("").error and "abrir" in S.recording(str(tmp_path / "no.wav")).error and S.recording(str(tmp_path)).error


@pytest.mark.parametrize("call,said", [
    (lambda: S.sweep("100", "100", "1", "8000"), "eso es un tono"),
    (lambda: S.sweep("", "100", "1", "8000"), "Falta"),
    (lambda: S.sweep("100", "30000", "1", "8000"), "va de 1 a"),
    (lambda: S.sweep("100", "200", "99", "8000"), "0,05 a 30 s"),
    (lambda: S.tone("x", "8000"), "número positivo"),
    (lambda: S.tone("100", "100", "4096"), "ventana más corta"),
    (lambda: S.keys("", "80", "60", "", "8000"), "Escribe las teclas"),
    (lambda: S.keys("12Z", "80", "60", "", "8000"), "«Z»"),
    (lambda: S.keys("1" * 41, "80", "60", "", "8000"), "40 teclas"),
    (lambda: S.keys("1" * 40, "2000", "60", "", "8000"), "más de 30 s"),
    (lambda: S.keys("1", "80", "60", "99", "8000"), "−20 a 80"),
    (lambda: S.keys("1", "80", "60", "", "2000"), "f_m va de"),
])
def test_what_it_refuses(call, said):
    s = call()
    assert said in s.error and s.map is None


# ---- lo que se ve y se oye ---- #

def test_the_picture_and_the_moment():
    s = S.sweep(*S.SWEEPS[1][2:])
    p = S.picture(s)
    assert p.shape == (129, len(s.map.times)) and p.max() == 0
    column = p.shape[1] // 10
    assert abs((128 - p[:, column].argmax()) * s.map.freqs[1] - (100 + 3966.7 * s.map.times[column])) < 40    # arriba, lo agudo
    assert S.picture(S.sweep("100", "3900", "2", "8000", "4096")).shape[0] == S.ROWS
    for share, f in ((0.0, 0), (1.0, 4000)):
        assert S.moment(s, share).line.x[-1] == 4000 and S.moment(s, share).peaks
    two = S.moment(S.keys("5", "500", "0", "", "8000"), 0.5)
    assert [round(float(f.split()[0].replace(",", ".")) * (1000 if "kHz" in f else 1)) for f, _l in sorted(two.peaks)] == [pytest.approx(1336, abs=2), pytest.approx(770, abs=2)]


def test_the_sound_is_the_sampled_one():
    s = S.tone("7000", "8000")
    for before, f in ((False, 1000), (True, 7000)):
        x, rate = load_wav_bytes(S.sound(s, before))
        assert rate == 48000 and _strongest(x, rate) == pytest.approx(f, abs=1) and max(map(abs, x)) == pytest.approx(0.6, abs=0.02)
    assert S.sound(S.Study()) == b"" and S.sound(S.keys("1", "80", "0", "", "8000"), True) == b""


def test_the_code_runs():
    for s in (S.sweep(*S.SWEEPS[0][2:]), S.tone(*S.TONES[1][2:]), S.keys(*S.KEYS[0][2:])):
        space: dict = {}
        exec(s.code.split("\nfrom scipy")[0], space)
        assert len(space["x"]) == len(s.x) and np.allclose(space["x"] / np.max(np.abs(space["x"])), s.x / np.max(np.abs(s.x)), atol=1e-9)
