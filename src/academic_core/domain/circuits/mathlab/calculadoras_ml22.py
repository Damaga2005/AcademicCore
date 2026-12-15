# SPDX-License-Identifier: MIT
"""Shim de compatibilidad: calculadoras_ml22.

Spec: MATH_LAB ML-22 (`docs/labs/MATH_LAB.md`).
Procedencia: shim de compatibilidad tras renombrar/escindir ``calculadoras_ml22.py``.

Incluye: Reexporta todo ``calculadoras_ml22`` (sin código propio); los consumidores antiguos siguen funcionando.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import calculadoras_fisica as _actual  # noqa: F401
from academic_core.domain.circuits.mathlab.calculadoras_fisica import *
