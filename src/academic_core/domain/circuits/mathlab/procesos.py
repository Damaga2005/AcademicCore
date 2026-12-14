# SPDX-License-Identifier: MIT
"""Shim de compatibilidad: procesos.

Spec: MATH_LAB ML-9 (`docs/labs/MATH_LAB.md`).
Procedencia: shim de compatibilidad tras renombrar/escindir ``procesos.py``.

Incluye: Reexporta todo ``procesos`` (sin código propio); los consumidores antiguos siguen funcionando.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import (
    procesos_aprox_normal as _procesos_aprox_normal,
)
from academic_core.domain.circuits.mathlab import (
    procesos_armonico_fsm as _procesos_armonico_fsm,
)
from academic_core.domain.circuits.mathlab import procesos_base as _procesos_base
from academic_core.domain.circuits.mathlab import (
    procesos_comunicaciones as _procesos_comunicaciones,
)
from academic_core.domain.circuits.mathlab import (
    procesos_estocasticos as _procesos_estocasticos,
)
from academic_core.domain.circuits.mathlab import procesos_va as _procesos_va

_SUBMODULOS = (_procesos_base, _procesos_aprox_normal, _procesos_va, _procesos_comunicaciones, _procesos_estocasticos, _procesos_armonico_fsm)

for _modulo in _SUBMODULOS:
    globals().update({k: v for k, v in vars(_modulo).items() if not k.startswith('__')})
del _modulo
