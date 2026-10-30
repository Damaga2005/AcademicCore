# SPDX-License-Identifier: MIT
"""PHYSICS_LAB: Laboratorio de Física para la Ingeniería (AcademicCore).

Módulos de física clásica, ondas, oscilaciones y metrología.
Contrato unificado:
    from academic_core.domain.engineering.physics import calcular, PeticionFisica, ResultadoFisica
"""

from academic_core.domain.engineering.physics.calculadoras import OPERACIONES, calcular
from academic_core.domain.engineering.physics.contrato import (
    CONTRACT_VERSION,
    PeticionFisica,
    ResultadoFisica,
)
from academic_core.domain.engineering.physics.muestras import audita_laboratorio_fisica

__all__ = [
    "calcular",
    "PeticionFisica",
    "ResultadoFisica",
    "OPERACIONES",
    "CONTRACT_VERSION",
    "audita_laboratorio_fisica",
]
