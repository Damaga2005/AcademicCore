# SPDX-License-Identifier: MIT
"""Shim de compatibilidad: aprende.

Spec: MATH_LAB ML-19, bloque 13 (§8.2 O) (`docs/labs/MATH_LAB.md`).
Procedencia: shim de compatibilidad tras renombrar/escindir ``aprende.py``.

Incluye: Reexporta todo ``aprende`` (sin código propio); los consumidores antiguos siguen funcionando.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import aprende_base as _aprende_base
from academic_core.domain.circuits.mathlab import (
    clustering_arboles_pca as _clustering_arboles_pca,
)
from academic_core.domain.circuits.mathlab import (
    grafo_computacion as _grafo_computacion,
)
from academic_core.domain.circuits.mathlab import (
    modelos_generativos as _modelos_generativos,
)
from academic_core.domain.circuits.mathlab import (
    optimizacion_regresion as _optimizacion_regresion,
)
from academic_core.domain.circuits.mathlab import redes_neuronales as _redes_neuronales

_SUBMODULOS = (_aprende_base, _optimizacion_regresion, _clustering_arboles_pca, _redes_neuronales, _grafo_computacion, _modelos_generativos)

for _modulo in _SUBMODULOS:
    globals().update({k: v for k, v in vars(_modulo).items() if not k.startswith('__')})
del _modulo
