# SPDX-License-Identifier: MIT
"""Shim de compatibilidad: calculadoras_ml23.

Spec: MATH_LAB, auditoría 2026-10-17, calculadoras elementales de §8.2 (`docs/labs/MATH_LAB.md`).
Incluye: Reexporta todo ``calculadoras_elemental`` (sin código propio).

Renombrado a :mod:`calculadoras_elemental` (nombre por tema, regla de organización
de AGENTS.md); la procedencia auditoría 2026-10-17 queda en este docstring y en el
del módulo nuevo. Importar este módulo sigue registrando las mismas
operaciones en el contrato, porque importa el módulo renombrado.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import calculadoras_elemental as _actual  # noqa: F401
from academic_core.domain.circuits.mathlab.calculadoras_elemental import *
