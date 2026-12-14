# SPDX-License-Identifier: MIT
"""Shim de compatibilidad: fisica.

Spec: MATH_LAB ML-22, §4.19 física auxiliar (`docs/labs/MATH_LAB.md`).
Procedencia: shim de compatibilidad tras renombrar/escindir ``fisica.py``.

Incluye: Reexporta todo ``fisica`` (sin código propio); los consumidores antiguos siguen funcionando.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import fisica_base as _fisica_base
from academic_core.domain.circuits.mathlab import (
    mecanica_estadistica as _mecanica_estadistica,
)
from academic_core.domain.circuits.mathlab import mecanica_orbital as _mecanica_orbital
from academic_core.domain.circuits.mathlab import (
    mecanica_potencial as _mecanica_potencial,
)
from academic_core.domain.circuits.mathlab import mecanica_rigida as _mecanica_rigida
from academic_core.domain.circuits.mathlab import (
    termodinamica_gases as _termodinamica_gases,
)

_SUBMODULOS = (_fisica_base, _mecanica_potencial, _mecanica_rigida, _termodinamica_gases, _mecanica_orbital, _mecanica_estadistica)

for _modulo in _SUBMODULOS:
    globals().update({k: v for k, v in vars(_modulo).items() if not k.startswith('__')})
del _modulo
