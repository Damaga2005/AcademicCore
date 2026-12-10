# SPDX-License-Identifier: MIT
"""Ancho ocupado de enlace (pasobanda) B = (1+α)·Rs: puntos de definición y dominio (sin caso oficial).

La entrada ``satcom.link_problems.link_occupied_bandwidth_mhz`` calcula (1+α)·Rs
(pasobanda) directamente: la guarda de capas F8-P5 prohíbe a satcom importar comms/pulse. Se comprueba en α = 0 (B = Rs),
α = 1 (B = 2·Rs) y un caso decimal exacto, más el dominio α ∈ [0, 1]. La pregunta NPTEL S6-P7
sigue excluida (opciones incompletas): PH-13 permanece PARCIAL.
"""

from __future__ import annotations

from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.satcom import link_problems as LP


def test_puntos_de_definicion():
    assert LP.link_occupied_bandwidth_mhz(symbol_rate_msps=30, rolloff=0) == 30
    assert LP.link_occupied_bandwidth_mhz(symbol_rate_msps=30, rolloff=1) == 60
    assert LP.link_occupied_bandwidth_mhz(symbol_rate_msps=30, rolloff=D("0.35")) == D("40.5")
    got = LP.link_occupied_bandwidth_mhz(symbol_rate_msps=D("36.5"), rolloff=D("0.2"))
    assert abs(float(got) - 36.5 * 1.2) < 1e-12


@pytest.mark.parametrize("call", [
    lambda: LP.link_occupied_bandwidth_mhz(symbol_rate_msps=0, rolloff=D("0.35")),
    lambda: LP.link_occupied_bandwidth_mhz(symbol_rate_msps=D("-30"), rolloff=D("0.35")),
    lambda: LP.link_occupied_bandwidth_mhz(symbol_rate_msps=30, rolloff=D("-0.1")),
    lambda: LP.link_occupied_bandwidth_mhz(symbol_rate_msps=30, rolloff=D("1.1")),
    lambda: LP.link_occupied_bandwidth_mhz(symbol_rate_msps=30.0, rolloff=D("0.35")),   # float no Decimal/int
    lambda: LP.link_occupied_bandwidth_mhz(symbol_rate_msps=30, rolloff=0.35),          # float no Decimal/int
    lambda: LP.link_occupied_bandwidth_mhz(symbol_rate_msps=True, rolloff=D("0.35")),
])
def test_dominio(call):
    with pytest.raises(ControlError):
        call()