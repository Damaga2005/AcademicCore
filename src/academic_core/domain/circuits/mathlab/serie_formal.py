# SPDX-License-Identifier: MIT
"""Shim de compatibilidad: serie_formal.

Spec: MATH_LAB T-19, coeficientes formales de Taylor (`docs/labs/MATH_LAB.md`).
Procedencia: shim de compatibilidad tras renombrar/escindir ``serie_formal.py``.

Incluye: Reexporta todo ``serie_formal`` (sin código propio); los consumidores antiguos siguen funcionando.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import coeficientes_taylor_formal as _actual  # noqa: F401

globals().update(
    {k: v for k, v in vars(_actual).items() if not k.startswith('__')}
)
