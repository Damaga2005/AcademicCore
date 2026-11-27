# SPDX-License-Identifier: MIT
"""CI-13 ola 10: importar ejercicios B.2 (§15.7)."""

from __future__ import annotations

import json

import pytest

from academic_core.application.circuits_exercises import CircuitExercisesService
from academic_core.domain.circuits.exercises import importa as IM
from academic_core.domain.circuits.exercises import templates as TP
from academic_core.errors import ValidationError


def _e(id_="X", **extra):
    e = {"format": "circuits-exercise/1", "id": id_, "datos": {"R": "1 kohm", "I": "2 mA"},
         "objetivos": [{"id": "v", "magnitud": "V", "unidad": "V", "puntos": 2, "formula": "V = R*I"}]}
    e.update(extra)
    return e


def test_uno_o_un_conjunto():
    uno = IM.importa_json(json.dumps(_e()))
    assert len(uno.ejercicios) == 1 and uno.ejercicios[0].objetivo("v").referencia == 2
    varios = IM.importa_json(json.dumps([_e("A"), _e("B"), TP.genera("rc-conmutacion", 1, 1).crudo]))
    assert [e.id for e in varios.ejercicios] == ["A", "B", "rc-conmutacion/1/n1"]
    assert varios.crudos[0]["id"] == "A"


def test_todo_o_nada_con_indice_del_fallo():
    malo = _e("M")
    malo["objetivos"][0]["formula"] = "V = R*zzz"
    with pytest.raises(IM.ImportacionInvalida, match="ejercicio 1"):
        IM.importa_json(json.dumps([_e("A"), malo, _e("C")]))


@pytest.mark.parametrize("texto, motivo", [
    ("no es json", "ilegible"),
    ("[]", "vacío"),
    ("5", "ejercicio 0"),
    (json.dumps([_e("A"), _e("A")]), "repetido"),
    (json.dumps([_e("X")] * 201), "más de 200"),
    ("{" * 5000, "ilegible"),
    (json.dumps(_e(extra="no")), "desconocidos"),
], ids=lambda v: v if len(v) < 40 else f"{v[:20]}…({len(v)})")  # ids largos rompen PYTEST_CURRENT_TEST en Windows
def test_rechazos(texto, motivo):
    with pytest.raises(IM.ImportacionInvalida, match=motivo):
        IM.importa_json(texto)


def test_limite_de_tamano_y_tipo():
    with pytest.raises(IM.ImportacionInvalida, match="MB"):
        # tope común de fichero importado (CI-16 E7: 20 MiB; antes 2 MiB)
        IM.importa_json(json.dumps(_e(enunciado="x" * IM.MAX_BYTES)))
    with pytest.raises(IM.ImportacionInvalida, match="texto"):
        IM.importa_json(b"{}")


def test_servicio():
    r = CircuitExercisesService().importa(json.dumps([_e("A"), _e("B")]))
    assert [x["id"] for x in r] == ["A", "B"] and r[0]["objetivos"] == ["v"] and r[0]["puntos"] == "2"
    assert r[0]["digest"].startswith("sha256:")
    with pytest.raises(ValidationError, match="ilegible"):
        CircuitExercisesService().importa("{")


def test_ida_y_vuelta_de_un_generado():
    g = TP.genera("filtro-sk", 3, 4)
    r = CircuitExercisesService().importa(json.dumps(g.crudo))
    assert r[0]["digest"] == g.digest


# -- CI-15 §18.2: exportar (la otra mitad de B.2) --------------------------------------------
def test_exportar_e_importar_da_los_mismos_ejercicios_y_es_determinista():
    from academic_core.domain.circuits.exercises.exporta import exporta_json
    uno = IM.importa_json(json.dumps(_e("A"))).ejercicios
    texto = exporta_json(uno)
    assert json.loads(texto)["id"] == "A" and texto.endswith("\n") and "\r" not in texto
    assert exporta_json(uno) == texto
    gen = [TP.genera("rc-conmutacion", 1, 1)]
    varios = IM.importa_json(json.dumps([_e("A"), _e("B")])).ejercicios + tuple(gen)
    t2 = exporta_json(varios)
    assert isinstance(json.loads(t2), list) and len(json.loads(t2)) == 3
    leidos = IM.importa_json(t2).ejercicios
    assert [e.digest for e in leidos] == [e.digest for e in varios]
    assert exporta_json(leidos) == t2                                   # estable en la segunda vuelta


def test_exportar_rechaza_lo_que_no_se_puede_reimportar():
    from academic_core.domain.circuits.exercises.exporta import exporta_json
    e = IM.importa_json(json.dumps(_e("A"))).ejercicios[0]
    with pytest.raises(IM.ImportacionInvalida, match="no hay"):
        exporta_json([])
    with pytest.raises(IM.ImportacionInvalida, match="más de 200"):
        exporta_json([e] * 201)
    from dataclasses import replace
    with pytest.raises(IM.ImportacionInvalida, match="no conserva"):
        exporta_json([replace(e, crudo={})])
    with pytest.raises(IM.ImportacionInvalida, match="no vuelve igual"):
        exporta_json([replace(e, digest="otro")])
