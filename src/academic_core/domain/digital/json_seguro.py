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

from academic_core.domain.digital.mensajes import m as _m
from academic_core.domain.digital.mensajes import registrar
from academic_core.domain.digital.mensajes import valor as _v

#: plantillas de los textos de este módulo (DL-13, `mensajes`)
TEXTOS = {
    "dd.json_seguro.esperaba_texto_json": "se esperaba texto JSON",
    "dd.json_seguro.json_pasa_caracteres": "el JSON pasa de {max_caracteres} caracteres",
    "dd.json_seguro.json_anida_mas_niveles": "el JSON anida más de {max_profundidad} niveles",
}
registrar(TEXTOS)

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
        raise json.JSONDecodeError(_m("dd.json_seguro.esperaba_texto_json"), "", 0)
    if len(texto) > MAX_CARACTERES:
        raise json.JSONDecodeError(_m("dd.json_seguro.json_pasa_caracteres", max_caracteres=_v(MAX_CARACTERES)), "", 0)
    if profundidad(texto) > MAX_PROFUNDIDAD:
        raise json.JSONDecodeError(_m("dd.json_seguro.json_anida_mas_niveles", max_profundidad=_v(MAX_PROFUNDIDAD)), "",
                                   0)
    return json.loads(texto)


__all__ = ["MAX_CARACTERES", "MAX_PROFUNDIDAD", "cargar", "profundidad"]
