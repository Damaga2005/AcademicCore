# SPDX-License-Identifier: MIT
"""«Convolución y correlación»: lectura de x[n], tramos en forma cerrada y problemas con solución oficial."""

from __future__ import annotations

import math
import random
from fractions import Fraction as Fr

import pytest

from academic_core.application import convolution_study as S
from academic_core.domain.signals import closed_convolution as C
from academic_core.domain.signals import piecewise_exponential as P
from academic_core.domain.signals import piecewise_sequence as Q
from academic_core.domain.signals.continuous_text import read_wave
from academic_core.domain.signals.errors import SignalsError

np = pytest.importorskip("numpy")
NODES = np.polynomial.legendre.leggauss(12)


def _at(mode, kind, x, h, t):
    """El valor que enseña la pantalla en un instante."""
    s = S.study(mode, kind, x, h, t)
    assert not s.error and all(c["ok"] for c in s.checks), (s.error, s.checks)
    line = s.plots["y"][-1]
    assert line.role == "here"
    return line.y[0]


def _tri(t):
    return max(0.0, 1 - abs(t))


# --------------------------------------------------------------------------- #
# Regla 11: se escribe el enunciado y se compara con la solución oficial
# --------------------------------------------------------------------------- #

#: (fuente, modo, n/t, x, h, {instante: valor oficial}). Los valores son los impresos o los de la fórmula de la solución.
OFFICIAL = (
    ("UT Austin EE313, final otoño 2024, P2a", "conv", "n", "{1, −1, 1, −1}", "δ[n]+δ[n−1]+δ[n−2]+δ[n−3]", dict(enumerate((1, 0, 1, 0, -1, 0, -1)))),
    ("UT Austin EE313, final otoño 2024, P2b", "conv", "n", "(−1)^n·u[n]", "δ[n]+δ[n−1]+δ[n−2]+δ[n−3]", {-1: 0, 0: 1, 1: 0, 2: 1, 3: 0, 4: 0, 9: 0}),
    ("UT Austin EE313, final otoño 2024, P2c", "conv", "n", "(−1)^n", "δ[n]+δ[n−1]+δ[n−2]+δ[n−3]", {-7: 0, 0: 0, 5: 0}),
    ("UPC SiS, final 16-1-2024, ej. 2.II", "conv", "n", "p5[n]", "p5[−n]", {n: 5 - abs(n) for n in range(-5, 6)}),
    ("UPC SiS, examen 2022, ej. 1 (cascada con retardo 5)", "conv", "n", "0.8^n·u[n]", "0.8^(n−5)·u[n−5]", {n: (n - 4) * 0.8 ** (n - 5) if n >= 5 else 0 for n in (3, 5, 6, 12, 20)}),
    ("UPC SiS, 1.er control 28-10-2021, ej. 1", "conv", "t", "Π(t/10)", "e^(−t/2)·u(t)", {0: 2 * (1 - math.exp(-2.5)), 5: 2 * (1 - math.exp(-5)), 8: 2 * (math.exp(2.5) - math.exp(-2.5)) * math.exp(-4)}),
    ("UPC SiS, final 31-5-2023, ej. 1 (T = 0,025 s)", "conv", "t", "20Π(t/(2·0,025))", "2Π((t − 0,025/2)/0,025)", {t: _tri(t / 0.025) + _tri((t - 0.025) / 0.025) for t in (-0.02, 0.0, 0.0125, 0.03, 0.04)}),
    ("UPC SiS, final 7-1-2022, ej. 1.5 (retardo 200)", "conv", "t", "Π((t − 25)/100)", "e^(−(t−200)/10)·u(t − 200)", {180: 10 * (1 - math.exp(-0.5)), 230: 10 * (1 - math.exp(-5.5)), 270: 10 * (1 - math.exp(-9.5))}),
    ("UPC SiS, 2.º control 23-5-2023, ej. 1: r_p1p2", "corr", "t", "Π(t+1) + Π(t−1)", "−Π(t+1) + Π(t−1)", {t: -_tri(t - 2) + _tri(t + 2) for t in (-2, -1.5, -1, 0, 1, 1.5, 2)}),
    ("UPC SiS, 2.º control 23-5-2023, ej. 1: r_p2", "corr", "t", "−Π(t+1) + Π(t−1)", "−Π(t+1) + Π(t−1)", {t: 2 * _tri(t) - _tri(t + 2) - _tri(t - 2) for t in (-2, -1.5, -0.25, 0, 0.5, 1, 2)}),
    ("UPC SiS, parcial 20-12-2022, ej. 2: R_p", "corr", "t", "Π(t − 0,5)", "Π(t − 0,5)", {t: _tri(t) for t in (-0.5, 0, 0.25, 1)}),
    ("UPC SiS, parcial 20-12-2023, ej. 3: r_x1x2 (T = 2)", "corr", "t", "Π((t−1/2)) + Π((t−1/2) − 1)", "Π((t−1/2)) − Π((t−1/2) − 1)", {t: _tri(t - 1) - _tri(t + 1) for t in (-1.5, -1, 0, 0.5, 1)}),
    ("GATE EC 2026, Q13", "conv", "t", "u(t − 2)", "t·u(t)", {2.5: 0.125, 3: 0.5, 4: 2}),
)


