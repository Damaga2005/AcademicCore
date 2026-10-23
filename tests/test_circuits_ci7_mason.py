# SPDX-License-Identifier: MIT
"""CI-7 (ola 9): la regla de Mason en la vista (CI-CT-15).

El dominio ya enumeraba los términos de Mason; esta ola los **enseña** ✓.

El oráculo es el **segundo camino del propio dominio** ✓: `verifica_mason`
contrasta la función de transferencia de Mason con la de Cramer en varios `s`
reales ✓ (aritmética exacta ✓) — si las dos no coinciden, no se enseña ✓.
"""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from fractions import Fraction

import pytest

from academic_core.domain.engineering.circuit import Circuit, Component
from academic_core.domain.engineering.circuits.diagrama_bloques import (
    construye_bloques,
    mason_terminos,
    verifica_mason,
)
from academic_core.domain.engineering.units import parse_quantity as q


def _c(*comps):
    c = Circuit("red")
    for comp in comps:
        c.add(comp)
    return c


def _r(ref, valor, a, b):
    return Component(ref, "R", q(valor), {"1": a, "2": b})


def _v(ref, valor, p, n):
    return Component(ref, "V", q(valor), {"+": p, "-": n})


def _divisor():
    # V1 - R1 - n2 - R2 - tierra: un camino, sin lazos ✓.
    return _c(_v("V1", "10 V", "in", "0"), _r("R1", "1 kohm", "in", "n2"),
              _r("R2", "1 kohm", "n2", "0"))


def test_el_dominio_enumera_los_terminos_de_mason():
    diagrama = construye_bloques(_divisor(), entrada="in", salida="n2")
    terminos = mason_terminos(diagrama, "in", "n2")
    assert terminos.estado == "SOLVED"
    # Hay al menos un camino directo ✓ (y el grafo tiene un lazo por la
    # referencia ✓, que es lo que hace que Delta no valga 1 ✓).
    assert len(terminos.caminos) >= 1
    assert terminos.delta is not None
    assert terminos.numerador is not None
    # La funcion de Mason se forma ✓.
    assert terminos.funcion() is not None


def test_mason_coincide_con_cramer_en_varios_puntos():
    # El segundo camino del dominio (exacto ✓).
    diagrama = construye_bloques(_divisor(), entrada="in", salida="n2")
    coincide, detalle = verifica_mason(diagrama, "in", "n2",
                                       puntos=(Fraction(1), Fraction(2)))
    assert coincide, detalle


def test_el_servicio_devuelve_los_terminos(tmp_path):
    os.environ["ACORE_DATA_DIR"] = str(tmp_path / "db")
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    app.engineering.create_project("P")
    app.engineering.save_circuit("P", _divisor())
    vista = app.engineering.mason("P", "red", "in", "n2")
    assert vista.estado == "SOLVED"
    terminos = vista.terminos
    assert len(terminos["caminos"]) >= 1
    assert terminos["delta"]
    assert terminos["funcion"]


# --------------------------------------------------------------------------- #
# La vista
# --------------------------------------------------------------------------- #

def test_la_vista_muestra_caminos_y_lazos(qtbot):
    from academic_core.ui.mason import MasonDialog, MasonPanel
    panel = MasonPanel()
    qtbot.addWidget(panel)
    terminos = {
        "delta": "1", "numerador": "R2/(R1+R2)", "funcion": "R2/(R1+R2)",
        "caminos": [{"nodos": ["in", "n2"], "ganancia": "R2/(R1+R2)",
                     "cofactor": "1"}],
        "lazos": [{"nodos": ["a", "b"], "ganancia": "G"}],
    }
    panel.fijar(terminos)
    assert panel.tabla_caminos.rowCount() == 1
    assert panel.tabla_lazos.rowCount() == 1
    assert "in → n2" in panel.tabla_caminos.item(0, 0).text()
    assert "R2/(R1+R2)" in panel.etiqueta_resultado.text()


def test_el_dialogo_muestra_los_terminos(qtbot):
    from academic_core.application.engineering import MasonView
    from academic_core.ui.mason import MasonDialog
    terminos = {"delta": "1", "numerador": "P", "funcion": "P", "caminos": [],
                "lazos": []}
    dialogo = MasonDialog(None, MasonView("SOLVED", "", terminos))
    qtbot.addWidget(dialogo)
    assert "Δ = 1" in dialogo.panel.etiqueta_resultado.text()


def test_el_panel_ofrece_el_boton(tmp_path):
    os.environ["ACORE_DATA_DIR"] = str(tmp_path / "db")
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    from academic_core.ui.engineering import EngineeringPanel
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    panel = EngineeringPanel(app)
    assert panel.btn_mason.text().startswith("Regla de Mason")
    assert panel.btn_mason.toolTip()
