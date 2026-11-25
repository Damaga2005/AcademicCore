# SPDX-License-Identifier: MIT
"""CI-16 A14 (§17.7): las fórmulas de Circuitos son texto navegable, no imagen; los pasos son texto.

En Circuitos las fórmulas se presentan como **texto lineal** (`(10/3)/s`, `R2/(R1+R2)`,
`V = I1 * R1`), no con KaTeX ni MathML: eso lo usan MathLab y Física (`ui/latex_view.py`).
Qué comprueba:
- **el modelo**: `Paso`, `Resultado` y `EcuacionCatalogo` solo tienen campos de texto o datos; no
  hay campo de imagen ni de LaTeX, así que una fórmula no puede llegar a la pantalla como imagen;
- **todas** las fórmulas del catálogo de ecuaciones (81) y todas las fichas de calculadora (sus
  textos de convención, validez y segundo camino) son texto lineal sin marcado LaTeX (`\\frac`,
  `$…$`);
- **la pantalla**: en las tres páginas no hay ninguna vista web ni ninguna imagen sin nombre
  accesible; las fórmulas de Laplace y de H(s) salen en etiquetas cuyo texto accesible es
  «clave: fórmula» (la fila navegable de A14, `test_circuits_ci16_filas_resultado.py`), y los
  pasos de Laplace son líneas de texto;
- el texto del «Punto de trabajo» se recorre con el **cursor de teclado** (antes solo con el
  ratón; con el código anterior falla `test_el_punto_de_trabajo_se_recorre_con_el_teclado`).

Qué **no** demuestra:
- que el texto lineal sea cómodo de oír con un lector de pantalla real (A16): `s²`, `‖` o `ω` se
  leen como los lea el lector;
- las filas de resultado (`KeyValueList`) toman el foco y se recorren con las flechas solo en
  Circuitos (`navegable=True`); en los demás laboratorios siguen sin hacerlo;
- los diálogos de calculadoras uno por uno: se mira su ficha, no cada resultado;
- el lienzo y las gráficas, que pintan con `QPainter` etiquetas y valores, no fórmulas.
"""

from __future__ import annotations

import dataclasses
import os
import re
import typing

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

LATEX = re.compile(r"\\[A-Za-z]+|\$")


def test_la_deteccion_de_latex_no_es_ciega():
    assert LATEX.search(r"\frac{1}{s}") and LATEX.search("$V_o$") and LATEX.search(r"\omega")
    assert not LATEX.search("(10/3)/s") and not LATEX.search("R2/(R1+R2)")
    assert not LATEX.search("ω_L ≈ Σ 1/(R_iC_i)")


@pytest.mark.parametrize("clase", ["pasos.Paso", "contrato.Resultado", "ecuaciones.EcuacionCatalogo"])
def test_el_modelo_no_tiene_campos_de_imagen_ni_de_latex(clase):
    import importlib
    modulo, nombre = clase.split(".")
    tipo = getattr(importlib.import_module(f"academic_core.domain.circuits.circuits.{modulo}"), nombre)
    campos = dataclasses.fields(tipo)
    assert campos
    prohibidos = re.compile(r"(?i)latex|tex$|imagen|image|png|svg|pixmap|mathml")
    assert [f.name for f in campos if prohibidos.search(f.name)] == []
    pistas = typing.get_type_hints(tipo)
    assert [n for n, t in pistas.items() if t in (bytes, bytearray)] == []


def test_las_formulas_del_catalogo_son_texto_lineal():
    from academic_core.domain.circuits.circuits import ecuaciones as E
    todas = E.todas()
    assert len(todas) >= 81
    assert sum(e.evaluable for e in todas.values()) >= 56
    for e in todas.values():
        assert isinstance(e.expresion, str), e.id
        if e.evaluable:                    # las «documentadas» no traen expresión, solo su motivo
            assert e.expresion.strip(), e.id
        for texto in (e.expresion, e.nombre, e.validez, e.metodo_alt, e.motivo_no_evaluable):
            assert not LATEX.search(texto), (e.id, texto)


def test_las_fichas_de_calculadora_son_texto_lineal():
    import importlib
    import pkgutil

    import academic_core.domain.circuits.circuits as paquete
    from academic_core.domain.circuits.circuits.calculadoras import CALC
    for m in pkgutil.iter_modules(paquete.__path__):
        if m.name.startswith("ciclo_limite"):     # necesitan numpy (D10); no registran fichas
            continue
        importlib.import_module(f"{paquete.__name__}.{m.name}")
    assert len(CALC) >= 180
    malos = [(c.id, t) for c in CALC.values()
             for t in (c.titulo, c.convencion, c.validez, c.metodo_alt) if LATEX.search(t)]
    assert malos == []


