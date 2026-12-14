# SPDX-License-Identifier: MIT
"""Shim de compatibilidad: integracion.

Escindido por tema en integracion_base, integracion_metodos, integracion_leibniz (regla de
organización de AGENTS.md). Importar este módulo reexporta todos los
nombres que exponía el original.

Spec: MATH_LAB, primitivas más allá del motor E0.1 (`docs/labs/MATH_LAB.md`).
Incluye: Sin definiciones propias.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import integracion_base as _integracion_base
from academic_core.domain.circuits.mathlab import (
    integracion_leibniz as _integracion_leibniz,
)
from academic_core.domain.circuits.mathlab import (
    integracion_metodos as _integracion_metodos,
)

_SUBMODULOS = (_integracion_base, _integracion_metodos, _integracion_leibniz)

for _modulo in _SUBMODULOS:
    globals().update({k: v for k, v in vars(_modulo).items() if not k.startswith('__')})
del _modulo
