# SPDX-License-Identifier: MIT
"""CI-15 §18.2 fila 2.10: el importador de Falstad contra **CircuitJS ejecutado** (2026-11-27).

Hasta hoy las reglas de ``importa_falstad`` salían de leer el código de CircuitJS; nunca se había
ejecutado. El 2026-11-27 se cargaron los 30 circuitos de ``genera_falstad`` (fuentes de tensión y de
corriente, resistencias, etiquetas y tierras, en las cuatro direcciones) en la aplicación oficial
(``falstad.com/circuit/circuitjs.html``, bundle ``circuitjs117/circuitjs-Be1vqlxU.js``) con su API de
JavaScript, y se leyó la tensión de cada etiqueta con ``CircuitJS1.getNodeVoltage``. Lo leído está en
``fixtures/circuitjs_ejecutado_2026-11-27.json``, con el SHA-256 de cada texto: si el generador cambia,
la prueba falla en lugar de comparar con otro circuito.

* El motor importa el **mismo texto** y resuelve el OP; debe dar lo que dio CircuitJS.
* **Tolerancia:** 1e-9 relativa (con 1e-9 V absolutos cerca de 0). CircuitJS resuelve en ``double`` con
  LU; el peor error que muestra frente al MNA exacto de la otra prueba es del orden de 1e-12 relativo
  (p. ej. 4.700000000000544 frente a 4,7). La cota deja tres órdenes de margen y aun así detecta una
  red mal unida (errores de voltios).
* Además, lo que dio CircuitJS se compara con el MNA exacto: las dos fuentes independientes coinciden.

Segunda ejecución (``fixtures/circuitjs_corpus_2026-11-27.json``): CircuitJS **compilado del commit
del corpus** (``8ac55f22``, ``npm run build``), con los 30 resistivos (iguales a los de falstad.com) y 30
con **condensadores y bobinas** (``genera_falstad_reactivo``, Euler hacia atrás, leídos a t ≥ 5 ms ≥ 50 τ):
motor = CircuitJS a 1e-8 (peor medido, 3,4e-10, lo que queda del transitorio).

Qué **no** demuestra: diodos (el importador les pone el modelo por defecto del editor, no el de
CircuitJS: el punto de trabajo **no** coincide, y se dice), ni el transitorio en sí (solo su final).
"""

from __future__ import annotations

import hashlib
import json
import pathlib

import pytest

from academic_core.domain.circuits.circuits.importa_falstad import importa_falstad
from academic_core.domain.circuits.circuits.simulacion import Analisis, corre
from test_circuits_ci15_asc_falstad_nodal import I_FALSTAD, R_FALSTAD, V_FALSTAD, genera_falstad, mna_exacto

DATOS = json.loads((pathlib.Path(__file__).parent / "fixtures" / "circuitjs_ejecutado_2026-11-27.json")
                   .read_text(encoding="utf-8"))
CASOS = {c["s"]: c for c in DATOS["casos"]}
REL, ABS = 1e-9, 1e-9


def _igual(x: float, y: float) -> bool:
    return abs(x - y) <= max(ABS, REL * max(abs(x), abs(y)))


def test_hay_30_casos_con_su_origen():
    assert sorted(CASOS) == list(range(30))
    assert "circuitjs117" in DATOS["origen"] and DATOS["fecha"] == "2026-11-27"


@pytest.mark.parametrize("semilla", range(30))
def test_el_motor_da_lo_que_dio_circuitjs(semilla):
    caso = CASOS[semilla]
    texto, redes, plan = genera_falstad(semilla)
    assert hashlib.sha256(texto.encode()).hexdigest() == caso["sha256_texto"]
    assert set(caso["v"]) == set(redes)
    out = dict(corre(importa_falstad(texto, f"cj{semilla}").circuito, Analisis("OP")).puntos)
    for red, v_cj in caso["v"].items():
        assert _igual(float(out[red]), v_cj), (semilla, red, out[red], v_cj)


@pytest.mark.parametrize("semilla", range(30))
def test_circuitjs_coincide_con_el_mna_exacto(semilla):
    _, redes, plan = genera_falstad(semilla)
    exacto = mna_exacto(redes, plan, {"R": R_FALSTAD, "V": V_FALSTAD, "I": I_FALSTAD})
    for red, v_cj in CASOS[semilla]["v"].items():
        assert _igual(float(exacto[red]), v_cj), (semilla, red, exacto[red], v_cj)


def test_la_tolerancia_detecta_una_red_mal_unida():
    """Cambiar la tensión de una red por la de otra distinta se detecta en algún caso."""
    distintos = sum(1 for c in CASOS.values() for a in c["v"].values() for b in c["v"].values()
                    if not _igual(a, b))
    assert distintos > 100
    assert not _igual(4.7, 4.7 + 1e-3) and _igual(4.7, 4.700000000000544)


# -- CircuitJS compilado del commit del corpus, con reactivos (2026-11-27) -----------------------
from test_circuits_ci15_asc_falstad_nodal import genera_falstad_reactivo  # noqa: E402

CORPUS = json.loads((pathlib.Path(__file__).parent / "fixtures" / "circuitjs_corpus_2026-11-27.json")
                    .read_text(encoding="utf-8"))
#: reactivos: lo que queda del transitorio a t ≥ 5 ms (≥ 50 τ); peor medido, 3,4e-10 (semilla 10)
REL_REACTIVO = 1e-8


def test_el_corpus_es_el_commit_8ac55f22():
    assert "8ac55f22a03606579b822b3dccd4dc10de1ddc5b" in CORPUS["origen"]
    assert sorted(CORPUS["casos"]) == sorted([f"r{s}" for s in range(30)] + [f"x{s}" for s in range(30)])
    assert all(c["t_sim"] >= 0.005 for k, c in CORPUS["casos"].items() if k.startswith("x"))


@pytest.mark.parametrize("semilla", range(30))
def test_el_corpus_da_lo_mismo_que_la_version_publicada(semilla):
    """Las dos ejecuciones de CircuitJS (falstad.com y el commit del corpus) en los resistivos."""
    for red, v in CASOS[semilla]["v"].items():
        assert _igual(CORPUS["casos"][f"r{semilla}"]["v"][red], v)


@pytest.mark.parametrize("semilla", range(30))
def test_el_motor_da_lo_que_dio_circuitjs_con_reactivos(semilla):
    caso = CORPUS["casos"][f"x{semilla}"]
    texto, redes, plan, inter = genera_falstad_reactivo(semilla)
    assert hashlib.sha256(texto.encode()).hexdigest() == caso["sha256_texto"]
    assert set(caso["v"]) == set(redes) | set(inter)
    imp = importa_falstad(texto, f"cjx{semilla}")
    out = dict(corre(imp.circuito, Analisis("OP")).puntos)
    for red, v_cj in caso["v"].items():
        m = float(out[red])
        assert abs(m - v_cj) <= max(ABS, REL_REACTIVO * max(abs(m), abs(v_cj))), (semilla, red, m, v_cj)
