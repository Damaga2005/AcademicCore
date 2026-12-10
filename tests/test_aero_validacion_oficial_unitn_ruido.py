# SPDX-License-Identifier: MIT
"""Validación oficial de potencia de ruido de cascada: Univ. Trento, Examples_Noise_Figure Ej.1 Q4.

Fuente: «Examples_Noise_Figure.pdf» (G. Sacchi, Univ. Trento — DISI), Ejemplo #1: atenuador
A = 10 dB seguido de amplificador G = 20 dB con temperatura de ruido TG = 500 K (y orden
invertido en Q3). Q4 pregunta la potencia de ruido disponible a la salida con B = 10 MHz y
fuente a TS = 0. Impreso: TQ = 7610 K y N0 = −109 dBW en la primera configuración;
TQ ≈ 526 K y N0 = −121 dBW al invertir (la fuente usa k = 1.38e-23 y redondea a dB entero).

El test transcribe ganancias por etapa, TQ impresas, TS = 0 y B; calcula el motor. Tolerancia
±1 dB, la que impone el redondeo a entero de la fuente más su k redondeada a 1.38e-23
(el motor usa k exacta: −109.79 y −121.39 dBW).
"""

from __future__ import annotations

from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.satcom import link_problems as LP


def test_unitn_ej1_q4_orden_atenuador_primero():
    got = LP.cascade_output_noise_power_dbw(stage_gains_db=(-10, 20), equivalent_temperature_k=7610,
                                            source_temperature_k=0, bandwidth_hz=10_000_000)
    assert abs(got - D("-109")) <= D("1")


def test_unitn_ej1_q4_orden_invertido():
    got = LP.cascade_output_noise_power_dbw(stage_gains_db=(20, -10), equivalent_temperature_k=526,
                                            source_temperature_k=0, bandwidth_hz=10_000_000)
    assert abs(got - D("-121")) <= D("1")


@pytest.mark.parametrize("call", [
    lambda: LP.cascade_output_noise_power_dbw(stage_gains_db=(), equivalent_temperature_k=7610,
                                              source_temperature_k=0, bandwidth_hz=10_000_000),
    lambda: LP.cascade_output_noise_power_dbw(stage_gains_db=(-10, 20), equivalent_temperature_k=D("-1"),
                                              source_temperature_k=0, bandwidth_hz=10_000_000),
    lambda: LP.cascade_output_noise_power_dbw(stage_gains_db=(-10, 20), equivalent_temperature_k=7610,
                                              source_temperature_k=D("-290"), bandwidth_hz=10_000_000),
    lambda: LP.cascade_output_noise_power_dbw(stage_gains_db=(-10, 20.0), equivalent_temperature_k=7610,
                                              source_temperature_k=0, bandwidth_hz=10_000_000),
])
def test_dominio(call):
    with pytest.raises(ControlError):
        call()