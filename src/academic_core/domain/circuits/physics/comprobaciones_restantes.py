# SPDX-License-Identifier: MIT
"""Comprobaciones independientes: dinámica, metrología y geometrías varias."""

from __future__ import annotations

import math

from academic_core.domain.circuits.physics.comprobaciones_base import cerca


def newton(e, v):
    m, f, a = v["m"], v["fuerza_resultante"], v["aceleracion"]
    return (all(cerca(fi, m * ai, ab=1e-12) for fi, ai in zip(f, a))
            and cerca(v["fuerza_modulo"], math.sqrt(sum(x * x for x in f)), ab=1e-12))


def _parciales(f, a, b):
    ha, hb = 1e-6 * max(abs(a), 1.0), 1e-6 * max(abs(b), 1.0)
    return ((f(a + ha, b) - f(a - ha, b)) / (2 * ha), (f(a, b + hb) - f(a, b - hb)) / (2 * hb))


_OPERACIONES = {
    "suma": lambda a, b: a + b,
    "resta": lambda a, b: a - b,
    "producto": lambda a, b: a * b,
    "cociente": lambda a, b: a / b,
}


def propagacion(e, v):
    f = _OPERACIONES[str(e["operacion"]).lower()]
    a, b = float(e["a"]), float(e["b"])
    fa, fb = _parciales(f, a, b)
    da, db = float(e["delta_a"]), float(e["delta_b"])
    return (cerca(v["resultado"], f(a, b), ab=1e-12)
            and cerca(v["incertidumbre_absoluta"], abs(fa) * da + abs(fb) * db, 1e-5, 1e-12))


def propagacion_potencia(e, v):
    a, n, da = float(e["a"]), float(e["n"]), float(e["delta_a"])
    h = 1e-6 * max(abs(a), 1e-3)
    derivada = ((a + h) ** n - (a - h) ** n) / (2 * h) if n else 0.0
    return cerca(v["incertidumbre_absoluta"], abs(derivada) * da, 1e-5, 1e-12)


RESTANTES = {
    "consistencia_dimensional": newton,
    "doble_criterio_desfavorable_y_gaussiano": propagacion,
    "derivada_potencia_analitica": propagacion_potencia,
}
