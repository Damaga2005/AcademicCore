# SPDX-License-Identifier: MIT
"""CI-7 ola 41 (§8.9.3): el enlace esquema → traza, sin Qt.

* :func:`sondas_de_red`: las claves de sonda cuya red (nodo +) es ``red``,
  ordenadas. Una sonda diferencial cuenta por su nodo +, como en la ola 39.
* :func:`indice_de_curva`: el índice de la **primera** curva cuyo nombre es una
  de esas claves (o el de su tramo indefinido «… (X)» de una entrada lógica), o
  ``None``. Solo se resalta una curva por gráfica (``PlotWidget`` resalta una).
"""

from __future__ import annotations


def sondas_de_red(redes_por_sonda: dict, red) -> tuple:
    if red is None:
        return ()
    return tuple(sorted(k for k, r in redes_por_sonda.items() if r == red))


def indice_de_curva(nombres, claves):
    claves = set(claves)
    for i, n in enumerate(nombres):
        base = n[:-4] if isinstance(n, str) and n.endswith(" (X)") else n
        if base in claves:
            return i
    return None


__all__ = ["indice_de_curva", "sondas_de_red"]
