# SPDX-License-Identifier: MIT
"""Bloque satcom avanzado: Marcum-Q/outage Rice, DOP GNSS, ACM ETSI, TWTA con memoria, FSOC.

Oráculos independientes: scipy (ncx2 para Marcum, quad para Rice), numpy (inversa para
DOP), valores impresos de ETSI TR 102 376-2 Tabla 1 (fuente citada en el motor), cálculo
float directo (Friis óptico, puntería gaussiana) y recursión float (TWTA con memoria).
Sin caso oficial de ejercicio: ningún ítem de la puerta cambia de estado.
"""

from __future__ import annotations

import math
from decimal import Decimal as D

import numpy as np
import pytest
from scipy import stats

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.satcom import link_problems as LP


# --- Marcum-Q y outage Rice -----------------------------------------------------------------

@pytest.mark.parametrize("a,b", [(0.0, 2.0), (1.0, 3.0), (2.5, 1.0), (4.0, 5.5), (0.5, 0.5)])
def test_marcum_contra_ncx2(a, b):
    got = float(LP.marcum_q1(first_argument=D(str(a)), second_argument=D(str(b))))
    # Q1(a,b) = P(chi-cuadrado no central df=2, nc=a^2 > b^2)
    expected = float(stats.ncx2.sf(b * b, 2, a * a))
    assert abs(got - expected) <= 1e-9 * max(1.0, expected)


def test_rice_outage_recupera_rayleigh_y_monotono():
    for margin in (5, 10, 20):
        got = LP.rice_outage_probability(fade_margin_db=margin, rice_k=0)
        expected = LP.rayleigh_outage_probability(fade_margin_db=margin)
        assert abs(got - expected) <= D("1E-40")
    # Con LOS (K grande) el outage a igual margen es mucho menor que Rayleigh.
    assert LP.rice_outage_probability(fade_margin_db=10, rice_k=100) < \
        LP.rice_outage_probability(fade_margin_db=10, rice_k=0) / 10
    # Y crece al bajar el margen.
    assert LP.rice_outage_probability(fade_margin_db=3, rice_k=2) > \
        LP.rice_outage_probability(fade_margin_db=15, rice_k=2)


def test_marcum_dominio():
    with pytest.raises(ControlError):
        LP.marcum_q1(first_argument=D(-1), second_argument=2)
    with pytest.raises(ControlError):
        LP.rice_outage_probability(fade_margin_db=10, rice_k=D("-0.5"))


# --- DOP GNSS --------------------------------------------------------------------------------

def _dop_float(rec, sats):
    rows = []
    for s in sats:
        d = np.array(s, float) - np.array(rec, float)
        rows.append(np.concatenate([-d / np.linalg.norm(d), [1.0]]))
    h = np.array(rows)
    cov = np.linalg.inv(h.T @ h)
    pdop = math.sqrt(cov[0, 0] + cov[1, 1] + cov[2, 2])
    gdop = math.sqrt(np.trace(cov))
    return gdop, pdop, math.sqrt(cov[3, 3]), cov


def test_gnss_dop_contra_numpy():
    rec = (D(6371), D(0), D(0))
    sats = ((D(20000), D(0), D(0)), (D(0), D(20000), D(0)),
            (D(0), D(0), D(20000)), (D(-14000), D(-14000), D(3000)),
            (D(-5000), D(18000), D(-9000)))
    got = LP.gnss_dop(receiver_km=rec, satellites_km=sats)
    gdop, pdop, tdop, cov = _dop_float([float(x) for x in rec],
                                       [[float(x) for x in s] for s in sats])
    assert abs(float(got.gdop) - gdop) < 1e-9
    assert abs(float(got.pdop) - pdop) < 1e-9
    assert abs(float(got.tdop) - tdop) < 1e-9
    for i in range(4):
        for j in range(4):
            assert abs(float(got.covariance[i][j]) - cov[i, j]) < 1e-9
    # Identidades: GDOP^2 = PDOP^2 + TDOP^2; HDOP^2 + VDOP^2 = PDOP^2 (rotación ENU).
    assert abs(float(got.gdop) ** 2 - float(got.pdop) ** 2 - float(got.tdop) ** 2) < 1e-9
    assert abs(float(got.hdop) ** 2 + float(got.vdop) ** 2 - float(got.pdop) ** 2) < 1e-9


