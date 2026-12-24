# SPDX-License-Identifier: MIT
"""«Señales y Fourier»: lectura de x(t), integrales por tramos y problemas con solución oficial."""

from __future__ import annotations

import cmath
import math
import random
from fractions import Fraction as Fr

import pytest

from academic_core.application import fourier_study as S
from academic_core.domain.signals import exact_fourier as F
from academic_core.domain.signals import piecewise_exponential as P
from academic_core.domain.signals.continuous_text import read_wave
from academic_core.domain.signals.errors import SignalsError

np = pytest.importorskip("numpy")
NODES = np.polynomial.legendre.leggauss(14)


def _integral(f, marks, step=0.05):
    """Gauss entre marcas; ``f`` recibe un número."""
    total = 0j
    for a, b in zip(marks, marks[1:], strict=False):
        n = max(1, math.ceil((b - a) / step))
        h = (b - a) / n
        total += sum(w * h / 2 * f(a + h * (i + 0.5) + h / 2 * x) for i in range(n) for x, w in zip(*NODES, strict=True))
    return total


# --------------------------------------------------------------------------- #
# Regla 11: se escribe el enunciado y se compara con la solución oficial
# --------------------------------------------------------------------------- #

def _sinc(x):
    return 1.0 if not x else math.sin(math.pi * x) / (math.pi * x)


#: (fuente, señal, periodo, unidad, {k: módulo oficial de a_k}, {KPI: texto}). Las fórmulas de la derecha son las que
#: escribe cada solución; las cifras sueltas, las suyas, a la precisión impresa. Fuentes: docs/labs/SIGNALS_EXAMENES_*.md.
SERIES = (
    ("UPC SiS, final 9-1-2025, ej. 2 (puerta)", "Π((t − T/4)/(T/2))", "200", "µs", {0: 0.5, 1: 0.5 * abs(_sinc(0.5)), 2: 0, 3: 0.5 * abs(_sinc(1.5)), 4: 0}, {}),
    ("UPC SiS, final 16-6-2021, ej. 2", "Π(t) − Π(t − 2)", "4", "s", {0: 0, 1: 0.4502, 2: 0, 3: 0.1501, 4: 0, 5: 0.0900, 7: 0.0643}, {"Potencia media": "0,5"}),
    ("UPC SiS, parcial 20-12-2021, ej. 2", "Λ(t)", "4", "s", {0: 0.25, 1: 0.2026, 2: 0.1013}, {"Potencia media": "1/6"}),
    ("UPC SiS, 2.º control 21-12-2021, ej. 2", "4Λ(t)", "4", "s", {0: 1, 1: 0.8106, 2: 0.4053, 3: 0.0901, 4: 0, 5: 0.0324, 6: 0.0450, 7: 0.0165, 8: 0}, {"Potencia media": "8/3"}),
    ("UPC SiS, 1.er control 24-3-2023, ej. 3", "2Λ(t/2)", "3", "s", {0: 4 / 3, 1: 0.2280, 2: 0.0570, 3: 0, 4: 0.0142, 5: 0.0091}, {}),
    ("UPC SiS, parcial 20-12-2022, ej. 2", "Π(t − 0,5)", "2", "s", {}, {"Potencia media": "0,5"}),
    ("UPC SiS, parcial 20-12-2023, ej. 2", "Π(t) − Π(t − 1)", "2", "s", {0: 0, 1: 2 / math.pi, 2: 0, 4: 0}, {}),
    ("UPC SiS, 2.º parcial 18-12-2024, ej. 2", "2Π((t+T/4)/(T/2)) − 2Π((t−T/4)/(T/2))", "1", "ms", {0: 0, **{k: math.pi * k * _sinc(k / 2) ** 2 for k in (1, 2, 3, 4, 5)}}, {"Potencia media": "4"}),
    ("UPC SiS, 2.º parcial 23-12-2025, ej. 2", "4Π((t+T/4)/(T/2))", "1", "s", {0: 2, **{k: 2 * abs(_sinc(k / 2)) for k in (1, 2, 3, 4, 5)}}, {"Potencia media": "8"}),
    ("TU Delft, resit 8-7-2024, Q3", "e^t", "2π", "s", {}, {}),
    ("Berkeley EE120 2021, P4.3", "t·Π((t − 1)/2)", "2", "s", {0: 1, 1: 1 / math.pi, 2: 1 / (2 * math.pi), 3: 1 / (3 * math.pi)}, {}),
    ("Meiji, final de Fourier 2024, Q1 f", "(1/2)·t·|t|·Π(t/T)", "2π", "s", {0: 0, 1: (math.pi ** 2 - 4) / (2 * math.pi), 2: math.pi / 4}, {}),
    ("Meiji, final de Fourier 2024, Q1 g", "|t|·Π(t/T)", "2π", "s", {0: math.pi / 2, 1: 2 / math.pi, 2: 0, 3: 2 / (9 * math.pi), 4: 0}, {}),
)


