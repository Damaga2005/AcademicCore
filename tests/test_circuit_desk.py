# SPDX-License-Identifier: MIT
"""UI-12: respuestas, comprobar lo que da el estudiante, métodos, tolerancias y ficheros de Resolver, sin interfaz.

Los valores esperados están hechos a mano con la fórmula de cada circuito, no con el motor."""

from __future__ import annotations

import math

import pytest
from test_projects import app  # noqa: F401 - fixture

from academic_core.application import circuit_desk as D
from academic_core.application import circuit_examples as X
from academic_core.application import circuit_files as F
from academic_core.application.circuit_sketch import read, same_wiring
from academic_core.domain.circuits.circuits.lectura_respuesta import magnitud


@pytest.mark.parametrize("key", X.TITLES)
def test_every_typical_circuit_answers_what_it_proposes(key):
    text, _sketch, asks = X.example(key)
    for ask in D.split(asks):
        a = D.answer(text, ask)
        assert not a.error and a.text and a.steps, (ask, a.error)


def test_values_worked_by_hand():
    half = X.example("divisor")[0]
    assert D.answer(half, "V(b)").value == pytest.approx(12 * 5 / 15) and D.answer(half, "V(b)").text == "4 V"
    assert D.answer(half, "P(R2)").value == pytest.approx(16 / 5000)
    # nudo b y c a mano: 7,5 V y 57/8 V → 0,375 mA por R3
    assert D.answer(X.example("puente")[0], "I(R3)").value == pytest.approx(0.375e-3)
    a = D.answer(X.example("rc")[0], "x(C1,1m)")
    assert a.value == pytest.approx(10 * (1 - math.exp(-1))) and a.unit == "V"
    assert D.answer(X.example("opamp")[0], "V(out)").value == pytest.approx(-10)
    assert D.answer("V1 a 0 2\nR1 a b 1k\nR2 b 0 2k", "V(b)").text == "1,333 V (= 4/3)"
    z = D.answer("V1 in 0 AC 1\nR1 in out 1k\nC1 out 0 1u", "V(out)@159.155Hz")
    assert z.value == pytest.approx(1 / math.sqrt(2), rel=1e-4) and "∠ −45°" in z.text


def test_a_switch_and_an_initial_value():
    # cargado a 10 V antes de cerrar S1; después se descarga por R2 con 1 ms... en paralelo R1||R2 = 500 Ω y va a 5 V
    text = "V1 a 0 10\nR1 a b 1k\nS1 b c abierto cerrado\nR2 c 0 1k\nC1 b 0 1u"
    assert D.answer(text, "x(C1,0.5m)").value == pytest.approx(5 + 5 * math.exp(-1))
    assert D.answer(text, "I(S1)").value == pytest.approx(5e-3) and "S1" in D.answer(text, "I(S1)").steps[-1]["lines"][0] + "S1"
    assert D.answer("V1 a 0 0\nR1 a b 1k\nC1 b 0 1u IC=8", "x(C1,1m)").value == pytest.approx(8 * math.exp(-1))


def test_errors_are_answers_not_exceptions():
    a = D.answer("V1 a 0 5\nR1 a 0 1k", "V(noexiste)")
    assert a.error and not a.text
    assert D.answer("R1 a", "V(a)").error and D.study("").error and D.study("V1 a 0 5\nV2 a 0 3").table_error
    assert D.answer(X.example("puente")[0], "Thevenin(b,0)", letters=True).error


def test_letters_and_methods():
    text = X.example("divisor")[0]
    assert D.answer(text, "V(b)", letters=True).text in ("R2·V1/(R1+R2)", "V1·R2/(R1+R2)", "(R2·V1)/(R1+R2)")
    rows = {r["code"]: r for r in D.compare(X.example("puente")[0], "V(b)")}
    assert {r["value"] for r in rows.values() if r["usable"]} == {7.5} and rows["MALLAS"]["usable"]
    assert not rows["SERIE_PARALELO"]["usable"] and rows["SERIE_PARALELO"]["why"] and "NODAL" not in rows["SERIE_PARALELO"]["why"]


