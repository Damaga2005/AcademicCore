# SPDX-License-Identifier: MIT
"""PHYSICS_LAB: Laboratorio de Física para la Ingeniería (AcademicCore).

Módulos de física clásica, ondas, oscilaciones y metrología.
Contrato unificado:
    from academic_core.domain.circuits.physics import calcular, PeticionFisica, ResultadoFisica
"""

from academic_core.domain.circuits.physics.calculadoras import OPERACIONES, calcular
from academic_core.domain.circuits.physics.contrato import (
    CONTRACT_VERSION,
    ModeloFisico,
    PeticionFisica,
    ResultadoFisica,
)
from academic_core.domain.circuits.physics.corrector import Correccion, Diagnostico, diagnosticar
from academic_core.domain.circuits.physics.enunciado import (
    BorradorEnunciado,
    proponer_borrador,
    proponer_borrador_apartados,
    recomendar_operaciones,
)
from academic_core.domain.circuits.physics.inventario import MAPA_PHY, phy_de_operacion
from academic_core.domain.circuits.physics.muestras import audita_laboratorio_fisica

__all__ = [
    "calcular",
    "PeticionFisica",
    "ResultadoFisica",
    "ModeloFisico",
    "OPERACIONES",
    "CONTRACT_VERSION",
    "audita_laboratorio_fisica",
    "BorradorEnunciado",
    "proponer_borrador",
    "proponer_borrador_apartados",
    "recomendar_operaciones",
    "Correccion",
    "Diagnostico",
    "diagnosticar",
    "MAPA_PHY",
    "phy_de_operacion",
]
