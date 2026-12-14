# SPDX-License-Identifier: MIT
"""Shim de compatibilidad: numeros_complejos.

Spec: MATH_LAB T-15, números complejos (`docs/labs/MATH_LAB.md`).
Procedencia: shim de compatibilidad tras renombrar/escindir ``numeros_complejos.py``.

Incluye: Reexporta todo ``numeros_complejos`` (sin código propio); los consumidores antiguos siguen funcionando.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import (
    complejos_exponencial as _complejos_exponencial,
)
from academic_core.domain.circuits.mathlab import (
    complejos_lugares as _complejos_lugares,
)
from academic_core.domain.circuits.mathlab import complejos_trig as _complejos_trig
from academic_core.domain.circuits.mathlab import (
    numeros_complejos_base as _numeros_complejos_base,
)

_SUBMODULOS = (_numeros_complejos_base, _complejos_trig, _complejos_exponencial, _complejos_lugares)

for _modulo in _SUBMODULOS:
    globals().update({k: v for k, v in vars(_modulo).items() if not k.startswith('__')})
del _modulo
