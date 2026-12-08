# SPDX-License-Identifier: MIT
"""AE-A03 UP-24: diagrama de referencia S.465-6 de estación terrena. Sin caso oficial: ORACULO.

Comprobaciones:
- valores del propio texto: G(1°) = 32 dBi y G(48°⁻) = 32 − 25·log 48 ≈ −10,03 dBi, prácticamente
  continua con el −10 dBi de la meseta;
- la envolvente S.580 (29 − 25·log φ) queda 3 dB por debajo de S.465 entre φmin y 20°;
- la Nota 4 coincide con el diagrama general en D/λ = 100 y φ ≥ 1°;
- dominio, Nota 5 y lóbulo principal (UNSUPPORTED).
"""

from __future__ import annotations

from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.satcom.link_problems import (
    earth_station_reference_pattern_dbi as G,
    earth_station_sidelobe_envelope_dbi as S580,
)


def test_valores_del_texto():
    assert G(off_axis_deg=1, d_over_lambda=200) == 32
    assert G(off_axis_deg=48, d_over_lambda=200) == -10
    assert G(off_axis_deg=180, d_over_lambda=200) == -10
    assert abs(G(off_axis_deg=D("47.999999"), d_over_lambda=200) + 10) < D("0.04")


@pytest.mark.parametrize("phi", [1, 2, 5, 10, 20])
def test_s580_tres_db_por_debajo(phi):
    assert G(off_axis_deg=phi, d_over_lambda=150) - S580(off_axis_deg=phi, d_over_lambda=150) == 3


def test_nota4_igual_en_d_lambda_100():
    for phi in (1, 10, 47, 48, 120):
        assert abs(G(off_axis_deg=phi, d_over_lambda=100, pre_1993_network=True)
                   - G(off_axis_deg=phi, d_over_lambda=100)) < D("1E-40")


def test_phimin():
    with pytest.raises(ControlError) as e:
        G(off_axis_deg=D("1.9"), d_over_lambda=50)          # φmin = 100/50 = 2°
    assert e.value.status == ControlStatus.UNSUPPORTED
    assert abs(G(off_axis_deg=2, d_over_lambda=50) - (32 - 25 * D(2).log10())) < D("1E-25")
    # D/λ = 20 < 50: φmin = max(2, 114·20^−1,09) ≈ 4,353°
    with pytest.raises(ControlError):
        G(off_axis_deg=D("4.35"), d_over_lambda=20)
    G(off_axis_deg=D("4.36"), d_over_lambda=20)
    # Nota 5: D/λ < 33,3, φmin = 2,5° (sustituye al anterior)
    G(off_axis_deg=D("2.5"), d_over_lambda=20, receiving_coordination=True)


def test_dominio():
    for kw in (dict(off_axis_deg=-1, d_over_lambda=100), dict(off_axis_deg=181, d_over_lambda=100),
               dict(off_axis_deg=10, d_over_lambda=0)):
        with pytest.raises(ControlError):
            G(**kw)
    with pytest.raises(ControlError) as e:
        G(off_axis_deg=10, d_over_lambda=101, pre_1993_network=True)
    assert e.value.status == ControlStatus.UNSUPPORTED