def _value(text: str) -> float:
    """Un módulo de la tabla de la pantalla, a número."""
    t = text.replace("−", "-").replace(",", ".").replace("π²", "*(pi*pi)").replace("π", "*pi").replace("(*", "(").replace("/*", "/").replace("·10⁻⁴", "e-4").replace("·10⁻³", "e-3")
    return float(eval(t.lstrip("*") if t.startswith("*") else t, {"pi": math.pi}))                  # noqa: S307 - texto de la propia pantalla


@pytest.mark.parametrize("source, signal, period, unit, sizes, kpi", SERIES, ids=[r[0] for r in SERIES])
def test_official_series(source, signal, period, unit, sizes, kpi):
    if signal == "e^t":
        signal = "e^t·Π(t/T)"                                            # «en (−π, π)»
    s = S.study(signal, period, unit)
    assert not s.error and all(c["ok"] for c in s.checks)
    got = {int(r[0].strip("±")): _value(r[2]) for r in s.table}
    for k, want in sizes.items():
        assert got[k] == pytest.approx(want, abs=6e-5), (source, k)
    said = {k["name"]: k["value"] for k in s.kpi}
    assert {n: said[n] for n in kpi} == kpi


def test_official_exponential_series():
    """TU Delft Q3: P = (e^2π − e^−2π)/4π y X_k = (−1)^k(e^π − e^−π)/(2π(1 − jk))."""
    p = F.periodic(read_wave("e^t·Π(t/T)", 2 * math.pi), 2 * math.pi)
    assert p.power() == pytest.approx((math.exp(2 * math.pi) - math.exp(-2 * math.pi)) / (4 * math.pi), rel=1e-12)
    for k in range(-4, 5):
        assert p.coefficient(k) == pytest.approx((-1) ** k * (math.exp(math.pi) - math.exp(-math.pi)) / (2 * math.pi * (1 - 1j * k)), rel=1e-12)


#: (fuente, señal, unidad, KPI, trozo de la fórmula)
SINGLE = (
    ("UPC SiS, final 31-5-2023, ej. 1: h(t), T = 25 ms", "2Π((t − 12,5)/25)", "ms", {"Área = X(0)": "50"}, "X(f) = 50·sinc(25f)·e^(−j25πf)"),
    ("UPC SiS, 1.er control 28-10-2021, ej. 1", "e^(−t/2)·u(t)", "s", {"Banda a −3 dB": "0,07958 Hz", "Área = X(0)": "2"}, "X(f) = 1/(0,5 + j2πf)"),
    ("UPC SiS, 1.er control 2-11-2021, ej. 1", "100e^(−200t)·u(t)", "s", {"Banda a −3 dB": "31,83 Hz", "Área = X(0)": "0,5"}, "X(f) = 100/(200 + j2πf)"),
    ("UPC SiS, 1.er control 22-10-2014, ej. 3", "2Λ(2t)", "s", {"Energía": "4/3"}, ""),
    ("UPC SiS, 1.er control 22-10-2014, ej. 4", "2Λ(2t) + (1/2)·2Λ(2(t − 1))", "s", {"Energía": "5/3"}, ""),
    ("UPC QT, parcial 3-11-2025, ej. 1.3", "2Π(t)", "s", {"Energía": "4"}, ""),
    ("UPC QT, parcial 3-11-2025, ej. 1.4", "2Π(t) + (1/2)·2Π(t − 1)", "s", {"Energía": "5"}, ""),
    ("UPC SiS, parcial 20-12-2022, ej. 2", "Π(t − 0,5)", "s", {"Energía": "1"}, ""),
)


@pytest.mark.parametrize("source, signal, unit, kpi, law", SINGLE, ids=[r[0] for r in SINGLE])
def test_official_transforms(source, signal, unit, kpi, law):
    s = S.study(signal, "", unit)
    assert not s.error and all(c["ok"] for c in s.checks)
    said = {k["name"]: k["value"] for k in s.kpi}
    assert {n: said[n] for n in kpi} == kpi and law in s.transform[0]["text"]


