# SPDX-License-Identifier: MIT
"""MATH_LAB ML-0: the first calculators, registered against the §5.9 contract.

Shim de compatibilidad. El código se escindió en módulos por tema
``calculadoras_<tema>.py`` (regla de organización de AGENTS.md: un tema
coherente por archivo, helpers compartidos en ``calculadoras_base``);
la procedencia ML-0 queda registrada en este docstring y en el de cada
módulo. Importar este módulo sigue registrando todas las operaciones
en el contrato (vía los submódulos) y reexportando todos los nombres
que exponía el módulo original (``_finalizar``, ``con_discrepancia``,
``_presentable``, ``pliega_constante``, ``LM_limite_cociente``, ``C``…).

Spec: MATH_LAB ML-0 (`docs/labs/MATH_LAB.md`).
Incluye: Exporta: "DETALLADO", "PASO", "RESUMEN", "C", "Trace".
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import (
    calculadoras_aprendizaje_profundo as _calculadoras_aprendizaje_profundo,
)
from academic_core.domain.circuits.mathlab import (
    calculadoras_base as _calculadoras_base,
)
from academic_core.domain.circuits.mathlab import (
    calculadoras_complejos_fasores as _calculadoras_complejos_fasores,
)
from academic_core.domain.circuits.mathlab import (
    calculadoras_convencion as _calculadoras_convencion,
)
from academic_core.domain.circuits.mathlab import (
    calculadoras_cristalografia_fiabilidad as _calculadoras_cristalografia_fiabilidad,
)
from academic_core.domain.circuits.mathlab import (
    calculadoras_derivadas as _calculadoras_derivadas,
)
from academic_core.domain.circuits.mathlab import (
    calculadoras_dimensional as _calculadoras_dimensional,
)
from academic_core.domain.circuits.mathlab import (
    calculadoras_ecuaciones as _calculadoras_ecuaciones,
)
from academic_core.domain.circuits.mathlab import calculadoras_edp as _calculadoras_edp
from academic_core.domain.circuits.mathlab import (
    calculadoras_especiales as _calculadoras_especiales,
)
from academic_core.domain.circuits.mathlab import (
    calculadoras_estudio as _calculadoras_estudio,
)
from academic_core.domain.circuits.mathlab import (
    calculadoras_evaluacion as _calculadoras_evaluacion,
)
from academic_core.domain.circuits.mathlab import (
    calculadoras_factorizar as _calculadoras_factorizar,
)
from academic_core.domain.circuits.mathlab import (
    calculadoras_gamma_distribuciones as _calculadoras_gamma_distribuciones,
)
from academic_core.domain.circuits.mathlab import (
    calculadoras_grafo as _calculadoras_grafo,
)
from academic_core.domain.circuits.mathlab import (
    calculadoras_hilbert as _calculadoras_hilbert,
)
from academic_core.domain.circuits.mathlab import (
    calculadoras_ieee754 as _calculadoras_ieee754,
)
from academic_core.domain.circuits.mathlab import (
    calculadoras_integrales as _calculadoras_integrales,
)
from academic_core.domain.circuits.mathlab import (
    calculadoras_limites as _calculadoras_limites,
)
from academic_core.domain.circuits.mathlab import (
    calculadoras_lineal as _calculadoras_lineal,
)
from academic_core.domain.circuits.mathlab import (
    calculadoras_markov as _calculadoras_markov,
)
from academic_core.domain.circuits.mathlab import (
    calculadoras_matlab as _calculadoras_matlab,
)
from academic_core.domain.circuits.mathlab import (
    calculadoras_metodos_numericos as _calculadoras_metodos_numericos,
)
from academic_core.domain.circuits.mathlab import (
    calculadoras_multivariable as _calculadoras_multivariable,
)
from academic_core.domain.circuits.mathlab import (
    calculadoras_operadores_numericos as _calculadoras_operadores_numericos,
)
from academic_core.domain.circuits.mathlab import (
    calculadoras_programacion_lineal as _calculadoras_programacion_lineal,
)
from academic_core.domain.circuits.mathlab import (
    calculadoras_quintica as _calculadoras_quintica,
)
from academic_core.domain.circuits.mathlab import (
    calculadoras_redes_gestion as _calculadoras_redes_gestion,
)
from academic_core.domain.circuits.mathlab import calculadoras_rn as _calculadoras_rn
from academic_core.domain.circuits.mathlab import (
    calculadoras_robotica as _calculadoras_robotica,
)
from academic_core.domain.circuits.mathlab import (
    calculadoras_series as _calculadoras_series,
)
from academic_core.domain.circuits.mathlab import (
    calculadoras_teoremas as _calculadoras_teoremas,
)
from academic_core.domain.circuits.mathlab import (
    calculadoras_transformadas as _calculadoras_transformadas,
)
from academic_core.domain.circuits.mathlab import (
    calculadoras_trayectorias as _calculadoras_trayectorias,
)
from academic_core.domain.circuits.mathlab import (
    calculadoras_vectores_matrices as _calculadoras_vectores_matrices,
)
from academic_core.domain.circuits.mathlab import (
    calculadoras_vectorial as _calculadoras_vectorial,
)

_SUBMODULOS = (_calculadoras_base, _calculadoras_derivadas, _calculadoras_lineal, _calculadoras_multivariable, _calculadoras_gamma_distribuciones, _calculadoras_dimensional, _calculadoras_markov, _calculadoras_grafo, _calculadoras_convencion, _calculadoras_limites, _calculadoras_estudio, _calculadoras_series, _calculadoras_teoremas, _calculadoras_metodos_numericos, _calculadoras_ecuaciones, _calculadoras_complejos_fasores, _calculadoras_evaluacion, _calculadoras_integrales, _calculadoras_quintica, _calculadoras_rn, _calculadoras_vectorial, _calculadoras_operadores_numericos, _calculadoras_transformadas, _calculadoras_edp, _calculadoras_especiales, _calculadoras_redes_gestion, _calculadoras_aprendizaje_profundo, _calculadoras_ieee754, _calculadoras_matlab, _calculadoras_robotica, _calculadoras_cristalografia_fiabilidad, _calculadoras_hilbert, _calculadoras_trayectorias, _calculadoras_vectores_matrices, _calculadoras_factorizar, _calculadoras_programacion_lineal)

for _modulo in _SUBMODULOS:
    globals().update(
        {k: v for k, v in vars(_modulo).items() if not k.startswith('__')}
    )
del _modulo

from academic_core.domain.circuits.mathlab.trace import DETALLADO, PASO, RESUMEN  # noqa: E402

__all__ = ["DETALLADO", "PASO", "RESUMEN", "C", "Trace"]  # noqa: F822 - reexportados vía globals() arriba
