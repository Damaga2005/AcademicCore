# SPDX-License-Identifier: MIT
"""Pérdidas de apuntamiento y polarización: valores de definición y oráculo float (sin caso oficial).

Apuntamiento: aproximación parabólica 12·(θ/θ_3dB)², que vale 3 dB en θ = θ_3dB/2 por
construcción. Polarización lineal ideal: −10·log10(cos²φ); en φ = ±90° el motor falla cerrado
(UNSUPPORTED) en vez de recortar. Sin ejercicio oficial: EN-15 sigue PARCIAL (el multicamino
continúa sin modelo), pero pointing/PLF dejan de ser solo etiquetas.
"""

from __future__ import annotations

import math
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.satcom import link_problems as LP


def test_apuntamiento_puntos_de_definicion_exactos():
    assert LP.pointing_loss_db(off_axis_deg=0, beamwidth_3db_deg=2) == 0
    assert LP.pointing_loss_db(off_axis_deg=1, beamwidth_3db_deg=2) == 3      # θ = θ_3dB/2 -> 3 dB
    assert LP.pointing_loss_db(off_axis_deg=2, beamwidth_3db_deg=2) == 12     # θ = θ_3dB -> 12 dB
    got = LP.pointing_loss_db(off_axis_deg=D("0.3"), beamwidth_3db_deg=1)
    assert abs(float(got) - 12 * 0.09) < 1e-12


def test_polarizacion_contra_oraculo_float():
    for phi in (0, 10, 30, 45, 60, 80):
        got = LP.polarization_loss_db(mismatch_deg=phi)
        expected = -10 * math.log10(math.cos(math.radians(phi)) ** 2)
        assert abs(float(got) - expected) <= 1e-12 * max(1.0, expected), phi
    # Simetría: el signo del desajuste no cambia la pérdida.
    assert LP.polarization_loss_db(mismatch_deg=-45) == LP.polarization_loss_db(mismatch_deg=45)


@pytest.mark.parametrize("call", [
    lambda: LP.pointing_loss_db(off_axis_deg=D("-0.5"), beamwidth_3db_deg=2),
    lambda: LP.pointing_loss_db(off_axis_deg=1, beamwidth_3db_deg=0),
    lambda: LP.pointing_loss_db(off_axis_deg=1, beamwidth_3db_deg=D("-2")),
    lambda: LP.pointing_loss_db(off_axis_deg=1.0, beamwidth_3db_deg=2),       # float no Decimal/int
    lambda: LP.polarization_loss_db(mismatch_deg=90),                          # cruzadas: pérdida infinita
    lambda: LP.polarization_loss_db(mismatch_deg=-90),
    lambda: LP.polarization_loss_db(mismatch_deg=91),
    lambda: LP.polarization_loss_db(mismatch_deg=D("135")),
    lambda: LP.polarization_loss_db(mismatch_deg=45.0),                        # float no Decimal/int
])
def test_dominio(call):
    with pytest.raises(ControlError):
        call()