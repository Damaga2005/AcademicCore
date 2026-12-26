# SPDX-License-Identifier: MIT
"""Circuitos contados con palabras, sin conexiones. Los valores, a mano; los generados, con una cuenta aparte de serie y paralelo."""

import random

import pytest

from academic_core.application import circuit_desk as D


def told(text: str) -> tuple[dict, list[float]]:
    found = D.from_statement(text, "")
    answers = [D.answer(found["text"], a) for a in found["asks"]]
    assert not [a.error for a in answers if a.error], [a.error for a in answers]
    return found, [a.value for a in answers]


@pytest.mark.parametrize(("text", "values"), [
    ("Una pila de 9 V alimenta dos resistencias de 100 Ω y 200 Ω en serie. Calcula la intensidad.", [0.03]),
    ("Dos resistencias de 6 Ω y 3 Ω en paralelo se conectan a una batería de 12 V. ¿Qué corriente sale de la batería?", [6]),
    ("Un divisor de tensión tiene R1 = 1 kΩ y R2 = 2 kΩ y se alimenta con 12 V. ¿Qué tensión hay en R2?", [8]),
    ("Una resistencia de 4 Ω está en serie con el paralelo de 6 Ω y 12 Ω, todo conectado a 24 V. Halla la corriente total.", [3]),
    ("Un LED con caída de 2 V se conecta a 5 V con una resistencia de 330 Ω. ¿Qué corriente circula?", [3 / 330]),
    ("Una fuente de 10 V con resistencia interna de 1 Ω alimenta una carga de 4 Ω. ¿Qué tensión hay en la carga?", [8]),
    ("Un amplificador inversor con R1 = 1 kΩ y R2 = 10 kΩ recibe 0,5 V. ¿Qué tensión hay a la salida?", [5]),
    ("Un amplificador no inversor tiene R1 = 1 kΩ a masa y Rf = 9 kΩ de realimentación. La entrada es de 200 mV. Halla la salida.", [2]),
    ("R1 = 10 Ω, R2 = 20 Ω y R3 = 30 Ω. R1 está en serie con el paralelo de R2 y R3, y todo se alimenta con 22 V. Calcula la corriente por R2 y la potencia en R3.", [0.6, 4.8]),
    ("Se conectan en paralelo una resistencia de 20 Ω y otra de 30 Ω, y en serie con ellas una de 8 Ω. La fuente es de 40 V. ¿Qué corriente total circula?", [2]),
    ("Una resistencia de 8 Ω en serie con dos resistencias de 20 Ω en paralelo, a una pila de 9 V. Halla la intensidad por cada resistencia", [0.5, 0.25, 0.25]),
    ("Tres resistencias de 10, 20 y 30 Ω en serie se conectan a 12 V. Calcula la caída de tensión en cada una", [2, 4, 6]),
    ("Cuatro resistencias de 100 ohmios en serie conectadas a una pila de 9 voltios. ¿Qué tensión hay en cada resistencia?", [2.25] * 4),
    ("Tres resistencias de 10 Ω, 20 Ω y 30 Ω en serie se conectan a 12 V. ¿Qué corriente pasa y qué potencia consume la de 20 Ω?", [0.2, 0.8]),
    ("R1 = 5 Ω en paralelo con R2 = 20 Ω, y este conjunto en serie con R3 = 6 Ω. Se aplica una tensión de 30 V. Halla la tensión en R3.", [18]),
    ("Una batería de 12 V con resistencia interna de 0,5 Ω alimenta dos resistencias de 5 Ω y 6 Ω en serie. Calcula la intensidad y la tensión en bornes.", [12 / 11.5, 12 * 11 / 11.5]),
    ("¿Qué corriente pasa por una resistencia de 220 Ω conectada a 5 V?", [5 / 220]),
    ("Una resistencia de 2 Ω en serie con una de 6 Ω y otra de 3 Ω en paralelo, a 12 V. ¿Intensidad total?", [3]),
    ("Una bobina de 10 mH y una resistencia de 50 Ω en serie se conectan a 230 V y 50 Hz. ¿Qué intensidad circula?", [230 / abs(50 + 3.141592653589793j)]),
    ("Un condensador de 100 nF y una resistencia de 10 kΩ en serie se conectan a 10 V. ¿Qué tensión tiene el condensador a los 2 ms?", [10 * (1 - 2.718281828459045 ** -2)]),
    ("Un condensador de 470 µF cargado a 10 V se descarga a través de una resistencia de 1 kΩ. ¿Qué tensión tiene a los 0,47 s?", [10 / 2.718281828459045]),
    ("Una resistencia de 100 Ω en serie con una bobina de 1 H se conecta a 24 V. ¿Qué intensidad hay a los 10 ms?", [0.24 * (1 - 1 / 2.718281828459045)]),
    ("Dos resistencias de 100 Ω y 220 Ω en serie. Por ellas circula una corriente de 20 mA. ¿Qué tensión tiene la fuente?", [6.4]),
    ("Calcula la intensidad que circula por una resistencia de 50 Ω si entre sus extremos hay 10 V", [0.2]),
    ("Dos resistencias, R1 = 4 Ω y R2 = 12 Ω, están conectadas en paralelo a una batería de 24 V. Calcula: a) la resistencia equivalente; "
     "b) la intensidad en cada resistencia; c) la potencia de R1.", [3, 6, 2, 144]),
    ("Una fuente de corriente de 2 mA alimenta dos resistencias de 1 kΩ y 3 kΩ en paralelo. ¿Qué tensión tienen?", [1.5]),
])
def test_solved(text, values):
    assert [abs(v) for v in told(text)[1]] == pytest.approx(values, rel=1e-3)


