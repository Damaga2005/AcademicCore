# SPDX-License-Identifier: MIT
"""El convertidor DC-DC: ondas, pérdidas, pequeña señal y las calculadoras de energía, contra cuentas hechas aparte."""

from __future__ import annotations

import cmath
import math
from decimal import Decimal

import pytest

from academic_core.application import circuit_tools as T
from academic_core.application import converter_bench as B
from academic_core.application.circuit_tool_adapters_power import _tree
from academic_core.domain.circuits.circuits import convertidor_regimen as R
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida

D = Decimal
REAL = {"rl": D("0.05"), "ron": D("0.03"), "vf": D("0.5"), "rd": D("0.02"), "esr": D("0.03")}


def _cv(top="buck", r="6", **changes) -> R.Convertidor:
    return R.Convertidor(top, **({"vg": D(12), "f": D(100000), "l": D("47e-6"), "c": D("1e-4"), "r": D(r)} | changes))


def _one_cycle(cv: R.Convertidor, d: float, i: float, vc: float, steps: int = 4000) -> dict:
    """Un ciclo por Runge-Kutta en coma flotante, con las mallas escritas a mano. El diodo no deja pasar corriente al revés."""
    vg, l, c, r, rl, ron, vf, rd, esr = (float(x) for x in (cv.vg, cv.l, cv.c, cv.r, cv.rl, cv.ron, cv.vf, cv.rd, cv.esr))
    t = 1 / float(cv.f)

    def slopes(i, vc, on):
        feeds = cv.top == "buck" or not on
        into = i if feeds else 0.0
        vo = r * (vc + esr * into) / (r + esr)
        drop = i * (rl + (ron if on else rd)) + (0 if on else vf)
        push = {"buck": vg * on - vo, "boost": vg - (0 if on else vo), "buckboost": vg if on else -vo}[cv.top]
        di = (push - drop) / l
        if not on and i <= 0 and di < 0:
            di = 0.0
        return di, (into - vo / r) / c, vo
    out = {"iL": [i], "vo": [], "heat": 0.0}
    for on, span in ((1, d * t), (0, (1 - d) * t)):
        h = span / steps
        for _ in range(steps):
            a1, b1, vo = slopes(i, vc, on)
            a2, b2, _v = slopes(i + h / 2 * a1, vc + h / 2 * b1, on)
            a3, b3, _v = slopes(i + h / 2 * a2, vc + h / 2 * b2, on)
            a4, b4, _v = slopes(i + h * a3, vc + h * b3, on)
            out["heat"] += h * (i * i * (rl + (ron if on else rd)) + (0 if on else vf * i)) / t
            i, vc = max(0.0, i + h / 6 * (a1 + 2 * a2 + 2 * a3 + a4)), vc + h / 6 * (b1 + 2 * b2 + 2 * b3 + b4)
            out["iL"].append(i)
            out["vo"].append((vo, h))
    return out | {"i": i, "vc": vc, "mean": sum(v * h for v, h in out["vo"]) / t}


@pytest.mark.parametrize("top", R.DOS_ESTADOS)
@pytest.mark.parametrize("r", ["6", "300"])
def test_the_periodic_solution_repeats_in_an_independent_simulation(top, r):
    cv = _cv(top, r, **REAL)
    g = R.regimen(cv, D("0.4"))
    assert g.modo == ("CCM" if r == "6" else "DCM") and g.descuadre < D("1e-9")
    i0, vc0 = g.ondas["iL"][0], g.ondas["vo"][0] - cv.esr * g.ondas["iC"][0]
    s = _one_cycle(cv, 0.4, float(i0), float(vc0))
    assert s["i"] == pytest.approx(float(i0), abs=2e-3) and s["vc"] == pytest.approx(float(vc0), rel=1e-5)
    assert s["mean"] == pytest.approx(float(g.medias["vo"]), rel=1e-3)
    assert (min(s["iL"]), max(s["iL"])) == pytest.approx(tuple(map(float, g.picos["iL"])), abs=2e-3)
    assert s["heat"] == pytest.approx(float(g.perdidas["bobina"] + g.perdidas["interruptor"] + g.perdidas["diodo"]), rel=5e-3)


