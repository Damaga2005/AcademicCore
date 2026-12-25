# SPDX-License-Identifier: MIT
"""«Sistemas discretos»: lectura de lo escrito, análisis exacto y problemas con solución oficial."""

from __future__ import annotations

import cmath
import math
import random
from fractions import Fraction as F

import pytest

from academic_core.application import discrete_system as D
from academic_core.domain.signals import rational_z as R
from academic_core.domain.signals import system_analysis as A
from academic_core.domain.signals import system_text as W
from academic_core.domain.signals.errors import SignalsError

# --------------------------------------------------------------------------- #
# Regla 11: el enunciado entra tal cual y la pantalla da la respuesta oficial
# --------------------------------------------------------------------------- #

#: (fuente, sistema, entrada, {dónde se lee: lo que dice la solución oficial}). Las fuentes son las de
#: ``docs/labs/SIGNALS_EXAMENES_*.md``. Tolerancia: las cuatro cifras que se escriben, o el valor exacto si es corto.
OFFICIAL = (
    ("UPC SiS, final 9-1-2025, ej. 1", "y[n] = x[n] + 0,8·y[n−50]", "",
     {"Σ|h[n]|": "5", "Máximo de |H(F)|": "5", "Mínimo de |H(F)|": "5/9", "Estabilidad": "estable", "roots": "0,9955·e^(j2πk/50), k = 0…49", "inverse": "x[n] = y[n] − 0,8·y[n−50]", "h[n]": "0,8ⁱ·δ[n−50i]"}),
    ("UPC SiS, final 31-5-2023, ej. 2", "h[n] = δ[n] + (1/2)δ[n−10]", "-2 + 6cos(2πn/4)",
     {"|H|²": "1,25 + cos(2π·10F)", "output": "y[n] = −3 + 3·cos(2π·0,25·n)", "inverse": "1 / (1 + 0,5·z⁻¹⁰)", "roots": "z¹⁰ = −0,5"}),
    ("UPC SiS, final 16-1-2024, ej. 3", "h[n] = 0.1^n u[n]", "(-1)^n",
     {"|H|²": "1 / (1,01 − 0,2·cos(2πF))", "Mínimo de |H(F)|": "10/11", "where min": "F = 0,5", "output": "y[n] = 0,9091·cos(2π·0,5·n)"}),
    ("UPC SiS, 2.º parcial 18-12-2024, ej. 3", "H(z) = 1 − (1/2)z⁻²⁰", "p5[n+2]",
     {"h[n]": "h[n] = δ[n] − 0,5·δ[n−20]", "roots": "0,9659·e^(j2πk/20), k = 0…19", "|H|²": "1,25 − cos(2π·20F)", "Mínimo de |H(F)|": "0,5", "Máximo de |H(F)|": "1,5", "where max": "F = 0,025 + l/20",
      "output": "y[n] = δ[n+2] + δ[n+1] + δ[n] + δ[n−1] + δ[n−2] − 0,5·δ[n−18] − 0,5·δ[n−19] − 0,5·δ[n−20] − 0,5·δ[n−21] − 0,5·δ[n−22]"}),
    ("UPC SiS, 2.º parcial 23-12-2025, ej. 3", "H(z) = 1 − (1/2)z⁻¹⁰", "p5[n+2]",
     {"h[n]": "h[n] = δ[n] − 0,5·δ[n−10]", "roots": "0,933·e^(j2πk/10), k = 0…9", "|H|²": "1,25 − cos(2π·10F)", "where max": "F = 0,05 + l/10", "where min": "F = l/10", "output": "−2 a 12"}),
    ("UPC SiS, 2.º control 25-5-2021, ej. 2 (cancelador)", "h[n] = δ[n] + (1/2)δ[n−20]", "p6[n]", {"inverse": "1 / (1 + 0,5·z⁻²⁰)"}),
    ("UPC SiS, 1.er control 24-3-2023, ej. 2.1 a 2.3", "y[n] = x[n] − (1/2)y[n−1]", "6 − 2sin(πn)",
     {"h[n]": "h[n] = (−0,5)ⁿ·u[n]", "|H|²": "1 / (1,25 + cos(2πF))", "Máximo de |H(F)|": "2", "where max": "F = 0,5", "Ganancia en continua": "2/3", "output": "y[n] = 4"}),
    ("UPC SiS, 1.er control 24-3-2023, ej. 2.4 a 2.6", "h[n] = (1/2)^n u[n]", "2 + 6cos(πn)",
     {"Ganancia en continua": "2", "Mínimo de |H(F)|": "2/3", "output": "y[n] = 4 + 4·cos(2π·0,5·n)"}),
    ("UPC SiS, parcial 30-10-2024, ej. 1", "h[n] = p11[n]", "5(−1)^n", {"Σ|h[n]|": "11", "Máximo de |H(F)|": "11", "Causalidad": "causal", "Estabilidad": "estable", "output": "y[n] = 5·cos(2π·0,5·n)"}),
    ("TU Delft, Q4d", "y[n] = 0.5y[n−1] + x[n] + x[n−1]", "", {"H(z)": "(1 + z⁻¹) / (1 − 0,5·z⁻¹)", "Ganancia en continua": "4", "Mínimo de |H(F)|": "0", "where min": "F = 0,5"}),
    ("TU Delft, Q6 (inestable)", "H(z) = (−6 + 3z^-1 + z^-2)/(1 + 3z^-1 − 6z^-2)", "", {"Estabilidad": "inestable"}),
    ("MIT 6.003 otoño 2011, Q6", "h[n] = δ[n] − δ[n−3]", "", {"Máximo de |H(F)|": "2", "Mínimo de |H(F)|": "0", "|H|²": "2 − 2·cos(2π·3F)"}),
    ("MIT 6.003 primavera 2010, Q1, con α = 0,5", "H(z) = (1 + z^-1 + z^-2)/(1 − 0.5z^-3)", "", {"region": "|z| > 0,7937"}),
    ("GATE EC 2026, Q16", "y[n] = (5/6)y[n−1] − (1/6)y[n−2] + x[n]", "δ[n] − (1/3)δ[n−1]", {"Causalidad": "causal", "Estabilidad": "estable", "output": "y[n] = 0,5ⁿ·u[n]"}),
    ("NTNU TTT4120 otoño 2008, P2", "H(z) = 0.5/((1 − 0.5z^-1)(1 − (1/3)z^-1))", "", {"h[n]": "h[n] = 1,5·0,5ⁿ·u[n] − (1/3)ⁿ·u[n]"}),
)


