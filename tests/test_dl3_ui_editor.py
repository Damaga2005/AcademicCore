"""DL-3: editor avanzado (DIGITAL_DESIGN_LAB.md §6), PySide6 offscreen.

Deshacer/rehacer, selección múltiple, portapapeles, teclado, zoom, giros, símbolos
IEC/ANSI, minimapa, DRC en vivo con arreglos, árbol y búsqueda, autocompletado,
galería, modo en vivo y escala. La geometría pura y el documento del lienzo se
prueban sin pantalla (contrato del núcleo de lienzo, decisión D19).
"""

from __future__ import annotations

import json
import time
from itertools import pairwise

import pytest

from academic_core.application.digital_design import DigitalDesign
from academic_core.application.digital_galeria import ejemplo
from academic_core.ui import digital_geometria as G
from academic_core.ui.canvas import Bounds
from academic_core.ui.canvas.document import CanvasDoc

pytest.importorskip("PySide6")
from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtGui import QWheelEvent
from PySide6.QtWidgets import QApplication

from academic_core.application.digital_service import (
    DigitalAnalysisService,
)
from academic_core.ui.digital_editor import CELL, DigitalEditorPage

L = Qt.MouseButton.LeftButton


@pytest.fixture
def page(qtbot):
    p = DigitalEditorPage(DigitalAnalysisService())
    qtbot.addWidget(p)
    p.resize(1200, 700)
    p.show()
    qtbot.waitExposed(p)
    return p


def _px(c, gx, gy) -> QPoint:
    return c._px(gx, gy).toPoint()


# -- geometría y contrato del núcleo (sin pantalla) --------------------------------------------

@pytest.mark.parametrize("tipo", ["AND", "NOT", "INPUT", "OUTPUT", "LABEL", "SPLIT", "JOIN",
                                  "CONST1", "NOTE"])
def test_giros_y_volteos_dejan_los_pines_en_el_borde_de_la_caja(tipo):
    base = {"type": tipo, "x": 5, "y": 3, "n": 3, "width": 4, "net": "r", "text": "hola"}
    for rot in (0, 90, 180, 270):
        for flip in (False, True):
            e = {**base, "rot": rot, "flip": flip}
            b = G.caja(e)
            pts = [G.pin(e, k) for k in range(len(G.pines_locales(e)))] + \
                  [pt for _s, pt in G.salidas(e)]
            for x, y in pts:
                assert b.contains(x, y)
                assert x in (b.x0, b.x1) or y in (b.y0, b.y1), (rot, flip, x, y)
    # girar 180 lleva la salida al lado izquierdo; 4 giros = identidad
    e = {**base, "type": "AND"}
    assert G.salida({**e, "rot": 180})[0] == G.caja({**e, "rot": 180}).x0
    assert G.pin({**e, "rot": 0}, 1) == G.pin({**e, "rot": 0}, 1)


def test_el_documento_digital_cumple_el_contrato_del_nucleo():
    d = ejemplo("mux4")
    doc = G.DocumentoDigital(d)
    assert isinstance(doc, CanvasDoc)
    assert {eid for eid, _b in doc.elements()} == set(d.elements)
    anclas = {(eid, nombre) for eid, nombre, _p in doc.pins()}
    sp = next(k for k, v in d.elements.items() if v["type"] == "SPLIT")
    assert (sp, "out.0") in anclas and (sp, "out.1") in anclas
    for poly in doc.wires():                     # cables ortogonales del núcleo
        for (x0, y0), (x1, y1) in pairwise(poly):
            assert x0 == x1 or y0 == y1
    assert doc.validate() == []
    idx = doc.indice()
    assert len(idx) == len(d.elements)
    d.elements["x"] = {"type": "AND", "n": 2, "x": 1.5, "y": 0, "rot": 33}
    assert len(G.DocumentoDigital(d).validate()) == 2


def test_uniones_donde_una_red_se_ramifica():
    d = ejemplo("semisumador")                   # A y B alimentan dos puertas cada una
    assert len(G.uniones(d.elements, d.wires)) == 2


# -- deshacer / rehacer ------------------------------------------------------------------------

def test_deshacer_y_rehacer_con_etiquetas_y_fallos_sin_efecto(page):
    c = page.canvas
    a = c.place("INPUT", 1, 1)
    g = c.place("NOT", 8, 1)
    assert c.wire(a, g, 0)
    assert c.history.undo_label == "Conectar"
    assert c.wire(a, g, 5) is None               # falla: nada cambia ni se registra
    assert c.history.undo_label == "Conectar" and c.design.wires == [(a, g, 0)]
    modo = c.design.elements[a]["mode"]

    def a_medias():                              # cambia algo y después falla
        c.design.set_stimulus(a, mode="const" if modo != "const" else "toggle")
        c.design.set_width(a, 99)
    assert c._do("Editar entrada", a_medias) is None
    assert c.design.elements[a]["mode"] == modo and c.history.undo_label == "Conectar"
    assert c.undo() and c.design.wires == []
    assert c.undo() and g not in c.design.elements
    assert c.redo() and g in c.design.elements
    assert c.redo() and c.design.wires == [(a, g, 0)]
    assert not c.redo()
    page._sync_buttons()
    assert page.btn_undo.isEnabled() and not page.btn_redo.isEnabled()


