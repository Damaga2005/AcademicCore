# SPDX-License-Identifier: MIT
"""Shim de compatibilidad: latex_e01.

Spec: MATH_LAB Fase 2 (MathLab-A), LaTeX de los pasos del motor E0.1 (`docs/labs/MATH_LAB.md`).
Procedencia: shim de compatibilidad tras renombrar/escindir ``latex_e01.py``.

Incluye: Reexporta todo ``latex_e01`` (sin código propio); los consumidores antiguos siguen funcionando.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import latex_pasos_symbolic as _actual  # noqa: F401

globals().update(
    {k: v for k, v in vars(_actual).items() if not k.startswith('__')}
)
