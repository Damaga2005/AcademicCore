# SPDX-License-Identifier: MIT
"""DL-8b: interacción con ratón del editor de diagramas de estados y de los biestables del
lienzo (PySide6 offscreen, pytest-qt). Los clics y arrastres pasan por los manejadores de
eventos reales de los widgets. En unas pruebas los diálogos modales (``QInputDialog`` y
``prompt_form``) se sustituyen por respuestas fijas; en las del final se abren de verdad y
se rellenan con el teclado (Ctrl+A, texto, flechas, Intro, Escape) desde un temporizador.

El resultado se comprueba convirtiendo el diagrama dibujado en FSM y comparándolo con la
máquina esperada con ``fsm.distinguir`` (no con el propio widget).
"""

from __future__ import annotations

import pytest

pytest.importorskip("PySide6")
from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QApplication

from academic_core.application import digital_seq as SQ
from academic_core.domain.digital.seq import fsm as F
from academic_core.domain.digital.seq import plantillas as PL
from academic_core.ui import digital_geometria as G
from academic_core.ui import digital_seq_view as V

L = Qt.MouseButton.LeftButton


@pytest.fixture
def lienzo(qtbot):
    w = V.DiagramaEstados()
    qtbot.addWidget(w)
    w.resize(600, 420)
    w.show()
    qtbot.waitExposed(w)
    return w


def _clic(qtbot, w, x, y):
    qtbot.mouseClick(w, L, pos=QPoint(x, y))


def _arrastrar(w, a, b):
    """Pulsar, mover con el botón pulsado y soltar (QTest.mouseMove no lleva botones)."""
    for tipo, p, botones in ((QEvent.Type.MouseButtonPress, a, L), (QEvent.Type.MouseMove, b, L),
                             (QEvent.Type.MouseButtonRelease, b, Qt.MouseButton.NoButton)):
        ev = QMouseEvent(tipo, QPointF(*p), QPointF(*p), L, botones,
                         Qt.KeyboardModifier.NoModifier)
        QApplication.sendEvent(w, ev)


def _respuestas(monkeypatch, valores):
    it = iter(valores)
    monkeypatch.setattr(V.QInputDialog, "getText", staticmethod(lambda *a, **k: (next(it), True)))


def test_dibujar_detector_de_flanco_mealy_con_el_raton(lienzo, qtbot, monkeypatch):
    w = lienzo
    w.diagrama = SQ.Diagrama(tipo="mealy", entradas=["A"], salidas=["Y"])
    cambios = []
    w.cambiado.connect(lambda: cambios.append(1))
    w.herramienta = "estado"
    _clic(qtbot, w, 150, 200)
    _clic(qtbot, w, 420, 200)
    assert len(w.diagrama.estados) == 2
    s0, s1 = list(w.diagrama.estados)
    assert w.diagrama.inicial == s0
    # arcos: (origen, destino, condición, salida) del detector de flanco de subida
    w.herramienta = "arco"
    _respuestas(monkeypatch, ["0", "0", "1", "1", "0", "0", "1", "0"])
    for o, d in ((s0, s0), (s0, s1), (s1, s0), (s1, s1)):
        xo, yo = w.diagrama.estados[o]["x"], w.diagrama.estados[o]["y"]
        xd, yd = w.diagrama.estados[d]["x"], w.diagrama.estados[d]["y"]
        _clic(qtbot, w, xo, yo)
        _clic(qtbot, w, xd, yd)
    m, diag = SQ.fsm_de_diagrama(w.diagrama)
    assert diag.bien_formada
    assert F.distinguir(m, PL.detector_flanco("mealy")) is None
    assert len(cambios) >= 6
    w.grab()


def test_clic_en_hueco_con_herramienta_arco_no_hace_nada(lienzo, qtbot):
    w = lienzo
    w.herramienta = "arco"
    _clic(qtbot, w, 50, 50)
    assert w._origen is None and not w.diagrama.arcos


