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
# 2026-11-27: los 23 huecos del 2026-11-15 cerrados en las trazas de los solvers (pasos nuevos,
# defectos corregidos y productores que son el solver de la fila, no una calculadora de un paso);
# solo la palabra de «combinación» de GUM se amplió («combinada»: el paso ya estaba).
# Ver tests/test_circuits_ci14_trazas_contenidos.py.
HUECOS = {o: set() for o in (
    "dc-nodal", "dc-mallas", "dc-mna", "thevenin", "superposicion", "millman", "transitorio", "ac",
    "dispositivo", "pequena-senal", "linea", "convertidor", "routh", "margenes", "gum")}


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
    assert (total, presentes, faltan) == (58, 58, 0)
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
