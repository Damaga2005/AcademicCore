# SPDX-License-Identifier: MIT
"""Shim de compatibilidad: va_continua.

Spec: MATH_LAB ML-9 (`docs/labs/MATH_LAB.md`).
Procedencia: shim de compatibilidad tras renombrar/escindir ``va_continua.py``.

Incluye: Reexporta todo ``va_continua`` (sin código propio); los consumidores antiguos siguen funcionando.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import va_bidimensional as _va_bidimensional
from academic_core.domain.circuits.mathlab import va_continua_base as _va_continua_base
from academic_core.domain.circuits.mathlab import va_convolucion as _va_convolucion
from academic_core.domain.circuits.mathlab import va_densidad as _va_densidad
from academic_core.domain.circuits.mathlab import va_expresiones as _va_expresiones
from academic_core.domain.circuits.mathlab import va_transformadas as _va_transformadas

_SUBMODULOS = (_va_continua_base, _va_expresiones, _va_densidad, _va_transformadas, _va_convolucion, _va_bidimensional)

for _modulo in _SUBMODULOS:
    globals().update({k: v for k, v in vars(_modulo).items() if not k.startswith('__')})
del _modulo
