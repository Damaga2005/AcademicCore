# SPDX-License-Identifier: MIT
"""Optimizador bielíptico (Oleada 4, capa 61).

Oráculos independientes: rejilla densa en log(rb) con las fórmulas de
vis-viva escritas en float dentro del test (bruta y sin el optimizador del
motor) y el límite asintótico analítico cuando rb→∞,
Δv∞ = (√2−1)(vc1+vc2), contrastado también contra el motor en rb=1e5·r2.
"""

from __future__ import annotations

import math
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.orbital import maneuvers as M

MU = D(398600441800000)
MU_F = 398600441800000.0


def _dv_bielliptica_float(r1, r2, rb):
    vc1 = math.sqrt(MU_F / r1)
    vc2 = math.sqrt(MU_F / r2)
    a1 = (r1 + rb) / 2.0
    a2 = (r2 + rb) / 2.0
    v1p = math.sqrt(MU_F * (2.0 / r1 - 1.0 / a1))
    v1a = math.sqrt(MU_F * (2.0 / rb - 1.0 / a1))
    v2a = math.sqrt(MU_F * (2.0 / rb - 1.0 / a2))
    v2p = math.sqrt(MU_F * (2.0 / r2 - 1.0 / a2))
    return abs(v1p - vc1) + abs(v2a - v1a) + abs(vc2 - v2p)


def _min_rejilla(r1, r2):
    lo = max(r1, r2)
    best = None
    for k in range(401):
        rb = lo * (1e4 ** (k / 400.0))
        dv = _dv_bielliptica_float(r1, r2, rb)
        if best is None or dv < best[1]:
            best = (rb, dv)
    return best


def test_optimo_contra_rejilla_densa():
    for r1, r2 in [(7000000.0, 35000000.0), (7000000.0, 140000000.0)]:
        opt = M.bielliptic_optimize_apogee(
            r1_m=D(str(r1)), r2_m=D(str(r2)), mu_m3_s2=MU)
        rb_grid, dv_grid = _min_rejilla(r1, r2)
        assert float(opt.dv_total_m_s) <= dv_grid * 1.015
        assert float(opt.dv_total_m_s) >= dv_grid * 0.98


def test_asintota_y_ahorro():
    vc1 = math.sqrt(MU_F / 7000000.0)
    vc2 = math.sqrt(MU_F / 140000000.0)
    asym = (math.sqrt(2.0) - 1.0) * (vc1 + vc2)
    far = M.bielliptic_transfer(D(7000000), D(140000000),
                                D(140000000) * D(100000), MU)
    assert abs(float(far.dv_total_m_s) / asym - 1) < 0.001
    opt = M.bielliptic_optimize_apogee(
        r1_m=D(7000000), r2_m=D(140000000), mu_m3_s2=MU)
    assert float(opt.dv_total_m_s) >= asym * (1 - 1e-6)
    assert float(opt.saving_fraction) > 0.04
    assert float(opt.dv_total_m_s) < float(opt.dv_hohmann_m_s)


def test_degenera_a_hohmann_y_dominio():
    opt = M.bielliptic_optimize_apogee(
        r1_m=D(35000000), r2_m=D(7000000), mu_m3_s2=MU)
    assert abs(float(opt.saving_fraction)) < 1e-6
    igual = M.bielliptic_optimize_apogee(
        r1_m=D(7000000), r2_m=D(7000000), mu_m3_s2=MU)
    assert float(igual.dv_total_m_s) == 0.0
    with pytest.raises(ControlError):
        M.bielliptic_optimize_apogee(r1_m=D(0), r2_m=D(7000000), mu_m3_s2=MU)