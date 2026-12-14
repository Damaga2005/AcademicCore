# SPDX-License-Identifier: MIT
"""Shim de compatibilidad: distribuciones.

Spec: MATH_LAB ML-12 (`docs/labs/MATH_LAB.md`).
Procedencia: shim de compatibilidad tras renombrar/escindir ``distribuciones.py``.

Incluye: Reexporta todo ``distribuciones`` (sin código propio); los consumidores antiguos siguen funcionando.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import (
    distribuciones_base as _distribuciones_base,
)
from academic_core.domain.circuits.mathlab import (
    distribuciones_convolucion as _distribuciones_convolucion,
)
from academic_core.domain.circuits.mathlab import (
    distribuciones_criba_abstracta as _distribuciones_criba_abstracta,
)
from academic_core.domain.circuits.mathlab import (
    distribuciones_derivada_integral as _distribuciones_derivada_integral,
)
from academic_core.domain.circuits.mathlab import (
    distribuciones_lectura as _distribuciones_lectura,
)

_SUBMODULOS = (_distribuciones_base, _distribuciones_lectura, _distribuciones_derivada_integral, _distribuciones_convolucion, _distribuciones_criba_abstracta)

for _modulo in _SUBMODULOS:
    globals().update({k: v for k, v in vars(_modulo).items() if not k.startswith('__')})
del _modulo