def _answers(s: D.Study) -> dict[str, str]:
    said = {k["name"]: k["value"] for k in s.kpi} | dict(s.formulas) | {p["name"]: p["answer"] for p in s.properties if p["name"] == "Causalidad"}
    return said | {"where max": next(k["note"] for k in s.kpi if k["name"].startswith("Máximo")), "where min": next(k["note"] for k in s.kpi if k["name"].startswith("Mínimo")), "roots": " | ".join(" ".join(r) for r in s.roots),
                   "region": " ".join(s.region), "|H|²": next((r["text"] for r in s.frequency if r["title"] == "Módulo al cuadrado"), ""), "output": " ".join(r["text"] for r in s.output), "inverse": " ".join(r["text"] for r in s.inverse)}


@pytest.mark.parametrize("source, system, entry, expected", OFFICIAL, ids=[o[0] for o in OFFICIAL])
def test_official_answers(source, system, entry, expected):
    s = D.study(system, entry)
    assert not s.error and not s.output_error
    said = _answers(s)
    exact = {"Estabilidad", "Causalidad", "Σ|h[n]|", "Máximo de |H(F)|", "Mínimo de |H(F)|", "Ganancia en continua"}
    wrong = {k: (v, said[k]) for k, v in expected.items() if (said[k] != v if k in exact else v not in said[k])}
    assert not wrong and all(c["ok"] for c in s.checks)


def test_a_misprint_in_an_official_solution_stays_a_mismatch():
    """Final 9-1-2025, ej. 1.7: la solución escribe 15 + 1,667·cos(…): usa amplitud 3, y el enunciado dice 2."""
    s = D.study("y[n] = x[n] + 0.8·y[n−50]", "3 + 2cos(2πn/4)")
    assert s.output[-1]["text"] == "y[n] = 15 + 1,111·cos(2π·0,25·n)"


@pytest.mark.parametrize("system, says", [("y[n] = n·x[n] − x[n−1]", "no es invariante"), ("y[n] = x[n] + 1", "no es lineal"), ("y[n] = x[2n]", "no es invariante"), ("y[n] = x[n]·x[n−1]", "no es lineal"), ("y[n] = x[n]^3", "no es lineal")])
def test_official_classification_of_systems_without_h(system, says):
    """ETH P6.1 (S1 y S3), UT Austin ECE313 2024 P1c y P6b, y Berkeley EE120 2021 P2 n.º 8."""
    assert says in D.study(system, "").error


