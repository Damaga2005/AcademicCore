# SPDX-License-Identifier: MIT
"""Las calculadoras de continua, alterna, transitorios y señales, contra cuentas hechas aparte; y que lo que dicen comprobar se compruebe."""

from __future__ import annotations

import cmath
import itertools
import math
from decimal import Decimal
from fractions import Fraction

import pytest

from academic_core.application import circuit_tools as T
from academic_core.domain.circuits.circuits import calc_ac, calc_dc, calc_tiempo, circuitos_basicos
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.integracion_lineal import avanza

D = Decimal


def _values(tool: str, choices: dict | None = None, **given) -> dict:
    """Los valores del motor, con el ejemplo de las opciones y lo que se cambie."""
    choices = choices or {}
    r = T._function(tool)(**T.arguments(tool, T.example(T.home(tool), tool, choices) | choices | given))
    assert r.sello.veredicto == "verificado", r.sello.detalle
    return r.valor


def _error(tool: str, **given) -> str:
    return T.run(tool, T.example(T.home(tool), tool) | given).error


# -- integrar sin recorrer los pasos -----------------------------------------------------------------------
def test_the_integrator_against_known_solutions():
    assert float(avanza([[-1000]], [1000], [D(0)], D("0.002"))[0]) == pytest.approx(1 - math.exp(-2), rel=1e-11)
    x, v = avanza([[0, 1], [-1, 0]], [0, 0], [1, 0], D(20))
    assert (float(x), float(v)) == pytest.approx((math.cos(20), -math.sin(20)), abs=1e-9)
    # mil veces la constante lenta con otra un millón de veces más rápida
    assert float(avanza([[0, 1], [-(D(10) ** 6), -(D(10) ** 6)]], [0, D(10) ** 6], [0, 0], D(1000))[0]) == pytest.approx(1, abs=1e-9)
    assert avanza([[-1]], [0], [D(3)], D(0)) == [D(3)]


# -- continua ----------------------------------------------------------------------------------------------
@pytest.mark.parametrize(("kind", "mode"), itertools.product("RLC", ("serie", "paralelo")))
def test_series_and_parallel(kind, mode):
    vals = [10, 22, 47]
    got = _values("serie-paralelo", elemento=kind, conexion=mode, valores="10; 22; 47")[f"{kind}eq"]
    adds = (mode == "serie") == (kind != "C")
    assert float(got) == pytest.approx(sum(vals) if adds else 1 / sum(1 / v for v in vals))


def test_delta_and_wye_see_the_same_between_terminals():
    got = _values("delta-y", r1="30", r2="60", r3="90")
    ra, rb, rc = (float(got[k]) for k in ("Ra", "Rb", "Rc"))
    for pair, direct, others in ((ra + rb, 30, 150), (rb + rc, 60, 120), (rc + ra, 90, 90)):
        assert pair == pytest.approx(1 / (1 / direct + 1 / others))
    back = _values("delta-y", {"sentido": "y"}, r1=str(got["Ra"]), r2=str(got["Rb"]), r3=str(got["Rc"]))
    assert [float(back[k]) for k in ("Rab", "Rbc", "Rca")] == pytest.approx([30, 60, 90])


def test_the_efficiency_is_that_of_the_load():
    """Daba siempre el 50 %, que solo es el de R_L = R_th."""
    for rl, want in (("600", 0.5), ("1800", 0.75), ("200", 0.25), ("0", 0)):
        assert float(_values("thevenin-carga", rl=rl)["rendimiento"]) == want


@pytest.mark.parametrize(("series", "total"), [("E6", "1k"), ("E12", "20k"), ("E24", "50k"), ("E96", "200k")])
def test_the_divider_proposed_is_the_best_of_all(series, total):
    """Contra la búsqueda completa: todas las parejas de la serie, de 1 Ω a 10 MΩ."""
    table = [float(v) for v in calc_dc._tabla(series)]
    want = 3.3 / 12
    ratios = {round(b / (a + b), 12) for a in table for b in (x * 10 ** e for x in table for e in range(-3, 4))}
    best = sorted(abs(r / want - 1) for r in ratios)[:5]
    rows = _values("divisor-diseno", serie=series, r_total=total)["candidatos"]
    assert [float(r["error_rel"]) for r in rows] == pytest.approx(best, abs=1e-9)
    ask = {"1k": 1e3, "20k": 2e4, "50k": 5e4, "200k": 2e5}[total]
    for r in rows:
        assert float(r["Vout"]) == pytest.approx(12 * float(r["R2"]) / float(r["R1"] + r["R2"])) and 0.3 < float(r["R1"] + r["R2"]) / ask < 3.3


