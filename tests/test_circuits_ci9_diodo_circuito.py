# SPDX-License-Identifier: MIT
"""CI-9 (ola 3): el diodo en circuito, con su caracteristica y su punto de operacion.

La caracteristica I-V con la **recta de carga** y el **punto de operacion** ✓
(que es el ejercicio clasico del CCE ✓) ya existia ✓; lo que se anade es la
comprobacion de que el punto de operacion que da el motor **coincide con el
que sale a mano** ✓: con la red exterior ``V2 = 5 V`` en serie con ``R2 = 1 kΩ``
y un diodo de ``Vγ = 0,7 V``, el diodo conduce con 0,7 V ✓ y la corriente es
``(5 − 0,7)/1k = 4,3 mA`` ✓.
"""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from decimal import Decimal

import pytest

from academic_core.domain.engineering.circuit import Circuit, Component
from academic_core.domain.engineering.units import parse_quantity as q


def _circuito():
    """I1 (la corriente que se barre) en paralelo con V2 + R2 y el diodo ✓."""
    c = Circuit("d")
    c.add(Component("I1", "I", q("1 mA"), {"+": "a", "-": "0"}))
    c.add(Component("V2", "V", q("5 V"), {"+": "in", "-": "0"}))
    c.add(Component("R2", "R", q("1 kohm"), {"1": "in", "2": "a"}))
    c.add(Component("D1", "D", None, {"A": "a", "K": "0"},
                    {"Is": q("1e-14 A"), "n": q("1.0"), "Vt": q("0.025852 V")}))
    return c


def test_el_punto_de_operacion_coincide_con_el_calculado_a_mano(tmp_path):
    os.environ["ACORE_DATA_DIR"] = str(tmp_path / "db")
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    app.engineering.create_project("P")
    app.engineering.save_circuit("P", _circuito())
    vista = app.engineering.caracteristica_i_v(
        "P", "d", "I1", "a",
        tuple(Decimal(i) / Decimal(1000) for i in range(0, 12)),
        puerto=("a", "0"))
    assert vista.estado == "SOLVED"
    solucion = vista.solucion
    assert solucion.interseccion is not None
    i_op, v_op = solucion.interseccion
    # El diodo conduce con Vgamma = 0,7 V ✓.
    assert abs(v_op - Decimal("0.7")) < Decimal("1e-9")
    # Y la corriente es (5 - 0,7)/1k = 4,3 mA ✓.
    assert abs(i_op - Decimal("0.0043")) < Decimal("1e-9")


def test_la_recta_de_carga_va_de_vth_a_cero(tmp_path):
    os.environ["ACORE_DATA_DIR"] = str(tmp_path / "db")
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    app.engineering.create_project("P")
    app.engineering.save_circuit("P", _circuito())
    vista = app.engineering.caracteristica_i_v(
        "P", "d", "I1", "a",
        tuple(Decimal(i) / Decimal(1000) for i in range(0, 12)),
        puerto=("a", "0"))
    (i0, v0), (i1, v1) = vista.solucion.recta
    # En i = 0 la recta esta en Vth = 5 V ✓ (la fuente de tension) ✓.
    assert abs(v0 - Decimal(5)) < Decimal("1e-9")
    # Y al final de la recta, en el limite del barrido ✓.
    assert v1 < v0


def test_el_punto_de_trabajo_muestra_el_diodo(tmp_path):
    os.environ["ACORE_DATA_DIR"] = str(tmp_path / "db")
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    app.engineering.create_project("P")
    app.engineering.save_circuit("P", _circuito())
    vista = app.engineering.punto_de_trabajo("P", "d")
    assert vista.estado == "SOLVED"
    ref, tipo, zona, v_d, _v2, i_d, g_d, r_d = vista.dispositivos[0]
    assert ref == "D1"
    assert tipo == "diodo"
    # La tension del diodo: del orden de 0,7 V ✓.
    assert Decimal("0.6") < v_d < Decimal("0.75")
    # La resistencia dinamica: n*Vt/I ✓.
    v_t = Decimal("0.025852")
    esperado = v_t / i_d
    assert abs(r_d - esperado) / esperado < Decimal("0.01")


def test_la_vista_i_v_marca_el_punto_de_operacion(qtbot):
    from academic_core.ui.iv import IvPlot
    from academic_core.domain.engineering.circuits.tramos import (
        SolucionCaracteristica,
    )
    solucion = SolucionCaracteristica(
        ref_entrada="I1", ref_salida="a",
        puntos=(), recta=((Decimal(0), Decimal(5)), (Decimal("0.005"), Decimal(0))),
        interseccion=(Decimal("0.0043"), Decimal("0.7")))
    vista = IvPlot()
    qtbot.addWidget(vista)
    vista.fijar(solucion)
    marcadores = vista.grafica.marcadores
    assert len(marcadores) == 1
    assert marcadores[0].etiqueta == "operación"
    assert marcadores[0].x == Decimal("0.0043")
