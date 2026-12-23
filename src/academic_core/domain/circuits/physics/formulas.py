# SPDX-License-Identifier: MIT
"""Catálogo de fórmulas de Física: una entrada por operación, categorizada y filtrable.

La categoría es el bloque temático (:data:`BLOQUES_FISICA`) y el área la que asigna
``inventario.phy_de_operacion``. Las fórmulas están escritas a mano a partir del código de
cada operación; se comprueba que compilan, no que sean la única forma correcta.
"""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass
from functools import lru_cache

from academic_core.domain.circuits.physics.nombres_operaciones import NOMBRES
from academic_core.domain.circuits.physics import (
    formulas_electricidad,
    formulas_examenes_metrologia,
    formulas_maxwell_ondas,
    formulas_mecanica,
    formulas_moderna,
    formulas_optica,
    formulas_termo_fluidos,
)
from academic_core.domain.circuits.physics.bloques import BLOQUES_FISICA
from academic_core.domain.circuits.physics.inventario import phy_de_operacion

FORMULAS: dict[str, tuple[str, ...]] = {
    **formulas_mecanica.FORMULAS,
    **formulas_termo_fluidos.FORMULAS,
    **formulas_electricidad.FORMULAS,
    **formulas_maxwell_ondas.FORMULAS,
    **formulas_optica.FORMULAS,
    **formulas_moderna.FORMULAS,
    **formulas_examenes_metrologia.FORMULAS,
}


@dataclass(frozen=True)
class EntradaFormula:
    operacion: str
    nombre: str
    bloque: str
    area: str
    latex: tuple[str, ...]


def nombre_legible(operacion: str) -> str:
    """Nombre en castellano; el identificador en claro si la operación no estuviera en la tabla."""
    if operacion in NOMBRES:
        return NOMBRES[operacion]
    nombre = operacion.removeprefix("calculadora_").replace("_", " ")
    return nombre[:1].upper() + nombre[1:]


def _plano(texto: str) -> str:
    """Minúsculas y sin tildes, para buscar."""
    return "".join(c for c in unicodedata.normalize("NFKD", texto.casefold())
                   if not unicodedata.combining(c))


@lru_cache(maxsize=1)
def catalogo() -> tuple[EntradaFormula, ...]:
    return tuple(
        EntradaFormula(op, nombre_legible(op), bloque, phy_de_operacion(op), FORMULAS[op])
        for bloque, ops in BLOQUES_FISICA
        for op in ops
    )


@lru_cache(maxsize=1)
def _indice() -> tuple[tuple[EntradaFormula, str], ...]:
    return tuple(
        (e, _plano(" ".join((e.operacion, e.nombre, e.bloque, e.area, *e.latex))))
        for e in catalogo()
    )


def bloques() -> tuple[str, ...]:
    return tuple(b for b, _ops in BLOQUES_FISICA)


def areas() -> tuple[str, ...]:
    return tuple(sorted({e.area for e in catalogo()}))


def filtrar(texto: str = "", bloque: str = "", area: str = "") -> tuple[EntradaFormula, ...]:
    """Fórmulas que cumplen todos los filtros; cada palabra de ``texto`` debe aparecer."""
    palabras = _plano(texto).split()
    return tuple(
        e for e, plano in _indice()
        if (not bloque or e.bloque == bloque)
        and (not area or e.area == area)
        and all(p in plano for p in palabras)
    )
