# SPDX-License-Identifier: MIT
"""Flujo integral AE-8/AP-8 desde las tablas .asc empaquetadas (capa 263).

Oráculos: nodo exacto de la tabla cruda (primer nodo L del mapa de
0,04 MeV en ae8max: log10(586887,267...) = 5907/1024 del fichero),
monotonía en energía del flujo integral y decrecimiento con B/B0,
suma telescópica de fluencias por bin y dominio cerrado."""

from __future__ import annotations

import math

import pytest

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.orbital.spacecraft_systems import (
    ap8_ae8_bin_fluences_cm2,
    ap8_ae8_integral_flux_cm2_s,
)


def test_nodo_exacto_tabla_cruda():
    f = ap8_ae8_integral_flux_cm2_s(species="electron", solar="max",
                                    energy_mev=0.04, l_value=1.2, b_b0=1.0)
    assert f == pytest.approx(10.0 ** (5907 / 1024), rel=1e-12)


def test_monotonia_energia_y_bb0():
    es = [0.5, 1.0, 2.0, 4.0]
    fs = [ap8_ae8_integral_flux_cm2_s(species="electron", solar="max",
                                      energy_mev=e, l_value=3.0, b_b0=1.0)
          for e in es]
    assert all(a > b > 0 for a, b in zip(fs, fs[1:]))
    ps = [ap8_ae8_integral_flux_cm2_s(species="proton", solar="max",
                                      energy_mev=20.0, l_value=3.0, b_b0=bb)
          for bb in (1.0, 1.5, 2.0)]
    assert ps[0] > ps[1] > ps[2] > 0.0
    assert ap8_ae8_integral_flux_cm2_s(
        species="electron", solar="max", energy_mev=0.04,
        l_value=1.1, b_b0=1.0) == 0.0


def test_bin_fluencias_telescopicas():
    from decimal import Decimal as D

    edges = (D("0.5"), D("1"), D("2"), D("4"))
    bins = ap8_ae8_bin_fluences_cm2(species="electron", solar="max",
                                    energy_edges_mev=edges, l_value=3.0,
                                    b_b0=1.0)
    assert len(bins) == 3 and all(b >= 0 for b in bins)
    f_lo = ap8_ae8_integral_flux_cm2_s(species="electron", solar="max",
                                       energy_mev=0.5, l_value=3.0, b_b0=1.0)
    f_hi = ap8_ae8_integral_flux_cm2_s(species="electron", solar="max",
                                       energy_mev=4.0, l_value=3.0, b_b0=1.0)
    assert float(sum(bins)) == pytest.approx(f_lo - f_hi, rel=1e-12)


def test_dominio_cerrado():
    with pytest.raises(ControlError):
        ap8_ae8_integral_flux_cm2_s(species="photon", solar="max",
                                    energy_mev=1.0, l_value=3.0, b_b0=1.0)
    with pytest.raises(ControlError):
        ap8_ae8_integral_flux_cm2_s(species="electron", solar="mid",
                                    energy_mev=1.0, l_value=3.0, b_b0=1.0)
    with pytest.raises(ControlError):  # bajo el mínimo de la tabla
        ap8_ae8_integral_flux_cm2_s(species="electron", solar="max",
                                    energy_mev=0.01, l_value=3.0, b_b0=1.0)
    with pytest.raises(ControlError):  # sobre el máximo de protones
        ap8_ae8_integral_flux_cm2_s(species="proton", solar="max",
                                    energy_mev=800.0, l_value=3.0, b_b0=1.0)
    with pytest.raises(ControlError):
        ap8_ae8_integral_flux_cm2_s(species="proton", solar="max",
                                    energy_mev=20.0, l_value=-1.0, b_b0=1.0)
    with pytest.raises(ControlError):
        ap8_ae8_bin_fluences_cm2(species="electron", solar="max",
                                 energy_edges_mev=(2.0, 1.0), l_value=3.0,
                                 b_b0=1.0)

