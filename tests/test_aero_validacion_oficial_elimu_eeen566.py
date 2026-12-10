# SPDX-License-Identifier: MIT
"""Validación oficial (lab universitario): EEEN 566 Virtual Laboratory, Parabolic Antenna.

Fuente: «Parabolic Antenna Characteristics — Virtual Laboratory for EEEN 566»
(eeen566.elimu.com/Labs/Antennas/ParabolicAntennaVirtual_laboratory(3).html, consultado
2026-12-10). Parámetros por defecto del simulador: D = 1.0 m, f = 10 GHz, η = 60%
(f/D = 0.40). Resultados calculados impresos en la página: Gain 38.2 dBi, 3dB Beamwidth
2.1°, λ = 30.0 mm. La teoría de la página da θ_3dB ≈ 70λ/D (grados).

El test transcribe D, f, η y las dos cifras impresas; calcula el motor. Tolerancias
±0.15 dB (ganancia, 1 decimal impreso) y ±0.05° (beamwidth, 1 decimal impreso).
"""

from __future__ import annotations

from decimal import Decimal as D

from academic_core.domain.circuits.satcom import link_problems as LP
from academic_core.domain.circuits.satcom.antennas import beamwidth_approx_deg
from academic_core.domain.circuits.satcom.constants import wavelength_m


def test_eeen566_ganancia_y_beamwidth_por_defecto():
    gain = LP.gain_from_diameter_db(diameter_m=1, efficiency=D("0.60"), frequency_ghz=10)
    assert abs(gain - D("38.2")) <= D("0.15")
    beam = beamwidth_approx_deg(D(1), wavelength_m(D("10000000000"))).value
    assert abs(beam - D("2.1")) <= D("0.05")