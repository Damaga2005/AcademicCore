# SPDX-License-Identifier: MIT
"""Shim de compatibilidad: divisibility.

Spec: MATH_LAB ML-1 (`docs/labs/MATH_LAB.md`).
Procedencia: shim de compatibilidad tras renombrar/escindir ``divisibility.py``.

Incluye: Reexporta todo ``divisibility`` (sin código propio); los consumidores antiguos siguen funcionando.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import divisibilidad as _actual  # noqa: F401

globals().update({k: v for k, v in vars(_actual).items() if not k.startswith('__')})
