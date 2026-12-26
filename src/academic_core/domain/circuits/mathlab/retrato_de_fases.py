# SPDX-License-Identifier: MIT
"""Las curvas del plano de fases de x′ = A·x que caben cerca del origen, hacia delante y hacia atrás en el tiempo."""

from __future__ import annotations

import math
from collections.abc import Callable

LADO = 3.0                                                  # se dibuja el cuadrado |x| ≤ 3, |y| ≤ 3, con las salidas en la circunferencia de radio 1
_PASOS = 400


def curvas(flujo: Callable[[float], list[list[float]]], tamano: float, salidas: int = 8) -> list[list[tuple[float, float]]]:
    """``flujo(t)`` es e^(At) en números y ``tamano``, el mayor número de A: con él se escoge el paso."""
    paso = 0.05 / tamano if tamano else 1.0
    adelante, atras = flujo(paso), flujo(-paso)

    def sigue(p: tuple[float, float], M: list[list[float]]) -> list[tuple[float, float]]:
        out = []
        for _ in range(_PASOS):
            q = (M[0][0] * p[0] + M[0][1] * p[1], M[1][0] * p[0] + M[1][1] * p[1])
            lejos = max(abs(q[0]), abs(q[1]))
            if lejos > LADO:                                # se corta justo en el borde
                antes = max(abs(p[0]), abs(p[1]))
                k = (LADO - antes) / (lejos - antes)
                out.append((p[0] + k * (q[0] - p[0]), p[1] + k * (q[1] - p[1])))
                break
            if q == p:
                break
            out.append(q)
            if lejos < 0.01:
                break
            p = q
        return out

    todas = []
    for k in range(salidas):
        p = (math.cos(2 * math.pi * k / salidas), math.sin(2 * math.pi * k / salidas))
        todas.append([*reversed(sigue(p, atras)), p, *sigue(p, adelante)])
    return todas


__all__ = ["LADO", "curvas"]
