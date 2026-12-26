# SPDX-License-Identifier: MIT
"""Más situaciones de Física contadas con palabras: las que juntan fórmulas de varios bloques, los núcleos y los campos que cambian.

La cuenta a mano de cada caso está escrita aquí, con números, sin llamar al motor. Los enunciados son propios, no problemas con solución
oficial: esos están en ``test_physics_validacion_oficial_evau_madrid.py``.
"""

from __future__ import annotations

import math

import pytest

from academic_core.application import physics_desk as P
from academic_core.application import physics_detect as D
from academic_core.application import physics_phrases as Q

_HC, _H, _E, _K, _MU0, _NA, _U, _G = 1.98644586e-25, 6.62607015e-34, 1.602176634e-19, 8.9875517923e9, 4e-7 * math.pi, 6.02214076e23, 931.49410242, 6.6743e-11
_DECAYED = 5e-3 / 210 * 1000 * _NA / 1000 * (1 - 2 ** (-30 / 138))
_SUN = 1.989e30

#: enunciado, tema, dato que se pide y la cuenta a mano
CASES = [
    ("Un campo magnético B = 0,5t (B en teslas y t en segundos) atraviesa perpendicularmente una bobina de 200 espiras y 4 cm de radio. Calcula la fem inducida en t = 2 s.", "campo_que_crece", "fem_V", -200 * 0.5 * math.pi * 0.04**2),
    ("El campo que atraviesa una espira cuadrada de 10 cm de lado varía como B(t) = 2t³ T. Si su resistencia es de 5 Ω, ¿qué intensidad inducida hay en t = 0,5 s?", "campo_que_crece", "corriente_A", 6 * 0.25 * 0.01 / 5),
    ("El campo que atraviesa una espira de 0,1 m² es B = 4t² mT. ¿Qué flujo la atraviesa en t = 3 s?", "campo_que_crece", "flujo_Wb", 0.004 * 9 * 0.1),
    ("Los niveles de energía de un átomo son E1 = -13,6 eV y E2 = -3,4 eV. ¿Qué longitud de onda tiene el fotón emitido en la transición 2 → 1?", "salto_entre_niveles", "longitud_onda_m", _HC / (10.2 * _E)),
    ("En un átomo, E₁ = −10,4 eV, E₂ = −5,5 eV y E₃ = −3,7 eV. Calcula la frecuencia del fotón emitido al pasar del nivel 3 al 2.", "salto_entre_niveles", "frecuencia_Hz", 1.8 * _E / _H),
    ("Un foco puntual está a 2 m de profundidad en un estanque de agua (n = 1,33). ¿Qué radio debe tener un disco opaco que flota para que no se vea la luz desde fuera?", "luz_que_no_sale", "radio_del_circulo_m", 2 / math.sqrt(1.33**2 - 1)),
    ("Una muestra radiactiva de 5 mg de polonio-210 (M = 210 g/mol) tiene una semivida de 138 días. Cada desintegración libera una energía de 5,4 MeV. ¿Qué energía se libera en 30 días?", "energia_de_una_muestra", "energia_J", _DECAYED * 5.4e6 * _E),
    ("Una fuente sonora de 0,5 W se oye a 80 dB en un punto. ¿Cuánto hay que alejarse para dejar de oírla?", "alejarse_del_sonido", "lo_que_hay_que_alejarse_m", math.sqrt(0.5 / (4 * math.pi)) * (1e6 - 1e2)),
    ("Una espira de 3 cm de radio está en el interior de un solenoide de 40 cm, 800 espiras y 6 cm de radio, por el que circula una corriente de 2 A. Halla la fuerza electromotriz inducida en la espira si la corriente se anula en 10 ms.", "espira_dentro_de_solenoide", "fem_V", _MU0 * 800 * 2 / 0.4 * math.pi * 0.03**2 / 0.01),
    ("Un submarino emite un sonido de 1500 m/s. Un barco situado sobre su vertical lo recibe a los 0,2 s con un nivel de 60 dB. ¿Qué nivel de intensidad recibe un segundo barco situado a 400 m del primero?", "sonido_en_vertical_y_oblicuo", "nivel_en_el_segundo_dB", 60 + 20 * math.log10(300 / 500)),
    ("Un cometa pasa a 8,8·10¹⁰ m del Sol en su perihelio y a 5,2·10¹² m en el afelio. Calcula la velocidad en el perihelio.", "orbita_eliptica", "velocidad_mas_cerca_m_s", math.sqrt(2 * _G * _SUN * (1 / 8.8e10 - 1 / (8.8e10 + 5.2e12)))),
    ("Una roca contiene un 0,4 % de átomos de ⁴⁰K respecto a los átomos de calcio cuando se forma. El periodo de semidesintegración es de 1250 millones de años. Ahora se mide una relación del 0,1 %. ¿Cuál es la edad de la roca?", "impurezas_radiactivas", "edad_s", 2 * 1250e6 * 31557600),
    ("La fuerza entre dos cargas iguales separadas 30 cm es 0,1 N. ¿Cuánto vale cada carga?", "cargas_iguales", "carga_de_cada_una_C", 0.3 * math.sqrt(0.1 / _K)),
    ("¿Cuántos altavoces de 80 dB hacen falta para tener 90 dB?", "altavoces_a_la_vez", "cuantas", 10),
    ("Una espira cuadrada de 10 cm de lado está en un campo de 0,5 T que forma 60° con su normal. ¿Qué flujo la atraviesa?", "flujo_magnetico", "flujo_Wb", 0.0025),
    ("Un satélite tarda 90 minutos en dar una vuelta. ¿Cuántas vueltas da al día?", "vueltas", "numero_de_vueltas", 16),
    ("Un coche toma una curva de 50 m de radio con coeficiente de rozamiento 0,6. ¿Cuál es la velocidad máxima?", "curva_sin_derrapar", "velocidad_maxima_m_s", math.sqrt(0.6 * 9.8 * 50)),
    ("Un cuerpo pesa 50 N en el aire y 30 N en el agua. ¿Cuál es su densidad?", "densidad_por_el_empuje", "densidad_kg_m3", 2500),
    ("¿Cuántos electrones pasan por un cable en 10 s si la corriente es de 2 A?", "carga_que_pasa", "electrones", 20 / _E),
    ("¿A qué altura sobre la Tierra la gravedad es la cuarta parte que en la superficie?", "gravedad_con_la_altura", "altura_m", 6.371e6),
    ("Un protón y un electrón están separados 5,3·10⁻¹¹ m. ¿Con qué fuerza se atraen?", "coulomb", "fuerza_N", -_K * _E**2 / 5.3e-11**2),
    ("Se mezclan 200 g de agua a 80 °C con agua a 20 °C y la mezcla queda a 40 °C. ¿Qué masa de agua fría había?", "mezcla", "masa_2_kg", 0.4),
    ("B(t) = 0,3 e^(−0,5t) T atraviesa una bobina de 50 espiras y 0,02 m². ¿Qué flujo hay en t = 1 s?", "campo_que_se_apaga", "flujo_total_Wb", 50 * 0.02 * 0.3 * math.exp(-0.5)),
]


