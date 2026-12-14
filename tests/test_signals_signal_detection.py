# SPDX-License-Identifier: MIT
"""Tests de deteccion (signal_detection.py).

Oraculos: formulas analiticas cerradas Q(d/2sigma) escritas en el test,
Monte Carlo sembrado del propio modulo contrastado con la teoria en
intervalos estadisticos, e identidad de blanqueo delta^T R^-1 delta.
"""

import math

import pytest

from academic_core.domain.circuits.signals.signal_detection import (
    binary_known_signal_detector,
    binary_performance_analytic,
    binary_performance_colored,
    chi2_survival,
    energy_detector_performance,
    mary_detector,
    q_inverse,
    roc_binary,
    simulate_detection_mc,
    union_bound_error_mary,
    whiten_colored_signal,
)
from academic_core.domain.circuits.signals.trs_digital import q_func


def test_binary_detector_exact_on_noiseless_and_statistic():
    s0 = [0.0] * 8
    s1 = [1.0] * 8
    r1 = binary_known_signal_detector(s1, s0, s1, 0.7)
    r0 = binary_known_signal_detector(s0, s0, s1, 0.7)
    assert r1.decision == 1 and r0.decision == 0
    assert r1.statistic_z == pytest.approx(8.0)
    assert r0.statistic_z == pytest.approx(-8.0)
    assert r1.log_likelihood_ratio == pytest.approx(8.0 / 0.49)


def test_binary_performance_matches_closed_form():
    s0 = [0.0] * 8
    s1 = [1.0] * 8
    rep = binary_performance_analytic(s0, s1, 0.7)
    d = math.sqrt(8.0)
    assert rep.pd == pytest.approx(1.0 - q_func(d / (2 * 0.7)))
    assert rep.pfa == pytest.approx(q_func(d / (2 * 0.7)))
    assert rep.pe == pytest.approx(q_func(d / (2 * 0.7)))
    # Con prior1 alta el umbral baja y Pd sube; con prior1 baja, al reves.
    hi = binary_performance_analytic(s0, s1, 0.7, prior1=0.9)
    lo = binary_performance_analytic(s0, s1, 0.7, prior1=0.1)
    assert hi.threshold_z < 0 < lo.threshold_z
    assert hi.pd > rep.pd > lo.pd
    # Coste de falso alarma alto => umbral alto.
    costly = binary_performance_analytic(s0, s1, 0.7, cost_false_alarm=10.0)
    assert costly.threshold_z > rep.threshold_z
    assert costly.pfa < rep.pfa


def test_binary_mc_matches_analytic_within_sampling_error():
    s0 = [0.0] * 8
    s1 = [1.0] * 8
    rep = binary_performance_analytic(s0, s1, 0.7)
    mc = simulate_detection_mc([s0, s1], 0.7, 8000, seed=3)
    # Intervalo ~4 sigma binomial.
    for got, exp in zip(mc.correct_probability_per_hypothesis, [1.0 - rep.pfa, rep.pd]):
        tol = 4.0 * math.sqrt(exp * (1.0 - exp) / 8000) + 1e-9
        assert abs(got - exp) <= tol
    assert mc.confusion[0][0] + mc.confusion[0][1] == 8000


def test_roc_monotonic_and_endpoints():
    s0 = [0.0] * 6
    s1 = [1.0] * 6
    points = roc_binary(s0, s1, 0.8, [0.2, 0.05, 0.001])
    pds = [p.pd for p in points]
    assert pds[0] > pds[1] > pds[2]
    assert all(0.0 < p.pd < 1.0 for p in points)
    assert q_inverse(0.5) == pytest.approx(0.0, abs=1e-12)
    assert q_func(q_inverse(0.01)) == pytest.approx(0.01, abs=1e-9)


def test_mary_detector_and_union_bound():
    sigs = [[3.0, 0, 0, 0], [0, 3.0, 0, 0], [0, 0, 3.0, 0], [0, 0, 0, 3.0]]
    dec = mary_detector([2.9, 0.1, -0.2, 0.0], sigs, 1.0)
    assert dec.decision_index == 0
    # Senal nula equidistante: con priors iguales el ML elige una de las 4
    # (todas empatan en distancia); el resultado es determinista (max score).
    ub = union_bound_error_mary(sigs, 1.0)
    mc = simulate_detection_mc(sigs, 1.0, 3000, seed=4)
    for i in range(4):
        emp_err = 1.0 - mc.correct_probability_per_hypothesis[i]
        assert emp_err <= ub[i] + 0.01  # la cota de la union acota (contolancia MC)
    assert ub[0] == pytest.approx(3.0 * q_func(math.sqrt(18.0) / 2.0), rel=1e-12)


def test_colored_noise_whitening():
    R = [[1.0, 0.8], [0.8, 1.0]]
    rep, w0, w1 = binary_performance_colored([0.0, 0.0], [1.0, 0.0], R)
    d2_expected = 1.0 / (1.0 - 0.64)  # delta^T R^-1 delta
    assert rep.distance_squared == pytest.approx(d2_expected, rel=1e-12)
    assert rep.pd == pytest.approx(1.0 - q_func(math.sqrt(d2_expected) / 2.0))
    # El blanqueado verifica w^T w = s^T R^-1 s para cualquier s.
    s = [0.3, -0.7]
    w = whiten_colored_signal(s, R)
    # R^-1 = 1/0.36 * [[1,-0.8],[-0.8,1]]
    quad = (s[0] ** 2 - 2 * 0.8 * s[0] * s[1] + s[1] ** 2) / 0.36
    assert sum(v * v for v in w) == pytest.approx(quad, rel=1e-12)
    with pytest.raises(Exception):
        whiten_colored_signal(s, [[1.0, 2.0], [2.0, 1.0]])  # no definida positiva


def test_energy_detector_against_chi2_values():
    # Valores de tablas chi2: P(Chi2_4 > 5) = 0.2873 (verificacion independiente).
    assert chi2_survival(5.0, 4.0) == pytest.approx(0.2873, abs=1e-4)
    rep = energy_detector_performance(10.0, 1.0, 20, target_pfa=0.05)
    assert rep.pfa == pytest.approx(0.05, abs=1e-9)
    assert 0.0 < rep.pd < 1.0
    # Con mas energia de senal, Pd mayor a igual Pfa.
    rep2 = energy_detector_performance(40.0, 1.0, 20, target_pfa=0.05)
    assert rep2.pd > rep.pd
    # Umbral explicito coherente con target_pfa.
    rep3 = energy_detector_performance(10.0, 1.0, 20, threshold_energy=rep.threshold_energy)
    assert rep3.pd == pytest.approx(rep.pd)
    assert rep3.pfa == pytest.approx(0.05, abs=1e-9)
    with pytest.raises(Exception):
        energy_detector_performance(10.0, 1.0, 20)  # falta umbral/Pfa
    with pytest.raises(Exception):
        energy_detector_performance(10.0, 1.0, 20, threshold_energy=5.0, target_pfa=0.05)


def test_detection_validation():
    with pytest.raises(Exception):
        binary_known_signal_detector([1.0], [0.0], [1.0, 2.0], 1.0)
    with pytest.raises(Exception):
        binary_performance_analytic([0.0], [0.0], 1.0)  # distancia nula
    with pytest.raises(Exception):
        mary_detector([1.0], [], 1.0)
    with pytest.raises(Exception):
        q_inverse(1.5)