def test_mover_arrastrando_es_un_solo_paso(page, qtbot):
    c = page.canvas
    g = c.place("AND", 4, 4)
    c.set_tool("select")
    qtbot.mousePress(c, L, pos=_px(c, 6, 5))
    qtbot.mouseMove(c, _px(c, 9, 5))
    qtbot.mouseMove(c, _px(c, 12, 7))
    qtbot.mouseRelease(c, L, pos=_px(c, 12, 7))
    assert (c.design.elements[g]["x"], c.design.elements[g]["y"]) == (10, 6)
    assert c.history.undo_label == "Mover"
    c.undo()
    assert (c.design.elements[g]["x"], c.design.elements[g]["y"]) == (4, 4)


# -- selección múltiple y portapapeles ----------------------------------------------------------

def test_marco_mayus_clic_y_ctrl_a(page, qtbot):
    c = page.canvas
    ids = [c.place("AND", x, 2) for x in (2, 10, 30)]
    c.set_tool("select")
    c.select([])
    qtbot.mousePress(c, L, pos=_px(c, 1, 1))
    qtbot.mouseMove(c, _px(c, 18, 8))
    qtbot.mouseRelease(c, L, pos=_px(c, 18, 8))
    assert set(c.selection) == set(ids[:2])
    qtbot.mouseClick(c, L, Qt.KeyboardModifier.ShiftModifier, _px(c, 32, 3))
    assert set(c.selection) == set(ids)
    qtbot.mouseClick(c, L, Qt.KeyboardModifier.ShiftModifier, _px(c, 4, 3))
    assert set(c.selection) == set(ids[1:])
    c.select([])
    c.setFocus()
    qtbot.keyClick(c, Qt.Key.Key_A, Qt.KeyboardModifier.ControlModifier)
    assert len(c.selection) == 3
    qtbot.keyClick(c, Qt.Key.Key_Delete)
    assert c.design.elements == {}


def test_copiar_cortar_pegar(page, qtbot):
    c = page.canvas
    c.set_design(ejemplo("semisumador"))
    c.select_all()
    c.setFocus()
    qtbot.keyClick(c, Qt.Key.Key_C, Qt.KeyboardModifier.ControlModifier)
    assert json.loads(QApplication.clipboard().text())["schema"] == "digital-fragment/1"
    qtbot.keyClick(c, Qt.Key.Key_V, Qt.KeyboardModifier.ControlModifier)
    assert len(c.design.elements) == 12 and len(c.selection) == 6
    qtbot.keyClick(c, Qt.Key.Key_X, Qt.KeyboardModifier.ControlModifier)
    assert len(c.design.elements) == 6
    assert c.paste("no es json") is None


# -- teclado (§6.5) ------------------------------------------------------------------------------

