# SPDX-License-Identifier: MIT
"""Shim de compatibilidad: mvexpr.

Spec: MATH_LAB ML-0 (`docs/labs/MATH_LAB.md`).
Procedencia: shim de compatibilidad tras renombrar/escindir ``mvexpr.py``.

Incluye: Reexporta todo ``mvexpr`` (sin código propio); los consumidores antiguos siguen funcionando.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import mvexpr_base as _mvexpr_base
from academic_core.domain.circuits.mathlab import expresiones_ast as _expresiones_ast
from academic_core.domain.circuits.mathlab import mvexpr_parser as _mvexpr_parser
from academic_core.domain.circuits.mathlab import mvexpr_walk as _mvexpr_walk
from academic_core.domain.circuits.mathlab import mvexpr_valor_exacto as _mvexpr_valor_exacto
from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales as _mvexpr_evaluacion_especiales
from academic_core.domain.circuits.mathlab import mvexpr_presentacion as _mvexpr_presentacion
from academic_core.domain.circuits.mathlab import mvexpr_symbolic as _mvexpr_symbolic

_SUBMODULOS = (_mvexpr_base, _expresiones_ast, _mvexpr_parser, _mvexpr_walk, _mvexpr_valor_exacto, _mvexpr_evaluacion_especiales, _mvexpr_presentacion, _mvexpr_symbolic)

for _modulo in _SUBMODULOS:
    globals().update({k: v for k, v in vars(_modulo).items() if not k.startswith('__')})
del _modulo
