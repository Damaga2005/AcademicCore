# SPDX-License-Identifier: MIT
"""PHYSICS_LAB: helpers de graficas cientificas (oleada 3, §9.15).

Construyen el `Graph`/`Serie` del contrato de MathLab desde datos
calculados por las operaciones: muestreo de funciones con filtrado de
no-finitos y descripcion accesible obligatoria (el texto alternativo
que consume la UI y `como_texto`).
"""

from __future__ import annotations

import math
from collections.abc import Callable, Iterable, Sequence

from academic_core.domain.circuits.mathlab.contract import Graph, Serie


def serie_xy(nombre: str, xs: Sequence[float], ys: Sequence[float]) -> Serie:
    return Serie(name=nombre, xs=tuple(float(x) for x in xs), ys=tuple(float(y) for y in ys))


def grafica_xy(
    series: Iterable[Serie], x_label: str, y_label: str, description: str
) -> Graph:
    return Graph(
        series=tuple(series), x_label=x_label, y_label=y_label,
        description=description,
    )


def muestrear(
    funcion: Callable[[float], float], x0: float, x1: float, n: int = 101
) -> tuple[tuple[float, ...], tuple[float, ...]]:
    """Muestrea `funcion` en n puntos de [x0, x1], descartando no-finitos."""
    if n < 2:
        raise ValueError("muestrear requiere n >= 2")
    xs: list[float] = []
    ys: list[float] = []
    for i in range(n):
        x = x0 + (x1 - x0) * i / (n - 1)
        try:
            y = float(funcion(x))
        except (ValueError, ZeroDivisionError, OverflowError):
            continue
        if math.isfinite(x) and math.isfinite(y):
            xs.append(float(x))
            ys.append(y)
    return tuple(xs), tuple(ys)