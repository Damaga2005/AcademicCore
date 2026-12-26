# SPDX-License-Identifier: MIT
"""El modelo a partir de un escalón medido. Los datos se fabrican aquí con la solución de cada ecuación diferencial, sin el motor."""

from __future__ import annotations

import math
import random
from decimal import Decimal

import pytest

from academic_core.application import control_identify as C
from academic_core.application import control_loop
from academic_core.domain.circuits.control import identification as I
from academic_core.domain.circuits.control_models import step_fit as F
from academic_core.domain.circuits.control.errors import ControlError

T = [i * 0.2 for i in range(101)]


def first(t, tau=3.0):
    return 0.0 if t <= 0 else 1 - math.exp(-t / tau)


def two(t, a=4.0, b=1.0):
    return 0.0 if t <= 0 else 1 - (a * math.exp(-t / a) - b * math.exp(-t / b)) / (a - b)


def swing(t, z=0.3, w=1.5):
    s = complex(-z * w, w * math.sqrt(1 - z * z))                       # con los polos complejos, no con la fórmula del motor
    return 0.0 if t <= 0 else 1 - ((s.conjugate() * complex(math.e) ** (s * t) - s * complex(math.e) ** (s.conjugate() * t)) / (s.conjugate() - s)).real


CASES = [(first, "first", {"tau": 3}), (two, "two_poles", {"tau1": 4, "tau2": 1}), (swing, "second", {"zeta": 0.3, "wn": 1.5})]


def made(f, late=0.0, noise=0.0, seed=1, times=T):
    r = random.Random(seed)
    return [5 + 6 * f(t - late) + r.gauss(0, noise) for t in times]


@pytest.mark.parametrize("late", [0.0, 0.9])
@pytest.mark.parametrize(("f", "shape", "own"), CASES)
def test_exact_data_give_back_the_model(f, shape, own, late):
    fit = F.fit_step(T, made(f, late), 3.0, 0.0, shape, late > 0)
    for k, v in {"gain": 2, "y0": 5, "delay": late, **own}.items():
        assert fit.params[k] == pytest.approx(v, abs=1e-5), k
    assert fit.rms < 1e-6


@pytest.mark.parametrize("late", [0.0, 0.9])
@pytest.mark.parametrize(("f", "shape", "own"), CASES)
def test_the_right_shape_is_chosen_with_noise(f, shape, own, late):
    best = F.compare(T, made(f, late, 0.02), 3.0)[0]
    assert (best.shape, best.delayed) == (shape, late > 0)
    for k, v in {"gain": 2, **own}.items():
        assert abs(best.params[k] - v) < 4 * best.errors[k], k


def test_the_errors_are_the_ones_seen_repeating_the_test():
    """60 ensayos con otro ruido: lo que baila cada valor es lo que dice su error, dentro del margen de una muestra de 60 (±9 %, tres veces)."""
    fits = [F.fit_step(T, made(first, 0.9, 0.05, seed), 3.0) for seed in range(60)]
    for k, true in (("gain", 2), ("tau", 3), ("delay", 0.9)):
        got = [f.params[k] for f in fits]
        spread = math.sqrt(sum((v - true) ** 2 for v in got) / len(got))
        said = sum(f.errors[k] for f in fits) / len(fits)
        assert 0.7 < spread / said < 1.35, k


def test_uneven_times_a_later_step_and_a_fall():
    times = [0, 0.5, 1, 1.4, 2.1, 2.3, 3, 4.2, 4.4, 6, 7.5, 9, 11, 12, 15, 18]
    y = [9 - 4 * first(t - 2) for t in times]
    fit = F.fit_step(times, y, 2.0, 2.0, "first", False)
    assert (fit.params["gain"], fit.params["tau"], fit.params["y0"]) == pytest.approx((-2, 3, 9), abs=1e-5)


@pytest.mark.parametrize(("times", "values", "amp"), [(T, [1.0] * len(T), 1), (T[:4], [0, 1, 2, 3], 1), (T, made(first), 0), ([0, 1, 1, 2, 3, 4, 5, 6], [0, 1, 2, 3, 4, 5, 6, 7], 1), (T, [math.nan] * len(T), 1), (T[1:], made(first), 1)])
def test_what_cannot_be_fitted_is_refused(times, values, amp):
    with pytest.raises(ControlError):
        F.fit_step(times, values, amp)