def test_checking_the_students_result():
    ok = lambda right, given, unit="V": D.check(right, given, unit)  # noqa: E731
    assert ok(7.5, "7,5 V")["ok"] and ok(7.5, "7500 mV")["ok"] and ok(7.5, "7.53")["ok"] and ok(7.5, "15/2")["ok"] and ok(2e-3, "2·10^-3", "A")["ok"]
    assert "signo" in ok(7.5, "-7,5")["text"] and "10³ veces mayor" in ok(2e-3, "2 A", "A")["text"] and "menor" in ok(1000, "1", "Ω")["text"]
    assert "eficaz" in ok(10, "7,07")["text"] and "½" in ok(10, "5")["text"]
    wrong = ok(7.5, "3")
    assert not wrong["ok"] and "7,5" not in wrong["text"] and "menor" in wrong["text"]
    assert ok(0, "0")["ok"] and not ok(0, "1")["ok"] and not ok(5, "0")["ok"]
    for bad in ("", "hola", "7,5 A"):
        with pytest.raises(ValueError):
            ok(7.5, bad)


def test_tolerances_of_a_divider():
    # V(b) = 12·R2/(R1+R2): sensibilidad relativa ∓R1/(R1+R2) = ∓2/3; esquinas a mano
    found = D.tolerances(X.example("divisor")[0], "V(b)", 5)
    low, high = 12 * 4.75 / (10.5 + 4.75), 12 * 5.25 / (9.5 + 5.25)
    assert found["low"] == f"{low:.4g} V".replace(".", ",") and found["high"] == f"{high:.4g} V".replace(".", ",")
    assert {r["ref"]: r["text"] for r in found["rows"]} == {"R1": "−0,667 %", "R2": "0,667 %"}
    with pytest.raises(ValueError):
        D.tolerances(X.example("divisor")[0], "V(b)", 100)
    with pytest.raises(ValueError):
        D.tolerances(X.example("divisor")[0], "Thevenin(b,0)", 5)


def test_curves():
    c = D.answer(X.example("rc")[0], "fc(in,out)").curves[0]
    assert c["kind"] == "bode" and c["marks"] == [pytest.approx(1000 / (2 * math.pi))]
    k = min(range(len(c["x"])), key=lambda i: abs(c["x"][i] - c["marks"][0]))
    f = c["x"][k] * 2 * math.pi / 1000
    assert c["y"][k] == pytest.approx(-10 * math.log10(1 + f * f)) and c["phase"][k] == pytest.approx(-math.degrees(math.atan(f)))
    t = D.answer(X.example("rc")[0], "x(C1)").curves[0]
    assert t["tau"] == pytest.approx(1e-3) and t["y"][0] == 0 and t["y"][-1] == pytest.approx(10 * (1 - math.exp(-5)))


def test_writing_numbers():
    assert D.pretty("V(b) = 0.00125 A") == "V(b) = 1,25 mA" and D.pretty("2*s^2 + 1000") == "2·s² + 1000" and D.pretty("5e-3 V ∠ -45°") == "5 mV ∠ −45°"
    assert D.split("V(a,b), I(R1); V(a,b)\nQ") == ["V(a,b)", "I(R1)", "Q"]


def test_from_the_statement():
    found = D.from_statement("V1 = 12 V, R1 = 2 kΩ, R2 = 4 kΩ y R3 = 1 kΩ. Calcula la corriente por R3 y la tensión V_b.", "V1 a 0\nR1 a b\nR2 b 0\nR3 b 0")
    assert sorted(found["asks"]) == ["I(R3)", "V(b)"] and found["read"]
    # R2||R3 = 800 Ω: V(b) = 12·0,8/2,8
    assert D.answer(found["text"], "V(b)").value == pytest.approx(12 * 0.8 / 2.8)


# -- ficheros --------------------------------------------------------------------------------------
@pytest.mark.parametrize("key", X.TITLES)
def test_exports_of_every_typical_circuit(key):
    text = X.example(key)[0]
    out = F.spice(text, "prueba")
    lines, _extra, problems = read("\n".join(x for x in out.splitlines()[1:] if x not in (".op", ".end")))
    assert out.startswith("* prueba\n") and out.rstrip().endswith(".end") and not problems and len(lines) == len(read(text)[0])
    assert "\\begin{circuitikz}" in F.latex(text) and F.materials(text).startswith("Tipo,")


