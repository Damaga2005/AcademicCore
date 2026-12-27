# SPDX-License-Identifier: MIT
"""Capa de aplicación para leer figuras geométricas y matrices matemáticas desde foto o captura."""

from __future__ import annotations

from academic_core.infrastructure import math_foto_figura as MF


def leer_figura_matematica(datos: bytes) -> MF.FiguraMatematica:
    """Devuelve la figura/matriz reconocida y su entrada lista para ``math_solver.solve``."""
    return MF.leer_figura_imagen(datos)


__all__ = ["leer_figura_matematica"]
