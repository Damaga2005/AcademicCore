# SPDX-License-Identifier: MIT
"""«Control»: el lazo contra SciPy y NumPy, contra fórmulas de libro y contra el motor por otro camino."""

from __future__ import annotations

import math
from decimal import Decimal as D
from fractions import Fraction

import numpy as np
import pytest

from academic_core.application import control_loop as C
from academic_core.application.circuit_rig import RigError
from academic_core.application.ratio_input import parse_ratio
from academic_core.domain.circuits.circuits.estabilidad import solve_estabilidad
from academic_core.domain.circuits.control import loop_study as S
from academic_core.domain.circuits.control.digital_loop import digital
from academic_core.domain.circuits.control.locus_track import track
from academic_core.domain.circuits.control.plots import sample_locus
from academic_core.domain.circuits.control.poly import make_polynomial
from academic_core.domain.circuits.control.ratio import UNIT, Ratio, poly_text, ratio_text
from academic_core.domain.circuits.control.stability import routh_of_poly

MOTOR = "1/(s(0.1s+1)(0.01s+1))"
#: Plantas con nada en común: integrador, resonancia, fase no mínima, inestable, doble integrador, MHz, cero en el origen.
PLANTS = [MOTOR, "20/((s+1)(s+2)(s+5))", "100/(s(s^2+0.4s+100))", "24(1-s/20k)/(1+s/1k+(s/2k)^2)", "3(s+4)/(s^2-1)", "2(s+1)/s^2", "500/((1+s/6M)(1+s/60M)(1+s/90M))", "5s/(s+1)^2", "(s+3)/(s+1)"]


def _loop(text: str, c: Ratio = UNIT, h: str = "") -> S.Loop:
    return S.Loop(c, parse_ratio(text), parse_ratio(h) if h else UNIT)


def _np(r: Ratio) -> tuple[list[float], list[float]]:
    return [float(x) for x in r.num], [float(x) for x in r.den]


# -- lo escrito -----------------------------------------------------------------------------------------
@pytest.mark.parametrize("text", ["10(s+2)/(s(s²+3s+9))", "1/s", "2k/(s+1.5k)", "-(s-1)^2/(s+1)**3", "1/(1+s/10)(1+s/20)", "s^-1 + 2", "3·s/(4 − s)", "1/(s+1) + 1/(s+1) - 2s/(s+3)", "2,5e3/(s+1u)", "[s+1]/[s+2]"])
def test_a_written_function_means_what_python_says(text):
    import re
    r = parse_ratio(text)
    code = text.replace("²", "**2").replace("^", "**").replace("·", "*").replace("−", "-").replace(",", ".").replace("[", "(").replace("]", ")")
    code = re.sub(r"([\d.]+)k", r"(\1*1e3)", code)
    code = re.sub(r"([\d.]+)u", r"(\1*1e-6)", code)
    code = re.sub(r"(?<=[\d)])\s*(?=[(s])", "*", code)
    code = re.sub(r"s\(", "s*(", code)
    for s in (0.7, 2.31, -5.2):
        num, den = _np(r)
        assert np.polyval(num, s) / np.polyval(den, s) == pytest.approx(eval(code, {"s": s}), rel=1e-12)  # noqa: S307 - texto de esta prueba


@pytest.mark.parametrize("text", ["", "s+", "(s+1", "s+1)", "1/0", "1/(s-s)", "2^s", "s^1.5", "s^99", "x+1", "import os", "s//2", "()", "1e999999999", "((((s+1)^9)^9)^9)", "1e-999999999/s", "(((((9^16)^16)^16)^16)^16)/s", "0^-1", "s" * 500])
def test_what_is_not_a_function_is_refused(text):
    with pytest.raises((RigError, C.ControlError, ArithmeticError)) as e:
        parse_ratio(text)
    assert not isinstance(e.value, MemoryError)
    assert C.study("tf", {"g": text}).error if text else True


def test_a_function_is_written_back_the_same():
    r = parse_ratio("(1000s^3 - s + 0.5)/(1.2e-9s^2+s)")
    assert ratio_text(r) == "(1000s³ − s + 0,5)/(1,2·10⁻⁹·s² + s)"
    assert poly_text((Fraction(-1), Fraction(0))) == "−s" and poly_text((Fraction(0),)) == "0" and ratio_text(parse_ratio("2s/s")) == "2s/(s)"


