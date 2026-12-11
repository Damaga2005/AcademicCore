# SPDX-License-Identifier: MIT
"""Capa 26: pandeo FEM de viga, Walker, Y de grieta centrada y ramjet (ORACULO).

Oráculos: Euler π²EI/L² (articulada, 1 y 8 elementos) y π²EI/(4L²)
(voladizo) para el pandeo; Simpson numérico independiente para Walker;
fórmula √(sec) recomputada en float para Y; GATE 2023 AE Q35 para ramjet
(clave oficial 4800–4900 s, ver AEROSPACE_VALIDACION_OFICIAL_GATE2023.md)."""

from __future__ import annotations

import math
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.orbital.advanced_orbit import (
    fatigue_paris_life,
    fatigue_walker_life,
    fem_beam_buckling_load_n,
    geometry_factor_center_crack_finite_width,
)
from academic_core.domain.circuits.orbital.rocket import (
    ramjet_specific_impulse_from_efficiency,
)

E_MOD = D("200e9")
INERTIA = D("0.001")
SPAN = 2.0


def _beam(n, supports):
    elements = tuple((E_MOD, INERTIA, D(str(SPAN / n))) for _ in range(n))
    return fem_beam_buckling_load_n(elements=elements, supports=supports)


def test_buckling_articulada_1_y_8_elementos():
    ei = 200e9 * 0.001
    p1 = _beam(1, ((True, False), (True, False)))
    assert abs(float(p1) / (12 * ei / SPAN**2) - 1) < 1e-6
    sup8 = ((True, False),) + ((False, False),) * 7 + ((True, False),)
    p8 = _beam(8, sup8)
    ratio = float(p8) / (math.pi**2 * ei / SPAN**2)
    assert 1.0 < ratio < 1.001


def test_buckling_voladizo():
    sup = ((True, True),) + ((False, False),) * 8
    p = _beam(8, sup)
    exact = math.pi**2 * 200e9 * 0.001 / (4 * SPAN**2)
    assert abs(float(p) / exact - 1) < 1e-3


def _walker_numeric(ai, ac, dsig, coef_c, expo, ratio_r, gamma_w, steps=20000):
    lo, hi = math.log(ai), math.log(ac)
    h = (hi - lo) / steps
    total = 0.0
    for i in range(steps + 1):
        a = math.exp(lo + i * h)
        dk = dsig * math.sqrt(math.pi * a) * (1 - ratio_r) ** (gamma_w - 1)
        integrand = a / (coef_c * dk**expo)
        weight = 1.0 if i in (0, steps) else (4.0 if i % 2 else 2.0)
        total += weight * integrand
    return total * h / 3.0


def test_walker_contra_simpson_y_limites():
    kw = dict(initial_crack_m=D("0.001"), critical_crack_m=D("0.02"),
              stress_range_mpa=D(200), paris_coefficient=D("3e-11"),
              paris_exponent=D("3.2"))
    r = fatigue_walker_life(**kw, mean_stress_ratio=D("0.3"),
                            walker_exponent=D("0.5"))
    numeric = _walker_numeric(0.001, 0.02, 200.0, 3e-11, 3.2, 0.3, 0.5)
    assert abs(float(r.cycles) / numeric - 1) < 1e-6
    # γ=1: Paris plano; γ=0: Paris con Δσ/(1−R) (= ΔKmax).
    rp = fatigue_paris_life(**kw)
    r1 = fatigue_walker_life(**kw, mean_stress_ratio=D("0.3"),
                             walker_exponent=D(1))
    assert abs(float(r1.cycles) / float(rp.cycles) - 1) < 1e-12
    r0 = fatigue_paris_life(
        initial_crack_m=D("0.001"), critical_crack_m=D("0.02"),
        stress_range_mpa=D(200) / D("0.7"), paris_coefficient=D("3e-11"),
        paris_exponent=D("3.2"))
    rg0 = fatigue_walker_life(**kw, mean_stress_ratio=D("0.3"),
                              walker_exponent=D(0))
    assert abs(float(rg0.cycles) / float(r0.cycles) - 1) < 1e-12


def test_y_grieta_centrada_y_ramjet_q35():
    y = geometry_factor_center_crack_finite_width(
        crack_half_length_m=D("0.04"), plate_width_m=D("0.1"))
    assert abs(float(y) / math.sqrt(1 / math.cos(math.pi * 0.4)) - 1) < 1e-12
    y_tiny = geometry_factor_center_crack_finite_width(
        crack_half_length_m=D("0.000001"), plate_width_m=D(1))
    assert abs(float(y_tiny) - 1.0) < 1e-9
    # GATE 2023 AE Q35: η=0,40, h=120 MJ/kg, V=1000 m/s, g=10 → Isp (clave 4800–4900).
    isp = ramjet_specific_impulse_from_efficiency(
        overall_efficiency=D("0.4"), heat_of_combustion_j_kg=D(120000000),
        flight_speed_m_s=D(1000), gravity_m_s2=D(10))
    assert 4800.0 <= float(isp) <= 4900.0


def test_layer26_dominio():
    with pytest.raises(ControlError):  # sin grados libres
        fem_beam_buckling_load_n(
            elements=((E_MOD, INERTIA, D(2)),),
            supports=((True, True), (True, True)))
    with pytest.raises(ControlError):  # R = 1 fuera del dominio declarado
        fatigue_walker_life(
            initial_crack_m=D("0.001"), critical_crack_m=D("0.01"),
            stress_range_mpa=D(200), paris_coefficient=D("3e-11"),
            paris_exponent=D("3.2"), mean_stress_ratio=D(1),
            walker_exponent=D("0.5"))
    with pytest.raises(ControlError):  # a/W = 0.5 singular
        geometry_factor_center_crack_finite_width(
            crack_half_length_m=D("0.05"), plate_width_m=D("0.1"))