def test_gnss_dop_dominio():
    with pytest.raises(ControlError):
        LP.gnss_dop(receiver_km=(D(1), D(0), D(0)),
                    satellites_km=((D(2), D(0), D(0)),) * 3)


# --- ACM DVB-S2X (tabla ETSI) ------------------------------------------------------------------

def test_tabla_etsi_valores_impresos():
    by_name = {m.name: m for m in LP.DVBS2X_MODCODS}
    # Valores tal cual ETSI TR 102 376-2 V1.2.1 Table 1 (primer y último MODCOD y uno intermedio).
    assert by_name["QPSK 2/9"].required_esno_db == D("-2.85")
    assert by_name["QPSK 2/9"].spectral_efficiency_bps_per_symbol == D("0.434841")
    assert by_name["16APSK 3/5"].required_esno_db == D("7.80")
    assert by_name["256APSK 3/4"].required_esno_db == D("19.57")
    assert by_name["256APSK 3/4"].spectral_efficiency_bps_per_symbol == D("5.900855")
    assert len(LP.DVBS2X_MODCODS) == 39


def test_acm_seleccion_y_caudal():
    sel = LP.acm_select_modcod(available_esno_db=8)
    # Viables con req <= 8: la de mayor eficiencia es 16APSK 3/5 (7.80 dB, eta 2.370043).
    assert sel.modcod.name == "16APSK 3/5"
    assert abs(sel.effective_margin_db - D("0.20")) < D("1E-30")
    rate = LP.acm_throughput_bps(symbol_rate_msps=30, available_esno_db=8, rolloff=D("0.2"))
    assert abs(float(rate) - 30e6 * 2.370043 / 1.2) < 1.0
    # Margen de enlace desplaza la selección; por debajo del mínimo no hay MODCOD.
    # Umbral 8-3=5 dB: el máximo η viable es 8APSK 5/9-L (4.73 dB, η=1.647211).
    assert LP.acm_select_modcod(available_esno_db=8, link_margin_db=3).modcod.name == "8APSK 5/9-L"
    assert LP.acm_select_modcod(available_esno_db=-4).modcod is None
    assert LP.acm_throughput_bps(symbol_rate_msps=30, available_esno_db=-4, rolloff=D("0.2")) == 0


def test_acm_histeresis():
    # Subida bloqueada con histéresis grande: se queda el previo aunque haya otro mejor.
    sel = LP.acm_select_with_hysteresis(available_esno_db=D("8.2"),
                                        previous_modcod_name="QPSK 11/20",
                                        hysteresis_db=D("5"))
    assert sel.modcod.name == "QPSK 11/20"
    # Sin histéresis (o pequeña) sube al mejor.
    sel2 = LP.acm_select_with_hysteresis(available_esno_db=D("8.2"),
                                         previous_modcod_name="QPSK 11/20",
                                         hysteresis_db=D("0.1"))
    # Con guarda 0.1 dB el mejor alcanzable es 16APSK 28/45 (8.10+0.1 <= 8.2, η=2.458441).
    assert sel2.modcod.name == "16APSK 28/45"
    # Bajada inmediata si el previo deja de ser viable.
    sel3 = LP.acm_select_with_hysteresis(available_esno_db=D("0"),
                                         previous_modcod_name="16APSK 3/5",
                                         hysteresis_db=D("3"))
    # Viables con req <= 0: máximo η es QPSK 13/45 (η=0.567805).
    assert sel3.modcod.name == "QPSK 13/45"


# --- TWTA con memoria ---------------------------------------------------------------------------