def _vistas_de(widget):
    from PySide6.QtWidgets import QLabel, QWidget
    web, sin_nombre = [], []
    for w in [widget, *widget.findChildren(QWidget)]:
        if "WebEngine" in type(w).__name__:
            web.append(type(w).__name__)
        if isinstance(w, QLabel) and not w.text().strip():
            pm = w.pixmap()
            if pm is not None and not pm.isNull() and w.isVisibleTo(widget) \
                    and not (w.accessibleName() or w.toolTip()) and not _decorativa(w):
                sin_nombre.append(w.objectName() or type(w.parentWidget()).__name__)
    return web, sin_nombre


def _decorativa(label) -> bool:
    """El icono de un estado vacío acompaña a su título, que ya dice lo mismo en texto."""
    padre = label.parentWidget()
    return padre is not None and padre.objectName() == "EmptyState"


@pytest.fixture(scope="module")
def win(qapp, tmp_path_factory):
    os.environ["ACORE_DATA_DIR"] = str(tmp_path_factory.mktemp("db"))
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    from academic_core.ui.main_window import AcademicMainWindow
    core = AcademicApp(Settings.load())
    core.settings.ensure_dirs()
    w = AcademicMainWindow(core)
    w.resize(1440, 900)
    w.show()
    yield w
    w.close()


@pytest.mark.parametrize("ruta", ["engineering/circuits", "engineering/analysis", "engineering/lab"])
def test_las_paginas_no_muestran_formulas_como_imagen(win, qapp, ruta):
    from test_circuits_ci16_literales import _pagina
    win.navigate_to(ruta)
    qapp.processEvents()
    web, sin_nombre = _vistas_de(_pagina(win, ruta))
    assert web == [] and sin_nombre == []


def _accesible(w) -> str:
    from PySide6.QtGui import QAccessible
    return QAccessible.queryAccessibleInterface(w).text(QAccessible.Text.Name)


def _etiqueta_con(panel, texto):
    from PySide6.QtWidgets import QLabel
    return [x for x in panel.en_s.findChildren(QLabel) if x.text() == texto]


def test_laplace_y_hs_salen_como_texto_que_se_lee(qtbot, tmp_path, monkeypatch):
    from test_ux_engineering import _eng, _with_circuit

    from academic_core.ui import circuits
    core, panel = _eng(qtbot, tmp_path)
    _with_circuit(core, panel)
    monkeypatch.setattr(circuits, "prompt_form", lambda *a, **k: {
        "nodo": "out", "previo": "no", "condiciones": ""})
    panel._laplace()
    filas = dict(panel.en_s.rows)
    vs = filas["V(out, s) y x(t)"]
    assert vs == "(10/3)/s"                       # a mano: 5 V · 2 kΩ / (1 kΩ + 2 kΩ) = 10/3 V, escalón 1/s
    (etiqueta,) = _etiqueta_con(panel, vs)
    assert _accesible(etiqueta) == f"V(out, s) y x(t): {vs}"   # lo que lee la tecnología de apoyo
    assert len(filas["Pasos"].splitlines()) >= 2   # los pasos son líneas de texto
    assert [t for t in filas.values() if LATEX.search(t)] == []
    monkeypatch.setattr(circuits, "prompt_form", lambda *a, **k: {
        "entrada": "in", "salida": "out", "comun": "0"})
    panel._transferencia()
    hs = dict(panel.en_s.rows)["H(s): in → out"]
    assert hs == "R2/(R1+R2)"
    (etiqueta,) = _etiqueta_con(panel, hs)
    assert _accesible(etiqueta) == f"H(s): in → out: {hs}"


def test_el_punto_de_trabajo_se_recorre_con_el_teclado(qtbot, tmp_path):
    from PySide6.QtCore import Qt
    from test_ux_engineering import _eng, _with_circuit

    from academic_core.ui.oracle import OracleDialog
    core, panel = _eng(qtbot, tmp_path)
    _with_circuit(core, panel)
    informe, veredicto = core.engineering.contraste_ngspice("Demo", "Divisor")
    dlg = OracleDialog(panel, informe, veredicto)
    qtbot.addWidget(dlg)
    assert dlg.text.textInteractionFlags() & Qt.TextInteractionFlag.TextSelectableByKeyboard
    assert not LATEX.search(dlg.text.toPlainText())
    dlg.show()
    dlg.text.setFocus()
    qtbot.waitUntil(dlg.text.hasFocus)
    dlg.text.moveCursor(dlg.text.textCursor().MoveOperation.Start)
    qtbot.keyClick(dlg.text, Qt.Key.Key_Down)
    assert dlg.text.textCursor().blockNumber() == 1


def test_la_busqueda_de_imagenes_no_es_ciega(qtbot):
    from PySide6.QtGui import QPixmap
    from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget
    caja = QWidget()
    qtbot.addWidget(caja)
    lay = QVBoxLayout(caja)
    imagen = QLabel()
    pm = QPixmap(10, 10)
    pm.fill()
    imagen.setPixmap(pm)
    lay.addWidget(imagen)
    caja.show()
    assert _vistas_de(caja) == ([], ["QWidget"])
    imagen.setAccessibleName("Fórmula de la ganancia")
    assert _vistas_de(caja) == ([], [])
