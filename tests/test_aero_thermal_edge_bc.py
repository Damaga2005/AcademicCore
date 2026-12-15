# SPDX-License-Identifier: MIT
"""BC laterales continuas en placa 2D (capa 106, AE-THM-001).

Oráculos: reducción 1D exacta con convección lateral derecha
(perfil lineal y T de cara por balance k/L frente a h), balance
global Σreacciones + generación = conv_out + rad_out linealizada
calculado desde las temperaturas devueltas, y equilibrio
transitorio→estacionario con convección lateral.
"""

from __future__ import annotations

import pytest
from decimal import Decimal as D

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.orbital.advanced_orbit import (
    fem_thermal_plate_2d,
    fem_thermal_plate_2d_transient,
)

KW = dict(nx=4, ny=3, dx_m=D("0.25"), dy_m=D("0.25"),
          conductivity_w_mk=D(200), thickness_m=D("0.01"))
SIGMA = 5.670374419e-8


def _seg_rad_lin(t1, t2, eps=0.9, tsur=300.0):
    tm = 0.5 * (t1 + t2)
    h = eps * SIGMA * (tm + tsur) * (tm * tm + tsur * tsur)
    return h * 0.25 * 0.01 * (tm - tsur)


def test_lateral_1d_exacta():
    dirs = tuple((0, j, D(300)) for j in range(4))
    r = fem_thermal_plate_2d(
        **KW, dirichlet_temperatures_k=dirs,
        edge_convection_bc=(("right", D(50), D(400)),))
    t_face = (200.0 * 300.0 + 50.0 * 400.0) / (200.0 + 50.0)
    expected = [300.0 + (t_face - 300.0) * i / 4.0 for i in range(5)]
    for row in r.temperatures_k:
        assert [float(v) for v in row] == pytest.approx(expected, abs=1e-9)


def test_balance_lateral():
    dirs = tuple((0, j, D(300)) for j in range(4))
    r = fem_thermal_plate_2d(
        **KW, dirichlet_temperatures_k=dirs,
        edge_convection_bc=(("right", D(50), D(300)),),
        edge_radiation_bc=(("top", D("0.9"), D(300)),),
        volumetric_heat_w_m3=D(1000))
    temps = [[float(v) for v in row] for row in r.temperatures_k]
    conv_out = sum(50.0 * 0.25 * 0.01
                   * ((temps[j][4] + temps[j + 1][4]) / 2.0 - 300.0)
                   for j in range(3))
    rad_out = sum(_seg_rad_lin(temps[3][i], temps[3][i + 1])
                  for i in range(4))
    assert float(r.total_reaction_w) + 7.5 == pytest.approx(
        conv_out + rad_out, abs=1e-9)


def test_transitorio_lateral_equilibrio():
    dirs = tuple((0, j, D(300)) for j in range(4))
    edge = (("right", D(50), D(400)),)
    init = tuple(tuple(D(350) for _ in range(5)) for _ in range(4))
    steady = fem_thermal_plate_2d(**KW, dirichlet_temperatures_k=dirs,
                                  edge_convection_bc=edge)
    trans = fem_thermal_plate_2d_transient(
        **KW, density_kg_m3=D(2700), specific_heat_j_kg_k=D(900),
        initial_temperatures_k=init, dirichlet_temperatures_k=dirs,
        edge_convection_bc=edge, duration_s=D(120000), step_s=D(500))
    err = max(abs(float(trans.temperatures_k[j][i])
                  - float(steady.temperatures_k[j][i]))
              for j in range(4) for i in range(5))
    assert err < 1e-5


