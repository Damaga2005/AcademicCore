# SPDX-License-Identifier: MIT
"""Cambios de unidades, relojes, varias cartas, pétalos y edades con «será el doble». Lo esperado, a mano, con la cuenta al lado."""

from __future__ import annotations

from fractions import Fraction

import pytest

from academic_core.application import math_detect, math_solver


def _sale(texto):
    g = math_detect.detect(texto)
    assert g, texto
    r = math_solver.solve(g[0].op, g[0].entry)
    assert r.seal["id"] == "ok"
    return {f["label"]: f["text"] for f in r.rows}


@pytest.mark.parametrize(("texto", "sale"), [
    ("Pasa 72 km/h a m/s", "20"), ("20 m/s a km/h", "72"),                          # 72000/3600
    ("¿Cuántos segundos son 2 horas y 15 minutos?", "8100"),                        # 7200 + 900
    ("2 h 15 min a minutos", "135"),
    ("3,5 litros a cm³", "3500"), ("5 hectáreas a m²", "50000"), ("250 cm² a m²", "1/40"),
    ("1000 kg/m³ a g/cm³", "1"),                                                    # el agua
    ("Escala 1:50000, 3 cm en el mapa, ¿cuántos km son?", "3/2"),                   # 150000 cm
    ("Halla el ángulo entre las agujas del reloj a las 3:20", "20"),                # 120 − 100
    ("¿Qué ángulo forman las agujas del reloj a las 9:50?", "5"),                   # 300 − 295
    ("¿Qué ángulo forman las agujas del reloj a las 11:10?", "85"),                 # 335 y 60: 360 − 275
    ("Al sacar dos cartas de una baraja española, ¿cuál es la probabilidad de que las dos sean oros?", "3/52"),            # C(10,2)/C(40,2) = 45/780
    ("Al sacar dos cartas de una baraja española con devolución, ¿cuál es la probabilidad de que las dos sean oros?", "1/16"),
    ("Se sacan tres cartas de una baraja española de 40 cartas. ¿Cuál es la probabilidad de que sean tres ases?", "1/2470"),      # 4/9880
])
def test_una_cuenta(texto, sale):
    assert _sale(texto)[""] == sale


def test_ida_y_vuelta_da_lo_mismo():
    """Pasar a otra unidad y volver: no usa ninguna tabla de resultados."""
    for a, b in (("km/h", "m/s"), ("m²", "hectáreas"), ("litros", "dm³"), ("días", "minutos"), ("toneladas", "mg"), ("g/cm³", "kg/m³")):
        ida, vuelta = (Fraction(_sale(f"1 {u} a {v}")[""]) for u, v in ((a, b), (b, a)))
        assert ida * vuelta == 1, (a, b)


@pytest.mark.parametrize("texto", [
    "3 kg a litros",                                                                # no miden lo mismo
    "2 meses a días",                                                               # no todos duran igual
    "1 h 1 h a minutos",
    "3 m a la derecha",
    "Al sacar dos cartas de una baraja, ¿cuál es la probabilidad de que las dos sean oros?",                # ¿de 40 o de 48?
    "Al sacar dos cartas de una baraja española, ¿cuál es la probabilidad de que alguna sea oros?",
    "Al sacar dos cartas de una baraja española, ¿cuál es la probabilidad de que sean del mismo palo?",
    "La edad de Ana es el triple que la de Luis y dentro de 10 años será. ¿Qué edad tienen?",
])
def test_lo_que_no_casa_no_se_propone(texto):
    assert math_detect.detect(texto) == []


@pytest.mark.parametrize("texto", [
    "La edad de Ana es el triple que la de Luis y dentro de 10 años será el doble. ¿Qué edad tienen?",
    "Ana tiene el triple de años que Luis y dentro de 10 años tendrá el doble que él. ¿Qué edad tienen?",
])
def test_edades_con_sera_el_doble(texto):
    assert _sale(texto) == {"Ana": "30", "Luis": "10"}                              # 40 = 2·20


def test_un_petalo_por_los_que_hay_es_la_rosa_entera():
    """Con r = cos(3θ) hay 3 pétalos y con sen(2θ), 4: el área entera sale por otro camino (hasta dónde llega la curva en cada dirección)."""
    from academic_core.application.math_solver import solve

    def valor(texto):
        g = math_detect.detect(texto)[0]
        return float(solve(g.op, g.entry).approx.replace(",", "."))

    for f, cuantos in (("cos(3θ)", 3), ("sen(2θ)", 4), ("2*cos(5θ)", 5)):
        assert abs(cuantos * valor(f"área de un pétalo de r = {f}") - valor(f"área de r = {f}")) < 1e-6
    assert _sale("longitud de r = 3 en polares")["Longitud"] == "6·π"
    assert _sale("Un ángulo de 30°, ¿cuántos radianes son?")[""] == "1/6·π"
