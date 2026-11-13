# SPDX-License-Identifier: MIT
"""CI-7 ola 39 (§8.9.1): polo-cero arrastrable (vista).

Se arrastra con eventos de ratón reales (``QTest``) y se comprueba, contra la
**forma cerrada** del 2.º orden, que el Bode y el escalón reaccionan.
"""

from __future__ import annotations

import math
import os
from decimal import Decimal as D

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest

from academic_core.ui.polo_cero import PoloCeroPlot


@pytest.fixture
def w(qtbot):
    p = PoloCeroPlot()
    qtbot.addWidget(p)
    p.resize(1500, 520)
    p.show()
    qtbot.waitExposed(p)
    return p


def _pix(w, indice):
    mx, my, _ = w.plano.trazo().marcadores[indice]
    return QPoint(round(mx), round(my))


def _arrastra(w, indice, destino: QPoint):
    origen = _pix(w, indice)
    QTest.mousePress(w.plano, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, origen)
    QTest.mouseMove(w.plano, destino)
    QTest.mouseRelease(w.plano, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, destino)


def _dato(w, p: QPoint):
    return w.plano._a_dato(p.x(), p.y())


def _mp_cerrado(zeta):
    return math.exp(-math.pi * zeta / math.sqrt(1 - zeta * zeta))


def test_estado_inicial_es_un_par_estable_con_su_lectura(w):
    s = w.sistema
    assert len(s.polos) == 2 and s.polos[0][1] == -s.polos[1][1] != 0
    assert s.estado() == "estable" and "estable" in w.estado.text()
    assert len(w.plano.marcadores) == 2
    assert {m.etiqueta for m in w.plano.marcadores} == {"×p1", "×p2"}
    assert any(c.nombre.startswith("frontera de estabilidad") for c in w.plano.curvas)
    assert "p1 =" in w.lectura.text()
    assert len(w.bode.curvas) == 2 and len(w.escalon.curvas) == 1


def test_arrastrar_un_polo_mueve_su_conjugado_y_cambia_las_respuestas(w):
    antes_db = list(w.bode_datos.db)
    destino = _pix(w, 0) + QPoint(-40, 25)
    _arrastra(w, 0, destino)
    re, im = _dato(w, destino)
    s = w.sistema
    # el polo agarrado queda donde se soltó (a la resolución de 1 px) y el conjugado en espejo
    assert float(s.polos[0][0]) == pytest.approx(float(re), abs=1e-6)
    assert float(s.polos[0][1]) == pytest.approx(abs(float(im)) * (1 if s.polos[0][1] > 0 else -1), abs=1e-6)
    assert s.polos[1] == (s.polos[0][0], -s.polos[0][1])
    assert list(w.bode_datos.db) != antes_db
    # el Bode y el escalón son los del sistema nuevo (forma cerrada con ζ y ωn nuevos)
    wn = math.hypot(float(s.polos[0][0]), float(s.polos[0][1]))
    zeta = -float(s.polos[0][0]) / wn
    f = w.bode_datos.frecuencias[40]
    r = 2 * math.pi * float(f) / wn
    assert float(w.bode_datos.db[40]) == pytest.approx(20 * math.log10(1 / math.hypot(1 - r * r, 2 * zeta * r)), abs=1e-6)
    t, v, _ = w.escalon_datos
    pico = max(float(x) for x in v)
    assert pico == pytest.approx(1 + _mp_cerrado(zeta), abs=0.02)         # rejilla de 240 puntos


def test_arrastrar_al_semiplano_derecho_lo_hace_inestable_y_lo_dice(w):
    mx = w.plano.trazo().rect
    destino = QPoint(round(mx[2] - 30), _pix(w, 0).y())      # extremo derecho del plano
    _arrastra(w, 0, destino)
    assert w.sistema.estado() == "inestable"
    assert "inestable" in w.estado.text() and "Re s > 0" in w.estado.text()
    assert float(w.sistema.polos[0][0]) > 0
    # el escalón crece (no hay valor final): el último valor supera al primero con creces
    t, v, _ = w.escalon_datos
    assert abs(float(v[-1])) > 5


def test_un_clic_lejos_de_todo_no_mueve_nada(w):
    antes = w.sistema
    lejos = QPoint(20, 20)
    QTest.mousePress(w.plano, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, lejos)
    QTest.mouseMove(w.plano, QPoint(60, 60))
    QTest.mouseRelease(w.plano, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(60, 60))
    assert w.sistema == antes
    assert w.plano.elemento_en(20, 20) is None