def test_transitorio_rad_lateral_equilibrio():
    dirs = tuple((0, j, D(300)) for j in range(4))
    edge_conv = (("right", D(50), D(300)),)
    edge_rad = (("top", D("0.9"), D(300)),)
    steady = fem_thermal_plate_2d(
        **KW, dirichlet_temperatures_k=dirs, edge_convection_bc=edge_conv,
        edge_radiation_bc=edge_rad, volumetric_heat_w_m3=D(1000))
    init = tuple(tuple(D(350) for _ in range(5)) for _ in range(4))
    trans = fem_thermal_plate_2d_transient(
        **KW, density_kg_m3=D(2700), specific_heat_j_kg_k=D(900),
        initial_temperatures_k=init, dirichlet_temperatures_k=dirs,
        edge_convection_bc=edge_conv, edge_radiation_bc=edge_rad,
        volumetric_heat_w_m3=D(1000), duration_s=D(120000),
        step_s=D(500))
    err = max(abs(float(trans.temperatures_k[j][i])
                  - float(steady.temperatures_k[j][i]))
              for j in range(4) for i in range(5))
    assert err < 1e-5
    temps = [[float(v) for v in row] for row in trans.temperatures_k]
    conv_out = sum(50.0 * 0.25 * 0.01
                   * ((temps[j][4] + temps[j + 1][4]) / 2.0 - 300.0)
                   for j in range(3))

    def seg_rad_lin(t1, t2):
        tm = 0.5 * (t1 + t2)
        h = 0.9 * SIGMA * (tm + 300.0) * (tm * tm + 300.0**2)
        return h * 0.25 * 0.01 * (tm - 300.0)

    rad_out = sum(seg_rad_lin(temps[3][i], temps[3][i + 1])
                  for i in range(4))
    assert float(trans.total_final_reaction_w) + 7.5 == pytest.approx(
        conv_out + rad_out, abs=1e-6)


def test_rad_lateral_uniforme_transitorio():
    init = tuple(tuple(D(350) for _ in range(5)) for _ in range(4))
    edges = tuple((e, D("0.9"), D(350))
                  for e in ("left", "right", "bottom", "top"))
    r = fem_thermal_plate_2d_transient(
        **KW, density_kg_m3=D(2700), specific_heat_j_kg_k=D(900),
        initial_temperatures_k=init, edge_radiation_bc=edges,
        duration_s=D(1000), step_s=D(50))
    for row in r.temperatures_k:
        assert all(abs(float(v) - 350.0) < 1e-9 for v in row)


def test_dominio_rad_lateral_transitoria():
    init = tuple(tuple(D(350) for _ in range(5)) for _ in range(4))
    with pytest.raises(ControlError):
        fem_thermal_plate_2d_transient(
            **KW, density_kg_m3=D(2700), specific_heat_j_kg_k=D(900),
            initial_temperatures_k=init,
            edge_radiation_bc=(("top", D("1.5"), D(300)),),
            duration_s=D(10), step_s=D(1))
    with pytest.raises(ControlError):
        fem_thermal_plate_2d_transient(
            **KW, density_kg_m3=D(2700), specific_heat_j_kg_k=D(900),
            initial_temperatures_k=init,
            edge_radiation_bc=(("top", D("0.9"), D(300)),
                               ("top", D("0.5"), D(300))),
            duration_s=D(10), step_s=D(1))

def test_por_segmento_uniforme_y_variable():
    dirs = tuple((0, j, D(300)) for j in range(4))
    scalar = fem_thermal_plate_2d(
        **KW, dirichlet_temperatures_k=dirs,
        edge_convection_bc=(("right", D(50), D(400)),))
    per_seg = fem_thermal_plate_2d(
        **KW, dirichlet_temperatures_k=dirs,
        edge_convection_bc=(("right", D(50), D(400),
                             (D(50), D(50), D(50))),))
    for rs, rp in zip(scalar.temperatures_k, per_seg.temperatures_k):
        assert [float(v) for v in rs] == pytest.approx(
            [float(v) for v in rp], abs=1e-12)
    var = fem_thermal_plate_2d(
        **KW, dirichlet_temperatures_k=dirs,
        edge_convection_bc=(("right", D(50), D(400),
                             (D(200), D(0), D(200))),))
    assert float(var.temperatures_k[0][4]) != float(
        var.temperatures_k[2][4])
    assert float(var.temperatures_k[1][4]) < float(
        var.temperatures_k[0][4])


