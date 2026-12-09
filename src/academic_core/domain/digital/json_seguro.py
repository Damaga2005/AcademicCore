# SPDX-License-Identifier: MIT
"""JSON que llega de fuera (archivos, portapapeles, marcas de imagen, texto del usuario)
leído con límites (DL-13 corte 14).

``json.loads`` de la biblioteca estándar es recursivo: un documento con miles de ``[`` o
``{`` anidados lanza ``RecursionError``, que no es ``ValueError`` y se escapaba de los
``except`` de quien llama. Aquí se mide la profundidad **antes** de decodificar, sin
recursión, y se rechaza con ``ValueError`` lo que pasa de ``MAX_PROFUNDIDAD`` o de
``MAX_CARACTERES``.
"""

from __future__ import annotations

import json
import re
from itertools import accumulate

#: más que de sobra para cualquier documento de la app (un diseño anida 5 o 6 niveles)
MAX_PROFUNDIDAD = 200
#: 20 millones de caracteres: un diseño de 5 000 elementos ocupa unos pocos megas
MAX_CARACTERES = 20_000_000

_CADENA = re.compile(r'"(?:[^"\\]|\\.)*"', re.DOTALL)
_NO_LLAVE = re.compile(r"[^\[\]{}]")
_PASO = {"[": 1, "{": 1, "]": -1, "}": -1}


def profundidad(texto: str) -> int:
    """Profundidad máxima de anidamiento de ``[`` y ``{`` fuera de las cadenas."""
    llaves = _NO_LLAVE.sub("", _CADENA.sub("", texto))
    return max(accumulate(_PASO[c] for c in llaves), default=0)


def cargar(texto: str | bytes | bytearray):
    """``json.loads`` con límites. Lo que no se puede leer da ``ValueError`` (también un
    texto que no es UTF-8 o que no es ``str``/``bytes``). Los límites dan
    ``json.JSONDecodeError`` (con ``msg``, como un error de sintaxis)."""
    if isinstance(texto, (bytes, bytearray)):
        texto = bytes(texto).decode("utf-8")
    if not isinstance(texto, str):
        raise json.JSONDecodeError("se esperaba texto JSON", "", 0)
    if len(texto) > MAX_CARACTERES:
        raise json.JSONDecodeError(f"el JSON pasa de {MAX_CARACTERES} caracteres", "", 0)
    if profundidad(texto) > MAX_PROFUNDIDAD:
        raise json.JSONDecodeError(f"el JSON anida más de {MAX_PROFUNDIDAD} niveles", "", 0)
    return json.loads(texto)


__all__ = ["MAX_CARACTERES", "MAX_PROFUNDIDAD", "cargar", "profundidad"]