# --------------------------------------------------------------------------- #
# Lectura
# --------------------------------------------------------------------------- #

@pytest.mark.parametrize("text, num, den, advance", [
    ("y[n] = x[n]", (1,), (1,), 0), ("2y[n] − y[n−1] = 4x[n−1]", (0, 2), (1, F(-1, 2)), 0), ("y[n+1] = x[n]", (0, 1), (1,), 0), ("y[n−1] = x[n]", (1,), (1,), 1), ("y[n] = 0,5·(x[n] + x[n+2])", (F(1, 2), 0, F(1, 2)), (1,), 2),
    ("y[n]=x[n]/3+1e-1x[n-1]", (F(1, 3), F(1, 10)), (1,), 0), ("h[n] = p₃[n−1]", (0, 1, 1, 1), (1,), 0), ("h[n] = p5[−n]", (1,) * 5, (1,), 4), ("h[n]=n u[n]", (0, 1), (1, -2, 1), 0), ("h[n] = 2^(−n)·u[n−1]", (0, F(1, 2)), (1, F(-1, 2)), 0),
    ("H(z) = z/(z−1)²", (0, 1), (1, -2, 1), 0), ("H(z)=z^2", (1,), (1,), 2), ("1/(1-z^-1)", (1,), (1, -1), 0), ("H(z) = 1/z", (0, 1), (1,), 0)])
def test_reading(text, num, den, advance):
    h = W.read_system(text).h
    assert (h.num, h.den, h.advance) == (num, den, advance)


@pytest.mark.parametrize("text", ["", "hola", "y[n]", "y[n] = ", "y[n] = 3", "x[n] = 2", "y[n] = x[n", "y[n] = x[n]] ", "y[n] = x[n] = x[n-1]", "y[n]=x[n]/0", "y[n]=x[n-0.5]", "h[n]=0", "h[n]=u[n]-u[n]", "h[n]=0^n u[n]", "h[n]=0.5^n",
                                  "H(z)=0", "H(z)=1/(z-z)", "H(z)=z^0.5", "H(z)=s+1", "y[n]=x[n-100000]", "h[n]=2^(99999n)u[n]", "H(z)=(z+1)^30000", "y[n]=x[n]" + "(" * 50, "h[n]=n^9u[n]", "🙂", "y[n]=1/x[n]"])
def test_nonsense_is_refused_with_words(text):
    with pytest.raises(SignalsError) as e:
        W.read_system(text)
    assert e.value.message and "Traceback" not in e.value.message
    assert D.study(text, "").error


def test_tones():
    level, tones = W.read_tones("1 + 2cos(2π·0.9·n) + sin(πn) − 3sen(0,5n + 1) + cos(2πn) + 2cos(0.2πn)")
    assert level == pytest.approx(2) and [t.F for t in tones][1] == F(1, 10) and tones[1].size == pytest.approx(4)      # 0,9 es 0,1 vista al muestrear
    got = [level + sum(t.size * math.cos(2 * math.pi * float(t.F) * n + t.phase) for t in tones) for n in range(9)]
    want = [1 + 2 * math.cos(1.8 * math.pi * n) - 3 * math.sin(n / 2 + 1) + 1 + 2 * math.cos(math.pi * n / 5) for n in range(9)]
    assert got == pytest.approx(want)
    for bad in ("n", "cos(n^2)", "0.5^n", "cos(n)·cos(n)", "cos(cos(n))", "tan(n)"):
        with pytest.raises(SignalsError):
            W.read_tones(bad)


# --------------------------------------------------------------------------- #
# Análisis, contra cuentas hechas de otra forma
# --------------------------------------------------------------------------- #

def _made(seed: int) -> tuple[W.Rational, list[complex], list[complex]]:
    """Un sistema al azar hecho a partir de sus polos y ceros, algunos repetidos."""
    r = random.Random(seed)

    def factor() -> tuple[tuple[F, ...], list[complex]]:
        if r.random() < 0.5:
            a = F(r.randint(-9, 9) or 5, 10)
            return (F(1), -a), [complex(a)]
        re, im = F(r.randint(-6, 6), 10), F(r.randint(1, 6), 10)
        return (F(1), -2 * re, re * re + im * im), [complex(re, im), complex(re, -im)]
    out = []
    for _ in range(2):
        p, roots = R.ONE, []
        for _ in range(r.randint(1, 2)):
            f, zs = factor()
            times = r.randint(1, 3)
            p, roots = R.mul(p, R.power(f, times)), roots + zs * times
        out.append((p, roots))
    (num, zeros), (den, poles) = out
    return W.rational(num, den, r.randint(-2, 2)), zeros, poles