def test_the_nodes_check_the_formula():
    """Se resolvía el circuito pero no se miraba si daba lo mismo."""
    ten = Fraction(10)
    assert calc_dc._divisor_por_mna(ten, ten, ten, None, Fraction(5))[0] and not calc_dc._divisor_por_mna(ten, ten, ten, None, Fraction(501, 100))[0]
    assert calc_dc._req_por_mna([ten, ten], "serie", Fraction(20))[0] and not calc_dc._req_por_mna([ten, ten], "paralelo", Fraction(20))[0]
    assert calc_dc._puente_por_mna([ten] * 4, ten, Fraction(0))[0] and not calc_dc._puente_por_mna([ten, ten, ten, Fraction(11)], ten, Fraction(0))[0]
    assert not calc_dc._millman_por_mna([("V", ten, ten), ("R", None, ten)], Fraction(6))[0]


def test_millman_as_written():
    want = (12 / 4 + 6 / 6 + 0.5) / (1 / 4 + 1 / 6 + 1 / 10)
    assert float(_values("millman")["Vm"]) == pytest.approx(want) == pytest.approx(float(calc_dc.calc_millman("V = 12, R=4; V=6,R = 6; I=0.5; R=10").valor["Vm"]))
    for bad in ("12", "12 V : ", "hola", "12 V : 0", "1 A"):
        assert _error("millman", ramas=bad)


def test_the_gauge_bridge():
    x = 2.1 * 0.001
    exact = 10 * ((1 + x + 0.5 / 120) / (2 + x + 1 / 120) - 0.5)
    got = _values("puente-galgas")
    assert float(got["Vo"]) == pytest.approx(exact) and got["Vo_sin_deformacion"] == 0
    assert float(_values("puente-galgas", hilos="2")["Vo_sin_deformacion"]) == pytest.approx(10 * (121 / 241 - 0.5))


def test_two_of_four_for_ohm():
    v, i, r, p = 12, 0.5, 24, 6
    names = dict(v=v, i=i, r=r, p=p)
    for a, b in itertools.combinations(names, 2):
        got = T._function("ohm-potencia")(**T.arguments("ohm-potencia", {a: str(names[a]), b: str(names[b])})).valor
        assert [float(got[k]) for k in "VIRP"] == pytest.approx([12, 0.5, 24, 6])
    assert "dos de los cuatro" in _error("ohm-potencia", i="1") and "dos de los cuatro" in _error("ohm-potencia", r="")


def test_which_source_is_given():
    both = _error("th-norton", in_="1", rn="1")
    assert both and "no los dos" in _error("th-norton", rn="1") and "Falta la resistencia" in _error("th-norton", rth="")


def test_geometry_with_its_materials():
    e0, m0 = 8.8541878128e-12, 4e-7 * math.pi
    assert float(_values("lc-geo")["C"]) == pytest.approx(4.4 * e0 * 4e-4 / 2e-4) == pytest.approx(float(_values("lc-geo", A="4e-4", d="0.0002")["C"]))
    assert float(_values("lc-geo", {"tipo": "solenoide"}, ur="1000")["L"]) == pytest.approx(1000 * m0 * 200 ** 2 * 1e-4 / 0.05)
    assert float(calc_ac.calc_lc_geo("placas", A="1e-4", d="1e-3").valor["C"]) == pytest.approx(e0 * 0.1)      # sin material, vacío
    for bad in (dict(A="4 cm"), dict(d=""), dict(er="0.5"), dict(d="0")):
        assert _error("lc-geo", **bad)


# -- alterna -----------------------------------------------------------------------------------------------
@pytest.mark.parametrize("mode", ["serie", "paralelo"])
def test_impedance(mode):
    w = 2000 * math.pi
    parts = [100, 1j * w * 0.01, 1 / (1j * w * 1e-6)]
    want = sum(parts) if mode == "serie" else 1 / sum(1 / z for z in parts)
    got = _values("impedancia", conexion=mode)
    assert complex(float(got["Z"].r), float(got["Z"].i)) == pytest.approx(want) and float(got["Z_fase_deg"]) == pytest.approx(math.degrees(cmath.phase(want)))