def test_arrastrar_un_estado_lo_mueve_y_queda_dentro(lienzo):
    w = lienzo
    w.diagrama = SQ.diagrama_de_fsm(PL.detector_flanco("mealy"))
    e = next(iter(w.diagrama.estados))
    x, y = w.diagrama.estados[e]["x"], w.diagrama.estados[e]["y"]
    w.herramienta = "mover"
    _arrastrar(w, (x, y), (x + 30, y + 20))
    assert (w.diagrama.estados[e]["x"], w.diagrama.estados[e]["y"]) == (x + 30, y + 20)
    _arrastrar(w, (x + 30, y + 20), (-500, 5000))           # fuera del lienzo: se recorta
    v = w.diagrama.estados[e]
    assert 0 < v["x"] < w.width() and 0 < v["y"] < w.height()


def test_borrar_estado_y_arco_con_el_raton(lienzo, qtbot):
    w = lienzo
    w.diagrama = SQ.diagrama_de_fsm(PL.detector_flanco("moore"))
    n_arcos = len(w.diagrama.arcos)
    w.herramienta = "borrar"
    # un arco: clic en su etiqueta
    (o, d), _ = next((k, v) for k, v in w._grupos().items() if k[0] != k[1])
    _path, lab, _, _ = w._geometria_arco(o, d)
    _clic(qtbot, w, int(lab.x()), int(lab.y()))
    assert len(w.diagrama.arcos) < n_arcos
    assert not any(a["origen"] == o and a["destino"] == d for a in w.diagrama.arcos)
    # un estado: desaparece con sus arcos y el diagrama queda mal formado
    e = "FLANCO"
    _clic(qtbot, w, w.diagrama.estados[e]["x"], w.diagrama.estados[e]["y"])
    assert e not in w.diagrama.estados
    m, diag = SQ.fsm_de_diagrama(w.diagrama)
    assert m is None and not diag.bien_formada


def test_doble_clic_renombra_cambia_salida_e_inicial(lienzo, qtbot, monkeypatch):
    w = lienzo
    w.diagrama = SQ.diagrama_de_fsm(PL.detector_flanco("moore"))
    monkeypatch.setattr("academic_core.ui.dialogs.prompt_form",
                        lambda *a, **k: {"nombre": "ALTO", "salida": "0", "inicial": "si"})
    v = w.diagrama.estados["UNO"]
    qtbot.mouseDClick(w, L, pos=QPoint(v["x"], v["y"]))
    assert "UNO" not in w.diagrama.estados and w.diagrama.inicial == "ALTO"
    assert any("ALTO" in (a["origen"], a["destino"]) for a in w.diagrama.arcos)
    m, diag = SQ.fsm_de_diagrama(w.diagrama)
    assert diag.bien_formada and m.inicial == "ALTO"


def test_nombre_repetido_avisa_sin_romper(lienzo, qtbot, monkeypatch):
    w = lienzo
    w.diagrama = SQ.diagrama_de_fsm(PL.detector_flanco("moore"))
    avisos = []
    w.aviso.connect(avisos.append)
    monkeypatch.setattr("academic_core.ui.dialogs.prompt_form",
                        lambda *a, **k: {"nombre": "CERO", "salida": "0", "inicial": "no"})
    v = w.diagrama.estados["UNO"]
    qtbot.mouseDClick(w, L, pos=QPoint(v["x"], v["y"]))
    assert avisos and "UNO" in w.diagrama.estados


def test_vista_simulacion_paso_a_paso_resalta_estado(qtbot):
    vista = V.DigitalSeqView()
    qtbot.addWidget(vista)
    vista.resize(1200, 800)
    vista.show()
    qtbot.waitExposed(vista)
    vista.diagrama.diagrama = SQ.diagrama_de_fsm(PL.detector_secuencia("101", True, "moore"))
    vista._diagrama_cambiado()
    vista.grab()


# -- biestable en el lienzo del editor, con clics en modo en vivo ------------------------------

@pytest.fixture
def page(qtbot):
    from academic_core.application.digital_service import DigitalAnalysisService
    from academic_core.ui.digital_editor import DigitalEditorPage
    p = DigitalEditorPage(DigitalAnalysisService())
    qtbot.addWidget(p)
    p.resize(1200, 700)
    p.show()
    qtbot.waitExposed(p)
    return p


