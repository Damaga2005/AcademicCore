# SPDX-License-Identifier: MIT
"""FEM tetraédrico lineal 3D y vida de Paris (capa ORACULO).

Oráculos independientes: patch test de tracción uniforme en cubo descompuesto
en 6 tetraedros de Kuhn (tensiones y desplazamientos exactos conocidos),
voladizo mallado contra la solución de viga (locking tet4 declarado), e
integración numérica por Simpson de la ley de Paris frente al cierre
analítico del motor."""

from __future__ import annotations

import math
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.orbital.advanced_orbit import (
    critical_crack_length_m,
    fatigue_paris_life,
    fem_tetrahedra_3d,
)

E_MOD = D("200e9")
NU = D("0.3")

# Tetraedros de Kuhn del cubo unidad (índice de nodo = x + 2y + 4z).
KUHN = ((0, 1, 3, 7), (0, 1, 5, 7), (0, 2, 3, 7),
        (0, 2, 6, 7), (0, 4, 5, 7), (0, 4, 6, 7))


def test_tet_patch_traccion_uniforme():
    nodes = [(D(0), D(0), D(0)), (D(1), D(0), D(0)), (D(0), D(1), D(0)),
             (D(1), D(1), D(0)), (D(0), D(0), D(1)), (D(1), D(0), D(1)),
             (D(0), D(1), D(1)), (D(1), D(1), D(1))]
    sigma = D(1000000)
    forces = [(0, 0, 0)] * 8
    # Cargas consistentes de tracción uniforme σx sobre la cara x=1
    # (triángulos (1,3,7) y (1,7,5): esquinas σ/3 y σ/6 con A=1).
    forces[1] = (sigma / 3, 0, 0)
    forces[7] = (sigma / 3, 0, 0)
    forces[3] = (sigma / 6, 0, 0)
    forces[5] = (sigma / 6, 0, 0)
    fixed = [(nd, 0) for nd in (0, 2, 4, 6)] + [(nd, 1) for nd in (0, 1, 4, 5)] \
        + [(nd, 2) for nd in (0, 1, 2, 3)]
    r = fem_tetrahedra_3d(nodes=tuple(nodes), elements=KUHN,
                          youngs_modulus_pa=E_MOD, poisson_ratio=NU,
                          nodal_forces_n=tuple(forces), fixed_dofs=tuple(fixed))
    for s in r.element_stresses_pa:
        assert abs(float(s[0]) / 1e6 - 1) < 1e-9
        assert all(abs(float(s[i])) < 1.0 for i in range(1, 6))
    for nd in (1, 3, 5, 7):
        assert abs(float(r.displacements_m[nd][0]) / 5e-6 - 1) < 1e-9
    for nd in (2, 3, 6, 7):
        assert abs(float(r.displacements_m[nd][1]) / -1.5e-6 - 1) < 1e-9


def test_tet_voladizo_locking_declarado():
    def nid(ix, iy, iz):
        return (ix * 3 + iy) * 3 + iz

    nodes = []
    for ix in range(9):
        for iy in range(3):
            for iz in range(3):
                nodes.append((D(ix) * D("0.5"), D(iy) * D("0.25"), D(iz) * D("0.25")))
    elements = []
    for ix in range(8):
        for iy in range(2):
            for iz in range(2):
                corner = {(bx, by, bz): nid(ix + bx, iy + by, iz + bz)
                          for bx in (0, 1) for by in (0, 1) for bz in (0, 1)}

                def lid(bits, corner=corner):
                    return corner[(bits & 1, (bits >> 1) & 1, (bits >> 2) & 1)]

                elements.extend(tuple(lid(b) for b in tet) for tet in KUHN)
    forces = [(0, 0, 0)] * len(nodes)
    tip = [nid(8, iy, iz) for iy in range(3) for iz in range(3)]
    for nd in tip:
        forces[nd] = (0, 0, D(-10000) / 9)
    fixed_nodes = tuple(nid(0, iy, iz) for iy in range(3) for iz in range(3))
    r = fem_tetrahedra_3d(nodes=tuple(nodes), elements=tuple(elements),
                          youngs_modulus_pa=E_MOD, poisson_ratio=NU,
                          nodal_forces_n=tuple(forces), fixed_nodes=fixed_nodes)
    avg_uz = sum(float(r.displacements_m[nd][2]) for nd in tip) / len(tip)
    inertia = 0.5 * 0.5**3 / 12
    w_beam = 10000.0 * 64.0 / (3 * 200e9 * inertia)
    ratio = abs(avg_uz) / w_beam
    # Locking tet4 con 2×2 elementos en la sección: mucho más rígido que la
    # viga (observado 0,36); se fija como evidencia acotada, no como exactitud.
    assert avg_uz < 0
    assert 0.25 < ratio < 0.5


