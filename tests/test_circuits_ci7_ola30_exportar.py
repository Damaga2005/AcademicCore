# SPDX-License-Identifier: MIT
"""CI-7 ola 30 (§17.5, §8.9.3): exportar la gráfica desde la interfaz.

Antes de esta ola ``a_csv``/``a_png``/``a_svg`` existían en el núcleo y **nada
los llamaba**: no había manera de exportar desde la interfaz. Ahora hay menú
contextual, y además PDF, pgfplots (LaTeX) y portapapeles.

Oráculos:

* pgfplots: un **lector independiente** (expresiones regulares, en esta prueba)
  relee las tablas y los números tienen que ser **los mismos** ``Decimal``
  (sin pérdida); las opciones de escala log y los rótulos escapados se
  comprueban en el texto. No se compila con LaTeX (no hay en el contenedor).
* PDF: ``pypdf`` (biblioteca ajena al código) lo abre, tiene una página y su
  tamaño es el del widget.
* CSV: se relee con el módulo ``csv`` (como T8-9).
"""

from __future__ import annotations

import csv
import io
import os
import re
from decimal import Decimal

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

from academic_core.ui.plot import Curva, Ejes, a_pgfplots

D = Decimal

CURVAS = (
    Curva("V_out & 50% {x}", ((D("1"), D("-3.0103")), (D("10"), D("-20.0000000000000000000001")),
                              (D("1e20"), D("2.5e-30"))), estilo="discontinua"),
    Curva("fase", ((D(1), D(0)), (D(10), D("-45.5"))), eje="der"),
)
EJES = Ejes(etiqueta_x="f (Hz)", etiqueta_izq="|H| (dB)", etiqueta_der="fase (°)",
            x_log=True)


def _relee(texto: str) -> list:
    """Lector independiente: [(opciones del axis, [(estilo, [(x, y)...], leyenda)])]."""
    ejes = []
    for opciones, cuerpo in re.findall(r"\\begin\{axis\}\[(.*?)\]\n(.*?)\\end\{axis\}",
                                       texto, re.S):
        series = []
        for estilo, tabla, leyenda in re.findall(
                r"\\addplot\[(.*?)\] table\[row sep=\\\\\] \{\nx y \\\\\n(.*?)\};\n"
                r"\\addlegendentry\{([^\n]*)\}\n", cuerpo + "\n", re.S):
            pares = []
            for fila in tabla.strip().split("\n"):
                x, y, fin = fila.split(" ")
                assert fin == "\\\\"
                pares.append((D(x), D(y)))
            series.append((estilo, pares, leyenda))
        ejes.append((opciones, series))
    return ejes


def test_pgfplots_sin_perdida_y_escapado():
    texto = a_pgfplots(EJES, CURVAS)
    assert texto.startswith("% generado") and texto.rstrip().endswith("\\end{tikzpicture}")
    ejes = _relee(texto)
    assert len(ejes) == 2                                      # izquierdo y derecho
    (op_izq, izq), (op_der, der) = ejes
    assert "xmode=log" in op_izq and "ymode=log" not in op_izq
    assert "axis y line*=right" in op_der
    assert "ylabel={|H| (dB)}" in op_izq and "ylabel={fase (°)}" in op_der
    assert izq[0][0] == "dashed" and der[0][0] == "solid"
    assert izq[0][2] == r"V\_out \& 50\% \{x\}"
    for (_, pares, _), curva in zip(izq + der, CURVAS):
        assert pares == list(curva.puntos)                     # mismos Decimal
    assert "1e+20" in texto


def test_pgfplots_eje_derecho_ausente_y_logy():
    texto = a_pgfplots(Ejes(etiqueta_x="t", etiqueta_izq="i", y_log=True),
                       (Curva("a", ((D(1), D(2)),), estilo="puntos"),))
    ejes = _relee(texto)
    assert len(ejes) == 1 and "ymode=log" in ejes[0][0] and "xmode" not in ejes[0][0]
    assert ejes[0][1][0][0] == "only marks"
    assert texto.count("\\begin{axis}") == texto.count("\\end{axis}") == 1


@pytest.fixture
def grafica(qtbot):
    from academic_core.ui.plot import PlotWidget
    g = PlotWidget()
    qtbot.addWidget(g)
    g.resize(480, 300)
    g.fijar(EJES, CURVAS)
    return g


