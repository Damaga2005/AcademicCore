# SPDX-License-Identifier: MIT
"""Shim de compatibilidad: probabilidad.

Spec: MATH_LAB ML-9 (`docs/labs/MATH_LAB.md`).
Procedencia: shim de compatibilidad tras renombrar/escindir ``probabilidad.py``.

Incluye: Reexporta todo ``probabilidad`` (sin código propio); los consumidores antiguos siguen funcionando.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import (
    probabilidad_base as _probabilidad_base,
)
from academic_core.domain.circuits.mathlab import (
    probabilidad_distribuciones as _probabilidad_distribuciones,
)
from academic_core.domain.circuits.mathlab import (
    probabilidad_especiales as _probabilidad_especiales,
)
from academic_core.domain.circuits.mathlab import (
    probabilidad_intervalos as _probabilidad_intervalos,
)

_SUBMODULOS = (_probabilidad_base, _probabilidad_especiales, _probabilidad_distribuciones, _probabilidad_intervalos)

for _modulo in _SUBMODULOS:
    globals().update({k: v for k, v in vars(_modulo).items() if not k.startswith('__')})
del _modulo
