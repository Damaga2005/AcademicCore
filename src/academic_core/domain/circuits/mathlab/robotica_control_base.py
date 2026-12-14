# SPDX-License-Identifier: MIT
"""Helpers compartidos de ``robotica_control``.

Spec: MATH_LAB §17, robótica y control discreto (`docs/labs/MATH_LAB.md`).
Incluye: Helpers compartidos: _error.

Procedencia: escisión por tema de ``robotica_control.py`` (§17); el código se mueve
sin cambios. El módulo original queda como shim de compatibilidad.
"""

from __future__ import annotations

from academic_core.errors import ValidationError


def _error(codigo: str, mensaje: str) -> ValidationError:
    return ValidationError(f"{codigo}: {mensaje}")
