# SPDX-License-Identifier: MIT
"""Shim de compatibilidad: trig.

Spec: MATH_LAB T-20, identidades trigonométricas (§5.3, §5.5b) (`docs/labs/MATH_LAB.md`).
Procedencia: shim de compatibilidad tras renombrar/escindir ``trig.py``.

Incluye: Reexporta todo ``trig`` (sin código propio); los consumidores antiguos siguen funcionando.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import trig_base as _trig_base
from academic_core.domain.circuits.mathlab import trig_directas as _trig_directas
from academic_core.domain.circuits.mathlab import (
    trig_doble_triple_medio as _trig_doble_triple_medio,
)
from academic_core.domain.circuits.mathlab import trig_expandir as _trig_expandir
from academic_core.domain.circuits.mathlab import (
    trig_hiperbolicas as _trig_hiperbolicas,
)
from academic_core.domain.circuits.mathlab import (
    trig_medio_radicales as _trig_medio_radicales,
)
from academic_core.domain.circuits.mathlab import (
    trig_motor_reglas as _trig_motor_reglas,
)
from academic_core.domain.circuits.mathlab import (
    trig_pitagoras_razones as _trig_pitagoras_razones,
)

_SUBMODULOS = (_trig_base, _trig_pitagoras_razones, _trig_doble_triple_medio, _trig_hiperbolicas, _trig_directas, _trig_expandir, _trig_medio_radicales, _trig_motor_reglas)

for _modulo in _SUBMODULOS:
    globals().update({k: v for k, v in vars(_modulo).items() if not k.startswith('__')})
del _modulo
