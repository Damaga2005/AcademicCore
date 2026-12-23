# SPDX-License-Identifier: MIT
"""El diseñador de filtros: contra SciPy, contra el circuito vuelto a leer y contra el motor por otro camino."""

from __future__ import annotations

import math
from decimal import Decimal as D

import pytest

from academic_core.application import filter_design as X
from academic_core.domain.circuits.circuits import filtros as F
from academic_core.domain.circuits.circuits import filtros_respuesta as R
from academic_core.domain.circuits.circuits.filtros_mna_s import MnaS
from academic_core.domain.circuits.circuits.filtros_topologias import OpAmpReal
from academic_core.domain.circuits.math.decimal_complex import DecimalComplex

BANDS = [m for m, _t in X.MODES if m != "paso_todo"]
KINDS = [k for k, _t in X.KINDS]


def _low(kind="butterworth", **more):
    return F.disena_filtro(kind, D(1000), D(1), D(2000), D(30), **more)


# -- motor ----------------------------------------------------------------------------------------------
@pytest.mark.parametrize("mode", BANDS)
@pytest.mark.parametrize(("kind", "name"), [("butterworth", "butter"), ("chebyshev1", "cheby1"), ("chebyshev2", "cheby2"), ("eliptico", "ellip")])
def test_order_and_response_agree_with_scipy(mode, kind, name):
    signal = pytest.importorskip("scipy.signal")
    d = X._read(mode, {"tipo": kind, "spare": "0"})
    f = X._design(mode, d)
    passed, stopped = ([float(d[k]) for k in ("fp", "fp2") if d.get(k)], [float(d[k]) for k in ("fs", "fs2") if d.get(k)])
    order = {"butter": signal.buttord, "cheby1": signal.cheb1ord, "cheby2": signal.cheb2ord, "ellip": signal.ellipord}[name]
    n, _wn = order(passed, stopped, 1, 40, analog=True)
    assert f.orden_prototipo == n
    if kind != "chebyshev1":
        return
    b, a = signal.cheby1(n, 1, [2 * math.pi * x for x in passed] if len(passed) > 1 else 2 * math.pi * passed[0], {"paso_bajo": "low", "paso_alto": "high", "paso_banda": "band", "rechazo_banda": "stop"}[mode], analog=True)
    freqs = [passed[0] * k for k in (0.31, 0.77, 1.13, 1.9, 4.1)]
    _w, h = signal.freqs(b, a, [2 * math.pi * x for x in freqs])
    for mine, theirs in zip(R.atenuacion(f, tuple(D(repr(x)) for x in freqs)), h, strict=True):
        assert float(mine) == pytest.approx(-20 * math.log10(abs(theirs)), abs=1e-5)


def test_the_network_function_is_the_circuit_solved_point_by_point():
    f, amp = _low("eliptico"), OpAmpReal(D("1e5"), D("1e5"))
    freqs = (D(37), D(990), D(2100), D(15000))
    direct = F._h_etapas_s(f.etapas, amp, freqs, bias=True)
    for a, (h, _why) in zip(R.atenuacion(f, freqs, R.montado(f, None, amp)), direct, strict=True):
        assert abs(a + 20 * (h.modulus() * f.ajuste).log10()) < D("1e-20")
    with pytest.raises(ValueError):
        R.montado(f, None, OpAmpReal(D("1e5"), D("1e6"), ro=D(75)))


def test_a_batch_is_the_engine_monte_carlo_with_the_same_draw():
    f = _low("chebyshev1", monte_carlo=60)
    t = R.fabrica(f, None, D("0.01"), D("0.05"), unidades=60)
    assert D(t.cumplen) / 60 == f.magnitudes["Monte Carlo · rendimiento"]
    assert abs(t.paso - f.magnitudes["Monte Carlo · peor atenuación en la banda de paso"]) < D("1e-30")
    assert all(a <= b for a, b in zip(t.menor, t.mayor, strict=True)) and t.pico > 0


def test_a_batch_without_tolerance_is_the_design():
    f = _low()
    t = R.fabrica(f, None, D(0), D(0), unidades=2)
    assert t.cumplen == 2 and t.menor == t.mayor
    for bad in (dict(unidades=0), dict(unidades=5000)):
        with pytest.raises(ValueError):
            R.fabrica(f, None, D(0), D(0), **bad)
    with pytest.raises(ValueError):
        R.fabrica(f, None, D(1), D(0))


def test_the_cut_is_where_the_power_halves():
    f = _low()
    cut, = R.cortes(f)
    n = f.orden
    assert float(cut) == pytest.approx(1000 * ((10 ** (R.DB3.__float__() / 10) - 1) / (10 ** 0.1 - 1)) ** (1 / (2 * n)), rel=1e-12)


def test_the_least_bessel_order_is_the_least():
    n = R.orden_bessel(D(30), D(4))
    good = F.disena_filtro("bessel", D(1000), D("3.01"), D(4000), D(30), n=n)
    short = F.disena_filtro("bessel", D(1000), D("3.01"), D(4000), D(30), n=n - 1)
    assert R.bandas(good).cumple and not R.bandas(short).cumple
    with pytest.raises(ValueError, match="Bessel de orden 10"):
        R.orden_bessel(D(40), D("1.2"))


def test_an_allpass_has_no_bands_and_its_phase_does_not_jump():
    f = F.disena_filtro("butterworth", D(1000), None, None, None, n=3, respuesta="paso_todo")
    phase = [p.fase_deg for p in R.respuesta(f)]
    assert all(b < a for a, b in zip(phase, phase[1:])) and phase[-1] < -450
    for fn in (R.bandas, lambda x: R.fabrica(x, None, D(0), D(0))):
        with pytest.raises(ValueError):
            fn(f)


