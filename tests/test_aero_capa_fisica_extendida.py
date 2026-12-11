# SPDX-License-Identifier: MIT
"""Capa física extendida sin caso oficial: retardo ALOHA (back-off fijo declarado), eficiencia
espectral y Shannon, BER en dB ida/vuelta y margen Rayleigh. Oráculos float independientes
(erfc para BPSK/QPSK, ln/exp para Rayleigh, definición η = 1 -> 0 dB de Shannon).
"""

from __future__ import annotations

import math
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.satcom import link_problems as LP


def test_retardo_aloha_backoff_fijo():
    assert LP.aloha_expected_delay_ms(offered_load=0, slotted=True, packet_duration_ms=10,
                                      backoff_interval_ms=50) == 10
    g, tp, tb = 0.5, 10.0, 40.0
    expected = math.exp(2 * g) * tp + (math.exp(2 * g) - 1) * tb
    got = LP.aloha_expected_delay_ms(offered_load=D("0.5"), slotted=False, packet_duration_ms=10,
                                     backoff_interval_ms=40)
    assert abs(float(got) - expected) <= 1e-12 * expected


def test_eficiencia_espectral_y_shannon():
    assert LP.spectral_efficiency_bps_per_hz(bit_rate_bps=D("40500000"), occupied_bandwidth_mhz=D("40.5")) == 1
    got = LP.spectral_efficiency_bps_per_hz(bit_rate_bps=10_000_000, occupied_bandwidth_mhz=20)
    assert abs(float(got) - 0.5) < 1e-15
    assert abs(float(LP.shannon_required_cn_db(spectral_efficiency=1))) < 1e-12   # η=1 -> 0 dB
    req2 = LP.shannon_required_cn_db(spectral_efficiency=2)
    assert abs(float(req2) - 10 * math.log10(3)) < 1e-12


def test_ber_db_contra_erfc_e_inversa():
    for scheme in ("bpsk", "qpsk"):
        for ebno_db in (0, 5, D("9.5879")):
            got = LP.ber_from_ebno_db(scheme=scheme, ebno_db=ebno_db)
            expected = 0.5 * math.erfc(math.sqrt(10 ** (float(ebno_db) / 10)))
            assert abs(float(got) - expected) <= 1e-9 * expected, (scheme, ebno_db)
    # Ida y vuelta: la Eb/N0 requerida para 1e-5 en BPSK reproduce la BER (bisección float aparte).
    req = LP.required_ebno_db_for_ber(scheme="bpsk", target_ber=D("1E-5"))
    lo, hi = 1.0, 1e4
    for _ in range(200):
        mid = (lo + hi) / 2
        if 0.5 * math.erfc(math.sqrt(mid)) > 1e-5:
            lo = mid
        else:
            hi = mid
    assert abs(float(req) - 10 * math.log10((lo + hi) / 2)) < 1e-6
    back = LP.ber_from_ebno_db(scheme="bfsk", ebno_db=LP.required_ebno_db_for_ber(scheme="bfsk", target_ber=D("1E-4")))
    assert abs(float(back) - 1e-4) <= 1e-6 * 1e-4


def test_rayleigh_margen_y_outage_inversas():
    for m_db in (0, 3, 10, 20):
        got = LP.rayleigh_outage_probability(fade_margin_db=m_db)
        expected = 1 - math.exp(-(10 ** (-m_db / 10)))
        assert abs(float(got) - expected) <= 1e-12 * max(1.0, expected), m_db
    # M = 10 dB -> P ≈ 0,0952; y la inversa devuelve el margen.
    p = LP.rayleigh_outage_probability(fade_margin_db=10)
    assert abs(float(p) - 0.09516258196404048) < 1e-12
    assert abs(float(LP.rayleigh_fade_margin_db(outage_probability=p)) - 10) < 1e-9


@pytest.mark.parametrize("call", [
    lambda: LP.aloha_expected_delay_ms(offered_load=D("-1"), slotted=True, packet_duration_ms=10, backoff_interval_ms=40),
    lambda: LP.aloha_expected_delay_ms(offered_load=1, slotted=True, packet_duration_ms=0, backoff_interval_ms=40),
    lambda: LP.aloha_expected_delay_ms(offered_load=1, slotted=True, packet_duration_ms=10, backoff_interval_ms=D("-1")),
    lambda: LP.spectral_efficiency_bps_per_hz(bit_rate_bps=0, occupied_bandwidth_mhz=20),
    lambda: LP.shannon_required_cn_db(spectral_efficiency=0),
    lambda: LP.ber_from_ebno_db(scheme="16qam", ebno_db=10),
    lambda: LP.ber_from_ebno_db(scheme="bpsk", ebno_db=10.0),
    lambda: LP.required_ebno_db_for_ber(scheme="bpsk", target_ber=D("0.6")),
    lambda: LP.required_ebno_db_for_ber(scheme="bpsk", target_ber=0),
    lambda: LP.rayleigh_outage_probability(fade_margin_db=True),
    lambda: LP.rayleigh_fade_margin_db(outage_probability=0),
    lambda: LP.rayleigh_fade_margin_db(outage_probability=1),
    lambda: LP.rayleigh_fade_margin_db(outage_probability=D("1.5")),
])
def test_dominio(call):
    with pytest.raises(ControlError):
        call()