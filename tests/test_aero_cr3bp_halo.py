# SPDX-License-Identifier: MIT
"""Halo CR3BP por bifurcaci\u00f3n con Az fija (capa 266).

Or\u00e1culos: periodicidad de periodo completo <1e-7 y residuo de medio
periodo <1e-9 tras la continuaci\u00f3n en Az (la rama trivial Az=0 queda
excluida por construcci\u00f3n al fijar Az>0), deriva de Jacobi <1e-9 y
valores de referencia del experimento independiente con numpy en
Az=0,05 (x0\u22480,82384466, vy0\u22480,15970398, T\u22482,758531)."""

from __future__ import annotations

import pytest

from decimal import Decimal as D

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.orbital.spacecraft_systems import (
    cr3bp_halo_orbit,
    cr3bp_halo_guess,
    cr3bp_richardson_guess,
)

MU_EM = D("0.0121505856")


def test_halo_az_005_verificado():
    r = cr3bp_halo_orbit(mu=MU_EM, az_target=D("0.05"))
    assert float(r.z0) == pytest.approx(0.05)
    assert r.residual_half_period < 1e-9
    assert r.periodicity_residual < 1e-7
    assert r.jacobi_drift < 1e-9
    assert float(r.period_tu) == pytest.approx(2.758531, rel=1e-3)
    assert float(r.x0) == pytest.approx(0.82384466, rel=1e-3)
    assert float(r.vy0) == pytest.approx(0.15970398, rel=1e-3)
    assert float(r.x_amplitude) > 0.015
    assert abs(float(r.z_max) - 0.05) < 1e-6
    assert float(r.z_min) < 0.0


def test_halo_az_015_converge():
    r = cr3bp_halo_orbit(mu=MU_EM, az_target=D("0.15"))
    assert r.periodicity_residual < 1e-7
    assert float(r.x0) > 0.83
    assert float(r.z_max) == pytest.approx(0.15, abs=1e-6)


def test_halo_dominio_cerrado():
    for bad_mu, bad_az in ((D(0), D("0.05")), (D("0.6"), D("0.05")),
                           (MU_EM, D(0)), (MU_EM, D("0.3"))):
        with pytest.raises(ControlError):
            cr3bp_halo_orbit(mu=bad_mu, az_target=bad_az)


def test_halo_guess_bifurcacion_verificado():
    g = cr3bp_halo_guess(mu=MU_EM, az=D("0.05"))
    assert float(g.z0) == pytest.approx(0.05)
    assert g.residual_half_period < 0.05  # tercer orden: ~1e-2 medido
    conv = cr3bp_halo_orbit(mu=MU_EM, az_target=D("0.05"))
    assert abs(float(g.x0) - float(conv.x0)) < 0.01
    assert abs(float(g.vy0) - float(conv.vy0)) < 0.04
    assert abs(float(g.period_tu) - float(conv.period_tu)) < 0.02


def test_halo_guess3_fuera_de_rango_en_az_grande():
    g05 = cr3bp_halo_guess(mu=MU_EM, az=D("0.05"))
    g15 = cr3bp_halo_guess(mu=MU_EM, az=D("0.15"))
    assert g15.residual_half_period > 5 * g05.residual_half_period


def test_halo_guess_dominio():
    with pytest.raises(ControlError):
        cr3bp_halo_guess(mu=MU_EM, az=D(0))
    with pytest.raises(ControlError):
        cr3bp_halo_guess(mu=D(0), az=D("0.05"))

def test_richardson_guess_az005_contra_266():
    rich = cr3bp_richardson_guess(mu=MU_EM, az=D("0.05"))
    conv = cr3bp_halo_orbit(mu=MU_EM, az_target=D("0.05"))
    lin = cr3bp_halo_guess(mu=MU_EM, az=D("0.05"))
    assert rich.residual_half_period < 0.15
    assert rich.residual_half_period > lin.residual_half_period  # pitchfork (270) sigue siendo mejor guess
    assert abs(float(rich.x0) - float(conv.x0)) < 1e-3
    assert abs(float(rich.vy0) - float(conv.vy0)) < 0.02
    assert abs(float(rich.period_tu) - float(conv.period_tu)) < 0.1


def test_richardson_az015_fuera_de_rango():
    # Fuera del rango asint\u00f3tico: el guess se devuelve con su residuo
    # medido grande (0,16), no como soluci\u00f3n; usar cr3bp_halo_orbit
    rich = cr3bp_richardson_guess(mu=MU_EM, az=D("0.15"))
    assert rich.residual_half_period > 0.1




