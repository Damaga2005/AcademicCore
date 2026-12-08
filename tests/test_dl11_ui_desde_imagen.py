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

def _vision_o_salta():
    falta = LI.falta()
    try:
        import PIL  # noqa: F401
    except ImportError:
        falta.append("Pillow")
    if not os.path.isfile("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"):
        falta.append("fuente DejaVu Sans")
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
    vista.cargar_datos(_expresion(chars, barras, "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"))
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
