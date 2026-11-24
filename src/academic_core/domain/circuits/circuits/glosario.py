# SPDX-License-Identifier: MIT
"""§17.8: los términos dobles que se admiten en la búsqueda (CI-16 B2).

Cada fila es un concepto: el término en español que usa la interfaz, el inglés y, si
hace falta, la forma corta que sale en los títulos («slew»). La búsqueda de calculadoras
y el cableado por teclado (pines de MOS y JFET) aceptan cualquiera de ellos.
"""

from __future__ import annotations

import unicodedata

TERMINOS_DOBLES: tuple[tuple[str, ...], ...] = (
    ("rizado", "ripple"),
    ("drenador", "drain"),
    ("puerta", "gate"),
    ("surtidor", "source"),
    ("velocidad de variación", "slew rate", "slew"),
)


def normaliza(texto: str) -> str:
    """En minúsculas, sin tildes y con los espacios juntos."""
    sin = "".join(ch for ch in unicodedata.normalize("NFD", texto)
                  if unicodedata.category(ch) != "Mn")
    return " ".join(sin.lower().split())


def variantes(consulta: str) -> set[str]:
    """La consulta normalizada y la misma con cada término doble cambiado por los otros."""
    salida = {normaliza(consulta)}
    for fila in TERMINOS_DOBLES:
        formas = [normaliza(f) for f in fila]
        for texto in list(salida):
            for f in formas:
                if f in texto:
                    salida |= {texto.replace(f, otra) for otra in formas}
    return salida


__all__ = ["TERMINOS_DOBLES", "normaliza", "variantes"]