def _value(r, key: str) -> float:
    return next(x.value for x in P.solve(r.op, r.entry, r.case).rows if x.key.replace(f"_en_{r.case}", "").replace("_en_curva_sin_derrapar", "") == key)


@pytest.mark.parametrize(("text", "topic", "key", "by_hand"), CASES, ids=[f"{c[1]}{i}" for i, c in enumerate(CASES)])
def test_se_lee_y_sale_lo_de_la_cuenta_a_mano(text, topic, key, by_hand):
    r = Q.by_topic(text)
    assert r is not None and r.case == topic
    assert _value(r, key) == pytest.approx(by_hand, rel=2e-4)


@pytest.mark.parametrize(("text", "z", "a", "mass", "electrons"), [
    ("La masa del núcleo de He-4 es 4,0015 u. Calcula la energía de enlace por nucleón.", 2, 4, 4.0015, 0),
    ("La masa atómica del ⁵⁶₂₆Fe es 55,9349 u. ¿Cuál es la energía de enlace por nucleón?", 26, 56, 55.9349, 26),
])
def test_la_energia_de_enlace_por_nucleon(text, z, a, mass, electrons):
    """Con la masa del átomo hay que quitar los electrones: sin quitarlos, en el hierro saldrían 0,24 MeV menos por nucleón."""
    r = Q.by_topic(text)
    defect = z * 1.007276467 + (a - z) * 1.008664916 - (mass - electrons * 5.48579909e-4)
    values = [x.value for x in P.solve(r.op, r.entry, r.case).rows if x.unit in ("MeV", "MeV/nucleón") or "nucleon" in x.key]
    assert any(v == pytest.approx(defect * _U / a, rel=1e-3) for v in values if v)


