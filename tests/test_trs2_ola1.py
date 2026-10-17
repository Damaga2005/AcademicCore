# SPDX-License-Identifier: MIT
"""TR-S-2 ola 1: estructura de datos + derivación del grafo de flujo de señal."""

from __future__ import annotations

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from academic_core.domain.engineering.circuit import Circuit, Component
from academic_core.domain.engineering.circuits import diagrama_bloques as db
from academic_core.domain.engineering.units import parse_quantity as q


def _rc():
    c = Circuit("d")
    c.add(Component("V1", "V", q("1 V"), {"+": "i", "-": "0"},
                    parameters={"ac_mag": q("1 V")})),
    c.add(Component("R1", "R", q("1 kohm"), {"1": "i", "2": "o"})),
    c.add(Component("C1", "C", q("1 uF"), {"1": "o", "2": "0"}))
    return c


def test_el_diagrama_se_deriva_y_se_serializa():
    d = db.construye_bloques(_rc(), {})
    dd = d.to_dict()
    d2 = db.DiagramaBloques.from_dict(dd)
    assert d2 == d
    assert d2.version == db.VERSION


def test_los_nodos_son_las_redes_del_circuito():
    d = db.construye_bloques(_rc(), {})
    ids = {n.id for n in d.nodos}
    assert {"0", "i", "o"} <= ids


def test_las_ramas_siguen_el_coates():
    d = db.construye_bloques(_rc(), {})
    # cada elemento R/C produce dos ramas (ida y vuelta)
    assert len(d.ramas) >= 4


def test_un_circuito_no_soportado_se_declara():
    c = Circuit("d")
    c.add(Component("D1", "D", None, {"A": "a", "K": "0"}))
    with pytest.raises(ValueError):
        db.construye_bloques(c, {})
