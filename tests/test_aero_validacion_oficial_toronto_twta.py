# SPDX-License-Identifier: MIT
"""Validación oficial de saturación TWTA: Toronto ECE422, notas 23 Satellite Links (eq. 1).

Fuente: «Satellite Links» (ECE422, Prof. S. V. Hum, Univ. Toronto,
waves.utoronto.ca/prof/svhum/ece422/notes/23-satellite.pdf, SHA-256
B2121C08696A90B1F8C5909CF870E29F2F5198D0BE8C690AE3111F7A367F0ADD, descargado 2026-12-10).
La nota da el modelo Wout/Wsat = 4(Pin/Psat)/[1+(Pin/Psat)]² y el ejemplo impreso:
ganancia nominal del transpondedor 30 dB, salida saturada 35 dBW; con entrada de 10 dBW la
salida lineal sería 40 dBW pero la real es 35 dBW («fully saturated»); la compresión empieza
hacia 5 dBW de entrada (donde la lineal daría 35 dBW).

El test transcribe solo lo impreso (Pin, ganancia nominal, Wsat); Psat lo deriva el motor.
Tolerancia ±0.15 dB en la salida saturada (impreso a entero de dB); el motor da 34.93 dBW.
"""

from __future__ import annotations

from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.satcom import link_problems as LP


def test_toronto_twta_saturado_a_10dbw():
    got = LP.saleh_output_power_dbw(input_power_dbw=10, small_signal_gain_db=30, saturated_output_dbw=35)
    assert abs(got - D("35")) <= D("0.15")


def test_toronto_twta_compresion_empieza_hacia_5dbw():
    # Impreso: a 5 dBW la lineal daría 35 dBW y ahí «begins to compress»: la real va >1 dB por debajo.
    got = LP.saleh_output_power_dbw(input_power_dbw=5, small_signal_gain_db=30, saturated_output_dbw=35)
    assert got < D("34")
    assert got > D("32")  # pero aún lejos de la saturación profunda


@pytest.mark.parametrize("call", [
    lambda: LP.saleh_output_power_dbw(input_power_dbw=10.0, small_signal_gain_db=30, saturated_output_dbw=35),
    lambda: LP.saleh_output_power_dbw(input_power_dbw=10, small_signal_gain_db=True, saturated_output_dbw=35),
])
def test_dominio(call):
    with pytest.raises(ControlError):
        call()