@pytest.mark.parametrize(("top", "vo"), [("buck", 5), ("boost", 24), ("buckboost", 15)])
@pytest.mark.parametrize("r", ["6", "200"])
def test_the_duty_cycle_gives_the_voltage_asked_with_losses(top, vo, r):
    cv = _cv(top, r, **REAL)
    d = R.ciclo_para(cv, D(vo))
    g, p = R.regimen(cv, d), R.carga(cv, D(vo), D(vo) / cv.r)
    assert abs(g.medias["vo"] - vo) < D("1e-6") and p.modo == g.modo
    # el camino de las corrientes triangulares, que sirve para la curva de rendimiento
    assert float(sum(p.perdidas.values())) == pytest.approx(float(sum(g.perdidas.values())), rel=0.02)


def test_a_boost_with_losses_has_a_ceiling():
    cv = _cv("boost", "2", rl=D("0.1"))
    best = max(R.ganancia_con_perdidas(cv, D(k) / 100) for k in range(1, 100))
    assert float(best) == pytest.approx(0.5 * math.sqrt(2 / 0.1), rel=1e-3)          # M máxima = ½·√(R/R_L)
    with pytest.raises(EntradaInvalida, match="máximo"):
        R.ciclo_para(cv, D(40))


def test_the_buck_plant_is_a_divider():
    """G_vd = V_g·Z₂/(Z₁ + Z₂), con Z₁ = R_L + R_on + jωL y Z₂ = R ‖ (ESR + 1/jωC)."""
    cv = _cv(rl=D("0.05"), ron=D("0.03"), rd=D("0.03"), esr=D("0.02"))
    g = R.pequena_senal(cv, D("0.4"))
    for f in (10, 2000, 30000, 1e6):
        s = 2j * math.pi * f
        z2 = 1 / (1 / 6 + 1 / (0.02 + 1 / (s * 1e-4)))
        want = 12 * z2 / (z2 + 0.08 + s * 47e-6)
        got = sum(float(c) * s ** k for k, c in enumerate(g.num)) / sum(float(c) * s ** k for k, c in enumerate(g.den))
        assert cmath.isclose(got, want, rel_tol=1e-9)
    assert float(g.ceros()[0]) == pytest.approx(-1 / (0.02 * 1e-4))


@pytest.mark.parametrize(("top", "zero"), [("boost", 0.36 * 6 / 47e-6), ("buckboost", 0.36 * 6 / (0.4 * 47e-6))])
def test_the_right_half_plane_zero_is_the_textbook_one(top, zero):
    assert [float(z) for z in R.pequena_senal(_cv(top), D("0.4")).ceros()] == pytest.approx([zero])
    lossy = _cv(top, f=D(2000000), **REAL)
    h = D("1e-4")
    slope = (R.tension(lossy, D("0.4") + h) - R.tension(lossy, D("0.4") - h)) / (2 * h)
    assert float(R.pequena_senal(lossy, D("0.4")).continua) == pytest.approx(float(slope), rel=1e-5)


@pytest.mark.parametrize("top", ["cuk", "sepic"])
def test_the_two_inductor_converters(top):
    cv = _cv(top, l2=D("47e-6"), c1=D("1e-5"))
    g = R.regimen(cv, D("0.5"))
    assert float(g.medias["vo"]) == pytest.approx(12, rel=1e-3) and g.descuadre < D("1e-9")
    assert g.eficaces["iQ"] > g.eficaces["iL"]                                     # el interruptor lleva las dos corrientes
    with pytest.raises(EntradaInvalida, match="DCM"):
        R.regimen(_cv(top, "60", l2=D("47e-6"), c1=D("1e-5")), D("0.5"))
    with pytest.raises(EntradaInvalida, match="sin pérdidas"):
        _cv(top, l2=D("47e-6"), c1=D("1e-5"), rl=D("0.1"))


def test_a_synchronous_buck_never_empties():
    g = R.regimen(_cv(r="300", sincrono=True), D("0.5"))
    assert g.modo == "CCM" and g.picos["iL"][0] < 0 and float(g.medias["vo"]) == pytest.approx(6, rel=1e-6)


