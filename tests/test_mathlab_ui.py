# SPDX-License-Identifier: MIT
"""La interfaz de §9 de MATH_LAB.md, usada como la usa el alumno: con los botones
y el teclado, no llamando al motor por debajo."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import Qt

from academic_core.domain.circuits.mathlab import ejercicios as E
from academic_core.ui import math_lab as M


@pytest.fixture(scope="module")
def ops():
    return M.operaciones()


@pytest.fixture()
def panel(qtbot, tmp_path, monkeypatch):
    # Aislado del registro real: sin esto, lo que un test guarda (o lo que el
    # usuario tenga guardado) lo restaura el siguiente y los tests dependen del
    # orden —y del historial de la máquina—, que es justo lo que pasó con el
    # nivel «resumen» restaurado mostrando cero pasos.
    monkeypatch.setenv("ACORE_DATA_DIR", str(tmp_path / "estado"))
    w = M.MathLabPanel()
    qtbot.addWidget(w)
    return w


def _calcula(qtbot, vista, op, entrada):
    vista.operacion.setCurrentText(op)
    vista.editor.setPlainText(entrada)
    vista.btn_calcular.click()
    qtbot.waitUntil(lambda: vista.btn_calcular.isEnabled(), timeout=60000)


def test_cada_operacion_esta_en_un_bloque_y_ninguna_se_inventa(ops):
    en_bloques = [o for _, b in M.BLOQUES for o in b]
    assert len(en_bloques) == len(set(en_bloques)), "una operación en dos bloques"
    assert set(en_bloques) <= set(ops)
    # las que no son de ningún bloque son utilidades: solo en «Calculadoras»
    assert set(ops) - set(en_bloques) == {"convencion", "ejercicio", "pulido"}


def test_pestanas_de_bloque_calculadoras_y_ejercicios(panel, ops):
    nombres = [panel.pestanas.tabText(i) for i in range(panel.pestanas.count())]
    assert nombres[:8] == [b for b, _ in M.BLOQUES[:8]]
    assert {"Discreta y códigos", "Datos e IA", "Señales y detección", "Campos y física"} <= set(nombres)
    assert nombres[-2:] == ["Calculadoras", "Ejercicios"]
    assert panel.calculadoras["Calculadoras"].operacion.count() == len(ops)


def test_vista_previa_en_vivo(panel):
    v = panel.calculadoras["2 · Cálculo"]
    v.editor.setPlainText("x^2*sqrt(x)")
    assert v.previa.text() == "x²·√x"
    v.editor.setPlainText("x^2*(")
    assert v.previa.text().startswith("⚠")
    v.editor.setPlainText('{"expr": "sin(x)^2", "a": "0"}')
    assert v.previa.text() == "expr = sen(x)²"


def test_vista_previa_desigualdad_cruda():
    # el lexer de mvexpr no lee «<», pero el motor sí: la vista muestra la fuente
    assert M.vista_previa("2*sqrt(2) < pi") == "2*sqrt(2) < pi"


def test_vista_previa_cotas_json_y_en_vivo(panel):
    entrada = '{"expr": "2*sqrt(2) < pi", "orden": 6}'
    esperado = "expr = 2*sqrt(2) < pi"
    assert M.vista_previa(entrada) == esperado
    v = panel.calculadoras["0 · Aritmética y álgebra"]   # bloque donde está «cotas»
    v.editor.setPlainText(entrada)
    assert v.previa.text() == esperado


@pytest.mark.parametrize("fuente", [
    "2*sqrt(2) <= pi",
    "2*sqrt(2) >= pi",
    "a != b",
])
def test_vista_previa_otros_operadores_de_comparacion(fuente):
    assert M.vista_previa(fuente) == fuente


def test_vista_previa_igualdad_conserva_la_pista_del_lexer():
    # '==' no es una desigualdad: el PARSE_ERROR dice al usuario qué calculadora usar.
    assert "calculadora de ecuaciones" in M.vista_previa("a == b")


def test_vista_previa_regresiones_sin_comparacion():
    assert M.vista_previa("x^2*sqrt(x)") == "x²·√x"
    assert M.vista_previa("x^2*(").startswith("⚠")
    assert M.vista_previa('{"expr": "sin(x)^2", "a": "0"}') == "expr = sen(x)²"


def test_calcular_da_resultado_pasos_y_grafica(qtbot, panel):
    v = panel.calculadoras["2 · Cálculo"]
    _calcula(qtbot, v, "derivar", "x^3+2*x")
    assert "3·x² + 2" in v.salida.toPlainText() and "sello: verificado" in v.salida.toPlainText()
    assert v.pasos.lista.count() >= 2 and v.pasos.lista.currentRow() == 0
    assert v.grafica.series and "derivada" in v.descripcion.text()
    # una polilínea con los x desordenados se dibuja como una maraña
    assert all(xs == sorted(xs) for _, xs, _ in v.grafica.series)


def test_pasos_navegables_y_reproducir(qtbot, panel):
    v = panel.calculadoras["2 · Cálculo"]
    _calcula(qtbot, v, "derivar", "x^3+2*x")
    p = v.pasos
    n = len(p.pasos)
    assert not p.btn_anterior.isEnabled() and p.btn_siguiente.isEnabled()
    p.btn_siguiente.click()
    assert p.lista.currentRow() == 1 and p.posicion.text() == f"paso 2 de {n}"
    p.btn_anterior.click()
    assert p.lista.currentRow() == 0
    p.timer.setInterval(5)
    p.btn_reproducir.click()
    qtbot.waitUntil(lambda: not p.timer.isActive(), timeout=5000)
    assert p.lista.currentRow() == n - 1 and p.btn_reproducir.text() == "&Reproducir"


def test_el_trozo_afectado_se_resalta():
    from academic_core.domain.circuits.mathlab.trace import Step
    paso = Step(index=0, kind="regla", rule="r", label="derivar el producto",
                before="x^2*sin(x) + 1", piece="x^2*sin(x)", after="2*x*sin(x) + x^2*cos(x) + 1")
    h = M.paso_html(paso)
    assert "<mark>x^2*sin(x)</mark> + 1" in h and "después" in h


def test_el_nivel_de_detalle_filtra_los_pasos(qtbot, panel):
    v = panel.calculadoras["2 · Cálculo"]
    _calcula(qtbot, v, "derivar", "x^3+2*x")
    en_paso = len(v.pasos.pasos)
    v.nivel.setCurrentText("detallado")
    assert len(v.pasos.pasos) >= en_paso
    v.nivel.setCurrentText("resumen")
    assert len(v.pasos.pasos) <= en_paso


def test_un_error_se_ensena_en_espanol_sin_dialogo(qtbot, panel):
    v = panel.calculadoras["2 · Cálculo"]
    _calcula(qtbot, v, "derivar", "x^2*(")
    assert v.salida.toPlainText().startswith("⚠") and v.pasos.posicion.text() == "sin pasos"
    v.editor.setPlainText('{"expr": ')
    v.btn_calcular.click()
    assert "JSON" in v.salida.toPlainText()


def test_teclado_ctrl_intro_y_alt_flechas(qtbot, panel):
    v = panel.calculadoras["Calculadoras"]
    panel.pestanas.setCurrentWidget(v)
    panel.show()
    panel.activateWindow()
    qtbot.waitActive(panel)
    v.operacion.setCurrentText("derivar")
    v.editor.setPlainText("x^3+2*x")
    v.editor.setFocus()
    qtbot.waitUntil(v.editor.hasFocus)        # el atajo es de la calculadora con el foco
    qtbot.keyClick(v.editor, Qt.Key.Key_Return, Qt.KeyboardModifier.ControlModifier)
    qtbot.waitUntil(lambda: v.pasos.lista.count() >= 2, timeout=60000)
    qtbot.keyClick(v.editor, Qt.Key.Key_Right, Qt.KeyboardModifier.AltModifier)
    assert v.pasos.lista.currentRow() == 1
    qtbot.keyClick(v.editor, Qt.Key.Key_Left, Qt.KeyboardModifier.AltModifier)
    assert v.pasos.lista.currentRow() == 0


def test_buscador_filtra_sin_borrar_el_editor(panel):
    v = panel.calculadoras["Calculadoras"]
    assert v.operacion.isEditable()
    n = v.operacion.count()
    assert n >= 70, n                       # las 80 operaciones, dan igual 3 más o menos
    v.editor.setPlainText("mi entrada")
    v.operacion.lineEdit().setText("deri")  # teclear no elige: no borra nada
    assert v.editor.toPlainText() == "mi entrada"
    assert v.buscador.completionCount() >= 1
    v.operacion.lineEdit().setText("derivar")
    v.operacion.lineEdit().returnPressed.emit()   # Intro con el nombre exacto elige
    assert v.operacion.currentText() == "derivar"
    assert v.editor.toPlainText() == M.muestra("derivar")


def test_elegir_de_la_lista_carga_el_ejemplo(panel):
    v = panel.calculadoras["2 · Cálculo"]
    v.operacion.setCurrentIndex(v.operacion.findText("limite"))
    v.operacion.activated.emit(v.operacion.currentIndex())
    assert v.editor.toPlainText() == M.muestra("limite")


def test_leyenda_con_nombres_y_colores_distintos(panel):
    v = panel.calculadoras["2 · Cálculo"]
    v.grafica.set_series([("derivada", [0.0, 1.0], [0.0, 1.0]),
                          ("función", [0.0, 1.0], [1.0, 0.0])])
    ley = v.grafica.leyenda()
    assert [nombre for nombre, _ in ley] == ["derivada", "función"]
    assert ley[0][1] != ley[1][1], ley      # el color solo no basta, pero tampoco sobra
    assert "derivada" in v.grafica.accessibleDescription()
    v.grafica.set_series([])
    assert v.grafica.leyenda() == [] and "Sin datos" in v.grafica.accessibleDescription()


def test_error_formula_lleva_el_cursor_a_la_posicion(qtbot, panel):
    v = panel.calculadoras["2 · Cálculo"]
    _calcula(qtbot, v, "derivar", "* x")    # «posición 1»: el primer carácter
    assert v.editor.textCursor().position() == 0, v.salida.toPlainText()
    _calcula(qtbot, v, "derivar", "sen(x")  # «al final»: al final del editor
    assert v.editor.textCursor().position() == len("sen(x"), v.salida.toPlainText()


def test_error_json_lleva_el_cursor_a_linea_y_columna(qtbot, panel):
    v = panel.calculadoras["2 · Cálculo"]
    _calcula(qtbot, v, "derivar", '{"expr": ')
    msg = v.salida.toPlainText()
    assert "JSON" in msg
    pos = M.posicion_error(msg)
    assert pos == (1, 9), (msg, pos)        # con mensajes reales, no inventados
    cursor = v.editor.textCursor()
    assert (cursor.blockNumber() + 1, cursor.positionInBlock()) == (1, 8), msg


def test_copiar_lleva_el_resultado_al_portapapeles(qtbot, panel):
    from PySide6.QtWidgets import QApplication
    v = panel.calculadoras["2 · Cálculo"]
    _calcula(qtbot, v, "derivar", "x^3+2*x")
    v.btn_copiar.click()
    assert QApplication.clipboard().text() == v.salida.toPlainText()
    assert "3·x² + 2" in QApplication.clipboard().text()


def test_exportar_grafica_a_png(qtbot, panel, tmp_path):
    v = panel.calculadoras["2 · Cálculo"]
    assert not v.btn_exportar.isEnabled()
    _calcula(qtbot, v, "derivar", "x^3+2*x")
    assert v.btn_exportar.isEnabled()
    v.grafica.resize(400, 300)
    v.grafica.show()
    qtbot.waitExposed(v.grafica)
    ruta = str(tmp_path / "grafica.png")
    M.exportar_png(v.grafica, ruta)
    with open(ruta, "rb") as fh:
        assert fh.read(8) == b"\x89PNG\r\n\x1a\n"


def test_enviar_a_otra_calculadora(qtbot, panel):
    v = panel.calculadoras["2 · Cálculo"]
    _calcula(qtbot, v, "derivar", "x^3+2*x")
    assert v.btn_enviar.isEnabled()
    assert M.enviar_a(panel, v, "integrar")
    destino = panel.calculadoras["Calculadoras"]
    assert panel.pestanas.currentWidget() is destino
    assert destino.operacion.currentText() == "integrar"
    assert destino.editor.toPlainText() == M.texto_enviable(v.ultimo)
    assert "3" in destino.editor.toPlainText() and "x" in destino.editor.toPlainText()


def test_enviar_sin_resultado_no_inventa_nada(panel):
    v = panel.calculadoras["2 · Cálculo"]
    assert not v.btn_enviar.isEnabled()
    assert M.enviar_a(panel, v, "integrar") is False
    assert M.texto_enviable(None) is None


def test_persistencia_recuerda_donde_estaba_cada_uno(qtbot, monkeypatch, tmp_path):
    monkeypatch.setenv("ACORE_DATA_DIR", str(tmp_path))
    w1 = M.MathLabPanel()
    qtbot.addWidget(w1)
    v = w1.calculadoras["2 · Cálculo"]
    v.operacion.setCurrentText("limite")
    v.operacion.activated.emit(v.operacion.currentIndex())
    v.editor.setPlainText("sen(x)/x")
    v.nivel.setCurrentText("resumen")
    w1.pestanas.setCurrentWidget(w1.calculadoras["5 · EDO y transformadas"])
    w2 = M.MathLabPanel()
    qtbot.addWidget(w2)
    v2 = w2.calculadoras["2 · Cálculo"]
    assert v2.operacion.currentText() == "limite"
    assert v2.editor.toPlainText() == "sen(x)/x"
    assert v2.nivel.currentText() == "resumen"
    assert w2.pestanas.currentWidget() is w2.calculadoras["5 · EDO y transformadas"]


def _fondo(widget):
    from PySide6.QtGui import QColor
    return QColor(widget.palette().color(widget.backgroundRole()))


def test_visor_3d_pinta_leyenda_y_rota(qtbot):
    from academic_core.ui.lab_view import PlotView3D
    import math
    v = PlotView3D("Prueba")
    v.resize(400, 300)
    v.show()
    qtbot.addWidget(v)
    ts = [i * 0.1 for i in range(63)]
    v.set_datos([("hélice", [math.cos(t) for t in ts], [math.sin(t) for t in ts], list(ts))],
                [("casquete", 13, 13,
                  [(math.sin(u) * math.cos(w), math.sin(u) * math.sin(w), math.cos(u))
                   for u in [0.2 + i / 12 for i in range(13)]
                   for w in [6.28318 * j / 12 for j in range(13)]])])
    qtbot.waitExposed(v)
    assert [n for n, _ in v.leyenda()] == ["hélice", "casquete"]
    assert "hélice" in v.accessibleDescription() and "casquete" in v.accessibleDescription()
    antes = v.grab().toImage()
    fondo = _fondo(v)
    pintados = sum(1 for x in range(0, 400, 4) for y in range(0, 300, 4)
                   if antes.pixelColor(x, y) != fondo)
    assert pintados > 500, pintados       # hay escena, no solo fondo y texto
    v.yaw += 1.1
    v.pitch -= 0.4
    v.update()
    despues = v.grab().toImage()
    distintos = sum(1 for x in range(0, 400, 4) for y in range(0, 300, 4)
                    if antes.pixelColor(x, y) != despues.pixelColor(x, y))
    assert distintos > 200, distintos      # rotar mueve la escena
    v.set_datos([], [])
    assert v.leyenda() == [] and "Sin datos" in v.accessibleDescription()


def test_pestana_3d_solo_con_datos_3d(qtbot, panel):
    import json
    v = panel.calculadoras["4 · Vectorial"]
    _calcula(qtbot, v, "vectorial", json.dumps({
        "calculo": "circulacion", "campo": ["-y", "x", "0"],
        "curva": {"r": ["cos(t)", "sin(t)", "t"], "a": 0, "b": "6.28318"}}))
    assert v.derecha.isTabEnabled(2) and "tramo 1" in v.descripcion3d.text()
    assert v.grafica3d.leyenda() != []
    _calcula(qtbot, v, "vectorial", json.dumps({
        "calculo": "potencial", "campo": ["2*x*y", "x^2"]}))
    assert not v.derecha.isTabEnabled(2)
    assert "no tiene gráfica 3D" in v.descripcion3d.text()


def test_todo_control_lleva_nombre_accesible(panel):
    from PySide6.QtWidgets import QComboBox, QLineEdit, QPlainTextEdit, QPushButton, QSpinBox
    sin_nombre = [w for t in (QComboBox, QLineEdit, QPlainTextEdit, QPushButton, QSpinBox)
                  for w in panel.findChildren(t)
                  if not (w.accessibleName() or (isinstance(w, QPushButton) and w.text()))
                  and not isinstance(w.parent(), (QComboBox, QSpinBox))]
    assert sin_nombre == []


def test_ejercicio_con_insignia_convenciones_pistas_y_correccion(panel, qtbot):
    e = panel.ejercicios
    e.tema.setCurrentText("ecuaciones")
    e.semilla.setValue(3)
    e.btn_generar.click()
    ex = E.genera("ecuaciones", "media", 3)
    assert e.enunciado.text() == ex.enunciado
    assert e.insignia.text().startswith({"E": "[E · sale en exámenes reales]", "P": "[P · propuesto por la aplicación]"}[ex.respaldo])
    assert e.convenciones.text().startswith("convenciones:")
    e.respuesta.setText(str(ex.solucion))
    e.btn_corregir.click()
    # corregir va en un hilo aparte: la interfaz no se congela mientras corrige
    qtbot.waitUntil(lambda: e.btn_corregir.isEnabled(), timeout=60000)
    assert "✔" in e.salida.toPlainText() or "✓" in e.salida.toPlainText()
    e.respuesta.setText("999")
    e.respuesta.returnPressed.emit()
    qtbot.waitUntil(lambda: e.btn_corregir.isEnabled(), timeout=60000)
    assert "✘" in e.salida.toPlainText()
    e.btn_pista.click()
    assert e.salida.toPlainText().startswith("pista 1:")
    e.btn_solucion.click()
    assert e.salida.toPlainText().startswith(f"solución: {ex.solucion}")


def test_sin_ejercicio_no_se_puede_corregir(panel):
    e = panel.ejercicios
    assert not e.btn_corregir.isEnabled() and not e.respuesta.isEnabled()


def test_la_ruta_lleva_a_matematicas():
    from academic_core.ui import routes
    r = routes.resolve("math")
    assert r.id == "learn/math" and r.target == "math" and r.label == "Matemáticas"