@pytest.mark.parametrize("source, mode, kind, x, h, values", OFFICIAL, ids=[r[0] for r in OFFICIAL])
def test_official_problems(source, mode, kind, x, h, values):
    for t, want in values.items():
        assert _at(mode, kind, x, h, t) == pytest.approx(want, abs=1e-9), (source, t)


def test_official_laws_in_words():
    """La expresión que se enseña es la de la solución, no solo sus valores."""
    s = S.study("conv", "t", "Π((t − 25)/100)", "e^(−(t−200)/10)·u(t − 200)")
    assert s.pieces[0][:2] == ["175 < t < 275", "de −25 a t − 200"]
    s = S.study("conv", "t", "20Π(t/(2·0,025))", "2Π((t − 0,025/2)/0,025)")
    assert next(k["value"] for k in s.kpi if k["name"] == "Energía") == "1/24"                    # oficial 0,0417
    assert [r[2] for r in S.study("conv", "t", "u(t − 2)", "t·u(t)").pieces] == ["0,5·t² − 2·t + 2"]  # (t − 2)²/2


def test_official_echo_autocorrelation():
    """UPC SiS, 2.º parcial 23-12-2025, ej. 3: y = p5[n+2] − ½p5[n−8]; r_y va de −14 a 14 y con la DFT hace falta N ≥ 29."""
    s = S.study("corr", "n", "p5[n+2] − (1/2)·p5[n−8]", "p5[n+2] − (1/2)·p5[n−8]", 14, "29")
    assert s.kpi[0]["value"] == "29 muestras" and s.kpi[0]["note"] == "de −14 a 14" and s.plots["y"][-1].y[0] == -0.5
    assert "= 29;" in s.circular[0]["text"] and s.circular[-1]["text"].startswith("Sí")
    assert S.study("corr", "n", "p5[n+2] − (1/2)·p5[n−8]", "p5[n+2] − (1/2)·p5[n−8]", 14, "28").circular[-1]["text"].startswith("No")


@pytest.mark.parametrize("x, h, want, N, ring", [("{1, −3, 2, 1}", "{5, 3, 2, 8}", (5, -12, 3, 13, -17, 18, 8), "4", "{−12; 6; 11; 13}")])
def test_lists_without_official_answer(x, h, want, N, ring):
    """Tsinghua 2019 Q2: el examen no trae solución; el resultado es derivado y no cuenta como oficial."""
    s = S.study("conv", "n", x, h, 0, N)
    assert s.samples[0]["text"].startswith("y[n] = {↑" + "; ".join(str(v).replace("-", "−") for v in want))
    assert ring in s.circular[1]["text"] and s.circular[2]["text"].startswith("No:")


# --------------------------------------------------------------------------- #
# Contra la suma y la integral hechas aquí
# --------------------------------------------------------------------------- #

def _random_sequence(r: random.Random) -> str:
    def n(lo, hi):
        return r.randint(lo, hi)
    q = f"({r.choice([1, 2, 3, -1, -2, 5])}/{r.choice([1, 2, 4, 5])})"
    return "+".join(r.choice([f"{q}*p{n(1, 8)}[n-{n(0, 6)}]", f"{q}*0.{n(3, 8)}^n u[n+{n(0, 4)}]", f"n*p{n(2, 8)}[n+{n(0, 5)}]", f"n*(-0.5)^n u[n-{n(0, 4)}]", f"0.{n(3, 7)}^|n-{n(0, 3)}|", f"cos(0.{n(1, 9)}n+1)*p{n(4, 12)}[n]",
                              f"0.{n(3, 8)}^n*cos(2pi*n/{n(3, 9)})u[n]", f"delta[n-{n(0, 6)}]", "n^2*0.5^n*u[n]", f"{n(2, 4)}^n u[-n-{n(0, 3)}]"]) for _ in range(n(1, 3)))


