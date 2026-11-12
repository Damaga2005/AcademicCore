# SPDX-License-Identifier: MIT
"""CI-7 (ola 2): el diagrama de Bode.

Magnitud y fase con dos ejes verticales, el eje de frecuencia logarítmico y la
banda de paso marcada. Los datos los da el dominio (`BodeData` ✓); el widget
solo los pinta ✓.
"""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from decimal import Decimal

import pytest

from academic_core.domain.circuits.lab.model import BodeData, BodePointData
from academic_core.ui.bode import BodePlot


def _bode(con_banda=True):
    puntos = (
        BodePointData(Decimal(10), Decimal(0), Decimal(0), Decimal(0)),
        BodePointData(Decimal(100), Decimal(-3), Decimal("0.05"), Decimal("0.05")),
        BodePointData(Decimal(1000), Decimal(-23), Decimal("0.5"), Decimal("0.5")),
    )
    return BodeData(puntos,
                    Decimal(80) if con_banda else None,
                    Decimal(2000) if con_banda else None,
                    Decimal(-3) if con_banda else None,
                    "prueba")


@pytest.fixture()
def bode(qtbot):
    w = BodePlot()
    qtbot.addWidget(w)
    return w


def test_el_bode_pinta_magnitud_y_fase(bode):
    bode.fijar(_bode())
    trazo = bode.grafica.trazo()
    assert not trazo.vacio
    # la magnitud (izquierda), la fase (derecha) y, desde CI-7 ola 15, la
    # referencia de −20 dB/déc del §8.9.1 (izquierda, punteada)
    assert len(bode.grafica.curvas) == 3
    assert bode.grafica.curvas[2].nombre.startswith("−20 dB/déc")
    assert bode.grafica.curvas[0].eje == "izq"
    assert bode.grafica.curvas[1].eje == "der"
    # el eje de frecuencia es logarítmico ✓
    assert bode.grafica.ejes.x_log is True


def test_la_banda_de_paso_se_marca(bode):
    bode.fijar(_bode())
    # los dos de la banda de paso (CI-7 ola 15 añade −3 dB y 0 dB aparte)
    assert [c.x for c in bode.grafica.cursores if c.etiqueta == "paso"] == [80, 2000]
    assert "80" in bode.etiqueta_banda.text()
    assert "2000" in bode.etiqueta_banda.text()


def test_sin_banda_de_paso_se_dice(bode):
    bode.fijar(_bode(con_banda=False))
    assert not [c for c in bode.grafica.cursores if c.etiqueta == "paso"]
    assert "no determinada" in bode.etiqueta_banda.text()


def test_el_bode_tiene_pestana_de_datos(bode):
    bode.fijar(_bode())
    assert bode.pestanas.count() == 2
    assert bode.pestanas.tabText(0) == "Bode"
    assert bode.pestanas.tabText(1) == "Datos"


def test_los_puntos_sin_fase_no_rompen_la_curva(bode):
    datos = BodeData((BodePointData(Decimal(10), Decimal(0), None, None),),
                      None, None, None, "prueba")
    bode.fijar(datos)
    # solo la magnitud ✓
    assert len(bode.grafica.curvas) == 1
    assert not bode.grafica.trazo().vacio


def test_la_tabla_de_datos_tiene_las_dos_curvas(bode):
    bode.fijar(_bode())
    tabla = bode.grafica.tabla_datos()
    # tres puntos de magnitud, tres de fase y los dos extremos de la recta de
    # referencia de −20 dB/déc (CI-7 ola 15)
    assert tabla.rowCount() == 8
    assert tabla.item(0, 1).text() == "magnitud"
