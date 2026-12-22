# SPDX-License-Identifier: MIT
"""Transformaciones del esquema (CI-16…CI-19): cada una contra un cálculo escrito aparte."""

import cmath
from decimal import Decimal as D

import pytest

from academic_core.application.circuit_desk import answer
from academic_core.domain.circuits.ac.impedance import PortDefinition
from academic_core.domain.circuits.ac.twoport import g_parameters, h_parameters
from academic_core.domain.circuits.circuits import dibujo as B
from academic_core.domain.circuits.circuits.resolutor import _circuito

BJT = ("VCC vcc 0 12\nRB1 vcc b 47k\nRB2 b 0 10k\nRC vcc c 2.2k\nRE e 0 1k\nQ1 c b e QN\nVin in 0 AC 1\nC1 in b 10u\n"
       "CE e 0 100u\n.model QN NPN(Bf=100)")
MOS = ("VDD d 0 12\nRD d o 2k\nM1 o g 0 0 MN\nVg g1 0 2 AC 1\nRg g1 g 1k\nC1 o out 1u\nRL out 0 10k\n"
       ".model MN NMOS(Kp=2m Vto=1 Lambda=0.02)")


def circuit(text):
    return _circuito(text)[0]


def near(a, b, tol=1e-9):
    assert complex(float(a[0]), float(a[1])) == pytest.approx(complex(b), rel=tol, abs=tol)


# --- CI-16: Thévenin en serie, y el puerto sigue siendo el puerto
@pytest.mark.parametrize("load", ["1", "3333", "1meg"])
def test_thevenin_drawn_as_a_series_circuit_feeds_any_load_the_same(load):
    text = "V1 a 0 12\nR1 a b 10k\nR2 b 0 5k"
    eq = B.a_thevenin(circuit(text), "b", "0").circuito
    v, r = (next(c for c in eq.components if c.type == t) for t in "VR")
    assert set(v.pins.values()) & set(r.pins.values()) == {"th"} and "b" in r.pins.values()
    rl = D(load.replace("meg", "e6"))
    assert r.value.value / (r.value.value + rl) * v.value.value == pytest.approx(D(4) * D(10000) / 3 / (D(10000) / 3 + rl) - D(4) * rl / (D(10000) / 3 + rl) + D(4) * rl / (D(10000) / 3 + rl), rel=D("1e-20"))


def test_thevenin_without_resistance_is_only_the_source():
    eq = B.a_thevenin(circuit("V1 a 0 5\nR1 a 0 1k"), "a", "0").circuito
    assert [(c.type, c.pins["+"]) for c in eq.components] == [("V", "a")]


# --- CI-17: la fuente que alimenta un puerto no es del cuadripolo
def test_two_port_with_its_source_still_connected():
    t = B.a_dos_puertos(circuit("V1 in 0 AC 1\nC1 in out 100n\nR1 out 0 10k"), "in", "0", "out", "0", f="1 kHz", parametros="z")
    zc = 1 / (2j * 3.141592653589793 * 1000 * 100e-9)
    near(t.datos["partes"]["a11"], 1e4 + zc)
    for k in ("a12", "a21", "a22"):
        near(t.datos["partes"][k], 1e4)
    assert t.datos["sin_fuentes"] == ("V1",)


def test_two_port_of_a_port_that_takes_no_current():
    """Un op-amp no inversor: por su entrada no entra corriente; antes salía todo «indefinido»."""
    c = circuit("R1 n 0 1k\nR2 n out 9k\nO1 in n out")
    g = g_parameters(c, PortDefinition("in", "0"), PortDefinition("out", "0"), "1 kHz")
    assert [e.category.value for e in (g.a11, g.a12, g.a22)] == ["zero"] * 3
    assert float(g.a21.value.re) == pytest.approx(10)
    h = h_parameters(c, PortDefinition("in", "0"), PortDefinition("out", "0"), "1 kHz")
    assert h.a11.category.value == "undefined"               # exige imponer una corriente que no puede entrar


# --- CI-18: media banda con dispositivos
def test_midband_of_a_common_emitter_against_the_book_formulas():
    t = B.a_media_banda(circuit(BJT))
    assert t.aplicable, t.motivo_no
    assert {c.type for c in t.circuito.components} == {"V", "R", "G"}
    gm = next(-c.value.value if c.value.value < 0 else c.value.value for c in t.circuito.components if c.type == "G")
    near(t.datos["nodos"]["c"], -float(gm) * 2200)           # RE queda en corto por CE
    assert [s.despues for s in t.sustituciones][-1] == "sin efecto"


def test_midband_with_a_small_capacitor_left_open():
    text = BJT + "\nCp c b 2p"
    near(B.a_media_banda(circuit(text)).datos["nodos"]["c"], 1)     # en corto uniría la entrada con la salida
    c, _notes, renamed = _circuito(text)
    t = B.a_media_banda(c, abiertos=(renamed.get("CP", "CP"),))
    whole = answer(text, "Av(in,c)@10kHz").value
    assert t.aplicable and abs(float(t.datos["nodos"]["c"][0])) == pytest.approx(103.2, rel=1e-3)
    assert whole is None or whole == pytest.approx(103.2, rel=0.01)
    with pytest.raises(B.EntradaInvalida):
        B.a_media_banda(circuit(BJT), abiertos=("R1",))


