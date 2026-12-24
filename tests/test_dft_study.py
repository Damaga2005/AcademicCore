# SPDX-License-Identifier: MIT
"""«Leer una DFT»: lo que se lee, contra señales generadas aparte, y los enunciados con solución oficial."""

from __future__ import annotations

import math
import random

import numpy as np
import pytest

from academic_core.application import dft_study as S
from academic_core.domain.signals import dft_model as D
from academic_core.domain.signals.errors import SignalsError
from academic_core.domain.signals.windows import WindowKind


def _v(text: str) -> float:
    t = text.split()[0].replace("−", "-").replace(",", ".")
    if "/" in t:
        a, b = t.split("/")
        return float(a) / float(b)
    return float(t)


def _kpi(s, name):
    return next(k["value"] for k in s.kpi if k["name"] == name)


# ---- los enunciados. Se escribe lo que dice el enunciado y se compara con lo que da la solución ---- #
# Tomados de los catálogos y pruebas que ya había (docs/labs/SIGNALS_EXAMENES_TANDA*.md); no se han vuelto a abrir los PDF.

READ = [
    # parcial: L = 50 había que deducirla
    ("2019-05-29 Ej1d-f", ("1000", "200 100; 240 50", "", "1", "50", "rect", "", "", "500", "Hz"), [("200", 100, 4), ("240", 120, 2)]),
    ("2021-06-16 Ej3", ("40", "6 30; 10 50", "", "1", "20", "rect", "", "", "10", "kHz"), [("6", 1.5, 3), ("10", 2.5, 5)]),
    ("2021-12-21 Ej1.6", ("2000", "1000 400", "", "1", "20", "rect", "", "", "1", "MHz"), [("1000", 0.5, 20)]),
]


@pytest.mark.parametrize("source,asked,official", READ, ids=[r[0] for r in READ])
def test_official_tones(source, asked, official):
    s = S.read(*asked)
    assert [(r[0], _v(r[2]), _v(r[4])) for r in s.table] == [(k, pytest.approx(f), pytest.approx(A)) for k, f, A in official]


def test_official_2021_12_21_two_tones():
    """Oficial: 198,5 y 313,5 kHz, de 15,03 y 6,03 (redondeadas a cuatro cifras)."""
    s = S.read("2000", "397 150,267; 627 60,2532", "", "1", "20", "rect", "", "", "1000", "kHz")
    assert [(_v(r[2]), _v(r[4])) for r in s.table] == [(198.5, pytest.approx(15.03, abs=5e-3)), (313.5, pytest.approx(6.03, abs=5e-3))]


def test_official_2023_05_31():
    """Oficial: 49,95 Hz. El valor del pico hace falta para escribirlo, pero la frecuencia no depende de él."""
    assert _v(S.read("4096", "186 136,826", fm="1100", unit="Hz").table[0][2]) == pytest.approx(49.95, abs=5e-3)


def test_official_2025_01_09():
    """Oficial: L de 55 a 57, F₁ = 1/6, A₁ ≈ 4 y A₂ ≈ 2, con un tono de F = 1/16 que da el enunciado (k ≈ 62,5)."""
    s = S.read(*S.READINGS[2][2:9], "1/16", "", "kHz")
    assert "L está entre 55 y 57" in s.steps[1]["text"] and _v(_kpi(s, "Portadora").split("= ")[1]) == pytest.approx(1 / 6, abs=1e-3)
    low, high = (float(x.replace(",", ".")) for x in s.table[0][5].split(" a "))
    assert low < 4 * 1.02 and high > 4 * 0.98
    assert _v(s.table[1][4]) == pytest.approx(2, rel=0.05) and len([r for r in s.steps if r["title"].startswith("Otras")]) == 0


def test_official_2024_12_18():
    """Oficial: L = 100, portadora de 20 kHz, y A = 6, B = 4, C = 2. Parcial: que k = 0 es el quinto cero lo dice la prueba."""
    s = S.read(*S.READINGS[1][2:])
    assert _kpi(s, "L") == "100" and [_v(r[4]) for r in s.table] == [6, 4, 2] and "20 kHz" in [k["note"] for k in s.kpi]


