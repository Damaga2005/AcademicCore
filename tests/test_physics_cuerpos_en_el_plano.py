# SPDX-License-Identifier: MIT
"""Cargas y masas en puntos del plano, y lo que le pasa a otra que se pone cerca. Lo esperado se calcula aquí, sin el motor."""

from __future__ import annotations

import math

import pytest

from academic_core.application import physics_desk as P
from academic_core.application.physics_phrases import by_topic
from academic_core.domain.circuits.physics.calculadoras import calcular
from academic_core.domain.circuits.physics.contrato import ValidationError
from academic_core.domain.circuits.physics.variantes import casos, datos

OP = "cuerpos_en_el_plano"
K, G, E, MP = 8.9875517923e9, 6.6743e-11, 1.602176634e-19, 1.67262192369e-27
PAR = [{"q": 2e-6, "pos": [0, 0]}, {"q": -5e-6, "pos": [4, 0]}]
DOS = [{"m_kg": 10, "pos": [0, 0]}, {"m_kg": 30, "pos": [0, 5]}]


def _calcula(modo, **entrada):
    r = calcular({"operacion": OP, "entrada": {"modo": modo, **entrada}})
    assert r.sello.verdict == "verificado"
    return r.valores


@pytest.mark.parametrize("caso", [c for c, _n in casos(OP)])
def test_cada_ejemplo_sale_comprobado_y_con_dibujo(caso):
    s = P.solve(OP, datos(OP, caso), caso)
    assert s.seal["id"] == "ok" and s.kpis and s.sketch


def test_fuerza_y_trabajo_desde_muy_lejos():
    v = _calcula("cargas", cargas=PAR, punto=[0, 3], carga_prueba_C=-1e-6)
    # E = k·q/r² : 2 µC a 3 m hacia arriba; −5 µC a 5 m, hacia ella (4/5, −3/5)
    ex, ey = K * 5e-6 / 25 * 0.8, K * 2e-6 / 9 - K * 5e-6 / 25 * 0.6
    assert v["campo_electrico_vector_N_C"] == pytest.approx([ex, ey, 0])
    assert v["fuerza_vector_N"] == pytest.approx([-1e-6 * ex, -1e-6 * ey, 0])
    potencial = K * (2e-6 / 3 - 5e-6 / 5)
    assert v["trabajo_del_campo_J"] == pytest.approx(1e-6 * potencial)


def test_el_trabajo_no_depende_de_por_donde_se_vaya():
    a, b, c = [2, 0], [2, 3], [-1, 5]
    w = {(p, q): _calcula("cargas_camino", cargas=PAR, punto=list(q), punto_inicial=list(p), carga_prueba_C=1e-6)["trabajo_del_campo_J"] for p, q in ((tuple(a), tuple(b)), (tuple(b), tuple(c)), (tuple(a), tuple(c)))}
    assert w[(2, 0), (2, 3)] + w[(2, 3), (-1, 5)] == pytest.approx(w[(2, 0), (-1, 5)])


def test_velocidad_de_un_proton_que_se_suelta():
    v = _calcula("cargas_camino", cargas=[{"q": 2e-6, "pos": [0, 0]}, {"q": 2e-6, "pos": [4, 0]}], punto=[2, 5], punto_inicial=[2, 1], carga_prueba_C=E, masa_prueba_kg=MP, velocidad_inicial_m_s=0)
    caida = 2 * K * 2e-6 * (1 / math.sqrt(5) - 1 / math.sqrt(29))
    assert v["velocidad_al_llegar_m_s"] == pytest.approx(math.sqrt(2 * E * caida / MP), rel=1e-6)


def test_masas_atraen_y_el_punto_donde_se_compensan():
    v = _calcula("masas", masas=DOS, punto=[3, 0], masa_prueba_kg=2)
    r = math.sqrt(34)
    assert v["fuerza_vector_N"] == pytest.approx([-2 * G * (10 / 9 + 30 * 3 / r**3), 2 * G * 30 * 5 / r**3, 0])
    p = _calcula("equilibrio_masas", masas=DOS)["punto_de_equilibrio_m"]
    assert p == pytest.approx([0, 5 / (1 + math.sqrt(3)), 0]) and 10 / p[1] ** 2 == pytest.approx(30 / (5 - p[1]) ** 2)


