# SPDX-License-Identifier: MIT
"""Shim de compatibilidad: primitivas.

Spec: MATH_LAB ML-2 (T8), primitivas (`docs/labs/MATH_LAB.md`).
Procedencia: shim de compatibilidad tras renombrar/escindir ``primitivas.py``.

Incluye: Reexporta todo ``primitivas`` (sin código propio); los consumidores antiguos siguen funcionando.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import primitivas_base as _primitivas_base
from academic_core.domain.circuits.mathlab import (
    primitivas_extension_cuartico as _primitivas_extension_cuartico,
)
from academic_core.domain.circuits.mathlab import (
    primitivas_factorizacion as _primitivas_factorizacion,
)
from academic_core.domain.circuits.mathlab import (
    primitivas_fracciones_integracion as _primitivas_fracciones_integracion,
)
from academic_core.domain.circuits.mathlab import (
    primitivas_sustitucion as _primitivas_sustitucion,
)

_SUBMODULOS = (_primitivas_base, _primitivas_factorizacion, _primitivas_extension_cuartico, _primitivas_fracciones_integracion, _primitivas_sustitucion)

for _modulo in _SUBMODULOS:
    globals().update({k: v for k, v in vars(_modulo).items() if not k.startswith('__')})
del _modulo
