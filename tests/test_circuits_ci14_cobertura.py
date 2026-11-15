# SPDX-License-Identifier: MIT
"""CI-14 (§16.1): puerta de cobertura de las operaciones explicables.

Falla si (a) alguna fila de la tabla de §16.1 no tiene productor, (b) un productor no explica en
los cinco niveles con el verificador de cifras pasando, o (c) lo que falta en la traza cambia sin
que se actualice este inventario (y con él el gate). Los **huecos de contenido** están congelados
aquí: son lo que la traza del motor no trae según el reconocimiento por palabras clave, y
``docs/gates/GATE-CIRCUITS-LAB-CI14.md`` los lista. Pasar esta prueba **no** dice que falten cero
contenidos: dice que el inventario de huecos es el que se declara.
"""

from __future__ import annotations

import pytest

from academic_core.application import circuits_tutor_cobertura as CB

#: lo que NO aparece en la explicación detallada, por operación (observado)
HUECOS = {
    "dc-nodal": {"matriz"},
    "dc-mallas": {"ecuaciones", "matriz"},
    "dc-mna": {"ecuaciones"},
    "thevenin": set(),
    "superposicion": {"qué se anula y por qué"},
    "millman": set(),
    "transitorio": {"estado inicial", "solución homogénea + particular", "condiciones en t=0⁺", "valor final"},
    "ac": {"H(jω)", "asíntotas", "quiebros"},
    "dispositivo": {"V_BE/V_ov", "comprobación de la hipótesis", "re-hipótesis si falla"},
    "pequena-senal": {"qué se sustituye (fuentes DC a tierra AC, C en cortocircuito…)",
                      "modelo elegido y por qué", "parámetros", "ganancia"},
    "linea": {"giro en la carta con el ángulo", "normalización", "elección λ/4 o stub y por qué"},
    "convertidor": set(),
    "routh": set(),
    "margenes": set(),
    "gum": {"combinación"},
}


@pytest.fixture(scope="module")
def res():
    return {r.id: r for r in CB.evalua()}


def test_las_diez_filas_del_spec_tienen_productor():
    assert {o.fila for o in CB.OPERACIONES} == set(CB.FILAS_DEL_SPEC) and len(CB.FILAS_DEL_SPEC) == 10
    assert [o.id for o in CB.OPERACIONES] == list(HUECOS)
    assert len({o.id for o in CB.OPERACIONES}) == len(CB.OPERACIONES) == 15


def test_todo_productor_explica_en_los_cinco_niveles_con_el_verificador(res):
    malos = {i: r.fallo for i, r in res.items() if not r.explica_en_5_niveles}
    assert malos == {}


def test_inventario_de_huecos_congelado(res):
    observado = {i: set(r.faltan) for i, r in res.items()}
    assert observado == HUECOS


def test_recuento_global(res):
    total = sum(len(r.presentes) + len(r.faltan) for r in res.values())
    presentes = sum(len(r.presentes) for r in res.values())
    faltan = sum(len(r.faltan) for r in res.values())
    assert (total, presentes, faltan) == (58, 35, 23)
    assert sum(len(v) for v in HUECOS.values()) == faltan


def test_cada_contenido_tiene_palabras_y_un_productor_roto_es_un_hueco():
    for o in CB.OPERACIONES:
        assert o.contenidos and all(c.palabras for c in o.contenidos), o.id
    roto = CB.Operacion("roto", "x", lambda: 1 / 0, (CB.Contenido("a", ("a",)),))
    orig = CB.OPERACIONES
    CB.OPERACIONES = (roto,)
    try:
        (r,) = CB.evalua()
    finally:
        CB.OPERACIONES = orig
    assert not r.explica_en_5_niveles and "el productor falló" in r.fallo and r.faltan == ("a",)