def test_saved_and_opened_with_its_drawing(app):  # noqa: F811
    eng = app.engineering
    text, sketch, _asks = X.example("bjt")
    F.save(eng, "Ampli", "Etapa", text, sketch, ["Q"])
    assert F.open_saved(eng, "Ampli", "Etapa") == (text, sketch, ["Q"], [])
    assert F.groups(eng) == [("Ampli", ["Etapa"])]
    # otra pantalla lo cambia: manda el circuito y se vuelve a dibujar
    eng.save_circuit("Ampli", F.circuit_of("V1 a 0 5\nR1 a 0 1k", "Etapa"))
    text2, sketch2, asks, _notes = F.open_saved(eng, "Ampli", "Etapa")
    assert "Q1" not in text2 and asks == [] and same_wiring(sketch2.lines(), read(text2)[0])
    for project, name in (("", "x"), ("Ampli", " ")):
        with pytest.raises(ValueError):
            F.save(eng, project, name, text, sketch, [])
    with pytest.raises(ValueError):
        F.open_saved(eng, "Ampli", "nada")


def test_free_names_come_back_after_another_screen_changes_it(app):  # noqa: F811
    text = "V1 a 0 5\nRB1 a b 1k\nRL b 0 1k\nVm b c 0\nR3 c 0 2k\nF1 0 d Vm 2\nR4 d 0 1k"
    F.save(app.engineering, "P", "c", text, F.sketch_of(text), [])
    changed = F.circuit_of(text.replace("R4 d 0 1k", "R4 d 0 3k"), "c")
    app.engineering.save_circuit("P", changed)
    back, sketch, _asks, _notes = F.open_saved(app.engineering, "P", "c")
    refs = {x.ref.upper() for x in read(back)[0]}
    assert refs == {"V1", "RB1", "RL", "VM", "R3", "F1", "R4"} and same_wiring(sketch.lines(), read(back)[0])
    for ask in ("V(b)", "V(d)"):
        assert D.answer(back, ask).value == pytest.approx(D.answer(text.replace("R4 d 0 1k", "R4 d 0 3k"), ask).value)


def test_ideal_opamp_survives_without_its_drawing():
    text, notes = F.text_of(F.circuit_of(X.example("opamp")[0]))
    assert not notes and same_wiring(read(text)[0], read(X.example("opamp")[0])[0])


def test_bringing_spice_files(app):  # noqa: F811
    eng = app.engineering
    text, notes = F.bring(eng, "f.cir", b"Mi filtro RC\nV1 in 0 AC 1\nR1 in out\n+ 1k\nC1 out 0 1u ; salida\n.ac dec 10 1 1e6\n.end\n")
    assert text == "V1 in 0 AC 1\nR1 in out 1k\nC1 out 0 1u" and notes == []
    assert F.bring(eng, "s.txt", "V1 a 0 5\nR1 a 0 1k".encode("utf-16"))[0].startswith("V1 a 0 5")
    for bad in (b"titulo\nZZZ 1 2\n", b"nada\n", b""):
        with pytest.raises(ValueError):
            F.bring(eng, "x.cir", bad)


def test_operating_point_when_newton_does_not_start_from_zero():
    # inversor con Vin = 2,5: M1 (kp=1m, Vov=1,5) en saturación I = 0,5m·1,5² = 1,125 mA; M2 (kp doble) en óhmica:
    # 1,125 = 2·(1,5·v − v²/2) → v = 1,5 − √(2,25 − 1,125)
    text = ("VDD vdd 0 5\nV1 in 0 2.5\nM1 out in vdd vdd MP\nM2 out in 0 0 MN\n"
            ".model MP PMOS(Kp=1m Vto=-1)\n.model MN NMOS(Kp=2m Vto=1)")
    assert D.answer(text, "V(out)").value == pytest.approx(1.5 - math.sqrt(1.125), rel=1e-5)


