# SPDX-License-Identifier: MIT
"""Shim de compatibilidad: estudio.

Spec: MATH_LAB ML-2 (`docs/labs/MATH_LAB.md`).
Procedencia: shim de compatibilidad tras renombrar/escindir ``estudio.py``.

Incluye: Reexporta todo ``estudio`` (sin código propio); los consumidores antiguos siguen funcionando.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import estudio_base as _estudio_base
from academic_core.domain.circuits.mathlab import estudio_dominio as _estudio_dominio
from academic_core.domain.circuits.mathlab import (
    estudio_extremos_soluciones as _estudio_extremos_soluciones,
)
from academic_core.domain.circuits.mathlab import estudio_funcion as _estudio_funcion

_SUBMODULOS = (_estudio_base, _estudio_dominio, _estudio_funcion, _estudio_extremos_soluciones)

for _modulo in _SUBMODULOS:
    globals().update({k: v for k, v in vars(_modulo).items() if not k.startswith('__')})
del _modulo