def test_tet_dominio():
    with pytest.raises(ControlError):  # tetraedro degenerado (coplanario)
        fem_tetrahedra_3d(
            nodes=((0, 0, 0), (1, 0, 0), (0, 1, 0), (1, 1, 0)),
            elements=((0, 1, 2, 3),), youngs_modulus_pa=E_MOD, poisson_ratio=NU,
            nodal_forces_n=((0, 0, 0),) * 4, fixed_nodes=(0,))
    with pytest.raises(ControlError):  # nodo fuera de rango
        fem_tetrahedra_3d(
            nodes=((0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1)),
            elements=((0, 1, 2, 9),), youngs_modulus_pa=E_MOD, poisson_ratio=NU,
            nodal_forces_n=((0, 0, 0),) * 4, fixed_nodes=(0,))


def _paris_numeric(ai, ac, d_sigma, coef_c, exponent_m, y_fac, steps=20000):
    lo, hi = math.log(ai), math.log(ac)
    h = (hi - lo) / steps
    total = 0.0
    for i in range(steps + 1):
        a = math.exp(lo + i * h)
        integrand = a / (coef_c * (y_fac * d_sigma * math.sqrt(math.pi * a)) ** exponent_m)
        weight = 1.0 if i in (0, steps) else (4.0 if i % 2 else 2.0)
        total += weight * integrand
    return total * h / 3.0


def test_paris_contra_integracion_numerica():
    # m ≠ 2 y m = 2 (rama logarítmica), con Y ≠ 1 y Y = 1.
    for (ai, ac, dsig, coef_c, expo, y_fac) in (
            (0.001, 0.01, 200.0, 3e-11, 3.2, 1.12),
            (0.001, 0.02, 150.0, 1e-9, 2.0, 1.0)):
        r = fatigue_paris_life(
            initial_crack_m=D(str(ai)), critical_crack_m=D(str(ac)),
            stress_range_mpa=D(str(dsig)), paris_coefficient=D(str(coef_c)),
            paris_exponent=D(str(expo)), geometry_factor=D(str(y_fac)))
        numeric = _paris_numeric(ai, ac, dsig, coef_c, expo, y_fac)
        assert abs(float(r.cycles) / numeric - 1) < 1e-6
        assert not r.stopped_at_threshold
        assert float(r.final_crack_m) == ac


def test_paris_umbral_y_grieta_critica():
    r = fatigue_paris_life(
        initial_crack_m=D("0.001"), critical_crack_m=D("0.01"),
        stress_range_mpa=D(50), paris_coefficient=D("3e-11"),
        paris_exponent=D("3.2"), threshold_delta_k_mpa_sqrt_m=D(5))
    # ΔK(ai) = 50·√(π·0,001) ≈ 2,80 < 5: sin crecimiento.
    assert float(r.cycles) == 0.0
    assert r.stopped_at_threshold
    assert float(r.final_crack_m) == 0.001
    ac = critical_crack_length_m(fracture_toughness_mpa_sqrt_m=D(50),
                                 max_stress_mpa=D(400), geometry_factor=D("1.1"))
    assert abs(float(ac) / ((50.0 / (1.1 * 400.0)) ** 2 / math.pi) - 1) < 1e-12


def test_paris_dominio():
    with pytest.raises(ControlError):  # ac <= ai
        fatigue_paris_life(initial_crack_m=D("0.01"), critical_crack_m=D("0.001"),
                           stress_range_mpa=D(200), paris_coefficient=D("3e-11"),
                           paris_exponent=D("3.2"))
    with pytest.raises(ControlError):  # C nulo
        fatigue_paris_life(initial_crack_m=D("0.001"), critical_crack_m=D("0.01"),
                           stress_range_mpa=D(200), paris_coefficient=D(0),
                           paris_exponent=D("3.2"))