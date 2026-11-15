# SPDX-License-Identifier: MIT
"""CI-13 ola 10: ejemplos de libro como pruebas doradas (§15.9)."""

from __future__ import annotations

import copy

import pytest

from academic_core.domain.circuits.exercises import EjercicioInvalido, carga, corrige
from academic_core.domain.circuits.exercises.libro import EJEMPLOS


def test_hay_siete_ejemplos_de_siete_bloques_distintos():
    assert len(EJEMPLOS) == 7
    assert len({e["bloque"] for e in EJEMPLOS}) == 7
    assert len({e["id"] for e in EJEMPLOS}) == 7


@pytest.mark.parametrize("crudo", EJEMPLOS, ids=lambda e: e["id"])
def test_formula_y_cifras_de_libro_coinciden_y_se_corrige(crudo):
    ej = carga(crudo)                               # `carga` rehúsa si los dos caminos discrepan
    respuestas = {o.id: o.muestra(o.referencia) for o in ej.objetivos}
    assert corrige(ej, respuestas).veredicto == "correcto"
    literales = {o["id"]: o["esperado"] for o in crudo["objetivos"]}
    for o in ej.objetivos:                          # y la respuesta del libro, escrita a mano, también
        assert corrige(ej, {o.id: literales[o.id]}).por_paso[[x.id for x in ej.objetivos].index(o.id)].ok


@pytest.mark.parametrize("crudo", EJEMPLOS, ids=lambda e: e["id"])
def test_una_cifra_de_libro_equivocada_se_rehusa(crudo):
    malo = copy.deepcopy(crudo)
    o = malo["objetivos"][0]
    n, _, u = o["esperado"].partition(" ")
    o["esperado"] = f"{float(n) * 1.05:.6g} {u}".strip()
    with pytest.raises(EjercicioInvalido, match="no coinciden"):
        carga(malo)
