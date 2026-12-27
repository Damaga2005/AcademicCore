# SPDX-License-Identifier: MIT
"""UI-10: muestreo, modulación y FDM. Reparto de bandas, tonos, bandas muestreadas y turnos."""

from __future__ import annotations

import math
import random
import time
from fractions import Fraction as Fr

import numpy as np
import pytest

from academic_core.application import listen
from academic_core.application import multiplex_study as M
from academic_core.application import sampling_study as S
from academic_core.domain.signals import band_plan as B
from academic_core.domain.signals import sampling_rules as R
from academic_core.domain.signals.audio_wav_io import load_wav_bytes


def _kpi(s) -> dict[str, str]:
    assert s.error == "", s.error
    return {k["name"]: k["value"] for k in s.kpi}


def _text(rows, title: str) -> str:
    return next(r["text"] for r in rows if r["title"].startswith(title))


def _rows(*rows):
    return tuple((str(b), kind, carrier, level) for b, kind, carrier, level in rows)


# --- Problemas con solución oficial (regla 11): se escribe el enunciado y se compara lo que dice la pantalla -----------------

def test_official_upc_2024_12_18_fdm():
    """UPC, 2.º parcial 18-12-2024, ej. 1.2: x1 en banda base, x2 con F2 = 1/4 y x3 con cos(πn), de 15 kHz: f_m ≥ 120 kHz."""
    three = _rows((15, "base", "", ""), (15, "dsb", "F = 1/4", ""), (15, "half", "", ""))
    assert _kpi(M.study(three, "120"))["f_m mínima"] == "120 kHz"


def test_official_upc_2024_12_18_recover_and_dft():
    """Ej. 1.5 a 1.7: f_m = 80 kHz limitando a 8 kHz, tonos de 4 y 9 kHz, N = 10000, L = 100 y A, B, C = 6, 4, 2.

    La figura del enunciado da |Y[500]| = 300, |Y[2000]| = |Y[3000]| = |Y[4500]| = 100; F_p = 0,1, F_a = 0,15. El factor 2/B oficial
    es la ganancia 2 más deshacer la amplitud de ese tono."""
    three = _rows((15, "base", "", 6), (15, "dsb", "F = 1/4", 4), (15, "half", "", 2))
    s = M.study(tuple(tuple(map(str, r)) for r in three), "80", "", "8", "4; 9", "10000", "100", "kHz", 1)
    peaks = {r[2]: r[4] for r in s.tones}
    assert {k: peaks[k] for k in ("500", "2000", "3000", "4500", "5500", "7000", "8000", "9500")} == {"500": "300", "2000": "100", "3000": "100", "4500": "100", "5500": "100", "7000": "100", "8000": "100", "9500": "300"}
    assert _text(s.recover, "Devolverla") == "Multiplicar por cos(2π·0,25·n)."
    assert "F = 0,1)" in _text(s.recover, "Paso bajo") and "F = 0,15)" in _text(s.recover, "Paso bajo") and _text(s.recover, "Ganancia").startswith("2:")


def test_official_upc_2025_12_23_fdm():
    """UPC, 2.º parcial 23-12-2025, ej. 1.3 y 1.6: tres señales de 10 kHz, f_m ≥ 80 kHz; con f_m = 50 y B = 5, N = 2000, L = 250 y
    amplitudes 2, 4, 3, la figura da |Y[120]| = 254,007, |Y[620]| = 255,024 y |Y[1120]| = 379,005."""
    three = (("10", "base", "", "2"), ("10", "dsb", "F = 1/4", "4"), ("10", "half", "", "3"))
    s = M.study(three, "50", "", "5", "3; 6", "2000", "250")
    assert _kpi(M.study(three, "80"))["f_m mínima"] == "80 kHz"
    peaks = {}
    exec(s.code.replace("print(k, round(Y[k], 3))", "peaks[k] = round(float(Y[k]), 3)"), {"peaks": peaks})
    assert (peaks[120], peaks[620], peaks[1120]) == (254.007, 255.024, 379.005)
    assert {r[2]: r[4] for r in s.tones}["120"] == "254"


