# SPDX-License-Identifier: MIT
"""Shim de compatibilidad: compleja.

Spec: MATH_LAB §17, variable compleja (`docs/labs/MATH_LAB.md`).
Procedencia: shim de compatibilidad tras renombrar/escindir ``compleja.py``.

Incluye: Reexporta todo ``compleja`` (sin código propio); los consumidores antiguos siguen funcionando.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import analisis_complejo as _actual  # noqa: F401

globals().update(
    {k: v for k, v in vars(_actual).items() if not k.startswith('__')}
)
