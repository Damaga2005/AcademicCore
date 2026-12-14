# SPDX-License-Identifier: MIT
"""Shim de compatibilidad: calculadoras_ml21.

Spec: MATH_LAB ML-21 (`docs/labs/MATH_LAB.md`).
Procedencia: shim de compatibilidad tras renombrar/escindir ``calculadoras_ml21.py``.

Incluye: Reexporta todo ``calculadoras_ml21`` (sin código propio); los consumidores antiguos siguen funcionando.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import calculadoras_finanzas as _actual  # noqa: F401
from academic_core.domain.circuits.mathlab.calculadoras_finanzas import *
