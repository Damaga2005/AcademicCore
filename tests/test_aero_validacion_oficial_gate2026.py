# SPDX-License-Identifier: MIT
"""Validación oficial GATE 2026 (EC y AE): casos corridos por el motor.

Fuentes primarias oficiales (IIT Guwahati, gate2026.iitg.ac.in), descargadas
el 2026-12-11:
- EC.pdf SHA256 BA2CA8D147480695485CEA9411020D5F7B6FF5766529BD8F95B6A0B850CA0773
- EC_Keys.pdf SHA256 ADFFE8DE60903B5A74C2C8E7344EE541EEA855EDACC313F81CB8BF02A4486BD4
- AE.pdf SHA256 32BB62A076B6312FA20D0CCFB9FB1CC5E14C6293C17579271D00DD6724066E02
- AE_Keys.pdf SHA256 73B23646B81D56622051329BE8FBC88CAB97F40556093A7AD9BACA5BCA32F572

Cada test transcribe solo el enunciado (datos en sus unidades) y la respuesta
oficial de la clave; el motor produce la cantidad preguntada (regla 11)."""

from __future__ import annotations

from decimal import Decimal as D

from academic_core.domain.circuits.orbital import problems as P
from academic_core.domain.circuits.orbital.rocket import (
    ideal_rocket_from_characteristic_velocity,
)
from academic_core.domain.circuits.satcom.link_problems import (
    ber_from_ebno_db,
    block_decoder_failure_probability,
    shannon_capacity_bps_from_dbm,
)


def test_gate2026_ec_q44_ber_qpsk():
    # EC Q44: Eb/No = 8.4 dB a la entrada de demodulador QPSK coherente ML;
    # opciones 10^-3..10^-6; clave oficial: B (10^-4, el más cercano).
    pb = ber_from_ebno_db(scheme="qpsk", ebno_db=D("8.4"))
    assert 10**-4.5 < float(pb) < 10**-3.5


def test_gate2026_ec_q55_shannon():
    # EC Q55: B = 1 MHz, kT = −174 dBm/Hz, S = −80 dBm; opciones sobre C vs B.
    # Clave oficial: solo C (C > 3B es la única verdadera).
    cap = shannon_capacity_bps_from_dbm(
        signal_power_dbm=D(-80), noise_density_dbm_per_hz=D(-174),
        bandwidth_hz=D(1000000))
    assert float(cap) / 1e6 > 3.0


def test_gate2026_ec_q63_hamming():
    # EC Q63: BER de entrada 0.10 en decodificador Hamming (7,4,1) (t=1);
    # probabilidad de fallo de palabra, NAT redondeado a 2 decimales.
    # Clave oficial: rango 0.10 a 0.20.
    p_fail = block_decoder_failure_probability(
        block_length=7, correction_capability=1, crossover_probability=D("0.1"))
    assert 0.10 <= float(p_fail) <= 0.20
    assert abs(float(p_fail) - 0.15) < 0.005


def test_gate2026_ae_q36_trayectoria_hiperbolica():
    # AE Q36: r = 8000 p̂ + 9000 q̂ km, v = −6 p̂ + 6 q̂ km/s, μ = 398600 km³/s²
    # (marco perifocal); opciones círculo/hipérbola/parábola/recta. Clave: B.
    el = P.elementos_orbitales(
        mu="398600 km^3/s^2",
        r=["8000 km", "9000 km", "0 km"],
        v=["-6 km/s", "6 km/s", "0 km/s"])
    assert float(el.e) > 1.0


def test_gate2026_ae_q39_cohete_ideal_cstar():
    # AE Q39: c* = 1200 m/s, ṁ = 75 kg/s, Cf = 1.5, At = 0.025 m², g = 9.8.
    # pc (kPa) e Isp con gravedad (s); opciones pareadas. Clave: A (3600, 183.67).
    r = ideal_rocket_from_characteristic_velocity(
        characteristic_exhaust_velocity_m_s=D(1200), mass_flow_kg_s=D(75),
        thrust_coefficient=D("1.5"), throat_area_m2=D("0.025"),
        gravity_m_s2=D("9.8"))
    assert float(r.chamber_pressure_pa) == 3600000.0
    assert abs(float(r.specific_impulse_s) - 183.67) < 0.005


def test_gate2026_ae_q41_aceleracion_despegue():
    # AE Q41: vehículo de 10 t vertical, 8 t de propelente en 50 s, Isp = 250 s,
    # g0 dado. Aceleración vivida en el despegue; opciones g0/2g0/3g0/4g0.
    # Clave: C (3g0).
    net = P.aceleracion_neta_despegue_gasto_constante(
        total_mass="10000 kg", propellant_mass="8000 kg", burn_time="50 s",
        isp="250 s", g0="9.8 m/s^2")
    assert abs(float(net) - 29.4) < 1e-9


def test_gate2026_ae_q55_excentricidad():
    # AE Q55: perigeo 300 km, apogeo 3000 km, R_T = 6378 km; excentricidad
    # redondeada a 3 decimales. Clave oficial: rango 0.167 a 0.169.
    el = P.elipse_por_apsides(body_radius="6378 km",
                              altitude_perigee="300 km",
                              altitude_apogee="3000 km")
    assert 0.167 <= float(el.e) <= 0.169