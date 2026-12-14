# SPDX-License-Identifier: MIT
"""Shim de compatibilidad: discreta.

Spec: MATH_LAB ML-17, bloque 8 (§8.2 G) (`docs/labs/MATH_LAB.md`).
Procedencia: shim de compatibilidad tras renombrar/escindir ``discreta.py``.

Incluye: Reexporta todo ``discreta`` (sin código propio); los consumidores antiguos siguen funcionando.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import binomio as _binomio
from academic_core.domain.circuits.mathlab import (
    complejidad_asintotica as _complejidad_asintotica,
)
from academic_core.domain.circuits.mathlab import conjuntos as _conjuntos
from academic_core.domain.circuits.mathlab import discreta_base as _discreta_base
from academic_core.domain.circuits.mathlab import (
    logica_proposicional as _logica_proposicional,
)
from academic_core.domain.circuits.mathlab import (
    optimizacion_discreta as _optimizacion_discreta,
)
from academic_core.domain.circuits.mathlab import recurrencias as _recurrencias

_SUBMODULOS = (_discreta_base, _logica_proposicional, _conjuntos, _binomio, _recurrencias, _optimizacion_discreta, _complejidad_asintotica)

for _modulo in _SUBMODULOS:
    globals().update({k: v for k, v in vars(_modulo).items() if not k.startswith('__')})
del _modulo