@pytest.mark.parametrize(("op", "f"), [("suma", lambda a, b: a + b), ("resta", lambda a, b: a - b), ("producto", lambda a, b: a * b), ("cociente", lambda a, b: a / b)])
def test_phasors(op, f):
    want = f(cmath.rect(3, math.radians(20)), cmath.rect(7, math.radians(-110)))
    got = _values("fasores", op=op, a_mag="3", a_fase="20", b_mag="7", b_fase="-110")
    assert float(got["mag"]) == pytest.approx(abs(want)) and float(got["fase_deg"]) == pytest.approx(math.degrees(cmath.phase(want)))


def test_the_capacitor_leaves_the_power_factor_asked():
    got = _values("potencia-ac")
    p, q = 2300 * math.cos(math.radians(40)), 2300 * math.sin(math.radians(40))
    left = q - 230 ** 2 * 2 * math.pi * 50 * float(got["C"])
    assert (float(got["P"]), float(got["Q"])) == pytest.approx((p, q)) and p / math.hypot(p, left) == pytest.approx(0.95)
    assert _error("potencia-ac", phi="-40") and _error("potencia-ac", f="")


# -- transitorios ------------------------------------------------------------------------------------------
def test_first_order_forwards_and_backwards():
    got = _values("rc-tau", inicial="-1", t="0.7 ms", hasta="2")
    assert float(got["valor_t"]) == pytest.approx(5 - 6 * math.exp(-0.7)) and float(got["t_hasta"]) == pytest.approx(1e-3 * math.log(6 / 3))
    coil = _values("rc-tau", c="", r="10", l="10m", objetivo="0", inicial="2", t="1 ms", hasta="")
    assert "valor_t" not in coil and float(coil["corriente_t"]) == pytest.approx(2 * math.exp(-1))
    for bad in (dict(hasta="5"), dict(hasta="6"), dict(hasta="-1"), dict(inicial="5"), dict(objetivo=""), dict(l="1m"), dict(t="-1 ms"), dict(c="")):
        assert _error("rc-tau", **bad), bad


@pytest.mark.parametrize("tau", ["1n", "1000"])
def test_the_time_constant_is_checked_at_its_own_scale(tau):
    """Se integraba siempre hasta 10 ms, y se daba por bueno sin comparar."""
    assert _values("rc-tau", r="1", c=tau, objetivo="", t="", hasta="")["tau"] == Fraction(D("1e-9") if tau == "1n" else D(1000))
    ok, _why = calc_tiempo._primer_orden_por_rk4("RC", D(1), D(1), tau=D("1.01"), puntos=[])
    assert not ok


@pytest.mark.parametrize("series", ["True", "False"])
@pytest.mark.parametrize("r", ["5", "100", "2000"])
def test_second_order_step(series, r):
    """El RLC en paralelo no se podía calcular: la comprobación fallaba siempre."""
    l, c, ohm = 1e-3, 1e-6, float(r)
    zeta = ohm / 2 * math.sqrt(c / l) if series == "True" else math.sqrt(l / c) / 2 / ohm
    got = _values("rlc-2", serie=series, r=r)
    assert float(got["zeta"]) == pytest.approx(zeta) and ("Mp" in got) == (zeta < 1)
    if zeta < 1:
        # el pico, buscado en una simulación paso a paso
        x = y = t = peak = 0.0
        h = 2e-8
        while t < 3 * float(got["tp"]):
            dx, dy = (y / c, (1 - ohm * y - x) / l) if series == "True" else (y / l, (1 - y / ohm - x) / c)
            y += h * dy
            x += h * (y / c if series == "True" else y / l)
            t += h
            if x > peak:
                peak, when = x, t
        assert peak - 1 == pytest.approx(float(got["Mp"]), abs=2e-3) and when == pytest.approx(float(got["tp"]), rel=2e-2)


def test_critical_damping_is_exact():
    assert _values("rlc-2", r="200", l="10m", c="1u")["tipo"] == "crítico" == _values("rlc", r="200", l="10m", c="1u")["regimen"]
    assert calc_tiempo.calc_rlc_2orden("50", "10m", "1u", serie=False).valor["tipo"] == "crítico"


