# SPDX-License-Identifier: MIT
"""Validación oficial: ejercicio resuelto de balance de enlace UPM (cubesat TM downlink).

Fuente: «Link budget exercise» (Univ. Politécnica de Madrid, ESAT course2017,
theia.eusoc.upm.es/esat-downloads/course2017/COM_link_budget_example.pdf, SHA-256
BA5CCE94FB2530ED3D34E12C2BD38C14ADBD44AF5487E8AF6C7025C327862627, descargado 2026-12-10).

Enunciado: Pt = 1 W, pérdidas de línea 0.5 dB, Gt = 2 dBi (polarización lineal); órbita circular
de 400 km; bajada a 9600 bps y 435 MHz; Eb/N0 requerida 12 dB; pérdidas atmósfera/lluvia/
ionosfera 1.5 dB; estación terrena con G/T = −11.41 dB/K y polarización circular; error de
apuntamiento máximo 1 dB. Impreso: EIRP = 1.5 dBW, Ls = 137.3 dB, Eb/N0 disponible = 36.07 dB,
margen = 24.07 dB.

El test transcribe enunciado y respuestas; calcula el motor (la polarización lineal↔circular
es un desajuste de 45° que el motor convierte en pérdida). Tolerancias ±0.1 dB, desde el
redondeo impreso: la fuente usa k = −228.6 dB, Ls a 0.1 dB y pérdida de polarización ideal de
3 dB (el motor da 3.0103 dB), y toma la distancia del trayecto = altitud 400 km (paso cenital
implícito en su propio cálculo de Ls).
"""

from __future__ import annotations

from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.satcom import link_problems as LP


def test_upm_cubesat_downlink():
    r = LP.downlink_ebno_margin_db(tx_power_dbw=0, tx_gain_dbi=2, tx_feeder_loss_db=D("0.5"),
                                   distance_km=400, frequency_ghz=D("0.435"),
                                   atmospheric_loss_db=D("1.5"), pointing_loss_db=1,
                                   polarization_mismatch_deg=45, rx_g_over_t_dbk=D("-11.41"),
                                   bit_rate_bps=9600, required_ebno_db=12)
    assert abs(r.eirp_dbw - D("1.5")) <= D("0.1")
    assert abs(r.fspl_db - D("137.3")) <= D("0.1")
    assert abs(r.polarization_loss_db - D("3")) <= D("0.05")
    assert abs(r.ebno_db - D("36.07")) <= D("0.1")
    assert abs(r.margin_db - D("24.07")) <= D("0.1")


@pytest.mark.parametrize("call", [
    lambda: LP.downlink_ebno_margin_db(tx_power_dbw=0, tx_gain_dbi=2, tx_feeder_loss_db=D("0.5"),
                                       distance_km=400, frequency_ghz=D("0.435"),
                                       atmospheric_loss_db=D("-1.5"), pointing_loss_db=1,
                                       polarization_mismatch_deg=45, rx_g_over_t_dbk=D("-11.41"),
                                       bit_rate_bps=9600, required_ebno_db=12),
    lambda: LP.downlink_ebno_margin_db(tx_power_dbw=0, tx_gain_dbi=2, tx_feeder_loss_db=D("0.5"),
                                       distance_km=400, frequency_ghz=D("0.435"),
                                       atmospheric_loss_db=D("1.5"), pointing_loss_db=1,
                                       polarization_mismatch_deg=120, rx_g_over_t_dbk=D("-11.41"),
                                       bit_rate_bps=9600, required_ebno_db=12),
    lambda: LP.downlink_ebno_margin_db(tx_power_dbw=0, tx_gain_dbi=2, tx_feeder_loss_db=D("0.5"),
                                       distance_km=0, frequency_ghz=D("0.435"),
                                       atmospheric_loss_db=D("1.5"), pointing_loss_db=1,
                                       polarization_mismatch_deg=45, rx_g_over_t_dbk=D("-11.41"),
                                       bit_rate_bps=9600, required_ebno_db=12),
])
def test_dominio(call):
    with pytest.raises(ControlError):
        call()