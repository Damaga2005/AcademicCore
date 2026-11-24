# SPDX-License-Identifier: MIT
"""CI-13 ola 10: importar ejercicios en formato B.2 desde JSON (§15.7).

Acepta un objeto (un ejercicio) o una lista (un conjunto). Cada uno pasa por la
misma `carga` que el resto: se rehúsa lo inválido **sin importar nada** si falla
alguno (todo o nada) y se informa del índice y el motivo. Límites: 2 MB, 200
ejercicios, ids distintos. **No** hace el asistente de enunciado en texto libre
(«¿qué datos y qué se pide?», pipeline de ingesta) ni lee esquemas de PDF o imagen
(D14): eso no está.
"""

from __future__ import annotations

import json
from dataclasses import dataclass

from academic_core.domain.circuits.exercises.ejercicio import EjercicioInvalido, carga

from academic_core.domain.circuits.circuits.formato import MAX_CIRCUIT_FILE_BYTES as MAX_BYTES  # noqa: E402
MAX_EJERCICIOS = 200


class ImportacionInvalida(ValueError):
    pass


@dataclass(frozen=True)
class Importado:
    ejercicios: tuple      # Ejercicio
    crudos: tuple          # dict, en el mismo orden


def importa_json(texto: str) -> Importado:
    if not isinstance(texto, str):
        raise ImportacionInvalida("el contenido debe ser texto JSON")
    if len(texto.encode("utf-8", errors="replace")) > MAX_BYTES:
        raise ImportacionInvalida(f"más de {MAX_BYTES // (1024 * 1024)} MB")
    try:
        datos = json.loads(texto)
    except (ValueError, RecursionError) as e:
        raise ImportacionInvalida(f"JSON ilegible: {e}") from None
    lista = datos if isinstance(datos, list) else [datos]
    if not lista:
        raise ImportacionInvalida("conjunto vacío")
    if len(lista) > MAX_EJERCICIOS:
        raise ImportacionInvalida(f"más de {MAX_EJERCICIOS} ejercicios")
    ejs, vistos = [], set()
    for k, crudo in enumerate(lista):
        try:
            ej = carga(crudo)
        except EjercicioInvalido as e:
            raise ImportacionInvalida(f"ejercicio {k}: {e}") from None
        if ej.id in vistos:
            raise ImportacionInvalida(f"ejercicio {k}: id repetido {ej.id!r}")
        vistos.add(ej.id)
        ejs.append(ej)
    return Importado(tuple(ejs), tuple(lista))
