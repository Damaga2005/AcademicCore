# SPDX-License-Identifier: MIT
"""Explorar: mover un dato y volver a calcular, para ver cómo cambian el dibujo y los resultados."""

from __future__ import annotations

import copy

from academic_core.domain.circuits.physics import correccion_resultados as resultados
from academic_core.domain.circuits.physics import simbolos_nombres as simbolos
from academic_core.domain.circuits.physics.calculadoras import calcular
from academic_core.domain.circuits.physics.esquemas_lienzo import numero
from academic_core.domain.circuits.physics.unidades_declaradas import sin_unidad
from academic_core.errors import AcademicCoreError

#: el control va de 0 a PASOS; en CENTRO está el dato del enunciado
PASOS, CENTRO = 200, 100


def valor_en(original, posicion: int):
    """El dato en esa posición del control: de ×0,2 a ×3 (un entero, de diez menos a diez más)."""
    t = (posicion - CENTRO) / CENTRO
    if isinstance(original, int):
        v = original + round(10 * t)
        return max(v, 0) if original >= 0 else v
    if not original:
        return t  # un dato nulo no se puede escalar: entre −1 y 1
    return original * (1.0 + (2.0 * t if t > 0 else 0.8 * t))


def explorar(resultado, dato: str, posicion: int):
    """(resultado recalculado, "") o (None, motivo) si el motor no admite ese valor."""
    entrada = copy.deepcopy(resultado.entrada)
    entrada[dato] = valor_en(entrada[dato], posicion)
    try:
        return calcular({"operacion": resultado.operacion, "entrada": entrada}), ""
    except AcademicCoreError as exc:
        return None, str(exc)
    except (ArithmeticError, ValueError, TypeError, KeyError, IndexError):
        return None, "el motor no puede calcular con ese valor"


def lectura(base, nuevo, maximo: int = 4) -> list[str]:
    """Los resultados con su valor de ahora y el del enunciado; primero los que se han movido."""
    antes = {n: (v, u) for n, v, u in resultados.aplanar(base.valores, base.unidades)}
    filas = []
    for nombre, v, unidad in resultados.aplanar(nuevo.valores, nuevo.unidades):
        if nombre not in antes or nombre.startswith(("residuo", "error")):
            continue
        u = "" if unidad == "1" else unidad
        era = antes[nombre][0]
        movido = abs(v - era) > 1e-9 * max(abs(v), abs(era))
        texto = f"{simbolos.texto(sin_unidad(nombre, u))} = {numero(v, u)}" + (f" (era {numero(era, u)})" if movido else "")
        filas.append((not movido, len(filas), texto))
    return [t for _, _, t in sorted(filas)[:maximo]]
