# SPDX-License-Identifier: MIT
"""Shim de compatibilidad: calculadoras_ml15.

Spec: MATH_LAB ML-15 (`docs/labs/MATH_LAB.md`).
Procedencia: shim de compatibilidad tras renombrar/escindir ``calculadoras_ml15.py``.

Incluye: Reexporta todo ``calculadoras_ml15`` (sin código propio); los consumidores antiguos siguen funcionando.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import calculadoras_polarizacion as _actual  # noqa: F401
from academic_core.domain.circuits.mathlab.calculadoras_polarizacion import *