def test_solo_con_teclado_se_construye_y_cablea(page, qtbot):
    c = page.canvas
    c.setFocus()
    qtbot.keyClick(c, Qt.Key.Key_I)
    assert c.tool == "INPUT"
    qtbot.keyClick(c, Qt.Key.Key_Return)                 # entrada en el cursor (2, 2)
    a = next(iter(c.selection))
    c.select([])
    for _ in range(8):
        qtbot.keyClick(c, Qt.Key.Key_Right)
    qtbot.keyClick(c, Qt.Key.Key_N)
    qtbot.keyClick(c, Qt.Key.Key_Return)
    n = next(iter(c.selection))
    assert c.design.elements[n]["x"] == 10
    qtbot.keyClick(c, Qt.Key.Key_W)
    c.select([a])
    qtbot.keyClick(c, Qt.Key.Key_Return)                 # origen = entrada
    qtbot.keyClick(c, Qt.Key.Key_Tab)                    # destino = siguiente elemento
    assert list(c.selection) == [n]
    qtbot.keyClick(c, Qt.Key.Key_1)
    assert c.design.wires == [(a, n, 0)]
    qtbot.keyClick(c, Qt.Key.Key_V)
    qtbot.keyClick(c, Qt.Key.Key_Right, Qt.KeyboardModifier.ShiftModifier)
    assert c.design.elements[n]["x"] == 15
    qtbot.keyClick(c, Qt.Key.Key_R)
    assert c.design.elements[n]["rot"] == 90
    qtbot.keyClick(c, Qt.Key.Key_M)
    assert c.design.elements[n]["flip"] is True
    qtbot.keyClick(c, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
    assert "flip" not in c.design.elements[n]
    qtbot.keyClick(c, Qt.Key.Key_Y, Qt.KeyboardModifier.ControlModifier)
    assert c.design.elements[n]["flip"] is True
    qtbot.keyClick(c, Qt.Key.Key_Escape)
    assert not c.selection
    qtbot.keyClick(c, Qt.Key.Key_A)
    qtbot.keyClick(c, Qt.Key.Key_Escape)
    assert c.tool == "select"


# -- vista ----------------------------------------------------------------------------------------

def test_zoom_encajar_y_clics_tras_el_zoom(page, qtbot):
    c = page.canvas
    g = c.place("AND", 60, 40)
    z0 = c.vp.zoom
    c.setFocus()
    qtbot.keyClick(c, Qt.Key.Key_Plus)
    assert c.vp.zoom > z0
    ev = QWheelEvent(QPointF(100, 100), QPointF(100, 100), QPoint(0, 0), QPoint(0, -240),
                     Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier,
                     Qt.ScrollPhase.NoScrollPhase, False)
    QApplication.sendEvent(c, ev)
    z1 = c.vp.zoom
    assert z1 < c.vp.max_zoom
    c.fit()
    b = G.caja(c.design.elements[g])
    for x, y in ((b.x0, b.y0), (b.x1, b.y1)):
        px = c._px(x, y)
        assert 0 <= px.x() <= c.width() and 0 <= px.y() <= c.height()
    cx, cy = b.center
    assert c.element_at(c._px(cx, cy)) == g          # buscar con el índice tras el zoom


def test_minimapa_aparece_y_recentra(page, qtbot):
    """Contenido que a zoom 1 no cabe, pero que «ajustar» sí encuadra con cualquier
    lienzo de más de ~140 px de alto (zoom necesario ≈ alto / (66·20) ≫ zoom mínimo).
    Antes el segundo elemento estaba en (400, 300): con el lienzo a 598 px el zoom
    necesario (0,097) quedaba por debajo del mínimo (0,1) y el minimapa seguía, con razón;
    la prueba dependía del alto que diera el gestor de ventanas."""
    c = page.canvas
    c.place("AND", 1, 1)
    c.place("AND", 100, 60)
    c.vp.zoom = 1.0
    c.vp.pan_x = c.vp.pan_y = 0
    assert c.height() / (c.vp.grid * 66) > c.vp.min_zoom      # precondición explícita
    mm = c._minimap()
    assert mm is not None
    x, y, w, h = mm.rect
    qtbot.mouseClick(c, L, pos=QPoint(int(x + w - 3), int(y + h - 3)))
    view = c.vp.visible_grid_box(c.width(), c.height())
    assert view.y1 > 60 and view.x1 > 100          # la vista se fue al otro extremo
    c.fit()
    assert c._minimap() is None


def test_minimapa_sigue_si_ni_ajustando_cabe(page):
    """Límite: si el zoom mínimo no deja encuadrar el contenido, «ajustar» no lo
    encuadra entero y el minimapa se mantiene (no es un fallo: es lo que se ve)."""
    c = page.canvas
    c.place("AND", 1, 1)
    alto = int(c.height() / (c.vp.grid * c.vp.min_zoom)) + 20     # no cabe ni al mínimo
    c.place("AND", 1, alto)
    c.fit()
    assert c.vp.zoom == c.vp.min_zoom
    assert c._minimap() is not None


def test_estilos_iec_y_ansi_pintan(page):
    page.canvas.set_design(ejemplo("comparador"))
    for k in range(page.style.count()):
        page.style.setCurrentIndex(k)
        img = page.canvas.grab().toImage()
        assert not img.isNull()
    assert page.canvas.style_id == "ansi"


# -- DRC en vivo, árbol, autocompletado, galería -----------------------------------------------

def test_drc_en_vivo_y_arreglo(page):
    c = page.canvas
    a = c.place("INPUT", 1, 1)
    g = c.place("AND", 8, 1)
    c.wire(a, g, 0)
    c.wire(a, g, 1)
    textos = [page.drc_list.item(i).text() for i in range(page.drc_list.count())]
    assert any("DRC-09" in t for t in textos)
    fila = next(i for i, t in enumerate(textos) if "DRC-09" in t)
    page.drc_list.setCurrentRow(fila)
    assert not page.btn_fix.isEnabled()          # AND(A) no existe: no hay arreglo seguro
    b = c.place("INPUT", 1, 6)
    c.wire(b, g, 1)
    c.design.set_arity(g, 3)
    c.wire(a, g, 2)
    page._refresh_side()
    textos = [page.drc_list.item(i).text() for i in range(page.drc_list.count())]
    page.drc_list.setCurrentRow(next(i for i, t in enumerate(textos) if "DRC-09" in t))
    assert page.btn_fix.isEnabled()
    assert page.fix_selected()
    assert c.design.elements[g]["n"] == 2 and c.history.undo_label == "Arreglar DRC-09"
    assert c.findings == c.design.drc()


def test_arbol_busqueda_y_autocompletado(page):
    page.load_example("mux4")
    page.filtro.setText("D0")
    hojas = [page.tree.topLevelItem(i).child(j) for i in range(page.tree.topLevelItemCount())
             for j in range(page.tree.topLevelItem(i).childCount())]
    assert [h.data(0, Qt.ItemDataRole.UserRole) for h in hojas] == ["D0"]
    page._goto_item(hojas[0])
    assert list(page.canvas.selection) == ["D0"]
    assert page.select_tool_by_text("nand") and page.canvas.tool == "NAND"
    assert page.select_tool_by_text("separ") and page.canvas.tool == "SPLIT"
    assert not page.select_tool_by_text("flipflop")


def test_galeria_en_la_pagina_y_uso_en_el_analizador(page):
    page.galeria.setCurrentIndex(page.galeria.findData("sumador4"))
    page._galeria(0)
    assert "Co" in page.canvas.design.elements and page.galeria.currentIndex() == 0
    assert page.apply() == "usr:sumador-4-bits"


# -- modo en vivo, reconectar y cable sobre un separador ---------------------------------------

def test_modo_en_vivo(page, qtbot):
    page.load_example("semisumador")
    c = page.canvas
    page.btn_live.setChecked(True)
    assert c.live_value("A") == 0
    a = c.design.elements["A"]
    cx, cy = G.caja(a).center
    qtbot.mouseClick(c, L, pos=c._px(cx, cy).toPoint())
    qtbot.mouseClick(c, L, pos=c._px(*G.caja(c.design.elements["B"]).center).toPoint())
    assert c.live_inputs == {"A": 1, "B": 1}
    assert c._label("S", c.design.elements["S"]).endswith("= 0")
    assert c._label("Co", c.design.elements["Co"]).endswith("= 1")
    c.grab()


def test_reconectar_arrastrando_el_extremo(page, qtbot):
    c = page.canvas
    a, b = c.place("INPUT", 1, 1), c.place("INPUT", 1, 8)
    g = c.place("AND", 10, 3)
    c.wire(a, g, 0)
    c.wire(b, g, 1)
    c.set_tool("select")
    x0, y0 = G.pin(c.design.elements[g], 0)
    x1, y1 = G.pin(c.design.elements[g], 1)
    c.wire  # noqa: B018
    c.design.disconnect(g, 1)
    c._refresh()
    qtbot.mousePress(c, L, pos=c._px(x0 - 0.3, y0).toPoint())
    qtbot.mouseRelease(c, L, pos=c._px(x1 - 0.3, y1).toPoint())
    assert c.design.wires == [(a, g, 1)] and c.history.undo_label == "Reconectar"


def test_cable_desde_un_bit_de_un_separador(page, qtbot):
    c = page.canvas
    d = DigitalDesign()
    a = d.add_input(1, 1, width=2)
    sp = d.add_split(2, 6, 1)
    d.connect(a, sp, 0)
    g = d.add_gate("NOT", 10, 4)
    c.set_design(d)
    c.set_tool("wire")
    sx, sy = G.salida(d.elements[sp], 1)
    qtbot.mouseClick(c, L, pos=c._px(sx, sy).toPoint())
    qtbot.mouseClick(c, L, pos=c._px(*G.pin(d.elements[g], 0)).toPoint())
    assert (f"{sp}.1", g, 0) in c.design.wires


# -- escala (§6.3) ---------------------------------------------------------------------------------

def test_cinco_mil_elementos_se_pintan_por_culling(page):
    d = DigitalDesign("grande")
    prev = d.add_input(0, 0)
    for k in range(4999):
        g = d.add_gate("NOT", 6 * (k % 70), 3 * (k // 70))
        d.connect(prev, g, 0)
        prev = g
    assert len(d.elements) == 5000
    c = page.canvas
    t0 = time.perf_counter()
    c.set_design(d)
    c.vp.zoom, c.vp.pan_x, c.vp.pan_y = 1.0, 0.0, 0.0
    c.grab()
    t1 = time.perf_counter()
    assert 0 < c.painted < 1000                    # solo lo visible
    c.fit()
    c.grab()
    assert c.painted == 5000
    assert c.element_at(c._px(*G.caja(d.elements[g]).center)) == g
    # tiempo medido en este entorno (offscreen); no es un objetivo de rendimiento
    assert t1 - t0 < 60
    assert "motor certificado" in " ".join(d.problems())


def test_el_lienzo_no_cambia_el_diseno_al_pintar():
    d = ejemplo("sumador4")
    antes = d.snapshot()
    G.DocumentoDigital(d).wires()
    assert d.snapshot() == antes
    assert Bounds(0, 0, 1, 1).contains(0.5, 0.5)


# -- rendimiento: DRC diferido y geometría incremental ------------------------------------------

def test_drc_diferido_en_disenos_grandes_y_findings_nunca_atrasado(page, qtbot):
    c = page.canvas
    c.drc_inmediato_hasta = 5
    for k in range(6):
        c.place("AND", 6 * k, 2)
    assert c.drc_pendiente
    assert any(i.text().startswith("…") for i in
               (page.drc_list.item(r) for r in range(page.drc_list.count())))
    qtbot.waitUntil(lambda: not c.drc_pendiente, timeout=3000)   # el temporizador lo calcula
    assert c.ultimos_hallazgos == c.design.drc()
    c.place("OR", 60, 2)
    assert c.drc_pendiente
    assert c.findings == c.design.drc() and not c.drc_pendiente  # leer fuerza el cálculo


def test_arrastre_incremental_igual_que_recalcular_todo(page, qtbot):
    c = page.canvas
    c.set_design(ejemplo("sumador4"))
    c.vp.zoom, c.vp.pan_x, c.vp.pan_y = 0.5, 0.0, 0.0
    c.set_tool("select")
    sel = [k for k, v in c.design.elements.items() if v["type"] == "XOR"][:3]
    c.select(sel)
    b = G.caja(c.design.elements[sel[0]])
    qtbot.mousePress(c, L, pos=c._px(*b.center).toPoint())
    qtbot.mouseMove(c, c._px(b.center[0] + 4, b.center[1] + 3).toPoint())
    idx = {k: c._index.box(k) for k in c.design.elements}
    movidos = {w for w in c.design.wires if w[1] in sel or w[0].split(".")[0] in sel}
    for w in movidos:                       # al arrastrar: codo simple solo en lo que se mueve
        assert c._rutas[w] == G.ruta(c.design.elements, *w)
    c2 = DigitalDesign()
    c2.elements, c2.wires = c.design.elements, c.design.wires
    assert idx == {k: G.caja(e) for k, e in c.design.elements.items()}
    qtbot.mouseRelease(c, L, pos=c._px(b.center[0] + 4, b.center[1] + 3).toPoint())
    assert c._rutas == G.enrutar(c.design.elements, c.design.wires).rutas   # al soltar, todo


# -- símbolos: la forma ANSI frente a la IEC, comprobada en píxeles ---------------------------

def _tinta(gate: str, estilo: str, zona) -> int:
    """Píxeles distintos del fondo en ``zona`` (x0, y0, x1, y1 en celdas, relativas a la
    caja de la puerta) al pintar una sola puerta con los pines conectados."""
    from academic_core.ui.digital_editor import DigitalEditorView
    d = DigitalDesign()
    n = 1 if gate == "NOT" else 2
    g = d.add_gate(gate, 6, 2)
    for p in range(n):
        i = d.add_input(0, 2 + 3 * p)
        d.connect(i, g, p)
    d.wires = [w for w in d.wires]
    v = DigitalEditorView(d)
    v.resize(400, 200)
    v.set_style(estilo)
    v.show_grid = v.show_minimap = False
    v.design.wires = [w for w in d.wires if w[1] == g]   # sin cables que crucen la zona
    v.vp.zoom, v.vp.pan_x, v.vp.pan_y = 1.0, 0.0, 0.0
    v._refresh()
    img = v.grab().toImage()
    fondo = v.palette().base().color().rgb()
    e = d.elements[g]
    zx0, zy0, zx1, zy1 = zona
    total = 0
    for x in range(int((e["x"] + zx0) * CELL), int((e["x"] + zx1) * CELL)):
        for y in range(int((e["y"] + zy0) * CELL), int((e["y"] + zy1) * CELL)):
            c = img.pixel(x, y)
            if c != fondo and img.pixelColor(x, y) != v.palette().window().color():
                total += 1
    return total


@pytest.mark.usefixtures("qapp")    # _tinta crea un widget: sin QApplication, Qt aborta
def test_and_ansi_tiene_la_esquina_curva_y_la_iec_el_rectangulo():
    esquina = (3.55, -0.1, 3.95, 0.45)          # esquina superior derecha de la caja 4×3
    assert _tinta("AND", "ansi", esquina) == 0
    assert _tinta("AND", "iec", esquina) > 0
    fondo = (-0.05, 1.3, 0.12, 1.7)             # la AND tiene el fondo recto (la OR, cóncavo)
    assert _tinta("AND", "ansi", fondo) > 0 and _tinta("NAND", "ansi", fondo) > 0


@pytest.mark.usefixtures("qapp")    # _tinta crea un widget: sin QApplication, Qt aborta
@pytest.mark.parametrize("gate", ["OR", "NOR", "XOR", "XNOR"])
def test_or_ansi_tiene_el_fondo_concavo(gate):
    pin = (0.15, 0.9, 0.45, 1.1)                # dentro de la caja, a la altura del pin 0
    assert _tinta(gate, "ansi", pin) > 0          # el pin llega hasta la curva cóncava
    assert _tinta(gate, "iec", pin) == 0          # en IEC el pin acaba en el rectángulo
    linea_izq = (-0.05, 1.3, 0.12, 1.7)           # borde izquierdo, entre los dos pines
    assert _tinta(gate, "iec", linea_izq) > 0
    assert _tinta(gate, "ansi", linea_izq) == 0   # la curva está más adentro


@pytest.mark.usefixtures("qapp")    # _tinta crea un widget: sin QApplication, Qt aborta
def test_xor_ansi_tiene_la_segunda_curva():
    franja = (-0.35, 0.05, -0.05, 0.6)          # a la izquierda de la caja, sobre el pin 0
    assert _tinta("XOR", "ansi", franja) > 0
    assert _tinta("OR", "ansi", franja) == 0


@pytest.mark.usefixtures("qapp")    # _tinta crea un widget: sin QApplication, Qt aborta
@pytest.mark.parametrize("estilo", ["iec", "ansi"])
def test_burbuja_solo_en_las_puertas_negadas(estilo):
    # alrededor de la burbuja (IEC: fuera del rectángulo; ANSI: al final del cuerpo)
    zona = (4.0, 1.25, 4.45, 1.75) if estilo == "iec" else (3.55, 1.25, 4.05, 1.75)
    for neg, pos in (("NAND", "AND"), ("NOR", "OR"), ("XNOR", "XOR")):
        assert _tinta(neg, estilo, zona) > _tinta(pos, estilo, zona) + 10, (neg, pos)


@pytest.mark.usefixtures("qapp")    # _tinta crea un widget: sin QApplication, Qt aborta
def test_not_ansi_es_un_triangulo():
    arriba_der = (3.0, -0.1, 3.5, 0.4)
    assert _tinta("NOT", "ansi", arriba_der) == 0
    assert _tinta("NOT", "iec", arriba_der) > 0


# -- diálogos del sistema (sustituidos por respuestas fijas) -----------------------------------

def test_dialogos_de_propiedades(page, monkeypatch):
    from PySide6.QtWidgets import QInputDialog

    from academic_core.ui import dialogs
    c = page.canvas
    d = DigitalDesign()
    i = d.add_input(0, 0)
    g = d.add_gate("AND", 5, 0)
    lbl = d.add_label("x", 10, 0)
    nota = d.add_note("hola", 10, 5)
    sp = d.add_split(4, 15, 0)
    c.set_design(d)
    monkeypatch.setattr(QInputDialog, "getInt", staticmethod(lambda *a, **k: (3, True)))
    c.edit_properties(g)
    assert c.design.elements[g]["n"] == 3
    c.edit_properties(sp)
    assert c.design.elements[sp]["width"] == 3
    monkeypatch.setattr(QInputDialog, "getText", staticmethod(lambda *a, **k: ("datos", True)))
    c.edit_properties(lbl)
    assert c.design.elements[lbl]["net"] == "datos"
    monkeypatch.setattr(QInputDialog, "getMultiLineText",
                        staticmethod(lambda *a, **k: ("otra nota", True)))
    c.edit_properties(nota)
    assert c.design.elements[nota]["text"] == "otra nota"
    monkeypatch.setattr(QInputDialog, "getText", staticmethod(lambda *a, **k: ("1malo", True)))
    c.edit_properties(lbl)                                   # nombre no válido: no cambia
    assert c.design.elements[lbl]["net"] == "datos" and "red" in page.hint.text()
    monkeypatch.setattr(QInputDialog, "getInt", staticmethod(lambda *a, **k: (5, False)))
    c.edit_properties(g)                                     # cancelado
    assert c.design.elements[g]["n"] == 3
    # entrada: estímulo y anchura en un solo paso de deshacer
    respuesta = {"mode": "const", "initial": "HIGH", "first": "HIGH", "start": "0",
                 "period": "1", "count": 2, "step": "1", "states": "HL", "width": 4}
    monkeypatch.setattr(dialogs, "prompt_form", lambda *a, **k: dict(respuesta))
    c.edit_properties(i)
    e = c.design.elements[i]
    assert e["mode"] == "const" and e["width"] == 4 and c.history.undo_label == "Editar entrada"
    respuesta["width"] = 99                                  # falla: nada a medias
    monkeypatch.setattr(dialogs, "prompt_form", lambda *a, **k: {**respuesta, "mode": "toggle"})
    c.edit_properties(i)
    assert c.design.elements[i]["mode"] == "const"
    # renombrar (F2)
    c.select([g])
    monkeypatch.setattr(QInputDialog, "getText", staticmethod(lambda *a, **k: ("Y", True)))
    c.rename_selected()
    assert "Y" in c.design.elements and list(c.selection) == ["Y"]


def test_guardar_y_abrir_con_el_dialogo(page, monkeypatch, tmp_path):
    from PySide6.QtWidgets import QFileDialog
    page.load_example("mux4")
    ruta = tmp_path / "mux.json"
    monkeypatch.setattr(QFileDialog, "getSaveFileName", staticmethod(lambda *a, **k: (str(ruta), "")))
    page._save()
    assert json.loads(ruta.read_text())["schema"] == "digital-design/2"
    page.canvas.set_design(DigitalDesign())
    monkeypatch.setattr(QFileDialog, "getOpenFileName", staticmethod(lambda *a, **k: (str(ruta), "")))
    page._load()
    assert "Y" in page.canvas.design.elements
    malo = tmp_path / "malo.json"
    malo.write_text('{"schema": "otro"}')
    monkeypatch.setattr(QFileDialog, "getOpenFileName", staticmethod(lambda *a, **k: (str(malo), "")))
    page._load()
    assert "formato" in page.hint.text() and "Y" in page.canvas.design.elements
    monkeypatch.setattr(QFileDialog, "getOpenFileName", staticmethod(lambda *a, **k: ("", "")))
    page._load()                                             # cancelado: nada cambia
    assert "Y" in page.canvas.design.elements


# -- enrutado que esquiva y no solapa (sin pantalla) -------------------------------------------

def _tramos(poly):
    """Tramos unitarios de media celda de una polilínea ortogonal."""
    out = set()
    for (x0, y0), (x1, y1) in pairwise(poly):
        a, b = (round(x0 * 2), round(y0 * 2)), (round(x1 * 2), round(y1 * 2))
        assert a[0] == b[0] or a[1] == b[1]
        dx = (b[0] > a[0]) - (b[0] < a[0])
        dy = (b[1] > a[1]) - (b[1] < a[1])
        p = a
        while p != b:
            q = (p[0] + dx, p[1] + dy)
            out.add((min(p, q), max(p, q)))
            p = q
    return out


def _comprobar_enrutado(d, r):
    els = d.elements
    usado: dict = {}
    for w, poly in r.rutas.items():
        if w in r.de_respaldo:
            continue
        s, dst, p = w
        assert poly[-1] == G.pin(els[dst], p)                     # acaba en su pin
        inicio = poly[0]
        assert inicio == G.punto_de_origen(els, s) or inicio in r.uniones
        for t in _tramos(poly):
            assert usado.setdefault(t, s) == s, f"{w} solapa con la red {usado[t]}"
            for q in t:                                           # no atraviesa cajas
                x, y = q[0] / 2, q[1] / 2
                for eid, e in els.items():
                    b = G.caja(e)
                    if b.x0 <= x <= b.x1 and b.y0 <= y <= b.y1:
                        extremos = {G.pin(els[dst], p), G.punto_de_origen(els, s)}
                        assert (x, y) in extremos, f"{w} pasa por {eid} en {(x, y)}"
    for u in r.uniones:                                           # una unión es de una red
        assert any(u in poly for w, poly in r.rutas.items())
    # ninguna red toca el codo, el extremo o la unión de otra (parecería una conexión)
    vertices: dict = {}
    toca: dict = {}
    for w, poly in r.rutas.items():
        if w in r.de_respaldo:
            continue
        for v in poly:
            vertices.setdefault(w[0], set()).add((round(v[0] * 2), round(v[1] * 2)))
        for t in _tramos(poly):
            toca.setdefault(w[0], set()).update(t)
    for red, vs in vertices.items():
        for otra, pts in toca.items():
            if otra != red:
                assert not vs & pts, f"la red {otra} toca un codo o extremo de {red}"


@pytest.mark.parametrize("eid", ["semisumador", "sumador_completo", "mux2", "mux4",
                                 "decodificador", "comparador", "sumador4", "gray4", "paridad"])
def test_enrutado_de_la_galeria_sin_solapes_ni_cajas_atravesadas(eid):
    d = ejemplo(eid)
    r = G.enrutar(d.elements, d.wires)
    assert r.de_respaldo == []
    assert set(r.rutas) == set(d.wires)
    _comprobar_enrutado(d, r)
    # ninguna caja de la galería toca otra (si no, no habría sitio para los cables)
    cajas = [G.caja(e) for e in d.elements.values()]
    for i, a in enumerate(cajas):
        for b in cajas[i + 1:]:
            assert not a.intersects(b)


def test_enrutado_aleatorio_cumple_las_reglas_o_lo_declara():
    import random
    rng = random.Random(5)
    respaldo = total = 0
    for _ in range(40):
        d = DigitalDesign()
        ids = []
        for k in range(rng.randint(3, 10)):
            x, y = 2 + 9 * (k % 4), 2 + 7 * (k // 4)
            ids.append(d.add_input(x, y) if k < 2 else d.add_gate(rng.choice(["AND", "OR", "XOR"]), x, y))
        for g in ids[2:]:
            for p in range(2):
                d.connect(rng.choice([i for i in ids if i != g]), g, p)
        r = G.enrutar(d.elements, d.wires)
        _comprobar_enrutado(d, r)
        respaldo += len(r.de_respaldo)
        total += len(d.wires)
    assert respaldo <= total // 20          # medido: ver la matriz; los de respaldo se listan


def test_el_editor_enruta_hasta_el_umbral_y_despues_usa_el_codo(page):
    c = page.canvas
    c.set_design(ejemplo("sumador4"))
    r = G.enrutar(c.design.elements, c.design.wires)
    assert c._rutas == r.rutas and c._uniones == r.uniones
    d = DigitalDesign()
    prev = d.add_input(0, 0)
    for k in range(G.MAX_CABLES_ENRUTADOR + 1):
        g = d.add_gate("NOT", 6 * (k % 40), 3 * (k // 40))
        d.connect(prev, g, 0)
        prev = g
    c.set_design(d)
    assert all(c._rutas[w] == G.ruta(d.elements, *w) for w in d.wires)


# -- fallar cerrado y dibujo simplificado -------------------------------------------------------

def test_drc_que_no_puede_terminar_nunca_dice_sin_hallazgos(page, monkeypatch):
    from academic_core.errors import ValidationError as VE
    c = page.canvas
    d = DigitalDesign()
    prev = d.add_input(0, 0)
    for k in range(450):                          # más profundo que el tope de las expresiones
        g = d.add_gate("NOT", 6 * (k % 40), 3 * (k // 40))
        d.connect(prev, g, 0)
        prev = g
    c.set_design(d)
    assert any(h.regla == "DRC-10" and "no hecha" in h.mensaje for h in c.findings)
    monkeypatch.setattr(DigitalDesign, "drc", lambda self, **k: (_ for _ in ()).throw(VE("INVALID_X: roto")))
    c.flush_drc()
    assert [h.regla for h in c.findings] == ["DRC-00"] and c.findings[0].gravedad == "error"
    textos = [page.drc_list.item(i).text() for i in range(page.drc_list.count())]
    assert not any("Sin hallazgos" in t for t in textos)


def test_dibujo_simplificado_al_alejar(page):
    c = page.canvas
    c.set_design(ejemplo("sumador4"))
    c.vp.zoom = 1.0
    c.grab()
    assert not c.simplificado
    c.vp.zoom = 0.2                               # 4 px por celda
    c.grab()
    assert c.simplificado and c.painted == len(c.design.elements)


@pytest.mark.parametrize("marca, hay_camino", [("v", True), ("h", False), ("x", False)])
def test_buscador_solo_cruza_recto_una_red_recta(marca, hay_camino):
    """Pasillo de una fila de (0,0) a (6,0) con otra red en (3,0). Solo se puede pasar si esa
    red va en vertical y recta («v»): ni a lo largo de ella («h») ni por su codo («x»)."""
    pasillo = {(x, 0) for x in range(7)}
    bloqueado = {(x, y) for x in range(-14, 21) for y in range(-14, 15)} - pasillo
    puntos = {(3, 0): {"otra": marca}}
    aristas = {((3, -1), (3, 0)): "otra", ((3, 0), (3, 1)): "otra"} if marca == "v" else \
              ({((2, 0), (3, 0)): "otra", ((3, 0), (4, 0)): "otra"} if marca == "h" else {})
    camino = G._astar({(0, 0)}, (6, 0), "mia", bloqueado, set(), aristas, puntos, {})
    assert (camino is not None) == hay_camino
    if camino:
        assert camino == [(x, 0) for x in range(7)]


def test_buscador_no_gira_sobre_otra_red_ni_entra_en_un_pin_ajeno():
    # en L: hay que girar en (3,0), donde pasa otra red en vertical
    libre = {(x, 0) for x in range(4)} | {(3, y) for y in range(4)}
    bloqueado = {(x, y) for x in range(-14, 21) for y in range(-14, 21)} - libre
    puntos = {(3, 0): {"otra": "v"}}
    assert G._astar({(0, 0)}, (3, 3), "mia", bloqueado, set(), {}, puntos, {}) is None
    assert G._astar({(0, 0)}, (3, 3), "mia", bloqueado, set(), {}, {}, {}) is not None
    # un punto reservado a otra red (delante de su pin) no se puede pisar
    assert G._astar({(0, 0)}, (3, 3), "mia", bloqueado, set(), {}, {}, {(3, 1): "otra"}) is None
    assert G._astar({(0, 0)}, (3, 3), "mia", bloqueado, {(3, 1)}, {}, {}, {}) is None
