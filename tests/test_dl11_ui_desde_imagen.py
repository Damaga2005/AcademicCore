# SPDX-License-Identifier: MIT
"""DL-11 §13.4: pestaña «Desde imagen» (offscreen).

Lo que se comprueba:

- una imagen exportada por la app (diseño incrustado) vuelve al editor **exacta**, sin OCR;
- la lectura va en un hilo: el botón «Cancelar» la detiene (Tesseract falso que duerme) y
  la pestaña queda usable; si falta Tesseract, lo dice;
- el borrador lleva el rótulo «Reconocido automáticamente — revisa»; las dudas y avisos
  salen con el color de aviso del tema; lo que se confirma es **lo que queda escrito**
  tras corregirlo (no lo que leyó el OCR);
- comparar con el enunciado da ✔ o el contraejemplo;
- confirmar manda la expresión al Álgebra, la función a Karnaugh o el circuito de la tabla
  al editor, y en el panel real cambia de pestaña.

Las de OCR real se saltan sin OpenCV/Tesseract, salvo ``ACADEMICCORE_EXIGIR_EXTERNOS`` con
``tesseract``.
"""
from __future__ import annotations

import os
import random
import stat
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))

from academic_core.application import digital_lectura_imagen as LI
from academic_core.application import digital_marca_imagen as M
from academic_core.application.digital_design import DigitalDesign
from academic_core.domain.digital import lectura as L
from academic_core.domain.digital.boolean import parse_expr
from academic_core.ui.digital_desde_imagen_view import DigitalDesdeImagenView
from academic_core.ui.theme import current_tokens

EXIGIDO = "tesseract" in os.environ.get("ACADEMICCORE_EXIGIR_EXTERNOS", "").split(",")


@pytest.fixture
def vista(qtbot):
    v = DigitalDesdeImagenView()
    qtbot.addWidget(v)
    v.expr_enviadas, v.k_enviadas, v.disenos = [], [], []
    v.enviar_expr.connect(v.expr_enviadas.append)
    v.enviar_karnaugh.connect(v.k_enviadas.append)
    v.abrir_en_editor.connect(v.disenos.append)
    return v


def _leer(v, qtbot, timeout=60_000):
    with qtbot.waitSignal(v.lectura_terminada, timeout=timeout):
        v.leer()


def _diseno():
    d = DigitalDesign("desde-imagen")
    a, b = d.add_input(), d.add_input()
    g = d.add_gate("NAND")
    d.connect(a, g, 0)
    d.connect(b, g, 1)
    d.connect(g, d.add_output(), 0)
    return d


def _png_minimo() -> bytes:
    import struct
    import zlib
    ihdr = struct.pack(">IIBBBBB", 1, 1, 8, 0, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + M._trozo(b"IHDR", ihdr)
            + M._trozo(b"IDAT", zlib.compress(b"\x00\xff")) + M._trozo(b"IEND", b""))


# -- opción E: sin OCR -------------------------------------------------------------------------

def test_imagen_de_la_app_vuelve_exacta_al_editor(vista, qtbot):
    d = _diseno()
    vista.cargar_datos(M.incrustar_png(_png_minimo(), d), "esquema.png")
    assert vista.btn_leer.isEnabled() and not vista.btn_editor.isEnabled()
    _leer(vista, qtbot)
    assert "✔" in vista.estado.text() and "PNG" in vista.estado.text()
    assert vista.btn_editor.isEnabled() and not vista.btn_algebra.isEnabled()
    r = vista.confirmar_editor()
    assert vista.disenos == [r] and r.to_json() == d.to_json()


def test_marca_danada_no_va_al_editor(vista, qtbot):
    png = bytearray(M.incrustar_png(_png_minimo(), _diseno()))
    i = png.index(b"NAND")
    png[i:i + 4] = b"XXXX"                          # rompe el CRC del trozo
    vista.cargar_datos(bytes(png))
    _leer(vista, qtbot)
    assert vista.estado.text().startswith("✘") and "dañado" in vista.estado.text()
    assert vista.confirmar_editor() is None and vista.disenos == []


# -- borradores (inyectados: sin OCR) ----------------------------------------------------------

def _borrador_expr(glifos_texto: str, conf=95):
    gl = [L.Glifo(c, 20 * i, 50, 20 * i + 14, 80, conf) for i, c in enumerate(glifos_texto)]
    return LI.BorradorExpresion(L.leer_expresion(gl), "0" * 64)


