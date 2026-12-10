# SPDX-License-Identifier: MIT
"""Validación oficial de espacio profundo: presupuesto Mars Pathfinder X-band (Toronto ECE422).

Fuente: «Mars Pathfinder X-band Downlink Budget» (notas ECE422, Prof. S. V. Hum, Univ.
Toronto, waves.utoronto.ca/prof/svhum/ece422/notes/pathfinder.pdf, SHA-256
E2F65B8F8CAAB4A80D06E92FC9712F13266212006D7D4AAD905728BC77068509, descargado 2026-12-10). Valores impresos: Wt = +10 dBW,
Gt = +24.0 dBi, EIRP = +34 dBW, FSPL = 276.6 dB, Gr = 68.0 dBi (reflector DSN de 34 m),
Wr = −174.6 dBW; f = 8420 MHz, distancia 191×10^6 km. La prosa imprime también la ganancia
ideal del reflector de 34 m sin eficiencia: 69.5 dBi.

El test transcribe enunciado y respuestas; calcula el motor. Tolerancia ±0.15 dB (impresos
a 0.1 dB y λ redondeada a 3.56 cm en la fuente; el motor usa c exacta).
"""

from __future__ import annotations

from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.satcom import link_problems as LP


def test_ganancia_dsn_34m():
    # Ideal (η=1) impreso en prosa: 69.5 dBi. Con η=70% impreso en la tabla: 68.0 dBi.
    ideal = LP.gain_from_diameter_db(diameter_m=34, efficiency=1, frequency_ghz=D("8.42"))
    assert abs(ideal - D("69.5")) <= D("0.15")
    real = LP.gain_from_diameter_db(diameter_m=34, efficiency=D("0.70"), frequency_ghz=D("8.42"))
    assert abs(real - D("68.0")) <= D("0.15")


def test_pathfinder_recibe_menos_174_6():
    r = LP.friis_received_power_dbw(eirp_dbw=34, distance_km=D("191000000"), frequency_ghz=D("8.42"),
                                    other_losses_db=(), rx_gain_dbi=68)
    assert abs(r.fspl_db - D("276.6")) <= D("0.15")
    assert abs(r.received_power_dbw - D("-174.6")) <= D("0.15")


@pytest.mark.parametrize("call", [
    lambda: LP.friis_received_power_dbw(eirp_dbw=34, distance_km=0, frequency_ghz=D("8.42"),
                                        other_losses_db=(), rx_gain_dbi=68),
    lambda: LP.friis_received_power_dbw(eirp_dbw=34, distance_km=1000, frequency_ghz=D("8.42"),
                                        other_losses_db=(4, -1), rx_gain_dbi=68),
    lambda: LP.friis_received_power_dbw(eirp_dbw=34, distance_km=1000, frequency_ghz=D("8.42"),
                                        other_losses_db=2.5, rx_gain_dbi=68),
])
def test_dominio(call):
    with pytest.raises(ControlError):
        call()