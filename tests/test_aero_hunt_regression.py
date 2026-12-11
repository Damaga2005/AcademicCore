# SPDX-License-Identifier: MIT
"""Regresión de la caza de fallos (capa 27): checks independientes de motor.

Pórtico en dirección arbitraria contra la solución analítica descompuesta en
ejes locales, cercha aleatoria contra un ensamblaje float independiente en el
test, round-trip estado→elementos, inversa BER y déficit del MoC planar a
Me=3 (observado −2,1 % en altura frente a A/A*, lejos del 16 % de la tesis
UPC: se fija como cota, no como exactitud)."""

from __future__ import annotations

import math
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.orbital import problems as P
from academic_core.domain.circuits.orbital.advanced_orbit import (
    fem_frame3d_analysis,
    fem_truss3d_analysis,
)
from academic_core.domain.circuits.orbital.moc_nozzle import moc_minimum_length_nozzle
from academic_core.domain.circuits.satcom.link_problems import (
    ber_from_ebno_db,
    required_ebno_db_for_ber,
)

E_MOD = D("200e9")
G_MOD = D("77e9")
AREA = D("0.002")
IY = D("8e-6")
IZ = D("20e-6")
J_TOR = D("12e-6")


def _axes():
    ex = (1 / 3, 2 / 3, 2 / 3)

    def cross(a, b):
        return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2],
                a[0] * b[1] - a[1] * b[0])

    def norm(v):
        n = math.sqrt(sum(x * x for x in v))
        return tuple(x / n for x in v)

    ez = norm(cross(ex, (0.0, 1.0, 0.0)))
    return ey if False else (ex, cross(ez, ex), ez)


def test_frame_direccion_arbitraria():
    _ex, ey, ez = _axes()
    span = 3.0
    for axis, inertia in ((ey, 20e-6), (ez, 8e-6)):
        force = tuple(D(str(-1000.0 * a)) for a in axis)
        r = fem_frame3d_analysis(
            nodes=((0, 0, 0), (1, 2, 2)),
            elements=((0, 1, E_MOD, G_MOD, AREA, IY, IZ, J_TOR),),
            nodal_loads_n_m=((0, 0, 0, 0, 0, 0), force + (0, 0, 0)),
            supports=((True,) * 6, (False,) * 6))
        u = tuple(float(x) for x in r.displacements[1][:3])
        mag = math.sqrt(sum(x * x for x in u))
        expected = 1000.0 * span**3 / (3 * 200e9 * inertia)
        assert abs(mag / expected - 1) < 1e-9
        # Dirección: desplazamiento paralelo a la carga (sin componente fuera del eje).
        dot = sum(u[i] * axis[i] for i in range(3))
        assert dot < 0 and abs(dot + mag) < 1e-12 * mag