def test_polo_real_solo_se_mueve_en_el_eje_real(qtbot):
    p = PoloCeroPlot()
    qtbot.addWidget(p)
    p.resize(1500, 520)
    p.show()
    qtbot.waitExposed(p)
    p.campo_polos.setText("-20 -80")
    p.campo_ceros.setText("-50")
    assert p.aplica_texto()
    assert len(p.plano.marcadores) == 3 and {m.etiqueta for m in p.plano.marcadores} == {"×p1", "×p2", "○z1"}
    _arrastra(p, 0, _pix(p, 0) + QPoint(-30, -60))
    assert p.sistema.polos[0][1] == 0 and float(p.sistema.polos[0][0]) < -20
    # el cero se arrastra igual (índices de cero tras los polos)
    antes = p.sistema.ceros[0]
    _arrastra(p, 2, _pix(p, 2) + QPoint(25, 0))
    assert p.sistema.ceros[0][0] > antes[0] and p.sistema.ceros[0][1] == 0
    # H(0) = 1 siempre: la respuesta al escalón acaba en 1
    assert float(p.escalon_datos[1][-1]) == pytest.approx(1.0, abs=1e-3)


def test_texto_aplica_y_lo_que_no_se_entiende_no_cambia_nada(w):
    antes = w.sistema
    w.campo_polos.setText("-10 -2+3j")
    w.campo_ceros.setText("-4")
    assert w.aplica_texto() and w.sistema.polos == ((D(-10), D(0)), (D(-2), D(3)), (D(-2), D(-3)))
    assert w.sistema.ceros == ((D(-4), D(0)),)
    previo = w.sistema
    w.campo_polos.setText("abc")
    assert w.aplica_texto() is False and w.sistema == previo and "no se aplica" in w.estado.text()
    w.campo_polos.setText("-1")
    w.campo_ceros.setText("-1 -2")           # impropio
    assert w.aplica_texto() is False and w.sistema == previo
    # los campos se rellenan con el sistema actual de forma que se puede releer
    w.campo_polos.setText("-1 -3+4j")
    w.campo_ceros.setText("")
    assert w.aplica_texto()
    texto = w.campo_polos.text()
    w.campo_polos.setText(texto)
    sis = w.sistema
    assert w.aplica_texto() and w.sistema.polos == sis.polos


def test_teclado_elige_y_mueve(w):
    assert w.plano.elegido == 0
    QTest.keyClick(w.plano, Qt.Key.Key_BracketRight)
    assert w.plano.elegido == 1
    QTest.keyClick(w.plano, Qt.Key.Key_BracketLeft)
    QTest.keyClick(w.plano, Qt.Key.Key_BracketLeft)
    assert w.plano.elegido == 1                       # cíclico
    antes = w.sistema.polos
    QTest.keyClick(w.plano, Qt.Key.Key_Left, Qt.KeyboardModifier.AltModifier)
    assert w.sistema.polos != antes and float(w.sistema.polos[0][0]) < float(antes[0][0])
    # sin Alt las flechas no mueven polos
    previo = w.sistema
    QTest.keyClick(w.plano, Qt.Key.Key_Left)
    assert w.sistema == previo


def test_arrastre_rapido_usa_menos_puntos_y_al_soltar_recalcula_completo(w):
    w._rapido = True
    w._recalcula()
    n_rapido = len(w.bode_datos.db), len(w.escalon_datos[1])
    w._rapido = False
    w._recalcula()
    n_lleno = len(w.bode_datos.db), len(w.escalon_datos[1])
    assert n_rapido[0] < n_lleno[0] and n_rapido[1] < n_lleno[1]
    # y el arrastre termina con el cálculo completo
    _arrastra(w, 0, _pix(w, 0) + QPoint(10, 10))
    assert (len(w.bode_datos.db), len(w.escalon_datos[1])) == n_lleno


def test_la_pagina_de_control_tiene_la_pestana_de_polos_y_ceros(qtbot, tmp_path):
    os.environ["ACORE_DATA_DIR"] = str(tmp_path / "db")
    from academic_core.ui.control import ControlPage
    import inspect
    firma = inspect.signature(ControlPage.__init__)
    kwargs = {}
    if "app" in firma.parameters:
        from academic_core.application import AcademicApp
        from academic_core.config import Settings
        app = AcademicApp(Settings.load())
        app.settings.ensure_dirs()
        kwargs["app"] = app
    pagina = ControlPage(**kwargs)
    qtbot.addWidget(pagina)
    nombres = [pagina.tabs.tabText(i) for i in range(pagina.tabs.count())]
    assert "Polos y ceros (arrastrar)" in nombres
    assert pagina.polo_cero.sistema.estado() == "estable"