def test_se_confirma_lo_corregido_no_lo_leido(vista):
    vista._datos = b"x"
    vista._leido(_borrador_expr("F=A+H", conf=40))      # «H» dudosa: el OCR leyó mal «B»
    assert LI.ESTADO in vista.estado.text() and "dudas" in vista.estado.text()
    assert current_tokens().warning_bg.lower() in vista.notas.toHtml().lower()
    assert vista.expr.text() == "F=A+H"
    vista.expr.setText("F = A + B'")                    # la persona lo corrige
    assert vista.confirmar_algebra() is not None
    assert parse_expr(vista.expr_enviadas[-1]) == parse_expr("A + B'")
    vista.confirmar_karnaugh()
    assert parse_expr(vista.k_enviadas[-1]) == parse_expr("A + B'")
    # una expresión no va al editor: se dice por qué y no se manda nada
    assert vista.confirmar_editor() is None and vista.disenos == []


def test_lectura_fallida_y_cadena_que_no_cuadra(vista):
    vista._datos = b"x"
    vista._leido(_borrador_expr("A+¥"))
    assert "no se ha podido leer" in vista.estado.text()
    assert "✘" in vista.notas.toPlainText()
    assert vista.confirmar_algebra() is None and vista.expr_enviadas == []   # «¥» no vale
    vista.expr.setText("F = A + B = A*B")
    assert vista.confirmar_algebra() is None and "tramo 2" in vista.estado.text()
    vista.expr.setText("F = A + B = B + A")
    assert vista.confirmar_algebra() is not None


def test_comparar_con_el_enunciado(vista):
    vista._datos = b"x"
    vista._leido(_borrador_expr("F=A*B'"))
    vista.enunciado.setText("(A' + B)'")
    assert vista.comparar().equivalentes and "✔" in vista.comparacion.text()
    vista.enunciado.setText("F(A,B) = Σm(1)")
    r = vista.comparar()
    assert r.equivalentes is False and "✘" in vista.comparacion.text()
    assert "A=" in vista.comparacion.text()
    vista.enunciado.setText("")
    assert vista.comparar() is None and "enunciado" in vista.comparacion.text()


def _borrador_tabla():
    filas = [["A", "B", "F"], ["1", "1", "1"], ["0", "0", "0"], ["0", "1", "X"], ["1", "0", "1"]]
    lec = L.leer_tabla([[L.Celda(t) for t in f] for f in filas])
    return LI.BorradorTabla(lec, tuple(tuple(f) for f in filas), "0" * 64)


def test_tabla_editada_a_karnaugh_y_al_editor(vista):
    vista._datos = b"x"
    vista._leido(_borrador_tabla())
    assert vista.pila.currentWidget() is vista.tabla
    # se muestra la tabla interpretada en el orden de la imagen
    assert [vista.tabla.item(1, k).text() for k in range(3)] == ["1", "1", "1"]
    assert vista.confirmar_karnaugh() == "F(A,B) = Σm(2,3) + d(1)"
    vista.tabla.item(2, 2).setText("1")              # la persona corrige la fila 00 → 1
    assert vista.confirmar_karnaugh() == "F(A,B) = Σm(0,2,3) + d(1)"
    d = vista.confirmar_editor()
    t = d.tabla_de_verdad()
    o = t.outputs[0]
    for a in (0, 1):
        for b in (0, 1):
            i = 2 * a + b
            if i != 1:                               # la indiferente puede valer cualquier cosa
                x = {t.variables[0]: a, t.variables[1]: b}
                assert d.evaluar(x)[o] == int(i in (0, 2, 3))
    vista.tabla.item(3, 0).setText("7")              # algo que no es 0/1/X
    assert vista.confirmar_karnaugh() is None and "✘" in vista.estado.text()


def test_tabla_de_varias_salidas_elige_la_salida(vista):
    filas = [["A", "F", "G"], ["0", "1", "0"], ["1", "0", "0"]]
    lec = L.leer_tabla([[L.Celda(t) for t in f] for f in filas])
    vista._datos = b"x"
    vista._leido(LI.BorradorTabla(lec, tuple(tuple(f) for f in filas), "0" * 64))
    assert vista.salida.isVisibleTo(vista) and vista.salida.count() == 2
    vista.salida.setCurrentText("G")
    assert vista.confirmar_karnaugh() == "G(A) = Σm()"
    vista.salida.setCurrentText("F")
    assert vista.confirmar_algebra() == "F(A) = Σm(0)"


