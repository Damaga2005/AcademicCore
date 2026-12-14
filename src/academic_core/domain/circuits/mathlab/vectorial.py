# SPDX-License-Identifier: MIT
"""Shim de compatibilidad: vectorial.

Spec: MATH_LAB ML-7 (`docs/labs/MATH_LAB.md`).
Procedencia: shim de compatibilidad tras renombrar/escindir ``vectorial.py``.

Incluye: Reexporta todo ``vectorial`` (sin código propio); los consumidores antiguos siguen funcionando.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import vectorial_base as _vectorial_base
from academic_core.domain.circuits.mathlab import (
    vectorial_cuadricas as _vectorial_cuadricas,
)
from academic_core.domain.circuits.mathlab import vectorial_curvas as _vectorial_curvas
from academic_core.domain.circuits.mathlab import (
    vectorial_potencial as _vectorial_potencial,
)
from academic_core.domain.circuits.mathlab import (
    vectorial_superficies as _vectorial_superficies,
)
from academic_core.domain.circuits.mathlab import (
    vectorial_teoremas as _vectorial_teoremas,
)

_SUBMODULOS = (_vectorial_base, _vectorial_potencial, _vectorial_curvas, _vectorial_superficies, _vectorial_teoremas, _vectorial_cuadricas)

for _modulo in _SUBMODULOS:
    globals().update({k: v for k, v in vars(_modulo).items() if not k.startswith('__')})
del _modulo