ASC = """Version 4
SHEET 1 880 680
WIRE 192 96 96 96
WIRE 368 96 272 96
WIRE 96 128 96 96
WIRE 368 128 368 96
WIRE 96 240 96 208
WIRE 368 240 368 208
FLAG 96 240 0
FLAG 368 240 0
SYMBOL voltage 96 112 R0
SYMATTR InstName V1
SYMATTR Value 12
SYMBOL res 288 80 R90
SYMATTR InstName R1
SYMATTR Value 10k
SYMBOL res 352 112 R0
SYMATTR InstName R2
SYMATTR Value 5k
"""
FALSTAD = "$ 1 0.000005 10 50 5 43\nv 96 240 96 96 0 0 40 12 0 0 0.5\nr 96 96 256 96 0 10000\nr 256 96 256 240 0 5000\nw 96 240 256 240 0\ng 96 240 96 272 0\n"


@pytest.mark.parametrize(("name", "data"), [("d.asc", ASC), ("d.txt", FALSTAD)])
def test_bringing_drawings_from_other_programs(app, name, data):  # noqa: F811
    text, _notes = F.bring(app.engineering, name, data.encode())
    lines = read(text)[0]
    assert sorted(x.kind for x in lines) == ["R", "R", "V"] and same_wiring(F.sketch_of(text).lines(), lines)
    middle = next(n for x in lines if x.kind == "R" for n in x.nodes if sum(n in y.nodes for y in lines if y.kind == "R") == 2)
    assert D.answer(text, f"V({middle})").value == pytest.approx(4)


# -- peor caso, alterna con transistores y ficheros de KiCad ------------------------------------------------------
def test_the_worst_case_looks_at_every_corner():
    got = D.tolerances("V1 a 0 12\nR1 a b 10k\nR2 b 0 5k", "V(b)", 5)
    low, high = 12 * 4750 / (10500 + 4750), 12 * 5250 / (9500 + 5250)
    assert got["low"] == magnitud(low, "V") and got["high"] == magnitud(high, "V") and "las 4 combinaciones" in got["how"] and "Ojo" not in got["how"]


def test_a_resonance_inside_the_tolerance_is_noticed():
    text = "V1 a 0 AC 1\nR1 a b 10\nL1 b c 1m\nC1 c 0 25.330295910584u"          # f0 = 1 kHz
    got = D.tolerances(text, "I(R1)@1kHz", 10)
    assert "Ojo" in got["how"] and "L1" in got["how"] and "C1" in got["how"]


def test_with_many_parts_only_two_corners():
    text = "V1 n0 0 10\n" + "\n".join(f"R{k} n{k} n{k + 1} 1k" for k in range(8)) + "\nR9 n8 0 1k"
    assert "dos combinaciones" in D.tolerances(text, "V(n8)", 5)["how"]


def test_bringing_a_kicad_drawing(app):  # noqa: F811
    from test_circuits_ci7_ola46_kicad import _divisor
    text, _notes = F.bring(app.engineering, "div.kicad_sch", _divisor().encode())
    lines = read(text)[0]
    assert {"V", "R"} <= {x.kind for x in lines} and same_wiring(F.sketch_of(text).lines(), lines)
    volts = float(lines[[x.kind for x in lines].index("V")].tail.split()[-1])
    rs = [x for x in lines if x.kind == "R"]
    middle = next(n for n in rs[0].nodes if n in rs[1].nodes and n != "0")
    top, low = (next(x for x in rs if ("0" in x.nodes) is g) for g in (False, True))
    a, b = (D.parse_given(x.tail.split()[0], "") for x in (top, low))
    assert D.answer(text, f"V({middle})").value == pytest.approx(volts * b / (a + b))


def test_every_ac_question_offered_with_a_transistor_is_answered():
    text = X.example("bjt")[0]
    facts, lines = D.study(text), read(text)[0]
    asks = {a for x in lines for a in D.here(facts, x)} | {a for x in lines for n in x.nodes for a in D.here_net(facts, n)}
    ac = [a for a in asks if "@" in a]
    assert "V(c)@1kHz" in ac and "I(RC)@1kHz" in ac and not [(a, e) for a in ac if (e := D.answer(text, a).error)]
