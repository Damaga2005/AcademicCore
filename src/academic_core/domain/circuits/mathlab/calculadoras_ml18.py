# SPDX-License-Identifier: MIT
"""Shim de compatibilidad: calculadoras_ml18.

Spec: MATH_LAB ML-18 (`docs/labs/MATH_LAB.md`).
Procedencia: shim de compatibilidad tras renombrar/escindir ``calculadoras_ml18.py``.

Incluye: Reexporta todo ``calculadoras_ml18`` (sin código propio); los consumidores antiguos siguen funcionando.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import calculadoras_deteccion as _actual  # noqa: F401
from academic_core.domain.circuits.mathlab.calculadoras_deteccion import *