@pytest.mark.parametrize("seed", range(40))
def test_random_sequences(seed):
    r = random.Random(seed)
    a, b = _random_sequence(r), _random_sequence(r)
    x, h = Q.read_run(a), Q.read_run(b)
    y, z = C.convolve_runs(x.runs, h.runs), C.correlate_runs(x.runs, h.runs)
    for n in range(-14, 30, 4):
        want = math.fsum(x.run(k) * h.run(n - k) for k in range(-90, 120))
        assert complex(Q.value(y, n)) == pytest.approx(want, abs=1e-9 * (1 + abs(want))), (a, b, n)
        want = math.fsum(x.run(k) * h.run(k - n) for k in range(-90, 120))
        assert complex(Q.value(z, n)) == pytest.approx(want, abs=1e-9 * (1 + abs(want))), (a, b, n)


def _random_wave(r: random.Random) -> str:
    def n(lo, hi):
        return r.randint(lo, hi)
    q = f"({r.choice([1, 2, 3, -1, -2])}/{r.choice([1, 2, 4, 3])})"
    return "+".join(r.choice([f"{q}*Π((t-{q})/{n(1, 4)})", f"{q}*Λ((t-{q})/{n(1, 3)})", f"e^(-{n(1, 3)}t)u(t-{q})", "t*e^(-2t)*u(t+1)", f"e^(-|t-{q}|)", f"cos({n(1, 5)}t+1)*Π(t/{n(1, 4)})", "t^2*Π(t-1)", "e^(-t)*sen(4t)*u(t)",
                              "e^(2t)u(-t)", "t*Π(t/2)"]) for _ in range(n(1, 2)))


@pytest.mark.parametrize("seed", range(30))
def test_random_waves(seed):
    r = random.Random(seed)
    a, b = _random_wave(r), _random_wave(r)
    x, h = read_wave(a), read_wave(b)
    y = C.convolve_bits(x.bits, h.bits)
    for t in (-3.3, -0.7, 0.21, 1.4, 5.1, 9.7):
        marks = sorted({*(float(e) for e in P.edges(x.bits)), *(t - float(e) for e in P.edges(h.bits))})
        marks = [marks[0] - 30, *marks, marks[-1] + 30]
        want = 0.0
        for lo, hi in zip(marks, marks[1:], strict=False):
            parts = max(1, math.ceil((hi - lo) / 0.5))
            w = (hi - lo) / parts
            want += sum(g * w / 2 * x.run(s) * h.run(t - s) for i in range(parts) for q, g in zip(*NODES, strict=True) for s in [lo + w * (i + 0.5) + w / 2 * q])
        assert P.value(y, t) == pytest.approx(want, abs=1e-8 * (1 + abs(want))), (a, b, t)


def test_exact_when_the_numbers_are():
    y = C.convolve_runs(Q.read_run("p5[n]").runs, Q.read_run("0,8^n·u[n]").runs)
    assert Q.value(y, 30) == sum(Fr(4, 5) ** (30 - k) for k in range(5)) and isinstance(Q.value(y, 30), Fr)
    y = C.convolve_runs(Q.read_run("n·u[n]").runs, Q.read_run("n·u[n]").runs)
    assert Q.regions(y) == [(0, math.inf, {(1, Fr(1)): Fr(-1, 6), (3, Fr(1)): Fr(1, 6)})]                   # n(n² − 1)/6


# --------------------------------------------------------------------------- #
# Lectura
# --------------------------------------------------------------------------- #

@pytest.mark.parametrize("text, want", [
    ("{1, 2, 3}", {0: 1, 1: 2, 2: 3, 3: 0}), ("{1, ↑2, 3}", {-1: 1, 0: 2, 1: 3}), ("{1; 0,5}", {0: 1, 1: 0.5}), ("{1,2,3}", {0: 1, 1: 2, 2: 3}), ("{1, 2}[n−3]", {2: 0, 3: 1, 4: 2}), ("2{1, −1}[n+1]", {-1: 2, 0: -2}),
    ("x[n] = p₃[n−1]", {0: 0, 1: 1, 3: 1, 4: 0}), ("p3[1−n]", {-2: 0, -1: 1, 1: 1, 2: 0}), ("u[−n−1]", {-1: 1, 0: 0}), ("δ[2−n]", {2: 1, 1: 0}), ("0,5^|n−1|", {0: 0.5, 1: 1, 3: 0.25}), ("2|n|·p3[n+1]", {-1: 2, 0: 0, 1: 2}),
    ("(−1)ⁿ", {0: 1, 1: -1, -3: -1}), ("e^(−n/2)·u[n]", {0: 1, 2: math.exp(-1)}), ("cos(πn/2)", {0: 1, 1: 0, 2: -1}), ("sen(2πn/8)·u[n]", {1: math.sqrt(0.5), 2: 1}), ("(n+1)²·δ[n−2]", {2: 9, 1: 0}), ("0.5^(2n)·u[n]", {1: 0.25}),
])
def test_reading(text, want):
    x = Q.read_run(text)
    for n, v in want.items():
        assert complex(Q.value(x.runs, n)) == pytest.approx(v, abs=1e-15) and x.run(n) == pytest.approx(v, abs=1e-15)


