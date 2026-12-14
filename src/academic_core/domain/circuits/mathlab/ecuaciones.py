# SPDX-License-Identifier: MIT
"""Shim de compatibilidad: ecuaciones.

Spec: MATH_LAB T-12, ecuaciones trigonométricas (`docs/labs/MATH_LAB.md`).
Procedencia: shim de compatibilidad tras renombrar/escindir ``ecuaciones.py``.

Incluye: Reexporta todo ``ecuaciones`` (sin código propio); los consumidores antiguos siguen funcionando.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import ecuaciones_base as _ecuaciones_base
from academic_core.domain.circuits.mathlab import ecuaciones_casos as _ecuaciones_casos
from academic_core.domain.circuits.mathlab import (
    ecuaciones_directas as _ecuaciones_directas,
)
from academic_core.domain.circuits.mathlab import ecuaciones_fase as _ecuaciones_fase
from academic_core.domain.circuits.mathlab import (
    ecuaciones_raices as _ecuaciones_raices,
)
from academic_core.domain.circuits.mathlab import (
    ecuaciones_sustitucion as _ecuaciones_sustitucion,
)
from academic_core.domain.circuits.mathlab import (
    ecuaciones_verificacion as _ecuaciones_verificacion,
)

_SUBMODULOS = (_ecuaciones_base, _ecuaciones_casos, _ecuaciones_directas, _ecuaciones_fase, _ecuaciones_sustitucion, _ecuaciones_raices, _ecuaciones_verificacion)

for _modulo in _SUBMODULOS:
    globals().update({k: v for k, v in vars(_modulo).items() if not k.startswith('__')})
del _modulo
