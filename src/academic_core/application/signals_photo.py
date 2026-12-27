# SPDX-License-Identifier: MIT
"""Entrada de aplicación para reconocer gráficas de señales, espectros y secuencias discretas desde imagen."""

from __future__ import annotations

from academic_core.infrastructure import signals_foto_figura as SF


def leer_senal_imagen(datos: bytes) -> SF.SenalImagen:
    """Reconoce un pulso (rect/tri/rampa), senoidal, espectro de rayas o secuencia discreta desde imagen."""
    return SF.leer_senal_imagen(datos)


__all__ = ["leer_senal_imagen"]
