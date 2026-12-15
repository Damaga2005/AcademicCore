# SPDX-License-Identifier: MIT
"""Shim de compatibilidad: espacios.

Spec: MATH_LAB ML-3 (`docs/labs/MATH_LAB.md`).
Procedencia: shim de compatibilidad tras renombrar/escindir ``espacios.py``.

Incluye: Reexporta todo ``espacios`` (sin código propio); los consumidores antiguos siguen funcionando.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import espacios_base as _espacios_base
from academic_core.domain.circuits.mathlab import espacios_bases as _espacios_bases
from academic_core.domain.circuits.mathlab import (
    espacios_cambio_base as _espacios_cambio_base,
)
from academic_core.domain.circuits.mathlab import (
    espacios_discusion as _espacios_discusion,
)
from academic_core.domain.circuits.mathlab import (
    espacios_ecuaciones as _espacios_ecuaciones,
)
from academic_core.domain.circuits.mathlab import (
    espacios_gram_polinomios as _espacios_gram_polinomios,
)
from academic_core.domain.circuits.mathlab import (
    espacios_proyecciones as _espacios_proyecciones,
)

_SUBMODULOS = (_espacios_base, _espacios_bases, _espacios_ecuaciones, _espacios_cambio_base, _espacios_proyecciones, _espacios_discusion, _espacios_gram_polinomios)

for _modulo in _SUBMODULOS:
    globals().update({k: v for k, v in vars(_modulo).items() if not k.startswith('__')})
del _modulo