# -- lo que se enseña ------------------------------------------------------------------------------------
@pytest.mark.parametrize("mode", [m for m, _t in X.MODES])
def test_each_example_is_designed_and_checked(mode):
    d = X.design(mode, {})
    assert not d.error and d.stages and d.checks and all(c["ok"] for c in d.checks) and all(m["ok"] for m in d.meets)
    assert {"gain", "phase", "delay", "step", "poles"} <= set(d.plots)
    assert (d.meets == []) == (mode == "paso_todo")


@pytest.mark.parametrize("mode", BANDS)
@pytest.mark.parametrize("kind", ["butterworth", "eliptico"])
def test_the_circuit_read_back_does_what_the_design_says(mode, kind):
    """La netlist entera, con su ganancia de entrada, leída de nuevo y resuelta nodo a nodo."""
    from academic_core.application import circuit_rig as G
    texts = {"tipo": kind, "gbw": "", "serie_r": "E96", "serie_c": "E24"}
    d = X.design(mode, texts)
    f = X._design(mode, X._read(mode, texts))
    freqs = (f.fp, f.fp * D("0.4"), f.fs)
    circuit = G.load(G.rig(d.netlist), []).circuit
    nodes = MnaS(circuit)
    for f_hz, x in zip(freqs, R.atenuacion(f, freqs, R.montado(f, f.etapas_serie)), strict=True):
        h = nodes.resuelve(DecimalComplex(D(0), F._w(f_hz)), {"V1": D(1)})["out"]
        assert float(-20 * h.modulus().log10()) == pytest.approx(float(x), abs=2e-3)


def test_commercial_values_come_from_their_series():
    d = X.design("paso_bajo", {"serie_r": "E24", "serie_c": "E6"})
    shop = {c for s in d.stages for r in s["rows"] if r[0].startswith("C") for c in [r[2]]}
    assert shop and all(any(c.startswith(m) for m in ("1 ", "10", "15", "1,5", "22", "2,2", "33", "3,3", "47", "4,7", "68", "6,8")) for c in shop)
    assert [m["name"] for m in d.meets] == ["Diseño", "Con valores comerciales", "Con el op-amp real", "Las dos cosas"]


def test_what_does_not_fit_is_said():
    short = X.design("paso_bajo", {"n": "2"})
    assert not short.meets[0]["ok"] and "orden 2" in short.notes[0]
    slow = X.design("paso_bajo", {"gbw": "20k"})
    assert any("se queda corto" in n for n in slow.notes)
    bessel = X.design("paso_bajo", {"tipo": "bessel", "as": "20"})
    assert not bessel.error and any("3 dB" in n for n in bessel.notes)


@pytest.mark.parametrize(("texts", "word"), [
    ({"fs": "900"}, "f_p < f_s"), ({"fp": "x"}, "f_p"), ({"fp": "0"}, "cero"), ({"fp": ""}, "Falta"), ({"ap": "50"}, "A_s"), ({"spare": "2"}, "reserva"), ({"spare": "-1"}, "negativa"),
    ({"n": "2.5"}, "entero"), ({"n": "99"}, "entero"), ({"tipo": "cauer"}, "aproximaciones"), ({"serie_r": "E7"}, "series"), ({"tol_r": "-1"}, "negativa"), ({"tipo": "bessel", "fs": "1.1k"}, "Bessel")])
def test_bad_data_give_a_reason_and_no_filter(texts, word):
    for found in (X.design("paso_bajo", texts), X.batch("paso_bajo", texts, 2)):
        assert word in found.error and not found.kpi
    assert not X.design("paso_bajo", texts).plots


def test_comparing_tells_which_does_not_reach():
    rows = {r["id"]: r for r in X.compare("paso_bajo", {})}
    assert list(rows) == KINDS
    assert int(rows["eliptico"]["order"]) < int(rows["chebyshev1"]["order"]) < int(rows["butterworth"]["order"])
    assert rows["bessel"]["order"] == "—" and "Bessel" in rows["bessel"]["note"]
    assert rows["butterworth"]["order"] == X.design("paso_bajo", {}).kpi[0]["value"]


def test_a_batch_uses_the_tolerances():
    fine, coarse = (X.batch("paso_bajo", {"tol_r": r, "tol_c": c}, 40) for r, c in (("0.1", "0.1"), ("5", "20")))
    assert fine.kpi[0]["value"] == "100 %" and coarse.kpi[0]["value"] != "100 %" and len(fine.band) == 2


# -- lectura de unidades de hoja de datos -----------------------------------------------------------------
def test_slew_rate_and_noise_as_datasheets_write_them():
    from academic_core.domain.circuits.circuits.resolutor import calcular
    base = dict(avol="2e5", gbw="1 MHz", acl="10", vp="5 V")
    same = {calcular("CI-CALC-opamp-real", **base, sr=s).valor["fmax_sr"] for s in ("0.5 V/us", "0.5 V/µs", "5e5 V/s", "500 V/ms", "0.5 MV/s")}
    assert len(same) == 1
    with pytest.raises(ValueError):
        calcular("CI-CALC-opamp-real", **base, sr="0.5 V/h")
    noise = [calcular("CI-CALC-figura-ruido", en=e, in_=i, rs="1k").valor["F"] for e, i in (("4 nV/√Hz", "1 pA/√Hz"), ("4e-9 V/√Hz", "1e-12 A/√Hz"))]
    assert noise[0] == noise[1]
