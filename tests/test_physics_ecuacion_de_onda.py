# SPDX-License-Identifier: MIT
"""La ecuación completa de una onda: la fase sale de un punto y un instante, y se comprueba aparte de como se calcula."""

from __future__ import annotations

import itertools
import math

import pytest

from academic_core.application import physics_desk as P
from academic_core.application import physics_detect as D
from academic_core.application.physics_phrases_places import charges, wave
from academic_core.domain.circuits.physics.calculadoras import calcular
from academic_core.domain.circuits.physics.variantes import casos, datos

OP = "ecuacion_de_onda"
BASE = {"sentido": "+x", "amplitud_m": 0.02, "frecuencia_hz": 50.0, "longitud_onda_m": 0.5, "x0_m": 0.0, "t0_s": 0.0, "elongacion_0_m": 0.01, "se_mueve": "sube"}


def _calcula(**cambios):
    r = calcular({"operacion": OP, "entrada": {k: v for k, v in (BASE | cambios).items() if v is not None}})
    assert r.sello.verdict == "verificado"
    return r.valores


@pytest.mark.parametrize("sentido, va, y0, x0, t0", itertools.product(("+x", "-x"), ("sube", "baja"), (-0.019, 0.0, 0.004, 0.02), (0.0, 0.13, -2.7), (0.0, 0.0031)))
def test_la_onda_cumple_lo_que_se_dijo_de_ella(sentido, va, y0, x0, t0):
    v = _calcula(sentido=sentido, se_mueve=va, elongacion_0_m=y0, x0_m=x0, t0_s=t0)
    lado = -1 if sentido == "+x" else 1

    def y(x, t):
        return 0.02 * math.sin(2 * math.pi * 50 * t + lado * 2 * math.pi / 0.5 * x + v["fase_inicial_rad"])

    h = 1e-7
    assert y(x0, t0) == pytest.approx(y0, abs=1e-12)
    if abs(y0) < 0.02:
        assert (y(x0, t0 + h) > y(x0, t0 - h)) == (va == "sube")
    assert y(x0 - lado * 25 * 0.004, t0 + 0.004) == pytest.approx(y0, abs=1e-12)        # la forma avanza a λf = 25 m/s
    assert -math.pi < v["fase_inicial_rad"] <= math.pi


def test_de_cualquier_pareja_de_datos_sale_la_misma_onda():
    casi = [P.solve(OP, datos(OP, c), c) for c, _n in casos(OP)]
    assert {next(r.text for r in s.rows if r.key == "ecuacion_de_la_onda") for s in [*casi[:4], casi[-1]]} == {"y(x, t) = 0,02·sen(100π·t − 4π·x + π/6)"}
    for s in casi:
        assert next(r.value for r in s.rows if r.key == "fase_inicial_rad") == pytest.approx(math.pi / 6, rel=2e-3)


@pytest.mark.parametrize("cambios, dice", [
    ({"elongacion_0_m": 0.03}, "mayor que ella"), ({"longitud_onda_m": None}, "dos de estas tres"), ({"amplitud_m": None}, "amplitud"), ({"velocidad_propagacion_m_s": 30.0}, "no casan"),
    ({"velocidad_transversal_maxima_m_s": 1.0}, "no casan"), ({"sentido": "+y"}, "sentido"), ({"se_mueve": "quieto"}, "sube o baja"), ({"frecuencia_hz": 0.0}, "mayor que cero"), ({"x_posicion_m": 1.0}, "t_tiempo_s")])
def test_lo_que_no_puede_ser_se_dice(cambios, dice):
    with pytest.raises(ValueError, match=dice):
        _calcula(**cambios)


def test_un_punto_en_un_extremo_esta_parado_de_verdad():
    v = _calcula(elongacion_0_m=0.0, x_posicion_m=0.375, t_tiempo_s=0.0)
    assert v["elongacion_y_m"] == pytest.approx(0.02) and v["velocidad_transversal_m_s"] == 0.0


@pytest.mark.parametrize("texto, linea", [
    ("Una onda armónica transversal de 0,5 m de amplitud, 2 Hz de frecuencia y 4 m de longitud de onda viaja en el sentido negativo del eje X. En t = 0 el punto x = 0 pasa por el equilibrio con velocidad positiva. Escribe la ecuación de la onda.",
     "y(x, t) = 0,5·sen(4π·t + π/2·x)"),
    ("Una onda se propaga hacia la derecha por una cuerda a 10 m/s con un periodo de 0,2 s y una amplitud de 3 cm. En el instante inicial la elongación en el origen es máxima. Determina la expresión matemática de la onda.",
     "y(x, t) = 0,03·sen(10π·t − π·x + π/2)"),
    ("Una onda transversal de amplitud 4 cm y longitud de onda 0,8 m avanza hacia la izquierda con velocidad de 4 m/s. En t = 0 s el origen tiene elongación nula y velocidad negativa. Calcula la fase inicial.",
     "y(x, t) = 0,04·sen(10π·t + 5π/2·x + π)")])
