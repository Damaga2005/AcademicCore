# SPDX-License-Identifier: MIT
"""Fading atmosférico Rytov declarado (capa 96, AE-OPT-001).

Oráculo manual (float): extinción (10/ln10)·τ, varianza de Rytov de
onda plana 1,23·Cn²·k^(7/6)·L^(11/6), promediado de apertura de
Andrews y margen lognormal por cuantil normal a la disponibilidad.
"""

from __future__ import annotations

import math
from decimal import Decimal as D
from statistics import NormalDist

import pytest

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.orbital.spacecraft_systems import (
    optical_atmospheric_fading,
)

KW = dict(wavelength_m=D("0.00000155"), path_length_m=D(1000),
          cn2_m_m23=D("1E-14"), optical_depth=D("0.5"),
          aperture_diameter_m=D("0.4"), availability=D("0.999"))


def test_caso_completo_a_mano():
    k = 2.0 * math.pi / 1.55e-6
    rytov = 1.23e-14 * k ** (7.0 / 6.0) * 1000.0 ** (11.0 / 6.0)
    factor = 1.0 / (1.0 + 1.062 * (k * 0.16 / 4000.0) ** (7.0 / 6.0))
    scint = rytov * factor
    sigma = 0.5 * math.sqrt(scint)
    z_p = NormalDist().inv_cdf(0.001)
    fade = -(20.0 / math.log(10.0)) * (-sigma * sigma + sigma * z_p)
    r = optical_atmospheric_fading(**KW)
    assert float(r.extinction_loss_db) == pytest.approx(
        10.0 / math.log(10.0) * 0.5, rel=1e-12)
    assert float(r.rytov_variance) == pytest.approx(rytov, rel=1e-12)
    assert float(r.aperture_factor) == pytest.approx(factor, rel=1e-12)
    assert float(r.scintillation_index) == pytest.approx(scint, rel=1e-12)
    assert float(r.log_amplitude_std) == pytest.approx(sigma, rel=1e-12)
    assert float(r.fade_margin_db) == pytest.approx(fade, rel=1e-12)
    assert float(r.total_attenuation_db) == pytest.approx(
        10.0 / math.log(10.0) * 0.5 + fade, rel=1e-12)
    assert r.weak_regime is True


def test_cero_sin_disponibilidad_y_fuerte():
    z = optical_atmospheric_fading(
        wavelength_m=D("0.00000155"), path_length_m=D(1000),
        cn2_m_m23=D(0), optical_depth=D(0), availability=D("0.999"))
    assert float(z.total_attenuation_db) == 0.0
    assert float(z.fade_margin_db) == 0.0
    no_avail = optical_atmospheric_fading(
        wavelength_m=D("0.00000155"), path_length_m=D(1000),
        cn2_m_m23=D("1E-14"), optical_depth=D("0.5"))
    assert no_avail.fade_margin_db is None
    assert float(no_avail.total_attenuation_db) \
        == float(no_avail.extinction_loss_db)
    strong = optical_atmospheric_fading(
        wavelength_m=D("0.00000155"), path_length_m=D(1000),
        cn2_m_m23=D("1E-12"))
    assert strong.weak_regime is False
    assert float(strong.rytov_variance) > 1.0


def test_dominio_fading():
    with pytest.raises(ControlError):
        optical_atmospheric_fading(**{**KW, "wavelength_m": D(0)})
    with pytest.raises(ControlError):
        optical_atmospheric_fading(**{**KW, "availability": D(1)})
    with pytest.raises(ControlError):
        optical_atmospheric_fading(**{**KW, "cn2_m_m23": D("-1E-14")})
    with pytest.raises(ControlError):
        optical_atmospheric_fading(**{**KW, "aperture_diameter_m": D("-1")})


def test_fading_campana_mdpi_consistencia_de_regimen():
    # Campaña de campo (Liu et al., MDPI Photonics 13(1):63, experimento
    # FSO terrestre): lambda=1550 nm, L=865 m; en el periodo fuerte el
    # C_n^2 fluctuó entre 2,021e-14 y 1,138e-13 m^-2/3 (media 4,026e-14,
    # r0 impreso 3,848 cm) y el régimen se clasifica débil a moderado.
    # El motor (onda plana, receptor puntual) debe caer en el mismo
    # régimen en ambos extremos; no es un ajuste punto a punto del SI
    # medido (sus tablas de SI son de ajustes PDF sobre los mismos datos).
    import math

    from academic_core.domain.circuits.orbital.optical_pat import (
        optical_atmospheric_fading,
    )

    casos = (("2.021e-14", 0.2, 0.5, True), ("1.138e-13", 1.2, 2.5, False))
    for cn2, lo, hi, weak in casos:
        r = optical_atmospheric_fading(wavelength_m=D("1.55e-6"),
                                       path_length_m=D(865),
                                       cn2_m_m23=D(cn2))
        assert lo < float(r.rytov_variance) < hi
        assert r.weak_regime is weak
        assert float(r.scintillation_index) == pytest.approx(
            float(r.rytov_variance), rel=1e-12)
    k = 2.0 * math.pi / 1.55e-6
    r0 = (0.423 * k * k * 4.026e-14 * 865.0) ** (-3.0 / 5.0)
    assert r0 == pytest.approx(0.03848, rel=0.1)  # r0 impreso en la campaña


def test_fading_ancla_baja_campana():
    # Extremo bajo de la misma campaña MDPI 2026: C_n^2 ~1e-15 m^-2/3 en
    # las horas débiles; el SI medido mínimo reportado es 0,02. El
    # motor (receptor puntual) da sigmaR2 ~0,015: mismo orden (factor <2).
    from academic_core.domain.circuits.orbital.optical_pat import (
        optical_atmospheric_fading,
    )

    r = optical_atmospheric_fading(wavelength_m=D("1.55e-6"),
                                   path_length_m=D(865),
                                   cn2_m_m23=D("1e-15"))
    assert r.weak_regime is True
    ratio = float(r.scintillation_index) / 0.02
    assert 0.5 < ratio < 2.0
