# SPDX-License-Identifier: MIT
"""Shim de compatibilidad: series.

Spec: MATH_LAB T-19, Taylor y Maclaurin (`docs/labs/MATH_LAB.md`).
Procedencia: shim de compatibilidad tras renombrar/escindir ``series.py``.

Incluye: Reexporta todo ``series`` (sin código propio); los consumidores antiguos siguen funcionando.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import taylor_maclaurin as _actual  # noqa: F401

globals().update(
    {k: v for k, v in vars(_actual).items() if not k.startswith('__')}
)