# -- hilo, cancelación y dependencias ---------------------------------------------------------

def _falso_tesseract(tmp_path, cuerpo):
    if os.name == "nt":
        ruta = tmp_path / "tesseract.cmd"
        segs = cuerpo.strip().split()[1] if cuerpo.strip().startswith("sleep ") else "0"
        ruta.write_text(
            "@echo off\r\n"
            'if "%~1"=="--list-langs" (echo List& echo eng& exit /b 0)\r\n'
            f'"{sys.executable}" -c "import time; time.sleep({segs})"\r\n',
            encoding="utf-8",
        )
        return str(ruta)
    ruta = tmp_path / "tesseract"
    ruta.write_text('#!/bin/sh\nif [ "$1" = "--list-langs" ]; then printf "List\\neng\\n"; '
                    "exit 0; fi\n" + cuerpo + "\n")
    ruta.chmod(ruta.stat().st_mode | stat.S_IEXEC)
    return str(ruta)


def _png_con_texto() -> bytes:
    pytest.importorskip("cv2")
    from PIL import Image, ImageDraw
    im = Image.new("L", (120, 50), 255)
    ImageDraw.Draw(im).rectangle([20, 15, 30, 35], fill=0)
    import io
    b = io.BytesIO()
    im.save(b, "PNG")
    return b.getvalue()


def test_cancelar_la_lectura(vista, qtbot, tmp_path, monkeypatch):
    monkeypatch.setenv("ACADEMICCORE_TESSERACT", _falso_tesseract(tmp_path, "sleep 30"))
    vista.cargar_datos(_png_con_texto())
    with qtbot.waitSignal(vista.lectura_terminada, timeout=15_000):
        vista.leer()
        assert vista.btn_cancelar.isEnabled() and not vista.btn_leer.isEnabled()
        assert not vista.btn_abrir.isEnabled()
        qtbot.wait(300)
        vista.cancelar()
    assert vista.estado.text() == "Lectura cancelada."
    assert vista.btn_leer.isEnabled() and not vista.btn_cancelar.isEnabled()


def test_sin_tesseract_lo_dice(qtbot, tmp_path, monkeypatch):
    monkeypatch.setenv("ACADEMICCORE_TESSERACT", str(tmp_path / "no-existe"))
    v = DigitalDesdeImagenView()
    qtbot.addWidget(v)
    assert "Tesseract" in v.dependencias.text() and "exportadas por esta app" in v.dependencias.text()
    v.cargar_datos(_png_minimo())
    _leer(v, qtbot)
    assert v.estado.text().startswith("✘") and "Tesseract" in v.estado.text()
    # la marca sí se lee sin OCR
    v.cargar_datos(M.incrustar_png(_png_minimo(), _diseno()))
    _leer(v, qtbot)
    assert "✔" in v.estado.text()


# -- OCR real ----------------------------------------------------------------------------------

