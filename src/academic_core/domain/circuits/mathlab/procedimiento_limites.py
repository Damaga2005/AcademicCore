# SPDX-License-Identifier: MIT
"""Shim de compatibilidad: procedimiento_limites.

Spec: MATH_LAB ML-2/ML-0, resolución de límites paso a paso (`docs/labs/MATH_LAB.md`).
Procedencia: shim de compatibilidad tras renombrar/escindir ``procedimiento_limites.py``.

Incluye: Reexporta todo ``procedimiento_limites`` (sin código propio); los consumidores antiguos siguen funcionando.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import (
    limites_cero_conjugado as _limites_cero_conjugado,
)
from academic_core.domain.circuits.mathlab import (
    limites_clasificar as _limites_clasificar,
)
from academic_core.domain.circuits.mathlab import limites_completo as _limites_completo
from academic_core.domain.circuits.mathlab import (
    limites_e_lhopital_taylor as _limites_e_lhopital_taylor,
)
from academic_core.domain.circuits.mathlab import (
    limites_grados_infinitesimos as _limites_grados_infinitesimos,
)
from academic_core.domain.circuits.mathlab import (
    limites_procedimiento_base as _limites_procedimiento_base,
)

_SUBMODULOS = (_limites_procedimiento_base, _limites_clasificar, _limites_cero_conjugado, _limites_grados_infinitesimos, _limites_e_lhopital_taylor, _limites_completo)

for _modulo in _SUBMODULOS:
    globals().update({k: v for k, v in vars(_modulo).items() if not k.startswith('__')})
del _modulo
