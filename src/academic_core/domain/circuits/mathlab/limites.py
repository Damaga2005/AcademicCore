# SPDX-License-Identifier: MIT
"""Shim de compatibilidad: limites.

Spec: MATH_LAB, crecimiento en el infinito y asíntotas (`docs/labs/MATH_LAB.md`).
Procedencia: shim de compatibilidad tras renombrar/escindir ``limites.py``.

Incluye: Reexporta todo ``limites`` (sin código propio); los consumidores antiguos siguen funcionando.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import crecimiento_asintotas as _actual  # noqa: F401

globals().update(
    {k: v for k, v in vars(_actual).items() if not k.startswith('__')}
)