def test_twta_memoria_cero_es_estatico_y_recursion_float():
    amps = (D("0.4"), D("1.2"), D("1.2"), D("0.2"))
    out0 = LP.twta_memory_saleh_output(
        input_amplitudes=amps, sample_interval_s=D("0.001"), memory_time_constant_s=0,
        alpha_a=D("2"), beta_a=D("1"), alpha_phi=D("1"), beta_phi=D("1"))
    assert out0.effective_input_amplitude == amps
    for a, oa in zip(amps, out0.output_amplitude):
        assert oa == LP.saleh_am_am(input_amplitude=a, alpha_a=D("2"), beta_a=D("1"))
    # Oráculo float: misma recursión de primer orden, aritmética distinta.
    tau, dt = 0.01, 0.001
    gain = 1 - math.exp(-dt / tau)
    eff = [0.4]
    for u in (1.2, 1.2, 0.2):
        eff.append(eff[-1] + gain * (u - eff[-1]))
    out = LP.twta_memory_saleh_output(
        input_amplitudes=amps, sample_interval_s=D("0.001"),
        memory_time_constant_s=D("0.01"), alpha_a=D("2"), beta_a=D("1"),
        alpha_phi=D("1"), beta_phi=D("1"))
    for got, exp in zip(out.effective_input_amplitude, eff):
        assert abs(float(got) - exp) < 1e-12
    # Con memoria el escalón tarda: la segunda muestra efectiva está entre 0.4 y 1.2.
    assert D("0.4") < out.effective_input_amplitude[1] < D("1.2")


# --- FSOC ---------------------------------------------------------------------------------------

def test_fsoc_contra_friis_float():
    lam = 1.55e-6
    gt = 10 * math.log10((math.pi * 0.3 / lam) ** 2 * 0.5)
    gr = 10 * math.log10((math.pi * 0.5 / lam) ** 2 * 0.5)
    fspl = 20 * math.log10(4 * math.pi * 1e6 / lam)
    got = LP.fsoc_received_power_dbw(
        tx_power_dbw=10, tx_diameter_m=D("0.3"), tx_efficiency=D("0.5"),
        wavelength_um=D("1.55"), distance_km=1000, rx_diameter_m=D("0.5"),
        rx_efficiency=D("0.5"), atmospheric_loss_db=D("1.5"))
    assert abs(float(got) - (10 + gt + gr - fspl - 1.5)) < 1e-9
    # Fotones/bit: identidad algebraica con h·c/λ.
    p_w = 10 ** (float(got) / 10)
    exp_ph = p_w / (6.62607015e-34 * 299792458 / lam * 1e6)
    got_ph = LP.photons_per_bit(received_power_dbw=got, bit_rate_bps=D(1000000),
                                wavelength_um=D("1.55"))
    assert abs(float(got_ph) / exp_ph - 1) < 1e-12
    # Puntería gaussiana y scintilación (fórmula impresa en el docstring).
    assert abs(float(LP.optical_pointing_loss_db(offset_rad=D("0.001"),
                                                 beam_divergence_rad=D("0.002")))
               - (20 / math.log(10)) * 0.25) < 1e-12
    k_wave = 2 * math.pi / lam
    exp_si = 1.23 * 1e-14 * k_wave ** (7 / 6) * 10000 ** (11 / 6)
    got_si = LP.scintillation_index_plane_wave(cn2_m_to_minus_2_3=D("1E-14"),
                                               wavelength_um=D("1.55"),
                                               path_length_m=D(10000))
    assert abs(float(got_si) / exp_si - 1) < 1e-12
    assert LP.scintillation_index_plane_wave(cn2_m_to_minus_2_3=0, wavelength_um=D("1.55"),
                                             path_length_m=D(10000)) == 0


def test_ofdm_y_coherencia():
    ofdm = LP.ofdm_cyclic_prefix(max_excess_delay_s=D("1E-6"),
                                 subcarrier_spacing_hz=D(15000))
    assert abs(float(ofdm.useful_symbol_duration_s) - 1 / 15000) < 1e-18
    assert ofdm.required_prefix_duration_s == D("1E-6") and ofdm.valid
    assert abs(float(ofdm.efficiency) - (1 / 15000) / (1 / 15000 + 1e-6)) < 1e-12
    assert abs(float(LP.coherence_bandwidth_hz(rms_delay_spread_s=D("1E-7"))) - 1 / (5e-7)) < 1e-3