# SPDX-License-Identifier: MIT
"""Los ejercicios de Señales: que la solución sea la buena (rehecha aquí con numpy, a partir del enunciado), que se entienda lo que
se escribe y que los despistes se expliquen."""

from __future__ import annotations

import math
import re

import pytest

from academic_core.application import convolution_study, discrete_system
from academic_core.application import signals_drill as X
from academic_core.errors import ValidationError

np = pytest.importorskip("numpy")
SEEDS = range(1, 41)
ALL = [(t, n) for t, _ in X.TOPICS for n, _ in X.LEVELS]


def _numbers(text):
    return [float(v.replace("−", "-").replace(",", ".")) for v in re.findall(r"−?\d+(?:,\d+)?", text)]


def _lists(text):
    return [_numbers(m) for m in re.findall(r"\{([^}]*)\}", text)]


@pytest.mark.parametrize(("topic", "level"), ALL)
def test_every_exercise_can_be_answered(topic, level):
    for seed in SEEDS:
        d = X.make(topic, level, seed)
        assert X.make(topic, level, seed) == d == X.unpack(X.pack(d))
        assert X.check(d, X.said(d)).right, d.ask
        assert d.hints and d.solved and d.ask and "nan" not in str(d.solved) and "  " not in d.ask
        for wrong, why in d.slips:                                  # cada despiste, escrito, dice lo suyo
            meant = [wrong] if d.kind == "seq" and not isinstance(wrong, list) else wrong
            if not X._same(d, X._as(d, meant), d.value):
                mark = X.check(d, X._tell(d, meant))
                assert not mark.right and mark.text, (d.ask, why)
        if d.op == "system":
            assert not discrete_system.study(d.entry[1], "u[n]").error
        elif d.op:
            assert not convolution_study.study(d.op, "n", d.entry[1]["first"], d.entry[1]["second"]).error


def _asked(topic, level, words):
    found = [d for d in (X.make(topic, level, s) for s in range(1, 81)) if words in d.ask]
    assert len(found) >= 10
    return found


def test_convolutions_with_numpy():
    for d in _asked("convolucion", "facil", "todas las muestras") + _asked("convolucion", "media", "desde n ="):
        assert np.allclose(np.convolve(*_lists(d.ask)), d.value)
    for d in _asked("convolucion", "dificil", "circular"):
        x, h = _lists(d.ask)
        assert np.allclose(np.fft.ifft(np.fft.fft(x, 4) * np.fft.fft(h, 4)).real, d.value)
    for d in _asked("convolucion", "dificil", "autocorrelación"):
        x = _lists(d.ask)[0]
        assert np.correlate(x, x, "full")[len(x) - 1 + int(d.said[2])] == pytest.approx(d.value)
    for d in _asked("convolucion", "media", "vale 1 de n = 0"):
        last, a, n = (_numbers(m)[0] for m in re.search(r"a (\d+) y 0.*\((.*?)\)ⁿ.*y\[(\d+)\]", d.ask).groups())
        assert np.convolve(np.ones(int(last) + 1), a ** np.arange(40))[int(n)] == pytest.approx(d.value)


def test_transforms_with_numpy():
    for d in _asked("dft", "media", "DFT de 4 puntos"):
        assert np.allclose(np.fft.fft(_lists(d.ask)[0])[int(d.said[2])], complex(*d.value))
    for d in _asked("respuesta", "media", "F = 1/4"):
        b = _lists(d.ask)[0]
        assert np.allclose(sum(v * np.exp(-0.5j * np.pi * n) for n, v in enumerate(b)), complex(*d.value))
    for d in _asked("dft", "dificil", "ventana de Hann"):
        if "altura" in d.ask:
            L, seen = (_numbers(m)[0] for m in re.search(r"L = (\d+).*altura (\S+),", d.ask).groups())
            w = 0.5 - 0.5 * np.cos(2 * np.pi * np.arange(L) / (L - 1))
            x = d.value * np.cos(2 * np.pi * 0.25 * np.arange(L))    # lejos de 0 y 1/2 para que no se sumen las dos mitades
            assert abs(np.sum(w * x * np.exp(-2j * np.pi * 0.25 * np.arange(L)))) == pytest.approx(seen, rel=0.01)


def _runs(d, x):
    """La salida del sistema de «y[n] = b·x[n] ± a·y[n−1]», calculada muestra a muestra."""
    b, sign, a = re.search(r"y\[n\] = (?:(\S+)·)?x\[n\] ([+−]) (\S+)·y\[n−1\]", d.ask).groups()
    b, a, y = _numbers(b)[0] if b else 1.0, _numbers(a)[0] * (1 if sign == "+" else -1), [0.0]
    for v in x:
        y.append(b * v + a * y[-1])
    return np.array(y[1:])