def _fuente_sans() -> str:
    cands = ["/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]
    try:
        import matplotlib
        cands.append(str(Path(matplotlib.__file__).parent / "mpl-data" / "fonts" / "ttf" / "DejaVuSans.ttf"))
    except Exception:
        pass
    cands.append("C:/Windows/Fonts/arial.ttf")
    return next((c for c in cands if os.path.isfile(c)), cands[0])


def _vision_o_salta():
    falta = LI.falta()
    try:
        import PIL  # noqa: F401
    except ImportError:
        falta.append("Pillow")
    if not os.path.isfile(_fuente_sans()):
        falta.append("fuente sans")
    if falta:
        if EXIGIDO:
            pytest.fail("; ".join(falta))
        pytest.skip("; ".join(falta))


def test_de_la_imagen_al_algebra_con_ocr_real(vista, qtbot):
    _vision_o_salta()
    from test_dl11_lectura import _al_azar, _maqueta
    from test_dl11_vision import _expresion
    rng = random.Random(7)
    e = _al_azar(rng, 2)
    chars, barras, texto = _maqueta(e)
    vista.cargar_datos(_expresion(chars, barras, _fuente_sans()))
    vista.tipo.setCurrentIndex(vista.tipo.findData("expresion"))
    _leer(vista, qtbot)
    r = vista._resultado
    assert isinstance(r, LI.BorradorExpresion)
    if r.lectura.expr == parse_expr(texto):
        vista.confirmar_algebra()
        assert parse_expr(vista.expr_enviadas[-1]) == parse_expr(texto)
    else:                                          # mal leída: tiene que salir marcada
        assert r.lectura.revisar


def test_la_pestana_esta_en_el_panel(qtbot, tmp_path):
    from test_ux_engineering import _core

    from academic_core.ui.logic_analyzer import LogicAnalyzerPanel
    p = LogicAnalyzerPanel(_core(tmp_path))
    qtbot.addWidget(p)
    assert "Desde imagen" in [p.tabs.tabText(i) for i in range(p.tabs.count())]
    v = p.desde_imagen
    v._datos = b"x"
    v._leido(_borrador_expr("F=A*B"))
    v.confirmar_algebra()
    assert p.tabs.currentWidget() is p.algebra and parse_expr(p.algebra.entrada.text()) == \
        parse_expr("A*B")
    v._leido(_borrador_tabla())
    v.confirmar_karnaugh()
    assert p.tabs.currentWidget() is p.karnaugh
    assert p.karnaugh.entrada.text() == "F(A,B) = Σm(2,3) + d(1)" and p.karnaugh.vista is not None
    v.confirmar_editor()
    assert p.tabs.currentWidget() is p.editor
    d = _diseno()
    v._leido(M.DisenoIncrustado(d, "0" * 64, "svg"))
    v.confirmar_editor()
    assert p.editor.canvas.design.to_json() == d.to_json()


# -- preparar la imagen y superposición (§13.4 pasos 2 y 3) -----------------------------------

def _png_gris(gris) -> bytes:
    import io

    from PIL import Image
    b = io.BytesIO()
    Image.fromarray(gris).save(b, "PNG")
    return b.getvalue()


def test_recortar_aplicar_y_deshacer(vista, qtbot):
    _vision_o_salta()
    import numpy as np
    g = np.full((100, 200), 255, np.uint8)
    g[40:60, 50:150] = 0
    vista.cargar_datos(_png_gris(g), "x.png")
    assert vista.btn_recortar.isEnabled() and not vista.btn_aplicar.isEnabled()
    assert not vista.btn_deshacer.isEnabled()
    vista.seleccionar_recorte(40, 30, 160, 70)
    assert vista.btn_aplicar.isEnabled()
    assert vista.aplicar() and "Recortada" in vista.estado.text()
    assert (vista.imagen.imagen.width(), vista.imagen.imagen.height()) == (120, 40)
    assert vista.btn_deshacer.isEnabled() and vista.imagen.modo is None
    vista.seleccionar_recorte(0, 0, 2, 2)                       # demasiado pequeño
    assert not vista.aplicar() and "✘" in vista.estado.text()
    assert vista.deshacer()
    assert (vista.imagen.imagen.width(), vista.imagen.imagen.height()) == (200, 100)
    assert not vista.deshacer() and not vista.btn_deshacer.isEnabled()
    # cargar otra imagen vacía la pila de deshacer
    vista.seleccionar_recorte(40, 30, 160, 70)
    vista.aplicar()
    vista.cargar_datos(_png_gris(g))
    assert not vista.btn_deshacer.isEnabled()


def test_arrastrar_con_el_raton_da_el_recorte_en_pixeles_de_la_imagen(vista, qtbot):
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtGui import QImage
    from PySide6.QtTest import QTest
    lienzo = vista.imagen
    lienzo.resize(400, 200)
    lienzo.poner_imagen(QImage(200, 100, QImage.Format.Format_Grayscale8))
    # imagen 200×100 en 400×200: escala 2 sin márgenes
    assert lienzo.a_imagen(100, 50) == (50, 25) and lienzo.a_imagen(-30, 900) == (0, 100)
    vista._datos = b"x"
    vista.btn_recortar.setChecked(True)
    QTest.mousePress(lienzo, Qt.MouseButton.LeftButton, pos=QPoint(20, 40))
    QTest.mouseMove(lienzo, QPoint(300, 160))
    QTest.mouseRelease(lienzo, Qt.MouseButton.LeftButton, pos=QPoint(300, 160))
    assert lienzo.recorte == (10, 20, 150, 80)
    vista.btn_esquinas.setChecked(True)                          # cambia de modo
    assert not vista.btn_recortar.isChecked() and lienzo.recorte is None
    for x, y in ((10, 10), (390, 10), (390, 190), (10, 190), (200, 100)):
        QTest.mouseClick(lienzo, Qt.MouseButton.LeftButton, pos=QPoint(x, y))
    assert lienzo.esquinas == [(100, 50)]                        # el quinto empieza de nuevo
    lienzo.grab()                                                # pinta sin errores


def test_esquinas_propuestas_y_perspectiva(vista, qtbot):
    _vision_o_salta()
    import numpy as np
    fondo = np.full((300, 400), 70, np.uint8)
    import cv2
    hoja = np.array([[60, 40], [340, 70], [320, 260], [80, 240]], np.int32)
    cv2.fillConvexPoly(fondo, hoja, 245)
    vista.cargar_datos(_png_gris(fondo))
    pts = vista.proponer_esquinas()
    assert pts is not None and vista.btn_esquinas.isChecked() and vista.btn_aplicar.isEnabled()
    for p in hoja:
        assert min(np.hypot(p[0] - x, p[1] - y) for x, y in pts) <= 6
    assert vista.aplicar() and "Perspectiva" in vista.estado.text()
    vista.deshacer()
    vista.poner_esquinas([(0, 0), (10, 0), (20, 0), (30, 0)])    # en línea: no vale
    assert not vista.aplicar() and "✘" in vista.estado.text()
    vista.cargar_datos(_png_gris(np.full((100, 100), 255, np.uint8)))
    assert vista.proponer_esquinas() is None and "a mano" in vista.estado.text()


def test_enderezar_desde_la_pestana(vista, qtbot):
    _vision_o_salta()
    import io

    import numpy as np
    from PIL import Image
    from test_dl11_vision import _expresion
    png = _expresion(list("F=A+B"), [], _fuente_sans())
    vista.cargar_datos(png)
    assert vista.enderezar() == 0.0 and "horizontales" in vista.estado.text()
    girada = np.array(Image.open(io.BytesIO(png)).rotate(7, expand=True, fillcolor=255))
    vista.cargar_datos(_png_gris(girada))
    g = vista.enderezar()
    assert g is not None and abs(g + 7) <= 1.0 and "Enderezada" in vista.estado.text()
    assert vista.btn_deshacer.isEnabled()


def test_cajas_superpuestas_en_ambar_lo_dudoso(vista):
    vista._datos = b"x"
    b = _borrador_expr("F=A+H", conf=40)
    b = LI.BorradorExpresion(b.lectura, b.imagen_sha256, elementos=b.lectura.elementos)
    vista._leido(b)
    assert vista.imagen.elementos == b.elementos and len(b.elementos) == 5
    assert all(e.dudoso for e in b.elementos)                     # todo al 40 %
    assert vista.imagen.elemento_en(-1000, -1000) is None
    tabla = _borrador_tabla()
    els = (L.Elemento("A", 0, 0, 10, 10, 95, False), L.Elemento("l", 0, 10, 10, 20, 50, True))
    vista._leido(LI.BorradorTabla(tabla.lectura, tabla.celdas, "0" * 64, elementos=els))
    assert vista.imagen.elementos == els
    # dibujar con los colores del tema (sin errores; el color se comprueba en el lienzo)
    from PySide6.QtGui import QColor, QImage
    blanca = QImage(20, 20, QImage.Format.Format_Grayscale8)
    blanca.fill(255)
    vista.imagen.poner_imagen(blanca)
    vista.imagen.elementos = els
    vista.imagen.resize(400, 400)
    img = vista.imagen.grab().toImage()

    def colores(x, y):           # el píxel del borde y sus vecinos (el trazo cae en uno)
        p = vista.imagen.a_pantalla(x, y)
        out = set()
        for dx in (-1, 0, 1):
            c = img.pixelColor(max(0, round(p.x()) + dx), round(p.y()))
            out.add((c.red(), c.green(), c.blue()))
        return out

    ambar, acento = QColor(current_tokens().warning_ink), QColor(current_tokens().accent)
    assert (ambar.red(), ambar.green(), ambar.blue()) in colores(0, 15)       # caja dudosa
    assert (acento.red(), acento.green(), acento.blue()) in colores(0, 5)     # caja segura
    assert (ambar.red(), ambar.green(), ambar.blue()) not in colores(0, 5)


def _borrador_mapa(filas):
    celdas = [[L.Celda(t) for t in f] for f in filas]
    lec = L.leer_karnaugh(celdas, [(60 * k, 60 * k + 50) for k in range(len(filas[0]))],
                          [(60 * r, 60 * r + 50) for r in range(len(filas))])
    return LI.BorradorKarnaugh(lec, tuple(tuple(f) for f in filas), (), "0" * 64)


def test_mapa_de_karnaugh_leido_se_edita_y_se_confirma(vista):
    """DL-11 corte 4: el mapa leído se muestra como rejilla (esquina, códigos y celdas) y se
    confirma **lo que queda escrito**."""
    vista._datos = b"x"
    filas = [["AB C", "00", "01", "11", "10"], ["0", "0", "0", "0", "1"],
             ["1", "1", "1", "0", "0"]]
    vista._leido(_borrador_mapa(filas))
    assert vista.pila.currentWidget() is vista.tabla
    assert [vista.tabla.item(0, k).text() for k in range(5)] == filas[0]
    # A'C (m1, m3) y AB'C' (m4): el mapa a del tutorial 5, escrito a mano por la prueba
    assert vista.confirmar_karnaugh() == "F(A,B,C) = Σm(1,3,4)"
    vista.tabla.item(1, 1).setText("X")              # la persona corrige ABC=000 → X
    assert vista.confirmar_karnaugh() == "F(A,B,C) = Σm(1,3,4) + d(0)"
    assert vista.confirmar_editor() is not None
    vista.tabla.item(0, 3).setText("10")             # códigos que ya no son Gray
    assert vista.confirmar_karnaugh() is None and "✘" in vista.estado.text()


def test_mapa_no_leido_muestra_lo_leido_y_explica_el_formato(vista):
    vista._datos = b"x"
    filas = [["0", "1", "1", "0"], ["1", "1", "0", "0"]]     # sin rótulos: no se lee
    b = _borrador_mapa(filas)
    assert b.lectura.tabla is None
    vista._leido(b)
    assert [vista.tabla.item(0, k).text() for k in range(4)] == filas[0]
    assert "esquina" in vista.notas.toPlainText()
    assert vista.confirmar_karnaugh() is None


# -- esquema de puertas (DL-11 corte 5) -------------------------------------------------------

def _borrador_esquema(texto="G1 = NAND(A, B)\nG2 = NOT(A)\nY = G1\nZ = G2"):
    from academic_core.domain.digital import lectura_esquema as LE
    return LI.BorradorEsquema(LE.leer_lista(texto), texto, "0" * 64)


def test_el_tipo_esquema_esta_en_la_lista(vista):
    assert vista.tipo.findData("esquema") >= 0


def test_esquema_leido_se_edita_y_se_confirma(vista):
    vista._datos = b"x"
    vista._leido(_borrador_esquema())
    assert vista.pila.currentWidget() is vista.lista
    assert vista.lista.toPlainText().startswith("G1 = NAND(A, B)")
    assert vista.salida.count() == 2 and vista.salida.isVisibleTo(vista)
    vista.salida.setCurrentText("Y")
    y = vista.confirmar_algebra()
    assert y.startswith("Y = ") and parse_expr(y.split("=", 1)[1]) == parse_expr("NAND(A, B)")
    vista.salida.setCurrentText("Z")
    assert vista.confirmar_karnaugh() == "Z = A'"
    # la persona corrige la lista (NAND → NOR): se confirma lo escrito
    vista.lista.setPlainText("G1 = NOR(A, B)\nG2 = NOT(A)\nY = G1\nZ = G2")
    vista.salida.setCurrentText("Y")
    assert parse_expr(vista.confirmar_algebra().split("=", 1)[1]) == parse_expr("NOR(A, B)")
    d = vista.confirmar_editor()
    assert sorted(el["type"] for el in d.elements.values()) == ["INPUT", "INPUT", "NOR", "NOT",
                                                                "OUTPUT", "OUTPUT"]
    for a in (0, 1):
        for b in (0, 1):
            r = d.evaluar({"A": a, "B": b})
            assert (r["Y"], r["Z"]) == (int(not (a or b)), 1 - a)
    vista.enunciado.setText("(A + B)'")
    assert vista.comparar().equivalentes


def test_esquema_con_lista_mal_lo_dice(vista):
    vista._datos = b"x"
    vista._leido(_borrador_esquema())
    vista.lista.setPlainText("G1 = FOO(A)\nY = G1")
    assert vista.confirmar_algebra() is None and "✘" in vista.estado.text()
    assert vista.confirmar_editor() is None


def test_esquema_que_no_se_pudo_leer(vista):
    from academic_core.domain.digital import lectura_esquema as LE
    lec = LE.leer_esquema([], [], [], [], 3)
    vista._datos = b"x"
    vista._leido(LI.BorradorEsquema(lec, "", "0" * 64))
    assert vista.pila.currentWidget() is vista.lista
    assert "✘" in vista.notas.toPlainText()
