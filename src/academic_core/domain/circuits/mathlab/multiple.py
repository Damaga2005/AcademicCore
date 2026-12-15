# SPDX-License-Identifier: MIT
"""Shim de compatibilidad: multiple.

Spec: MATH_LAB ML-6, integración múltiple (`docs/labs/MATH_LAB.md`).
Procedencia: shim de compatibilidad tras renombrar/escindir ``multiple.py``.

Incluye: Reexporta todo ``multiple`` (sin código propio); los consumidores antiguos siguen funcionando.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import (
    multiple_aplicaciones as _multiple_aplicaciones,
)
from academic_core.domain.circuits.mathlab import multiple_base as _multiple_base
from academic_core.domain.circuits.mathlab import (
    multiple_cambio_orden as _multiple_cambio_orden,
)
from academic_core.domain.circuits.mathlab import (
    multiple_cambio_variables as _multiple_cambio_variables,
)
from academic_core.domain.circuits.mathlab import (
    multiple_cuadratura as _multiple_cuadratura,
)
from academic_core.domain.circuits.mathlab import (
    multiple_integrando as _multiple_integrando,
)
from academic_core.domain.circuits.mathlab import (
    multiple_iterada_coordenadas as _multiple_iterada_coordenadas,
)
from academic_core.domain.circuits.mathlab import (
    multiple_primitiva as _multiple_primitiva,
)

_SUBMODULOS = (_multiple_base, _multiple_integrando, _multiple_primitiva, _multiple_iterada_coordenadas, _multiple_cuadratura, _multiple_cambio_orden, _multiple_aplicaciones, _multiple_cambio_variables)

for _modulo in _SUBMODULOS:
    globals().update({k: v for k, v in vars(_modulo).items() if not k.startswith('__')})
del _modulo