def test_systems_sample_by_sample():
    for d in _asked("sistemas", "facil", "tiende"):
        assert _runs(d, np.ones(600))[-1] == pytest.approx(d.value)
    for d in _asked("respuesta", "dificil", "transitorio"):
        top, below = re.search(r"cos\((\d*)πn/(\d+)\)", d.ask).groups()
        n = np.arange(4000)
        y = _runs(d, np.cos(np.pi * int(top or 1) * n / int(below)))[-2400:]
        assert math.sqrt(2 * np.mean(y ** 2)) == pytest.approx(d.value)
    for d in _asked("sistemas", "dificil", "H(z)"):
        r1, r2 = (_numbers(p)[0] for p in re.findall(r"1 − \(?([^·)]*)\)?·z", d.ask))
        n = int(d.said[2:-1])
        assert sum(r1 ** k * r2 ** (n - k) for k in range(n + 1)) == pytest.approx(d.value)
    for d in _asked("sistemas", "media", "¿Es estable"):
        poles = np.roots([1, *(_numbers(s + v)[0] if v else (-1 if s == "−" else 1) for s, v in re.findall(r"([+−]) (?:(\d\S*)·)?z⁻[¹²]", d.ask))])
        assert (max(abs(poles)) < 1) == (d.value == "Sí"), d.ask


#: los sistemas de «Propiedades», escritos como programas, sobre una entrada definida en todo n
_N = np.arange(-60, 61)
_AS_CODE = {"y[n] = x[n]·cos(πn/4)": lambda x: lambda n: x(n) * math.cos(math.pi * n / 4), "y[n] = x[n]²": lambda x: lambda n: x(n) ** 2, "y[n] = 3·x[n] + 2": lambda x: lambda n: 3 * x(n) + 2, "y[n] = n·x[n]": lambda x: lambda n: n * x(n),
            "y[n] = x[−n]": lambda x: lambda n: x(-n), "y[n] = x[2n]": lambda x: lambda n: x(2 * n), "y[n] = x[n+1] − x[n]": lambda x: lambda n: x(n + 1) - x(n), "y[n] = Σ x[k], de k = −∞ a n": lambda x: lambda n: sum(x(k) for k in range(-200, n + 1)),
            "y[n] = |x[n]|": lambda x: lambda n: abs(x(n)), "y[n] = e^(x[n])": lambda x: lambda n: math.exp(x(n)), "y[n] = x[n]·x[n−1]": lambda x: lambda n: x(n) * x(n - 1), "y[n] = x[n−2] + u[n]": lambda x: lambda n: x(n - 2) + (n >= 0)}


def test_the_properties_hold_on_examples():
    from academic_core.application.signals_drill_forms import _SYSTEMS
    draw = np.random.default_rng(3).uniform(-1, 1, (2, 1001))
    def one(n):
        return draw[0][n + 500] if abs(n) < 40 else 0.0

    def two(n):
        return draw[1][n + 500] if abs(n) < 40 else 0.0
    assert {t for t, _ in _SYSTEMS} == set(_AS_CODE)
    for text, facts in _SYSTEMS:
        T = _AS_CODE[text]
        y1, y2, both = T(one), T(two), T(lambda n: 2 * one(n) - 3 * two(n))
        late, cut = T(lambda n: one(n - 3)), T(lambda n: one(n) if n <= 5 else two(n))
        cut_low = T(lambda n: one(n) if n <= -5 else two(n))
        assert facts["lineal"][0] == all(abs(both(n) - 2 * y1(n) + 3 * y2(n)) < 1e-9 for n in _N), text
        assert facts["invariante"][0] == all(abs(late(n) - y1(n - 3)) < 1e-9 for n in _N), text
        assert facts["causal"][0] == (all(abs(cut(n) - y1(n)) < 1e-9 for n in _N if n <= 5) and all(abs(cut_low(n) - y1(n)) < 1e-9 for n in _N if n <= -5)), text
        grows = T(lambda n: 1.0 if n >= 0 else 0.0)
        assert facts["estable"][0] == (abs(grows(150)) < 20), text


def test_sampling_by_brute_force():
    for d in _asked("muestreo", "facil", "sin filtro previo"):
        f, fm = (1000 * _numbers(m)[0] for m in re.search(r"tono de (\S+) kHz se muestrea a (\S+) kHz", d.ask).groups())
        n = np.arange(50)
        assert 0 <= d.value <= fm / 2 and np.allclose(np.cos(2 * np.pi * f * n / fm), np.cos(2 * np.pi * d.value * n / fm))
    for d in _asked("muestreo", "dificil", "solo ocupa"):
        lo, hi = _numbers(d.ask)[:2]

        def clear(fm):
            return all(min(hi, k * fm - lo) - max(lo, k * fm - hi) <= 1e-9 for k in range(1, 200))
        rates = np.arange(1.0, 2 * hi + 1, 0.01)
        assert clear(d.value / 1000) and min(r for r in rates if clear(r)) == pytest.approx(d.value / 1000, abs=0.011)
    for d in _asked("respuesta", "media", "elimina"):
        sign, L = re.search(r"x\[n\] ([+−]) x\[n−(\d+)\]", d.ask).groups()
        size = [abs(1 + (1 if sign == "+" else -1) * np.exp(-2j * np.pi * F * int(L))) for F in (d.value, *np.linspace(0.02, d.value * 0.95, 30))]
        assert size[0] < 1e-9 and min(size[1:]) > 0.05


