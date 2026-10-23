# SPDX-License-Identifier: MIT
"""CI-9 (ola 1): el panel de hipotesis (el item del 4.6 del spec).

El spec pide que la UI liste cada elemento condicional con su estado supuesto ✓,
lo que lo confirma o refuta ✓ y el **contraejemplo numerico** ✓, y que haya un
boton «probar el otro estado» ✓.

Los oráculos son los del propio motor de estados a tramos ✓: el estado
confirmado ✓ y el contraejemplo del estado contrario ✓.
"""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from fractions import Fraction

import pytest

from academic_core.domain.engineering.circuit import Circuit, Component
from academic_core.domain.engineering.circuits.tramos import (
    ModeloDiodo,
    panel_hipotesis,
    prueba_estado,
)
from academic_core.domain.engineering.units import parse_quantity as q


def _circuito():
    """V1 - R1 - D1 - R2: el diodo conduce ✓."""
    c = Circuit("d")
    c.add(Component("V1", "V", q("5 V"), {"+": "in", "-": "0"}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "in", "2": "mid"}))
    c.add(Component("D1", "D", None, {"A": "mid", "K": "0"},
                    {"Is": q("1e-14 A"), "n": q("1.0"),
                     "Vt": q("0.025852 V")}))
    c.add(Component("R2", "R", q("1 kohm"), {"1": "mid", "2": "0"}))
    return c


def _modelos():
    return {"D1": ModeloDiodo(ref="D1", kind="VGAMMA", vgamma=Fraction(7, 10))}


def test_el_panel_dice_el_estado_confirmado():
    lineas, consistente = panel_hipotesis(_circuito(), _modelos())
    assert len(lineas) == 1
    linea = lineas[0]
    assert linea.ref == "D1"
    assert linea.estado == "ON"
    assert linea.veredicto == "confirmada"
    assert consistente == {"D1": "ON"}


def test_el_panel_da_el_contraejemplo_del_otro_estado():
    # Si se supone OFF, el motor lo refuta con el numero que lo contradice ✓.
    lineas, _consistente = panel_hipotesis(_circuito(), _modelos())
    alternativa = lineas[0].alternativa
    assert alternativa
    # El contraejemplo lleva el valor que lo refuta ✓ (la tension) ✓.
    assert "OFF" in alternativa
    assert ">" in alternativa


def test_la_hipotesis_contraria_se_prueba_con_un_contraejemplo():
    ok, motivo, _inf, _sust = prueba_estado(_circuito(), _modelos(),
                                             {"D1": "OFF"})
    assert not ok
    assert "D1" in motivo and "OFF" in motivo
    # Y el estado confirmado se acepta ✓.
    ok2, motivo2, _i, _s = prueba_estado(_circuito(), _modelos(),
                                           {"D1": "ON"})
    assert ok2, motivo2


# --------------------------------------------------------------------------- #
# El servicio y la vista
# --------------------------------------------------------------------------- #

def test_el_servicio_devuelve_el_panel(tmp_path):
    os.environ["ACORE_DATA_DIR"] = str(tmp_path / "db")
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    app.engineering.create_project("P")
    app.engineering.save_circuit("P", _circuito())
    vista = app.engineering.panel_hipotesis("P", "d")
    assert vista.estado == "SOLVED"
    assert vista.lineas[0][0] == "D1"
    assert vista.lineas[0][1] == "ON"
    assert vista.consistente == (("D1", "ON"),)


def test_el_servicio_prueba_la_hipotesis_contraria(tmp_path):
    os.environ["ACORE_DATA_DIR"] = str(tmp_path / "db")
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    app.engineering.create_project("P")
    app.engineering.save_circuit("P", _circuito())
    vista = app.engineering.prueba_hipotesis("P", "d", {"D1": "OFF"})
    assert vista.estado == "UNSUPPORTED"
    assert "D1" in vista.motivo


def test_un_circuito_sin_diodos_se_declara(tmp_path):
    os.environ["ACORE_DATA_DIR"] = str(tmp_path / "db")
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    app.engineering.create_project("P")
    app.engineering.save_circuit("P", Circuit("l"))
    vista = app.engineering.panel_hipotesis("P", "l")
    assert vista.estado == "UNSUPPORTED"
    assert "diodos" in vista.motivo


def test_la_vista_muestra_el_panel_y_prueba_el_otro_estado(qtbot):
    from academic_core.ui.hipotesis import HipotesisPanel

    class _Falso:
        def __init__(self):
            self.peticiones = []

        def panel_hipotesis(self, proyecto, circuito):
            return _Vista((("D1", "ON", "confirmada",
                            "D1 OFF con V = 5/2 > 7/10"),))

        def prueba_hipotesis(self, proyecto, circuito, estado):
            self.peticiones.append(estado)
            return _Vista((("D1", "OFF", "refutada", ""),),
                           motivo="no puede")

    class _Vista:
        def __init__(self, lineas, motivo=""):
            self.lineas = lineas
            self.motivo = motivo

    servicio = _Falso()
    panel = HipotesisPanel()
    qtbot.addWidget(panel)
    panel.fijar(servicio.panel_hipotesis("P", "d"), servicio, "P", "d")
    assert panel.tabla.rowCount() == 1
    assert panel.tabla.item(0, 0).text() == "D1"
    assert panel.tabla.item(0, 1).text() == "ON"
    # El boton esta disponible ✓ y prueba el estado contrario ✓.
    assert panel.btn_probar.isEnabled()
    panel.btn_probar.click()
    assert servicio.peticiones == [{"D1": "OFF"}]
    assert "no puede" in panel.etiqueta.text()


def test_el_panel_ofrece_el_boton(tmp_path):
    os.environ["ACORE_DATA_DIR"] = str(tmp_path / "db")
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    from academic_core.ui.engineering import EngineeringPanel
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    panel = EngineeringPanel(app)
    assert panel.btn_hipotesis.text().startswith("Hipótesis")
    assert panel.btn_hipotesis.toolTip()
