# SPDX-License-Identifier: MIT
"""Shim de compatibilidad: inequaciones.

Escindido por tema en inequaciones_base, inequaciones_resolucion, inequaciones_plegado, inequaciones_cartas (regla de
organización de AGENTS.md). Importar este módulo reexporta todos los
nombres que exponía el original.

Spec: MATH_LAB T-13, inecuaciones trigonométricas (`docs/labs/MATH_LAB.md`).
Incluye: Sin definiciones propias.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import (
    inequaciones_base as _inequaciones_base,
)
from academic_core.domain.circuits.mathlab import (
    inequaciones_cartas as _inequaciones_cartas,
)
from academic_core.domain.circuits.mathlab import (
    inequaciones_plegado as _inequaciones_plegado,
)
from academic_core.domain.circuits.mathlab import (
    inequaciones_resolucion as _inequaciones_resolucion,
)

_SUBMODULOS = (_inequaciones_base, _inequaciones_resolucion, _inequaciones_plegado, _inequaciones_cartas)

for _modulo in _SUBMODULOS:
    globals().update({k: v for k, v in vars(_modulo).items() if not k.startswith('__')})
del _modulo