@pytest.mark.parametrize("q1, q2, x", [(1, 4, 1), (-1, -4, 1), (1, -4, -3), (4, -1, 6), (1, 1, 1.5)])
def test_donde_se_anula_el_campo_de_dos_cargas(q1, q2, x):
    p = _calcula("equilibrio_cargas", cargas=[{"q": q1 * 1e-6, "pos": [0, 0]}, {"q": q2 * 1e-6, "pos": [3, 0]}])["punto_de_equilibrio_m"]
    assert p == pytest.approx([x, 0, 0])


def test_la_carga_que_deja_una_sola_componente():
    v = _calcula("componente_nula", cargas=[{"q": 1e-6, "pos": [-2, 0]}], posicion_desconocida=[4, 0], punto=[0, 2], componente_nula="y")
    assert v["carga_desconocida_C"] == pytest.approx(-1e-6 * (20 / 8) ** 1.5) and v["campo_electrico_vector_N_C"][1] == 0


def test_hasta_donde_se_aleja():
    v = _calcula("alejarse", masas=[{"m_kg": 5e4, "pos": [0.06, 0.08]}], punto=[0, 0], velocidad_inicial_m_s=5e-3)
    assert v["distancia_maxima_m"] == pytest.approx(1 / (10 - 25e-6 / (2 * G * 5e4)))


@pytest.mark.parametrize("modo, entrada, dice", [
    ("cargas", dict(cargas=PAR, punto=[4, 0], carga_prueba_C=1e-6), "coincide con uno de los cuerpos"),
    ("cargas", dict(cargas=PAR, punto=[1, 0], carga_prueba_C=0), "no puede ser cero"),
    ("cargas", dict(cargas=[], punto=[1, 0]), "tiene que ser una lista"),
    ("cargas", dict(cargas=[PAR[0], PAR[0]], punto=[1, 0]), "dos cuerpos en el mismo punto"),
    ("cargas_camino", dict(cargas=PAR, punto=[1, 0], punto_inicial=[2, 2]), "falta la carga"),
    ("cargas_camino", dict(cargas=PAR, punto=[1, 0], punto_inicial=[2, 2], carga_prueba_C=1e-6, velocidad_inicial_m_s=0), "falta la masa"),
    ("cargas_camino", dict(cargas=PAR, punto=[0.1, 0], punto_inicial=[2, 2], carga_prueba_C=1e-6, masa_prueba_kg=1, velocidad_inicial_m_s=0), "no llega a ese punto"),
    ("masas", dict(masas=[{"m_kg": -1, "pos": [0, 0]}], punto=[1, 0]), "mayores que cero"),
    ("equilibrio_cargas", dict(cargas=PAR[:1]), "justo dos cuerpos"),
    ("equilibrio_cargas", dict(cargas=[{"q": 1e-6, "pos": [0, 0]}, {"q": -1e-6, "pos": [1, 0]}]), "no se compensan"),
    ("componente_nula", dict(cargas=PAR[:1], posicion_desconocida=[4, 2], punto=[0, 2], componente_nula="y"), "no hay forma de compensar"),
    ("alejarse", dict(masas=[{"m_kg": 5e4, "pos": [1, 0]}], punto=[0, 0], velocidad_inicial_m_s=1), "no se para nunca"),
    ("otro", {}, "modo no soportado")])
def test_lo_que_no_puede_ser_se_dice(modo, entrada, dice):
    with pytest.raises(ValidationError, match=dice):
        calcular({"operacion": OP, "entrada": {"modo": modo, **entrada}})


A = "Dos cargas de 2 µC y -5 µC están en los puntos (0, 0) m y (4, 0) m. "
B = "Dos masas de 10 kg y 30 kg están en los puntos (0, 0) m y (0, 5) m. "


