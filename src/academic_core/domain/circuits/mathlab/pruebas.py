# SPDX-License-Identifier: MIT
"""Shim de compatibilidad: pruebas.

Spec: MATH_LAB ML-29 (`docs/labs/MATH_LAB.md`).
Procedencia: shim de compatibilidad tras renombrar/escindir ``pruebas.py``.

Incluye: Reexporta todo ``pruebas`` (sin código propio); los consumidores antiguos siguen funcionando.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import pruebas_base as _pruebas_base
from academic_core.domain.circuits.mathlab import (
    pruebas_canon_recurrencia as _pruebas_canon_recurrencia,
)
from academic_core.domain.circuits.mathlab import (
    pruebas_induccion as _pruebas_induccion,
)
from academic_core.domain.circuits.mathlab import pruebas_raiz as _pruebas_raiz
from academic_core.domain.circuits.mathlab import pruebas_verifica as _pruebas_verifica

_SUBMODULOS = (_pruebas_base, _pruebas_induccion, _pruebas_canon_recurrencia, _pruebas_raiz, _pruebas_verifica)

for _modulo in _SUBMODULOS:
    globals().update({k: v for k, v in vars(_modulo).items() if not k.startswith('__')})
del _modulo