def test_noise_and_filters():
    draw = np.random.default_rng(7)
    for d in _asked("ruido", "dificil", "Ruido blanco")[:12]:
        s = _numbers(d.ask.split("varianza")[1])[0]
        h = _lists(d.ask)[0] if "{" in d.ask else _numbers(re.search(r"\((0.*?)\)ⁿ", d.ask)[1])[0] ** np.arange(60)
        assert np.var(np.convolve(draw.normal(0, math.sqrt(s), 400_000), h, "valid")) == pytest.approx(d.value, rel=0.03)
    for d in _asked("filtros", "dificil", "Butterworth"):
        fm, fp, ap, fa, aa = (_numbers(m)[0] for m in re.search(r"= (\S+) kHz deja pasar hasta (\S+) kHz con (\S+) dB.*desde (\S+) kHz atenúa al menos (\S+) dB", d.ask).groups())
        wp, wa = math.tan(math.pi * fp / fm), math.tan(math.pi * fa / fm)

        def falls(N):                                               # justo en el límite de la banda de paso, ¿cuánto cae en la otra?
            return 10 * math.log10(1 + (10 ** (ap / 10) - 1) * (wa / wp) ** (2 * N))
        assert falls(d.value) >= aa > falls(d.value - 1), d.ask


@pytest.mark.parametrize(("text", "wanted"), [("−3/4", -0.75), ("2,5·10^−3", 0.0025), ("2.5e-3", 0.0025), ("√2/2", math.sqrt(0.5)), ("√(1/4)", 0.5), ("π/4", math.pi / 4), ("2π", 2 * math.pi), ("1 − 2j", 1 - 2j), ("1-2i", 1 - 2j), ("j", 1j), ("−j", -1j),
                                              ("1 + j2", 1 + 2j), ("2·√3", 2 * math.sqrt(3)), ("8,138·10⁻⁵", 8.138e-5), ("(1+2j)/2", 0.5 + 1j), ("3²", 9)])
def test_what_is_written(text, wanted):
    assert X.value(text) == pytest.approx(wanted)


@pytest.mark.parametrize("text", ["hola", "1/0", "2**9999", "__import__('os')", "9" * 500, "(" * 200, "1 2", "=", "nan", "inf", "1e999"])
def test_nonsense_is_an_error_not_a_failure(text):
    for topic, level in (("senales", "facil"), ("dft", "media"), ("convolucion", "facil"), ("propiedades", "facil"), ("muestreo", "facil")):
        if topic != "convolucion" or text != "1 2":                 # dos números sí son una lista
            with pytest.raises(ValidationError):
                X.check(X.make(topic, level, 2 if topic == "senales" else 1), text)


def test_units_and_lists():
    d = X.make("muestreo", "facil", 1)                              # 7 kHz a 10 kHz: se oyen 3 kHz
    assert all(X.check(d, t).right for t in ("3000", "3 000 Hz", "3 kHz", "3kHz", "f = 3,0 kHz", "0,003 MHz"))
    assert not X.check(d, "3").right and "factor 1000" in X.check(d, "3").text
    with pytest.raises(ValidationError, match="va en Hz"):
        X.check(d, "3 s")
    d = X.make("convolucion", "facil", 1)                           # {4; 5; 13; 3}
    assert all(X.check(d, t).right for t in ("4 5 13 3", "{4, 5, 13, 3}", "y[n] = {↑4; 5; 13; 3}", "4,5,13,3", "[4 5 13 3]", "4; 5; 13; 6/2"))
    assert X.check(d, "4 5 13").text == "Has puesto 3 números y tienen que ser 4."
    assert X.check(d, "4 5 12 3").text == "Falla el número 3." and X.check(d, "−4 −5 −13 −3").text == X.SIGN
    d = X.make("dft", "media", 1)                                   # 1 − 3j
    assert X.check(d, "1-3j").right and X.check(d, "1 - 3i").right and "signo de la j" in X.check(d, "1+3j").text and "parte real" in X.check(d, "1+5j").text
    d = X.make("propiedades", "facil", 1)
    assert X.check(d, "NO").right and not X.check(d, "sí").right


def test_there_is_variety():
    for topic, level in ALL:
        assert len({X.make(topic, level, s).ask for s in range(1, 101)}) >= 12, (topic, level)
