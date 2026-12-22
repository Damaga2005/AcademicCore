# SPDX-License-Identifier: MIT
"""Datos que no pueden ser negativos. Lista cerrada de claves sin ambigüedad de signo."""

from __future__ import annotations

from typing import Any

from academic_core.domain.circuits.physics.contrato import error

NO_NEGATIVAS = frozenset({
    "frecuencia", "frecuencia_hz", "frecuencia_Hz", "frequencia_Hz", "f_rep_hz", "c_m_s",
    "massa_kg", "m_satelite_kg", "masa_nucleo_u", "area", "area_sensor_m2", "radio", "radio_stop_m",
    "resistencia_espira_Ohm", "longitud_propia_m",
    "T_inicial_K", "T_frio_in_K", "T_base_K", "T_fluido_K", "T_izquierda_K", "T_derecha_K",
    "T_borde_izquierda_K", "T_borde_derecha_K", "T_borde_arriba_K", "T_borde_abajo_K",
})


def rechazar_no_fisicos(entrada: dict[str, Any]) -> None:
    for clave, valor in entrada.items():
        if clave in NO_NEGATIVAS and isinstance(valor, (int, float)) and not isinstance(valor, bool) and valor < 0:
            raise error("DOMAIN", f"«{clave}» no puede ser negativa (se recibió {valor:g}).")
