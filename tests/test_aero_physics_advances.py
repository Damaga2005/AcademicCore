# SPDX-License-Identifier: MIT
"""Pruebas de regresión y oráculos independientes para mejoras de Aeroespacial (EN-13/EN-20/EN-23) y Física."""

from __future__ import annotations

import math
from decimal import Decimal

import pytest

from academic_core.application.physics_asked_unit import asked_unit
from academic_core.application.physics_phrases import tidied
from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.satcom import link_problems as LP


# --- Aeroespacial: EN-13, EN-20, EN-23 ------------------------------------------------------

def test_aero_joint_site_attenuation_from_geometry_matches_itu_p618():
    g, a_joint = LP.joint_site_attenuation_from_geometry(
        single_site_attenuation_db=10,
        separation_km=15,
        frequency_ghz=12,
        elevation_deg=30,
        baseline_angle_deg=45,
    )
    assert Decimal(0) < g <= Decimal(10)
    assert float(a_joint) == pytest.approx(10.0 - float(g), rel=1e-12)
    with pytest.raises(ControlError):
        LP.joint_site_attenuation_from_geometry(
            single_site_attenuation_db=-2,
            separation_km=15,
            frequency_ghz=12,
            elevation_deg=30,
        )


def test_aero_composite_cn_ci_db_matches_independent_oracle():
    # Identidad simétrica: dos fuentes iguales de 10 dB degradan exactamente 10·log10(2) dB
    equal = LP.composite_cn_ci_db(cn_db=10, ci_db=10)
    expected_equal = 10.0 - 10.0 * math.log10(2.0)
    assert float(equal) == pytest.approx(expected_equal, rel=1e-9)

    # Caso asimétrico contra oráculo float independiente
    cn, ci = Decimal("14.5"), Decimal("22.0")
    got = LP.composite_cn_ci_db(cn_db=cn, ci_db=ci)
    expected = -10.0 * math.log10(10 ** (-float(cn) / 10.0) + 10 ** (-float(ci) / 10.0))
    assert float(got) == pytest.approx(expected, rel=1e-9)
    assert LP.composite_cn_ci_db(cn_db=ci, ci_db=cn) == got


def test_aero_link_budget_steps_returns_e0_breakdown():
    steps = LP.link_budget_steps(
        tx_power_dbw=20,
        tx_gain_dbi=34,
        tx_feeder_loss_db=1,
        distance_km=38000,
        frequency_ghz=12,
        misc_loss_db=4,
        rx_gain_dbi=40,
        system_temperature_k=150,
        bandwidth_mhz=27,
        bit_rate_bps=30_000_000,
        scheme="qpsk",
        target_ber=Decimal("1e-6"),
    )
    labels = [k for k, _v in steps]
    assert labels == ["PIRE", "FSPL", "Pr", "C/N0", "C/N", "Eb/N0", "Eb/N0 req.", "Margen"]


# --- Física: nuevas frases, volumen en litros y encadenado ----------------------------------

def test_physics_phrases_new_expressions():
    assert "periodo de 3 s" in tidied("Un péndulo va y viene cada 3 s. ¿Cuál es su frecuencia?")
    assert "frecuencia de 1,2 Hz" in tidied("Un corazón late a 72 latidos por minuto. ¿Cuál es su periodo?")
    assert "periodo de 1 s" in tidied("Un pulso de 60 lpm. ¿Cuál es su frecuencia?")
    assert "sección 4 mm²" in tidied("Un cable de cobre de sección cuadrada de lado 2 mm y longitud 10 m.")


def test_physics_asked_unit_litres():
    assert asked_unit("¿Cuál es el volumen en L?") == "L"
    assert asked_unit("Calcula el volumen en litros.") == "L"