@pytest.mark.parametrize(("text", "said"), [
    ("Halla la resistencia equivalente de tres resistencias de 6 Ω, 12 Ω y 4 Ω en paralelo", "Rth = 2 Ω"),
    ("Calcula la resistencia equivalente de 10 Ω en serie con el paralelo de 20 Ω y 20 Ω", "Rth = 20 Ω"),
    ("Un condensador de 10 µF se carga a través de una resistencia de 1 kΩ con una fuente de 5 V. ¿Cuánto vale la constante de tiempo?", "t/10 ms"),
    ("Un filtro RC paso alto con C = 100 nF y R = 1 kΩ. ¿Frecuencia de corte?", "inferior = 1,592 kHz"),
    ("En un circuito RC con R = 1 kΩ y C = 1 µF, ¿cuál es la frecuencia de corte?", "159,2 Hz"),
])
def test_said(text, said):
    found = D.from_statement(text, "")
    assert said in D.answer(found["text"], found["asks"][0]).text


@pytest.mark.parametrize(("text", "why"), [
    ("Una resistencia de 10 Ω y otra de 20 Ω se conectan a 12 V. ¿Qué corriente circula?", "cómo se unen"),
    ("En el circuito de la figura, V1 = 12 V, R1 = 2 kΩ, R2 = 4 kΩ. Calcula la corriente por R1.", "cómo se unen"),
    ("Una pila de 9 V y otra de 6 V en serie con una resistencia de 100 Ω. ¿Qué corriente circula?", "6 V"),
    ("Dos pilas de 1,5 V en paralelo alimentan una resistencia de 10 Ω. ¿Corriente?", "más de una fuente"),
    ("Una resistencia de 2 Ω en serie con una de 6 Ω y en paralelo con otra de 3 Ω, a 12 V. ¿Intensidad total?", "dos maneras"),
    ("Tres resistencias de 10 Ω y 20 Ω en serie conectadas a 12 V. ¿Corriente?", "solo veo el valor de 2"),
    ("Dos resistencias de 10 Ω en serie conectadas a 12 V y una tolerancia del 5 %. ¿Corriente?", "el 5"),
    ("Una resistencia de 10 Ω consume 40 W. ¿Qué corriente pasa?", "40 W"),
    ("Un LED con caída de 3 V se conecta a 2 V con una resistencia de 330 Ω. ¿Qué corriente circula?", "no conduce"),
    ("Dos condensadores de 2 µF y 3 µF en serie con una pila de 10 V. ¿Qué tensión hay en cada condensador?", "carga anterior"),
    ("Dos resistencias R1 = 10 Ω y R2 = 20 Ω en serie. La tensión en R2 es de 5 V. ¿Qué corriente circula?", "son de una pieza"),
    ("Dos resistencias de 100 Ω y 220 Ω en paralelo. Por ellas circula una corriente de 20 mA. ¿Qué tensión tiene la fuente?", "corriente total o la de una rama"),
    ("Una resistencia de 50 Ω y una bobina de 0,1 H en serie, conectadas a una tensión alterna de valor máximo 325 V y 50 Hz. ¿Intensidad?", "valores de pico"),
    ("Una pila de 12 V, una resistencia de 6 Ω y un interruptor en serie. Se cierra el interruptor. ¿Corriente?", "interruptor"),
    ("Un condensador de 470 µF se descarga a través de una resistencia de 1 kΩ. ¿Qué tensión tiene a los 0,5 s?", "para una descarga"),
    ("Dos resistencias de 4 Ω y 6 Ω en serie. ¿Qué corriente circula?", "no veo la fuente"),
])
def test_what_is_not_clear_is_not_read(text, why):
    with pytest.raises(ValueError, match=why):
        D.from_statement(text, "")


