# SPDX-License-Identifier: MIT
"""Saca las igualdades que van dentro de una frase: «como es un gas ideal, QH = … J» o «η vale 0,5».

No entiende el texto: solo reconoce un nombre de magnitud del problema seguido de un número, o una
igualdad precedida o seguida de palabras. Lo demás queda sin evaluar.
"""

from __future__ import annotations

import re
from typing import Callable

_NUMERO = (r"[-−+]?\d+(?:[.,]\d+)?(?:\s*[·x×*]\s*10\s*(?:\^\s*\(?[-−+]?\d+\)?|[⁻⁺]?[⁰¹²³⁴⁵⁶⁷⁸⁹]+)|"
           r"[eE][-+]?\d+)?")
_VERBAL = re.compile(
    rf"(?P<nombre>[^\s,;:()=]+)\s+(?:es|vale|sale|da|resulta|queda en|es de|es igual a|será|igual a)\s+"
    rf"(?:de\s+|unos?\s+)?(?P<numero>{_NUMERO})(?P<unidad>\s*[^\s,;=]*?)(?=[.;,]?(?:\s|$))", re.IGNORECASE)
_CORTE = re.compile(r"(?:(?<=[^\d])[.]|;|,(?=\s))\s*")


def _negada(texto: str, hasta: int) -> bool:
    return bool(re.search(r"\bno\b[^.,;]*$", texto[:hasta], re.IGNORECASE))


def igualdades(linea: str, es_magnitud: Callable[[str], bool], legible: Callable[[str], bool]) -> list[str]:
    """Las igualdades «nombre = …» que hay dentro de ``linea``; vacío si no se reconoce ninguna."""
    halladas = []
    for frase in (f.strip() for f in _CORTE.split(linea)):
        if "=" in frase:
            antes, resto = frase.split("=", 1)
            palabras = antes.split()
            suelta = len(palabras) >= 3 and re.fullmatch(r"[^\W\d]\w{0,7}", palabras[-1])
            if palabras and (es_magnitud(palabras[-1]) or suelta):
                candidata = f"{palabras[-1]} = {resto.strip()}"
                # las palabras de detrás de la cuenta sobran
                while not legible(candidata) and " " in candidata.split("=")[-1].strip():
                    candidata = candidata.rsplit(" ", 1)[0]
                if legible(candidata):
                    halladas.append(candidata)
            continue
        for m in _VERBAL.finditer(frase):
            if es_magnitud(m["nombre"]) and not _negada(frase, m.start("numero")):
                candidata = f"{m['nombre']} = {m['numero']}{m['unidad']}".strip()
                if not legible(candidata):
                    candidata = f"{m['nombre']} = {m['numero']}"
                halladas.append(candidata)
    return halladas
