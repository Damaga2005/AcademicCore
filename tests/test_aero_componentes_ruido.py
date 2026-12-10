# SPDX-License-Identifier: MIT
"""Componentes de ruido: spillover, temperatura de antena por suma y Friis en dB (sin caso oficial).

Oráculos float independientes de cada fórmula. La cascada Friis en dB se contrasta además
con la primitiva lineal friis_temperature cuando ninguna etapa es ideal (NF = 0), y con el
caso límite de una sola etapa (F = NF). RU-07 sigue PARCIAL (sin modelo de Sol) y RU-04
sigue ORACULO con la entrada en dB añadida.
"""

from __future__ import annotations

import math
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.satcom import link_problems as LP
from academic_core.domain.circuits.satcom.noise import friis_temperature


def test_spillover_y_suma_antena():
    assert LP.spillover_temperature_k(ground_temperature_k=300, spillover_fraction=0) == 0
    assert LP.spillover_temperature_k(ground_temperature_k=300, spillover_fraction=1) == 300
    assert LP.spillover_temperature_k(ground_temperature_k=290, spillover_fraction=D("0.02")) == D("5.8")
    total = LP.antenna_temperature_k(
        sky_temperature_k=LP.sky_temperature_from_attenuation_k(mean_atmospheric_temperature_k=280,
                                                               attenuation_db=3),
        spillover_k=LP.spillover_temperature_k(ground_temperature_k=290, spillover_fraction=D("0.02")),
        cosmic_temperature_k=D("2.7"))
    expected = 280 * (1 - 10 ** -0.3) + 5.8 + 2.7
    assert abs(float(total) - expected) < 1e-9


def _friis_float(stages_db, t0=290.0):
    te = 0.0
    gprod = 1.0
    for g_db, nf_db in stages_db:
        te_i = t0 * (10 ** (nf_db / 10) - 1)
        te += te_i / gprod
        gprod *= 10 ** (g_db / 10)
    return te, 1 + te / t0


def test_friis_db_contra_oraculo_y_primitiva():
    stages = ((10, 3), (20, 5), (30, 10))
    r = LP.friis_cascade_from_db(stages=stages)
    te_f, f_f = _friis_float(stages)
    assert abs(float(r.equivalent_temperature_k) - te_f) <= 1e-12 * te_f
    assert abs(float(r.factor_linear) - f_f) <= 1e-12 * f_f
    assert abs(float(r.factor_db) - 10 * math.log10(f_f)) < 1e-12
    # Misma cascada por la primitiva lineal (ninguna etapa ideal): mismo Te.
    lin = tuple((D(10) ** (D(str(g)) / 10), D(290) * (D(10) ** (D(str(nf)) / 10) - 1)) for g, nf in stages)
    assert abs(float(r.equivalent_temperature_k) - float(friis_temperature(lin))) <= 1e-12 * te_f


def test_friis_db_casos_limite():
    one = LP.friis_cascade_from_db(stages=((40, 3),))
    assert abs(float(one.factor_linear) - 10 ** 0.3) < 1e-12 and abs(float(one.equivalent_temperature_k)
           - 290 * (10 ** 0.3 - 1)) < 1e-9
    # Etapa ideal (NF = 0) delante: aporta 0 pero su ganancia divide a las demás.
    r = LP.friis_cascade_from_db(stages=((10, 0), (0, 3)))
    te_f, _ = _friis_float(((10, 0), (0, 3)))
    assert abs(float(r.equivalent_temperature_k) - te_f) <= 1e-12 * max(1.0, te_f)


@pytest.mark.parametrize("call", [
    lambda: LP.spillover_temperature_k(ground_temperature_k=290, spillover_fraction=D("1.1")),
    lambda: LP.spillover_temperature_k(ground_temperature_k=290, spillover_fraction=D("-0.01")),
    lambda: LP.spillover_temperature_k(ground_temperature_k=D("-1"), spillover_fraction=D("0.1")),
    lambda: LP.antenna_temperature_k(sky_temperature_k=10, spillover_k=5, cosmic_temperature_k=D("-2.7")),
    lambda: LP.friis_cascade_from_db(stages=()),
    lambda: LP.friis_cascade_from_db(stages=tuple((10, 3) for _ in range(9))),
    lambda: LP.friis_cascade_from_db(stages=((10, 3, 1),)),
    lambda: LP.friis_cascade_from_db(stages=((10.0, 3),)),
    lambda: LP.friis_cascade_from_db(stages=((True, 3),)),
    lambda: LP.friis_cascade_from_db(stages=((10, D("-1")),)),
])
def test_dominio(call):
    with pytest.raises(ControlError):
        call()