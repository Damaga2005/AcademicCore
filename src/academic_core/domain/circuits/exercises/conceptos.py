# SPDX-License-Identifier: MIT
"""CI-13 (cierre): del bloque de un ejercicio al concepto de maestría (§15.6).

Cada bloque ``CI-*`` con ejercicios (plantillas y ejemplos de libro) tiene **un** concepto
``concept:circuits:c:NNNNN`` y **un** tema ``topic:circuits:tNN``, con el número fijado por la
posición del bloque en ``BLOQUES`` (tupla ordenada y cerrada). Es **datos**, no un modelo del
dominio: no dice qué sabe el alumno, solo a qué concepto se imputa la evidencia (F9 → F10).

- Un bloque que no está en ``BLOQUES`` no tiene concepto: ``concepto_de`` devuelve ``None`` y no
  se inventa ninguno (la prueba exige que todo bloque de plantilla y de libro esté aquí, así que
  añadir una plantilla sin darla de alta falla en la suite).
- Se añade un bloque **al final**: no se reordena (cambiaría los ids ya guardados).
"""

from __future__ import annotations

SUBJECT = "subject:circuits"

#: Orden fijo: no reordenar, solo añadir al final.
BLOQUES = (
    "CI-AF-LINEA", "CI-AF-SMITH", "CI-AN-CE", "CI-AN-OA", "CI-AN-SK", "CI-DE-BJT",
    "CI-DE-MOS", "CI-EP-BUCK", "CI-FE-BODE", "CI-FE-DIODO", "CI-FE-DIV", "CI-FE-PUENTE",
    "CI-FE-RC", "CI-FE-RLC", "CI-FE-ROUTH", "CI-FE-THEV", "CI-SM-GUM",
)

NOMBRES = {
    "CI-AF-LINEA": "Líneas de transmisión", "CI-AF-SMITH": "Carta de Smith y adaptación",
    "CI-AN-CE": "Emisor común en pequeña señal", "CI-AN-OA": "Amplificador operacional",
    "CI-AN-SK": "Filtros activos (Sallen-Key)", "CI-DE-BJT": "Polarización del BJT",
    "CI-DE-MOS": "Polarización del MOSFET", "CI-EP-BUCK": "Convertidores conmutados",
    "CI-FE-BODE": "Respuesta en frecuencia (Bode)", "CI-FE-DIODO": "Circuitos con diodos",
    "CI-FE-DIV": "Divisores", "CI-FE-PUENTE": "Puentes", "CI-FE-RC": "Transitorio RC",
    "CI-FE-RLC": "Circuitos RLC", "CI-FE-ROUTH": "Estabilidad (Routh)",
    "CI-FE-THEV": "Thevenin y Norton", "CI-SM-GUM": "Incertidumbre (GUM)",
}


def concepto_de(bloque) -> str | None:
    if bloque not in BLOQUES:
        return None
    return f"concept:circuits:c:{BLOQUES.index(bloque) + 1:05d}"


def tema_de(bloque) -> str | None:
    if bloque not in BLOQUES:
        return None
    return f"topic:circuits:t{BLOQUES.index(bloque) + 1:02d}"


def catalogo() -> tuple:
    """``(bloque, concepto, tema, nombre)`` de todos los bloques, en orden."""
    return tuple((b, concepto_de(b), tema_de(b), NOMBRES[b]) for b in BLOQUES)
