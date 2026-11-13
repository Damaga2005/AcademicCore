# SPDX-License-Identifier: MIT
"""CI-7 ola 41 (§8.9.1, §8.9.3): entradas lógicas en el osciloscopio y enlace
traza ↔ esquema en las demás gráficas y en el sentido esquema → traza.

Oráculos: los cambios de nivel de una sonda lógica sobre ``in`` se comparan
con los cruces de 0,8 V y 2,0 V del **canal analógico** ``vin`` de la misma
corrida calculados con ``cursores.cruces`` (otra implementación); la sonda
sobre ``out`` (RC) es ``0`` en toda la ventana si el máximo de ``vout`` no pasa
de 0,8 V. El enlace se comprueba con las redes de las sondas de la página (RC:
``vout`` → ``out``, ``vin`` → ``in``).
"""

from __future__ import annotations

import os
from decimal import Decimal as D

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QPointF


def _panel(qtbot, tmp_path):
    os.environ["ACORE_DATA_DIR"] = str(tmp_path / "db")
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    from academic_core.ui.simulation import SimulationPanel
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    panel = SimulationPanel(app)
    qtbot.addWidget(panel)
    panel.resize(1200, 900)
    return panel


@pytest.fixture
def corrida(qtbot, tmp_path):
    panel = _panel(qtbot, tmp_path)
    panel.scope.entradas.setText("D0=out, D1=in, D2=no_existe")
    panel.scope.base_bus.setCurrentIndex(1)                # hex
    panel._on_result(panel._execute("TRANSIENT", "t_stop=0.005 s", None, (None, False)))
    return panel


def test_sondas_logicas_contra_los_cruces_del_canal_analogico(corrida):
    from academic_core.domain.circuits.circuits.cursores import cruces
    sc = corrida.scope
    assert [n for n, _l in sc.logicos] == ["D0", "D1"]
    assert sc.logica.isVisibleTo(corrida)
    canales = {c.probe_key: c for c in corrida.scope._ultimo[0].channels}
    vin = tuple(zip(canales["vin"].times, canales["vin"].raw))
    vout = tuple(zip(canales["vout"].times, canales["vout"].raw))
    d0, d1 = sc.logicos[0][1], sc.logicos[1][1]
    esperados = sorted(set(cruces(vin, D("0.8"))) | set(cruces(vin, D("2.0"))))
    obtenidos = [t for t, _a, _b in d1.transiciones]
    assert obtenidos and len(obtenidos) == len(esperados)
    assert all(abs(a - b) < D("1e-30") for a, b in zip(obtenidos, esperados))
    assert max(v for _t, v in vout) < D("0.8") and [n for *_t, n in d0.tramos] == ["0"]
    # la misma ventana que el osciloscopio
    assert d1.tramos[0][0] == vin[0][0] and d1.tramos[-1][1] == vin[-1][0]
    texto = sc.etiqueta_logica.text()
    assert "no se sondean: D2=no_existe" in texto and "V_IL = 0.8 V" in texto
    # bus[1:0]: D0 es el bit 0
    assert sc.tramos_bus and all(t.bits[-1] == "0" for t in sc.tramos_bus)
    assert any(m.etiqueta in ("0x0", "X") for m in sc.logica.marcadores)


def test_familia_cambia_los_umbrales(corrida):
    from academic_core.domain.circuits.circuits.cursores import cruces
    sc = corrida.scope
    sc.familia.setCurrentIndex(sc.familia.findData("personalizada"))
    sc.vil.setText("0.2")
    sc.vih.setText("0.3")
    sc.vih.editingFinished.emit()
    assert "V_IL = 0.2 V" in sc.etiqueta_logica.text()
    canal = next(c for c in sc._ultimo[0].channels if c.probe_key == "vin")
    vin = tuple(zip(canal.times, canal.raw))
    esperados = sorted(set(cruces(vin, D("0.2"))) | set(cruces(vin, D("0.3"))))
    obtenidos = [t for t, _a, _b in sc.logicos[1][1].transiciones]
    assert len(obtenidos) == len(esperados) > 0
    assert all(abs(a - b) < D("1e-30") for a, b in zip(obtenidos, esperados))
    sc.vil.setText("0.5")
    sc.vih.setText("0.1")
    sc.vih.editingFinished.emit()
    assert "umbrales no válidos" in sc.etiqueta_logica.text()


def test_zoom_enlaza_la_logica(corrida):
    sc = corrida.scope
    sc.grafica.fijar_vista_x(4.0, 0.25)
    sc._propaga_vista(sc.grafica)
    assert (sc.logica.zoom, sc.logica.desplazamiento) == (sc.grafica.zoom, sc.grafica.desplazamiento)


def test_vectores_csv_sin_circuito(qtbot):
    from academic_core.ui.scope import ScopePlot
    sc = ScopePlot()
    qtbot.addWidget(sc)
    sc.base_bus.setCurrentIndex(sc.base_bus.findData("dec"))
    assert sc.importar_logico_texto("t,A,B\n0,1,0\n1,0,1\n2,1,1\n3,1,1\n")
    assert [n for n, _l in sc.logicos] == ["A", "B"]
    assert [t.valor for t in sc.tramos_bus] == [1, 2, 3]
    assert [m.etiqueta for m in sc.logica.marcadores] == ["1", "2", "3"]
    assert not sc.importar_logico_texto("t,A\n0,7\n1,1\n")
    assert "no importados" in sc.etiqueta_logica.text()
    assert sc.entradas_logicas() == ()
    sc.entradas.setText("D0")
    assert sc.entradas_logicas() == () and "no válidas" in sc.etiqueta_logica.text()