def test_a_long_time_is_not_a_failure():
    """Con pasos fijos, el Runge-Kutta explotaba y se decía que difería."""
    r = circuitos_basicos.calc_zir_zsr("100 ohm", "1 mH", "1 uF", "10 V", "0 V", "0 A", "1 s")
    assert r.sello.veredicto == "verificado" and float(r.valor["total"]) == pytest.approx(10)
    curve = _values("zir-zsr")["curva"]
    assert len(curve) == 25 and curve[0][1] == 3 and _values("zir-zsr", t="0 s")["curva"] == []


# -- señales -----------------------------------------------------------------------------------------------
def test_a_pulse_through_a_low_pass():
    y = dict(_values("excitacion-general", tiempos="0.001; 0.003; 0.005")["y"])
    top = 5 * (1 - math.exp(-3))
    assert [float(v) for v in y.values()] == pytest.approx([5 * (1 - math.exp(-1)), top, top * math.exp(-2)])
    ramp = _values("excitacion-general", excitacion="rampa : 2 : 0", tiempos="4 ms")["y"]
    assert len(ramp) == 25 and float(ramp[-1][1]) == pytest.approx(2 * (0.004 - 0.001 * (1 - math.exp(-4))))
    assert _values("excitacion-general", excitacion="escalón : 5 : 0; escalón : -5 : 0.003")["y"] == _values("excitacion-general", excitacion="pulso : 5 : 0 : 0.003")["y"]
    for bad in ("escalon : 5", "seno : 1 : 0", "", "escalon : x : 0"):
        assert _error("excitacion-general", excitacion=bad)


def test_a_square_wave_through_a_low_pass():
    got = _values("fourier-filtro")
    for (n, f, a, h, phase, out, _p), k in zip(got["armonicos"], (1, 3, 5), strict=False):
        want = 1 / (1 + 1j * 2 * math.pi * 1000 * k * 1e-4)
        assert (n, float(f)) == (str(k), 1000 * k) and float(a) == pytest.approx(20 / math.pi / k)
        assert (float(h), float(phase), float(out)) == pytest.approx((abs(want), math.degrees(cmath.phase(want)), float(a) * abs(want)))
    # la salida en régimen, con la exponencial de cada medio periodo
    edge = 5 * math.tanh(2.5)
    for t, _x, y in got["muestras"][:4]:
        assert float(y) == pytest.approx(5 - (5 + edge) * math.exp(-float(t) / 1e-4), abs=0.02)
    assert _error("fourier-filtro", den="1; -1") and _error("fourier-filtro", max_armonicos="1000000") and _error("fourier-filtro", periodo="0")


def test_the_engine_itself_refuses():
    with pytest.raises(EntradaInvalida, match="serie o paralelo"):
        calc_dc.calc_serie_paralelo("1,2", "cascada")
    with pytest.raises(EntradaInvalida, match="falta"):
        calc_ac.calc_lc_geo("solenoide", N="10", l="1 cm")


# -- la pantalla que las tiene todas -----------------------------------------------------------------------
def test_every_calculator_of_the_engine_is_somewhere():
    engine = {k.removeprefix("CI-CALC-") for k in T._engine()[0]}
    shown = [t for g in T.everywhere() for x in g["tools"] for t in [x["id"]]]
    assert set(shown) == engine and len(shown) == len(engine) == T.shelves([])[0]["count"]
    assert all(T.home(t) for t in engine) and T.home("nada") == ""


def test_shelves_and_search():
    assert [s["id"] for s in T.shelves([])] == ["", "calculators", *(a for a in T.AREAS if a != "calculators")] and T.shelves(["rlc"])[1]["id"] == "recent"
    ids = lambda **k: [t["id"] for g in T.everywhere(**k) for t in g["tools"]]
    assert ids(shelf="rf") == list(itertools.chain(*(tools for _g, tools in T.AREAS["rf"].groups)))
    assert ids(shelf="recent", recent=["plasma", "rlc"]) == ["plasma", "rlc"] and ids(shelf="recent", recent=["plasma", "rlc"], query="amortiguamiento") == ["rlc"]
    assert "guia-onda" in ids(query="alta frecuencia guía") and ids(query="xyzzy") == [] and "divisor" in ids(query="divisor")