def test_official_energy_of_a_cut_exponential():
    """TU Delft Q1: x = e^−t·[u(t−5) − u(t−6)], E = (e^−10 − e^−12)/2."""
    assert F.energy(read_wave("e^(−t)·[u(t−5) − u(t−6)]")) == pytest.approx((math.exp(-10) - math.exp(-12)) / 2, rel=1e-12)


def test_official_filtered_square_wave():
    """UPC QT, parcial 3-11-2025, ej. 2: cuadrada ±2 de 20 ms y paso bajo entre 50 y 150 Hz: 2,5465·cos(2π50t), P = 3,2423."""
    s = S.study("2Π(t/10) − 2Π((t − 10)/10)", "20", "ms", 10, "low", "0,1")
    said = {r["title"]: r["text"] for r in s.filtered}
    assert said["Salida"] == "y(t) = (8/π)·cos(πt/10)" and 8 / math.pi == pytest.approx(2.5465, abs=5e-5)
    assert "= 32/π²" in said["Potencia de salida"] or "3,242" in said["Potencia de salida"]


# --------------------------------------------------------------------------- #
# Contra una integración numérica hecha aquí
# --------------------------------------------------------------------------- #

def _random_signal(r: random.Random) -> str:
    def num(lo, hi):
        return f"{Fr(r.randint(lo * 4, hi * 4) or 1, 4)}"
    rows = []
    for _ in range(r.randint(1, 3)):
        c, t0, w = num(-3, 3), num(-2, 2), Fr(r.randint(1, 10), 4)
        rows.append(r.choice([f"({c})Π((t−({t0}))/({w}))", f"({c})Λ((t−({t0}))/({w}))", f"({c})t·Π((t−({t0}))/({w}))", f"({c})e^(−{w}·t)u(t−({t0}))", f"({c})cos(2π{w}t+1)·Π((t−({t0}))/2)",
                              f"({c})e^(−|t−({t0})|/({w}))", f"({c})t²Λ(t/({w}))", f"({c})e^(t/2)·Π(t)", f"({c})·t·e^(−2t)·u(t)", f"({c})sen(3t)²·Λ(t/({w}))"]))
    return " + ".join(rows)


@pytest.mark.parametrize("seed", range(30))
def test_random_signals(seed):
    r = random.Random(seed)
    text = _random_signal(r)
    w = read_wave(text)
    ends = sorted({float(e) for e in P.edges(w.bits)} | {-90.0, 90.0} if any(math.inf in (b.hi, -b.lo) for b in w.bits) else {float(e) for e in P.edges(w.bits)})
    s = F.spectrum(w)
    size = _integral(lambda t: abs(w.run(t)), ends, 0.2).real or 1.0
    for f in (0.0, 0.37, -1.6):
        assert s.at(f) == pytest.approx(_integral(lambda t, f=f: w.run(t) * cmath.exp(-2j * math.pi * f * t), ends, 0.2), abs=1e-7 * size), text
    assert F.energy(w) == pytest.approx(_integral(lambda t: w.run(t) ** 2, ends, 0.2).real, rel=1e-7), text
    T = Fr(r.randint(2, 12), 4)
    p = F.periodic(w, T)
    turns = range(-math.ceil(95 / T), math.ceil(95 / T) + 1) if len(ends) and ends[0] == -90 else range(-60, 61)

    def per(t):
        return sum(w.run(t + m * float(T)) for m in turns)
    marks = [float(m) for m in sorted({Fr(0), T, *P.edges(p.one)})]
    for t in (0.123, 0.417 * float(T), 0.93 * float(T)):
        assert p.at(t) == pytest.approx(per(t), abs=1e-7 * size), text
    k = r.randint(1, 6)
    assert p.coefficient(k) == pytest.approx(_integral(lambda t: per(t) * cmath.exp(-2j * math.pi * k * t / float(T)), marks, 0.2) / float(T), abs=1e-7 * size), text
    assert p.power() == pytest.approx(_integral(lambda t: per(t) ** 2, marks, 0.2).real / float(T), rel=1e-6, abs=1e-9 * size ** 2), text
    assert p.correlation(0.3) == pytest.approx(sum(abs(p.coefficient(k)) ** 2 * math.cos(2 * math.pi * k * 0.3 / float(T)) for k in range(-250, 251)), abs=2e-2 * p.power() + 1e-12), text
    law = S.formula(w, w.bits)
    if law:
        assert all(law.at(f) == pytest.approx(s.at(f), abs=1e-8 * size) for f in (0.0, 0.21, -3.3)), text


