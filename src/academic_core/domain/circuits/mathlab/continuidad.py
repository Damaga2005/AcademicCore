# SPDX-License-Identifier: MIT
"""Shim de compatibilidad: continuidad.

Spec: MATH_LAB, precondiciones verificadas de la regla de Barrow (`docs/labs/MATH_LAB.md`).
Procedencia: shim de compatibilidad tras renombrar/escindir ``continuidad.py``.

Incluye: Reexporta todo ``continuidad`` (sin código propio); los consumidores antiguos siguen funcionando.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import precondiciones_barrow as _actual  # noqa: F401

globals().update(
    {k: v for k, v in vars(_actual).items() if not k.startswith('__')}
)
