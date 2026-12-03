# SPDX-License-Identifier: MIT
"""DL-8b: interacción con ratón del editor de diagramas de estados y de los biestables del
lienzo (PySide6 offscreen, pytest-qt). Los clics y arrastres pasan por los manejadores de
eventos reales de los widgets; solo se sustituyen los diálogos modales (``QInputDialog`` y
``prompt_form``) por respuestas fijas, porque offscreen no hay quien los conteste.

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