@pytest.mark.parametrize("text, at", [("sinc(3t)", lambda f: (abs(f) < 1.5) / 3), ("sinc²(2t)", lambda f: max(0, 1 - abs(f) / 2) / 2), ("sinc(t)·sinc(3t)", lambda f: min(1, max(0, 2 - abs(f))) / 3),
                                      ("sinc(t − 1)·cos(2π·5t)", lambda f: ((abs(f - 5) < 0.5) + (abs(f + 5) < 0.5)) / 2 * cmath.exp(-2j * math.pi * f))])
def test_band_limited(text, at):
    w = read_wave(text)
    for f in (0.0, 0.3, 1.2, 1.9, 4.8, -5.2):
        assert F.spectrum(w).at(f) == pytest.approx(at(f), abs=1e-12)
    ts = np.linspace(-300, 300, 600001)
    assert F.energy(w) == pytest.approx(sum(w.run(float(t)) ** 2 for t in ts[::20]) * 0.02, rel=5e-3)


def test_what_lasts_forever():
    s = F.spectrum(read_wave("3 + 4cos(2π·2t + 1) + Π(t)"))
    assert dict(s.lines) == pytest.approx({-2.0: 2 * cmath.exp(-1j), 0.0: 3, 2.0: 2 * cmath.exp(1j)}) and s.at(0.0) == pytest.approx(1)
    step = F.spectrum(read_wave("u(t)"))
    assert step.lines == ((0.0, 0.5),) and step.at(2.0) == pytest.approx(1 / (4j * math.pi))
    assert F.spectrum(read_wave("sign(t)")).lines == () and F.power(read_wave("5cos(3t)·u(t) + Π(t)")) == pytest.approx(25 / 4)
    assert F.own_period(read_wave("cos(2π·3t) + cos(2π·4,5t) + 2")) == Fr(2, 3) and F.own_period(read_wave("cos(t)")) == pytest.approx(2 * math.pi)
    assert F.own_period(read_wave("cos(t) + cos(πt)")) is None and F.own_period(read_wave("3")) is None


def test_impulses():
    p = F.periodic(read_wave("δ(t) + 2δ(2t − 1)"), Fr(1))
    assert [p.coefficient(k) for k in range(3)] == pytest.approx([2, 0, 2]) and p.power() == math.inf
    w = read_wave("t²·δ(t − 3)")
    assert w.deltas == ((3, 9),)
    with pytest.raises(SignalsError):
        read_wave("δ(t)·u(t)")


# --------------------------------------------------------------------------- #
# Lectura y pantalla
# --------------------------------------------------------------------------- #

@pytest.mark.parametrize("text", ["", "hola", "x(t)", "3n", "sinc(t)Π(t)", "e^(−t²)", "1/t", "1/0", "Π(3)", "Π(t²)", "((((", "|t", "cos(t", "t^0.5", "0^t", "(−2)^t", "j·t", "e^(700)", "δ(t)²", "Π(t)Π(t−5)", "9^9^9", "y = 3", "sinc(t)^3", "+" * 500, "🙂", "sen(t)/t", "Λ", "cos(cos(t))"])
def test_nonsense_is_refused_with_words(text):
    s = S.study(text, "")
    assert s.error and "Traceback" not in s.error and not s.kpi


@pytest.mark.parametrize("text, period", [("t", "1"), ("t·u(t)", ""), ("e^t", ""), ("Π(t)", "0"), ("Π(t)", "−2"), ("Π(t)", "t"), ("Π(t)", "x"), ("Π(t/T)", ""), ("cos(2πt)", "0,3"), ("u(t)", "2"), ("sinc(t)", "100000"), ("e^(−t/10^9)·t·u(t)", "1"), ("Π(t/10^8)", "0,001"), ("Π(t)", "10^20")])
def test_what_does_not_converge_or_repeat(text, period):
    assert S.study(text, period).error


@pytest.mark.parametrize("name", [e[0] for e in S.EXAMPLES])
def test_examples(name):
    _id, _name, text, period, unit = next(e for e in S.EXAMPLES if e[0] == name)
    s = S.study(text, period, unit)
    assert not s.error and not s.notes[1:] and len(s.checks) >= 3 and all(c["ok"] for c in s.checks)
    assert s.periodic == (name in ("pulses", "rectified", "triangles", "saw", "tones"))
    assert {"x", "size", "db", "phase", "density", "corr"} <= set(s.plots)
    assert all(math.isfinite(v) for lines in s.plots.values() for c in lines for v in (*c.x, *c.y))


