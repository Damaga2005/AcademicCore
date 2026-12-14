# SPDX-License-Identifier: MIT
"""Shim de compatibilidad: calculadoras_ml24.

Spec: MATH_LAB ML-24 (`docs/labs/MATH_LAB.md`).
Procedencia: shim de compatibilidad tras renombrar/escindir ``calculadoras_ml24.py``.

Incluye: Reexporta todo ``calculadoras_ml24`` (sin código propio); los consumidores antiguos siguen funcionando.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import calculadoras_cotas_sup_inf as _actual  # noqa: F401
from academic_core.domain.circuits.mathlab.calculadoras_cotas_sup_inf import *