@pytest.mark.parametrize("texto, clave, valor", [
    (A + "¿En qué punto se anula el campo eléctrico?", "distancia_al_primero_m", 4 / (math.sqrt(2.5) - 1)),
    (A + "¿Qué trabajo realiza el campo para llevar una carga de 1 µC desde el punto (2, 0) m hasta el punto (2, 3) m?", "trabajo_del_campo_J", 1e-6 * K * -3e-6 * (1 / 2 - 1 / math.sqrt(13))),
    ("Dos cargas iguales de 2 µC están en los puntos (0, 0) m y (4, 0) m. Calcula la fuerza sobre un electrón situado en el punto (2, 3) m.", "fuerza_modulo_N", E * K * 2e-6 * 2 * 3 / 13**1.5),
    ("Dos cargas de 2 µC están en los puntos (0, 0) m y (4, 0) m. Se suelta en reposo un protón en el punto (2, 1) m. ¿Con qué velocidad pasa por el punto (2, 5) m?", "velocidad_al_llegar_m_s", math.sqrt(4 * E * K * 2e-6 * (1 / math.sqrt(5) - 1 / math.sqrt(29)) / MP)),
    (B + "¿Qué fuerza sufre una masa de 2 kg colocada en el punto (3, 0) m?", "fuerza_modulo_N", 2 * G * math.hypot(10 / 9 + 90 / 34**1.5, 150 / 34**1.5)),
    ("Dos cargas de 2 µC y 5 µC están separadas 4 m. ¿En qué punto se anula el campo eléctrico?", "distancia_al_primero_m", 4 / (1 + math.sqrt(2.5))),
    ("Una carga de 3 µC está en el origen de coordenadas. Calcula el trabajo que hace el campo al llevar otra de -2 µC del punto (3, 4) m al punto (0, 2) m.", "trabajo_del_campo_J", -2e-6 * K * 3e-6 * (1 / 5 - 1 / 2))])
def test_se_lee_del_enunciado(texto, clave, valor):
    r = by_topic(texto)
    s = P.solve(r.op, r.entry, r.case)
    assert next(f for f in s.rows if f.key == clave).value == pytest.approx(valor, rel=2e-5)
    assert s.kpis[0].key in (clave, "punto_de_equilibrio_m")            # lo que se pregunta, lo primero


@pytest.mark.parametrize("texto", [
    "Dos cargas iguales de 2 µC están en los puntos (0, 0) m y (4, 0) m. Calcula el trabajo para llevar una carga de 1 µC al punto (2, 3) m.",       # no dice desde dónde
    "En un cuadrado de 2 m de lado hay cuatro cargas de 1 nC en los vértices. ¿Qué campo hay en el centro?",
    "Tres cargas de 1 µC, 2 µC y 3 µC están separadas 4 m. ¿En qué punto se anula el campo?"])
def test_si_falta_algo_no_se_inventa(texto):
    assert by_topic(texto) is None


@pytest.mark.parametrize("lejos", [1e3, 1e6, 1e9])
def test_un_cuerpo_lejisimos_no_estropea_la_comprobacion(lejos):
    v = _calcula("cargas", cargas=[{"q": 1e-6, "pos": [lejos, 0]}, {"q": 2e-6, "pos": [0, 0]}], punto=[1, 0], carga_prueba_C=1e-6)
    assert v["trabajo_del_campo_J"] == pytest.approx(-1e-6 * K * (2e-6 + 1e-6 / (lejos - 1)))
    v = _calcula("cargas_camino", cargas=[{"q": 1e-6, "pos": [lejos, 0]}, {"q": 2e-6, "pos": [0, 0]}], punto=[1, 0], punto_inicial=[0, lejos], carga_prueba_C=1e-6)
    assert v["trabajo_del_campo_J"] == pytest.approx(1e-6 * K * (2e-6 / lejos + 1e-6 / math.hypot(lejos, lejos) - 2e-6 - 1e-6 / (lejos - 1)))