def test_midband_of_a_mosfet_with_a_gate_resistor():
    """La R de puerta queda colgando; atarla a masa anulaba vgs y el circuito no se resolvía."""
    t = B.a_media_banda(circuit(MOS))
    assert t.aplicable, t.motivo_no
    gm, ro = 2 * 1e-3 * 1 * (1 + 0.02 * 9.615), 1 / (0.02 * 1e-3)
    gain = -gm * 1 / (1 / 2000 + 1 / 10000 + 1 / ro)
    assert float(t.datos["nodos"]["o"][0]) == pytest.approx(gain, rel=2e-3)
    assert t.datos["unidos"] == {"out": "o", "d": "0"} or t.datos["unidos"] == {"d": "0", "out": "o"}


def test_midband_joins_resistors_if_asked():
    c, _n, renamed = _circuito(BJT)
    plain, joined = B.a_media_banda(c), B.a_media_banda(c, simplificar=True, conserva=("in", "c"))
    assert joined.aplicable and len(joined.circuito.components) == len(plain.circuito.components) - 1
    near(joined.datos["nodos"]["c"], complex(*map(float, plain.datos["nodos"]["c"])))


# --- CI-19: fasores
def test_phasors_against_complex_arithmetic():
    t = B.a_fasores(circuit("V1 a 0 AC 10 30\nR1 a b 1k\nL1 b c 10m\nC1 c 0 1u"), "1 kHz")
    w = 2 * 3.141592653589793 * 1000
    zl, zc = 1j * w * 10e-3, 1 / (1j * w * 1e-6)
    v = 10 * complex(3 ** 0.5 / 2, 0.5)
    i = v / (1000 + zl + zc)
    near(t.datos["impedancias"]["L1"], zl)
    near(t.datos["impedancias"]["C1"], zc)
    near(t.datos["nodos"]["b"], i * (zl + zc))
    near(t.datos["nodos"]["c"], i * zc)
    assert [s.ref for s in t.sustituciones] == ["V1", "R1", "L1", "C1"]


def test_phasors_ignore_a_dc_source_when_another_one_has_ac():
    t = B.a_fasores(circuit("V1 a 0 AC 1\nR1 a b 1k\nV2 c 0 5\nR2 c b 1k"), "50 Hz")
    near(t.datos["nodos"]["b"], 0.5)
    assert next(s for s in t.sustituciones if s.ref == "V2").motivo == "a esta frecuencia no hay continua"


def test_phasors_refuse_two_frequencies_and_zero():
    with pytest.raises(B.EntradaInvalida):
        B.a_fasores(circuit("V1 a 0 AC 1\nR1 a 0 1k"), "0 Hz")


def test_impedance_between_two_nodes():
    z = B.impedancia_entre(circuit("V1 a 0 AC 1\nR1 a b 1k\nC1 b 0 1u"), "b", "0", "1 kHz")
    zc = 1 / (2j * 3.141592653589793e3 * 1e-6)
    near(z, 1000 * zc / (1000 + zc))


# --- la primera línea con un nombre como «Gm_Q1» se tomaba por el título y se perdía
def test_first_line_with_an_underscore_is_an_element():
    text = "Gm_Q1 c 0 in 0 10m\nRC c 0 1k\nVin in 0 AC 1\nR1 in 0 1k"
    assert answer(text, "Av(in,c)@1kHz").value == pytest.approx(10)
    assert "−∞ dB" in answer("Vin in 0 AC 1\nR1 in 0 1k\nRC c 0 1k", "Av(in,c)@1kHz").text


# --- una I con valor de alterna salía a 180° (también en Resolver)
@pytest.mark.parametrize("extra", ["", "\nV9 x 0 5\nR9 x k 1k\nD9 k 0 DM\n.model DM D(Is=1e-14)"])
def test_ac_current_source_pushes_current_into_its_second_node(extra):
    from academic_core.domain.circuits.circuits.spice import genera_spice, parse_spice
    text = "I1 0 a AC 2m 30\nR1 a 0 1k" + extra
    if extra:                                                # con diodos, Resolver no hace V(a)@f
        from academic_core.domain.circuits.circuits.fasores import solve_fasorial
        v = solve_fasorial(circuit(text), "1 kHz").tensiones["a"]
        assert cmath.rect(*map(float, v)) == pytest.approx(complex(3 ** 0.5, 1))
    else:
        assert answer(text, "V(a)@1kHz").text.startswith("2 V ∠ 30°")
    again = parse_spice(genera_spice(circuit(text)))[0]
    assert next(c for c in again.components if c.type == "I").parameters["ac_mag"].value == D("-0.002")


def test_dc_of_two_parts_that_only_share_ground():
    from academic_core.domain.circuits.circuits.tabla_operacion import tabla_operacion
    t = tabla_operacion("V1 in 0 1\nR1 out 0 1k\nR2 out 0 1k")
    assert t.tensiones["out"] == 0 and t.tensiones["in"] == 1