@pytest.mark.parametrize("seed", range(40))
def test_random_systems(seed):
    given, zeros, poles = _made(seed)
    num, den, gone = R.reduce(given.num, given.den)
    h = W.rational(num, den, given.advance)
    # las raíces con las que se hizo, menos las que se cancelan
    left_z, left_p = list(zeros), list(poles)
    for z in zeros:
        near = next((p for p in left_p if abs(p - z) < 1e-9), None)
        if near is not None:
            left_p.remove(near)
            left_z.remove(z)
    assert R.degree(gone) == len(zeros) - len(left_z)
    key = lambda z: (round(z.real, 6), round(z.imag, 6))                                           # noqa: E731
    for got, want in ((A.root_groups(h.num), left_z), (A.root_groups(h.den), left_p)):
        found = sorted((g.power for g in got for _ in range(g.times) for g in [g]), key=key) if all(g.gap == 1 for g in got) else sorted((z for g in got for z in g.points() * g.times), key=key)
        assert found == pytest.approx(sorted(want, key=key), abs=1e-9)
    # h[n] contra la recursión escrita aquí
    form, N = A.closed_form(h), 60
    y: list[float] = []
    for n in range(N):
        y.append(float(h.num[n] if n < len(h.num) else 0) - sum(float(h.den[k]) * y[n - k] for k in range(1, min(n, len(h.den) - 1) + 1)))
    assert [form.at(n - h.advance) for n in range(N)] == pytest.approx(y, abs=1e-7 * max(map(abs, y)))
    # Σ|h| contra la suma directa y |H| contra una rejilla
    total, long = A.absolute_sum(h, form), A.respond(h, [1.0], 4000)
    assert total.low - 1e-9 <= sum(map(abs, long)) <= total.high + 1e-9 and total.high - total.low < 1e-6 * total.high
    freq = A.Frequency(h)
    low, high = freq.extremes()

    def H(f: float) -> complex:
        w = cmath.exp(-2j * math.pi * f)
        return sum(float(c) * w ** k for k, c in enumerate(h.num)) / sum(float(c) * w ** k for k, c in enumerate(h.den)) * w ** -h.advance
    grid = [abs(H(i / 6000)) for i in range(3001)]
    assert high.value >= max(grid) * (1 - 1e-9) and high.value == pytest.approx(max(grid), rel=1e-4)
    assert low.value <= min(grid) + 1e-9 * high.value and low.value == pytest.approx(min(grid), abs=2e-3 * high.value)
    for f in (0.03, 0.21, 0.37):
        slope = cmath.phase(H(f + 1e-5) / H(f - 1e-5)) / (2 * math.pi * 2e-5)
        assert freq.at(f) == pytest.approx(H(f)) and freq.delay(f) == pytest.approx(-slope, abs=1e-3 * max(1, abs(slope)))


def test_long_delays_are_one_pole_seen_many_times():
    h = W.read_system("y[n] = x[n] − 0.5x[n−1000] + 0.8y[n−8000]").h
    (pole,), (zero,) = A.root_groups(h.den), A.root_groups(h.num)
    assert (pole.gap, pole.power, zero.gap) == (8000, 0.8 + 0j, 1000)
    assert A.absolute_sum(h, A.closed_form(h)).exact == F(15, 2)
    assert A.Frequency(h).at(1 / 16000) == pytest.approx((1 - 0.5 * cmath.exp(-2j * math.pi / 16)) / 1.8)


def test_edge_of_stability():
    for text, side in (("y[n]=x[n]+y[n-1]", 0), ("y[n]=x[n]+0.99999999y[n-1]", -1), ("y[n]=x[n]+1.00000001y[n-1]", 1), ("H(z)=1/(1-z^-1+z^-2)", 0)):
        h = W.read_system(text).h
        assert max(p.side for p in A.root_groups(h.den)) == side
        assert (A.absolute_sum(h, A.closed_form(h)) is None) == (side >= 0)