# -- frecuencia -----------------------------------------------------------------------------------------
@pytest.mark.parametrize("text", PLANTS)
def test_the_curve_is_scipys(text):
    signal = pytest.importorskip("scipy.signal")
    loop = _loop(text)
    c = loop.curve
    num, den = _np(loop.g)
    w = [float(x) for x in c.w]
    _w, mag, phase = signal.bode((num, den), w)
    assert np.max(np.abs(np.array([float(x) for x in c.gain]) - mag)) < 1e-6
    away = (np.array([float(x) for x in c.phase]) - phase) / 360
    assert np.max(np.abs(away - np.round(away))) < 1e-6                      # la misma fase, salvo vueltas enteras
    assert np.max(np.abs(np.diff([float(x) for x in c.phase]))) < 181


@pytest.mark.parametrize(("text", "start"), [("1/s", -90), ("1/s^2", -180), ("1/(s+1)", 0), ("-1/(s+1)", -180), ("s/(s+1)^2", 90), ("1/(s^2-1)", -180), ("(1-0.5s)/(s+1)", 0)])
def test_the_phase_starts_where_it_should(text, start):
    assert float(_loop(text).curve.phase[0]) == pytest.approx(start, abs=2)


@pytest.mark.parametrize(("k", "p", "z"), [("20", (10, 100, 1000), ()), ("300", (10, 1000), ()), ("50", (1, 10, 100), (30,)), ("200", (10, 100, 1000), ())])
def test_margins_are_the_ones_of_the_old_solver(k, p, z):
    loop = S.Loop(UNIT, S.from_corners(D(k), [D(x) for x in p], [D(x) for x in z]))
    old = solve_estabilidad(D(k), tuple(map(D, p)), tuple(map(D, z)))
    assert loop.stable == old.estable
    assert abs(loop.phase_margin.margin - old.margen_fase) < D("1e-6") and abs(loop.phase_margin.w / old.omega_cruce_ganancia - 1) < D("1e-8")
    if old.margen_ganancia is not None:
        assert abs(loop.phase_crossings[0].margin / old.margen_ganancia - 1) < D("1e-6")
        assert abs(loop.gain_range[0][1] * D(k) / old.k_critico - 1) < D("1e-6")
    if old.sobreimpulso is not None:
        assert float(loop.measures.overshoot) * 100 == pytest.approx(float(old.sobreimpulso), abs=0.05)


@pytest.mark.parametrize("text", [p for p in PLANTS if _loop(p).stable])
def test_sensitivity_and_bandwidth_by_brute_force(text):
    loop = _loop(text)
    num, den = _np(loop.g)
    w = np.geomspace(float(loop.curve.w[0]), float(loop.curve.w[-1]), 200001)
    L = np.polyval(num, 1j * w) / np.polyval(den, 1j * w)
    peak, _where = loop.sensitivity
    assert float(peak) == pytest.approx(np.max(1 / np.abs(1 + L)), rel=1e-4)
    if loop.bandwidth:
        T = np.abs(L / (1 + L))
        rest = abs(float(loop.dc("y")))
        assert float(loop.bandwidth) == pytest.approx(w[np.argmax(T < rest / math.sqrt(2))], rel=1e-3)


# -- estabilidad ----------------------------------------------------------------------------------------
@pytest.mark.parametrize("text", PLANTS)
def test_the_gain_range_is_the_one_of_the_roots(text):
    """Con NumPy: dentro del margen todas las raíces a la izquierda; fuera, no."""
    loop = _loop(text)
    num, den = _np(loop.g)

    def stable(k: float) -> bool:
        return max(np.roots(np.polyadd(den, np.multiply(k, num))).real) < 0
    assert loop.stable == stable(1)
    edges = sorted({float(v) for r in loop.gain_range for v in r if v})
    probes = [e * f for e in edges for f in (0.99, 1.01)] or [1e-2, 1, 100]
    for k in probes:
        assert stable(k) == any(lo < D(repr(k)) and (hi is None or D(repr(k)) < hi) for lo, hi in loop.gain_range), k


