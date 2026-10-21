# SPDX-License-Identifier: MIT
"""CI-7 (ola 13): los tres instrumentos que faltaban.

* el **trazador** de curvas (la lectura bajo el cursor ✓) ✓;
* la **carta de Smith en Y** (además de la de Z ✓) ✓;
* el **generador de señales** (la forma de onda del análisis ✓) ✓.

Los oráculos son los motores ya certificados ✓: la carta en Y usa el criterio
de ``rf.smith.y_to_gamma`` ✓ y el generador el de
``lab.stimulus.function_generator`` ✓.
"""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from decimal import Decimal

import pytest

from academic_core.domain.engineering.circuits.smith import gamma_admisible
from academic_core.domain.engineering.math.decimal_complex import DecimalComplex
from academic_core.domain.engineering.rf.smith import normalize, y_to_gamma
from academic_core.ui.plot import Curva, Cursor, Ejes, PlotWidget


# --------------------------------------------------------------------------- #
# El trazador
# --------------------------------------------------------------------------- #

def test_el_trazador_lee_la_curva_bajo_el_cursor(qtbot):
    widget = PlotWidget()
    qtbot.addWidget(widget)
    curva = (Curva(nombre="V", puntos=((Decimal(0), Decimal(0)),
                                      (Decimal(10), Decimal(100)))),)
    widget.fijar(Ejes(), curva, (Cursor(Decimal(5), "t"),))
    valor, nombre = widget.valor_en(Decimal(5))
    assert nombre == "V"
    assert valor == Decimal(50)
    # Y la lectura en texto ✓.
    assert "V" in widget.lectura_del_trazador()


def test_el_trazador_interpola_entre_muestras(qtbot):
    widget = PlotWidget()
    qtbot.addWidget(widget)
    curva = (Curva(nombre="V", puntos=((Decimal(0), Decimal(0)),
                                      (Decimal(10), Decimal(100)))),)
    widget.fijar(Ejes(), curva, (Cursor(Decimal("2.5"), "t"),))
    valor, _ = widget.valor_en(Decimal("2.5"))
    assert valor == Decimal(25)


def test_sin_curva_ahi_el_trazador_lo_dice(qtbot):
    widget = PlotWidget()
    qtbot.addWidget(widget)
    curva = (Curva(nombre="V", puntos=((Decimal(0), Decimal(0)),
                                      (Decimal(10), Decimal(100)))),)
    widget.fijar(Ejes(), curva, (Cursor(Decimal(99), "t"),))
    assert "no hay ninguna curva" in widget.lectura_del_trazador()


def test_sin_cursor_el_trazador_lo_dice(qtbot):
    widget = PlotWidget()
    qtbot.addWidget(widget)
    widget.fijar(Ejes(), ())
    assert "sin cursor" in widget.lectura_del_trazador()


# --------------------------------------------------------------------------- #
# La carta en Y
# --------------------------------------------------------------------------- #

def test_la_carta_en_y_usa_el_criterio_del_motor():
    z0 = DecimalComplex(Decimal(50), Decimal(0))
    zl = DecimalComplex(Decimal(25), Decimal(0))
    # El motor certificado y la funcion del dominio dan lo mismo ✓.
    z_norm = normalize(zl, z0)
    esperado = y_to_gamma(DecimalComplex.one() / z_norm)
    assert gamma_admisible(zl, z0) == esperado


def test_la_carta_en_y_de_una_carga_adaptada_da_cero():
    z0 = DecimalComplex(Decimal(50), Decimal(0))
    zl = DecimalComplex(Decimal(50), Decimal(0))
    gamma = gamma_admisible(zl, z0)
    assert gamma.modulus() == Decimal(0)


def test_la_carta_admite_el_modo_admitencia(qtbot):
    from academic_core.ui.smith import SmithPlot
    widget = SmithPlot()
    qtbot.addWidget(widget)
    widget.fijar(DecimalComplex(Decimal("-0.5"), Decimal(0)), "Z = 16,7 Ω",
                 admisible=True)
    assert widget.admisible is True
    assert not widget.trazo().vacio


# --------------------------------------------------------------------------- #
# El generador de senales
# --------------------------------------------------------------------------- #

def test_el_generador_forma_una_senoide(qtbot):
    from academic_core.ui.generador import GeneradorPanel
    panel = GeneradorPanel()
    qtbot.addWidget(panel)
    panel.forma.setCurrentIndex(0)          # senoide ✓
    panel.amplitud.setValue(2.0)
    panel.frecuencia.setValue(1000.0)
    estimulo = panel.estimulo("V1")
    assert estimulo is not None
    assert estimulo.kind == "SINE"
    assert estimulo.va.to_base() == pytest.approx(2.0)
    assert estimulo.freq == pytest.approx(1000.0)


def test_el_generador_forma_un_pulso(qtbot):
    from academic_core.ui.generador import GeneradorPanel
    panel = GeneradorPanel()
    qtbot.addWidget(panel)
    panel.forma.setCurrentIndex(1)          # pulso ✓
    panel.amplitud.setValue(1.0)
    panel.frecuencia.setValue(500.0)
    estimulo = panel.estimulo("V1")
    assert estimulo is not None
    assert estimulo.kind == "PULSE"
    assert estimulo.period == Decimal("0.002")


def test_el_generador_forma_una_continua(qtbot):
    from academic_core.ui.generador import GeneradorPanel
    panel = GeneradorPanel()
    qtbot.addWidget(panel)
    panel.forma.setCurrentIndex(3)          # continua ✓
    panel.amplitud.setValue(3.0)
    estimulo = panel.estimulo("V1")
    assert estimulo is not None
    assert estimulo.kind == "DC"
    assert estimulo.value.to_base() == pytest.approx(3.0)