def test_official_2025_12_23():
    """Oficial: F₁ = 0,25, A = 2, B = 4 y C = 3, con L = 250. Parcial: L la da la prueba. Con los tres picos sueltos caben dos portadoras: se avisa."""
    s = S.read("2000", "120 254,007; 620 255,024; 1120 379,005", "", "1", "250", "rect", "mhd", "3", "50", "kHz")
    assert _kpi(s, "Portadora") == "F₁ = 0,25" and [_v(r[4]) for r in s.table] == [pytest.approx(v, rel=0.03) for v in (2, 4, 3)]
    assert "Hay más de una lectura" in s.notes[0]


def test_official_triangular_given_which_zero():
    """2021-05-25 Ej1: L = 99, a₂ = 5, a₃ = 3, P = 17, f₀ = 50 Hz. Parcial: que k = 680 es el segundo cero lo dice la prueba."""
    s = S.read("2000", "400 125; 600 75", "680", "2", "", "tri", "", "", "500", "Hz")
    assert _kpi(s, "L") == "99" and [_v(r[4]) for r in s.table] == [5, 3] and _kpi(s, "Potencia media") == "17" and _kpi(s, "Fundamental") == "50 Hz"


MADE = [
    ("2018-05-23 Ej2", "3cos(2π·0,2n)", 10, 10, {2: 15, 8: 15}, True),
    ("2022-12-20 Ej1, N=100", "4sen(2π·0,2n)", 20, 100, {20: 40, 80: 40}, False),
    ("2022-12-20 Ej1, N=10", "4sen(2π·0,2n)", 20, 10, {2: 20, 8: 20}, True),
    ("2022-01-07", "2cos(2π·0,125n) + cos(2π·0,25n)", 40, 80, {10: 40, 70: 40, 20: 20, 60: 20}, False),
    ("2021-12-20", "cos(2π·0,1n) + cos(2π·0,3n)", 20, 20, {2: 10, 6: 10, 14: 10, 18: 10}, True),
]


@pytest.mark.parametrize("source,text,L,N,official,rest_is_zero", MADE, ids=[r[0] for r in MADE])
def test_official_spectra(source, text, L, N, official, rest_is_zero):
    s = S.make(text, "rect", str(L), str(N))
    line = next(c for c in s.plots["dft"] if c.role == "points")
    got = dict(zip(line.x, line.y, strict=True))
    assert {k: got[k] for k in official} == {k: pytest.approx(v, abs=1e-9) for k, v in official.items()}
    if rest_is_zero:
        assert max(v for k, v in got.items() if k not in official) < 1e-9
    assert ("la DFT de 10 puntos solo ve" in " ".join(s.notes)) == (N < L)


def test_official_2020_01_13():
    """Oficial: los máximos están en k = 7 y k = 17."""
    assert [r[3] for r in S.make(*S.SIGNALS[1][2:]).table] == ["7", "17"]


# ---- contra señales generadas aparte ---- #

def test_lengths_hold_the_real_one():
    """Con una rectangular o una triangular de L cualquiera, el intervalo leído de sus ceros contiene L."""
    rng = random.Random(5)
    for _ in range(200):
        N, L = rng.choice((1000, 2000, 4096)), rng.randint(11, 90) | 1
        m = rng.randint(1, 3)
        for kind, zero in ((WindowKind.RECTANGULAR, m * N / L), (WindowKind.TRIANGULAR, 2 * m * N / (L + 1))):
            got = D.length(N, round(zero), kind, m)
            assert got.lo <= L <= got.hi, (N, L, m, kind)


