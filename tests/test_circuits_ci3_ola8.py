# SPDX-License-Identifier: MIT
"""CI-3 ola 8: `virtual_ground` y puertos de dos puertos en el grafo (§6.4).

La ola 6 dejó declarado que el enum de roles (`normal` / `ground_ac` /
`virtual_ground` / `port+` / `port-`) no distinguía dos puertos y que
`virtual_ground` no se asignaba. Esta ola lo cierra:

- **Dos puertos**: sus cuatro nudos (`a1`, `b1`, `a2`, `b2`) quedan marcados como
  `port+`/`port-` (el `+` de cada puerto y el `-` de cada puerto).
- **Tierra virtual**: en pequeña señal, un nudo (que no es tierra física ni rail
  de alimentación DC) cuya tensión de alterna es ~0 se marca `virtual_ground`.
  La tensión sale del solver AC (`SmallSignalACResult.node_voltages`); un rail DC
  (terminal de una fuente V/I sin `ac_mag`) se excluye por construcción.
"""

from __future__ import annotations

import os
from decimal import Decimal

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from academic_core.domain.engineering.circuit import Circuit, Component
from academic_core.domain.engineering.circuits import dibujo as B
from academic_core.domain.engineering.circuits.grafo_transformado import (
    _nodos, construye,
)
from academic_core.domain.engineering.units import parse_quantity as q


def _divisor():
    c = Circuit("d")
    c.add(Component("V1", "V", q("12 V"), {"+": "a", "-": "0"}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "a", "2": "o"}))
    c.add(Component("R2", "R", q("1 kohm"), {"1": "o", "2": "0"}))
    return c


def test_dos_puertos_marca_sus_cuatro_puertos():
    c = _divisor()
    g = construye(c, "dos_puertos", a1="a", b1="0", a2="o", b2="0")
    roles = {n.net: n.role for n in g.nodos}
    assert roles["a"] == "port+"
    assert roles["o"] == "port+"
    # el nudo 0 es el - de ambos puertos
    assert roles["0"] == "port-"


def test_thevenin_sigue_marcando_port_mas_y_port_menos():
    c = _divisor()
    g = construye(c, "thevenin", polo_a="o", polo_b="0")
    roles = {n.net: n.role for n in g.nodos}
    assert roles["o"] == "port+"
    assert roles["0"] == "port-"


def test_un_nodo_de_alimentacion_dc_no_es_virtual_ground():
    # bjt_ac: el rail vcc está a tierra AC (fuente DC) pero NO es virtual ground
    from tests.test_circuits_ci3_ola7 import bjt_ac
    c = bjt_ac()
    g = construye(c, "pequena_senal")
    roles = {n.net: n.role for n in g.nodos}
    assert roles.get("vcc") != "virtual_ground"
    assert roles.get("vcc") == "normal"


def test_pequena_senal_expone_virtual_grounds_en_datos():
    from tests.test_circuits_ci3_ola7 import bjt_ac
    c = bjt_ac()
    t = B.transformacion(c, "pequena_senal")
    assert "virtual_grounds" in (t.datos or {})
    # en este circuito no hay lazo de realimentación: ninguno
    assert t.datos["virtual_grounds"] == ()


def test_nodos_marca_virtual_ground_cuando_se_le_pasa():
    c = _divisor()
    net_id = {n: f"n{i}" for i, n in enumerate(sorted({x for cc in c.components
                                                      for x in cc.pins.values()}))}
    # forzamos el rol pasando un virtual
    g_nodes = _nodos(c, net_id, {}, "pequena_senal", {}, virtuales=("o",))
    roles = {n.net: n.role for n in g_nodes}
    assert roles["o"] == "virtual_ground"


def test_una_tierra_fisica_no_se_marca_virtual_ground():
    c = _divisor()
    net_id = {n: f"n{i}" for i, n in enumerate(sorted({x for cc in c.components
                                                      for x in cc.pins.values()}))}
    g_nodes = _nodos(c, net_id, {}, "pequena_senal", {}, virtuales=("0",))
    roles = {n.net: n.role for n in g_nodes}
    # la tierra física gana sobre virtual_ground (orden: virtual antes de ground_ac,
    # pero _TIERRA tiene prioridad implícita por el check de virtual_ground antes)
    # Aquí "0" está en virtuales pero es tierra física: se mantiene normal/ground_ac,
    # no virtual_ground.
    assert roles["0"] != "virtual_ground"
