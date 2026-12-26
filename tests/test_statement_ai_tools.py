# SPDX-License-Identifier: MIT
"""La lectura con IA de las calculadoras de electrónica, con un modelo falso: qué se le deja elegir y qué se hace con lo que elige.
Los resultados están hechos a mano; lo medido con modelos reales, en docs/ux/LECTURA_CON_IA.md."""

from __future__ import annotations

import pytest
from test_statement_ai import Fake

from academic_core.application import circuit_tools as T
from academic_core.application import physics_detect as D
from academic_core.application import statement_ai_tools as X

ZENER = "Un zéner de 6,2 V cuelga de 15 V con 220 Ω y tiene detrás 1 kΩ. ¿Cuánto se lleva el zéner?"


def _boxes(tool, **names):
    by = {f["name"]: X._label(f) for f in T.form(T.home(tool), tool)}
    return {k: by.get(v, v) for k, v in names.items()}


def _zener(**more):
    return Fake({"calculadora": "zener"}, _boxes("zener", dato_1="vz", dato_2="vi", dato_3="rs", dato_4="rl") | {"se_pide": "I_Z (zéner)"} | more)


def test_the_calculator_does_the_sum():
    r = X.read(_zener(), ZENER)
    assert r.tool == "zener" and r.name == "I_Z" and r.value == "33,8 mA"        # (15 − 6,2)/220 − 6,2/1000
    assert r.texts["vz"] == "6.2" and r.texts["rl"] == "1000" and r.taken[0][1] == "6,2 V"


def test_it_has_to_read_the_same_twice():
    assert X.agreed(Fake(*_zener().answers, *_zener().answers), ZENER).value == "33,8 mA"
    assert X.agreed(Fake(*_zener().answers, *_zener(se_pide="P_Z (zéner)").answers), ZENER) is None
    assert X.agreed(Fake(*_zener().answers, {}), ZENER) is None


def test_only_calculators_with_room_for_everything():
    def names(text):
        return X.menu(text, D.amounts(text))
    assert "zener" in names(ZENER)
    assert "zener-tres-estados" in names("Un zéner de 6,2 V. ¿Qué corriente lleva?")                        # aunque le falten datos, para que no elija otra
    assert X.read(Fake({"calculadora": "zener-tres-estados"}, _boxes("zener-tres-estados", dato_1="vz") | {"se_pide": "V_O (salida)"}), "Un zéner de 6,2 V. ¿Qué corriente lleva?") is None
    assert "zener" not in names(ZENER.replace("1 kΩ", "1 kΩ y 3 kg"))                          # 3 kg no tienen casilla
    assert "pn" in names("Una unión tiene 10^17 cm⁻³ aceptores y 10^15 cm⁻³ donadores. ¿Qué barrera de potencial hay?")


def test_units_go_to_those_of_the_box():
    fields = {f["name"]: f for f in T.form(T.home("zener"), "zener")}
    a = D.amounts("4,7 kΩ y 20 mA y 5 %")
    assert X._text(a[0], fields["rs"]) == "4700" and X._text(a[1], fields["izmin"]) == "0.02" and X._text(a[0], fields["vz"]) is None and X._text(a[2], fields["vz"]) is None


@pytest.mark.parametrize("bad", [{"dato_1": "no es de esta calculadora"}, {"dato_1": None}, {"se_pide": "otra cosa"}, {"dato_3": "V_Z (tensión zéner)"}, {"se_pide": "inventado"}])
def test_what_does_not_fit_is_not_an_answer(bad):
    assert X.read(_zener(**bad), ZENER) is None
    assert X.read(_zener(dato_2=_boxes("zener", x="vz")["x"]), ZENER) is None                # dos datos en la misma casilla


@pytest.mark.parametrize("answer", [{}, {"calculadora": "ninguna"}, {"calculadora": "inventada"}])
def test_a_calculator_out_of_the_list_is_not_an_answer(answer):
    assert X.read(Fake(answer), ZENER) is None


def test_the_options_are_chosen_too():
    """El 555 lleva su tipo en una lista; el número del integrado no es un dato."""
    text = "Un NE555 oscila solo con 2,2 kΩ, 4,7 kΩ y 10 nF. ¿A qué ritmo?"
    gives = next(name for key, name in X._gives("oscilador") if key == "f") if any(k == "f" for k, _n in X._gives("oscilador")) else X._gives("oscilador")[0][1]
    fake = Fake({"calculadora": "oscilador"}, _boxes("oscilador", dato_1="r1", dato_2="r2", dato_3="c") | {"elige_tipo": "555 astable", "se_pide": gives})
    r = X.read(fake, text)
    assert r.texts["tipo"] == "555-astable" and "555 astable" in fake.asked[1][1]["properties"]["elige_tipo"]["enum"]
    assert float(r.value.split()[0].replace(",", ".")) == pytest.approx(1.44 / ((2200 + 2 * 4700) * 1e-8) / 1000, rel=1e-3)      # en kHz, con el 1,44 de las hojas de datos
