# SPDX-License-Identifier: MIT
"""DL-12 §15.2: bloque de un ejercicio digital → concepto y tema de maestría.

Mismo esquema que Circuitos (``domain/circuits/exercises/conceptos.py``), con su propia
asignatura. El orden de ``BLOQUES`` es fijo: los ids derivan de la posición, así que solo se
añade al final (reordenar cambiaría ids ya guardados). Un bloque que no está aquí no tiene
concepto y no se inventa ninguno.
"""

from __future__ import annotations

SUBJECT = "subject:digital"

#: Orden fijo: no reordenar, solo añadir al final.
BLOQUES = ("reducir_sop", "reducir_pos", "solo_nand", "solo_nor", "implementar",
           "contador", "detector")

NOMBRES = {
    "reducir_sop": "Suma de productos mínima",
    "reducir_pos": "Producto de sumas mínimo",
    "solo_nand": "Lógica solo con NAND",
    "solo_nor": "Lógica solo con NOR",
    "implementar": "Implementación con pocas puertas",
    "contador": "Contadores síncronos",
    "detector": "Detectores de secuencia (FSM)",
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
