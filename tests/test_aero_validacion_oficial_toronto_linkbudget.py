# SPDX-License-Identifier: MIT
"""Validación oficial: presupuesto de enlace de Sklar (1998, p.229) vía notas Toronto ECE422.

Fuente: «Link Budgets», notas ECE422 (Prof. S. V. Hum, Univ. Toronto,
waves.utoronto.ca/prof/svhum/ece422/notes/22-linkbudget.pdf, SHA-256
8B08CC6ACB0EC1DC7F1E76085193519E7575714795D9F0B77A83D0DED5003044, descargado 2026-12-10).
La Tabla 2 reproduce el ejemplo de subida de Sklar (Digital Communications, Prentice-Hall
1998, p.229): 8 GHz, 40 721 km, B = 2 MHz. Valores impresos: Wt = 20.0 dBW, pérdida de
circuito −2.0 dB, Gt = 51.6 dBi (parábola de 20 ft, η = 55.1%), EIRP = 69.6 dBW, FSL = 202.7 dB,
G/T = −1.0 dB/K, C/N0 = 82.5 dB-Hz, C/N = 19.5 dB, C/N requerida 10 dB, margen 8.0 dB.
Ojo: la fila Wr/N0 = 82.5 de la tabla es anterior a restar la pérdida de implementación
(1.5 dB, fila 15/16); la ecuación impresa del margen resta los 13.5 dB completos desde el
principio y da un C/N0 efectivo de 81.0. El motor resta todos los componentes antes del
C/N0, así que su C/N0 es 81.0 y el margen coincide (8.0); se comparan ambas lecturas.
Pérdidas por componentes impresas: fade 4.0, otras 6.0, borde de cobertura 2.0, implementación 1.5.

El test transcribe enunciado y respuestas; calcula el motor. Tolerancias: ±0.15 dB en ganancias
y FSL (impresas a 0,1 dB) y ±0.15 dB en C/N0/margen (la fuente usa k = 228.6 exactos y
redondea cada fila a 0,1 dB: el motor da 82.47… y margen 8.03…, dentro de ±0.15).
"""

from __future__ import annotations

from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.satcom import link_problems as LP


def test_ganancias_desde_diametro_impresas():
    # 20 ft = 6.096 m y 3 ft = 0.9144 m (pie internacional exacto); η = 55.1 % impreso.
    gt = LP.gain_from_diameter_db(diameter_m=D("6.096"), efficiency=D("0.551"), frequency_ghz=8)
    assert abs(gt - D("51.6")) <= D("0.15")
    gr = LP.gain_from_diameter_db(diameter_m=D("0.9144"), efficiency=D("0.551"), frequency_ghz=8)
    assert abs(gr - D("35.1")) <= D("0.15")


def test_tabla2_margen_por_gt():
    r = LP.link_margin_gt_db(tx_power_dbw=20, tx_gain_dbi=D("51.6"), tx_feeder_loss_db=2,
                             distance_km=40721, frequency_ghz=8,
                             other_losses_db=(4, 6, 2, D("1.5")),
                             polarization_mismatch_deg=0, rx_g_over_t_dbk=-1,
                             bandwidth_mhz=2, required_cn_db=10)
    assert abs(r.eirp_dbw - D("69.6")) <= D("0.15")
    assert abs(r.fspl_db - D("202.7")) <= D("0.15")
    assert r.total_loss_db == D("13.5")
    assert abs(r.cn0_dbhz - D("81.0")) <= D("0.15")  # ecuación impresa (82.5 es antes de implementación)
    assert abs(r.cn_db - D("18.0")) <= D("0.15")
    assert abs(r.margin_db - D("8.0")) <= D("0.15")


def test_toronto_n0_desde_ts_impresa():
    # Fila 12 de la Tabla 1: N0 = k·TS con TS = 4106 K impreso en el texto -> -192.5 dBW/Hz.
    from academic_core.domain.circuits.comms.metrics import to_db10
    from academic_core.domain.circuits.satcom.noise import noise_psd_w_hz
    got = to_db10(noise_psd_w_hz(D("4106")))
    assert abs(got - D("-192.5")) <= D("0.1")


@pytest.mark.parametrize("call", [
    lambda: LP.gain_from_diameter_db(diameter_m=D("6.096"), efficiency=D("1.2"), frequency_ghz=8),
    lambda: LP.gain_from_diameter_db(diameter_m=0, efficiency=D("0.551"), frequency_ghz=8),
    lambda: LP.link_margin_gt_db(tx_power_dbw=20, tx_gain_dbi=D("51.6"), tx_feeder_loss_db=2,
                                 distance_km=40721, frequency_ghz=8, other_losses_db=13.5,
                                 polarization_mismatch_deg=0, rx_g_over_t_dbk=-1,
                                 bandwidth_mhz=2, required_cn_db=10),  # pérdidas sin tupla-componente
    lambda: LP.link_margin_gt_db(tx_power_dbw=20, tx_gain_dbi=D("51.6"), tx_feeder_loss_db=2,
                                 distance_km=40721, frequency_ghz=8, other_losses_db=(4, -6),
                                 polarization_mismatch_deg=0, rx_g_over_t_dbk=-1,
                                 bandwidth_mhz=2, required_cn_db=10),
])
def test_dominio(call):
    with pytest.raises(ControlError):
        call()