@pytest.mark.parametrize("text", [
    "Una fuente sonora tiene una potencia de 8 µW y se oye a 20 dB. ¿Qué distancia debemos alejarnos si queremos dejar de oír las fuentes?",       # cuántas fuentes son no se dice
    "Un campo B = 3t² + 2 (B en teslas y t en segundos) atraviesa una espira de 6 cm de radio. ¿Qué fem se induce en t = 2 s?",                      # no es una sola potencia
    "Un campo B = 3t² (B en militeslas y t en segundos) atraviesa una espira de 6 cm de radio. ¿Qué fem se induce en t = 2 s?",                      # el 3 no son teslas
    "Los niveles de energía de un átomo son E1 = -13,6 eV y E2 = -3,4 eV. ¿Qué longitud de onda tiene el fotón de la transición 3 → 1?",             # el tercer nivel no se da
    "El segundo y el tercer nivel están a 2 eV y 3 eV. ¿Qué longitud de onda tiene el fotón de la transición 3 → 2?",                               # no se dice desde dónde se miden
    "Un foco está a 2 m de profundidad en un líquido. ¿Qué radio debe tener un disco opaco para que no se vea la luz?",                              # falta el índice
])
def test_si_falta_algo_o_es_otra_cosa_no_se_contesta(text):
    assert Q.by_topic(text) is None


def test_lo_que_se_apaga_no_se_lee_como_si_fuera_fijo():
    r = Q.by_topic("Un campo B(t) = 0,3 e^(−0,5t) T atraviesa una bobina de 50 espiras y 0,02 m². ¿Qué flujo hay en t = 1 s?")
    assert r is None or r.case == "campo_que_se_apaga"


def test_se_ve_el_signo_con_que_se_ha_puesto_un_dato():
    r = Q.by_topic("Una persona de 70 kg está en un ascensor que baja acelerando a 1,5 m/s². ¿Qué marca la báscula?")
    assert any(t.text == "−1,5 m/s²" and t.value == -1.5 for t in r.taken)


@pytest.mark.parametrize(("text", "value", "unit"), [("en 5 milisegundos", 5, "ms"), ("2 microsegundos", 2, "µs"), ("30 milivoltios", 30, "mV"), ("100 megahercios", 100, "MHz")])
def test_unidades_escritas_con_letras(text, value, unit):
    [a] = D.amounts(text)
    assert (a.value, a.unit) == (value, unit)


def test_un_nombre_o_una_formula_no_son_datos():
    t = Q._listed("El exoplaneta 51 Pegasus b cumple E = −G m₁ m₂/(2a) y tiene 3 millones de años")
    assert [a.value for a in D.amounts(t)] == [pytest.approx(3e6)]
