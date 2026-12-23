# SPDX-License-Identifier: MIT
"""Qué datos mueven cada resultado, preguntándoselo al motor.

Se cambia un dato cada vez, se vuelve a calcular y se mira qué resultados cambian. No se lee código ni se
supone nada: vale para la rama que el motor ejecuta con esos datos. No ve una dependencia que no se note al
cambiar el dato (una saturación, un redondeo a entero).
"""

from __future__ import annotations

import copy
import math
import time
from typing import Any

from academic_core.domain.circuits.physics import correccion_resultados as resultados
from academic_core.domain.circuits.physics.calculadoras import calcular
from academic_core.errors import AcademicCoreError

#: piezas de una lista o diccionario que se prueban sueltas
MAX_PIEZAS = 6
#: segundos como mucho probando datos; una operación lenta se queda con lo que dé tiempo
PRESUPUESTO_S = 2.0
_FACTORES = (1.01, 0.99, 2.0, 0.5)


def _mover(valor: Any, factor: float, indice: int = 0) -> Any:
    """El dato cambiado. En listas cada elemento cambia distinto, para que no se cancele la proporción."""
    if isinstance(valor, (bool, str)) or valor is None:
        return valor
    if isinstance(valor, int):
        nuevo = int(round(valor * factor))
        return nuevo if nuevo != valor else valor + (1 if factor > 1 else -1)
    if isinstance(valor, float):
        return valor * (1 + (factor - 1) * (1 + indice)) if valor else (factor - 1) or 0.01
    if isinstance(valor, list):
        return [_mover(x, factor, i) for i, x in enumerate(valor)]
    if isinstance(valor, dict):
        return {k: _mover(x, factor, i) for i, (k, x) in enumerate(valor.items())}
    return valor


def numericos(entrada: dict[str, Any]) -> list[str]:
    """Los datos que llevan algún número (los que se pueden cambiar)."""
    return [k for k, v in entrada.items() if _mover(v, 1.01) != v]


def _cambios(valor: Any):
    """Primero el dato entero; si es una lista o un diccionario, después una pieza cada vez."""
    for factor in _FACTORES:
        yield _mover(valor, factor)
    if isinstance(valor, (list, dict)):
        claves = range(len(valor)) if isinstance(valor, list) else list(valor)
        for k in list(claves)[:MAX_PIEZAS]:
            for factor in (1.01, 2.0, -1.0):
                copia = copy.deepcopy(valor)
                copia[k] = _mover(copia[k], factor) if factor > 0 or not isinstance(copia[k], (int, float)) else -copia[k]
                yield copia


def aplanados(valores: dict[str, Any], unidades: dict[str, str]) -> dict[str, float]:
    sueltas = resultados.aplanar(valores, unidades) + resultados.extremos(valores, unidades)
    return {nombre: v for nombre, v, _ in sueltas}


def dependencias(operacion: str, entrada: dict[str, Any]) -> dict[str, set[str]]:
    """resultado (nombre aplanado) → datos que lo cambian."""
    base = calcular({"operacion": operacion, "entrada": copy.deepcopy(entrada)})
    antes = aplanados(base.valores, base.unidades)
    salida: dict[str, set[str]] = {}
    limite = time.monotonic() + PRESUPUESTO_S
    for dato in numericos(entrada):
        for nuevo_valor in _cambios(entrada[dato]):
            if time.monotonic() > limite:
                return salida
            if nuevo_valor == entrada[dato]:
                continue
            otra = copy.deepcopy(entrada)
            otra[dato] = nuevo_valor
            try:
                nuevo = calcular({"operacion": operacion, "entrada": otra})
            except (AcademicCoreError, ArithmeticError, ValueError, TypeError, KeyError, IndexError):
                continue  # el motor no admite ese cambio: se prueba otro
            ahora = aplanados(nuevo.valores, nuevo.unidades)
            cambian = [r for r, v in ahora.items()
                       if r in antes and not math.isclose(v, antes[r], rel_tol=1e-7, abs_tol=0.0)
                       and abs(v - antes[r]) > 1e-300]
            for r in cambian:
                salida.setdefault(r, set()).add(dato)
            if cambian and len(cambian) == len(antes):
                break  # ya no puede aparecer nada nuevo
    return salida
