# SPDX-License-Identifier: MIT
"""Shim de compatibilidad: contract.

Spec: MATH_LAB ML-0 (`docs/labs/MATH_LAB.md`).
Procedencia: shim de compatibilidad tras renombrar/escindir ``contract.py``.

Incluye: Reexporta todo ``contract`` (sin código propio); los consumidores antiguos siguen funcionando.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import contrato as _actual  # noqa: F401

globals().update({k: v for k, v in vars(_actual).items() if not k.startswith('__')})
