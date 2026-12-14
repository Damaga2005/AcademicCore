# SPDX-License-Identifier: MIT
"""Shim de compatibilidad: grandes_numeros.

Escindido por tema en grandes_numeros_base, grandes_numeros_analiza, grandes_numeros_momentos, grandes_numeros_extremos (regla de
organización de AGENTS.md). Importar este módulo reexporta todos los
nombres que exponía el original.

Spec: MATH_LAB ML-25/ML-26, ley de los grandes números (`docs/labs/MATH_LAB.md`).
Incluye: Sin definiciones propias.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import (
    grandes_numeros_analiza as _grandes_numeros_analiza,
)
from academic_core.domain.circuits.mathlab import (
    grandes_numeros_base as _grandes_numeros_base,
)
from academic_core.domain.circuits.mathlab import (
    grandes_numeros_extremos as _grandes_numeros_extremos,
)
from academic_core.domain.circuits.mathlab import (
    grandes_numeros_momentos as _grandes_numeros_momentos,
)

_SUBMODULOS = (_grandes_numeros_base, _grandes_numeros_analiza, _grandes_numeros_momentos, _grandes_numeros_extremos)

for _modulo in _SUBMODULOS:
    globals().update({k: v for k, v in vars(_modulo).items() if not k.startswith('__')})
del _modulo
