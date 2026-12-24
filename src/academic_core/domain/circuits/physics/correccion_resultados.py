# SPDX-License-Identifier: MIT
"""Los resultados de una operación como lista de magnitudes sueltas que el alumno puede escribir."""

from __future__ import annotations

import math
import re
from typing import Any

#: elementos como mucho de una lista o vector que se piden uno a uno
MAX_COMPONENTES = 6
_SUFIJO_UNIDAD = re.compile(r"_(?:[a-zµ]?(?:m|s|j|w|a|v|n|c|pa|hz|k|t|h|f|ev|ohm|rad|deg)|porcentaje|porcentatge|"
                            r"percentatge|grados|radianes|kelvin)$", re.IGNORECASE)


def aplanar(valores: dict[str, Any], unidades: dict[str, str]) -> list[tuple[str, float, str]]:
    """(nombre, valor, unidad) de cada número; un vector da «_x», «_y», «_z» y una lista «_1», «_2»…"""
    salida: list[tuple[str, float, str]] = []

    def anade(nombre: str, v: Any, unidad: str, nivel: int) -> None:
        if isinstance(v, bool) or v is None:
            return
        if isinstance(v, (int, float)):
            if math.isfinite(v):
                salida.append((nombre, float(v), unidad))
        elif isinstance(v, dict) and nivel < 2:
            for i, (k, x) in enumerate(v.items(), 1):
                # una clave con puntos o signos no se puede escribir: se numera
                sufijo = k if re.fullmatch(r"\w+", str(k)) else i
                anade(f"{nombre}_{sufijo}", x, "", nivel + 1)
        elif isinstance(v, (list, tuple)) and 0 < len(v) <= MAX_COMPONENTES and nivel < 2:
            sufijos = "xyz" if len(v) == 3 else [str(i) for i in range(1, len(v) + 1)]
            for sufijo, x in zip(sufijos, v):
                anade(f"{nombre}_{sufijo}", x, unidad, nivel + 1)

    for clave, v in valores.items():
        anade(clave, v, unidades[clave] if clave in unidades else "", 0)
    return salida


def extremos(valores: dict[str, Any], unidades: dict[str, str]) -> list[tuple[str, float, str]]:
    """Máximo y mínimo de cada serie larga, para las operaciones que solo devuelven series."""
    salida = []
    for clave, v in valores.items():
        if (isinstance(v, (list, tuple)) and len(v) > MAX_COMPONENTES
                and all(isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) for x in v)):
            unidad = unidades[clave] if clave in unidades else ""
            salida += [(f"{clave}_max", float(max(v)), unidad), (f"{clave}_min", float(min(v)), unidad)]
    return salida


def pedidas(sueltas: list[tuple[str, float, str]], entrada: dict[str, Any]) -> list[tuple[str, float, str]]:
    """Las que tiene sentido pedir: sin ceros, sin datos repetidos y sin la misma en otra unidad."""
    datos = [float(v) for v in entrada.values() if isinstance(v, (int, float)) and not isinstance(v, bool)]
    bases: dict[str, float] = {}
    valores: set[tuple[float, str]] = set()
    salida = []
    for nombre, v, unidad in sueltas:
        if v == 0.0 or any(math.isclose(v, d, rel_tol=1e-12) for d in datos
                           if nombre.lower().endswith(("_kelvin", "_k"))):
            continue
        base = _SUFIJO_UNIDAD.sub("", nombre)
        if base != nombre and base in bases:
            continue
        clave = (float(f"{abs(v):.12g}"), nombre.rsplit("_", 1)[-1])
        if clave in valores:
            continue
        bases.setdefault(base, v)
        valores.add(clave)
        salida.append((nombre, v, unidad))
    return salida
