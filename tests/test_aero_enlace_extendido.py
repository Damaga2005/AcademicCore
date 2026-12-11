# SPDX-License-Identifier: MIT
"""Composiciones A-04 sin caso oficial: espacio profundo, C/I adyacente, presupuesto completo e
inversa de PIRE. Cada valor se contrasta con una transcripción float independiente de la
cadena (incluida la inversión BER por bisección sobre erfc en float). Sin ejercicio oficial:
EN-18 pasa a ORACULO; EN-20 sigue PARCIAL; EN-05/EN-10 siguen ORACULO con más evidencia.
"""

from __future__ import annotations

import math
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.satcom import link_problems as LP

K_DB = 10 * math.log10(1.380649e-23)
C = 299792458.0


def _fspl_float(d_km: float, f_ghz: float) -> float:
    lam = C / (f_ghz * 1e9)
    return 20 * math.log10(4 * math.pi * d_km * 1e3 / lam)


def _req_ebno_db_float_bpsk(ber: float) -> float:
    # Inversión en float de BER(BPSK) = 0.5·erfc(sqrt(Eb/N0)) por bisección.
    lo, hi = 1e-9, 1e6
    for _ in range(200):
        mid = (lo + hi) / 2
        if 0.5 * math.erfc(math.sqrt(mid)) > ber:
            lo = mid
        else:
            hi = mid
    return 10 * math.log10((lo + hi) / 2)


def test_espacio_profundo_1ua():
    r = LP.deep_space_margin_db(tx_power_dbw=20, tx_diameter_m=4, tx_efficiency=D("0.6"),
                                frequency_ghz=D("8.4"), distance_km=D("149597870.7"),
                                misc_loss_db=2, rx_g_over_t_dbk=55, required_cn0_dbhz=30)
    lam = C / 8.4e9
    gain = 10 * math.log10(0.6 * 4 * math.pi * (math.pi * 16 / 4) / lam ** 2)
    fspl = _fspl_float(149597870.7, 8.4)
    cn0 = 20 + gain - fspl - 2 + 55 - K_DB
    assert abs(float(r.tx_gain_dbi) - gain) < 1e-9
    assert abs(float(r.fspl_db) - fspl) < 1e-9
    assert abs(float(r.cn0_dbhz) - cn0) < 1e-9
    assert abs(float(r.margin_db) - (cn0 - 30)) < 1e-9


def test_ci_adyacente_s465():
    got = LP.adjacent_satellite_ci_db(wanted_eirp_dbw=50, interference_eirp_dbw=48,
                                      wanted_path_loss_db=200, interference_path_loss_db=201,
                                      rx_gain_on_axis_dbi=40, off_axis_deg=3, d_over_lambda=100)
    g_off = 32 - 25 * math.log10(3)  # S.465-6, D/λ ≥ 50, φmin = 1° ≤ φ < 48°
    expected = (50 - 200 + 40) - (48 - 201 + g_off)
    assert abs(float(got) - expected) < 1e-9


def test_presupuesto_completo_desde_enunciado():
    r = LP.statement_link_budget(tx_power_dbw=10, tx_gain_dbi=30, tx_feeder_loss_db=1,
                                 distance_km=35780, frequency_ghz=4, misc_loss_db=2,
                                 rx_gain_dbi=40, system_temperature_k=290, bandwidth_mhz=20,
                                 bit_rate_bps=10_000_000, scheme="bpsk", target_ber=D("1E-5"))
    eirp = 10 + 30 - 1
    fspl = _fspl_float(35780, 4)
    received = eirp - fspl - 2 + 40
    cn0 = received - (K_DB + 10 * math.log10(290))
    req = _req_ebno_db_float_bpsk(1e-5)
    assert abs(float(r.cn0_dbhz) - cn0) < 1e-9
    assert abs(float(r.cn_db) - (cn0 - 10 * math.log10(20e6))) < 1e-9
    assert abs(float(r.ebno_db) - (cn0 - 10 * math.log10(10e6))) < 1e-9
    assert abs(float(r.required_ebno_db) - req) < 1e-6
    assert abs(float(r.margin_db) - (float(r.ebno_db) - req)) < 1e-6


def test_pire_inversa_y_dominio():
    got = LP.required_eirp_for_cn0_dbhz(required_cn0_dbhz=60, rx_g_over_t_dbk=30,
                                        distance_km=35780, frequency_ghz=4, misc_loss_db=2)
    expected = 60 + _fspl_float(35780, 4) + 2 - 30 + K_DB
    assert abs(float(got) - expected) < 1e-9


@pytest.mark.parametrize("call", [
    lambda: LP.deep_space_margin_db(tx_power_dbw=20, tx_diameter_m=4, tx_efficiency=D("1.2"),
                                    frequency_ghz=D("8.4"), distance_km=1000, misc_loss_db=0,
                                    rx_g_over_t_dbk=50, required_cn0_dbhz=30),
    lambda: LP.deep_space_margin_db(tx_power_dbw=20, tx_diameter_m=0, tx_efficiency=D("0.6"),
                                    frequency_ghz=D("8.4"), distance_km=1000, misc_loss_db=0,
                                    rx_g_over_t_dbk=50, required_cn0_dbhz=30),
    lambda: LP.deep_space_margin_db(tx_power_dbw=20, tx_diameter_m=4, tx_efficiency=D("0.6"),
                                    frequency_ghz=D("8.4"), distance_km=0, misc_loss_db=0,
                                    rx_g_over_t_dbk=50, required_cn0_dbhz=30),
    lambda: LP.adjacent_satellite_ci_db(wanted_eirp_dbw=50, interference_eirp_dbw=48,
                                        wanted_path_loss_db=200, interference_path_loss_db=201,
                                        rx_gain_on_axis_dbi=40, off_axis_deg=D("0.5"), d_over_lambda=100),  # lóbulo principal
    lambda: LP.statement_link_budget(tx_power_dbw=10, tx_gain_dbi=30, tx_feeder_loss_db=1,
                                     distance_km=35780, frequency_ghz=4, misc_loss_db=2,
                                     rx_gain_dbi=40, system_temperature_k=290, bandwidth_mhz=20,
                                     bit_rate_bps=10_000_000, scheme="16qam", target_ber=D("1E-5")),  # sin curva exacta
    lambda: LP.statement_link_budget(tx_power_dbw=10, tx_gain_dbi=30, tx_feeder_loss_db=1,
                                     distance_km=35780, frequency_ghz=4, misc_loss_db=2,
                                     rx_gain_dbi=40, system_temperature_k=290, bandwidth_mhz=20,
                                     bit_rate_bps=10_000_000, scheme="bpsk", target_ber=D("0.6")),  # BER inalcanzable
    lambda: LP.required_eirp_for_cn0_dbhz(required_cn0_dbhz=60, rx_g_over_t_dbk=30,
                                          distance_km=0, frequency_ghz=4, misc_loss_db=2),
])
def test_dominio(call):
    with pytest.raises(ControlError):
        call()