# SPDX-License-Identifier: MIT
"""Shim de compatibilidad: integer.

Spec: MATH_LAB ML-1 (`docs/labs/MATH_LAB.md`).
Procedencia: shim de compatibilidad tras renombrar/escindir ``integer.py``.

Incluye: Reexporta todo ``integer`` (sin código propio); los consumidores antiguos siguen funcionando.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import aritmetica_entera as _actual  # noqa: F401

globals().update({k: v for k, v in vars(_actual).items() if not k.startswith('__')})