def test_por_segmento_balance_y_transitorio():
    dirs = tuple((0, j, D(300)) for j in range(4))
    conv_var = (("right", D(50), D(300), (D(200), D(0), D(200))),)
    eps_var = (("top", D("0.9"), D(300),
                (D("0.9"), D("0.1"), D("0.9"), D("0.1"))),)
    r = fem_thermal_plate_2d(
        **KW, dirichlet_temperatures_k=dirs, edge_convection_bc=conv_var,
        edge_radiation_bc=eps_var, volumetric_heat_w_m3=D(1000))
    temps = [[float(v) for v in row] for row in r.temperatures_k]
    hs = [200.0, 0.0, 200.0]
    conv_out = sum(hs[j] * 0.25 * 0.01
                   * ((temps[j][4] + temps[j + 1][4]) / 2.0 - 300.0)
                   for j in range(3))
    epss = [0.9, 0.1, 0.9, 0.1]
    rad_out = sum(
        (lambda tm, e: e * SIGMA * (tm + 300.0) * (tm * tm + 300.0**2)
         * 0.25 * 0.01 * (tm - 300.0))(0.5 * (temps[3][i] + temps[3][i + 1]),
                                        epss[i])
        for i in range(4))
    assert float(r.total_reaction_w) + 7.5 == pytest.approx(
        conv_out + rad_out, abs=1e-9)
    init = tuple(tuple(D(350) for _ in range(5)) for _ in range(4))
    steady_var = fem_thermal_plate_2d(
        **KW, dirichlet_temperatures_k=dirs,
        edge_convection_bc=(("right", D(50), D(400),
                             (D(200), D(0), D(200))),))
    trans = fem_thermal_plate_2d_transient(
        **KW, density_kg_m3=D(2700), specific_heat_j_kg_k=D(900),
        initial_temperatures_k=init, dirichlet_temperatures_k=dirs,
        edge_convection_bc=(("right", D(50), D(400),
                             (D(200), D(0), D(200))),),
        duration_s=D(120000), step_s=D(500))
    err = max(abs(float(trans.temperatures_k[j][i])
                  - float(steady_var.temperatures_k[j][i]))
              for j in range(4) for i in range(5))
    assert err < 1e-5


def test_dominio_segmentos():
    with pytest.raises(ControlError):
        fem_thermal_plate_2d(
            **KW, edge_convection_bc=(("right", D(50), D(300),
                                       (D(50), D(50))),))
    with pytest.raises(ControlError):
        fem_thermal_plate_2d(
            **KW, edge_radiation_bc=(("top", D("0.9"), D(300),
                                      (D("1.5"), D(0.5), D(0.5), D(0.5))),))

def test_h_temperatura_1d():
    dirs = tuple((0, j, D(300)) for j in range(4))

    def f(tf):
        return 200.0 * (tf - 300.0) - 50.0 * (tf / 400.0) * (400.0 - tf)

    lo, hi = 300.0, 400.0
    for _ in range(100):
        mid = 0.5 * (lo + hi)
        if f(lo) * f(mid) <= 0:
            hi = mid
        else:
            lo = mid
    t_face_hand = 0.5 * (lo + hi)
    r = fem_thermal_plate_2d(
        **KW, dirichlet_temperatures_k=dirs,
        edge_convection_bc=(("right", D(50), D(400), None, D(1)),))
    assert float(r.temperatures_k[0][4]) == pytest.approx(
        t_face_hand, abs=1e-6)
    for row in r.temperatures_k:
        assert [float(v) for v in row] == pytest.approx(
            [float(v) for v in r.temperatures_k[0]], abs=1e-9)
    const = fem_thermal_plate_2d(
        **KW, dirichlet_temperatures_k=dirs,
        edge_convection_bc=(("right", D(50), D(400)),))
    exp0 = fem_thermal_plate_2d(
        **KW, dirichlet_temperatures_k=dirs,
        edge_convection_bc=(("right", D(50), D(400), None, D(0)),))
    for rc, rz in zip(const.temperatures_k, exp0.temperatures_k):
        assert [float(v) for v in rc] == pytest.approx(
            [float(v) for v in rz], abs=1e-12)


