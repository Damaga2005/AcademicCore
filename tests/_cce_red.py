# SPDX-License-Identifier: MIT
"""Compatibilidad: los modelos de la asignatura viven ya en el motor
(``academic_core.domain.circuits.circuits.bjt_asignatura``, 2026-11-29); este módulo solo los
reexporta para pruebas que todavía no se han migrado."""

from academic_core.domain.circuits.circuits.bjt_asignatura import (  # noqa: F401
    Sol, dec, margenes, pilas_de, resuelve,
)
