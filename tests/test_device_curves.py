# SPDX-License-Identifier: MIT
"""El banco de curvas de «Dispositivos»: el punto Q, contra cuentas hechas aparte y contra el simulador del motor."""

from __future__ import annotations

import math
import re

import pytest

from academic_core.application import circuit_simulate as S
from academic_core.application import circuit_sketch as K
from academic_core.application import device_curves as D
from academic_core.domain.circuits.circuits.lectura_respuesta import magnitud  # noqa: F401 - la misma escritura


def _mark(b) -> tuple[float, float]:
    return b.marks[0][:2]


def _line(b, role):
    return next(c for c in b.lines if c.role == role)


def _read(text: str) -> float:
    m = re.fullmatch(r"([−\d,]+)(?:·10(\S+))? ?([pnµmkM]?)[VA]", text)
    return float(m[1].replace("−", "-").replace(",", ".")) * {"p": 1e-12, "n": 1e-9, "µ": 1e-6, "m": 1e-3, "": 1, "k": 1e3, "M": 1e6}[m[3]]


# -- cuentas aparte -------------------------------------------------------------------------------------
def test_bjt_with_divider_by_thevenin():
    vth, rth = 12 * 10 / 57, 47e3 * 10e3 / 57e3
    ib = (vth - 0.7) / (rth + 101 * 1e3)
    ic = 100 * ib
    b = D.bench("bjt", {})
    assert b.error == "" and b.checks
    assert _mark(b) == pytest.approx((12 - ic * 2200 - 101 * ib * 1e3, ic), rel=1e-6)
    assert len([c for c in b.lines if c.role == "family"]) == 4


def test_diode_by_bisection():
    lo, hi = 0.0, 1.0
    for _ in range(80):
        v = (lo + hi) / 2
        lo, hi = (v, hi) if 1e-14 * (math.exp(v / 0.02585) - 1) < (5 - v) / 1e3 else (lo, v)
    b = D.bench("diode", {})
    assert _mark(b) == pytest.approx((lo, (5 - lo) / 1e3), rel=1e-4) and b.checks


def test_mos_with_and_without_source_resistor():
    vg = 12 * 470 / 1470
    b = D.bench("mos", {})
    i = 0.5e-3 * (vg - 1.5) ** 2
    assert _mark(b) == pytest.approx((12 - 2200 * i, i), rel=1e-6) and b.checks
    b = D.bench("mos", {"rs": "1k"})
    v = (-1 + math.sqrt(1 + 4 * 0.5 * (vg - 1.5))) / (2 * 0.5)                  # K·R_S·v² + v = V_G − V_T
    i = 0.5e-3 * v * v
    assert _mark(b) == pytest.approx((12 - 3200 * i, i), rel=1e-6)


def test_jfet_self_bias():
    b = D.bench("jfet", {})
    v, i = _mark(b)
    vgs = -i * 1e3
    assert i == pytest.approx(0.01 * (1 + vgs / 4) ** 2, rel=1e-6) and v == pytest.approx(15 - 3200 * i, rel=1e-6)


def test_bands_step_by_the_barrier():
    vt = 1.380649e-23 * 300 / 1.602176634e-19
    b = D.bench("bands", {"na": "1e17", "nd": "1e16", "v": "0.4"})
    ec, fn, fp = _line(b, "ec"), _line(b, "efn"), _line(b, "efp")
    vbi = _read(b.kpi[0]["value"])
    assert vbi == pytest.approx(vt * math.log(1e33 / 1e20), abs=0.03)           # n_i ≈ 1e10: el del motor puede diferir algo
    assert ec.y[0] - ec.y[-1] == pytest.approx(vbi - 0.4, abs=1e-3)
    assert fn.y[-1] - fp.y[0] == pytest.approx(0.4, abs=1e-6)                   # en directa, E_Fn por encima
    assert fn.x[0] > ec.x[0] and fp.x[-1] < ec.x[-1]                            # cada uno, solo donde se conoce


# -- el mismo circuito en el simulador ------------------------------------------------------------------
@pytest.mark.parametrize(("mode", "texts", "nodes", "error"), [
    ("bjt", {}, ("c", "e"), 0.05), ("bjt", {"re": "0", "r1": "1M", "r2": "100k"}, ("c", "0"), 0.05), ("diode", {}, ("d", "0"), 0.005),
    ("mos", {}, ("d", "0"), 0.002), ("mos", {"rs": "1k"}, ("d", "s"), 0.002), ("jfet", {}, ("d", "s"), 0.002), ("jfet", {"rd": "10k", "rs": "100"}, ("d", "s"), 0.01)])
def test_the_circuit_for_the_bench_has_the_same_point(mode, texts, nodes, error):
    """El BJT difiere más: aquí V_BE = 0,7 V y allí sale de la ecuación del diodo."""
    text = D.netlist(mode, texts)
    assert K.read(text)[2] == []
    volts = S.simulate(text, "op", [], {}).data["volts"]
    assert _read(volts[nodes[0]]) - _read(volts[nodes[1]]) == pytest.approx(_mark(D.bench(mode, texts))[0], rel=error)


def test_there_is_no_circuit_without_data_or_for_the_bands():
    assert D.netlist("bands", {}) == "" and D.netlist("mos", {"vt": "x"}) == "" and D.netlist("bjt", {"rc": "0"}) == ""


# -- otros puntos de trabajo ----------------------------------------------------------------------------
def test_regions_are_told():
    cut, sat = D.bench("bjt", {"r2": "100"}), D.bench("bjt", {"rc": "22k"})
    assert "cortado" in cut.notes[0] and "saturado" in sat.notes[0] and not cut.error and not sat.error
    assert any(k["note"] == "tríodo" for k in D.bench("mos", {"rd": "10k"}).kpi)


def test_too_much_power_is_told_and_drawn():
    b = D.bench("mos", {"pmax": "5m"})
    v, p = _line(b, "limit").x, _line(b, "limit").y
    assert any("más que P_máx" in n for n in b.notes) and all(x * y == pytest.approx(5e-3) for x, y in zip(v, p, strict=True))
    assert not any("P_máx" in n for n in D.bench("mos", {"pmax": "1"}).notes)


@pytest.mark.parametrize("mode", [m for m, _t in D.MODES])
def test_each_mode_draws_and_says_what_is_wrong(mode):
    b = D.bench(mode, {})
    assert b.error == "" and b.lines and b.kpi and b.checks and all(len(c.x) == len(c.y) > 1 and all(map(math.isfinite, c.x + c.y)) for c in b.lines)
    for name, symbol, _u, _n, start in D.FIELDS[mode]:
        for bad in ("hola", "nan", *([""] if start else [])):
            wrong = D.bench(mode, {name: bad})
            assert wrong.error and not wrong.lines and symbol in wrong.error, (name, bad, wrong.error)
