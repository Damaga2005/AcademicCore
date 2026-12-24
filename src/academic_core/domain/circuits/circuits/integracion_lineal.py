# SPDX-License-Identifier: MIT
"""Integrar x' = A·x + b por Runge-Kutta 4 sin recorrer los pasos uno a uno.

En un sistema lineal de coeficientes constantes un paso de RK4 es siempre la misma cuenta, x ← M·x + n. Repetirla 2ᵏ
veces es elevar al cuadrado k veces: un tiempo mil veces mayor que la constante más rápida cuesta diez cuadrados más,
y el paso puede ser lo pequeño que haga falta. Sirve de segundo camino: solo usa las ecuaciones del circuito, ninguna
solución cerrada."""

from __future__ import annotations

from decimal import Decimal

from academic_core.domain.circuits.circuits.contrato import con_precision

D0, D1 = Decimal(0), Decimal(1)


def _por(a: list, b: list) -> list:
    return [[sum((x * b[k][j] for k, x in enumerate(fila)), D0) for j in range(len(b[0]))] for fila in a]


def avanza(a: list, b: list, x0: list, t: Decimal, pasos_por_escala: int = 200) -> list:
    """x(t) desde x(0) = ``x0``. El paso es la escala más rápida de ``a`` entre ``pasos_por_escala``, o menos."""
    n = len(a)
    with con_precision():
        # x' = A·x + b es x' = G·x con un 1 añadido al estado
        g = [[*map(Decimal, a[i]), Decimal(b[i])] for i in range(n)] + [[D0] * (n + 1)]
        prisa = max(sum((abs(x) for x in fila[:n]), D0) for fila in g[:n])
        if n == 2:                                   # sin depender de las unidades del estado (V y A)
            prisa = max(abs(g[0][0]), abs(g[1][1]), abs(g[0][1] * g[1][0]).sqrt())
        veces, h = 0, Decimal(t)
        while h * prisa * pasos_por_escala > 1:
            h, veces = h / 2, veces + 1
        paso = [[D1 if i == j else D0 for j in range(n + 1)] for i in range(n + 1)]
        termino = paso
        for orden in range(1, 5):                    # 1 + hG + (hG)²/2 + (hG)³/6 + (hG)⁴/24
            termino = [[x * h / orden for x in fila] for fila in _por(termino, g)]
            paso = [[x + y for x, y in zip(f, u, strict=True)] for f, u in zip(paso, termino, strict=True)]
        for _ in range(veces):
            paso = _por(paso, paso)
        return [fila[0] for fila in _por(paso, [[Decimal(x)] for x in x0] + [[D1]])][:n]


__all__ = ["avanza"]