def test_the_reaction_curve_table():
    t = F.reaction_curve(2, 10, 1)                                       # las tablas de Ziegler y Nichols: τ/(K·L) = 5
    assert t["P"]["kp"] == 5 and t["PI"]["kp"] == 4.5 and t["PI"]["ti"] == pytest.approx(10 / 3) and t["PID"] == {"kp": 6, "ti": 2, "td": 0.5}
    with pytest.raises(ControlError):
        F.reaction_curve(2, 10, 0)


@pytest.mark.parametrize("late", ["0", "1"])
def test_the_class_formula_with_delay(late):
    """Con retardo y sin decir el valor final daba τ = 4,86 y L = 0,03 donde son 3 y 1, aun con datos exactos."""
    y = [Decimal(repr(2 * first(t - float(late)))) for t in range(21)]
    fit = I.first_order_fit([Decimal(t) for t in range(21)], y)
    assert (float(fit.gain), float(fit.tau), float(fit.delay)) == pytest.approx((2, 3, float(late)), abs=1e-6)


def table(f, head="t (s), y (V)", late=0.9, noise=0.02):
    return "\n".join([head, *(f"{t:g}, {v:.6f}" for t, v in zip(T, made(f, late, noise)))])


@pytest.mark.parametrize("example", C.EXAMPLES, ids=lambda e: e[0])
def test_the_examples(example):
    f = C.study({"text": example[2], **example[3]})
    assert not f.error and f.shape == {"oven": "first_late", "motor": "first", "mass": "second"}[example[0]]
    assert control_loop.study("tf", {"g": f.loop}).error == ""


def test_time_units_and_the_input_column():
    ms = C.study({"text": table(first, "t (ms), y (V)"), "amp": "3"})
    assert ms.kpi[1]["name"].startswith("Constante") and ms.kpi[1]["value"].startswith("0,00") or "ms" in ms.kpi[1]["value"]
    rows = "\n".join(f"{t:g}; {0 if t < 4 else 3}; {5 + 6 * first(t - 4):.6f}" for t in T)
    for head in ("t (s); u (V); y (V)\n", "t; a; b\n"):                  # con nombre, o porque solo toma dos valores
        f = C.study({"text": head + rows})
        assert f.named and f.given == {"amp": "3", "at": "4"} and f.kpi[0]["value"].startswith("2")


@pytest.mark.parametrize(("text", "more", "said"), [
    ("hola", {}, "dos columnas"), ("t (m), y\n0, 1\n1, 2", {}, "tiempo"), (table(first), {"amp": "0"}, "cero"), (table(first), {"amp": "x"}, "número"), (table(first), {"at": "19.5"}, "7 medidas"),
    ("t, y\n" + "\n".join(f"{t}, 3" for t in range(20)), {}, "no cambia"), ("t, y\n1, 2\n1, 3\n2, 4", {}, "mismo instante"),
    ("t, u, y\n" + "\n".join(f"{t}, {t % 3}, {t}" for t in range(20)), {}, "no es un escalón")])
def test_what_is_wrong_is_said(text, more, said):
    assert said in C.study({"text": text, **more}).error


def test_doubts_are_told():
    short = "t, y\n" + "\n".join(f"{t / 10:g}, {first(t / 10) :.5f}" for t in range(40))
    assert any("antes de que la salida se estabilice" in n for n in C.study({"text": short}).notes)
    wrong = C.study({"text": table(swing, late=0), "amp": "3", "shape": "first"})
    assert any("no parece ruido" in n for n in wrong.notes)
    many = "t, y\n" + "\n".join(f"{t / 100:g}, {first(t / 100):.5f}" for t in range(1500))
    f = C.study({"text": many})
    assert any("una de cada 3" in n for n in f.notes) and f.kpi[0]["value"] in ("1", "0,99999", "1,00000")
    mixed = table(first).split("\n")
    mixed[5], mixed[9] = mixed[9], mixed[5]
    assert any("ordenado" in n for n in C.study({"text": "\n".join(mixed)}).notes)
