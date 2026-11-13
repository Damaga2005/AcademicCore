# SPDX-License-Identifier: MIT
"""CI-7 (ola 6): el multimetro.

Las lecturas de la corrida en tabla ✓, con la lectura **fallida** dicha como
fallida ✓ (nunca como un cero ✓).
"""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from decimal import Decimal

import pytest

from academic_core.domain.circuits.lab.model import (
    MeasurementResult,
    Scalar,
)
from academic_core.ui.meter import MeterPanel

DIMENSION = (0, 0, 0, 0, 0, 0, 0)


def _medida(clave, valor, estado="ok", motivo=""):
    return MeasurementResult(run_id="r", key=clave, value=valor, status=estado,
                              reason=motivo)


@pytest.fixture()
def multimetro(qtbot):
    w = MeterPanel()
    qtbot.addWidget(w)
    return w


def test_el_multimetro_muestra_las_lecturas(multimetro):
    lectura = Scalar(value=Decimal("2.5"), dimension=DIMENSION, unit_label="V",
                     source="n2")
    multimetro.fijar([_medida("vout", lectura)])
    tabla = multimetro.tabla
    assert tabla.rowCount() == 1
    assert tabla.item(0, 0).text() == "vout"
    assert tabla.item(0, 1).text() == "2.5"
    assert tabla.item(0, 2).text() == "V"
    assert tabla.item(0, 3).text().startswith("ok")


def test_una_lectura_fallida_no_se_muestra_como_cero(multimetro):
    multimetro.fijar([_medida("vout", None, estado="unavailable",
                              motivo="sin converger")])
    tabla = multimetro.tabla
    assert tabla.item(0, 1).text() == "—"
    assert "unavailable" in tabla.item(0, 3).text()
    assert "sin converger" in tabla.item(0, 3).text()


def test_el_resumen_cuenta_las_lecturas(multimetro):
    lectura = Scalar(value=Decimal(1), dimension=DIMENSION, unit_label="V")
    multimetro.fijar([_medida("a", lectura), _medida("b", None, "unavailable")])
    assert "1 de 2" in multimetro.resumen.text()


def test_sin_lecturas_no_rompe(multimetro):
    multimetro.fijar(())
    assert multimetro.tabla.rowCount() == 0
    assert "sin lecturas" in multimetro.resumen.text()


def test_la_pagina_de_simulacion_tiene_el_multimetro(tmp_path):
    import os
    os.environ["ACORE_DATA_DIR"] = str(tmp_path / "db")
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    from academic_core.ui.simulation import SimulationPanel
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    panel = SimulationPanel(app)
    assert panel.multimetro is not None
    # ola 34: quinta columna «Precisión» (±(0,5 % + 2 dígitos), §8.10)
    assert panel.multimetro.tabla.columnCount() == 5
