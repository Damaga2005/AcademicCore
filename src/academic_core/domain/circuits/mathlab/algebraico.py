# SPDX-License-Identifier: MIT
"""Shim de compatibilidad: algebraico.

Spec: MATH_LAB, números algebraicos en torres cuadráticas (`docs/labs/MATH_LAB.md`).
Procedencia: shim de compatibilidad tras renombrar/escindir ``algebraico.py``.

Incluye: Reexporta todo ``algebraico`` (sin código propio); los consumidores antiguos siguen funcionando.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import numeros_algebraicos as _actual  # noqa: F401

globals().update(
    {k: v for k, v in vars(_actual).items() if not k.startswith('__')}
)
