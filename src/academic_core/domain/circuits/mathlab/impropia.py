# SPDX-License-Identifier: MIT
"""Shim de compatibilidad: impropia.

Escindido por tema en impropia_base, impropia_convergencia_valor, impropia_parametro, impropia_numerica (regla de
organización de AGENTS.md). Importar este módulo reexporta todos los
nombres que exponía el original.

Spec: MATH_LAB ML-2 (T10), integrales impropias (`docs/labs/MATH_LAB.md`).
Incluye: Sin definiciones propias.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import impropia_base as _impropia_base
from academic_core.domain.circuits.mathlab import (
    impropia_convergencia_valor as _impropia_convergencia_valor,
)
from academic_core.domain.circuits.mathlab import (
    impropia_numerica as _impropia_numerica,
)
from academic_core.domain.circuits.mathlab import (
    impropia_parametro as _impropia_parametro,
)

_SUBMODULOS = (_impropia_base, _impropia_convergencia_valor, _impropia_parametro, _impropia_numerica)

for _modulo in _SUBMODULOS:
    globals().update({k: v for k, v in vars(_modulo).items() if not k.startswith('__')})
del _modulo
