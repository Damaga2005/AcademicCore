# SPDX-License-Identifier: MIT
"""Shim de compatibilidad: convergencia_series.

Spec: MATH_LAB ML-2 (T11), series numéricas y de potencias (`docs/labs/MATH_LAB.md`).
Procedencia: shim de compatibilidad tras renombrar/escindir ``convergencia_series.py``.

Incluye: Reexporta todo ``convergencia_series`` (sin código propio); los consumidores antiguos siguen funcionando.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import (
    convergencia_base as _convergencia_base,
)
from academic_core.domain.circuits.mathlab import (
    convergencia_potencias as _convergencia_potencias,
)
from academic_core.domain.circuits.mathlab import suma_series as _suma_series

_SUBMODULOS = (_convergencia_base, _convergencia_potencias, _suma_series)

for _modulo in _SUBMODULOS:
    globals().update({k: v for k, v in vars(_modulo).items() if not k.startswith('__')})
del _modulo
