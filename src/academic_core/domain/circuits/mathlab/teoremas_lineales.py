# SPDX-License-Identifier: MIT
"""Shim de compatibilidad: teoremas_lineales.

Escindido por tema en teoremas_lineales_base, teorema_rouche_capelli, teorema_cayley_hamilton, teorema_diagonalizacion, teorema_espectral, teorema_rango_nulidad, teorema_gershgorin (regla de
organización de AGENTS.md). Importar este módulo reexporta todos los
nombres que exponía el original.

Spec: MATH_LAB, teoremas estructurales de álgebra lineal (`docs/labs/MATH_LAB.md`).
Incluye: Sin definiciones propias.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import (
    teorema_cayley_hamilton as _teorema_cayley_hamilton,
)
from academic_core.domain.circuits.mathlab import (
    teorema_diagonalizacion as _teorema_diagonalizacion,
)
from academic_core.domain.circuits.mathlab import (
    teorema_espectral as _teorema_espectral,
)
from academic_core.domain.circuits.mathlab import (
    teorema_gershgorin as _teorema_gershgorin,
)
from academic_core.domain.circuits.mathlab import (
    teorema_rango_nulidad as _teorema_rango_nulidad,
)
from academic_core.domain.circuits.mathlab import (
    teorema_rouche_capelli as _teorema_rouche_capelli,
)
from academic_core.domain.circuits.mathlab import (
    teoremas_lineales_base as _teoremas_lineales_base,
)

_SUBMODULOS = (_teoremas_lineales_base, _teorema_rouche_capelli, _teorema_cayley_hamilton, _teorema_diagonalizacion, _teorema_espectral, _teorema_rango_nulidad, _teorema_gershgorin)

for _modulo in _SUBMODULOS:
    globals().update({k: v for k, v in vars(_modulo).items() if not k.startswith('__')})
del _modulo
