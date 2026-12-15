# SPDX-License-Identifier: MIT
"""Shim de compatibilidad: polynomials.

Spec: MATH_LAB ML-1, polinomios en una variable (§8.2 A) (`docs/labs/MATH_LAB.md`).
Procedencia: shim de compatibilidad tras renombrar/escindir ``polynomials.py``.

Incluye: Reexporta todo ``polynomials`` (sin código propio); los consumidores antiguos siguen funcionando.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import polinomios_una_variable as _actual  # noqa: F401

globals().update(
    {k: v for k, v in vars(_actual).items() if not k.startswith('__')}
)
