# SPDX-License-Identifier: MIT
"""Shim de compatibilidad: laplace.

Spec: MATH_LAB ML-8 (`docs/labs/MATH_LAB.md`).
Procedencia: shim de compatibilidad tras renombrar/escindir ``laplace.py``.

Incluye: Reexporta todo ``laplace`` (sin código propio); los consumidores antiguos siguen funcionando.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import laplace_base as _laplace_base
from academic_core.domain.circuits.mathlab import laplace_directa as _laplace_directa
from academic_core.domain.circuits.mathlab import laplace_inversa as _laplace_inversa
from academic_core.domain.circuits.mathlab import (
    laplace_inversa_parcial as _laplace_inversa_parcial,
)

_SUBMODULOS = (_laplace_base, _laplace_directa, _laplace_inversa_parcial, _laplace_inversa)

for _modulo in _SUBMODULOS:
    globals().update({k: v for k, v in vars(_modulo).items() if not k.startswith('__')})
del _modulo
