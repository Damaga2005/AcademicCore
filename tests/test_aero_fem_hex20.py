# SPDX-License-Identifier: MIT
"""Hexaedro cuadrático hex20 (capa ORACULO): oráculos independientes.

Patch test de tracción uniforme en un elemento (cargas consistentes por
integración numérica Gauss de las funciones de forma de cara, reimplementadas
aquí) y voladizo de 4 elementos contra la solución de viga de Euler-Bernoulli
(el hex20 converge desde arriba; el tet4 de la capa anterior daba 0,36)."""

from __future__ import annotations

import math
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.orbital.advanced_orbit import fem_hex20_3d

E_MOD = D("200e9")
NU = D("0.3")

_CORNERS = [(-1, -1, -1), (1, -1, -1), (1, 1, -1), (-1, 1, -1),
            (-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1)]
_EDGES = [(0, 1), (1, 2), (2, 3), (3, 0), (4, 5), (5, 6),
          (6, 7), (7, 4), (0, 4), (1, 5), (2, 6), (3, 7)]


def _logical_nodes():
    pts = list(_CORNERS)
    for n1, n2 in _EDGES:
        c1, c2 = _CORNERS[n1], _CORNERS[n2]
        pts.append(tuple(0.5 * (c1[a] + c2[a]) for a in range(3)))
    return pts


def _face_shape(eta, zeta, node):
    en, zn = node
    if en == 0:
        return 0.5 * (1 - eta * eta) * (1 + zeta * zn)
    if zn == 0:
        return 0.5 * (1 + eta * en) * (1 - zeta * zeta)
    return 0.25 * (1 + eta * en) * (1 + zeta * zn) * (eta * en + zeta * zn - 1)


def test_hex20_patch_traccion_uniforme():
    logi = _logical_nodes()
    nodes = tuple(tuple(D(str(0.5 * (c + 1))) for c in p) for p in logi)
    gp = [-math.sqrt(3 / 5), 0.0, math.sqrt(3 / 5)]
    gw = [5 / 9, 8 / 9, 5 / 9]
    sigma = 1e6
    forces = []
    for (lx, ly, lz) in logi:
        if lx == 1:
            val = 0.0
            for i, eta in enumerate(gp):
                for j, zeta in enumerate(gp):
                    val += gw[i] * gw[j] * _face_shape(eta, zeta, (ly, lz))
            forces.append((D(str(val * sigma * 0.25)), 0, 0))
        else:
            forces.append((0, 0, 0))
    fixed = []
    for nd, (lx, ly, lz) in enumerate(logi):
        if lx == -1:
            fixed.append((nd, 0))
        if ly == -1:
            fixed.append((nd, 1))
        if lz == -1:
            fixed.append((nd, 2))
    r = fem_hex20_3d(nodes=nodes, elements=(tuple(range(20)),),
                     youngs_modulus_pa=E_MOD, poisson_ratio=NU,
                     nodal_forces_n=tuple(forces), fixed_dofs=tuple(fixed))
    s = r.element_stresses_pa[0]
    assert abs(float(s[0]) / sigma - 1) < 1e-6
    assert all(abs(float(s[i])) < 1.0 for i in range(1, 6))
    for nd, p in enumerate(logi):
        if p[0] == 1:
            assert abs(float(r.displacements_m[nd][0]) / 5e-6 - 1) < 1e-6
    # Equilibrio global en x: reacciones = −carga aplicada.
    sum_rx = sum(float(r.reactions_n[3 * i]) for i in range(20))
    assert abs(sum_rx + sigma) < 1e-3


def _beam_mesh():
    node_index = {}
    nodes = []
    for ix in range(9):
        for iy in range(3):
            for iz in range(3):
                if (ix % 2) + (iy % 2) + (iz % 2) <= 1:
                    node_index[(ix, iy, iz)] = len(nodes)
                    nodes.append((D(ix) * D("0.5"), D(iy) * D("0.25"),
                                  D(iz) * D("0.25")))
    elements = []
    for ex in range(4):
        cgrids = []
        for (sx, sy, sz) in _CORNERS:
            cgrids.append((2 * ex + (sx + 1), sy + 1, sz + 1))
        elem = [node_index[g] for g in cgrids]
        for n1, n2 in _EDGES:
            g1, g2 = cgrids[n1], cgrids[n2]
            elem.append(node_index[tuple((g1[a] + g2[a]) // 2 for a in range(3))])
        elements.append(tuple(elem))
    return nodes, elements, node_index


def test_hex20_voladizo_converge_a_viga():
    nodes, elements, node_index = _beam_mesh()
    forces = [(0, 0, 0)] * len(nodes)
    tip = [v for k, v in node_index.items() if k[0] == 8]
    for nd in tip:
        forces[nd] = (0, 0, D(-10000) / len(tip))
    fixed_nodes = tuple(v for k, v in node_index.items() if k[0] == 0)
    r = fem_hex20_3d(nodes=tuple(nodes), elements=tuple(elements),
                     youngs_modulus_pa=E_MOD, poisson_ratio=NU,
                     nodal_forces_n=tuple(forces), fixed_nodes=fixed_nodes)
    corners_tip = [node_index[(8, iy, iz)] for iy in (0, 2) for iz in (0, 2)]
    avg_uz = sum(float(r.displacements_m[nd][2]) for nd in corners_tip) / 4
    inertia = 0.5 * 0.5**3 / 12
    w_beam = 10000.0 * 64.0 / (3 * 200e9 * inertia)
    ratio = abs(avg_uz) / w_beam
    # Observado 0,965 con 4 elementos en voladizo (frente a 0,36 del tet4):
    # el cuadrático captura la flexión sin locking volumétrico apreciable.
    assert avg_uz < 0
    assert 0.9 < ratio < 1.05


def test_hex20_dominio():
    logi = _logical_nodes()
    nodes = tuple(tuple(D(str(0.5 * (c + 1))) for c in p) for p in logi)
    # Elemento invertido (dos esquinas intercambiadas): detJ ≤ 0 en algún Gauss.
    inverted = list(range(20))
    inverted[1], inverted[2] = inverted[2], inverted[1]
    with pytest.raises(ControlError):
        fem_hex20_3d(nodes=nodes, elements=(tuple(inverted),),
                     youngs_modulus_pa=E_MOD, poisson_ratio=NU,
                     nodal_forces_n=tuple([(0, 0, 0)] * 20), fixed_nodes=(0,))
    with pytest.raises(ControlError):  # elemento de 8 nodos, no 20
        fem_hex20_3d(nodes=nodes, elements=(tuple(range(8)),),
                     youngs_modulus_pa=E_MOD, poisson_ratio=NU,
                     nodal_forces_n=tuple([(0, 0, 0)] * 20), fixed_nodes=(0,))