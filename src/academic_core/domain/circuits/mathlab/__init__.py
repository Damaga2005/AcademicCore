# SPDX-License-Identifier: MIT
"""MATH_LAB — the mathematics laboratory, phase ML-0 (Cimientos).

Scope of this package
---------------------

ML-0 is the first phase of ``MATH_LAB.md`` §10: the foundations every later
phase stands on.

- ``mvexpr``   multivariate exact expressions, text input with a live preview,
               and the bridge to the E0.1 single-variable engine;
- ``poly``     exact multivariate normal form and rational functions — the
               engine behind the equivalence-based corrector;
- ``trace``    the step trace of §5.2, versioned and serialisable, with the
               mandatory «por qué este método» of §5.5b;
- ``verify``   the independent second paths of §5.3 and the three seals;
- ``derive_mv``partial and total differentiation, verified against a central
               difference;
- ``contract`` the stable interface of §5.9 that the other laboratories use;
- ``calculators`` the first calculators, registered against that contract.

What is deliberately *not* here yet
----------------------------------

ML-1 through ML-22 are separate phases (§10): arithmetic and elementary
algebra, one-variable calculus, linear algebra, series, several variables,
multiple integration, ODEs and transforms, probability, and the v2 blocks. The
foundation is built so they can be added without touching what exists: every
calculation already goes through :func:`contract.calcular` and returns a
:class:`contract.Resultado` with a trace, a seal and a graph described as data.

Two rules this package never breaks
-----------------------------------

**Nothing is shown as correct without an independent second path** (§5.3,
§11.2 criterion 2). A result whose second path fails gets the ``✘ Discrepa``
seal, and :func:`contract.calcular` will not let a caller ignore it.

**The domain is pure** — no Qt, no backends, no filesystem, no network, and no
third-party library. A library such as SymPy may later be registered as a
verification plug-in from *outside* this package (§5.8), but the steps are
always produced here.

The E0.1 engine (``domain/circuits/symbolic``) is **reused, not rewritten**
(§12): ``mvexpr.to_symbolic`` hands a single-variable expression to it and
``derive_mv`` copies its step log into the ML-0 format, so the certified rules
and their explanations remain the source of the steps.

Spec: MATH_LAB ML-0 (`docs/labs/MATH_LAB.md`).
Incluye: Exporta: "CONTRACT_VERSION", "DETALLADO", "Expr", "FASE", "FASE_NOMBRE", "Graph", "Limites", "PASO", "Peticion", "RESUMEN", "Resultado", "Seal", "Serie", "Trace", "calcular", "comprobar_version", "derive_mv", "mvexpr", "operaciones", "parse", "parse_calculus", "poly", "preview", "registrar", "registrar_verificador", "trace", "verificadores", "verify", "withdraw_verificador",.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import calculators  # noqa: F401  registers the operations
from academic_core.domain.circuits.mathlab import calculadoras_probabilidad  # noqa: F401  ML-9
from academic_core.domain.circuits.mathlab import calculadoras_senales  # noqa: F401  ML-14
from academic_core.domain.circuits.mathlab import calculadoras_polarizacion  # noqa: F401  ML-15
from academic_core.domain.circuits.mathlab import calculadoras_campos  # noqa: F401  ML-16
from academic_core.domain.circuits.mathlab import calculadoras_fisica  # noqa: F401  ML-22
from academic_core.domain.circuits.mathlab import calculadoras_demostraciones as calculadoras_dem  # noqa: F401  demostraciones
from academic_core.domain.circuits.mathlab import calculadoras_discreta_codigos_informacion  # noqa: F401  ML-17
from academic_core.domain.circuits.mathlab import calculadoras_deteccion  # noqa: F401  ML-18
from academic_core.domain.circuits.mathlab import calculadoras_aprende  # noqa: F401  ML-19
from academic_core.domain.circuits.mathlab import calculadoras_refuerzo  # noqa: F401  ML-20
from academic_core.domain.circuits.mathlab import calculadoras_finanzas  # noqa: F401  ML-21
from academic_core.domain.circuits.mathlab import calculadoras_elemental  # noqa: F401  auditoría 2026-10-17
from academic_core.domain.circuits.mathlab import calculadoras_geometria  # noqa: F401  geometría analítica
from academic_core.domain.circuits.mathlab import calculadoras_ejercicios  # noqa: F401  ML-10
from academic_core.domain.circuits.mathlab import calculadoras_pulido  # noqa: F401  ML-11
from academic_core.domain.circuits.mathlab import calculadoras_cotas_sup_inf  # noqa: F401  ML-24
from academic_core.domain.circuits.mathlab import calculadoras_euler_grandes_numeros  # noqa: F401  ML-25
from academic_core.domain.circuits.mathlab import calculadoras_grupos  # noqa: F401  ML-28  grupos
from academic_core.domain.circuits.mathlab import calculadoras_demostracion  # noqa: F401  ML-29  pruebas
from academic_core.domain.circuits.mathlab import derive_mv
from academic_core.domain.circuits.mathlab import mvexpr
from academic_core.domain.circuits.mathlab import polinomios_multivariables as poly
from academic_core.domain.circuits.mathlab import trace
from academic_core.domain.circuits.mathlab import verify
from academic_core.domain.circuits.mathlab.contrato import (
    CONTRACT_VERSION,
    ConvencionConjunto,
    Graph,
    Limites,
    Peticion,
    Resultado,
    Serie,
    calcular,
    comprobar_version,
    operaciones,
    registrar,
    registrar_verificador,
    verificadores,
    withdraw_verificador,
)
from academic_core.domain.circuits.mathlab.mvexpr import Expr, parse, parse_calculus, preview
from academic_core.domain.circuits.mathlab.trace import DETALLADO, PASO, RESUMEN, Trace
from academic_core.domain.circuits.mathlab.verify import Seal

#: phase implemented, per §10
FASE = "ML-0"
FASE_NOMBRE = "Cimientos"

#: the version of the §5.9 contract this package speaks
CONTRACT_VERSION = CONTRACT_VERSION

__all__ = [
    "CONTRACT_VERSION", "ConvencionConjunto", "DETALLADO", "Expr", "FASE", "FASE_NOMBRE", "Graph",
    "Limites", "PASO", "Peticion", "RESUMEN", "Resultado", "Seal", "Serie", "Trace",
    "calcular", "comprobar_version", "derive_mv", "mvexpr", "operaciones", "parse",
    "parse_calculus", "poly", "preview", "registrar", "registrar_verificador", "trace",
    "verificadores", "verify", "withdraw_verificador",
]
