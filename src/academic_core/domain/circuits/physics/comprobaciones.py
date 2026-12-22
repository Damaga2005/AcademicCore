# SPDX-License-Identifier: MIT
"""Sello honesto: «verificado» solo si una comprobación independiente cuadra.

Las operaciones cuyos métodos aparecen aquí declaraban el sello sin comparar nada. Ahora:
la comprobación cuadra → VERIFIED; no cuadra → DISCREPANT; no se puede evaluar con estos
datos (o no existe) → NUMERIC_ONLY.
"""

from __future__ import annotations

from typing import Any

from academic_core.domain.circuits.mathlab.verify import DISCREPANT, NUMERIC_ONLY, VERIFIED, Seal
from academic_core.domain.circuits.physics import comprobaciones_ondas, comprobaciones_campos
from academic_core.domain.circuits.physics import comprobaciones_restantes

COMPROBACIONES = {**comprobaciones_campos.CAMPOS, **comprobaciones_ondas.ONDAS,
                  **comprobaciones_restantes.RESTANTES}

#: métodos que declaraban VERIFIED y para los que no hay segundo camino escrito
SIN_SEGUNDO_CAMINO = frozenset({
    "perdues.radar_pulsat",
    "ferromagnetisme.nucli_ferro",
    "superconductor.diamagnetisme_perfecte",
})


def revisar(sello: Seal, entrada: dict[str, Any], valores: dict[str, Any]) -> Seal:
    """El sello que corresponde de verdad al resultado."""
    if sello is None or sello.verdict != VERIFIED:
        return sello
    metodo = sello.method
    if metodo in SIN_SEGUNDO_CAMINO:
        return Seal(NUMERIC_ONLY, metodo, f"sin segundo camino · {sello.detail}")
    comprobar = COMPROBACIONES.get(metodo)
    if comprobar is None:
        return sello
    try:
        cuadra = comprobar(entrada, valores)
    except (KeyError, TypeError, ValueError, ArithmeticError, StopIteration, IndexError):
        return Seal(NUMERIC_ONLY, metodo, f"comprobación no aplicable a estos datos · {sello.detail}")
    return Seal(VERIFIED if cuadra else DISCREPANT, metodo, sello.detail)
