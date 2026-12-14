# SPDX-License-Identifier: MIT
"""Shim de compatibilidad: diferenciabilidad.

Spec: MATH_LAB, continuidad y diferenciabilidad en R y Rn (`docs/labs/MATH_LAB.md`).
Procedencia: shim de compatibilidad tras renombrar/escindir ``diferenciabilidad.py``.

Incluye: Reexporta todo ``diferenciabilidad`` (sin código propio); los consumidores antiguos siguen funcionando.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import estudio_diferenciabilidad as _actual  # noqa: F401

globals().update(
    {k: v for k, v in vars(_actual).items() if not k.startswith('__')}
)