def test_series_in_words():
    said = {r["title"]: r["text"] for r in S.study("2Λ(t/(T/4))", "4").series}
    assert said["a_k = X_b(k/T)/T"] == "a_k = 0,5·sinc²(k/4)" and said["Los que faltan"] == "Son 0 los múltiplos de 4." and "1/k²" in said["Cómo caen"]
    said = {r["title"]: r["text"] for r in S.study("t·Π((t − 1/2))", "1").series}
    assert said["a_k = X_b(k/T)/T"] == "a_k = −1/(j2πk); en k = 0 vale 0,5"
    said = {r["title"]: r["text"] for r in S.study("8cos(2πt/T)·Π(t/(T/2))", "1").series}
    assert said["Los que faltan"] == "Son 0 los impares, salvo k = ±1." and "par" in said["Simetría"]
    assert "Simetría" not in {r["title"] for r in S.study("Π((t − 1/8)·4)", "1").series}


def test_period_and_constant():
    s = S.study("3 + Π(t)", "4")
    assert s.table[0][2] == "3,25" and all(c["ok"] for c in s.checks) and any("se toman una vez" in n for n in s.notes)
    assert any("ya se repite cada 0,2" in n for n in S.study("cos(2π·5t)", "1").notes)


def test_filters():
    square = "Π(2t) − Π(2t − 1)"
    whole = S.study(square, "1")
    P0 = 1.0
    a = {k: 2 / math.pi / k * (1 if k % 4 == 1 else -1) for k in range(1, 4001, 2)}
    assert whole.kpi[0]["value"] == "1"

    def power(kind, low, high=""):
        s = S.study(square, "1", "s", 10, kind, low, high)
        assert not s.filter_error, s.filter_error
        text = next(r["text"] for r in s.filtered if r["title"] == "Potencia de salida")
        return _value(text.split(" = ")[-1].split(", el")[0])
    assert power("low", "4") == pytest.approx(2 * (a[1] ** 2 + a[3] ** 2), rel=1e-3)
    assert power("high", "4") == pytest.approx(P0 - 2 * (a[1] ** 2 + a[3] ** 2), rel=1e-3)
    assert power("band", "2", "6") == pytest.approx(2 * (a[3] ** 2 + a[5] ** 2), rel=1e-3)
    assert power("stop", "2", "6") == pytest.approx(P0 - 2 * (a[3] ** 2 + a[5] ** 2), rel=1e-3)
    assert power("rclow", "2") == pytest.approx(2 * sum(v * v / (1 + (k / 2) ** 2) for k, v in a.items()), rel=1e-3)
    assert power("rchigh", "2") == pytest.approx(2 * sum(v * v * (k / 2) ** 2 / (1 + (k / 2) ** 2) for k, v in a.items()), rel=2e-3)
    for bad in (("low", ""), ("low", "3"), ("band", "5", "2"), ("band", "2", ""), ("low", "−1"), ("low", "x")):
        s = S.study(square, "1", "s", 10, *bad)
        assert s.filter_error and s.kpi
    assert S.study("Π(t)", "", "s", 10, "low", "1").filter_error


def test_the_check_notices_a_wrong_formula(monkeypatch):
    monkeypatch.setattr(F, "by_table", lambda items, f, real=F.by_table: 1.001 * real(items, f))
    for period in ("", "3"):
        s = S.study("Π(t)", period)
        assert not s.checks[0]["ok"] and any("no coincide" in n for n in s.notes)


@pytest.mark.parametrize("text, period", [("4Π((t + T/4)/(T/2))", "10"), ("t²·Λ(t)", "3"), ("|t|·Π(t/T)", "2"), ("e^(−3|t − 1|)", ""), ("cos(2π·3t) + 1", "")])
def test_the_code_gives_the_same(text, period, capsys):
    s = S.study(text, period)
    where: dict = {}
    exec(s.code, where)                                                  # noqa: S102 - el código que se enseña
    if s.periodic:
        assert [abs(v) for v in where["a"][:8]] == pytest.approx([_value(r[2]) for r in s.table[:8]], abs=1e-3)
    else:
        assert where["X"](0).real == pytest.approx(_value(next(k["value"] for k in s.kpi if k["name"].startswith("Área"))), rel=1e-4)
