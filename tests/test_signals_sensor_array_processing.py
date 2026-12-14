# SPDX-License-Identifier: MIT
"""Tests de arrays de sensores (sensor_array_processing.py).

Oraculos: geometria conocida por construccion (delays, DoA, TDOA
exactos) y trayectoria Kalman conocida sembrada.
"""

import math
import random

import pytest

from academic_core.domain.circuits.signals.sensor_array_processing import (
    apply_array_delays,
    array_response,
    delay_and_sum_beamform,
    estimate_delay_between_sensors,
    estimate_direction_of_arrival,
    kalman_track,
    localize_source_tdoa,
    mvdr_beamformer,
    range_from_roundtrip_delay,
    steering_vector,
)

DT = 1.0 / 8000.0
C = 343.0


def _signal(n=2000):
    return [math.sin(2 * math.pi * 440 * i * DT) + 0.5 * math.sin(2 * math.pi * 880 * i * DT + 1.0) for i in range(n)]


def test_steering_vector_phases():
    pos = [(0.0, 0.0), (0.5, 0.0)]
    lam = C / 440.0
    a = steering_vector(pos, 0.0, lam)  # fuente en +x: fase k*x
    assert a[0] == pytest.approx(1.0 + 0j)
    expected = complex(math.cos(2 * math.pi * 0.5 / lam), math.sin(2 * math.pi * 0.5 / lam))
    assert a[1] == pytest.approx(expected)
    with pytest.raises(Exception):
        steering_vector(pos, 0.0, 0.0)


def test_das_beamform_at_true_angle_reconstructs():
    sig = _signal()
    pos = [(-0.5, 0.0), (0.0, 0.0), (0.5, 0.0), (1.0, 0.0)]
    ang = math.radians(35)
    sensor_sigs = apply_array_delays(sig, pos, ang, C, DT)
    y = delay_and_sum_beamform(sensor_sigs, pos, ang, C, DT)
    err_rms = math.sqrt(sum((y[i] - sig[i]) ** 2 for i in range(200, 1800)) / 1600)
    assert err_rms < 0.05
    y_wrong = delay_and_sum_beamform(sensor_sigs, pos, math.radians(-20), C, DT)
    err_wrong = math.sqrt(sum((y_wrong[i] - sig[i]) ** 2 for i in range(200, 1800)) / 1600)
    assert err_wrong > 3 * err_rms


def test_doa_with_2d_array_resolves_azimuth():
    sig = _signal()
    pos = [(0.0, 0.0), (0.5, 0.0), (0.0, 0.5), (0.5, 0.5)]
    ang = math.radians(35)
    sensor_sigs = apply_array_delays(sig, pos, ang, C, DT)
    est, _angles, _powers = estimate_direction_of_arrival(sensor_sigs, pos, C, DT)
    assert math.degrees(est) == pytest.approx(35.0, abs=3.0)


def test_mvdr_distortionless_and_suppresses_interferer():
    sig = _signal()
    pos = [(-0.5, 0.0), (0.0, 0.0), (0.5, 0.0), (1.0, 0.0)]
    ang = math.radians(35)
    lam = C / 440.0
    sensor_sigs = apply_array_delays(sig, pos, ang, C, DT)
    interferer = apply_array_delays([2.0 * math.sin(2 * math.pi * 440 * i * DT + 2.0) for i in range(len(sig))], pos, math.radians(-40), C, DT)
    mixed = [[sensor_sigs[m][n] + interferer[m][n] for n in range(len(sig))] for m in range(4)]
    mv = mvdr_beamformer(mixed, pos, ang, lam)
    a = steering_vector(pos, ang, lam)
    distortionless = sum(w.conjugate() * av for w, av in zip(mv.weights, a))
    assert abs(distortionless) == pytest.approx(1.0, abs=1e-6)
    resp_target = array_response(mv.weights, pos, ang, lam)
    resp_interf = array_response(mv.weights, pos, math.radians(-40), lam)
    assert resp_target > resp_interf


def test_delay_between_sensors_and_tdoa_localization():
    sig = _signal()
    pos = [(-0.5, 0.0), (0.0, 0.0), (0.5, 0.0)]
    ang = math.radians(35)
    ss = apply_array_delays(sig, pos, ang, C, DT)
    d_est = estimate_delay_between_sensors(ss[0], ss[2], 50)
    # Pico en k = adv0 - adv2 (ver convencion de estimate_cross_correlation).
    expected = ((pos[0][0] - pos[2][0]) * math.cos(ang)) / (C * DT)
    assert d_est == pytest.approx(expected, abs=0.5)
    # Localizacion exacta por TDOA geometrico.
    sensors = [(0.0, 0.0), (10.0, 0.0), (0.0, 10.0), (10.0, 10.0)]
    src = (13.0, 7.0)
    ds = [math.hypot(src[0] - p[0], src[1] - p[1]) for p in sensors]
    tdoa = [(ds[i] - ds[0]) / C for i in range(1, 4)]
    x, y, rms = localize_source_tdoa(sensors, tdoa, C, search_region=(-5, 25, -5, 25), grid_step=0.25)
    assert (x, y) == pytest.approx(src, abs=0.3)
    assert rms < 0.05
    assert range_from_roundtrip_delay(160, 8000, 343.0) == pytest.approx(3.43)


def test_kalman_track_beats_raw_measurements():
    rng = random.Random(8)
    dt = 0.1
    true_pos = [1.5 * n * dt for n in range(500)]
    meas = [p + rng.gauss(0, 0.2) for p in true_pos]
    tr = kalman_track(meas, dt, 0.04, process_accel_variance=0.01)
    err_raw = math.sqrt(sum((meas[i] - true_pos[i]) ** 2 for i in range(100, 500)) / 400)
    err_k = math.sqrt(sum((tr.position[i] - true_pos[i]) ** 2 for i in range(100, 500)) / 400)
    assert err_k < 0.4 * err_raw
    assert tr.velocity[-1] == pytest.approx(1.5, abs=0.15)
    assert tr.position_variance[-1] < 0.04