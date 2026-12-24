# SPDX-License-Identifier: MIT
"""El segundo camino de un resultado: comparar dos cuentas distintas y, para hacer la segunda, sumar y avanzar paso a paso.

Un sello «verificado» solo vale si la segunda cuenta podía haber salido distinta. La comparación es relativa: con una tolerancia fija, un
resultado de 1e-13 cuadraría con cualquier cosa.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Sequence

from academic_core.domain.circuits.mathlab.verify import DISCREPANT, VERIFIED, Seal

_NODOS = ((0.1834346424956498, 0.3626837833783620), (0.5255324099163290, 0.3137066458778873), (0.7966664774136267, 0.2223810344533745), (0.9602898564975363, 0.1012285362903763))
#: longitud, en radios, a partir de la que un hilo ya es infinito para la doble precisión: asinh(1e16)
LEJOS = 37.5


def iguales(a: float, b: float, rel: float = 1e-9, escala: float = 0.0) -> bool:
    """¿El mismo número? ``escala``: el tamaño de lo que se ha restado para llegar a ellos, si es mayor que ellos."""
    return math.isfinite(a) and math.isfinite(b) and abs(a - b) <= rel * max(abs(a), abs(b), abs(escala))


def contraste(metodo: str, detalle: str, *pares: Sequence[float], rel: float = 1e-9) -> Seal:
    """El sello de comparar cada resultado con su segunda cuenta: ``(resultado, segunda cuenta)`` o ``(…, …, escala)``."""
    if not pares:
        raise ValueError("un contraste necesita algo que comparar")
    return Seal(VERIFIED if all(iguales(p[0], p[1], rel, p[2] if len(p) > 2 else 0.0) for p in pares) else DISCREPANT, metodo, detalle)


def integral(f: Callable[[float], float], a: float, b: float, trozos: int = 60) -> float:
    """∫ₐᵇ f por Gauss-Legendre de 8 puntos en cada trozo."""
    h = (b - a) / trozos / 2
    return math.fsum(p * h * (f(c - x * h) + f(c + x * h)) for c in (a + (2 * i + 1) * h for i in range(trozos)) for x, p in _NODOS)


def avanzar(derivada: Callable[[float, Sequence[float]], Sequence[float]], y: Sequence[float], t: float, pasos: int = 2000) -> list[float]:
    """La solución de y′ = f(t, y) en ``t``, por Runge-Kutta de orden 4."""
    y, h = list(y), t / pasos
    for i in range(pasos):
        s = i * h
        k1 = derivada(s, y)
        k2 = derivada(s + h / 2, [u + h / 2 * k for u, k in zip(y, k1, strict=True)])
        k3 = derivada(s + h / 2, [u + h / 2 * k for u, k in zip(y, k2, strict=True)])
        k4 = derivada(s + h, [u + h * k for u, k in zip(y, k3, strict=True)])
        y = [u + h / 6 * (a + 2 * b + 2 * c + d) for u, a, b, c, d in zip(y, k1, k2, k3, k4, strict=True)]
    return y


def campo_de_tramo(a: Sequence[float], b: Sequence[float], p: Sequence[float]) -> list[float]:
    """∫ dl×r/r³ en ``p`` a lo largo del tramo recto de ``a`` a ``b``, sumando elementos (Biot-Savart sin el factor μ₀I/4π)."""
    d = [y - x for x, y in zip(a, b, strict=True)]
    largo = math.hypot(*d)
    u = [x / largo for x in d]
    r = [y - x for x, y in zip(a, p, strict=True)]
    pie = sum(x * y for x, y in zip(u, r, strict=True))
    cruz = [u[1] * r[2] - u[2] * r[1], u[2] * r[0] - u[0] * r[2], u[0] * r[1] - u[1] * r[0]]
    lejos = math.hypot(*cruz)                                # distancia del punto a la recta
    if lejos == 0:
        return [0.0, 0.0, 0.0]
    # con s = pie + lejos·senh(w) los elementos se juntan donde más pesan
    suma = integral(lambda w: math.cosh(w) / math.cosh(w) ** 3 / lejos ** 2, math.asinh(-pie / lejos), math.asinh((largo - pie) / lejos))
    return [c * suma for c in cruz]


def menos_gradiente(k: float, fuentes: Sequence[tuple[float, Sequence[float]]], punto: Sequence[float]) -> tuple[list[float], float]:
    """−∇V de fuentes puntuales (V = k·q/r), midiendo cuánto cambia V al moverse un poco en cada eje; y la suma de los módulos, como escala."""
    en = [float(x) for x in punto] + [0.0] * (3 - len(punto))
    campo, tope = [0.0, 0.0, 0.0], 0.0
    for q, sitio in fuentes:
        hasta = [x - y for x, y in zip(en, [*sitio, *([0.0] * (3 - len(sitio)))], strict=True)]
        lejos = math.hypot(*hasta)
        h = 1e-3 * lejos
        for i in range(3):
            v = [k * q / math.hypot(*(x + (n * h if j == i else 0.0) for j, x in enumerate(hasta))) for n in (-2, -1, 1, 2)]
            campo[i] -= (v[0] - 8.0 * v[1] + 8.0 * v[2] - v[3]) / (12.0 * h)
        tope += abs(k * q) / lejos ** 2
    return campo, tope


__all__ = ["LEJOS", "avanzar", "campo_de_tramo", "contraste", "iguales", "integral", "menos_gradiente"]