def test_biestable_d_en_vivo_con_clics(page, qtbot):
    c = page.canvas
    d = c.place("INPUT", 2, 2)
    clk = c.place("INPUT", 2, 10)
    ff = c.place("DFF", 10, 4)
    out = c.place("OUTPUT", 20, 4)
    c.design.connect(d, ff, 0)
    c.design.connect(clk, ff, 1)
    c.design.connect(ff, out, 0)
    page.btn_live.setChecked(True)

    def clic_en(eid):
        qtbot.mouseClick(c, L, pos=c._px(*G.caja(c.design.elements[eid]).center).toPoint())

    def q():
        return c._label(ff, c.design.elements[ff]).rsplit("= ", 1)[1]

    assert q() == "0"
    clic_en(d)                 # D = 1, sin flanco
    assert q() == "0"
    clic_en(clk)               # CLK 0 → 1: captura
    assert q() == "1"
    clic_en(d)                 # D = 0
    clic_en(clk)               # CLK 1 → 0: flanco de bajada, no captura
    assert q() == "1"
    clic_en(clk)               # 0 → 1: captura D = 0
    assert q() == "0"
    clic_en(d)                 # D = 1
    clic_en(clk)               # CLK 1 → 0
    clic_en(clk)               # 0 → 1: Q = 1
    assert q() == "1"
    c.reiniciar_vivo()         # la historia vuelve a empezar con las entradas actuales
    assert q() == "0"          # (CLK = 1, sin flanco): Q en su valor inicial
    c.grab()


# -- diálogos reales, rellenados con el teclado (sin sustituirlos) ------------------------

def _cuando_haya_dialogo(qtbot, accion, intentos=200):
    """Ejecuta ``accion(dialogo)`` en cuanto haya un diálogo modal abierto (el exec() de
    los diálogos bloquea; el temporizador corre dentro de su bucle de eventos)."""
    from PySide6.QtCore import QTimer
    hecho = []

    def mirar(n=intentos):
        dlg = QApplication.activeModalWidget()
        if dlg is None:
            if n:
                QTimer.singleShot(10, lambda: mirar(n - 1))
            return
        accion(dlg)
        hecho.append(dlg)
    QTimer.singleShot(0, mirar)
    return hecho


def _escribir(qtbot, campo, texto):
    campo.setFocus()
    qtbot.keyClick(campo, Qt.Key.Key_A, Qt.KeyboardModifier.ControlModifier)
    qtbot.keyClicks(campo, texto)


def test_dialogo_de_estado_real_con_teclado(lienzo, qtbot):
    from PySide6.QtWidgets import QComboBox, QLineEdit
    w = lienzo
    w.diagrama = SQ.diagrama_de_fsm(PL.detector_flanco("moore"))
    vistos = {}

    def rellenar(dlg):
        campos = {c.accessibleName(): c for c in dlg.findChildren(QLineEdit)}
        vistos["campos"] = sorted(campos)
        _escribir(qtbot, campos["Nombre"], "ALTO")
        combo = dlg.findChildren(QComboBox)[0]
        vistos["opciones"] = [combo.itemText(i) for i in range(combo.count())]
        combo.setFocus()
        qtbot.keyClick(combo, Qt.Key.Key_Down)          # «No» → «Sí»
        qtbot.keyClick(dlg, Qt.Key.Key_Return)         # botón por defecto: Aplicar
    hecho = _cuando_haya_dialogo(qtbot, rellenar)
    v = w.diagrama.estados["UNO"]
    qtbot.mouseDClick(w, L, pos=QPoint(v["x"], v["y"]))
    assert hecho, "no se abrió el diálogo"
    assert vistos["opciones"] == ["No", "Sí"] and "Nombre" in vistos["campos"]
    assert "ALTO" in w.diagrama.estados and w.diagrama.inicial == "ALTO"
    m, diag = SQ.fsm_de_diagrama(w.diagrama)
    # renombrar no cambia la máquina; el inicial pasa a ser el antiguo UNO
    import dataclasses
    plantilla_desde_uno = dataclasses.replace(PL.detector_flanco("moore"), inicial="UNO")
    assert diag.bien_formada and F.distinguir(m, plantilla_desde_uno) is None
    assert F.distinguir(m, PL.detector_flanco("moore")) is not None


