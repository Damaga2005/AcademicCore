# SPDX-License-Identifier: MIT
"""Shim de compatibilidad: calculadoras_ml28.

Spec: MATH_LAB ML-28 (`docs/labs/MATH_LAB.md`).
Procedencia: shim de compatibilidad tras renombrar/escindir ``calculadoras_ml28.py``.

Incluye: Reexporta todo ``calculadoras_ml28`` (sin código propio); los consumidores antiguos siguen funcionando.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import calculadoras_grupos as _actual  # noqa: F401
from academic_core.domain.circuits.mathlab.calculadoras_grupos import *