def test_h_temperatura_balance_y_transitorio():
    dirs = tuple((0, j, D(300)) for j in range(4))
    conv_var = (("right", D(50), D(400), (D(200), D(0), D(200)), D(1)),)
    r = fem_thermal_plate_2d(
        **KW, dirichlet_temperatures_k=dirs, edge_convection_bc=conv_var,
        volumetric_heat_w_m3=D(1000))
    temps = [[float(v) for v in row] for row in r.temperatures_k]
    hs = [200.0, 0.0, 200.0]
    conv_out = sum(
        hs[j] * (0.5 * (temps[j][4] + temps[j + 1][4]) / 400.0)
        * 0.25 * 0.01 * ((temps[j][4] + temps[j + 1][4]) / 2.0 - 400.0)
        for j in range(3))
    assert float(r.total_reaction_w) + 7.5 == pytest.approx(
        conv_out, abs=1e-9)
    init = tuple(tuple(D(350) for _ in range(5)) for _ in range(4))
    steady = fem_thermal_plate_2d(
        **KW, dirichlet_temperatures_k=dirs,
        edge_convection_bc=(("right", D(50), D(400), None, D(1)),))
    trans = fem_thermal_plate_2d_transient(
        **KW, density_kg_m3=D(2700), specific_heat_j_kg_k=D(900),
        initial_temperatures_k=init, dirichlet_temperatures_k=dirs,
        edge_convection_bc=(("right", D(50), D(400), None, D(1)),),
        duration_s=D(120000), step_s=D(500))
    err = max(abs(float(trans.temperatures_k[j][i])
                  - float(steady.temperatures_k[j][i]))
              for j in range(4) for i in range(5))
    assert err < 1e-5


def test_dominio_h_temperatura():
    with pytest.raises(ControlError):
        fem_thermal_plate_2d(
            **KW, edge_convection_bc=(("right", D(50), D(0), None, D(1)),))
    with pytest.raises(ControlError):
        fem_thermal_plate_2d(
            **KW, edge_radiation_bc=(("top", D("0.9"), D(0), None, D(1)),))

def test_dominio_lateral():
    with pytest.raises(ControlError):
        fem_thermal_plate_2d(**KW, edge_convection_bc=(("diagonal", D(1), D(300)),))
    with pytest.raises(ControlError):
        fem_thermal_plate_2d(
            **KW, edge_radiation_bc=(("top", D("1.5"), D(300)),))
    with pytest.raises(ControlError):
        fem_thermal_plate_2d(
            **KW, edge_convection_bc=(("right", D(1), D(300)),
                                      ("right", D(2), D(300))))


def test_lateral_tabular_constante_equivale_a_constante():
    dirs = tuple((0, j, D(300)) for j in range(4))
    base = fem_thermal_plate_2d(
        **KW, dirichlet_temperatures_k=dirs,
        edge_convection_bc=(("right", D(50), D(400)),))
    tab = fem_thermal_plate_2d(
        **KW, dirichlet_temperatures_k=dirs,
        edge_convection_bc=(("right", D(50), D(400), None,
                           ((D(200), D(7)), (D(600), D(7)))),))
    for rb, rt in zip(base.temperatures_k, tab.temperatures_k):
        assert [float(v) for v in rb] == pytest.approx(
            [float(v) for v in rt], abs=1e-8)


def test_lateral_tabular_lineal_equivale_potencia_1():
    dirs = tuple((0, j, D(300)) for j in range(4))
    power = fem_thermal_plate_2d(
        **KW, dirichlet_temperatures_k=dirs,
        edge_convection_bc=(("right", D(50), D(300), None, D(1)),))
    tab = fem_thermal_plate_2d(
        **KW, dirichlet_temperatures_k=dirs,
        edge_convection_bc=(("right", D(50), D(300), None,
                           ((D(300), D(1)), (D(600), D(2)))),))
    for rp, rt in zip(power.temperatures_k, tab.temperatures_k):
        assert [float(v) for v in rp] == pytest.approx(
            [float(v) for v in rt], abs=1e-8)