# -- la calculadora «dcdc»: lo que daba mal en discontinua ------------------------------------------------
@pytest.mark.parametrize("top", R.DOS_ESTADOS)
def test_ripple_in_discontinuous_conduction(top):
    f = T._engine()[1]["CI-CALC-dcdc"]
    r = f(top, "12 V", "100 kHz", "4.7 uH", "100 uF", "100 ohm", d="0.5")
    v = r.valor
    assert v["modo"] == "DCM" and r.sello.veredicto == "verificado"
    assert float(v["dIL"]) == pytest.approx(float(v["dIL_sim"]), rel=5e-3) and float(v["dVC"]) == pytest.approx(float(v["dVC_sim"]), rel=5e-3)
    assert v["seleccion"]["IL_min"] == 0 and v["seleccion"]["IL_max"] == v["dIL"] and v["Mc_min"] is None
    goal = {"buck": "6 V", "boost": "24 V", "buckboost": "24 V"}[top]
    asked = f(top, "12 V", "100 kHz", "4.7 uH", "100 uF", "100 ohm", vo=goal)
    assert asked.valor["modo"] == "DCM" and f"{asked.valor['Vo']:.6f} V" == f"{float(goal[:-2]):.6f} V" and asked.sello.veredicto == "verificado"


def test_an_empty_cuk_is_not_given_as_checked():
    r = T._engine()[1]["CI-CALC-dcdc"]("cuk", "12 V", "100 kHz", "47 uH", "100 uF", "60 ohm", d="0.5", l2="47 uH", c1="10 uF")
    assert r.sello.veredicto != "verificado" and r.valor["modo"] == "DCM"


# -- la pantalla -----------------------------------------------------------------------------------------
def _kpi(b: B.Bench, name: str) -> str:
    return next(k["value"] for k in b.kpi if k["name"] == name)


@pytest.mark.parametrize("key", [e[0] for e in B.EXAMPLES])
def test_the_examples_have_everything_to_show(key):
    b = B.study(next(e[2] for e in B.EXAMPLES if e[0] == key))
    assert b.error == "" and b.kpi and b.stress and b.design and b.checked and (b.transfer or b.why)
    assert {"current", "voltage", "ripple", "gain"} <= set(b.plots)
    text = str((b.kpi, b.stress, b.losses, b.design, b.model, b.notes))
    assert "Decimal(" not in text and "nan" not in text and "10⁻⁴" not in text


def test_the_textbook_buck():
    """V_o = D·V_g; ΔI = (V_g − V_o)·D/(f·L); ΔV = ΔI/(8·f·C)."""
    b = B.study(next(e[2] for e in B.EXAMPLES if e[0] == "book"))
    assert _kpi(b, "V_o") == "6 V" and _kpi(b, "I_o") == "1 A" and _kpi(b, "Conducción") == "continua"
    assert _kpi(b, "Rizado de i_L").startswith("638") and _kpi(b, "Rizado de V_o").startswith("7,98")
    assert "Rendimiento" not in [k["name"] for k in b.kpi] and b.losses == [] and "eff" not in b.plots


def test_the_losses_add_up():
    b = B.study(B.EXAMPLES[0][2])
    assert sum(x["share"] for x in b.losses) == pytest.approx(1) and [x["share"] for x in b.losses] == sorted((x["share"] for x in b.losses), reverse=True)
    # diodo: 0,45 V por la corriente media, 2 A·(1 − D)
    d = float(_kpi(b, "D").replace(",", "."))
    diode = next(x for x in b.losses if x["name"] == "Diodo")["text"]
    assert float(diode.removesuffix(" mW").replace(",", ".")) == pytest.approx(450 * 2 * (1 - d), rel=1e-3)
    assert next(x for x in b.losses if x["name"] == "Puerta")["text"] == "18 mW"       # 12 nC · 5 V · 300 kHz


@pytest.mark.parametrize("key", ["real", "cell", "negative", "sepic"])
def test_the_values_proposed_meet_the_ripple(key):
    texts = B.usable(next(e[2] for e in B.EXAMPLES if e[0] == key)) | {"esr": "0", "di": "25", "dv": "0.5"}
    first = B.study(texts)
    better = texts | {x["field"]: x["write"] for x in first.design if x["field"]}
    cv = B.converter(better)
    g = R.regimen(cv, R.ciclo_para(cv, D(better["vo"])))
    (lo, hi), (vlo, vhi) = g.picos["iL"], g.picos["vo"]
    assert 0.18 < (hi - lo) / g.medias["iL"] < 0.26 and (vhi - vlo) / g.medias["vo"] < D("0.0052")


