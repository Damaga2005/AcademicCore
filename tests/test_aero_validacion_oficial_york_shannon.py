# SPDX-License-Identifier: MIT
"""Validación oficial Shannon: York CSE3213 Winter 2010, Chapter 3 (ejemplos resueltos).

Fuente: «CSE3213_07_digitalsignals_w2010.pdf» (York Univ., archivo del curso 2009-10/3213,
SHA-256 6DCDF4350668FA78DD11C411B3DE3096C3F1DC0B47AF14B548020BF102D72EBE, descargado
2026-12-10), diapositivas 22-23 «Data Rate Limits».

Ejemplo 1 (línea telefónica): B = 3000 Hz (300 a 3300 Hz), SNR = 35 dB (3162 impreso).
Impreso: C = 3000·log2(3163) = 3000 × 11.62 = 34,860 bps.
Ejemplo 2: B = 1 MHz, SNR = 63. Impreso: C = 10^6·log2(64) = 6 Mbps.

El test solo transcribe B y SNR tal como los da el enunciado; calcula el motor. Tolerancias
desde el redondeo impreso: ±30 bps en el ejemplo 1 (11.62 lleva ±0.005, ×3000 = ±15, con
margen) y ±1000 bps en el ejemplo 2 (6 Mbps impreso a la unidad de Mbps en la cifra).
"""

from __future__ import annotations

from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.satcom import link_problems as LP


def test_york_shannon_linea_telefonica():
    got = LP.shannon_max_rate_bps(bandwidth_hz=3000, snr_linear=3162)
    assert abs(got - D("34860")) <= D("30")


def test_york_shannon_canal_1mhz_snr63():
    got = LP.shannon_max_rate_bps(bandwidth_hz=1_000_000, snr_linear=63)
    assert abs(got - D("6000000")) <= D("1000")


@pytest.mark.parametrize("call", [
    lambda: LP.shannon_max_rate_bps(bandwidth_hz=0, snr_linear=63),
    lambda: LP.shannon_max_rate_bps(bandwidth_hz=3000, snr_linear=D("-1")),
    lambda: LP.shannon_max_rate_bps(bandwidth_hz=3000.0, snr_linear=63),
    lambda: LP.shannon_max_rate_bps(bandwidth_hz=3000, snr_linear=True),
])
def test_dominio(call):
    with pytest.raises(ControlError):
        call()