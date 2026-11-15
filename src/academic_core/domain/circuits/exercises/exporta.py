# SPDX-License-Identifier: MIT
"""CI-15 §18.2: exportar ejercicios al formato B.2 (`circuits-exercise/1`), la otra mitad de
`importa.py`.

Se escribe el objeto **crudo** con el que se cargó cada ejercicio (el que ya pasó por
`carga`), no una reconstrucción: así importar lo exportado da los mismos ejercicios (mismo
`digest`). JSON canónico (claves ordenadas, `\\n` final, UTF-8); un ejercicio se escribe
como objeto y varios como lista, igual que los acepta `importa_json`. Se **vuelve a leer**
lo escrito antes de devolverlo (falla cerrado si no se podría reimportar).
"""

from __future__ import annotations

import json

from academic_core.domain.circuits.exercises.importa import (
    MAX_BYTES, MAX_EJERCICIOS, ImportacionInvalida, importa_json,
)


def exporta_json(ejercicios) -> str:
    ejercicios = tuple(ejercicios)
    if not ejercicios:
        raise ImportacionInvalida("no hay ejercicios que exportar")
    if len(ejercicios) > MAX_EJERCICIOS:
        raise ImportacionInvalida(f"más de {MAX_EJERCICIOS} ejercicios")
    crudos = []
    for e in ejercicios:
        if not getattr(e, "crudo", None):
            raise ImportacionInvalida(f"el ejercicio {getattr(e, 'id', '?')!r} no conserva su JSON")
        crudos.append(e.crudo)
    doc = crudos[0] if len(crudos) == 1 else crudos
    texto = json.dumps(doc, sort_keys=True, ensure_ascii=False, indent=1) + "\n"
    if len(texto.encode("utf-8")) > MAX_BYTES:
        raise ImportacionInvalida(f"más de {MAX_BYTES // (1024 * 1024)} MB")
    leido = importa_json(texto)                               # lo escrito se puede reimportar…
    if tuple(x.digest for x in leido.ejercicios) != tuple(e.digest for e in ejercicios):
        raise ImportacionInvalida("el ejercicio exportado no vuelve igual")      # …y es el mismo
    return texto


__all__ = ["exporta_json"]
