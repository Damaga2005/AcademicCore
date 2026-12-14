# SPDX-License-Identifier: MIT
"""Shim de compatibilidad: lineal.

Spec: MATH_LAB ML-12 (§5.1), motor lineal sobre un cuerpo (`docs/labs/MATH_LAB.md`).
Procedencia: shim de compatibilidad tras renombrar/escindir ``lineal.py``.

Incluye: Reexporta todo ``lineal`` (sin código propio); los consumidores antiguos siguen funcionando.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import lineal_sobre_cuerpo as _actual  # noqa: F401

globals().update(
    {k: v for k, v in vars(_actual).items() if not k.startswith('__')}
)
