# SPDX-License-Identifier: MIT
"""Los dos huecos cerrados con fuentes fiables:

- MoC planar de longitud mínima (procedimiento de Rao sistematizado en la tesis
  UPC §2.3.3/§3.1.1): salida exacta en Mach/θ=0 por construcción, ratio de
  alturas contra la relación isentrópica A/A* y tendencia de longitud con N
  (la tesis reporta longitud decreciente al refinar: 26.5→23.0 rt entre
  N=10 y N=200 para Me=3, γ=1.25).
- Efeméride solar desde el producto oficial NOAA SWPC DSD (formato de su
  propia cabecera): parser, conversión sfu y cadena a temperatura de antena,
  con roundtrip exacto Tb↔flujo de ``solar_flux_density_w_m2_hz``."""

from __future__ import annotations

import math
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.orbital.moc_nozzle import moc_minimum_length_nozzle
from academic_core.domain.circuits.satcom import link_problems as LP


def _area_ratio_float(m, g):
    return (1 / m) * ((2 / (g + 1)) * (1 + (g - 1) / 2 * m * m)) ** ((g + 1) / (2 * (g - 1)))


def _nu_float(m, g):
    return math.sqrt((g + 1) / (g - 1)) * math.atan(math.sqrt((g - 1) / (g + 1) * (m * m - 1))) \
        - math.atan(math.sqrt(m * m - 1))


def test_moc_salida_exacta_y_ratio_area():
    res = moc_minimum_length_nozzle(exit_mach=D("2.4"), gamma=D("1.4"),
                                    throat_half_height_m=D(1), n_characteristics=20)
    assert abs(float(res.exit_mach) - 2.4) < 1e-9
    assert abs(float(res.wall_points[-1].theta_rad)) < 1e-12
    # Ratio de alturas (plana, por unidad de ancho) vs A/A* isentrópica: <2%.
    assert abs(float(res.height_ratio) / _area_ratio_float(2.4, 1.4) - 1) < 0.02
    # Ángulo máximo de pared = νe/2 exacto por construcción.
    assert abs(float(res.max_wall_angle_rad) - _nu_float(2.4, 1.4) / 2) < 1e-9
    pts = [(float(p.x_m), float(p.y_m)) for p in res.wall_points]
    assert abs(pts[0][0]) < 1e-15 and abs(pts[0][1] - 1.0) < 1e-15
    assert all(b[0] > a[0] for a, b in zip(pts, pts[1:]))
    assert all(b[1] >= a[1] - 1e-12 for a, b in zip(pts, pts[1:]))


def test_moc_longitud_decrece_con_refino():
    coarse = moc_minimum_length_nozzle(exit_mach=D("3"), gamma=D("1.25"),
                                       throat_half_height_m=D(1), n_characteristics=6)
    fine = moc_minimum_length_nozzle(exit_mach=D("3"), gamma=D("1.25"),
                                     throat_half_height_m=D(1), n_characteristics=20)
    assert float(fine.length_m) < float(coarse.length_m)
    assert abs(float(fine.height_ratio) / _area_ratio_float(3.0, 1.25) - 1) < 0.05


def test_moc_dominio():
    with pytest.raises(ControlError):
        moc_minimum_length_nozzle(exit_mach=D(1), gamma=D("1.4"), throat_half_height_m=D(1))
    with pytest.raises(ControlError):
        moc_minimum_length_nozzle(exit_mach=D("2.4"), gamma=D("1.4"),
                                  throat_half_height_m=D(1), n_characteristics=2)


NOAA_SAMPLE = """:Product: Daily Solar Data            DSD.txt
:Issued: 1425 UT 10 Dec 2026
#
#  Prepared by the U.S. Dept. of Commerce, NOAA, Space Weather Prediction Center
#
#                Last 30 Days Daily Solar Data
#
#           Radio  SESC     Area
#  Date     10.7cm Number  10E-6
2026 11 10  132     93      610      1    -999      *  15  0  0  5  0  0  0
2026 11 11  132    142      510      2    -999      *   9  1  0  2  1  0  0
2026 11 12  -999     115      380      1    -999      *  17  0  0 11  0  0  0
"""


def test_swpc_parser_y_conversiones():
    records = LP.parse_swpc_daily_indices(NOAA_SAMPLE)
    assert len(records) == 3
    first = records[0]
    assert (first.year, first.month, first.day) == (2026, 11, 10)
    assert first.f107_sfu == D(132)
    assert first.sunspot_number == D(93)
    assert first.sunspot_area_1e_minus6 == D(610)
    assert records[2].f107_sfu is None  # -999 = ausente
    assert float(LP.f107_flux_density_w_m2_hz(f107_sfu=132)) == 132e-22
    # Cadena ΔT de antena desde el dato medido, identidad con la primitiva existente.
    got = LP.sun_noise_temperature_from_f107(f107_sfu=132, frequency_ghz=D("2.8"),
                                             effective_area_m2=D(1))
    exp = LP.sun_noise_temperature_k(solar_flux_density_w_m2_hz=D("132E-22"),
                                      effective_area_m2=D(1))
    assert got == exp
    # Tb desde flujo: roundtrip exacto con la primitiva inversa ya existente.
    s_flux = LP.solar_flux_density_w_m2_hz(brightness_temperature_k=10000, frequency_ghz=10)
    tb_back = LP.solar_brightness_temperature_from_flux(
        flux_density_w_m2_hz=s_flux, frequency_ghz=10)
    assert abs(float(tb_back) / 10000.0 - 1) < 1e-12
    # TB del Sol activo medido (132 sfu a 2.8 GHz): orden físico 10⁴–10⁶ K.
    tb_active = LP.solar_brightness_temperature_from_flux(
        flux_density_w_m2_hz=LP.f107_flux_density_w_m2_hz(f107_sfu=132), frequency_ghz=D("2.8"))
    assert 1e4 < float(tb_active) < 1e6
    with pytest.raises(ControlError):
        LP.parse_swpc_daily_indices("# solo cabeceras\n: nada util\n")