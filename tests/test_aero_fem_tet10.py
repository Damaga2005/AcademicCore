# SPDX-License-Identifier: MIT
"""Tetraedro cuadrático tet10 (capa ORACULO): oráculos independientes.

Patch test en un tet10 de referencia con cargas consistentes derivadas a mano
(∇L del tetraedro unidad escritos explícitamente y F = V·B(centroide)ᵀσ con
σ = diag(σ,0,0)) y voladizo mallado (Kuhn + puntos medios compartidos) contra
la solución de viga: el tet10 lineal daba 0,36 por locking; el cuadrático
observado da 0,956."""

from __future__ import annotations

from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.orbital.advanced_orbit import fem_tet10_3d

E_MOD = D("200e9")
NU = D("0.3")
_EDGES = [(0, 1), (1, 2), (2, 0), (0, 3), (1, 3), (2, 3)]
_KUHN = [(0, 1, 3, 7), (0, 1, 5, 7), (0, 2, 3, 7),
         (0, 2, 6, 7), (0, 4, 5, 7), (0, 4, 6, 7)]


def test_tet10_patch_traccion_uniforme():
    corners = [(0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)]
    pts = list(corners)
    for (i, j) in _EDGES:
        pts.append(tuple(0.5 * (corners[i][a] + corners[j][a]) for a in range(3)))
    nodes = tuple(tuple(D(str(v)) for v in p) for p in pts)
    # ∇L a mano para el tetraedro unidad de esquina; en el centroide los
    # vértices tienen gradiente nulo y las aristas ∇Li+∇Lj.
    grad_lam = [(-1.0, -1.0, -1.0), (1.0, 0.0, 0.0),
                (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)]
    sigma = 1e6
    volume = 1.0 / 6.0
    forces = []
    for k in range(10):
        if k < 4:
            gx = 0.0
        else:
            i, j = _EDGES[k - 4]
            gx = grad_lam[i][0] + grad_lam[j][0]
        forces.append((D(str(volume * sigma * gx)), 0, 0))
    fixed = []
    for nd, p in enumerate(pts):
        if p[0] == 0:
            fixed.append((nd, 0))
        if p[1] == 0:
            fixed.append((nd, 1))
        if p[2] == 0:
            fixed.append((nd, 2))
    r = fem_tet10_3d(nodes=nodes, elements=(tuple(range(10)),),
                     youngs_modulus_pa=E_MOD, poisson_ratio=NU,
                     nodal_forces_n=tuple(forces), fixed_dofs=tuple(fixed))
    s = r.element_stresses_pa[0]
    assert abs(float(s[0]) / sigma - 1) < 1e-6
    assert all(abs(float(s[i])) < 1.0 for i in range(1, 6))


def _beam_mesh():
    corner_index = {}
    nodes = []
    for ix in range(5):
        for iy in range(2):
            for iz in range(2):
                corner_index[(ix, iy, iz)] = len(nodes)
                nodes.append((D(ix), D(iy) * D("0.5"), D(iz) * D("0.5")))
    mid_index = {}

    def mid_node(c1, c2):
        key = (min(c1, c2), max(c1, c2))
        if key not in mid_index:
            p1, p2 = nodes[key[0]], nodes[key[1]]
            mid_index[key] = len(nodes)
            nodes.append(tuple((float(p1[a]) + float(p2[a])) / 2 for a in range(3)))
        return mid_index[key]

    elements = []
    for ix in range(4):
        local = {}
        for bx in (0, 1):
            for by in (0, 1):
                for bz in (0, 1):
                    local[(bx, by, bz)] = corner_index[(ix + bx, by, bz)]

        def cid(bits, local=local):
            return local[(bits & 1, (bits >> 1) & 1, (bits >> 2) & 1)]

        for tet in _KUHN:
            corners = [cid(b) for b in tet]
            elem = list(corners)
            elem.extend(mid_node(corners[i], corners[j]) for (i, j) in _EDGES)
            elements.append(tuple(elem))
    nodes_dec = tuple(
        tuple(v if isinstance(v, D) else D(str(v)) for v in p) for p in nodes)
    return nodes_dec, elements


def test_tet10_voladizo_sin_locking_apreciable():
    nodes, elements = _beam_mesh()
    forces = [(0, 0, 0)] * len(nodes)
    tip = [i for i, p in enumerate(nodes) if float(p[0]) == 4.0]
    for nd in tip:
        forces[nd] = (0, 0, D(-10000) / len(tip))
    fixed_nodes = tuple(i for i, p in enumerate(nodes) if float(p[0]) == 0.0)
    r = fem_tet10_3d(nodes=nodes, elements=tuple(elements),
                     youngs_modulus_pa=E_MOD, poisson_ratio=NU,
                     nodal_forces_n=tuple(forces), fixed_nodes=fixed_nodes)
    avg_uz = sum(float(r.displacements_m[nd][2]) for nd in tip) / len(tip)
    inertia = 0.5 * 0.5**3 / 12
    w_beam = 10000.0 * 64.0 / (3 * 200e9 * inertia)
    ratio = abs(avg_uz) / w_beam
    # Observado 0,956 (tet4 lineal: 0,357 en malla análoga): el cuadrático
    # captura la flexión; se fija la cota con margen respecto a lo observado.
    assert avg_uz < 0
    assert 0.88 < ratio < 1.02


def test_tet10_dominio():
    corners = [(0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (1.0, 1.0, 0.0)]
    pts = list(corners)
    for (i, j) in _EDGES:
        pts.append(tuple(0.5 * (corners[i][a] + corners[j][a]) for a in range(3)))
    nodes = tuple(tuple(D(str(v)) for v in p) for p in pts)
    with pytest.raises(ControlError):  # vértices coplanarios: volumen 0
        fem_tet10_3d(nodes=nodes, elements=(tuple(range(10)),),
                     youngs_modulus_pa=E_MOD, poisson_ratio=NU,
                     nodal_forces_n=tuple([(0, 0, 0)] * 10), fixed_nodes=(0,))
    with pytest.raises(ControlError):  # elemento de 4 nodos, no 10
        fem_tet10_3d(nodes=nodes, elements=((0, 1, 2, 3),),
                     youngs_modulus_pa=E_MOD, poisson_ratio=NU,
                     nodal_forces_n=tuple([(0, 0, 0)] * 10), fixed_nodes=(0,))