@pytest.mark.parametrize(("coeffs", "verdict"), [((1, 0), "MARGINAL"), ((1, 1, 0), "MARGINAL"), ((1, 2, 3, 0), "MARGINAL"), ((1, 0, 4), "MARGINAL"), ((1, 2, 3), "STABLE"), ((1, -1, 0), "UNSTABLE"), ((1, 1), "STABLE")])
def test_a_pole_at_the_origin_is_not_stable(coeffs, verdict):
    """El motor daba por estable ``s² + s``: la última fila de Routh es cero, pero no hay cambio de signo."""
    assert routh_of_poly(make_polynomial(coeffs)).verdict == verdict


@pytest.mark.parametrize("text", [MOTOR, "1/(s+1)^3", "1/((s+1)^2(s+3)^2)", "(s+2)/(s(s+1))", "100/(s(s^2+0.4s+100))", "-1/(s(s+2))"])
def test_the_fast_locus_is_the_exact_one(text):
    loop = _loop(text).loop
    fast, exact = track(loop, points=30), sample_locus(loop, puntos=30).ramas
    for i in range(30):
        a, b = ([complex(float(x[i][0]), float(x[i][1])) for x in branches] for branches in (fast, exact))
        assert max(min(abs(u - v) for v in b) for u in a) < 1e-9 and max(min(abs(u - v) for v in a) for u in b) < 1e-9


# -- tiempo ---------------------------------------------------------------------------------------------
@pytest.mark.parametrize(("which", "sensor"), [("y", ""), ("d", ""), ("u", ""), ("y", "2/(0.02s+1)"), ("d", "2/(0.02s+1)"), ("u", "2/(0.02s+1)")])
def test_the_three_responses_are_scipys(which, sensor):
    signal = pytest.importorskip("scipy.signal")
    c = parse_ratio("3(s+2)/(0.05s+1)")
    loop = _loop(MOTOR, c, sensor)
    (cn, cd), (gn, gd), (hn, hd) = map(_np, (loop.c, loop.g, loop.h))
    pm = np.polymul
    den = np.polyadd(pm(pm(cd, gd), hd), pm(pm(cn, gn), hn))
    num = {"y": pm(pm(cn, gn), hd), "d": pm(pm(cd, gn), hd), "u": pm(pm(cn, gd), hd)}[which]
    s = loop.step(which)
    t = [float(x) for x in s.t]
    grid = np.linspace(0, t[-1], 200001)
    _t, y = signal.step((num, den), T=grid)
    assert np.max(np.abs(np.interp(t, grid, y) - [float(x) for x in s.y])) < 1e-5 * max(1, np.max(np.abs(y)))
    assert float(s.final) == pytest.approx(num[-1] / den[-1])


@pytest.mark.parametrize("zeta", ["0.2", "0.5", "0.8"])
def test_a_second_order_loop_measures_what_the_book_says(zeta):
    z, w = D(zeta), D(10)
    m = S.Loop(UNIT, Ratio((Fraction(w * w),), (Fraction(1), Fraction(2 * z * w), Fraction(0)))).measures
    root = math.sqrt(1 - float(z) ** 2)
    assert float(m.overshoot) == pytest.approx(math.exp(-math.pi * float(z) / root), rel=1e-4)
    assert float(m.peak_time) == pytest.approx(math.pi / (10 * root), rel=2e-2)


def test_a_slow_cancelled_pole_does_not_hide_the_peak():
    """PI con el cero muy lento: el pico pasa en la primera centésima de la ventana."""
    signal = pytest.importorskip("scipy.signal")
    c = S.controller("PI", {"k": D(30), "ti": D(100)})
    loop = _loop("1/((s+1)(0.1s+1))", c)
    num, den = _np(c * loop.g)
    t, y = signal.step((num, np.polyadd(den, num)), T=np.linspace(0, 5, 20001))
    assert float(loop.measures.overshoot) == pytest.approx(max(y) - 1, abs=2e-4)


def test_a_loop_that_rings_is_not_measured():
    loop = _loop("100/(s^2+0.0001s+100)")
    assert loop.stable and loop.rings and loop.measures.overshoot is None and len(loop.response.t) < 5000


@pytest.mark.parametrize(("text", "sensor", "errors"), [("4/(s+1)", "", (D("0.2"), None, None)), ("4/(s(s+1))", "", (0, D("0.25"), None)), ("4(s+1)/s^2", "", (0, 0, D("0.25"))), ("4/(s(s+1))", "2", (D("0.5"), None, None))])
def test_errors_at_rest(text, sensor, errors):
    e = _loop(text, UNIT, sensor).errors
    assert tuple(None if v is None else round(v, 20) for v in (e["step"], e["ramp"], e["parabola"])) == errors