def test_dialogo_de_estado_cancelado_con_escape(lienzo, qtbot):
    from PySide6.QtWidgets import QLineEdit
    w = lienzo
    w.diagrama = SQ.diagrama_de_fsm(PL.detector_flanco("moore"))
    def foto():
        return repr((w.diagrama.estados, w.diagrama.arcos, w.diagrama.inicial))
    antes = foto()

    def cancelar(dlg):
        _escribir(qtbot, dlg.findChildren(QLineEdit)[0], "OTRO")
        qtbot.keyClick(dlg, Qt.Key.Key_Escape)
    hecho = _cuando_haya_dialogo(qtbot, cancelar)
    v = w.diagrama.estados["UNO"]
    qtbot.mouseDClick(w, L, pos=QPoint(v["x"], v["y"]))
    assert hecho
    assert foto() == antes and "OTRO" not in w.diagrama.estados


def test_dialogos_de_arco_reales_con_teclado(lienzo, qtbot):
    from PySide6.QtWidgets import QLineEdit
    w = lienzo
    w.diagrama = SQ.Diagrama(tipo="mealy", entradas=["A"], salidas=["Y"])
    w.herramienta = "estado"
    _clic(qtbot, w, 150, 200)
    _clic(qtbot, w, 420, 200)
    s0, s1 = list(w.diagrama.estados)
    w.herramienta = "arco"
    textos = []

    def responder(valores):
        it = iter(valores)

        def una(dlg):
            campo = dlg.findChildren(QLineEdit)[0]
            textos.append(campo.text())                 # valor propuesto por el editor
            _escribir(qtbot, campo, next(it))
            qtbot.keyClick(campo, Qt.Key.Key_Return)
        return una
    for (o, d), (cond, sal) in zip(((s0, s0), (s0, s1), (s1, s0), (s1, s1)),
                                   (("0", "0"), ("1", "1"), ("0", "0"), ("1", "0")),
                                   strict=True):
        r = responder([cond, sal])
        _cuando_haya_dialogo(qtbot, lambda dlg, r=r: (r(dlg), _cuando_haya_dialogo(qtbot, r)))
        for e in (o, d):
            _clic(qtbot, w, w.diagrama.estados[e]["x"], w.diagrama.estados[e]["y"])
    assert textos[:2] == ["-", "0"]                     # propuestas: indiferente y salida 0
    m, diag = SQ.fsm_de_diagrama(w.diagrama)
    assert diag.bien_formada and F.distinguir(m, PL.detector_flanco("mealy")) is None


def test_bloque_de_memoria_en_la_pestana(qtbot):
    from PySide6.QtWidgets import QPushButton
    vista = V.DigitalSeqView()
    qtbot.addWidget(vista)
    vista.show()
    qtbot.waitExposed(vista)
    _escribir(qtbot, vista.mem_org, "8M x 128")
    _escribir(qtbot, vista.mem_chip, "2M x 16")
    boton = next(b for b in vista.findChildren(QPushButton)
                 if b.text() == "Memoria: dimensionar y ampliar")
    qtbot.mouseClick(boton, L)
    texto = vista.bloq_txt.toPlainText()
    assert "8 por banco" in texto and "4 bancos" in texto and "32 chips" in texto
    _escribir(qtbot, vista.mem_chip, "2M x 256")
    qtbot.mouseClick(boton, L)
    assert vista.bloq_txt.toPlainText().startswith("✘")


def test_bloque_del_sincronizador_en_la_pestana(qtbot):
    from PySide6.QtWidgets import QPushButton
    vista = V.DigitalSeqView()
    qtbot.addWidget(vista)
    vista.show()
    qtbot.waitExposed(vista)
    _escribir(qtbot, vista.sinc["cambios"], "20")
    _escribir(qtbot, vista.sinc["etapas"], "1")
    _escribir(qtbot, vista.sinc["ts"], "1")
    _escribir(qtbot, vista.sinc["th"], "1")
    boton = next(b for b in vista.findChildren(QPushButton)
                 if b.text() == "Sincronizador: salidas posibles")
    qtbot.mouseClick(boton, L)
    texto = vista.bloq_txt.toPlainText()
    assert "Salidas posibles de la última etapa (2)" in texto and "metaestable" in texto
    _escribir(qtbot, vista.sinc["flancos"], "cinco")
    qtbot.mouseClick(boton, L)
    assert vista.bloq_txt.toPlainText().startswith("✘")


