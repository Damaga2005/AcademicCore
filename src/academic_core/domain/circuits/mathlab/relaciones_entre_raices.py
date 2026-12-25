# SPDX-License-Identifier: MIT
"""Relaciones de Cardano-Vieta: la suma, el producto y las demás sumas de productos de las raíces, sin calcularlas."""

from __future__ import annotations

from fractions import Fraction

from academic_core.domain.circuits.mathlab.contrato import error
from academic_core.domain.circuits.mathlab.trace import Trace


def _todas(cs: list[Fraction]) -> list[complex]:
    """Las raíces con decimales (Durand-Kerner), solo para comprobar."""
    m = [complex(float(c / cs[-1])) for c in cs]
    n = len(m) - 1
    escala = 1 + max(abs(c) for c in m[:-1])
    z = [min(escala, 3) * complex(0.4, 0.9) ** k for k in range(n)]
    for _ in range(800):
        cambio = 0.0
        for i in range(n):
            arriba, abajo = 0j, 1 + 0j
            for c in reversed(m):
                arriba = arriba * z[i] + c
            for j in range(n):
                if j != i:
                    abajo *= z[i] - z[j]
            if not abajo:
                return []
            paso = arriba / abajo
            z[i] -= paso
            cambio = max(cambio, abs(paso))
        if cambio < 1e-13 * escala:
            return z
    return []


def calcula(cs: list[Fraction], trace: Trace) -> tuple[dict[str, str], bool]:
    """``cs`` va del término suelto hacia arriba. El segundo valor dice si las raíces con decimales lo confirman."""
    n = len(cs) - 1
    if n < 2:
        raise error("BAD_INPUT", "hace falta un polinomio de segundo grado o más")
    a = cs[-1]
    e = [(-1) ** k * cs[n - k] / a for k in range(n + 1)]
    trace.metodo("raices.vieta", "Se comparan los coeficientes con los de a·(x − r₁)·(x − r₂)…", why="al multiplicar los paréntesis salen la suma de las raíces, sus productos de dos en dos… con signos alternos")
    nombres = {1: "Suma de las raíces", n: "Producto de las raíces"} | {k: f"Suma de los productos de {'dos en dos' if k == 2 else f'{k} en {k}'}" for k in range(2, n)}
    out = {}
    for k in sorted(nombres, key=lambda k: (k not in (1, n), k)):
        signo = "-" if k % 2 else ""
        trace.regla("raices.coeficiente", f"{nombres[k]}: {signo}({cs[n - k]})/({a}) = {e[k]}")
        out[nombres[k]] = str(e[k])
    out["Suma de los cuadrados"] = str(e[1] ** 2 - 2 * e[2])
    if e[n]:
        out["Suma de los inversos"] = str(e[n - 1] / e[n])
    z = _todas(cs)
    if not z:
        return out, False
    suma, producto = sum(z), 1 + 0j
    for r in z:
        producto *= r
    cerca = lambda u, v: abs(u - float(v)) < 1e-6 * (1 + abs(float(v)))  # noqa: E731
    return out, cerca(suma, e[1]) and cerca(producto, e[n]) and cerca(sum(r * r for r in z), e[1] ** 2 - 2 * e[2])


__all__ = ["calcula"]
