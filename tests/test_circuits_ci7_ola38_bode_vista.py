# SPDX-License-Identifier: MIT
"""CI-7 ola 38 (§8.9.3): el Bode con cursores en dB/década, Mp/Q y línea de
especificación (vista).

Oráculo: un paso bajo de 2.º orden con ζ = 0,1 (fn = 1 kHz), cuya respuesta se
conoce en forma cerrada: pico 14,1 dB a ≈ 990 Hz, Q ≈ 5, pendiente −40 dB/déc
lejos de fn y 0 dB/déc bien por debajo.
"""

from __future__ import annotations

import math
import os
from decimal import Decimal as D

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

from academic_core.domain.circuits.lab.model import BodeData, BodePointData
from academic_core.ui.bode import BodePlot

ZETA, FN = 0.1, 1000.0


def _bode2():
    pts = []
    for k in range(0, 801):
        f = FN * 10 ** (-2 + 4 * k / 800)
        r = f / FN
        mod = 1 / math.hypot(1 - r * r, 2 * ZETA * r)
        fase = -math.atan2(2 * ZETA * r, 1 - r * r)
        pts.append(BodePointData(D(repr(f)), D(repr(20 * math.log10(mod))), None, D(repr(fase))))
    return BodeData(tuple(pts), None, None, None, "2.º orden")


@pytest.fixture
def b(qtbot):
    w = BodePlot()
    qtbot.addWidget(w)
    w.fijar(_bode2())
    return w


def test_pico_de_resonancia_anotado(b):
    mp = 20 * math.log10(1 / (2 * ZETA * math.sqrt(1 - ZETA ** 2)))
    assert b.pico is not None
    assert float(b.pico.mp_db) == pytest.approx(mp, abs=0.05)
    assert float(b.pico.q) == pytest.approx(1 / (2 * ZETA), rel=0.03)
    assert float(b.pico.f_pico) == pytest.approx(FN * math.sqrt(1 - 2 * ZETA ** 2), rel=0.01)
    assert any(m.etiqueta.startswith("Mp") for m in b.grafica.marcadores)
    assert "Mp = +" in b.etiqueta_marcas.text() and "Q ≈" in b.etiqueta_marcas.text()


def test_cursores_se_dibujan_y_se_leen(b):
    b.cursor_a.setText("2000")
    b.cursor_b.setText("20000")
    b.cursor_a.editingFinished.emit()
    assert b.lectura_log is not None
    assert [c.etiqueta for c in b.grafica.cursores if c.etiqueta in ("A", "B")] == ["A", "B"]
    assert "dB/déc" in b.etiqueta_cursores.text() and "dB/oct" in b.etiqueta_cursores.text()
    assert float(b.lectura_log.decadas) == pytest.approx(1.0, abs=1e-12)


def test_cursores_en_la_zona_util_contra_forma_cerrada(b):
    b.cursor_a.setText("20000")
    b.cursor_b.setText("200000")
    b.cursor_a.editingFinished.emit()
    # 20 kHz y 200 kHz están en la traza (hasta 100 kHz): B fuera → avisa
    assert b.lectura_log.pendiente_db_decada is None and "fuera de la traza" in b.etiqueta_cursores.text()
    b.cursor_a.setText("10000")
    b.cursor_b.setText("100000")
    b.cursor_a.editingFinished.emit()
    esp = 20 * (math.log10(1 / math.hypot(1 - 100 ** 2, 2 * ZETA * 100))
                - math.log10(1 / math.hypot(1 - 10 ** 2, 2 * ZETA * 10)))
    assert float(b.lectura_log.pendiente_db_decada) == pytest.approx(esp, abs=0.02)
    assert float(b.lectura_log.pendiente_db_decada) == pytest.approx(-40.0, abs=0.15)


def test_cursores_a_medias_o_invalidos_lo_dicen(b):
    b.cursor_a.setText("100")
    b.cursor_a.editingFinished.emit()
    assert "pon los dos" in b.etiqueta_cursores.text() and b.lectura_log is None
    b.cursor_b.setText("0")
    b.cursor_a.editingFinished.emit()
    assert "cursores:" in b.etiqueta_cursores.text() and b.lectura_log is None
    b.cursor_b.setText("abc")
    b.cursor_a.editingFinished.emit()
    assert b.lectura_log is None and "no es un número" in b.etiqueta_cursores.text()
    b.cursor_a.setText("")
    b.cursor_b.setText("")
    b.cursor_a.editingFinished.emit()
    assert "sin poner" in b.etiqueta_cursores.text() and not [c for c in b.grafica.cursores if c.etiqueta in "AB" and c.etiqueta]


def test_especificacion_cumple_y_no_cumple(b):
    sp = b.especificacion
    # banda de paso: |H| ≥ −3 dB hasta 500 Hz: cumple (a 500 Hz el módulo es ≈ +1,2 dB)
    sp.nivel.setText("-3")
    sp.x_hi.setText("500")
    sp.nivel.editingFinished.emit()
    assert sp.ultimo.cumple and "CUMPLE" in sp.resultado.text()
    assert any(c.nombre.startswith("especificación ≥ -3") for c in b.grafica.curvas)
    assert any(m.etiqueta == "peor punto" for m in b.grafica.marcadores)
    # pico ≤ 3 dB: no cumple (el pico es de ≈ 14 dB)
    sp.tipo.setCurrentIndex(sp.tipo.findData("max"))
    sp.nivel.setText("3")
    sp.x_hi.setText("")
    sp.nivel.editingFinished.emit()
    assert not sp.ultimo.cumple and "NO CUMPLE" in sp.resultado.text()
    assert float(sp.ultimo.peor_y) == pytest.approx(14.0, abs=0.1)
    # sin nivel, desaparece
    sp.nivel.setText("")
    sp.nivel.editingFinished.emit()
    assert not any(c.nombre.startswith("especificación") for c in b.grafica.curvas)
    assert sp.resultado.text() == ""


def test_especificacion_con_datos_malos_lo_dice(b):
    sp = b.especificacion
    sp.nivel.setText("abc")
    sp.nivel.editingFinished.emit()
    assert "no válida" in sp.resultado.text()
    sp.nivel.setText("-3")
    sp.x_lo.setText("1e9")
    sp.x_hi.setText("2e9")
    sp.nivel.editingFinished.emit()
    assert sp.ultimo.cumple is False and "no corta" in sp.resultado.text()


def test_sin_resonancia_no_hay_marcador_de_pico(qtbot):
    w = BodePlot()
    qtbot.addWidget(w)
    pts = tuple(BodePointData(D(10 ** k), D(-k), None, D(0)) for k in range(1, 5))
    w.fijar(BodeData(pts, None, None, None, "x"))
    assert w.pico is None and not any(m.etiqueta.startswith("Mp") for m in w.grafica.marcadores)