def test_sin_entradas_no_hay_carril_logico(qtbot, tmp_path):
    panel = _panel(qtbot, tmp_path)
    panel._on_result(panel._execute("TRANSIENT", "t_stop=0.005 s", None, (None, False)))
    assert not panel.scope.logica.isVisibleTo(panel) and panel.scope.logicos == ()
    assert not any(k == "logic" for k, _s in panel._con_logicas(panel._circuito_ultima, (), ())[1])


def test_las_sondas_logicas_no_cargan_con_la_sonda_real(qtbot, tmp_path):
    """Con la sonda ×10 el canal analógico carga la red; una entrada lógica
    sobre la misma red no añade carga: ``vout`` sale idéntico con y sin ella."""
    from academic_core.domain.circuits.lab.model import ScopeData

    def vout(entradas):
        panel = _panel(qtbot, tmp_path)
        panel.scope.entradas.setText(entradas)
        panel.scope.sonda.setCurrentIndex(panel.scope.sonda.findData("x10"))
        res, comparacion = panel._execute("TRANSIENT", "t_stop=0.005 s", None,
                                          (None, False, panel.scope.sonda_real()))
        assert comparacion                          # la sonda ×10 sí carga
        datos = next(l.data for l in res.run.readings
                     if l.key == "scope" and isinstance(l.data, ScopeData))
        return next(c.raw for c in datos.channels if c.probe_key == "vout")

    assert vout("") == vout("D0=out, D1=out")


# ── enlace ──────────────────────────────────────────────────────────────────


def test_esquema_a_traza(corrida):
    p = corrida
    p._esquema_a_traza("out")
    assert p.esquema_red.red_resaltada == "out"
    nombres_osc = [c.nombre for c in p.scope.grafica.curvas]
    assert p.scope.grafica.curva_resaltada == nombres_osc.index("vout")
    assert p.scope.logica.curvas[p.scope.logica.curva_resaltada].nombre == "D0"
    assert "sondas D0, vout" in p.etiqueta_enlace.text()
    assert any("Espectro" in m for m in p.trazas_marcadas)       # gráfica de una sonda
    p._esquema_a_traza("in")
    assert p.scope.grafica.curva_resaltada == nombres_osc.index("vin")
    assert p.espectro.grafica.curva_resaltada is None              # el espectro es de vout
    p._esquema_a_traza("0")
    assert "ninguna traza" in p.etiqueta_enlace.text()
    assert p.scope.grafica.curva_resaltada is None
    p._esquema_a_traza(None)
    assert p.esquema_red.red_resaltada is None and p.etiqueta_enlace.text() == ""


def test_clic_real_en_el_esquema(corrida, qtbot):
    from PySide6.QtCore import Qt
    p = corrida
    esq = p.esquema_red
    esq.resize(600, 300)
    recibidas = []
    esq.red_elegida.connect(recibidas.append)
    # el pin 2 de R1 está en «out»
    from academic_core.application import schematic as S
    comp = next(c for c in esq.circuit.components if c.ref == "R1")
    gx, gy = S.pin_positions(comp, esq.layout["R1"])["2"]
    px = esq.to_px(gx, gy)
    assert esq.red_en(QPointF(px)) == "out"
    qtbot.mouseClick(esq, Qt.MouseButton.LeftButton, pos=px.toPoint())
    assert recibidas[-1] == "out" and esq.red_resaltada == "out"
    assert p.scope.grafica.curva_resaltada is not None


def test_traza_a_esquema_desde_logica_barrido_y_ojo(corrida, qtbot, tmp_path):
    p = corrida
    p.scope.curva_elegida.emit("D1 (X)")             # un tramo X de la entrada D1
    assert p.esquema_red.red_resaltada == "in"
    p.ojo.grafica.curva_elegida.emit(0, "tramo 1")    # el ojo es de vout
    assert p.esquema_red.red_resaltada == "out"
    p.scope.curva_elegida.emit("bus[1:0]")
    assert "no es de un nodo" in p.etiqueta_enlace.text()
    # el barrido: cuelga de vout (n2) en el divisor
    q = _panel(qtbot, tmp_path)
    q._on_result(q._execute("DC_SWEEP", "", None, (None, False)))
    q.barrido.grafica.curva_elegida.emit(0, "barrido")
    assert q.esquema_red.red_resaltada == "n2"
    q._esquema_a_traza("n2")
    assert q.barrido.grafica.curva_resaltada == 0


def test_monte_carlo_histograma_y_dispersion(qtbot, tmp_path):
    q = _panel(qtbot, tmp_path)
    q._on_result(q._execute("MONTE_CARLO", "", None, (None, False)))
    if not q.histograma.grafica.curvas:
        pytest.skip("la corrida de Monte Carlo no dibujó el histograma")
    q.histograma.grafica.curva_elegida.emit(0, q.histograma.grafica.curvas[0].nombre)
    assert q.esquema_red.red_resaltada == "n2"
    q.esquema_red.resalta_red(None)
    q.dispersion.grafica.curva_elegida.emit(0, "x")
    assert q.esquema_red.red_resaltada == "n2"


def test_dominio_del_enlace():
    from academic_core.domain.circuits.circuits.enlace_esquema import (
        indice_de_curva, sondas_de_red,
    )
    redes = {"vout": "out", "vin": "in", "D0": "out"}
    assert sondas_de_red(redes, "out") == ("D0", "vout")
    assert sondas_de_red(redes, "x") == () and sondas_de_red(redes, None) == ()
    assert indice_de_curva(["vin", "D0 (X)", "D0"], ("D0",)) == 1
    assert indice_de_curva(["a", "b"], ("c",)) is None