def test_the_load_can_be_given_in_three_ways():
    a, b, c = (B.study({"load": x}).kpi for x in ("2 A", "10 W", "2.5"))
    assert a == b == c
    assert "escribe la carga en Ω" in B.study({"load": "2 A", "aim": "d"}).error


@pytest.mark.parametrize("given", [
    {"vo": "15"}, {"top": "boost", "vo": "5"}, {"vo": "0"}, {"aim": "d", "d": "1", "load": "6"}, {"aim": "d", "d": "x", "load": "6"}, {"load": "zzz"}, {"load": "0 A"}, {"l": "-1u"}, {"ron": "-1"}, {"c": "nan"}, {"f": "inf"}, {"vg": "1e400"},
    {"top": "sepic", "l2": "0"}, {"top": "sepic", "load": "10 mA"}, {"di": "0"}, {"tr": "x"}, {"rl": "4"}, {"theta": "-5"}, {"top": "boost", "vo": "200", "rl": "0.2"},
])
def test_what_makes_no_sense_is_an_error(given):
    b = B.study(given)
    assert b.error and not b.kpi and not b.plots, b.kpi


def test_control_reads_the_plant():
    from academic_core.application import control_loop as C
    b = B.study(B.EXAMPLES[4][2])
    cv = B.converter(B.usable(B.EXAMPLES[4][2]))
    g = R.pequena_senal(cv, R.ciclo_para(cv, D(12)))
    num, den = (lambda r: (r.num, r.den))(C._ratio(b.transfer, "G"))
    for s in (0, 1e4j, 2e5j):
        got = sum(float(c) * s ** k for k, c in enumerate(reversed(tuple(num)))) / sum(float(c) * s ** k for k, c in enumerate(reversed(tuple(den))))
        want = sum(float(c) * s ** k for k, c in enumerate(g.num)) / sum(float(c) * s ** k for k, c in enumerate(g.den))
        assert cmath.isclose(got, want, rel_tol=1e-5)


# -- calculadoras de energía ------------------------------------------------------------------------------
def _run(tool: str, **given) -> dict:
    r = T.run(tool, T.example("power", tool, given) | given)
    assert r.error == "", r.error
    return {v["key"]: v["value"] for v in r.values} | {"tables": r.tables, "notes": r.assumptions}


def test_the_rms_of_an_inverter_is_not_its_square():
    assert _run("spwm", topologia="puente_bipolar")["Vrms_total"] == "400 V" and _run("spwm", topologia="medio_puente")["Vrms_total"] == "200 V"
    assert _run("spwm")["tables"][0]["rows"][0][:2] == ["1", "320 V"]


def test_the_reliability_of_a_system_as_written():
    assert _tree("a, (b | c)") == ("serie", ["a", ("paralelo", ["b", "c"])]) == _tree("a, b | c") and _tree("a") == ("serie", ["a"])
    got = _run("fiabilidad", t="1e6")
    want = math.exp(-0.1) * (1 - (1 - math.exp(-0.5)) ** 2)
    assert float(got["R"].removesuffix(" %").replace(",", ".")) == pytest.approx(100 * want, rel=1e-3)
    for bad in ("a, (b | c", "a,, b", "a b", "", "a)"):
        assert T.run("fiabilidad", T.example("power", "fiabilidad") | {"estructura": bad}).error


def test_power_with_harmonics():
    got = _run("potencia-armonicos")
    assert got["Irms"] == "10,95 A" and got["THD_I"] == "44,72 %" and any("condensador" in n for n in got["notes"])          # √(100 + 16 + 4) y √20/10
    assert not any("condensador solo" in n for n in _run("potencia-armonicos", armonicos="1 : 10 : 30")["notes"])
    assert T.run("potencia-armonicos", T.example("power", "potencia-armonicos") | {"armonicos": "1"}).error


@pytest.mark.parametrize("l", ["1 uH", "470 uH"])
def test_the_plant_is_checked_whatever_the_inductor(l):
    """Se comparaba con un convertidor a 100 kHz: con poca bobina caía en discontinua y «difería»."""
    assert T.run("gvd", T.example("power", "gvd") | {"l": l, "r": "240"}).checked
