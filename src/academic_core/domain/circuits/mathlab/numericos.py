# SPDX-License-Identifier: MIT
"""Shim de compatibilidad: numericos.

Spec: MATH_LAB ML-4 (`docs/labs/MATH_LAB.md`).
Procedencia: shim de compatibilidad tras renombrar/escindir ``numericos.py``.

Incluye: Reexporta todo ``numericos`` (sin código propio); los consumidores antiguos siguen funcionando.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import (
    numericos_ajustes as _numericos_ajustes,
)
from academic_core.domain.circuits.mathlab import numericos_base as _numericos_base
from academic_core.domain.circuits.mathlab import numericos_edo as _numericos_edo
from academic_core.domain.circuits.mathlab import (
    numericos_interpolacion as _numericos_interpolacion,
)
from academic_core.domain.circuits.mathlab import (
    numericos_lambert_lu as _numericos_lambert_lu,
)
from academic_core.domain.circuits.mathlab import numericos_raices as _numericos_raices

_SUBMODULOS = (_numericos_base, _numericos_raices, _numericos_lambert_lu, _numericos_interpolacion, _numericos_ajustes, _numericos_edo)

for _modulo in _SUBMODULOS:
    globals().update({k: v for k, v in vars(_modulo).items() if not k.startswith('__')})
del _modulo
