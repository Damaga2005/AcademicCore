# SPDX-License-Identifier: MIT
"""Muestras canónicas para la auditoría y certificación de PHYSICS_LAB."""

from __future__ import annotations

import math
from typing import Any

MUESTRAS: dict[str, dict[str, Any]] = {
    "analisis_datos_discretos_1d": {
        "t": [0.0, 1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0],
        "x": [0.0, 0.02, 0.13, 0.45, 1.1, 2.1, 3.6, 5.7, 8.5, 12.0, 17.0],
    },
    "integrar_aceleracion_1d": {
        "tipo": "lineal",
        "alpha": 0.10,
        "v0": 0.0,
        "x0": 0.0,
        "t": 4.0,
    },
    "componentes_intrinsecas": {
        "v": [1.0, 3.0, 0.0],
        "a": [-1.0, 1.0, 0.0],
    },
    "movimiento_relativo_rotatorio": {
        "r_prime": [5.0, 0.0, 0.0],
        "v_rel": [0.0, 0.0, 0.0],
        "a_rel": [0.0, 0.0, 0.0],
        "omega": [0.0, 0.0, 2.0],
        "alpha": [0.0, 0.0, 0.0],
    },
    "cinematica_polar": {
        "r": 4.0,
        "phi": math.pi / 2.0,
        "dr_dt": -6.0,
        "dphi_dt": -2.0,
    },
    "leyes_newton": {
        "m": 2.0,
        "fuerzas": [[10.0, 0.0, 0.0], [-2.0, 5.0, 0.0]],
    },
    "gravedad_efectiva": {
        "h": 10000.0,
        "g0": 9.81,
    },
    "cuna_sin_rozamiento": {
        "alpha_grados": 30.0,
        "m": 2.0,
        "g": 9.81,
    },
    "friccion_viscosa_1d": {
        "m": 1.0,
        "b": 0.10,
        "v0": 10.0,
        "t": 10.0,
    },
    "impulso_y_momento_lineal": {
        "m": 2.0,
        "v_inicial": [1.0, 0.0, 0.0],
        "v_final": [5.0, 0.0, 0.0],
        "delta_t": 0.5,
    },
    "momento_cinetico_particula": {
        "m": 2.0,
        "r": [-2.2, 3.0, 0.0],
        "v": [1.2, -1.0, 0.0],
    },
    "momento_fuerza_y_fuerzas_centrales": {
        "m": 1.0,
        "r": [2.0, 0.0, 0.0],
        "v": [0.0, 3.0, 0.0],
        "F": [-5.0, 0.0, 0.0],
    },
    "rotacion_radio_variable": {
        "m": 3.0,
        "R1": 1.0,
        "R2": 0.5,
        "omega1": 3.1415926535,
    },
    "trabajo_y_potencia": {
        "modo": "trayectoria_cuadratica",
        "m": 0.50,
        "cx2": 1.0, "cx1": 3.0,
        "cy2": 2.0, "cy1": 0.0,
        "t1": 0.0, "t2": 2.0,
    },
    "trabajo_circulacion_poligonal": {
        "c": 2.0,
        "a": 1.5,
    },
    "analisis_pozo_potencial_1d": {
        "tipo": "racional_upc",
        "m": 0.020,
        "E": -0.98,
    },
    "oscilador_armonico_simple": {
        "m": 0.300,
        "v0": 0.808,
        "a0": 6.53,
    },
    "oscilador_amortiguado": {
        "m": 0.20,
        "k": 5.0,
        "b": 0.80,
    },
    "oscilador_forzado_estacionario": {
        "m": 1.0,
        "k": 169.0,
        "b": 1.0,
        "F0": 2.0,
        "omega": 13.0,
    },
    "propagacion_errores": {
        "operacion": "producto",
        "a": 10.0, "delta_a": 0.1,
        "b": 5.0, "delta_b": 0.1,
    },
    "estadistica_experimental": {
        "muestras": [0.02, 0.11, 0.32, 0.65, 1.00, 1.50, 2.10, 2.80, 3.50],
    },
}


def audita_laboratorio_fisica() -> dict[str, Any]:
    """Ejecuta todas las operaciones con sus muestras canónicas y valida integridad."""
    from academic_core.domain.engineering.physics.calculadoras import OPERACIONES, calcular

    total = len(OPERACIONES)
    comprobadas = 0
    fallos = []

    for op, muestra in MUESTRAS.items():
        if op not in OPERACIONES:
            fallos.append(f"{op}: no está registrada en OPERACIONES")
            continue
        try:
            res = calcular({"operacion": op, "entrada": muestra})
            if not res.ok:
                fallos.append(f"{op}: veredicto no verificado ({res.sello.as_text()})")
            else:
                comprobadas += 1
        except Exception as exc:
            fallos.append(f"{op}: excepción inesperada {exc}")

    sin_muestra = [op for op in OPERACIONES if op not in MUESTRAS]

    return {
        "total_operaciones": total,
        "comprobadas": comprobadas,
        "sin_muestra": sin_muestra,
        "fallos": fallos,
        "certifica": comprobadas == total and not fallos,
    }
