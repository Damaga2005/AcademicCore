# SPDX-License-Identifier: MIT
"""Lo que se le puede preguntar al resolutor sobre un circuito escrito por una persona.

Regresiones de CI-2 a CI-11 (``docs/roadmap/PENDIENTES_MOTOR_REDISENO_UI.md``). Los valores esperados son
los de la fórmula cerrada de cada circuito, escrita aquí; validan estos casos, no el resolutor entero.
"""

import math

import pytest

from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.lectura_respuesta import magnitud, numero
from academic_core.domain.circuits.circuits.resolutor import analisis_posibles, metodos_de, resolver
from academic_core.domain.circuits.circuits.tabla_operacion import tabla_operacion

RC = "V1 in 0 10\nR1 in out 1k\nC1 out 0 1u"
RCPA = "V1 in 0 AC 1\nC1 in out 100n\nR1 out 0 10k"
DIODO = "V1 a 0 5\nR1 a b 1k\nD1 b 0 DMOD\n.model DMOD D(Is=1e-14)"
DIVISOR = "V1 a 0 12\nR1 a b 10k\nR2 b 0 5k"
BJT = ("VCC vcc 0 12\nVIN in 0 AC 1\nC1 in b 10u\nRB1 vcc b 47k\nRB2 b 0 10k\nRC vcc c 2.2k\n"
       "RE e 0 1k\nCE e 0 100u\nQ1 c b e QN\n.model QN NPN(Bf=100)")


def _una(netlist, pide, **kw):
    return resolver(netlist, pide, **kw).valores[pide]


def test_the_resistor_of_a_charged_rc_carries_nothing():
    r = resolver(RC, ["V(out)", "I(R1)", "P(R1)"])
    assert [r.valores[p] for p in ("V(out)", "I(R1)", "P(R1)")] == [10, 0, 0]


@pytest.mark.parametrize("ohms", [2000, 1000, 100, 10, 1])
def test_series_rlc_step_matches_the_closed_form(ohms):
    """i_L(t) = (V/L)·sinh(βt)/β·e^(−αt), con α = R/2L y β² = α² − 1/LC."""
    sol = resolver(f"V1 in 0 1\nC1 in a 1u\nL1 a out 1m\nR1 out 0 {ohms}", "x(L1)").valores["x(L1)"]
    alfa, c2 = ohms / 2e-3, (ohms / 2e-3) ** 2 - 1e9
    b = math.sqrt(abs(c2))
    for t in (1e-7, 1e-5, 1e-4, 1e-3):
        if c2 > 0:
            i = 1e3 * (math.exp((b - alfa) * t) - math.exp((-b - alfa) * t)) / (2 * b)
        else:
            i = 1e3 * math.exp(-alfa * t) * math.sin(b * t) / b
        assert float(sol.evalua(_dec(t))) == pytest.approx(i, rel=1e-9, abs=1e-15)


def _complejo(z):
    return z if isinstance(z, complex) else complex(float(z.re), float(z.im))


def _dec(x):
    from decimal import Decimal
    return Decimal(repr(x))


def test_a_source_with_only_ac_is_zero_in_dc_and_one_with_both_keeps_both():
    assert _una(RCPA, "V(in)") == 0
    r = resolver("V1 a 0 5 AC 1\nR1 a b 1k\nR2 b 0 1k", ["V(b)", "V(b)@1kHz"])
    assert r.valores["V(b)"] == 2.5
    assert _complejo(r.valores["V(b)@1kHz"]) == pytest.approx(0.5)


def test_diode_power_is_in_watts_and_balances():
    r = resolver(DIODO, ["V(b)", "I(D1)", "P(V1)", "P(R1)", "P(D1)"])
    v, i = float(r.valores["V(b)"]), float(r.valores["I(D1)"])
    assert i == pytest.approx((5 - v) / 1000, rel=1e-6)
    assert i == pytest.approx(1e-14 * (math.exp(v / 0.02585) - 1), rel=0.02)        # Vt a 300 K
    assert float(r.valores["P(D1)"]) == pytest.approx(v * i, rel=1e-6)
    assert " W " in r.respuestas["P(R1)"]
    assert float(sum(r.valores[p] for p in ("P(V1)", "P(R1)", "P(D1)"))) == pytest.approx(0, abs=1e-9)


def test_ideal_opamp_is_written_with_three_nodes():
    r = resolver("V1 in 0 1\nR1 in n 1k\nR2 n out 10k\nO1 0 n out", "V(out)")
    assert r.valores["V(out)"] == -10


def test_input_impedance_leaves_out_the_source_that_feeds_it():
    z = _complejo(_una(RCPA, "Zin(in,0)@1kHz"))
    assert z.real == pytest.approx(10000, rel=1e-9)
    assert z.imag == pytest.approx(-1 / (2 * math.pi * 1000 * 100e-9), rel=1e-6)