def test_a_first_instant_is_not_answered_with_the_final_value():
    """Al conectar pasan 9 mA; en continua, 0 A. Se dice que no se sabe pedir y se enseña la carga."""
    found = D.from_statement("Una pila de 9 V está conectada a una resistencia de 1 kΩ en serie con un condensador de 100 µF. ¿Qué corriente circula al conectar?", "")
    assert found["asks"] == ["x(C1)"] and any("no lo sé pedir" in x for x in found["read"])


def _tree(rnd, values):
    """Un árbol de serie y paralelo con esas resistencias, cómo se diría y cuánto vale (cuenta propia)."""
    kind = rnd.choice(("serie", "paralelo"))
    other = {"serie": "paralelo", "paralelo": "serie"}[kind]

    def join(k, xs):
        return sum(xs) if k == "serie" else 1 / sum(1 / x for x in xs)
    if len(values) < 3 or rnd.random() < 0.3:
        listed = ", ".join(f"{v} Ω" for v in values[:-1]) + f" y {values[-1]} Ω"
        return rnd.choice((f"las resistencias de {listed} en {kind}", f"en {kind} las resistencias de {listed}", f"el {kind} de {listed}" if kind == "paralelo" else f"la {kind} de {listed}")), \
            join(kind, values)
    head, tail = values[0], values[1:]
    inside = " y ".join([", ".join(f"{v} Ω" for v in tail[:-1]), f"{tail[-1]} Ω"])
    total = join(kind, [head, join(other, tail)])
    article = "la serie" if other == "serie" else "el paralelo"
    return rnd.choice((f"una resistencia de {head} Ω en {kind} con {article} de {inside}", f"{article} de {inside}, en {kind} con una resistencia de {head} Ω",
                       f"en {other} las resistencias de {inside}, y este conjunto en {kind} con una de {head} Ω")), total


@pytest.mark.parametrize("seed", range(60))
def test_random_networks(seed):
    rnd = random.Random(seed)
    values = rnd.sample([2, 3, 4, 5, 6, 8, 10, 12, 15, 20, 24, 30, 47], rnd.randint(2, 5))
    volts, (said, total) = rnd.choice([5, 9, 12, 24]), _tree(rnd, values)
    text = rnd.choice((f"Tenemos {said}. Se conecta a una pila de {volts} V. ¿Qué potencia total entrega?", f"Una fuente de {volts} V alimenta {said}. Calcula la potencia total."))
    found, got = told(text)
    assert abs(got[0]) == pytest.approx(volts ** 2 / total, rel=2e-3), (text, found["read"])


