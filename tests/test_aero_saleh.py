# SPDX-License-Identifier: MIT
"""Saleh AM/AM y AM/PM (TWTA): oráculo float, saturación y compresión de 1 dB (sin caso oficial).

Los coeficientes son datos del enunciado (dispositivo concreto); aquí se usan valores como
datos y el motor los consume sin conocerlos. Se comprueba contra la transcripción float del
modelo, los límites (ganancia en pequeña señal αa, saturación αa/βa, fase acotada), que la
ganancia decrece con Ai y que en el punto de compresión la ganancia cae exactamente 1 dB.
El ítem PH-14 del inventario pasa de HUECO a ORACULO.
"""

from __future__ import annotations

import math
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.satcom import link_problems as LP

# Coeficientes como datos de enunciado (dispositivo TWTA arbitrario, no constantes universales).
AA, BA = D("2.1587"), D("1.1517")
AP, BP = D("4.0033"), D("9.1040")


def test_valores_contra_oraculo_float():
    for ai in (0, D("0.1"), D("0.5"), D("1"), D("2.5")):
        f = float(ai)
        got = LP.saleh_am_am(input_amplitude=ai, alpha_a=AA, beta_a=BA)
        assert abs(float(got) - float(AA) * f / (1 + float(BA) * f * f)) <= 1e-12 * max(1.0, float(got)), ai
        got_p = LP.saleh_am_pm_phase_rad(input_amplitude=ai, alpha_phi=AP, beta_phi=BP)
        assert abs(float(got_p) - float(AP) * f * f / (1 + float(BP) * f * f)) <= 1e-12 * max(1.0, abs(float(got_p))), ai


def test_limites_saturacion_y_ganancia_decreciente():
    # Pequeña señal: Ao/Ai -> αa. Fase: Φ -> αφ/βφ cuando Ai crece.
    small = LP.saleh_am_am(input_amplitude=D("0.0001"), alpha_a=AA, beta_a=BA) / D("0.0001")
    assert abs(float(small) - float(AA)) <= 1e-6 * float(AA)
    # El AM/AM de Saleh tiene máximo en Ai = 1/sqrt(βa) (Ao_max = αa/(2·sqrt(βa))) y después
    # decrece en sobreexcitación: Ao(100) queda muy por debajo del máximo.
    a_peak = 1 / math.sqrt(float(BA))
    peak = float(LP.saleh_am_am(input_amplitude=D(str(a_peak)), alpha_a=AA, beta_a=BA))
    assert abs(peak - float(AA) / (2 * math.sqrt(float(BA)))) <= 1e-9 * peak
    big = float(LP.saleh_am_am(input_amplitude=100, alpha_a=AA, beta_a=BA))
    assert big < 0.05 * peak
    big_p = float(LP.saleh_am_pm_phase_rad(input_amplitude=100, alpha_phi=AP, beta_phi=BP))
    assert abs(big_p - float(AP) / float(BP)) <= 1e-3 * float(AP) / float(BP)
    # La ganancia de amplitud decrece con Ai (compresión) y la fase crece hacia su asíntota.
    gains = []
    phases = []
    for ai in (D("0.1"), D("0.5"), D("1"), D("2")):
        gains.append(float(LP.saleh_am_am(input_amplitude=ai, alpha_a=AA, beta_a=BA)) / float(ai))
        phases.append(float(LP.saleh_am_pm_phase_rad(input_amplitude=ai, alpha_phi=AP, beta_phi=BP)))
    assert gains == sorted(gains, reverse=True) and gains[0] < float(AA)
    assert phases == sorted(phases)


def test_punto_de_compresion_1db():
    ai_1db = LP.saleh_1db_compression_input_amplitude(beta_a=BA)
    expected = math.sqrt((10 ** 0.05 - 1) / float(BA))
    assert abs(float(ai_1db) - expected) <= 1e-12 * expected
    # En ese punto, la ganancia del AM/AM es αa·10^(-1/20): exactamente 1 dB menos.
    out = LP.saleh_am_am(input_amplitude=ai_1db, alpha_a=AA, beta_a=BA)
    gain_db = 20 * math.log10(float(out) / float(ai_1db) / float(AA))
    assert abs(gain_db + 1.0) < 1e-9


def test_lineal_si_beta_cero():
    got = LP.saleh_am_am(input_amplitude=D("0.7"), alpha_a=AA, beta_a=0)
    assert got == AA * D("0.7")


@pytest.mark.parametrize("call", [
    lambda: LP.saleh_am_am(input_amplitude=D("-1"), alpha_a=AA, beta_a=BA),
    lambda: LP.saleh_am_am(input_amplitude=1, alpha_a=0, beta_a=BA),
    lambda: LP.saleh_am_am(input_amplitude=1, alpha_a=AA, beta_a=D("-0.1")),
    lambda: LP.saleh_am_pm_phase_rad(input_amplitude=1, alpha_phi=AP, beta_phi=D("-1")),
    lambda: LP.saleh_am_pm_phase_rad(input_amplitude=1.0, alpha_phi=AP, beta_phi=BP),   # float no Decimal/int
    lambda: LP.saleh_1db_compression_input_amplitude(beta_a=0),
    lambda: LP.saleh_1db_compression_input_amplitude(beta_a=D("-1.1517")),
])
def test_dominio(call):
    with pytest.raises(ControlError):
        call()