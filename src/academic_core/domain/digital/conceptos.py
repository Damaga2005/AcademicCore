# SPDX-License-Identifier: MIT
"""DL-12 §15.2: bloque de un ejercicio digital → concepto y tema de maestría.

Mismo esquema que Circuitos (``domain/circuits/exercises/conceptos.py``), con su propia
asignatura. El orden de ``BLOQUES`` es fijo: los ids derivan de la posición, así que solo se
añade al final (reordenar cambiaría ids ya guardados). Un bloque que no está aquí no tiene
concepto y no se inventa ninguno.
"""

from __future__ import annotations

from academic_core.domain.digital.mensajes import m as _m
from academic_core.domain.digital.mensajes import registrar

#: plantillas de los textos de este módulo (DL-13, `mensajes`)
TEXTOS = {
    "dd.conceptos.logica_solo_nand": "Lógica solo con NAND",
    "dd.conceptos.logica_solo_nor": "Lógica solo con NOR",
    "dd.conceptos.implementacion_pocas_puertas": "Implementación con pocas puertas",
    # añadidas con el convertidor (DL-13 corte 21)
    "dd.conceptos.a.contadores_sincronos": "Contadores síncronos",
    "dd.conceptos.a.detectores_secuencia_fsm": "Detectores de secuencia (FSM)",
}
registrar(TEXTOS)

SUBJECT = "subject:digital"

#: Orden fijo: no reordenar, solo añadir al final.
BLOQUES = ("reducir_sop", "reducir_pos", "solo_nand", "solo_nor", "implementar",
           "contador", "detector")

NOMBRES = {
    "reducir_sop": "Suma de productos mínima",
    "reducir_pos": "Producto de sumas mínimo",
    "solo_nand": _m("dd.conceptos.logica_solo_nand"),
    "solo_nor": _m("dd.conceptos.logica_solo_nor"),
    "implementar": _m("dd.conceptos.implementacion_pocas_puertas"),
    "contador": _m("dd.conceptos.a.contadores_sincronos"),
    "detector": _m("dd.conceptos.a.detectores_secuencia_fsm"),
}


def concepto_de(bloque) -> str | None:
    if bloque not in BLOQUES:
        return None
    return f"concept:digital:c:{BLOQUES.index(bloque) + 1:05d}"


def tema_de(bloque) -> str | None:
    if bloque not in BLOQUES:
        return None
    return f"topic:digital:t{BLOQUES.index(bloque) + 1:02d}"


def catalogo() -> tuple:
    """(bloque, concepto, tema, nombre) en el orden fijo."""
    return tuple((b, concepto_de(b), tema_de(b), NOMBRES[b]) for b in BLOQUES)
