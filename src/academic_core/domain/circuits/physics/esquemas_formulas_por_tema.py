# SPDX-License-Identifier: MIT
"""Dibujos de las fórmulas por tema: la trayectoria del tiro y la gráfica velocidad-tiempo del movimiento en línea recta.

Los demás temas no llevan dibujo: no se pinta uno que no diga nada de los datos.
"""

from __future__ import annotations

import math
from typing import Any

from academic_core.domain.circuits.physics.esquemas_lienzo import AZUL, GRIS, ROJO, Ejes, Esquema, Lienzo, numero


def _dato(entrada: dict[str, Any], v: dict[str, Any], clave: str) -> list[float]:
    """El valor dado, o los hallados (puede haber dos)."""
    if entrada.get(clave) is not None:
        return [float(entrada[clave])]
    return [v[k] for k in (clave, f"{clave}_2a") if k in v]


def por_tema(entrada: dict[str, Any], v: dict[str, Any]) -> Esquema | None:
    if entrada["tema"] == "parabolico":
        return _tiro(entrada, v)
    if entrada["tema"] == "mrua":
        return _velocidad(entrada, v)
    return None


def _tiro(entrada: dict[str, Any], v: dict[str, Any]) -> Esquema | None:
    alcances, alturas = (_dato(entrada, v, k) for k in ("alcance_m", "altura_maxima_en_parabolico_m"))
    if not alcances or not alturas or len(alcances) > 1 and len(alturas) > 1 and len(alcances) != len(alturas):
        return None
    pares = [(alcances[min(i, len(alcances) - 1)], h) for i, h in enumerate(alturas)] if len(alturas) >= len(alcances) else [(r, alturas[0]) for r in alcances]
    lienzo, ejes = Lienzo(), Ejes(0.0, max(r for r, _h in pares), 0.0, 1.15 * max(h for _r, h in pares))
    ancho = max(r for r, _h in pares)
    lienzo.linea(ejes.x(0), ejes.y(0), ejes.x(ancho), ejes.y(0), GRIS)
    for color, (r, h) in zip((AZUL, ROJO), pares):
        lienzo.curva([ejes.p(r * i / 80, 4 * h * (i / 80) * (1 - i / 80)) for i in range(81)], color=color, nombre="trayectoria")
        x, y = ejes.p(r / 2, h)
        lienzo.linea(x, y, x, ejes.y(0), GRIS, trazos=True)
        lienzo.texto(x, y - 8, f"altura máxima {numero(h, 'm')}", color, ancla="middle")
    lienzo.texto(ejes.x(ancho), ejes.y(0) + 18, f"alcance {numero(ancho, 'm')}", GRIS, ancla="end")
    return lienzo.esquema("Trayectoria del tiro", "Parábola que cae a la misma altura: " + "; ".join(f"alcance {numero(r, 'm')} y altura máxima {numero(h, 'm')}" for r, h in pares) + ".",
                          "Ejes con escala horizontal y vertical independientes.")


def _velocidad(entrada: dict[str, Any], v: dict[str, Any]) -> Esquema | None:
    v0, fin, t = (_dato(entrada, v, k) for k in ("velocidad_inicial_m_s", "velocidad_final_m_s", "tiempo_s"))
    if not (len(v0) == len(fin) == len(t) == 1) or not math.isfinite(t[0]):
        return None
    lienzo, ejes = Lienzo(), Ejes(0.0, t[0], min(0.0, v0[0], fin[0]), 1.15 * max(0.0, v0[0], fin[0]) or 1.0)
    lienzo.linea(ejes.x(0), ejes.y(0), ejes.x(t[0]), ejes.y(0), GRIS)
    lienzo.linea(ejes.x(0), ejes.y(v0[0]), ejes.x(0), ejes.y(0), GRIS, trazos=True)
    lienzo.linea(ejes.x(t[0]), ejes.y(fin[0]), ejes.x(t[0]), ejes.y(0), GRIS, trazos=True)
    lienzo.curva([ejes.p(0, v0[0]), ejes.p(t[0], fin[0])], color=AZUL, nombre="velocidad")
    lienzo.texto(ejes.x(0) + 6, ejes.y(v0[0]) - 8, f"v₀ = {numero(v0[0], 'm/s')}", AZUL)
    lienzo.texto(ejes.x(t[0]), ejes.y(fin[0]) - 8, f"v = {numero(fin[0], 'm/s')}", AZUL, ancla="end")
    lienzo.texto(ejes.x(t[0]), ejes.y(0) + 18, f"t = {numero(t[0], 's')}", GRIS, ancla="end")
    return lienzo.esquema("Velocidad frente al tiempo", f"La velocidad pasa de {numero(v0[0], 'm/s')} a {numero(fin[0], 'm/s')} en {numero(t[0], 's')}; el espacio recorrido es el área bajo la recta.",
                          "Ejes con escala horizontal y vertical independientes.")