@pytest.mark.parametrize("text", ["", "hola", "x[n", "3t", "u[2n]", "u[n/2]", "p[n]", "p0[n]", "p99999[n]", "δ[n−5000]", "0^n", "n/n", "1/0", "2^(n²)", "cos(n²)", "|n²|", "{}", "{1,,2}", "{↑1, ↑2}", "{1, 2", "p3[n] − p3[n]", "j^n", "a = b", "((((", "9^9^9", "u[n]^n", "🙂", "+" * 600, "(−2)^(n/2)", "2^(1000n)"])
@pytest.mark.parametrize("which", [0, 1])
def test_nonsense_is_refused_with_words(text, which):
    pair = [text, "p3[n]"] if not which else ["p3[n]", text]
    s = S.study("conv", "n", *pair)
    assert s.error.startswith(("Segunda señal: " if which else "Primera señal: ", "Algún número")) and not s.kpi


@pytest.mark.parametrize("mode, kind, x, h", [("conv", "n", "u[n]", "u[−n]"), ("conv", "n", "1", "1"), ("corr", "n", "u[n]", "u[n]"), ("conv", "n", "cos(n)", "0,5^n·u[−n]"), ("conv", "t", "u(t)", "u(−t)"), ("corr", "t", "1", "u(t)"),
                                              ("conv", "t", "e^(−3t)", "e^(−2t)·u(t)"), ("conv", "t", "sinc(t)", "Π(t)"), ("conv", "t", "p3[n]", "Π(t)"), ("conv", "t", "e^(−1000000t)·u(t)", "Π(t)")])
def test_what_has_no_answer(mode, kind, x, h):
    assert S.study(mode, kind, x, h).error


# --------------------------------------------------------------------------- #
# La pantalla
# --------------------------------------------------------------------------- #

@pytest.mark.parametrize("name", [e[0] for e in S.EXAMPLES])
def test_examples(name):
    mode, kind, x, h = next(e[2:] for e in S.EXAMPLES if e[0] == name)
    s = S.study(mode, kind, x, h)
    assert not s.error and not s.notes and len(s.checks) >= 1 and all(c["ok"] for c in s.checks) and s.low <= s.at <= s.high
    assert {"both", "product", "y"} <= set(s.plots) and ("circular" in s.plots) == (kind == "n" and s.finite)
    assert all(math.isfinite(v) for lines in s.plots.values() for c in lines for v in (*c.x, *c.y))


def test_pieces_in_words():
    assert S.study("conv", "n", "p4[n]", "0.8^n·u[n]").pieces == [["0 ≤ n ≤ 3", "de 0 a n", "5 − 4·0,8ⁿ"], ["n ≥ 4", "de 0 a 3", "369/64·0,8ⁿ"]]
    assert S.study("conv", "n", "p5[n]", "p8[n−2]").pieces == [["2 ≤ n ≤ 6", "de 0 a n−2", "n − 1"], ["7 ≤ n ≤ 8", "de 0 a 4", "5"], ["9 ≤ n ≤ 13", "de n−9 a 4", "14 − n"]]
    assert S.study("conv", "t", "Π((t−1)/2)", "2e^(−2t)·u(t)").pieces[0] == ["0 < t < 2", "de 0 a t", "1 − e^(−2t)"]
    assert S.study("conv", "t", "e^(−|t|)", "e^(−|t|)").pieces[1] == ["t > 0", "todo τ", "e^(−t) + t·e^(−t)"]


def test_a_delay_is_found():
    s = S.study("corr", "n", "−3{1, −1, 1, 1}[n−4]", "{1, −1, 1, 1}")
    assert "retrasada 4 muestras, cambiada de signo" in s.facts[0]["text"] and "x = −3·y[n − 4]" in s.facts[0]["text"]
    assert next(k["value"] for k in s.kpi if k["name"] == "Parecido máximo") == "−1"
    assert "ortogonales" == next(k["note"] for k in S.study("corr", "t", "Π(t−3)", "Π(t)").kpi if k["name"] == "r_xy(0)")


