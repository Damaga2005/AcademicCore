# SPDX-License-Identifier: MIT
"""Shim de compatibilidad: senales.

Spec: MATH_LAB ML-14 (`docs/labs/MATH_LAB.md`).
Procedencia: shim de compatibilidad tras renombrar/escindir ``senales.py``.

Incluye: Reexporta todo ``senales`` (sin código propio); los consumidores antiguos siguen funcionando.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import senales_base as _senales_base
from academic_core.domain.circuits.mathlab import (
    senales_biblioteca as _senales_biblioteca,
)
from academic_core.domain.circuits.mathlab import (
    senales_convolucion as _senales_convolucion,
)
from academic_core.domain.circuits.mathlab import (
    senales_cuadratura as _senales_cuadratura,
)
from academic_core.domain.circuits.mathlab import senales_dtft_dft as _senales_dtft_dft
from academic_core.domain.circuits.mathlab import senales_eco as _senales_eco
from academic_core.domain.circuits.mathlab import (
    senales_energia_correlacion as _senales_energia_correlacion,
)

_SUBMODULOS = (_senales_base, _senales_biblioteca, _senales_convolucion, _senales_cuadratura, _senales_energia_correlacion, _senales_dtft_dft, _senales_eco)

for _modulo in _SUBMODULOS:
    globals().update({k: v for k, v in vars(_modulo).items() if not k.startswith('__')})
del _modulo