def test_truss_aleatoria_contra_ensamblaje_float():
    nodes = [(0.0, 0.0, 0.0), (2.0, 0.0, 0.0), (0.5, 1.0, 0.3),
             (1.5, 1.0, -0.2), (1.0, 0.5, 0.8)]
    bars = [(2, 0), (2, 1), (3, 0), (3, 1), (4, 0), (4, 1), (2, 4), (3, 4), (2, 3)]
    loads = [(0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (1000.0, -2000.0, 500.0),
             (-500.0, -3000.0, -800.0), (200.0, -1000.0, 300.0)]
    fixed = {0, 1, 4}
    nn, nd = len(nodes), 3 * len(nodes)
    stiff = [[0.0] * nd for _ in range(nd)]
    rhs = [0.0] * nd
    for (i, j) in bars:
        d = [nodes[j][a] - nodes[i][a] for a in range(3)]
        ln = math.sqrt(sum(x * x for x in d))
        d = [x / ln for x in d]
        k = 200e9 * 0.001 / ln
        for a in range(3):
            for b in range(3):
                v = k * d[a] * d[b]
                stiff[3 * i + a][3 * i + b] += v
                stiff[3 * i + a][3 * j + b] -= v
                stiff[3 * j + a][3 * i + b] -= v
                stiff[3 * j + a][3 * j + b] += v
    for i in range(nn):
        for a in range(3):
            rhs[3 * i + a] = loads[i][a]
    free = [d for d in range(nd) if d // 3 not in fixed]
    aug = [[stiff[i][j] for j in free] + [rhs[i]] for i in free]
    n = len(free)
    for c in range(n):
        piv = max(range(c, n), key=lambda r: abs(aug[r][c]))
        aug[c], aug[piv] = aug[piv], aug[c]
        for r in range(c + 1, n):
            f = aug[r][c] / aug[c][c]
            for cc in range(c, n + 1):
                aug[r][cc] -= f * aug[c][cc]
    sol = [0.0] * n
    for i in range(n - 1, -1, -1):
        sol[i] = (aug[i][n] - sum(aug[i][j] * sol[j] for j in range(i + 1, n))) / aug[i][i]
    u_ref = [0.0] * nd
    for d, v in zip(free, sol):
        u_ref[d] = v
    nodes_dec = tuple(tuple(D(str(v)) for v in p) for p in nodes)
    r = fem_truss3d_analysis(
        nodes=nodes_dec,
        elements=tuple((i, j, E_MOD, D("0.001")) for i, j in bars),
        nodal_forces_n=tuple(tuple(D(str(v)) for v in ld) for ld in loads),
        supports=tuple((i in fixed,) * 3 for i in range(nn)))
    for i in range(nn):
        for a in range(3):
            assert abs(float(r.displacements_m[i][a]) - u_ref[3 * i + a]) < 1e-12


def test_roundtrip_estado_elementos():
    st = P.estado_en_anomalia(mu="398600 km^3/s^2", a="10000 km", e="0.3",
                              true_anomaly="40 deg")
    r_c, v_c = float(st.r_m), float(st.v_m_s)
    th, phi = float(st.true_anomaly_rad), float(st.flight_path_angle_rad)
    er = (math.cos(th), math.sin(th), 0.0)
    et = (-math.sin(th), math.cos(th), 0.0)
    vr, vt = v_c * math.sin(phi), v_c * math.cos(phi)
    rv = [r_c * er[a] for a in range(3)]
    vv = [vr * er[a] + vt * et[a] for a in range(3)]
    el = P.elementos_orbitales(mu="398600 km^3/s^2",
                               r=[f"{x} m" for x in rv],
                               v=[f"{x} m/s" for x in vv])
    assert abs(float(el.a) / 1e7 - 1) < 1e-9
    assert abs(float(el.e) - 0.3) < 1e-9


def test_satcom_inversa_ber_y_moc_planar_me3():
    pb = ber_from_ebno_db(scheme="qpsk", ebno_db=D("8.4"))
    back = required_ebno_db_for_ber(scheme="qpsk", target_ber=pb)
    assert abs(float(back) - 8.4) < 1e-6
    pla = moc_minimum_length_nozzle(exit_mach=D(3), gamma=D("1.4"),
                                    throat_half_height_m=D(1),
                                    n_characteristics=16)
    aa_star = (1 / 3.0) * ((2 / 2.4) * (1 + 0.2 * 9)) ** (2.4 / 0.8)
    # Observado 0,9787 (déficit del 2,1 % en altura; la tesis UPC reporta
    # 4,88/5,83 = 0,837 en planar con su discretización): cota fijada a la evidencia.
    assert float(pla.height_ratio) / aa_star > 0.96


def test_q4_cst_patch_y_mindlin_voladizo():
    # Parches de tracción uniforme (cuadrado 2×2, σx = 1 MPa) y voladizo de Mindlin.
    from academic_core.domain.circuits.orbital.advanced_orbit import (
        fem_plate_mindlin,
        fem_quads_plane_stress,
        fem_triangles_plane_stress,
    )

    def nid(ix, iy):
        return iy * 3 + ix

    nodes = tuple((D(str(ix * 0.5)), D(str(iy * 0.5)))
                  for iy in range(3) for ix in range(3))
    quads = tuple((nid(ix, iy), nid(ix + 1, iy), nid(ix + 1, iy + 1), nid(ix, iy + 1))
                  for iy in range(2) for ix in range(2))
    forces = [(0, 0)] * 9
    for iy in range(3):
        trib = 0.25 if iy in (0, 2) else 0.5
        forces[nid(2, iy)] = (D(str(1e6 * trib)), 0)
    fixed = tuple((nid(0, iy), 0) for iy in range(3)) + ((nid(0, 0), 1),)
    rq = fem_quads_plane_stress(nodes=nodes, elements=quads, thickness_m=D(1),
                                youngs_modulus_pa=E_MOD, poisson_ratio=D("0.3"),
                                nodal_forces_n=tuple(forces), fixed_dofs=fixed)
    for s in rq.element_stresses_pa:
        assert abs(float(s[0]) / 1e6 - 1) < 1e-9
        assert abs(float(s[1])) < 1e-3 and abs(float(s[2])) < 1e-3
    tris = tuple(t for q in quads for t in ((q[0], q[1], q[2]), (q[0], q[2], q[3])))
    rt = fem_triangles_plane_stress(nodes=nodes, elements=tris, thickness_m=D(1),
                                    youngs_modulus_pa=E_MOD, poisson_ratio=D("0.3"),
                                    nodal_forces_n=tuple(forces), fixed_dofs=fixed)
    for s in rt.element_stresses_pa:
        assert abs(float(s[0]) / 1e6 - 1) < 1e-9
        assert abs(float(s[1])) < 1e-3
    # Mindlin: tira en voladizo 4 × 0,5 × 0,1 con carga en el borde libre.
    nx, ny = 16, 2
    mnodes = tuple((D(str(4.0 * ix / nx)), D(str(0.5 * iy / ny)))
                   for iy in range(ny + 1) for ix in range(nx + 1))

    def mnid(ix, iy):
        return iy * (nx + 1) + ix

    melems = tuple((mnid(ix, iy), mnid(ix + 1, iy), mnid(ix + 1, iy + 1), mnid(ix, iy + 1))
                   for iy in range(ny) for ix in range(nx))
    mloads = [(0, 0, 0)] * len(mnodes)
    mloads[mnid(nx, 1)] = (D(-10000), 0, 0)
    rm = fem_plate_mindlin(
        nodes=mnodes, elements=melems, thickness_m=D("0.1"),
        youngs_modulus_pa=E_MOD, poisson_ratio=D("0.3"),
        nodal_loads=tuple(mloads),
        fixed_nodes=tuple(mnid(0, iy) for iy in range(ny + 1)))
    w_tip = float(rm.displacements[mnid(nx, 1)][0])
    inertia = 0.5 * 0.1**3 / 12
    g_shear = 200e9 / (2 * 1.3)
    w_theory = 10000.0 * 64.0 / (3 * 200e9 * inertia) \
        + 10000.0 * 4.0 / ((5 / 6) * g_shear * 0.05)
    assert abs(abs(w_tip) / w_theory - 1) < 0.03