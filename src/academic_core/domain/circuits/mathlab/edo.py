# SPDX-License-Identifier: MIT
"""Shim de compatibilidad: edo.

Spec: MATH_LAB ML-8, §4.5 ecuaciones diferenciales ordinarias (`docs/labs/MATH_LAB.md`).
Procedencia: shim de compatibilidad tras renombrar/escindir ``edo.py``.

Incluye: Reexporta todo ``edo`` (sin código propio); los consumidores antiguos siguen funcionando.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import edo_base as _edo_base
from academic_core.domain.circuits.mathlab import (
    edo_lineal_constante as _edo_lineal_constante,
)
from academic_core.domain.circuits.mathlab import (
    edo_metodos_generales as _edo_metodos_generales,
)
from academic_core.domain.circuits.mathlab import (
    edo_oscilador_convolucion as _edo_oscilador_convolucion,
)
from academic_core.domain.circuits.mathlab import edo_primer_orden as _edo_primer_orden
from academic_core.domain.circuits.mathlab import edo_pvi_laplace as _edo_pvi_laplace
from academic_core.domain.circuits.mathlab import edo_sistemas as _edo_sistemas

_SUBMODULOS = (_edo_base, _edo_lineal_constante, _edo_pvi_laplace, _edo_primer_orden, _edo_sistemas, _edo_oscilador_convolucion, _edo_metodos_generales)

for _modulo in _SUBMODULOS:
    globals().update({k: v for k, v in vars(_modulo).items() if not k.startswith('__')})
del _modulo
