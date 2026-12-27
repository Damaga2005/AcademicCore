# SPDX-License-Identifier: MIT
"""Entrada de aplicación para reconocer diagramas físicos dibujados en imagen."""

from __future__ import annotations

from academic_core.infrastructure import physics_foto_figura as PF


def leer_figura_fisica(datos: bytes) -> PF.FiguraFisica:
    """Reconoce plano inclinado, polea/Atwood, bloque con fuerzas, tiro parabólico, muelle o cargas puntuales."""
    return PF.leer_figura_imagen(datos)


__all__ = ["leer_figura_fisica"]
