# SPDX-License-Identifier: MIT
"""Shim de compatibilidad: limites_termino_principal.

Spec: MATH_LAB ML-2 (T3), límites (`docs/labs/MATH_LAB.md`).
Procedencia: shim de compatibilidad tras renombrar/escindir ``limites_termino_principal.py``.

Incluye: Reexporta todo ``limites_termino_principal`` (sin código propio); los consumidores antiguos siguen funcionando.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import limites_base as _limites_base
from academic_core.domain.circuits.mathlab import limites_motor as _limites_motor
from academic_core.domain.circuits.mathlab import (
    limites_pliega_tasas as _limites_pliega_tasas,
)

_SUBMODULOS = (_limites_base, _limites_pliega_tasas, _limites_motor)

for _modulo in _SUBMODULOS:
    globals().update({k: v for k, v in vars(_modulo).items() if not k.startswith('__')})
del _modulo
