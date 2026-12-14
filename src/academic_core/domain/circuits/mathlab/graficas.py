# SPDX-License-Identifier: MIT
"""Shim de compatibilidad: graficas.

Escindido por tema en graficas_base, graficas_caracteristicas, graficas_ceros, graficas_asintotas, graficas_extremos, graficas_verificacion (regla de
organización de AGENTS.md). Importar este módulo reexporta todos los
nombres que exponía el original.

Spec: MATH_LAB T-23, características exactas de gráficas (`docs/labs/MATH_LAB.md`).
Incluye: Sin definiciones propias.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import (
    graficas_asintotas as _graficas_asintotas,
)
from academic_core.domain.circuits.mathlab import graficas_base as _graficas_base
from academic_core.domain.circuits.mathlab import (
    graficas_caracteristicas as _graficas_caracteristicas,
)
from academic_core.domain.circuits.mathlab import graficas_ceros as _graficas_ceros
from academic_core.domain.circuits.mathlab import (
    graficas_extremos as _graficas_extremos,
)
from academic_core.domain.circuits.mathlab import (
    graficas_verificacion as _graficas_verificacion,
)

_SUBMODULOS = (_graficas_base, _graficas_caracteristicas, _graficas_ceros, _graficas_asintotas, _graficas_extremos, _graficas_verificacion)

for _modulo in _SUBMODULOS:
    globals().update({k: v for k, v in vars(_modulo).items() if not k.startswith('__')})
del _modulo
