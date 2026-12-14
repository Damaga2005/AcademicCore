# SPDX-License-Identifier: MIT
"""Shim de compatibilidad: diferencial.

Spec: MATH_LAB M-06 (caps. 2-4), cálculo vectorial en Rn (`docs/labs/MATH_LAB.md`).
Procedencia: shim de compatibilidad tras renombrar/escindir ``diferencial.py``.

Incluye: Reexporta todo ``diferencial`` (sin código propio); los consumidores antiguos siguen funcionando.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import geometria_local_rn as _actual  # noqa: F401

globals().update(
    {k: v for k, v in vars(_actual).items() if not k.startswith('__')}
)
