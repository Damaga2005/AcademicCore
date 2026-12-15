# SPDX-License-Identifier: MIT
"""Shim de compatibilidad: teoremas_calculo.

Escindido por tema en teoremas_calculo_base, teorema_schwarz, matriz_hessiana, teorema_funcion_implicita, teorema_funcion_inversa, teorema_cauchy, teorema_weierstrass, teorema_valor_medio_rn, demostraciones_axiomaticas (regla de
organización de AGENTS.md). Importar este módulo reexporta todos los
nombres que exponía el original.

Spec: MATH_LAB, teoremas fundamentales del cálculo y análisis multivariable en Rn (`docs/labs/MATH_LAB.md`).
Incluye: Sin definiciones propias.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import (
    demostraciones_axiomaticas as _demostraciones_axiomaticas,
)
from academic_core.domain.circuits.mathlab import matriz_hessiana as _matriz_hessiana
from academic_core.domain.circuits.mathlab import teorema_cauchy as _teorema_cauchy
from academic_core.domain.circuits.mathlab import (
    teorema_funcion_implicita as _teorema_funcion_implicita,
)
from academic_core.domain.circuits.mathlab import (
    teorema_funcion_inversa as _teorema_funcion_inversa,
)
from academic_core.domain.circuits.mathlab import teorema_schwarz as _teorema_schwarz
from academic_core.domain.circuits.mathlab import (
    teorema_valor_medio_rn as _teorema_valor_medio_rn,
)
from academic_core.domain.circuits.mathlab import (
    teorema_weierstrass as _teorema_weierstrass,
)
from academic_core.domain.circuits.mathlab import (
    teoremas_calculo_base as _teoremas_calculo_base,
)

_SUBMODULOS = (_teoremas_calculo_base, _teorema_schwarz, _matriz_hessiana, _teorema_funcion_implicita, _teorema_funcion_inversa, _teorema_cauchy, _teorema_weierstrass, _teorema_valor_medio_rn, _demostraciones_axiomaticas)

for _modulo in _SUBMODULOS:
    globals().update({k: v for k, v in vars(_modulo).items() if not k.startswith('__')})
del _modulo