# -- ajuste ---------------------------------------------------------------------------------------------
@pytest.mark.parametrize(("kind", "text", "extra"), [("P", MOTOR, {}), ("PI", MOTOR, {}), ("PI", "1/(s+1)", {"w": D(5)}), ("PID", MOTOR, {"n": D(40)}), ("PID", "1/(s^2-1)", {"w": D(3), "n": D(40)}), ("PID", MOTOR, {"w": D(10), "n": D(5)}),
                                                      ("lead", MOTOR, {}), ("lead", "1/(s^2-1)", {"w": D(3)}), ("lag", MOTOR, {"gain": D(50)})])
@pytest.mark.parametrize("margin", [D(45), D(60)])
def test_the_tuned_loop_has_the_margin_asked_for(kind, text, extra, margin):
    v = S.by_margin(kind, _loop(text), margin, **extra).values
    loop = _loop(text, S.controller(kind, ({"n": extra.get("n", D(10))} if kind == "PID" else {}) | v))
    assert loop.stable
    got = loop.phase_margin
    assert float(got.margin) == pytest.approx(float(margin), abs=1.5 if kind == "lag" else 1e-6)   # el retraso aún quita algo a una década
    if "w" in extra:
        assert float(got.w) == pytest.approx(float(extra["w"]), rel=1e-9)


def test_ziegler_nichols_is_the_table():
    """1/(s+1)³ oscila con K_u = 8 y ω_u = √3."""
    v = S.by_ziegler_nichols("PID", _loop("1/(s+1)^3")).values
    tu = 2 * math.pi / math.sqrt(3)
    assert [float(v[k]) for k in ("k", "ti", "td")] == pytest.approx([4.8, tu / 2, tu / 8], rel=1e-9)
    for text in ("1/(s+1)", "1/(s^2-1)"):
        with pytest.raises(S.ControlError):
            S.by_ziegler_nichols("P", _loop(text))


@pytest.mark.parametrize(("kind", "text", "extra"), [("P", "1/(s+1)", {}), ("lead", MOTOR, {"w": D(500)}), ("PID", MOTOR, {"w": D(5000)}), ("lag", MOTOR, {"gain": D("0.1")}), ("PI", MOTOR, {"w": D(500)})])
def test_what_a_controller_cannot_do_is_said(kind, text, extra):
    with pytest.raises(S.ControlError):
        S.by_margin(kind, _loop(text), D(50), **extra)


# -- micro ----------------------------------------------------------------------------------------------
@pytest.mark.parametrize("sensor", ["", "1/(0.002s+1)"])
@pytest.mark.parametrize("ts", ["0.002", "0.02", "0.2"])
def test_the_sampled_loop_is_scipys(ts, sensor):
    signal = pytest.importorskip("scipy.signal")
    c = S.controller("PI", {"k": D(5), "ti": D(1)})
    loop = _loop(MOTOR, c, sensor)
    d = digital(loop, D(ts))
    t = float(ts)
    b, a, _dt = signal.cont2discrete(_np(c), t, "bilinear")
    assert [float(x) for x in d.b] == pytest.approx(list(b[0]), rel=1e-9) and [float(x) for x in d.a] == pytest.approx(list(a), rel=1e-9)
    both = loop.g * loop.h
    pn, pd, _dt = signal.cont2discrete(_np(both), t, "zoh")
    roots = np.roots(np.polyadd(np.polymul(a, pd), np.polymul(b[0], pn[0])))
    assert float(d.radius) == pytest.approx(max(abs(roots)), rel=1e-6) and d.stable == (max(abs(roots)) < 1)
    # la planta, integrada por dentro de cada periodo con el mando que ha salido
    fine = signal.StateSpace(*signal.tf2ss(*_np(loop.g)))
    n = min(len(d.u), 25)
    grid = np.linspace(0, n * t, n * 40 + 1)
    u = np.repeat([float(x) for x in d.u[:n]], 40)
    out = signal.lsim(fine, np.append(u, u[-1]), grid, interp=False)[1]
    assert [float(x) for x in d.y[:n]] == pytest.approx(list(out[: n * 40 : 40]), rel=1e-6, abs=1e-6)