def test_se_lee_del_enunciado(texto, linea):
    r = D.detect(texto)[0]
    assert (r.op, r.missing) == (OP, ())
    assert P.solve(r.op, r.entry, r.case).kpis[0].text == linea


@pytest.mark.parametrize("texto", [
    "Una onda de 5 cm de amplitud y 20 Hz se propaga a 8 m/s en el sentido positivo del eje x. En el instante inicial la elongación en el origen es 2,5 cm. Escribe la ecuación de la onda.",        # ¿sube o baja?
    "Una onda armónica de amplitud 5 cm, frecuencia 20 Hz y velocidad 8 m/s se propaga en el sentido positivo del eje x. Escribe la ecuación de la onda.",                                     # nada de la fase
    "Una onda de 5 cm de amplitud y 20 Hz se propaga a 8 m/s. En el instante inicial la elongación en el origen es máxima. Escribe la ecuación de la onda.",                                     # ¿hacia dónde?
    "Una onda estacionaria tiene amplitud 2 cm. Escribe su ecuación."])
def test_si_caben_dos_ondas_no_se_elige_una(texto):
    assert wave(texto) is None


@pytest.mark.parametrize("texto, campo, potencial", [
    ("Dos cargas de 3 nC y −2 nC están en los puntos (0, 0) m y (4, 0) m. Calcula el campo eléctrico en el punto (4, 3) m.", math.hypot(27 * 0.8 / 25, 27 * 0.6 / 25 - 2), 27 / 5 - 6),
    ("Dos cargas iguales de 5 nC se encuentran en los puntos (−3, 0) cm y (3, 0) cm. Determina el campo en el punto (0, 4) cm.", 2 * 45 / 0.05**2 * 0.8, 2 * 45 / 0.05),
    ("Una carga de 2 µC está en (1, 0) m y otra de -4 µC en (-1, 0) m. ¿Cuál es el potencial eléctrico en el origen de coordenadas?", 54e3, -18e3)])
def test_cargas_en_el_plano(texto, campo, potencial):
    r = charges(texto)
    v = {f.key: f.value for f in P.solve(r.op, r.entry, r.case).rows}
    assert v["campo_electrico_modulo_N_C"] == pytest.approx(campo, rel=2e-3)           # a mano, con K = 9·10⁹
    assert v["potencial_V"] == pytest.approx(potencial, rel=2e-3)


@pytest.mark.parametrize("texto", [
    "Dos cargas de 3 nC y −2 nC están en los puntos (0, 0) m y (4, 0) m. Calcula el trabajo para llevar una carga de 1 nC desde (4, 3) m hasta el infinito.",
    "Dos masas de 3 kg y 2 kg están en (0,0) m y (4,0) m. Calcula el campo gravitatorio en (4,3) m.",
    "Dos cargas de 3 nC y −2 nC están en los puntos (0, 0) y (4, 0). Calcula el campo eléctrico en el punto (4, 3).",
    "Dos cargas de 3 nC y −2 nC están en los puntos (0, 0) m y (4, 0) m. ¿En qué punto se anula el campo eléctrico?",
    "Dos cargas q1 = 2 µC y q2 = −2 µC están situadas en los puntos (0, 3) m y (0, −3) m. Calcula la fuerza sobre una carga de 1 µC situada en (4, 0) m.",
    "Dos cargas de 3 nC están en los puntos (0, 0) m y (4, 0) m. Calcula el campo eléctrico en (2, 2) m y la energía potencial del sistema."])
def test_cargas_que_preguntan_otra_cosa(texto):
    assert charges(texto) is None


@pytest.mark.parametrize("ley, y0, va", [("2,5·cos(10πt) cm", 0.025, 0), ("2,5 sen(10πt) cm", 0.0, 1)])
def test_la_oscilacion_de_un_punto_dada_con_su_formula(ley, y0, va):
    r = wave(f"Una onda se propaga en el sentido positivo del eje x a 20 m/s. El punto situado en x = 0,5 m oscila según y(t) = {ley}. Calcula la velocidad y la aceleración máximas de un punto.")
    v = {f.key: f.value for f in P.solve(r.op, r.entry, r.case).rows}
    w = 10 * math.pi
    assert v["velocidad_transversal_maxima_m_s"] == pytest.approx(0.025 * w) and v["aceleracion_transversal_maxima_m_s2"] == pytest.approx(0.025 * w * w)
    fase = -w / 20 * 0.5 + v["fase_inicial_rad"]
    assert 0.025 * math.sin(fase) == pytest.approx(y0, abs=1e-12) and (not va or math.cos(fase) > 0)
