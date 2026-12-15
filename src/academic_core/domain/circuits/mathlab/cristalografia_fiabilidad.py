# SPDX-License-Identifier: MIT
"""Shim de compatibilidad: cristalografia_fiabilidad.

Spec: MATH_LAB §17, cristalografía e ingeniería de fiabilidad (`docs/labs/MATH_LAB.md`).
Procedencia: shim de compatibilidad tras renombrar/escindir ``cristalografia_fiabilidad.py``.

Incluye: Reexporta todo ``cristalografia_fiabilidad`` (sin código propio); los consumidores antiguos siguen funcionando.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import cristalografia as _cristalografia
from academic_core.domain.circuits.mathlab import (
    cristalografia_fiabilidad_base as _cristalografia_fiabilidad_base,
)
from academic_core.domain.circuits.mathlab import fiabilidad as _fiabilidad

_SUBMODULOS = (_cristalografia_fiabilidad_base, _cristalografia, _fiabilidad)

for _modulo in _SUBMODULOS:
    globals().update({k: v for k, v in vars(_modulo).items() if not k.startswith('__')})
del _modulo
