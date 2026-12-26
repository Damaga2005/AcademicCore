# SPDX-License-Identifier: MIT
"""Bombillas, planchas y faros dados por su potencia, dentro de un circuito contado con palabras. Valores a mano: R = V²/P."""

import pytest

from academic_core.application import circuit_desk as D


def _answers(text):
    found = D.from_statement(text, "")
    return [D.answer(found["text"], q).text.split(" (")[0] for q in found["asks"]]


@pytest.mark.parametrize("text, values", [
    ("Una bombilla de 60 W y otra de 40 W en paralelo a 230 V. ¿Qué corriente total consumen?", ["−434,8 mA"]),            # 100/230; la fuente entrega
    ("Una bombilla de 60 W y otra de 40 W en paralelo a 230 V. ¿Qué corriente pasa por la de 40 W?", ["173,9 mA"]),         # 40/230
    ("Dos bombillas de 60 W y 230 V se conectan en serie a 230 V. ¿Qué potencia consume cada una?", ["15 W"] * 2),          # la mitad de tensión: la cuarta parte
    ("Una bombilla de 25 W y 230 V y otra de 100 W y 230 V en serie a 230 V. ¿Qué potencia consume cada una?", ["16 W", "4 W"]),
    ("Una plancha de 1 kW y una lámpara de 100 W conectadas a 230 V en paralelo. ¿Qué corriente pasa por la plancha?", ["4,348 A"]),
    ("Una bombilla de 100 W y 220 V se conecta a 110 V. ¿Qué potencia consume?", ["25 W"]),
    ("Una bombilla de 6 V y 3 W se conecta en serie con una resistencia de 12 Ω a 12 V. ¿Corriente?", ["500 mA"]),           # 12/(12 + 12)
    ("¿Qué corriente absorbe una estufa de 1500 W conectada a 230 V?", ["6,522 A"]),
])
def test_by_its_power(text, values):
    assert _answers(text) == values


@pytest.mark.parametrize("text, why", [
    ("Dos bombillas de 60 W se conectan en serie a 230 V. ¿Qué potencia consume cada una?", "para qué tensión"),
    ("Una bombilla de 60 W y otra de 40 W a 230 V. ¿Corriente?", "cómo se unen"),
    ("Una bombilla de 60 W y otra de 40 W en paralelo a 230 V. ¿Qué corriente pasa por la bombilla?", "di su potencia"),
    ("Una fuente de 10 V con 5 Ω en serie. ¿Qué resistencia de carga recibe la máxima potencia?", "Calculadoras"),
])
def test_refused(text, why):
    with pytest.raises(ValueError, match=why):
        D.from_statement(text, "")
