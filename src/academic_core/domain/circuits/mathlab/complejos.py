# SPDX-License-Identifier: MIT
"""Shim de compatibilidad: complejos.

Spec: MATH_LAB T-15, números complejos (`docs/labs/MATH_LAB.md`).
Procedencia: shim de compatibilidad tras renombrar/escindir ``complejos.py``.

Incluye: Reexporta todo ``numeros_complejos`` (sin código propio); los consumidores antiguos siguen funcionando.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import numeros_complejos as _actual  # noqa: F401
from academic_core.domain.circuits.mathlab.numeros_complejos import *  # noqa: F401,F403

globals().update(
    {k: v for k, v in vars(_actual).items() if not k.startswith('__')}
)