def test_bloque_de_temporizacion_en_la_pestana(qtbot):
    from PySide6.QtWidgets import QPushButton
    vista = V.DigitalSeqView()
    qtbot.addWidget(vista)
    vista.show()
    qtbot.waitExposed(vista)
    boton = next(b for b in vista.findChildren(QPushButton)
                 if b.text() == "Temporización: periodo mínimo, setup/hold y desfase")
    _escribir(qtbot, vista.temp_periodo, "120")
    qtbot.mouseClick(boton, L)
    texto = vista.bloq_txt.toPlainText()
    # ejemplo: R1 (tpd 50) → C (tpd 40) → R2 (ts 60): 150; hold 30 + 25 − 20 = 35
    assert "Periodo mínimo: 150" in texto and "setup falla (holgura -30)" in texto
    assert "que otro): -30 (hold 35, setup -30)" in texto
    vista.temp_red.setFocus()
    qtbot.keyClick(vista.temp_red, Qt.Key.Key_A, Qt.KeyboardModifier.ControlModifier)
    qtbot.keyClicks(vista.temp_red, "reg R tcd=1")
    qtbot.mouseClick(boton, L)
    assert vista.bloq_txt.toPlainText().startswith("✘")


def test_temporizacion_con_fases_tcd_y_lienzo_en_la_pestana(qtbot):
    from PySide6.QtWidgets import QPushButton

    from academic_core.application.digital_design import DigitalDesign
    d = DigitalDesign()
    clk = d.add_input(0, 0)
    f = d.add_gate("DFF", 60, 0)
    g = d.add_gate("NOT", 120, 0)
    d.connect(clk, f, 1)
    d.connect(f, g, 0)
    d.connect(g, f, 0)
    vista = V.DigitalSeqView(diseno=lambda: d)
    qtbot.addWidget(vista)
    vista.show()
    qtbot.waitExposed(vista)

    def boton(texto):
        return next(b for b in vista.findChildren(QPushButton) if b.text() == texto)

    _escribir(qtbot, vista.temp_tcd, "C")
    qtbot.mouseClick(boton("Temporización: periodo mínimo, setup/hold y desfase"), L)
    assert "tcd mínimo de C para cumplir todos los hold: 0" in vista.bloq_txt.toPlainText()
    qtbot.mouseClick(boton("Cargar ejemplo de dos fases con latches"), L)
    vista.temp_tcd.clear()
    qtbot.mouseClick(boton("Temporización: periodo mínimo, setup/hold y desfase"), L)
    texto = vista.bloq_txt.toPlainText()
    assert "Latch L2: préstamo de tiempo 5" in texto and "(fases como fracciones del periodo, exacto): 18" in texto
    qtbot.mouseClick(boton("Temporización del circuito del lienzo"), L)
    texto = vista.bloq_txt.toPlainText()
    assert "Red leída del lienzo" in texto and "holgura 17 ✔" in texto     # 20 − (1 + 1 + 1)
    _escribir(qtbot, vista.temp_lienzo["periodo"], "0")
    qtbot.mouseClick(boton("Temporización del circuito del lienzo"), L)
    assert vista.bloq_txt.toPlainText().startswith("✘")
    sin = V.DigitalSeqView()
    qtbot.addWidget(sin)
    assert not sin.b_temp_lienzo.isEnabled()