def test_the_sum_at_one_instant():
    s = S.study("conv", "n", "{1, 2, ↑3, 1}", "{1, −1, 2}", 0)
    assert [r["text"] for r in s.steps] == ["En −2 ≤ k ≤ 0.", "1·2 + 2·(−1) + 3·1", "y[0] = 2 − 2 + 3 = 3"]
    assert s.copies[0] == ["x[k]·h[n−k]", "−2", "−1", "0", "1", "2", "3"] and s.copies[-1] == ["y[n]", "1", "1", "3", "2", "5", "2"]
    assert S.study("conv", "n", "{1, 2}", "{1, 2}", 1e9).at == S.study("conv", "n", "{1, 2}", "{1, 2}", math.inf).high
    assert "Ninguno" in S.study("conv", "n", "p3[n]", "p3[n]", -2).steps[0]["text"]


def test_a_blocked_input():
    s = S.study("conv", "n", "cos(2πn/4)", "p4[n]")
    assert s.kpi[0]["value"] == "0" and "borra" in s.notes[0]
    s = S.study("conv", "t", "cos(2πt)", "Π(t)")
    assert s.kpi[0]["value"] == "0" and all(c["ok"] for c in s.checks)
    assert S.study("conv", "n", "u[n]", "u[n]").kpi[1]["value"] == "∞"


@pytest.mark.parametrize("N", [1, 3, 5, 8, 12, 100])
def test_circular_is_what_the_dft_gives(N):
    x, h = Q.read_run("p5[n+2] + 2δ[n−6]"), Q.read_run("{1, −1, 2, 0, 1}")
    s = S.study("conv", "n", "p5[n+2] + 2δ[n−6]", "{1, −1, 2, 0, 1}", 0, str(N))

    def wrapped(w):
        out = np.zeros(N)
        for n in range(-20, 40):
            out[n % N] += w.run(n)
        return out
    want = np.fft.ifft(np.fft.fft(wrapped(x)) * np.fft.fft(wrapped(h))).real
    assert s.plots["circular"][0].y == pytest.approx(list(want), abs=1e-9)
    assert s.circular[-1]["text"].startswith("Sí") == (N >= 13)


@pytest.mark.parametrize("N", ["0", "−3", "x", "99999", "2,5"])
def test_wrong_circular_length(N):
    s = S.study("conv", "n", "p3[n]", "p3[n]", 0, N)
    assert s.circular_error and s.kpi and not s.circular


def test_impulses_in_time():
    s = S.study("conv", "t", "δ(t−1) + 2δ(t)", "Λ(t) + δ(t−3)", 0.5)
    assert s.plots["y"][-1].y[0] == pytest.approx(1.5) and "2·δ(t − 3) + δ(t − 4)" in s.samples[0]["text"] and s.code == ""


def test_the_check_notices_a_wrong_law(monkeypatch):
    real = C.convolve_runs
    monkeypatch.setattr(C, "convolve_runs", lambda x, h: Q.gather([*real(x, h), Q.Run(2, 3, Fr(1, 1000))]))
    S._discrete.cache_clear()
    try:
        s = S.study("conv", "n", "p3[n]", "p3[n]")
        assert not s.checks[0]["ok"] and "no coincide" in s.notes[0]
    finally:
        S._discrete.cache_clear()


@pytest.mark.parametrize("name", [e[0] for e in S.EXAMPLES] + ["left"])
def test_the_code_gives_the_same(name, capsys):
    mode, kind, x, h = next((e[2:] for e in S.EXAMPLES if e[0] == name), ("conv", "n", "2^n·u[−n]", "0,5^|n|"))
    s = S.study(mode, kind, x, h)
    where: dict = {}
    exec(s.code, where)                                                  # noqa: S102 - el código que se enseña
    line = s.plots["y"][0]
    if kind == "n":
        got = dict(zip(where["m"].tolist(), where["r" if mode == "corr" else "y"].tolist(), strict=True))
        assert [got[int(n)] for n in line.x] == pytest.approx(line.y, abs=1e-9)
    else:
        f = where["r" if mode == "corr" else "y"]
        assert [f(t) for t in line.x[7::90]] == pytest.approx(line.y[7::90], abs=2e-3)


def test_errors_stay_errors():
    with pytest.raises(SignalsError):
        Q.read_run("0")
