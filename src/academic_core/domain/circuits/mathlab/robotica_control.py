# SPDX-License-Identifier: MIT
"""Shim de compatibilidad: robotica_control.

Spec: MATH_LAB §17, robótica y control discreto (`docs/labs/MATH_LAB.md`).
Procedencia: shim de compatibilidad tras renombrar/escindir ``robotica_control.py``.

Incluye: Reexporta todo ``robotica_control`` (sin código propio); los consumidores antiguos siguen funcionando.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import control_pid as _control_pid
from academic_core.domain.circuits.mathlab import filtro_kalman as _filtro_kalman
from academic_core.domain.circuits.mathlab import (
    robotica_cinematica as _robotica_cinematica,
)
from academic_core.domain.circuits.mathlab import (
    robotica_control_base as _robotica_control_base,
)

_SUBMODULOS = (_robotica_control_base, _robotica_cinematica, _control_pid, _filtro_kalman)

for _modulo in _SUBMODULOS:
    globals().update({k: v for k, v in vars(_modulo).items() if not k.startswith('__')})
del _modulo
