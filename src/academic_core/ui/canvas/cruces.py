# SPDX-License-Identifier: MIT
"""§6.9 (ola 53, opcional): dónde se cruzan cables de redes distintas, para dibujar el salto.

«Un cruce sin punto no conecta (dibujo opcional con salto)». Los cables son
ortogonales; un **cruce** es un punto donde un tramo horizontal de una red y
uno vertical de **otra** red se cortan en el **interior** de los dos. No es
cruce:

- un toque en el extremo de un tramo (una T o una esquina: ahí, si es la misma
  red, va el punto de unión; si son redes distintas, el dibujo ya es ambiguo y
  no se disfraza con un salto);
- dos tramos de la **misma** red;
- dos tramos paralelos que se solapan (eso no es un cruce, es un cable encima de
  otro).

El salto se dibuja en el tramo **horizontal**, que pasa por encima del vertical.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping

Punto = tuple[float, float]
Tramo = tuple[Punto, Punto]


def _partes(tramos: Iterable[Tramo]):
    horiz, vert = [], []
    for (x0, y0), (x1, y1) in tramos:
        if y0 == y1 and x0 != x1:
            horiz.append((min(x0, x1), max(x0, x1), y0))
        elif x0 == x1 and y0 != y1:
            vert.append((x0, min(y0, y1), max(y0, y1)))
        elif x0 != x1 and y0 != y1:
            raise ValueError(f"tramo no ortogonal: {((x0, y0), (x1, y1))}")
    return horiz, vert


def cruces(tramos_por_red: Mapping[str, Iterable[Tramo]]) -> list[tuple[Punto, str, str]]:
    """``[(punto, red_horizontal, red_vertical)]`` ordenado, sin repetir puntos de un mismo par."""
    partes = {red: _partes(t) for red, t in tramos_por_red.items()}
    # barrido por x de los verticales: cada horizontal mira solo los que caen en su rango
    verticales = sorted((x, y0, y1, red) for red, (_h, vs) in partes.items() for x, y0, y1 in vs)
    xs = [v[0] for v in verticales]
    from bisect import bisect_right
    vistos: set = set()
    out = []
    for red_h, (hs, _v) in partes.items():
        for a, b, y in hs:
            i = bisect_right(xs, a)
            while i < len(verticales) and verticales[i][0] < b:
                x, y0, y1, red_v = verticales[i]
                i += 1
                if red_v == red_h or not (y0 < y < y1):
                    continue
                clave = ((x, y), red_h, red_v)
                if clave not in vistos:
                    vistos.add(clave)
                    out.append(clave)
    out.sort()
    return out


__all__ = ["cruces"]
