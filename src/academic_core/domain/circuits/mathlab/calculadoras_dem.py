# SPDX-License-Identifier: MIT
"""Shim de compatibilidad: calculadoras_dem.

Spec: MATH_LAB (§4.8, §15.2.7), demostraciones asistidas (`docs/labs/MATH_LAB.md`).
Procedencia: shim de compatibilidad tras renombrar/escindir ``calculadoras_dem.py``.

Incluye: Reexporta todo ``calculadoras_dem`` (sin código propio); los consumidores antiguos siguen funcionando.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import calculadoras_demostraciones as _actual  # noqa: F401

globals().update(
    {k: v for k, v in vars(_actual).items() if not k.startswith('__')}
)