def test_menu_contextual_ofrece_todos_los_formatos(grafica):
    menu = grafica.menu_exportar()
    textos = [a.text() for a in menu.actions() if not a.isSeparator()]
    assert textos == ["Exportar CSV…", "Exportar PNG…", "Exportar SVG…", "Exportar PDF…",
                      "Exportar pgfplots (LaTeX)…", "Exportar MAT (MATLAB/Octave)…",   # ola 43
                      "Copiar al portapapeles"]
    datos = [a.data() for a in menu.actions() if a.data()]
    assert sorted(datos) == sorted(grafica.FORMATOS)


@pytest.mark.parametrize("extension", [".csv", ".png", ".svg", ".pdf", ".tex", ".mat"])
def test_exportar_escribe_cada_formato(grafica, tmp_path, extension):
    ruta = tmp_path / f"g{extension.upper()}"                  # la extensión sin distinguir mayúsculas
    grafica.exportar(ruta)
    datos = ruta.read_bytes()
    firma = {".csv": b"x,curva,y", ".png": b"\x89PNG", ".svg": b"<?xml",
             ".pdf": b"%PDF", ".tex": b"% generado", ".mat": b"MATLAB 5.0 MAT-file"}[extension]
    assert datos.startswith(firma)


def test_csv_exportado_se_relee_igual(grafica, tmp_path):
    ruta = tmp_path / "g.csv"
    grafica.exportar(ruta)
    filas = list(csv.reader(io.StringIO(ruta.read_text(encoding="utf-8"))))
    assert filas[0] == ["x", "curva", "y"]
    esperado = [[str(x), c.nombre, str(y)] for c in CURVAS for x, y in c.puntos]
    assert filas[1:] == esperado


def test_pdf_con_pypdf(grafica):
    from pypdf import PdfReader
    lector = PdfReader(io.BytesIO(grafica.a_pdf()))
    assert len(lector.pages) == 1
    caja = lector.pages[0].mediabox
    assert abs(float(caja.width) - 480 * 72 / 96) < 1
    assert abs(float(caja.height) - 300 * 72 / 96) < 1


def test_formato_desconocido(grafica, tmp_path):
    with pytest.raises(ValueError, match="no admitido"):
        grafica.exportar(tmp_path / "g.docx")


def test_portapapeles(grafica, qapp):
    grafica.copiar_al_portapapeles()
    try:
        datos = qapp.clipboard().mimeData()
        assert datos.hasImage()
        assert datos.text() == grafica.a_csv()
    finally:
        # ola 53: el dato con imagen que quedaba en el portapapeles de Qt se destruía
        # al cerrar el intérprete, con Python ya desmontado: violación de segmento
        # (salida 139) después del resumen de pytest. Se vacía al terminar.
        qapp.clipboard().clear()


def test_exportar_desde_el_menu_con_dialogo(grafica, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QFileDialog
    destino = tmp_path / "desde_menu"                           # sin extensión: se añade
    monkeypatch.setattr(QFileDialog, "getSaveFileName",
                        staticmethod(lambda *a, **k: (str(destino), "*.tex")))
    accion = [a for a in grafica.menu_exportar().actions() if a.data() == ".tex"][0]
    accion.trigger()
    assert (tmp_path / "desde_menu.tex").read_text(encoding="utf-8").startswith("% generado")


def test_menu_cancelado_no_escribe(grafica, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QFileDialog
    monkeypatch.setattr(QFileDialog, "getSaveFileName",
                        staticmethod(lambda *a, **k: ("", "")))
    accion = [a for a in grafica.menu_exportar().actions() if a.data() == ".csv"][0]
    accion.trigger()
    assert list(tmp_path.iterdir()) == []


def test_error_de_disco_se_dice_con_el_dialogo_del_proyecto(grafica, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QFileDialog
    from academic_core.ui import dialogs
    avisos = []
    monkeypatch.setattr(dialogs, "warning", lambda parent, titulo, texto: avisos.append(texto))
    monkeypatch.setattr(QFileDialog, "getSaveFileName",
                        staticmethod(lambda *a, **k: (str(tmp_path / "no" / "existe.csv"), "")))
    [a for a in grafica.menu_exportar().actions() if a.data() == ".csv"][0].trigger()
    assert len(avisos) == 1 and "No se pudo escribir" in avisos[0]