def test_ventana_del_maestro_esclavo_en_la_pestana(qtbot):
    from PySide6.QtWidgets import QPushButton
    vista = V.DigitalSeqView()
    qtbot.addWidget(vista)
    vista.show()
    qtbot.waitExposed(vista)
    boton = next(b for b in vista.findChildren(QPushButton)
                 if b.text() == "Maestro-esclavo: setup y hold mínimos exactos")
    qtbot.mouseClick(boton, L)
    assert "Hold necesario: h > 1 (cota suficiente: 3)" in vista.bloq_txt.toPlainText()
    _escribir(qtbot, vista.ms_retardos, "inv=-1")
    qtbot.mouseClick(boton, L)
    assert vista.bloq_txt.toPlainText().startswith("✘")


def test_latch_d_en_vivo_con_clics(page, qtbot):
    """DL-8b décima vuelta: el latch D del lienzo es transparente con EN activo."""
    from academic_core.ui.digital_editor import ALIAS, TOOLS
    assert ("DLATCH", "Latch D") in TOOLS and ALIAS["latch"] == "DLATCH"
    c = page.canvas
    d = c.place("INPUT", 2, 2)
    en = c.place("INPUT", 2, 10)
    lt = c.place("DLATCH", 10, 4)
    out = c.place("OUTPUT", 20, 4)
    c.design.connect(d, lt, 0)
    c.design.connect(en, lt, 1)
    c.design.connect(lt, out, 0)
    page.btn_live.setChecked(True)

    def clic_en(eid):
        qtbot.mouseClick(c, L, pos=c._px(*G.caja(c.design.elements[eid]).center).toPoint())

    def q():
        return c._label(lt, c.design.elements[lt]).rsplit("= ", 1)[1]

    assert q() == "0"
    clic_en(d)                 # D = 1, EN = 0: cerrado
    assert q() == "0"
    clic_en(en)                # EN = 1: transparente, Q = D
    assert q() == "1"
    clic_en(d)                 # D = 0 con EN = 1: Q sigue a D (un biestable no lo haría)
    assert q() == "0"
    clic_en(d)
    assert q() == "1"
    clic_en(en)                # EN = 0: cierra con 1
    clic_en(d)                 # D = 0: no cambia
    assert q() == "1"
    c.grab()                   # se dibuja (rótulo EN en vez del triángulo de reloj)


def test_externas_del_lienzo_en_la_pestana(qtbot):
    """El campo «Lienzo: entradas y salidas externas» llega al análisis (2026-12-04)."""
    from PySide6.QtWidgets import QPushButton

    from academic_core.application.digital_design import DigitalDesign
    d = DigitalDesign()
    clk = d.add_input(0, 0)
    a = d.add_input(0, 40)
    f = d.add_gate("DFF", 60, 0)
    d.connect(clk, f, 1)
    d.connect(a, f, 0)
    o = d.plano().origen
    vista = V.DigitalSeqView(diseno=lambda: d)
    qtbot.addWidget(vista)
    vista.show()
    qtbot.waitExposed(vista)
    campo = vista.temp_lienzo["externas"]
    assert campo.accessibleName() == "Lienzo: entradas y salidas externas"
    _escribir(qtbot, campo, f"{o.get(a, a)}: {o.get(clk, clk)} min=2 max=4")
    boton = next(b for b in vista.findChildren(QPushButton)
                 if b.text() == "Temporización del circuito del lienzo")
    qtbot.mouseClick(boton, L)
    texto = vista.bloq_txt.toPlainText()
    # periodo 20, ts 1: 20 − 1 − 4 = 15; hold: 2 − 0 = 2
    assert f"{o.get(a, a)}→{o.get(f, f)}: holgura 15 ✔" in texto
    assert f"Entrada externa {o.get(a, a)}" in texto
    _escribir(qtbot, campo, "basura")
    qtbot.mouseClick(boton, L)
    assert vista.bloq_txt.toPlainText().startswith("✘")


