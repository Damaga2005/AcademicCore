# SPDX-License-Identifier: MIT
# datos: local-only (§19.1, D17): transcripción de examen; no se distribuye
"""CI-2 ola 7 (§5, semilla): los exámenes corren en CI.

Cada caso del registro dorado ejecuta su motor y cuadra con lo publicado;
si falla, dice el id. Lo ausente está listado en `AUSENTES`, no inventado.

Alcance (2026-11-29, AGENTS.md regla 11): pese al nombre, los casos de ``circuits/examenes.py`` son ejemplos del spec
(CIRCUITS_LAB §9.8, §11, §12), canónicos y entradas del catálogo de ecuaciones, no soluciones oficiales de examen; varios
encadenan cifras o evalúan la fórmula. Es una red de regresión, NO validación de la regla 11, y no cuenta en ningún catálogo.
"""

from __future__ import annotations

from academic_core.domain.circuits.circuits.examenes import (
    AUSENTES, CASOS, comprueba,
)


def test_todos_los_casos_dorados_cuadran():
    fallos = [f for f in (comprueba(c) for c in CASOS) if f]
    assert not fallos, "\n".join(fallos)


def test_hay_casos_de_todas_las_areas():
    areas = {c.asignatura for c in CASOS}
    assert {"CCE", "AC", "RF", "PEE", "CT", "ME", "CA"} <= areas


def test_ids_unicos_y_con_fuente():
    ids = [c.id for c in CASOS]
    assert len(set(ids)) == len(ids)
    assert all(c.fuente and c.enunciado for c in CASOS)


def test_ausentes_listados_no_inventados():
    assert len(AUSENTES) >= 5
