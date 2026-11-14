# SPDX-License-Identifier: MIT
"""CI-13 ola 10: pistas graduadas (§15.4.3 punto 5)."""

from __future__ import annotations

import pytest

from academic_core.application.circuits_exercises import CircuitExercisesService
from academic_core.domain.circuits.exercises import carga, corrige
from academic_core.domain.circuits.exercises import pistas as PI
from academic_core.domain.circuits.exercises import templates as TP
from academic_core.errors import ValidationError


def _ej():
    return carga({"format": "circuits-exercise/1", "id": "P", "datos": {"R1": "1 kohm", "R2": "3 kohm",
                                                                         "Vs": "8 V"},
                  "objetivos": [
                      {"id": "v", "magnitud": "V", "unidad": "V", "puntos": 2,
                       "formula": "V = Vs*R2/(R1+R2)", "pista": "Divisor de tensión."},
                      {"id": "i", "magnitud": "I", "unidad": "mA", "puntos": 2,
                       "formula": "I = V/R2"},
                      {"id": "m", "tipo": "seleccion-metodo", "puntos": 1, "pista": "Mira las fuentes.",
                       "ofrecidos": ["nodos", "thevenin"], "validos": ["nodos"],
                       "razones": {"a": "x", "b": "y"}}]})


def test_tres_niveles_cada_vez_mas_reveladores():
    ej = _ej()
    assert PI.pista(ej, "v", 1) == "Divisor de tensión."
    assert PI.pista(ej, "v", 2) == "v: 6 V"
    n3 = PI.pista(ej, "i", 3)
    assert n3.splitlines() == ["v: V = Vs*R2/(R1+R2) → 6 V", "i: I = V/R2 → 2 mA"]
    assert len(PI.pista(ej, "v", 3).splitlines()) == 1          # solo hasta el objetivo pedido


def test_sin_pista_de_metodo_no_se_inventa():
    assert "no tiene pista" in PI.pista(_ej(), "i", 1)


def test_otros_tipos_dan_la_respuesta_esperada():
    ej = _ej()
    assert PI.pista(ej, "m", 1) == "Mira las fuentes."
    assert PI.pista(ej, "m", 2) == "m: nodos"
    assert PI.pista(ej, "m", 3).splitlines()[-1] == "m: nodos"


def test_la_pista_de_nivel_2_es_una_respuesta_correcta():
    ej = _ej()
    for oid in ("v", "i", "m"):
        respuesta = PI.pista(ej, oid, 2).split(": ", 1)[1]
        p = corrige(ej, {oid: respuesta}).por_paso[[o.id for o in ej.objetivos].index(oid)]
        assert p.estado == "correcto", (oid, respuesta, p.notas)


@pytest.mark.parametrize("args, motivo", [
    (("v", 1, "examen"), "examen"),
    (("v", 0, "estudio"), "nivel de pista"),
    (("v", 4, "estudio"), "nivel de pista"),
    (("zzz", 1, "estudio"), "desconocido"),
    (("v", 1, "otro"), "modo"),
])
def test_denegadas(args, motivo):
    with pytest.raises(PI.PistaDenegada, match=motivo):
        PI.pista(_ej(), *args)


def test_servicio_y_generados():
    svc = CircuitExercisesService()
    g = svc.genera("divisor-cargado", 3, 2)["ejercicio"]
    assert "Divisor" in svc.pista(g, "vo0", 1)
    assert svc.pista(g, "vo", 3).count("\n") == 2
    with pytest.raises(ValidationError, match="examen"):
        svc.pista(g, "vo", 2, "examen")


@pytest.mark.parametrize("pid", sorted(TP.PLANTILLAS))
def test_todas_las_plantillas_dan_pistas_y_el_nivel_2_acierta(pid):
    ej = TP.genera(pid, 1, 3).ejercicio
    for o in ej.objetivos:
        assert PI.pista(ej, o.id, 3)
        PI.pista(ej, o.id, 1)
        respuesta = PI.pista(ej, o.id, 2).split(": ", 1)[1]
        p = next(p for p in corrige(ej, {o.id: respuesta}).por_paso if p.id == o.id)
        assert p.estado == "correcto", (pid, o.id, respuesta, p.notas)
