# SPDX-License-Identifier: MIT
"""Shim de compatibilidad: series_numericas.

Spec: MATH_LAB ML-2 (T11), series numéricas y de potencias (`docs/labs/MATH_LAB.md`).
Procedencia: shim de compatibilidad tras renombrar/escindir ``series_numericas.py``.

Incluye: Reexporta todo ``series_numericas`` (sin código propio); los consumidores antiguos siguen funcionando.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import convergencia_series as _actual  # noqa: F401
from academic_core.domain.circuits.mathlab.convergencia_series import *  # noqa: F401,F403

globals().update(
    {k: v for k, v in vars(_actual).items() if not k.startswith('__')}
)