@pytest.mark.parametrize("text, values", [
    ("Dos ramas en paralelo conectadas a 24 V: la primera tiene 4 Ω y 8 Ω en serie y la segunda 12 Ω. ¿Qué corriente da la fuente?", {"I(V1)": -4}),
    ("Un circuito tiene dos ramas en paralelo alimentadas a 30 V. En la primera hay una resistencia de 10 Ω y otra de 5 Ω; en la segunda, una de 15 Ω. Calcula la corriente por cada resistencia.",
     {"I(R1)": 2, "I(R2)": 2, "I(R3)": 2}),
    ("Una resistencia de 2 Ω está en serie con dos ramas en paralelo: una rama con 3 Ω y 5 Ω, y otra rama con 8 Ω. La fuente es de 12 V. ¿Qué corriente total circula?", {"I(R1)": 2}),
    ("Se conectan a 20 V dos ramas en paralelo, una con 10 Ω y otra con 20 Ω y 30 Ω en serie. Halla la potencia de la de 30 Ω.", {"P(R3)": 4.8}),
    ("Una fuente de 24 V alimenta dos ramas en paralelo. La rama 1 tiene una resistencia de 4 Ω en serie con otra de 8 Ω. La rama 2 tiene una resistencia de 6 Ω. Calcula la intensidad de cada rama.",
     {"I(R1)": 2, "I(R3)": 4}),
    ("Tres pilas de 1,5 V en serie se conectan a dos resistencias de 10 Ω y 5 Ω en paralelo. ¿Qué corriente pasa por cada una?", {"I(R1)": 0.45, "I(R2)": 0.9}),
    ("Dos resistencias en paralelo de 8 Ω y 24 Ω. La corriente total es de 4 A. ¿Qué tensión hay en ellas?", {"V(a)": 24}),
    ("Se dispone de una pila de 9 V y de tres resistencias iguales de 3 kΩ, dos de ellas en paralelo y la tercera en serie con ellas. Calcula la intensidad total.", {"I(R3)": 0.002}),
    ("Una fuente de 10 V y dos resistencias en serie, R1 = 2 kΩ y R2 = 3 kΩ. En paralelo con R2 se conecta una carga RL = 6 kΩ. ¿Qué tensión hay en la carga?", {"V(b)": 5}),
])
def test_branches_cells_and_total_current(text, values):
    """A mano."""
    found = D.from_statement(text, "")
    assert {a: D.answer(found["text"], a).value for a in found["asks"]} == pytest.approx(values)


@pytest.mark.parametrize("text", [
    "Tres ramas en paralelo a 12 V: la primera tiene 4 Ω y la segunda 6 Ω. ¿Corriente total?",
    "Dos ramas en paralelo a 12 V con 4 Ω y 6 Ω y 8 Ω. ¿Corriente total?",
])
def test_a_branch_without_its_parts_is_refused(text):
    with pytest.raises(ValueError, match="rama"):
        D.from_statement(text, "")


@pytest.mark.parametrize("text", [
    "En un circuito RL serie con R = 30 Ω y XL = 40 Ω a 100 V, ¿qué intensidad circula?",                   # antes 1,43 A: sumaba la reactancia como una resistencia
    "Una resistencia de 50 Ω y una impedancia de 40 Ω en serie a 100 V. ¿Corriente?",
    "Tres resistencias de 10 Ω, 20 Ω y 30 Ω, dos de ellas en paralelo y la tercera en serie, a 20 V. ¿Corriente total?",
    "Tres resistencias de 10 Ω conectadas a 20 V, dos de ellas en paralelo. ¿Corriente total?",
    "Dos resistencias de 10 Ω y 20 Ω en serie se conectan en paralelo a una pila de 9 V. ¿Corriente?",
])
def test_no_number_when_it_is_another_circuit(text):
    with pytest.raises(ValueError):
        D.from_statement(text, "")
