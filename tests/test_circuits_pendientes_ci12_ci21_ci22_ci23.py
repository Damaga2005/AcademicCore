# SPDX-License-Identifier: MIT
"""CI-12, CI-21, CI-22 y CI-23, y la alterna con transistores en Resolver: contra la cuenta a mano u otro camino."""

from __future__ import annotations

import cmath
import json
import math
import re

import pytest

from academic_core.domain.circuits.circuits._complejos import Z
from academic_core.domain.circuits.circuits.resolutor import calcular, resolver


@pytest.mark.parametrize(("topo", "r"), [("serie", "10ohm"), ("serie", "100ohm"), ("paralelo", "100ohm"), ("paralelo", "10ohm")])
def test_resonance_edges_are_exact_with_any_q(topo, r):
    v = calcular("resonancia", topo=topo, r=r, l="1mH", c="1uF").valor
    ohms, w = float(r[:-3]), 2 * math.pi
    for f in (float(v["f1"]), float(v["f2"])):
        x = w * f * 1e-3 - 1 / (w * f * 1e-6) if topo == "serie" else w * f * 1e-6 - 1 / (w * f * 1e-3)
        assert abs(x) == pytest.approx(ohms if topo == "serie" else 1 / ohms, rel=1e-9)
    assert float(v["f2"] - v["f1"]) == pytest.approx(float(v["BW"]), rel=1e-12)


def test_the_case_of_the_ticket():
    v = calcular("resonancia", topo="serie", r="10ohm", l="1mH", c="1uF").valor
    assert float(v["f1"]) == pytest.approx(4299.7, abs=0.1) and float(v["f2"]) == pytest.approx(5891.3, abs=0.1)


def test_a_complex_can_be_read():
    assert str(Z("1.5", "-2")) == "1.5 - j2" and f"{Z(1, '0.33333333'):.3g}" == "1 + j0.333" and repr(Z(1, 2)) == "1 + j2"


def _rf(name):
    from academic_core.domain.circuits.circuits import rf_lineas as L
    from academic_core.domain.circuits.circuits import rf_sistemas as S
    return {
        "linea-inversa": lambda: L.calc_linea_inversa("1 V", "1.1 V", "60", "1.5 m", "300 MHz", "2", "30", "50 ohm", "10 V", "0", "0"),
        "doble-stub": lambda: L.calc_doble_stub("75+40j ohm", "50 ohm", "0.375"),
        "onda-plana": lambda: L.calc_onda_plana({"x": "-0.3j", "z": "-0.4j"}, campo="E", componentes="y"),
        "amplificador-rf": lambda: S.calc_amplificador_rf("0.5", "0.05", "2", "0.4", "50 ohm", "1 GHz"),
        "oscilador-rf": lambda: S.calc_oscilador_rf([("1 GHz", "1.3∠20"), ("1.1 GHz", "1.2∠-20")], "0.9∠0"),
    }[name]()


@pytest.mark.parametrize("name", ["linea-inversa", "doble-stub", "onda-plana", "amplificador-rf", "oscilador-rf"])
def test_the_rf_calculators_write_their_complex_numbers(name):
    """CI-21: antes salía «Z_g = » o el nombre del objeto."""
    r = _rf(name)
    words = f"{r.valor} {r.traza} {r.sello}"
    assert "object at" not in words and "= ;" not in words and not re.search(r"= ['\"]", words)
    assert re.search(r"-?[0-9.e-]+ [+-] j[0-9.]", words)


@pytest.mark.parametrize("raw", ["1M", "2.2M", "4M7"])
def test_one_m_is_warned_in_a_netlist(raw):
    r = resolver(f"V1 a 0 10\nR1 a b {raw}\nR2 b 0 1k", "I(R1)")
    assert any("la M sola es mili" in a and "Meg" in a for a in r.avisos)


@pytest.mark.parametrize("raw", ["1Meg", "1m", "1k", "1MEG"])
def test_no_warning_when_it_is_clear(raw):
    assert not any("mili" in a for a in resolver(f"V1 a 0 10\nR1 a b {raw}\nR2 b 0 1k", "I(R1)").avisos)


def test_reliability_takes_what_json_gives():
    tree = json.loads('["serie", ["a", ["paralelo", ["b", "c"]]]]')
    lam = {"a": "100", "b": "5000", "c": "7000"}
    got = calcular("fiabilidad", estructura=tree, lambdas=lam, t="8760")
    a, b, c = (math.exp(-float(v) * 1e-9 * 8760) for v in lam.values())
    assert float(got.valor["R"]) == pytest.approx(a * (1 - (1 - b) * (1 - c)), rel=1e-12)
    assert got.valor["R"] == calcular("fiabilidad", estructura=("serie", ("a", ("paralelo", ("b", "c")))), lambdas=lam, t="8760").valor["R"]


