# SPDX-License-Identifier: MIT
"""Shim de compatibilidad: varias.

Spec: MATH_LAB ML-5 (`docs/labs/MATH_LAB.md`).
Procedencia: shim de compatibilidad tras renombrar/escindir ``varias.py``.

Incluye: Reexporta todo ``varias`` (sin código propio); los consumidores antiguos siguen funcionando.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import calculo_hessiano as _calculo_hessiano
from academic_core.domain.circuits.mathlab import (
    criticos_taylor_lagrange as _criticos_taylor_lagrange,
)
from academic_core.domain.circuits.mathlab import extremos_recinto as _extremos_recinto
from academic_core.domain.circuits.mathlab import (
    limites_direccionales as _limites_direccionales,
)
from academic_core.domain.circuits.mathlab import varias_base as _varias_base

_SUBMODULOS = (_varias_base, _limites_direccionales, _calculo_hessiano, _criticos_taylor_lagrange, _extremos_recinto)

for _modulo in _SUBMODULOS:
    globals().update({k: v for k, v in vars(_modulo).items() if not k.startswith('__')})
del _modulo
