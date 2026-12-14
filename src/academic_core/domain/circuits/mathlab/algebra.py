# SPDX-License-Identifier: MIT
"""Shim de compatibilidad: algebra.

Spec: MATH_LAB ML-3, álgebra lineal exacta (`docs/labs/MATH_LAB.md`).
Procedencia: shim de compatibilidad tras renombrar/escindir ``algebra.py``.

Incluye: Reexporta todo ``algebra`` (sin código propio); los consumidores antiguos siguen funcionando.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import algebra_lineal as _actual  # noqa: F401
from academic_core.domain.circuits.mathlab.algebra_lineal import *  # noqa: F401,F403

globals().update(
    {k: v for k, v in vars(_actual).items() if not k.startswith('__')}
)
