# SPDX-License-Identifier: MIT
"""Enunciados que preguntan por un dato: la respuesta se contrasta con la fórmula despejada a mano, no con el motor."""

from __future__ import annotations

import math

import pytest

from academic_core.application import physics_desk as P
from academic_core.application import physics_detect as D

E, H, C, GM = 1.602176634e-19, 6.62607015e-34, 299792458.0, 6.6743e-11 * 5.9722e24

ASKED = [
    ("Un péndulo tiene un periodo de 2 s. ¿Qué longitud tiene?", "longitud_pendulo_L_m", 9.80665 / math.pi**2),
    ("Una cuerda de 0,8 m y masa 4 g vibra a 440 Hz en su modo fundamental. ¿Qué tensión tiene?", "tension_N", 0.005 * (2 * 0.8 * 440) ** 2),
    ("¿Desde qué altura cae una piedra que llega al suelo en 3 s?", "y0", 9.8 * 9 / 2),
    ("Un muelle oscila con periodo 0,5 s y masa 200 g. Calcula la constante del muelle", "k", 0.2 * (4 * math.pi) ** 2),
    ("Un condensador se carga con 1 kΩ y tau de 5 ms. ¿Qué capacidad tiene?", "C", 5e-6),
    ("Una lente forma la imagen a 60 cm de un objeto a 30 cm. ¿Qué focal tiene?", "distancia_focal_f_m", 0.2),
    ("Un satélite tiene un periodo de 24 h. ¿A qué altura orbita?", "altura_km", ((GM * (86400 / 2 / math.pi) ** 2) ** (1 / 3) - 6371000.0) / 1e3),
    ("Un proyectil se lanza con un ángulo de 30° y tiene un alcance de 100 m. ¿Con qué velocidad inicial se lanza?", "v0", math.sqrt(100 * 9.8 / math.sin(math.pi / 3))),
    ("Un protón gira en un campo magnético de 0,5 T con radio de 10 cm. ¿Qué velocidad lleva?", "v", E * 0.5 * 0.1 / 1.67262192369e-27),
    ("Se lanza verticalmente una pelota que alcanza una altura máxima de 20 m. ¿Qué velocidad inicial tenía?", "v0", math.sqrt(2 * 9.8 * 20)),
    ("Luz de 400 nm sobre un metal; los electrones salen con energía cinética máxima de 0,8 eV. ¿Cuál es el trabajo de extracción?", "trabajo_extraccion_ev", H * C / 400e-9 / E - 0.8),
    ("Una red de difracción desvía el primer orden de luz de 589 nm a 20°. ¿Cuántas líneas por mm tiene?", "densidad_lineas_por_mm", math.sin(math.radians(20)) / 589e-6),
    ("Una rendija simple ilumina con 633 nm una pantalla a 2 m; el máximo central mide 25 mm. ¿Qué anchura tiene la rendija?", "ancho_rendija_a_m", 633e-9 / math.sin(math.atan(0.0125 / 2))),
    ("Una pared de 20 m² y 30 cm pierde 200 W con una diferencia de 20 °C. ¿Qué conductividad tiene?", "conductividad", 200 * 0.3 / (20 * 20)),
]


@pytest.mark.parametrize("text, path, value", ASKED)
def test_the_unknown_is_found(text, path, value):
    r = D.detect(text)[0]
    assert r.back and r.back.path == path and not r.spare and path not in r.missing
    assert r.back.found == (pytest.approx(value, rel=1e-3),) and r.entry[path] == r.back.found[0]          # 1e-3: el valor de las constantes
    assert P.solve(r.op, r.entry, r.case).seal["id"] == "ok"


@pytest.mark.parametrize("text", [
    *D.EXAMPLES[:6], "Dos resistencias en paralelo de 4 Ω y 6 Ω a 12 V. ¿Qué corriente pasa?", "Un gas ocupa 10 L a 300 K con presión 2 atm. ¿Cuántos moles hay?",
    "Un péndulo de 1 m de longitud. ¿Qué periodo tiene?", "Un satélite orbita a 600 km de altura. ¿Qué velocidad lleva?", "Un muelle de 200 N/m con masa 500 g oscila. ¿Qué frecuencia tiene?"])
def test_a_question_about_a_result_is_not_turned_round(text):
    assert D.detect(text)[0].back is None


def test_what_the_answer_leans_on_is_said():
    r = D.detect("Un proyectil se lanza con un ángulo de 30° y tiene un alcance de 100 m. ¿Con qué velocidad inicial se lanza?")[0]
    assert "y0" in r.back.leans and r.entry["y0"] == 0 and "t" not in r.back.leans
    assert D.detect("Un péndulo tiene un periodo de 2 s. ¿Qué longitud tiene?")[0].back.leans == ()


def test_nothing_is_proposed_when_it_is_not_a_datum_or_no_value_can_do_it():
    assert D.detect("Una lente forma la imagen a 60 cm de un objeto a 30 cm. ¿Qué color tiene?")[0].back is None
    # con luz de 3,1 eV no salen electrones de 9 eV: no hay trabajo de extracción que valga
    for r in D.detect("Luz de 400 nm sobre un metal; los electrones salen con energía cinética máxima de 9 eV. ¿Cuál es el trabajo de extracción?"):
        assert r.back is None


def test_a_difference_in_celsius_is_a_difference():
    r = D.detect("Una pared de 20 m² y 30 cm con conductividad 0,15 W/(m·K) y una diferencia de 20 °C. ¿Qué calor pasa?")[0]
    assert r.entry["delta_T"] == pytest.approx(20)


def test_the_tensioned_string():
    s = P.solve("calculadora_ones_estacionaries_tubs", {"sistema": "corda_tensada", "longitud_L_m": 0.65, "tension_N": 70.0, "masa_cuerda_kg": 0.0025, "armonico_n": 3}, "corda_tensada")
    f1 = math.sqrt(70.0 / 0.0025 / 0.65) / 2                 # f₁ = ½·√(T/(m·L))
    got = {r.key: r.value for r in s.rows}
    assert got["frecuencia_fundamental_hz"] == pytest.approx(f1) and got["frecuencia_armonico_hz"] == pytest.approx(3 * f1)
    with pytest.raises(P.ValidationError):
        P.solve("calculadora_ones_estacionaries_tubs", {"sistema": "corda_tensada", "longitud_L_m": 0.65, "tension_N": 0.0, "masa_cuerda_kg": 0.0025, "armonico_n": 3}, "corda_tensada")