def test_official_upc_2025_01_09_fdm():
    """UPC, final 9-1-2025, ej. 3.4: dos señales de 20 kHz moduladas, f1 ≥ B y f2 ≥ 3B: f_m ≥ 120 kHz, con f2 en f_m/2."""
    s = M.study(_rows((20, "dsb", "20", "1"), (20, "dsb", "60", "1")), "120")
    assert _kpi(s)["f_m mínima"] == "120 kHz" and s.good and "desde 160 kHz valen todas" in _text(s.steps, "f_m mínima")
    free = M.study(_rows((20, "dsb", "", "1"), (20, "dsb", "", "1")), "160")
    assert "f_m = 120 kHz" in _text(free.steps, "Se puede apretar")


def test_official_two_tones_and_folding():
    """UPC 2023: 2cos(2π2000t) + cos(2π6000t) a 16 kHz da F = 1/8 y 3/8; a 8 kHz, x[n] = 3cos(2πn/4).
    Problema 3 (2021): F = 0,52, 0,66 y 0,78 se ven en 0,48, 0,34 y 0,22."""
    text = "2cos(2π·2000t) + cos(2π·6000t)"
    assert [r[1] for r in S.tones(text, "16000", "Hz").table] == ["0,125", "0,375"] and S.tones(text, "16000", "Hz").good
    assert _text(S.tones(text, "8000", "Hz").steps, "Entre 0").endswith("x[n] = 3·cos(2π·0,25·n).")
    assert [r[2] for r in S.tones(*S.TONES[1][2:]).table] == ["0,48", "0,34", "0,22"]


def test_official_reconstruction_with_triangles():
    """UPC, final 2022, ej. 2: D/A con triángulos, T = 0,1 ms y B = 4 kHz: hay que compensar 4,84 dB en 4 kHz y cortar en 6 kHz.
    UPC 21-12-2021, ej. 2: B = 4 kHz pide T ≤ 31,25 µs con el pulso de periodo 4T, es decir f_m = 1/(4T) ≥ 8 kHz."""
    s = S.band("0", "4", "10", "kHz", "line")
    assert "4,84 dB" in _text(s.back, "Filtro de reconstrucción") and "6 kHz" in _text(s.back, "Filtro de reconstrucción")
    assert "2,42 dB" in _text(S.band("0", "4", "10", "kHz", "hold").back, "Filtro de reconstrucción")
    assert _kpi(S.band("0", "4"))["f_m mínima"] == "8 kHz"


def test_official_tdm():
    """UPC, control 23-05-2018, ej. 1c/f: N señales de banda B: T_m ≤ 1/(2B), D = T_m/N y f_m = N/T_m."""
    k = _kpi(S.turns("4", "4"))
    assert (k["Trama"], k["Cada ranura"], k["Muestras en la línea"]) == ("125 µs", "31,25 µs", "32 kHz")


def test_e1_frame():
    """La trama E1 (UIT-T G.704): 32 ranuras de 8 bits a 8 kHz son 2048 kbit/s."""
    assert _kpi(S.turns("30", "4", "8", "8", "2"))["Velocidad"] == "2048 kbit/s"


# --- El reparto ----------------------------------------------------------------------------------------------------------

def _hits(channels, carriers, fm: float, points: int = 1201) -> bool:
    """¿Coinciden dos copias en algún punto? Sin intervalos: se pregunta en cada frecuencia."""
    for i in range(points):
        f = fm * (-0.5 + (i + 0.5) / points)
        n = 0
        for c, a in zip(channels, map(float, carriers), strict=True):
            w = float(c.B)
            for k in range(-6, 7):
                v = f - k * fm
                n += {"base": lambda v=v, w=w: abs(v) < w, "half": lambda v=v, w=w, a=a: abs(v - a) < w,
                      "dsb": lambda v=v, w=w, a=a: (abs(v - a) < w) + (abs(v + a) < w), "am": lambda v=v, w=w, a=a: (abs(v - a) < w) + (abs(v + a) < w),
                      "usb": lambda v=v, w=w, a=a: (0 < v - a < w) + (0 < -v - a < w), "lsb": lambda v=v, w=w, a=a: (0 < a - v < w) + (0 < a + v < w)}["half" if c.kind in ("dsb", "am") and 2 * a == fm else c.kind]()
        if n > 1:
            return True
    return False


