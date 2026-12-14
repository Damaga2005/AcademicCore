# SPDX-License-Identifier: MIT
"""Shim de compatibilidad: limites_metodos.

Spec: MATH_LAB ML-2/ML-0, resolución de límites paso a paso (`docs/labs/MATH_LAB.md`).
Procedencia: shim de compatibilidad tras renombrar/escindir ``limites_metodos.py``.

Incluye: Reexporta todo ``limites_metodos`` (sin código propio); los consumidores antiguos siguen funcionando.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import procedimiento_limites as _actual  # noqa: F401
from academic_core.domain.circuits.mathlab.procedimiento_limites import *  # noqa: F401,F403

globals().update(
    {k: v for k, v in vars(_actual).items() if not k.startswith('__')}
)