@pytest.mark.parametrize(("c", "g", "why"), [("1", "(s+1)/(s+2)", "al instante"), ("s+1", "1/(s+1)^3", "deriva")])
def test_what_cannot_be_sampled_is_said(c, g, why):
    with pytest.raises(S.ControlError, match=why):
        digital(_loop(g, parse_ratio(c)), D("0.1"))


# -- lo que se enseña ------------------------------------------------------------------------------------
@pytest.mark.parametrize("name", [e[0] for e in C.EXAMPLES])
def test_each_example_is_stable_and_checked(name):
    _id, _title, mode, texts = next(e for e in C.EXAMPLES if e[0] == name)
    s = C.study(mode, texts)
    assert not s.error and s.verdict == "stable" and len(s.checks) >= 2 and all(c["ok"] for c in s.checks)
    assert set(s.plots) == {"gain", "phase", "nyquist", "nichols", "locus", "step", "load", "drive"}
    for plot, (x0, x1, y0, y1) in s.window.items():
        if plot != "nichols":
            assert all(x0 <= a <= x1 and y0 <= b <= y1 for c in s.plots[plot] if c.role in ("loop", "mirror", "branch") for a, b in zip(c.x, c.y, strict=True))


@pytest.mark.parametrize(("texts", "word"), [
    ({"g": "s"}, "más ceros que polos"), ({"g": "5"}, "no tiene polos"), ({"g": "0/(s+1)"}, "cero"), ({"g": ""}, "Falta G(s)"), ({"g": "-(s+1)/(s+1)"}, "infinita"), ({"h": "x"}, "H(s)"), ({"kind": "free", "c": ""}, "C(s)"),
    ({"kind": "lead", "alpha": "2"}, "α"), ({"kind": "lag", "beta": "1"}, "β"), ({"kind": "PI", "ti": "0"}, "T_i"), ({"kind": "P", "kp": "0"}, "ganancia"), ({"kind": "P", "tune": "margin", "pm": "200"}, "180"), ({"ts": "-1"}, "T_s"),
    ({"g": "1/(s+1)", "kind": "P", "tune": "zn"}, "Ziegler")])
def test_bad_data_give_a_reason(texts, word):
    s = C.study("tf", texts)
    assert word in s.error and not s.plots and not s.kpi


@pytest.mark.parametrize(("mode", "texts", "word"), [("zpk", {"k": "0"}, "K"), ("zpk", {"p": "a"}, "Los polos"), ("zpk", {"p": "1", "z": "1;2"}, "más ceros")])
def test_bad_corners_give_a_reason(mode, texts, word):
    assert word in C.study(mode, texts).error


def test_a_hidden_unstable_pole_is_not_called_stable():
    s = C.study("tf", {"g": "(s-1)/(s+1)^2", "kind": "free", "c": "1/(s-1)"})
    assert s.verdict == "unstable" and any("no lo estabiliza" in n for n in s.notes) and not s.errors


def test_an_unstable_loop_has_no_figures_at_rest():
    s = C.study("zpk", {"k": "200"})
    names = [k["name"] for k in s.kpi]
    assert s.verdict == "unstable" and "Sobreimpulso" not in names and "Error ante un escalón" not in names
    assert "menos de ×0,6111" in next(k["value"] for k in s.kpi if k["name"].startswith("Ganancia"))


def test_sampling_too_slowly_is_warned():
    s = C.study("tf", {"g": MOTOR, "kind": "PID", "tune": "margin", "ts": "1"})
    assert s.verdict == "stable" and s.digital["kpi"][0]["value"] == "inestable" and any("muestrear más deprisa" in n for n in s.notes)


def test_the_equation_to_program_is_the_controller():
    s = C.study("tf", {"g": MOTOR, "kind": "PI", "kp": "5", "ti": "1", "ts": "0.1"})
    assert s.digital["recursion"] == "u[n] = 5,25·e[n] − 4,75·e[n−1] + 1·u[n−1]"


def test_keeping_the_tuned_values_gives_the_same_loop():
    given = {"g": MOTOR, "kind": "PID", "tune": "margin", "pm": "50"}
    s = C.study("tf", given)
    again = C.study("tf", given | {"tune": "hand"} | s.keep)
    assert next(k["value"] for k in again.kpi if k["name"] == "Margen de fase") in ("50 °", "50,01 °", "49,99 °", "49,98 °", "50,02 °")