def test_linear_phase():
    kinds = {"h[n]=p5[n]": ("I", 2), "h[n]=p4[n+1]": ("II", F(1, 2)), "h[n]=δ[n]-δ[n-2]": ("III", 1), "h[n]=δ[n]-δ[n-1]": ("IV", F(1, 2)), "h[n]=δ[n]+2δ[n-1]": None, "h[n]=0.5^n u[n]": None}
    assert {t: A.linear_phase(W.read_system(t).h) for t in kinds} == kinds


# --------------------------------------------------------------------------- #
# La pantalla
# --------------------------------------------------------------------------- #

@pytest.mark.parametrize("name", [e[0] for e in D.EXAMPLES])
def test_examples(name):
    _id, _name, system, entry = next(e for e in D.EXAMPLES if e[0] == name)
    for rate in ("", "8k"):
        s = D.study(system, entry, rate)
        assert not s.error and not s.output_error and len(s.checks) >= 3 and all(c["ok"] for c in s.checks)
        assert {"roots", "h", "step", "size", "db", "phase", "delay", "out"} <= set(s.plots)
        assert all(math.isfinite(v) for lines in s.plots.values() for c in lines for v in (*c.x, *c.y))
    assert max(s.plots["size"][0].x) == 4000


def test_what_cannot_be_answered_is_said():
    assert "no es estable" in D.study("y[n] = x[n] + 2y[n−1]", "cos(n)").output_error
    assert D.study("y[n] = x[n]", "0.5^n").output_error and D.study("y[n] = x[n]", "").output_error == ""
    assert "frecuencia de muestreo" in D.study("y[n] = x[n]", "", "-3").error.lower()
    s = D.study("H(z) = (1−z^-1)/(1−z^-2)", "u[n]")
    assert any("Se cancelan" in n for n in s.notes) and s.output[-1]["text"] == "No se apaga ni crece: se queda oscilando."
    assert D.study("y[n] = x[n] + y[n−1]", "u[n]").output[-1]["text"].startswith("Crece sin límite: tiene polos repetidos")


def test_all_pass():
    s = D.study("H(z) = (0.5 − z^-1)/(1 − 0.5z^-1)", "cos(0.7n)")
    assert any(r["title"] == "Pasa todo" for r in s.frequency) and s.output[-1]["text"].startswith("y[n] = cos(") and all(c["ok"] for c in s.checks)


def test_the_check_notices_a_wrong_formula(monkeypatch):
    real = A.closed_form
    monkeypatch.setattr(A, "closed_form", lambda h: A.ClosedForm(real(h).spikes, tuple(A.Mode(m.offset, m.gap, m.q, m.order, m.coef * 1.001) for m in real(h).modes)))
    s = D.study("y[n] = x[n] + 0.5y[n−1]", "")
    assert not s.checks[0]["ok"] and any("no coincide" in n for n in s.notes)


def test_the_code_runs_the_same_filter():
    signal = pytest.importorskip("scipy.signal")
    s = D.study("H(z) = (1 + z^-1)/(1 − 0.9z^-1 + 0.2z^-2)", "")
    where: dict = {}
    exec("\n".join(line for line in s.code.splitlines() if line.startswith(("b =", "a ="))), where)
    h = dict(zip(s.plots["h"][0].x, s.plots["h"][0].y, strict=True))
    count = int(max(h)) + 1
    assert count > 5 and list(signal.lfilter(where["b"], where["a"], [1.0] + [0.0] * (count - 1))) == pytest.approx([h[n] for n in range(count)], abs=1e-12)


@pytest.mark.parametrize("text", ["y[n]=x[n]+x[n-1]", "y[n]=x[n]+x[n-4]", "y[n]=x[n]-x[n-4]", "y[n]=x[n]-y[n-4]", "y[n]=x[n]+y[n-3]", "y[n]=x[n]+x[n-2]+x[n-4]", "y[n]=x[n]+x[n-5]+0.5y[n-10]"])
def test_the_extremes_are_where_they_say(text):
    """Con varias muestras de retardo, el cero salía sin repartir: x[n] + x[n−4] decía F = 0,5, y ahí |H| = 2."""
    freq = A.Frequency(W.read_system(text).h)
    for e in freq.extremes():
        for turn in (0, 1, -1):
            for way in (1, -1):
                at = abs(freq.at(way * e.F + turn * e.every))
                assert at > 1e9 if math.isinf(e.value) else at == pytest.approx(e.value, abs=1e-6)