def test_first_zeros_of_every_window():
    for kind, c in D.FIRST_ZERO.items():
        L, N = 101, 2 ** 15
        w = np.array(D.get_window_samples(kind, L))
        X = np.abs(np.fft.fft(w, N))
        first = next(k for k in range(1, N // 2) if X[k] <= X[k - 1] and X[k] <= X[k + 1])
        assert first * L / N == pytest.approx(c, rel=0.05), kind


def _play(rng, kinds, F, F1, L, N):
    n = np.arange(L)
    A = [rng.choice((1, 2, 3, 5)) for _ in kinds]
    y = sum(a * np.cos(2 * np.pi * F * n) * {"base": 1, "half": np.cos(np.pi * n), "dsb": np.cos(2 * np.pi * F1 * n)}[k] for a, k in zip(A, kinds, strict=True))
    return A, np.abs(np.fft.fft(y, N))


def test_mixers_are_read_back():
    """80 multiplexores al azar: se generan, se miran los picos en la FFT y se leen con el tono conocido."""
    rng = random.Random(11)
    done = 0
    while done < 80:
        _i, _t, kinds = rng.choice(S.MODELS[1:])
        L, N = 200, 2000
        F, F1 = rng.randint(4, 95) / L, rng.randint(4, 95) / L                  # tonos sobre un cero de los demás: no se estorban
        lines = [abs(v) for v in ((F,) if "base" in kinds else ()) + ((0.5 - F,) if "half" in kinds else ()) + ((min(F1 + F, 1 - F1 - F), F1 - F) if "dsb" in kinds else ())]
        if min(lines) < 0.02 or max(lines) > 0.48 or any(abs(a - b) < 0.02 for i, a in enumerate(lines) for b in lines[:i]):
            continue
        A, mag = _play(rng, kinds, F, F1, L, N)
        peaks = {round(v * N): float(mag[round(v * N)]) for v in lines}
        name = next(m[0] for m in S.MODELS if m[2] == kinds)
        s = S.read(str(N), "; ".join(f"{k} {v:.6f}" for k, v in peaks.items()), "", "1", str(L), "rect", name, f"{F:.6f}")
        assert not s.error, (kinds, F, F1)
        found = D.unmix(N, peaks, kinds, F)
        assert any((m.F1 is None or abs(m.F1 - F1) < 1e-9) and [sum(peaks[k] for k in ks) / len(ks) * d / L for _i, ks, d in m.rows] == pytest.approx(A) for m in found), (kinds, F, F1, A, found)
        if len(found) > 1:
            assert "Hay más de una lectura" in " ".join(s.notes)
        done += 1


def test_the_echo_is_read_back():
    rng = random.Random(3)
    for _ in range(60):
        N, L, a, level = 1200, rng.choice((4, 5, 8, 10, 20)), rng.choice((-1, 1)) * rng.randint(1, 9) / 10, rng.choice((1, 2.5))
        for kind in ("fir", "iir"):
            F = np.arange(N) / N
            H = 1 + a * np.exp(-2j * np.pi * F * L) if kind == "fir" else 1 / (1 - a * np.exp(-2j * np.pi * F * L))
            mag = level * np.abs(H)
            s = S.echo(str(N), str(N // L), f"{mag.max():.12f}", f"{mag.min():.12f}", "max" if mag[0] > mag[N // (2 * L)] else "min", kind)
            assert _v(_kpi(s, "a")) == pytest.approx(a) and _kpi(s, "Retardo") == f"{L} muestras" and _v(_kpi(s, "Nivel de la entrada")) == pytest.approx(level) and s.checks[0]["ok"]


def test_the_spectrum_against_scipy_like_sums():
    """Módulo y fase uno a uno contra la suma escrita aparte."""
    s = S.make(*S.SIGNALS[4][2:])
    x = [1, 1, 2, 1, 1, 0, 0, 0]
    for k, (_k, _z, size, _p) in enumerate(s.values):
        assert _v(size) == pytest.approx(abs(sum(v * complex(math.cos(math.pi * k * n / 4), -math.sin(math.pi * k * n / 4)) for n, v in enumerate(x))), abs=1e-3)


# ---- lo que se dice ---- #

@pytest.mark.parametrize("name,said", [("two", ""), ("leak", "se aparta más de un 5 %"), ("close", "demasiado cerca"), ("weak", ""), ("pulse", "")])
def test_every_signal(name, said):
    s = S.make(*next(e for e in S.SIGNALS if e[0] == name)[2:])
    assert not s.error and all(c["ok"] for c in s.checks) and (said in " ".join(s.notes) if said else not s.notes)
    exec(s.code, {})


def test_what_it_makes_it_can_read():
    for e in S.SIGNALS[:4]:
        made = S.make(*e[2:])
        again = S.read(*made.reading)
        assert not again.error and [r[0] for r in again.table] == [r[3] for r in made.table if r[4]]
    assert S.make(*S.SIGNALS[4][2:]).reading == ()


def test_a_weak_tone_needs_a_window():
    weak = S.SIGNALS[3]
    assert "no se ve" not in str(S.make(*weak[2:]).table) and S.make(weak[2], "rect", *weak[4:]).notes


def test_dc_and_half_the_rate_have_no_twin():
    s = S.read("100", "0 60; 50 20; 20 30", "", "1", "20")
    assert [_v(r[4]) for r in s.table] == [3, 3, 1] and _kpi(s, "Potencia media") == "14,5"


def test_the_ambiguity_is_said():
    s = S.read(*S.READINGS[2][2:])
    assert "Hay más de una lectura posible. Escribe el tono" in s.notes[-1] and any(r["title"].startswith("Otras") for r in s.steps)


def test_without_a_zero_there_is_no_amplitude():
    s = S.read("1000", "200 100")
    assert _kpi(s, "L") == "—" and s.table[0][4] == "—" and "no se pueden sacar las amplitudes" in s.notes[0]
    assert "no cuadra" in S.read("1000", "200 100", "220", "1", "80").notes[0]


@pytest.mark.parametrize("call,said", [
    (lambda: S.make("", "rect", "8"), "Escribe la señal"),
    (lambda: S.make("cos(2π·0,1n)", "rect", ""), "Falta L"),
    (lambda: S.make("cos(2π·0,1n)", "rect", "9999"), "entre 1 y 4096"),
    (lambda: S.make("cos(2π·0,1n)", "rect", "1", "1"), "al menos 2"),
    (lambda: S.make("δ[n+3]", "rect", "8"), "es 0"),
    (lambda: S.make("hola", "rect", "8"), ""),
    (lambda: S.make("10^400·n", "rect", "8"), ""),
    (lambda: S.read("", "1 2"), "Falta N"),
    (lambda: S.read("100", ""), "Escribe los picos"),
    (lambda: S.read("100", "10"), "dos números"),
    (lambda: S.read("100", "200 5"), "entre 0 y 99"),
    (lambda: S.read("100", "10 x"), "|Y|"),
    (lambda: S.read("100", "10 5", "10"), "mismo k"),
    (lambda: S.read("100", "10 5", "", "1", "20", "rect", "mhd"), "no encajan"),
    (lambda: S.read("100", "10 5", "", "1", "20", "rect", "bd", "70", "100"), "f_m/2"),
    (lambda: S.read("100", "; ".join(f"{k} 1" for k in range(30))), "24"),
    (lambda: S.echo("1000", "50", "1", "2"), "menor que el máximo"),
    (lambda: S.echo("1000", "50", "2", "0", "max", "iir"), "nunca llega a 0"),
    (lambda: S.echo("1000", "", "2", "1"), "Faltan"),
    (lambda: S.echo("1000", "2000", "2", "1"), "de 1 a N"),
])
def test_what_it_refuses(call, said):
    s = call()
    assert s.error and said in s.error and not s.kpi


def test_the_engine_refuses():
    for wrong in (lambda: D.length(1, 1), lambda: D.length(10, 0), lambda: D.unmix(10, {}, ("base",)), lambda: D.unmix(10, {1: 1.0}, ("am",)), lambda: D.unmix(10, {1: 1.0}, ())):
        with pytest.raises(SignalsError):
            wrong()