def _some(rng: random.Random):
    kinds = rng.sample(["base", "half", "dsb", "dsb", "am", "usb", "lsb"], rng.randint(1, 4))
    out = []
    for k in kinds:
        b, at = Fr(rng.randint(1, 8)), None
        if k in B.MOVED and rng.random() < 0.4:
            at = b + rng.randint(0, 25)
        out.append(B.Channel(b, k, at))
    return tuple(out)


@pytest.mark.parametrize("seed", range(60))
def test_least_rate_against_a_search(seed):
    """La f_m mínima, contra probar todas las múltiplos de 1/4: ninguna menor vale y ella sí."""
    rng = random.Random(seed)
    channels, guard = _some(rng), Fr(rng.choice([0, 0, 1]))
    least = B.least_rate(channels, guard)
    grid = [Fr(k, 4) for k in range(1, 700)]
    first = next((f for f in grid if B.works(channels, f, guard)), None)
    if least is None:
        assert first is None
        return
    p = B.plan(channels, least, guard)
    assert p.placed and not _hits(channels, p.carriers, float(least))
    assert first is None or least <= first < least + Fr(1, 4) or not any(least <= f < first and f - least < Fr(1, 4) for f in grid)
    assert not B.works(channels, least * Fr(9999, 10000), guard)


@pytest.mark.parametrize("seed", range(60))
def test_overlaps_against_counting(seed):
    rng = random.Random(1000 + seed)
    channels, fm = _some(rng), Fr(rng.randint(40, 90))
    if any(c.carrier is not None and c.carrier > fm / 2 for c in channels):
        return
    p = B.plan(channels, fm)
    wide = [o for o in p.overlaps if o.hi - o.lo > fm / 500]                # más estrechos se escapan entre punto y punto
    assert _hits(channels, p.carriers, float(fm)) == bool(wide) or p.overlaps and not wide


@pytest.mark.parametrize("seed", range(40))
def test_demodulation_with_samples(seed):
    """Con la portadora, la ganancia y el filtro que da la pantalla, la señal sale igual que entró."""
    rng = random.Random(seed)
    N = 1200
    kinds = rng.sample(["base", "dsb", "usb", "lsb", "half", "am"], 3)
    channels = tuple(B.Channel(Fr(rng.randint(3, 6) * 10), k) for k in kinds)
    fm = Fr(N)
    p = B.plan(channels, fm, Fr(6))
    assert p.placed and not p.overlaps
    n = np.arange(N)
    given, y = [], np.zeros(N)
    for c, a in zip(channels, p.carriers, strict=True):
        tones = [(rng.uniform(0.5, 2), k, rng.uniform(-3, 3)) for k in rng.sample(range(1, int(c.B)), 2)]
        x = sum(A * np.cos(2 * np.pi * k * n / N + f) for A, k, f in tones)
        given.append(x)
        at = float(a)
        if c.kind in ("usb", "lsb"):
            up = 1 if c.kind == "usb" else -1
            y += sum(A / 2 * np.cos(2 * np.pi * (at + up * k) * n / N + up * f) for A, k, f in tones)
        else:
            y += {"base": x, "half": x * np.cos(np.pi * n), "dsb": x * np.cos(2 * np.pi * at * n / N), "am": (1 + x) * np.cos(2 * np.pi * at * n / N)}[c.kind]

    def only(v, lo, hi):
        V, f = np.fft.fft(v), np.abs(np.fft.fftfreq(N, 1 / N))
        return np.fft.ifft(np.where((f >= lo) & (f <= hi), V, 0)).real
    for i, (c, a) in enumerate(zip(channels, p.carriers, strict=True)):
        r = B.recovery(channels, p.carriers, i, fm)
        v = y
        if c.kind in B.MOVED and r.stop_from is not None and r.stop_from < r.pass_to:
            lo, hi = B._side(c, a)
            v, stop = only(y, float(lo), float(hi)), r.alone
        else:
            stop = r.stop_from
        if c.kind == "half":
            v = v * np.cos(np.pi * n)
        elif c.kind != "base":
            v = v * np.cos(2 * np.pi * float(a) * n / N)
        edge = float(r.pass_to) if stop is None else (float(r.pass_to) + float(stop)) / 2          # en medio del hueco
        got = r.gain * only(v, 0.5 if c.kind == "am" else 0, edge)
        assert np.max(np.abs(got - given[i])) < 1e-9, (channels, i, r)


