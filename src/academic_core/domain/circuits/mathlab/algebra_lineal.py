# SPDX-License-Identifier: MIT
"""Shim de compatibilidad: algebra_lineal.

Spec: MATH_LAB ML-3, álgebra lineal exacta (`docs/labs/MATH_LAB.md`).
Procedencia: shim de compatibilidad tras renombrar/escindir ``algebra_lineal.py``.

Incluye: Reexporta todo ``algebra_lineal`` (sin código propio); los consumidores antiguos siguen funcionando.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import (
    algebra_lineal_base as _algebra_lineal_base,
)
from academic_core.domain.circuits.mathlab import (
    autovalores_exactos as _autovalores_exactos,
)
from academic_core.domain.circuits.mathlab import (
    conicas_cuadricas as _conicas_cuadricas,
)
from academic_core.domain.circuits.mathlab import (
    descomposicion_svd as _descomposicion_svd,
)
from academic_core.domain.circuits.mathlab import diagonalizacion as _diagonalizacion
from academic_core.domain.circuits.mathlab import factores_bloques as _factores_bloques
from academic_core.domain.circuits.mathlab import (
    gram_schmidt_proyectores as _gram_schmidt_proyectores,
)

_SUBMODULOS = (_algebra_lineal_base, _autovalores_exactos, _diagonalizacion, _gram_schmidt_proyectores, _descomposicion_svd, _factores_bloques, _conicas_cuadricas)

for _modulo in _SUBMODULOS:
    globals().update({k: v for k, v in vars(_modulo).items() if not k.startswith('__')})
del _modulo
