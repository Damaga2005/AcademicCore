# SPDX-License-Identifier: MIT
"""Shim de compatibilidad: limite.

Spec: MATH_LAB ML-2 (T3), límites (`docs/labs/MATH_LAB.md`).
Procedencia: shim de compatibilidad tras renombrar/escindir ``limite.py``.

Incluye: Reexporta todo ``limite`` (sin código propio); los consumidores antiguos siguen funcionando.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import limites_termino_principal as _actual  # noqa: F401
from academic_core.domain.circuits.mathlab.limites_termino_principal import *  # noqa: F401,F403

globals().update(
    {k: v for k, v in vars(_actual).items() if not k.startswith('__')}
)