def test_guard_and_margins():
    rows = _rows((4, "base", "", "1"), (4, "dsb", "", "1"), (4, "half", "", "1"))
    s = M.study(rows, "40", "1")
    assert _kpi(s)["f_m mínima"] == "36 kHz" and s.table[1][4] == "9 a 11" and _text(s.steps, "Márgenes") == "F₂ de 0,225 a 0,275."
    assert _kpi(M.study(rows, "35", "1"))["¿Se pueden separar?"] == "No"


def test_shorter_rate_asks_for_a_filter():
    s = M.study(_rows((15, "base", "", "1"), (15, "dsb", "F = 1/4", "1"), (15, "half", "", "1")), "80")
    assert _kpi(s)["¿Se pueden separar?"] == "No" and "B' = 10 kHz" in _text(s.steps, "Si hay que quedarse")
    assert any("entre 5 y 15 kHz" in n for n in s.notes)


def test_two_in_baseband_never_fit():
    s = M.study(_rows((5, "base", "", "1"), (5, "base", "", "1")), "40")
    assert _kpi(s)["f_m mínima"] == "no hay" and "no se recupera" in s.recover[0]["title"]


def test_continuous_channel():
    s = M.study(M.EXAMPLES[4][2])
    assert _kpi(s)["Llega hasta"] == "643,5 kHz" and s.good and "δ(f − 621)" in s.steps[0]["text"]


@pytest.mark.parametrize("name", [e[0] for e in M.EXAMPLES])
def test_multiplex_examples_check_themselves(name):
    s = M.study(*next(e[2:] for e in M.EXAMPLES if e[0] == name))
    assert s.error == "" and s.checks and all(c["ok"] for c in s.checks) and s.good == (name != "clash")


def test_six_that_do_not_fit_is_quick():
    rows = tuple((str(b), "dsb", "", "1") for b in (3, 5, 7, 11, 13, 17))
    t = time.perf_counter()
    assert _kpi(M.study(rows, "200"))["f_m mínima"] == "224 kHz" and time.perf_counter() - t < 5


@pytest.mark.parametrize("args,part", [
    ((_rows(("x", "dsb", "", "1")), "40"), "ancho de x₁"), ((_rows(("", "dsb", "", "1")), "40"), "Falta el ancho"), ((_rows((5, "dsb", "30", "1")), "40"), "pasa de f_m/2"),
    ((_rows((5, "dsb", "F = 0,7", "1")), "40"), "equivale a 0,3"), ((_rows((5, "dsb", "0", "1")), "40"), "no puede ser 0"), ((_rows((5, "half", "", "1")),), "solo existe con muestras"), ((_rows((5, "dsb", "F = 1/4", "1")),), "necesita f_m"),
    ((_rows((0, "base", "", "1")), "40"), "número positivo"), ((_rows((5, "base", "", "1")), "-3"), "f_m"), ((), "al menos una"), ((_rows((5, "base", "", "1")), "1/0"), "f_m"), ((_rows((5000, "base", "", "1")), "0,001"), "demasiado ancha"),
])
def test_what_it_refuses(args, part):
    assert part in M.study(*(args or ((),))).error


def test_tones_need_a_rate_and_whole_sizes():
    row = _rows((5, "base", "", "1"))
    assert "f_m" in M.study(row, tones="1").tone_error and "enteros" in M.study(row, "40", tones="1", N="100", L="200").tone_error
    assert "Fuera de la banda" in M.study(row, "40", tones="9").notes[-1]


# --- Muestreo --------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("seed", range(40))
def test_samples_are_the_same(seed):
    rng = random.Random(seed)
    parts = [(rng.randint(1, 9), rng.randint(0, 40), rng.randint(-5, 5)) for _ in range(rng.randint(1, 4))]
    fm = rng.randint(5, 30)
    s = S.tones(" + ".join(f"{a}cos(2π·{f}t + {p}π/6)" for a, f, p in parts), str(fm), "Hz")
    if s.error:
        assert abs(sum(a * math.cos(p * math.pi / 6) for a, f, p in parts)) < 1e-9 or "0" in s.error
        return
    assert all(c["ok"] for c in s.checks)
    after = s.sound[1]
    dc = sum(a * math.cos(p * math.pi / 6) for a, f, p in parts if f % fm == 0)
    for n in range(12):
        x = sum(a * math.cos(2 * math.pi * f * n / fm + p * math.pi / 6) for a, f, p in parts)
        assert dc + sum(a * math.cos(2 * math.pi * f * n / fm + p) for a, f, p in after) == pytest.approx(x, abs=1e-6)
    assert all(0 <= f <= fm / 2 for _a, f, _p in after)


