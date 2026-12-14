# SPDX-License-Identifier: MIT
"""Shim de compatibilidad: matrices_avanzadas.

Escindido por tema en matrices_avanzadas_base, matrices_operaciones, potencia_matriz, matriz_adjunta, cramer_matrices, gram_schmidt_matrices, descomposicion_qr, potencia_simbolica_matrices (regla de
organización de AGENTS.md). Importar este módulo reexporta todos los
nombres que exponía el original.

Spec: MATH_LAB, operaciones matriciales analíticas avanzadas (`docs/labs/MATH_LAB.md`).
Incluye: Sin definiciones propias.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import cramer_matrices as _cramer_matrices
from academic_core.domain.circuits.mathlab import (
    descomposicion_qr as _descomposicion_qr,
)
from academic_core.domain.circuits.mathlab import (
    gram_schmidt_matrices as _gram_schmidt_matrices,
)
from academic_core.domain.circuits.mathlab import (
    matrices_avanzadas_base as _matrices_avanzadas_base,
)
from academic_core.domain.circuits.mathlab import (
    matrices_operaciones as _matrices_operaciones,
)
from academic_core.domain.circuits.mathlab import matriz_adjunta as _matriz_adjunta
from academic_core.domain.circuits.mathlab import potencia_matriz as _potencia_matriz
from academic_core.domain.circuits.mathlab import (
    potencia_simbolica_matrices as _potencia_simbolica_matrices,
)

_SUBMODULOS = (_matrices_avanzadas_base, _matrices_operaciones, _potencia_matriz, _matriz_adjunta, _cramer_matrices, _gram_schmidt_matrices, _descomposicion_qr, _potencia_simbolica_matrices)

for _modulo in _SUBMODULOS:
    globals().update({k: v for k, v in vars(_modulo).items() if not k.startswith('__')})
del _modulo
