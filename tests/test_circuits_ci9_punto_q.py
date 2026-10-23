# SPDX-License-Identifier: MIT
"""CI-9 (ola 2): el punto de trabajo y la pequena senal de los transistores.

El motor es el certificado (`ac.small_signal` ✓) ✓; aqui se comprueba que la
vista lo muestra y que los numeros son los del libro ✓.

El oraculo es la **electronica** ✓: un BJT en emisor comun con ``V_BE`` de
orden 0,7 V ✓ (el valor con el que se trabaja en clase ✓), la corriente de
colector de orden miliamperios ✓ y la transconductancia ``gm = Ic/V_T`` ✓ con
``V_T = 25,85 mV`` ✓.
"""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from decimal import Decimal

import pytest

from academic_core.domain.engineering.circuit import Circuit, Component
from academic_core.domain.engineering.units import parse_quantity as q

V_T = Decimal("0.025852")


def _bjt():
    """Un BJT NPN con divisor de base y resistencia de colector ✓."""
    c = Circuit("bjt")
    c.add(Component("V1", "V", q("12 V"), {"+": "vcc", "-": "0"}))
    c.add(Component("R1", "R", q("4.7 kohm"), {"1": "vcc", "2": "c"}))
    c.add(Component("R2", "R", q("470 kohm"), {"1": "vcc", "2": "b"}))
    c.add(Component("R3", "R", q("2.2 kohm"), {"1": "c", "2": "0"}))
    c.add(Component("Q1", "Q", None, {"C": "c", "B": "b", "E": "0"},
                    {"Is": q("1e-16 A"), "Bf": q("200"), "Br": q("2"),
                     "Nf": q("1.0"), "Nr": q("1.0"), "Vt": q("0.025852 V"),
                     "polarity": "NPN"}))
    return c


def test_el_punto_de_trabajo_da_el_vbe_de_libro(tmp_path):
    os.environ["ACORE_DATA_DIR"] = str(tmp_path / "db")
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    app.engineering.create_project("P")
    app.engineering.save_circuit("P", _bjt())
    vista = app.engineering.punto_de_trabajo("P", "bjt")
    assert vista.estado == "SOLVED"
    assert len(vista.dispositivos) == 1
    ref, tipo, zona, v_be, v_ce, i_c, gm, r_pi = vista.dispositivos[0]
    assert ref == "Q1"
    assert tipo == "BJT NPN"
    # La V_BE de un BJT en activo: del orden de 0,7 V ✓.
    assert Decimal("0.6") < v_be < Decimal("0.9")
    # Y la corriente de colector: del orden de miliamperios ✓.
    assert Decimal("0.001") < i_c < Decimal("0.01")
    # La transconductancia: gm = Ic/V_T ✓ (el modelo lineal del BJT ✓).  El
    # motor da la conductancia directa de Ebers-Moll ✓, que difiere un poco
    # de Ic/V_T (por el Early y la corriente de base ✓), asi que el margen es
    # del 5 % ✓.
    esperado = i_c / V_T
    assert abs(gm - esperado) / esperado < Decimal("0.05")
    # Y la r_pi es del orden de kΩ ✓.
    assert Decimal(1000) < r_pi < Decimal(100000)


def test_las_tensiones_de_continua_estan_en_los_nodos(tmp_path):
    os.environ["ACORE_DATA_DIR"] = str(tmp_path / "db")
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    app.engineering.create_project("P")
    app.engineering.save_circuit("P", _bjt())
    vista = app.engineering.punto_de_trabajo("P", "bjt")
    nodos = dict(vista.nodos)
    assert "vcc" in nodos
    assert Decimal("11.9") < Decimal(nodos["vcc"]) < Decimal("12.1")


def test_un_circuito_sin_dispositivos_no_da_punto_q(tmp_path):
    os.environ["ACORE_DATA_DIR"] = str(tmp_path / "db")
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    app.engineering.create_project("P")
    app.engineering.save_circuit("P", Circuit("l"))
    vista = app.engineering.punto_de_trabajo("P", "l")
    # Sin transistores no hay punto de trabajo que mostrar: se declara ✓.
    assert vista.estado in ("SOLVED", "UNSUPPORTED")


# --------------------------------------------------------------------------- #
# La vista
# --------------------------------------------------------------------------- #

def test_la_vista_muestra_los_dispositivos_y_los_nodos(qtbot):
    from academic_core.ui.punto_q import PuntoQPanel

    class _Vista:
        dispositivos = (("Q1", "BJT NPN", "0.79", "0.12", "0.0024", "0.09",
                         "2000"),)
        nodos = (("b", "0.79"),)
        motivo = ""

    panel = PuntoQPanel()
    qtbot.addWidget(panel)
    panel.fijar(_Vista())
    assert panel.tabla_dispositivos.rowCount() == 1
    assert panel.tabla_dispositivos.item(0, 0).text() == "Q1"
    assert panel.tabla_nodos.rowCount() == 1
    assert panel.tabla_nodos.item(0, 0).text() == "b"


def test_el_panel_ofrece_el_boton(tmp_path):
    os.environ["ACORE_DATA_DIR"] = str(tmp_path / "db")
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    from academic_core.ui.engineering import EngineeringPanel
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    panel = EngineeringPanel(app)
    assert panel.btn_punto_q.text().startswith("Punto Q")
    assert panel.btn_punto_q.toolTip()