def test_low_cut_by_short_circuit_time_constants():
    from academic_core.domain.circuits.circuits.amplificadores_an import calc_polos_inferiores
    from academic_core.domain.circuits.circuits.resolutor import _circuito
    c = _circuito("V1 in 0 AC 1\nC1 in a 1u\nR1 a 0 10k\nE1 b 0 a 0 1\nC2 b out 1u\nR2 out 0 100k")[0]
    r = calc_polos_inferiores(c, "V1", "out")
    f1, f2 = 1 / (2 * math.pi * 1e4 * 1e-6), 1 / (2 * math.pi * 1e5 * 1e-6)
    assert float(r.valor["fL_estimada"]) == pytest.approx(f1 + f2, rel=1e-9) and r.valor["dominante"] == "C1"
    # |H|² = 1/2 con dos paso altos: f⁴ − (f1²+f2²)f² − f1²f2² = 0
    assert r.sello.veredicto == "verificado"
    s, p = f1 * f1 + f2 * f2, f1 * f1 * f2 * f2
    assert float(r.valor["fL_exacta"]) == pytest.approx(math.sqrt((s + math.sqrt(s * s + 4 * p)) / 2), rel=1e-6)


# -- V(nodo)@f con diodos y transistores ----------------------------------------------------------------------
DIODE = "V1 a 0 DC 5 AC 0.01\nR1 a b 1k\nD1 b 0 DM\nC1 b 0 1u\n.model DM D(Is=1e-14)"


def test_ac_voltage_and_current_around_the_diode():
    r = resolver(DIODE, "V(b)@1kHz, I(R1)@1kHz, V(b)")
    vd = float(r.valores["V(b)"])
    rd = 0.025852 / ((5 - vd) / 1e3)                            # n·V_T/I
    z = 1 / (1 / rd + 2j * math.pi * 1e3 * 1e-6)
    want = 0.01 * z / (z + 1000)
    got = r.valores["V(b)@1kHz"]
    assert complex(float(got.re), float(got.im)) == pytest.approx(want, rel=2e-3)
    i = r.valores["I(R1)@1kHz"]
    assert complex(float(i.re), float(i.im)) == pytest.approx((0.01 - want) / 1000, rel=2e-3)
    assert "Q" in r.texto() or "punto" in r.texto()


def test_h_and_cut_with_a_diode():
    r = resolver(DIODE, "fc(a,b), V(b)")
    rd = 0.025852 / ((5 - float(r.valores["V(b)"])) / 1e3)
    side, f = r.valores["fc(a,b)"][0]
    assert side == "superior" and f == pytest.approx(1 / (2 * math.pi * (rd * 1000 / (rd + 1000)) * 1e-6), rel=3e-3)


def test_a_common_emitter_gives_the_same_as_its_gain():
    from academic_core.application.circuit_examples import example
    r = resolver(example("bjt")[0], "V(c)@1kHz, Av(in,c)@1kHz")
    v = r.valores["V(c)@1kHz"]
    assert complex(float(v.re), float(v.im)) == pytest.approx(r.valores["Av(in,c)@1kHz"], rel=1e-9)    # Vin lleva AC 1
    assert abs(cmath.phase(complex(float(v.re), float(v.im)))) > 3


# -- Zin y Zout con transistores en cualquier par de nodos ---------------------------------------------------------
CE_STAGE = ("VCC vcc 0 12\nRB1 vcc b 47k\nRB2 b 0 10k\nRC vcc c 2.2k\nRE e 0 1k\nQ1 c b e QN\nVin in 0 AC 1\nC1 in b 1\n"
            ".model QN NPN(Bf=100)")                                  # C1 de 1 F: un corto a 1 kHz


def test_the_impedance_is_that_of_the_node_asked():
    """Antes, Zin(e,0) y Zin(c,0) daban la impedancia que ve la fuente."""
    r = resolver(CE_STAGE, "Zin(b,0)@1kHz, Zin(e,0)@1kHz, Zin(c,0)@1kHz, Zout(c,0)@1kHz, Zin(c,vcc)@1kHz, V(e), V(vcc,c)")
    ic = float(r.valores["V(vcc,c)"]) / 2200
    rpi = 100 * 0.025852 / ic
    par = lambda *z: 1 / sum(1 / x for x in z)  # noqa: E731
    v = {k: abs(complex(r.valores[f"{k}@1kHz"])) for k in ("Zin(b,0)", "Zin(e,0)", "Zin(c,0)", "Zout(c,0)", "Zin(c,vcc)")}
    assert v["Zin(b,0)"] == pytest.approx(par(47e3, 10e3, rpi + 101 * 1000), rel=2e-3)
    assert v["Zin(e,0)"] == pytest.approx(par(1000, rpi / 101), rel=2e-3)       # la base, a masa por la fuente
    assert v["Zin(c,0)"] == v["Zout(c,0)"] == pytest.approx(2200, rel=2e-3) and v["Zin(c,vcc)"] == pytest.approx(2200, rel=2e-3)