def test_edge_tones():
    assert _text(S.tones("sen(2π·4t)", "8").steps, "Entre 0").endswith("x[n] = 0.")
    assert not S.tones("cos(2π·4t)", "8").good and "borde" in S.tones("cos(2π·4t)", "8").table[0][4]
    assert S.tones("5", "8").good


@pytest.mark.parametrize("text", ["", "Π(t)", "t", "e^(−t)·cos(t)", "δ(t)", "0", "cos(", "cos(t^2)"])
def test_not_a_sum_of_tones(text):
    assert S.tones(text, "8").error


@pytest.mark.parametrize("seed", range(60))
def test_valid_rates_against_counting(seed):
    """Intervalos de f_m de una banda, contra contar qué frecuencias caen en cada una."""
    rng = random.Random(seed)
    lo = Fr(rng.randint(0, 30))
    hi, fm = lo + rng.randint(1, 10), Fr(rng.randint(2, 90), 2) + Fr(1, 7)
    inside = any(a <= fm and (b is None or fm <= b) for _n, a, b in R.valid_rates(lo, hi, 500))
    clash = False
    for i in range(4001):
        f = float(fm) * (-0.5 + (i + 0.5) / 4001)
        clash |= sum(float(lo) < abs(f + k * float(fm)) < float(hi) for k in range(-60, 61)) > 1
    assert inside != clash
    s = S.band(str(lo), str(hi), f"{fm.numerator}/{fm.denominator}")
    assert not s.error and s.good == inside and all(c["ok"] for c in s.checks)


def test_band_far_away_and_refusals():
    s = S.band("900", "900,2", "0,45", "MHz")
    assert s.good and len(s.table) == S.SHOWN and _kpi(s)["f_m mínima"] == "0,4 MHz"
    assert S.band("5", "4").error and S.band("0", "").error and S.band("0", "100", "0,1").error and S.turns("2,5", "4").error and S.turns("", "4").error


def test_written_limits_stay_inside():
    """Los extremos se redondean hacia dentro: 40/3 se escribe 13,33 y no 13,34."""
    assert S.band("20", "25").table[1][1:3] == ["12,5 kHz", "13,33 kHz"] or S.band("20", "25").table[1][1:3] == ["12,5 kHz", "13,333 kHz"]
    assert S._inward(Fr(50, 3), True) in ("16,67", "16,667")


@pytest.mark.parametrize("order,expected", [(1, 0.756827), (2, 0.572787)])
def test_droop_against_the_pulse(order, expected):
    """|P(f)| integrando el pulso cuadrado y el triangular."""
    t = np.linspace(-1, 1, 200001)
    p = np.where(np.abs(t) < 0.5, 1.0, 0.0) if order == 1 else np.maximum(0, 1 - np.abs(t))
    got = abs(np.sum(p * np.exp(-2j * np.pi * 0.4 * t)) * (t[1] - t[0]))
    assert R.droop(4, 10, order) == pytest.approx(got, abs=2e-5) and got == pytest.approx(expected, abs=2e-5)


# --- Sonido ------------------------------------------------------------------------------------------------------------------

def test_sound_has_the_folded_tone():
    """En el WAV de la muestreada, el pico está donde dice la tabla: 7 kHz a 8 kHz suena a 1 kHz."""
    s = S.tones("cos(2π·7t)", "8")
    for side, f in zip(s.sound, (7000, 1000), strict=True):
        wav = listen.render(side, 1.0, 1.0)
        y = np.array(load_wav_bytes(wav)[0]) * 32768                    # tras las muestras va un bloque INFO
        assert wav[:4] == b"RIFF" and abs(np.argmax(np.abs(np.fft.rfft(y))) * listen.RATE / len(y) - f) <= 1 and 0.55 < np.max(np.abs(y)) / 32767 < 0.62
    assert listen.render(((1.0, 5.0, 0.0),), 1.0) == b"" and listen.render((), 1.0) == b""
