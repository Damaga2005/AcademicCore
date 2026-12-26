# SPDX-License-Identifier: MIT
"""«Sea A = [1, 2; 3, 4]. Calcula la inversa de A»: lo mismo que pedirlo con la matriz escrita en su sitio."""

from __future__ import annotations

import re

from academic_core.application.math_catalog import plain

_NAME = re.compile(r"\b([A-Z])\s*=\s*(?=\[)")
#: lo que se pide de una matriz sola; «¿tiene inversa A?» y «para qué valores de a» preguntan otra cosa
_WHAT = (r"(?:matriz )?inversa|determinante|(?:matriz )?traspuesta|(?:matriz )?transpuesta|rango|traza|(?:matriz )?adjunta|(?:los )?(?:auto)?valores propios|autovalores|autovectores|vectores propios|polinomio caracteristico|"
         r"nucleo|imagen|forma escalonada(?: reducida)?|exponencial|factorizacion \w+|descomposicion [\w ]+?|forma de jordan|diagonalizacion")
_ASKS = re.compile(rf"(?:(?:calcul|hall|determin|obteng|obten|encuentr|da|di)\w*\s+|(?:cual|cuales)\s+(?:es|son)\s+)?(?:el |la |los |las |su |sus )?({_WHAT}) (?:de |de la matriz )([A-Z])")


def _matrix(text: str, at: int) -> int:
    """Dónde acaba la matriz que empieza en ``at``."""
    deep = 0
    for i in range(at, len(text)):
        deep += (text[i] == "[") - (text[i] == "]")
        if deep == 0:
            return i + 1
    return at


def written_out(text: str) -> str:
    """La pregunta con la matriz en el lugar de su nombre, o cadena vacía si no es una pregunta de estas."""
    named, end = {}, 0
    for m in _NAME.finditer(text):
        end = _matrix(text, m.end())
        named[m[1]] = text[m.end():end]
    if not named:
        return ""
    asked = text[end:].strip(" .,;:")
    asked = re.sub(r"^[¿\s]+|[?.\s]+$", "", asked)
    name = re.search(r"\b([A-Z])$", asked)                   # la mayúscula dice que es la matriz y no la preposición
    low = plain(asked[:-1]) + name[1] if name else ""
    m = _ASKS.fullmatch(low)
    if not m and (m := re.fullmatch(r"(diagonaliza)r? (?:la matriz )?([A-Z])", low)) and m[2] in named:
        return f"{m[1]} {named[m[2]]}"
    return f"{m[1]} de {named[m[2]]}" if m and m[2] in named else ""


__all__ = ["written_out"]
