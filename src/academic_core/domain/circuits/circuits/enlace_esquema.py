# SPDX-License-Identifier: MIT
"""CI-7 ola 41 (§8.9.3): el enlace esquema → traza, sin Qt.

* :func:`sondas_de_red`: las claves de sonda cuya red (nodo +) es ``red``,
  ordenadas. Una sonda diferencial cuenta por su nodo +, como en la ola 39.
* :func:`indice_de_curva`: el índice de la **primera** curva cuyo nombre es una
  de esas claves (o el de su tramo indefinido «… (X)» de una entrada lógica), o
  ``None``. Solo se resalta una curva por gráfica (``PlotWidget`` resalta una).
* :func:`motivo_sin_enlace` (ola 42): si la última corrida de la página de
  simulación y el circuito abierto en el **editor del proyecto** son el mismo, o
  por qué no. Falla cerrado: solo se enlazan si son el mismo proyecto y el mismo
  circuito, el editor está en la hoja de arriba (las redes de una subhoja no son
  las de la corrida) y la **netlist** que se simuló es, texto a texto, la que
  muestra el editor (una edición posterior la cambia y la corrida queda vieja).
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


def motivo_sin_enlace(corrida, editor):
    """``None`` si se pueden enlazar; si no, el motivo en una frase.

    ``corrida``: ``(proyecto, circuito, netlist)`` de la última corrida, o
    ``None`` si fue de demostración. ``editor``: ``(proyecto, circuito, ruta,
    netlist)`` de lo abierto en el editor, con ``proyecto``/``circuito`` ``None``
    si no hay nada abierto y ``ruta`` la lista de subhojas en las que se ha
    entrado."""
    if corrida is None:
        return "la última simulación no es de un circuito del proyecto (es de demostración o no hay)"
    proyecto, circuito, huella = corrida
    if editor is None or not editor[0] or not editor[1]:
        return "el editor no tiene ningún circuito abierto"
    e_proy, e_circ, ruta, e_huella = editor
    if (e_proy, e_circ) != (proyecto, circuito):
        return (f"la última simulación es de «{proyecto} · {circuito}» y el editor muestra "
                f"«{e_proy} · {e_circ}»")
    if ruta:
        return "el editor está dentro de una subhoja: sus redes no son las de la simulación"
    if huella is None or e_huella != huella:
        return "el circuito ha cambiado desde la simulación: vuelve a simular"
    return None


__all__ = ["indice_de_curva", "motivo_sin_enlace", "sondas_de_red"]