def test_lateral_tabular_invalido():
    dirs = tuple((0, j, D(300)) for j in range(4))
    with pytest.raises(ControlError):
        fem_thermal_plate_2d(
            **KW, dirichlet_temperatures_k=dirs,
            edge_convection_bc=(("right", D(50), D(400), None,
                               ((D(200), D(1)),)),))
    with pytest.raises(ControlError):
        fem_thermal_plate_2d(
            **KW, dirichlet_temperatures_k=dirs,
            edge_convection_bc=(("right", D(50), D(400), None,
                               ((D(500), D(1)), (D(600), D(2)))),))


def test_lateral_rad_tabular_constante_equivale():
    dirs = tuple((0, j, D(300)) for j in range(4))
    base = fem_thermal_plate_2d(
        **KW, dirichlet_temperatures_k=dirs,
        edge_radiation_bc=(("top", D("0.9"), D(300)),),
        volumetric_heat_w_m3=D(1000))
    tab = fem_thermal_plate_2d(
        **KW, dirichlet_temperatures_k=dirs,
        edge_radiation_bc=(("top", D("0.9"), D(300), None,
                          ((D(200), D(3)), (D(600), D(3)))),),
        volumetric_heat_w_m3=D(1000))
    for rb, rt in zip(base.temperatures_k, tab.temperatures_k):
        assert [float(v) for v in rb] == pytest.approx(
            [float(v) for v in rt], abs=1e-8)


def test_lateral_tabular_transitorio_constante():
    dirs = tuple((0, j, D(300)) for j in range(4))
    init = tuple(tuple(D(350) for _ in range(5)) for _ in range(4))
    kwt = dict(density_kg_m3=D(2700), specific_heat_j_kg_k=D(900),
               initial_temperatures_k=init, dirichlet_temperatures_k=dirs,
               volumetric_heat_w_m3=D(1000), duration_s=D(5000), step_s=D(500))
    base = fem_thermal_plate_2d_transient(
        **KW, **kwt, edge_convection_bc=(("right", D(50), D(400)),))
    tab = fem_thermal_plate_2d_transient(
        **KW, **kwt,
        edge_convection_bc=(("right", D(50), D(400), None,
                           ((D(200), D(7)), (D(600), D(7)))),))
    for rb, rt in zip(base.temperatures_k, tab.temperatures_k):
        assert [float(v) for v in rb] == pytest.approx(
            [float(v) for v in rt], abs=1e-8)


def test_tabular_modos_extrapolacion():
    from academic_core.domain.circuits.control.errors import ControlStatus
    from academic_core.domain.circuits.orbital.fem_thermal import (
        _parse_tempdep,
        _tempdep_factor,
    )

    pairs = ((D(300), D(1)), (D(600), D(2)))
    mc = _parse_tempdep(pairs, D(300), "h(T)")
    ml = _parse_tempdep(("table", pairs, "linear"), D(300), "h(T)")
    me = _parse_tempdep(("table", pairs, "error"), D(300), "h(T)")
    assert _tempdep_factor(mc, 900.0, 300.0) == pytest.approx(2.0)
    assert _tempdep_factor(ml, 900.0, 300.0) == pytest.approx(3.0)
    assert _tempdep_factor(("power", 1.0), 900.0, 300.0) == pytest.approx(3.0)
    assert _tempdep_factor(ml, 450.0, 300.0) == pytest.approx(1.5)
    with pytest.raises(ControlError) as exc:
        _tempdep_factor(me, 900.0, 300.0)
    assert exc.value.status is ControlStatus.UNSUPPORTED
    with pytest.raises(ControlError):
        _parse_tempdep(("table", pairs, "bogus"), D(300), "h(T)")