def test_no_norton_where_a_source_fixes_the_voltage():
    pedidos = [p for _g, _t, p in analisis_posibles(DIVISOR)["opciones"]]
    assert "Thevenin(a,0)" in pedidos and "Norton(b,0)" in pedidos and "Norton(a,0)" not in pedidos
    with pytest.raises(EntradaInvalida, match="Rth = 0"):
        resolver(DIVISOR, "Norton(a,0)")


def test_the_output_of_an_amplifier_is_its_collector():
    ap = analisis_posibles(BJT)
    assert (ap["entrada"], ap["salida"]) == ("in", "c")
    con_carga = BJT.replace("Q1 c b e QN", "Q1 c b e QN\nC2 c sal 10u\nR9 sal 0 10k")
    assert analisis_posibles(con_carga)["salida"] == "sal"


def test_nothing_proposed_moves_in_a_circuit_without_dc():
    assert not [p for _g, _t, p in analisis_posibles(RCPA)["opciones"] if p.startswith("x(")]


@pytest.mark.parametrize("linea, motivo", [
    ("D1 b 0", "modelo"), ("Q1 b a 0", "modelo"), ("D1 b 0 NOEXISTE", "NOEXISTE"), ("X9 a b NOEXISTE", "X9"), ("R9 a", "R9")])
def test_an_element_that_cannot_be_read_stops_the_solution(linea, motivo):
    with pytest.raises(EntradaInvalida, match=motivo):
        resolver(f"V1 a 0 5\nR1 a b 1k\nR2 b 0 1k\n{linea}", "V(b)")


def test_an_unknown_node_says_which_ones_exist():
    with pytest.raises(EntradaInvalida, match="los del circuito son"):
        resolver(DIVISOR, "V(zz)")


def test_symbols_on_a_current_source_keep_its_sign():
    """I1 inyecta en b: V(b) = Ix·R1, positiva."""
    r = resolver("I1 0 b 1m\nR1 b 0 1k", "V(b)", simbolos={"I1": "Ix", "R1": "Ra"})
    assert "-" not in r.respuestas["V(b)"] and "−" not in r.respuestas["V(b)"]


def test_the_previous_circuit_can_be_text():
    """El condensador estaba a 5 V y pasa a 10 V: v(t) = 10 − 5·e^(−t/1 ms)."""
    r = resolver(RC, "x(C1)", previo=RC.replace("V1 in 0 10", "V1 in 0 5"))
    assert r.respuestas["x(C1)"] == "v_C1(t) = 10 V − 5 V·e^(−t/1 ms)"


def test_every_method_offered_gives_the_same_answer():
    ofrecidos = metodos_de(DIVISOR)
    assert {m for m, _n, ok, _p in ofrecidos if ok} >= {"SERIE_PARALELO", "NODAL", "MNA"}
    for codigo, _nombre, ok, _motivo in ofrecidos:
        if ok:
            assert resolver(DIVISOR, "V(b)", metodo=codigo).valores["V(b)"] == 4, codigo
    assert metodos_de(DIODO) == []


def test_steps_are_structured_and_use_the_names_written():
    r = resolver(BJT, "Q")
    assert len(r.detalle) >= len(r.pasos) and all(p.fase and p.regla for p in r.detalle)
    assert "V9701" not in " ".join(p.despues or "" for p in r.detalle)


@pytest.mark.parametrize("netlist, exacta", [(DIVISOR, True), (DIODO, False), (BJT, False)])
def test_operating_table_balances(netlist, exacta):
    t = tabla_operacion(netlist)
    assert t.exacta is exacta and t.desequilibrio < 1e-6
    assert t.absorbida > 0


def test_operating_table_keeps_the_names_written():
    refs = {e.ref for e in tabla_operacion(BJT).elementos}
    assert {"VCC", "RB1", "RC", "RE", "CE", "Q1"} <= refs


def test_transfer_function_is_read_as_a_book_writes_it():
    r = resolver(RC, "H(in,out)")
    assert r.respuestas["H(in,out)"] == "H(s) = 1000 / (s + 1000)"
    lectura = next(p for p in r.detalle if p.regla.startswith("Lectura"))
    assert "paso bajo" in lectura.regla and "159,2 Hz" in lectura.despues


@pytest.mark.parametrize("x, unidad, texto", [
    (0.00125, "A", "1,25 mA"), (-4700, "Ω", "−4,7 kΩ"), (0, "V", "0 V"), (999.96, "Ω", "1 kΩ"),
    (1e-20, "A", "1·10⁻²⁰ A"), (float("inf"), "Ω", "∞ Ω"), (42.5, "dB", "42,5 dB"), (1e-15, "F", "1 fF")])
def test_quantities_with_prefix(x, unidad, texto):
    assert magnitud(x, unidad) == texto


@pytest.mark.parametrize("x, texto", [(1234.5, "1234"), (0.00012345, "0,0001234"), (1.5e9, "1,5·10⁹"), (100000, "100000")])
def test_plain_numbers(x, texto):
    assert numero(x)[:len(texto) - 1] == texto[:-1]
