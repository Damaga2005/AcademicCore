# SPDX-License-Identifier: MIT
"""Shim de compatibilidad: campos.

Spec: MATH_LAB ML-16 (`docs/labs/MATH_LAB.md`).
Procedencia: shim de compatibilidad tras renombrar/escindir ``campos.py``.

Incluye: Reexporta todo ``campos`` (sin código propio); los consumidores antiguos siguen funcionando.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import campos_base as _campos_base
from academic_core.domain.circuits.mathlab import (
    campos_capacitancia as _campos_capacitancia,
)
from academic_core.domain.circuits.mathlab import campos_cargas as _campos_cargas
from academic_core.domain.circuits.mathlab import (
    campos_induccion_rf as _campos_induccion_rf,
)
from academic_core.domain.circuits.mathlab import (
    campos_maxwell_guia as _campos_maxwell_guia,
)
from academic_core.domain.circuits.mathlab import (
    campos_ondas_perfil as _campos_ondas_perfil,
)

_SUBMODULOS = (_campos_base, _campos_cargas, _campos_maxwell_guia, _campos_ondas_perfil, _campos_capacitancia, _campos_induccion_rf)

for _modulo in _SUBMODULOS:
    globals().update({k: v for k, v in vars(_modulo).items() if not k.startswith('__')})
del _modulo
