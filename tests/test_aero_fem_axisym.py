# SPDX-License-Identifier: MIT
"""FEM axisimétrico (r,z): oráculo de Lamé para cilindro grueso a presión.

Cilindro Ri=1, Ro=2 m, presión interior 100 MPa: σθ(r) y σr(r) analíticos de
Lamé en los centroides. Lección fijada en el test: en axisimétrico el único
modo rígido es el desplazamiento en z; fijar además u_r en un nodo destruye
el campo (restricción artificial), por eso solo se fija u_z en un nodo."""

from __future__ import annotations

import math
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.orbital.advanced_orbit import fem_axisymmetric_rz


def _lame_mesh(nr=16, nz=2, ri=1.0, ro=2.0, height=2.0):
    def nid(ir, iz):
        return iz * (nr + 1) + ir

    nodes = []
    for iz in range(nz + 1):
        for ir in range(nr + 1):
            nodes.append((D(str(ri + (ro - ri) * ir / nr)),
                          D(str(height * iz / nz))))
    elements = []
    for iz in range(nz):
        for ir in range(nr):
            elements.append((nid(ir, iz), nid(ir + 1, iz),
                             nid(ir + 1, iz + 1), nid(ir, iz + 1)))
    return nodes, elements, nid


def test_axisym_lame_cilindro_grueso():
    nr, nz, ri, ro, height, pressure = 16, 2, 1.0, 2.0, 2.0, 100e6
    nodes, elements, nid = _lame_mesh(nr, nz, ri, ro, height)
    forces = [(0, 0)] * len(nodes)
    elem_h = height / nz
    for iz in range(nz + 1):
        tributary = elem_h / 2 if iz in (0, nz) else elem_h
        forces[nid(0, iz)] = (D(str(pressure * 2 * math.pi * ri * tributary)), 0)
    r = fem_axisymmetric_rz(
        nodes=tuple(nodes), elements=tuple(elements),
        youngs_modulus_pa=D("200e9"), poisson_ratio=D("0.3"),
        nodal_forces_n=tuple(forces), fixed_dofs=((nid(0, 0), 1),))

    def lame(rad):
        c = pressure * ri**2 / (ro**2 - ri**2)
        return c * (1 - ro**2 / rad**2), c * (1 + ro**2 / rad**2)

    for ir in (0, 8, nr - 1):
        rc = ri + (ro - ri) * (ir + 0.5) / nr
        sr_true, st_true = lame(rc)
        s = r.element_stresses_pa[ir]  # fila iz=0
        assert abs(float(s[0]) / sr_true - 1) < 2e-3
        assert abs(float(s[2]) / st_true - 1) < 2e-3
        assert abs(float(s[1])) < 1e6  # σz ~ 0 en cilindro abierto


def test_axisym_dominio():
    nodes, elements, _nid = _lame_mesh(nr=2, nz=1)
    with pytest.raises(ControlError):  # nodo en el eje (r=0): fuera del modelo
        fem_axisymmetric_rz(
            nodes=((D(0), D(0)), (D(1), D(0)), (D(1), D(1)), (D(0), D(1))),
            elements=((0, 1, 2, 3),), youngs_modulus_pa=D("200e9"),
            poisson_ratio=D("0.3"), nodal_forces_n=((0, 0),) * 4,
            fixed_nodes=(0,))
    inverted = (elements[0][0], elements[0][2], elements[0][1], elements[0][3])
    with pytest.raises(ControlError):  # elemento invertido (detJ ≤ 0)
        fem_axisymmetric_rz(
            nodes=tuple(nodes), elements=(inverted,),
            youngs_modulus_pa=D("200e9"), poisson_ratio=D("0.3"),
            nodal_forces_n=tuple([(0, 0)] * len(nodes)), fixed_nodes=(0,))