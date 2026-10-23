# SPDX-License-Identifier: MIT
"""CI-3 ola 9: T6-2 — solver independiente del ``TransformedGraph``.

El grafo transformado (ola 6) es un segundo camino: resolverlo por MNA sin
pasar por ``Circuit`` ni por el solver original debe dar las mismas tensiones
de nodo (dentro de la tolerancia declarada). Esta ola implementa el solver DC
lineal (R, V, I) sobre el grafo y lo contrasta con ``solve_linear_dc``.

Lo no cubierto se declara (no se aproxima): no lineales, AC, transitorio,
Laplace, fuentes dependientes, op-amp, transformador, reactivos en DC.
"""

from __future__ import annotations

import os
from decimal import Decimal

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from academic_core.domain.engineering.circuit import Circuit, Component
from academic_core.domain.engineering.mna.solver import solve_linear_dc
from academic_core.domain.engineering.circuits import dibujo as B
from academic_core.domain.engineering.circuits.grafo_transformado import construye
from academic_core.domain.engineering.circuits.grafo_solver import resuelve_dc
from academic_core.domain.engineering.units import parse_quantity as q


def _voltajes_origen(c):
    r = solve_linear_dc(c)
    return {nv.node: nv.voltage.to_base() for nv in r.node_voltages}


def test_el_solver_del_grafo_cuadra_con_el_original_simple():
    c = Circuit("d")
    c.add(Component("V1", "V", q("12 V"), {"+": "a", "-": "0"}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "a", "2": "o"}))
    c.add(Component("R2", "R", q("1 kohm"), {"1": "o", "2": "0"}))
    orig = _voltajes_origen(c)
    g = construye(c, "continua")
    rg = resuelve_dc(g)
    assert rg.ok, rg.motivo
    for net, v in orig.items():
        gv = rg.voltajes[net]
        assert abs(Decimal(gv.numerator) / Decimal(gv.denominator) - v) < Decimal("1e-9")


def test_el_solver_del_grafo_cuadra_con_fuente_de_corriente():
    c = Circuit("d")
    c.add(Component("V1", "V", q("5 V"), {"+": "a", "-": "0"}))
    c.add(Component("I1", "I", q("2 mA"), {"+": "o", "-": "0"}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "a", "2": "o"}))
    c.add(Component("R2", "R", q("2 kohm"), {"1": "o", "2": "0"}))
    orig = _voltajes_origen(c)
    g = construye(c, "continua")
    rg = resuelve_dc(g)
    assert rg.ok, rg.motivo
    for net, v in orig.items():
        gv = rg.voltajes[net]
        assert abs(Decimal(gv.numerator) / Decimal(gv.denominator) - v) < Decimal("1e-9")


def test_un_grafo_sin_tierra_se_declara():
    c = Circuit("d")
    c.add(Component("R1", "R", q("1 kohm"), {"1": "a", "2": "b"}))
    g = construye(c, "continua")
    rg = resuelve_dc(g)
    assert not rg.ok


def test_un_elemento_no_soportado_se_declara():
    # un condensador en continua se sustituye (abierto) y desaparece del grafo;
    # pero forzamos un grafo con un C añadiendo... aquí usamos un elemento
    # desconocido inyectando en el grafo no es posible; en su lugar comprobamos
    # que un grafo con un elemento 'X' se declara.
    from academic_core.domain.engineering.circuits.grafo_transformado import (
        ElementoGrafo, Fantasma, NodoGrafo, Origen, GrafoTransformado,
        ContextoTransformado, PasoGrafo, Equivalencia,
    )
    g = GrafoTransformado(
        modo="continua", familia="M1",
        contexto=ContextoTransformado(familia="M1"),
        nodos=(NodoGrafo("n0", "0", (), "normal"),
               NodoGrafo("n1", "a", (), "normal")),
        elementos=(ElementoGrafo(
            id="X1", kind="X", params={"value": "1 V"}, pins={"1": "n1", "2": "n0"},
            origin=Origen(source_refs=("X1",), rule_id="", step_id=0),
            style="unchanged"),),
        eliminados=(), equivalencias=(), pasos=(),
    )
    rg = resuelve_dc(g)
    assert not rg.ok
    assert "no soportado" in rg.motivo
