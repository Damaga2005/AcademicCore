# SPDX-License-Identifier: MIT
"""Shim de compatibilidad: poly.

Spec: MATH_LAB ML-0, forma normal multivariante (§7 corrector por equivalencia) (`docs/labs/MATH_LAB.md`).
Procedencia: shim de compatibilidad tras renombrar/escindir ``poly.py``.

Incluye: Reexporta todo ``poly`` (sin código propio); los consumidores antiguos siguen funcionando.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import polinomios_multivariables as _actual  # noqa: F401

globals().update(
    {k: v for k, v in vars(_actual).items() if not k.startswith('__')}
)