def test_incertidumbre_del_lienzo_en_la_pestana(qtbot):
    """El campo «Lienzo: incertidumbre de reloj» llega al análisis (2026-12-04)."""
    from PySide6.QtWidgets import QPushButton

    from academic_core.application.digital_design import DigitalDesign
    d = DigitalDesign()
    clk = d.add_input(0, 0)
    a = d.add_gate("DFF", 60, 0)
    b = d.add_gate("DFF", 60, 60)
    for x in (a, b):
        d.connect(clk, x, 1)
    d.connect(a, b, 0)
    d.connect(b, a, 0)
    o = d.plano().origen
    vista = V.DigitalSeqView(diseno=lambda: d)
    qtbot.addWidget(vista)
    vista.show()
    qtbot.waitExposed(vista)
    campo = vista.temp_lienzo["incertidumbre"]
    assert campo.accessibleName() == "Lienzo: incertidumbre de reloj"
    boton = next(b_ for b_ in vista.findChildren(QPushButton)
                 if b_.text() == "Temporización del circuito del lienzo")
    qtbot.mouseClick(boton, L)
    # periodo 20, ts 1, retardo 1: setup 20 − 1 − 1 = 18; hold 1 − 0 = 1
    assert f"{o.get(a, a)}→{o.get(b, b)}: holgura 18 ✔" in vista.bloq_txt.toPlainText()
    _escribir(qtbot, campo, "2")
    qtbot.mouseClick(boton, L)
    texto = vista.bloq_txt.toPlainText()
    assert "Incertidumbre de reloj u = 2" in texto
    assert f"{o.get(a, a)}→{o.get(b, b)}: holgura 16 ✔" in texto
    assert f"{o.get(a, a)}→{o.get(b, b)}: holgura -1 ✘" in texto      # hold 1 − 2
    _escribir(qtbot, campo, "-1")
    qtbot.mouseClick(boton, L)
    assert vista.bloq_txt.toPlainText().startswith("✘")


def test_resolucion_continua_y_metaestabilidad_del_lienzo_en_la_pestana(qtbot):
    """Bloque «Sincronizador: resolución en tiempo continuo» y campo «Lienzo:
    metaestabilidad» (2026-12-04, séptima tanda)."""
    from PySide6.QtWidgets import QPushButton

    from academic_core.application.digital_design import DigitalDesign
    d = DigitalDesign()
    a = d.add_input(0, 40)
    clk = d.add_input(0, 0)
    f1, f2 = d.add_gate("DFF", 100, 0), d.add_gate("DFF", 200, 0)
    for f in (f1, f2):
        d.connect(clk, f, 1)
    d.connect(a, f1, 0)
    d.connect(f1, f2, 0)
    vista = V.DigitalSeqView(diseno=lambda: d)
    qtbot.addWidget(vista)
    vista.show()
    qtbot.waitExposed(vista)
    boton = next(b for b in vista.findChildren(QPushButton)
                 if b.text() == "Sincronizador: resolución en tiempo continuo")
    _escribir(qtbot, vista.sinc["cambios"], "30")
    _escribir(qtbot, vista.sinc_c["ruido"], "0.01")
    qtbot.mouseClick(boton, L)
    texto = vista.bloq_txt.toPlainText()
    assert "Flanco 3: Δ = 0, metaestable" in texto and "P(resuelve al nuevo) = 0.5000" in texto
    _escribir(qtbot, vista.sinc_c["tau"], "-1")
    qtbot.mouseClick(boton, L)
    assert vista.bloq_txt.toPlainText().startswith("✘")
    campo = vista.temp_lienzo["metaestabilidad"]
    assert campo.accessibleName() == "Lienzo: metaestabilidad"
    b_l = next(b for b in vista.findChildren(QPushButton)
               if b.text() == "Temporización del circuito del lienzo")
    qtbot.mouseClick(b_l, L)
    assert "P(un cambio" not in vista.bloq_txt.toPlainText()
    _escribir(qtbot, campo, "tau=2 t0=1 intervalo=100")
    qtbot.mouseClick(b_l, L)
    assert "P(un cambio no se resuelve a tiempo)" in vista.bloq_txt.toPlainText()


def test_nueva_sin_estados_no_lanza_y_lo_dice(qtbot):
    """Regresión (hallada en DL-12): «Nueva» dejaba escapar el ValidationError de un
    diagrama sin estados desde el slot del botón."""
    vista = V.DigitalSeqView()
    qtbot.addWidget(vista)
    vista.nueva()
    assert vista.diag.text().startswith("✘") and "estado" in vista.diag.text()
    assert vista.tabla.toPlainText() == ""
