# SPDX-License-Identifier: MIT
"""CI-4 §7.9: el informe DOCX abierto por **Microsoft Word real** (externo).

Word se maneja por COM (`pywin32`) sin ventana y con las alertas apagadas: si
el `.docx` tuviera contenido ilegible, `Documents.Open` (sin reparar) lanza un
error en vez de abrir un diálogo. Después se lee lo que **Word** ha cargado
(párrafos, tablas, estilos de título) y se guarda como PDF desde Word.
Contrastado con Word 16 (Microsoft 365, Windows 11).

Qué **no** demuestra: el aspecto tipográfico, otras versiones de Word ni Word
para Mac.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from academic_core.documents import render_docx

win32 = pytest.importorskip("win32com.client") if os.name == "nt" else None

pytestmark = [
    pytest.mark.external,
    pytest.mark.skipif(os.name != "nt", reason="Word solo en Windows"),
]


@pytest.fixture(scope="module")
def word():
    import pythoncom
    pythoncom.CoInitialize()
    try:
        app = win32.DispatchEx("Word.Application")
    except Exception as exc:                       # pragma: no cover - sin Word
        pytest.skip(f"Microsoft Word no está disponible: {exc}")
    app.Visible = False
    app.DisplayAlerts = 0
    yield app
    app.Quit(0)


def _abre(word, tmp_path: Path):
    # mismo documento que la prueba de LibreOffice
    from tests.test_circuits_ci4_informe_libreoffice import _doc
    docx = tmp_path / "informe.docx"
    docx.write_bytes(render_docx.render(_doc()))
    # ConfirmConversions=False, ReadOnly=True, AddToRecentFiles=False, OpenAndRepair=False
    return word.Documents.Open(str(docx), False, True, False, OpenAndRepair=False,
                               NoEncodingDialog=True)


def test_word_abre_el_docx_sin_reparar(word, tmp_path):
    d = _abre(word, tmp_path)
    try:
        lineas = [d.Paragraphs(i + 1).Range.Text.strip("\r\x07 ")
                  for i in range(d.Paragraphs.Count)]
        lineas = [x for x in lineas if x]
        assert lineas[0] == "Práctica <1> & divisor"
        assert d.Paragraphs(1).Range.ParagraphFormat.OutlineLevel == 1   # Título 1
        for buscado in ("Enunciado", "Componentes", "Netlist", "Hipótesis",
                        "R1 in out 4.7kohm", "Mide V(out).", "Abrir C",
                        "Cortocircuitar L", "6 V"):
            assert any(buscado in x for x in lineas), (buscado, lineas)
        # la tabla de materiales es una tabla de Word, con su cabecera
        assert d.Tables.Count >= 1
        t = d.Tables(1)
        cab = [t.Cell(1, j + 1).Range.Text.strip("\r\x07 ") for j in range(t.Columns.Count)]
        assert cab == ["Tipo", "Valor", "Unidad", "Cantidad", "Referencias"]
        celdas = [t.Cell(i + 1, j + 1).Range.Text.strip("\r\x07 ")
                  for i in range(t.Rows.Count) for j in range(t.Columns.Count)]
        assert "R1, R2" in celdas
    finally:
        d.Close(0)


def test_word_lo_guarda_como_pdf_a4(word, tmp_path):
    pypdf = pytest.importorskip("pypdf")
    d = _abre(word, tmp_path)
    pdf = tmp_path / "informe.pdf"
    try:
        d.SaveAs2(str(pdf), FileFormat=17)          # wdFormatPDF
    finally:
        d.Close(0)
    lector = pypdf.PdfReader(str(pdf))
    texto = " ".join(" ".join(p.extract_text() for p in lector.pages).split())
    assert "Práctica <1> & divisor" in texto and "R1 in out 4.7kohm" in texto
    caja = lector.pages[0].mediabox
    assert abs(float(caja.width) - 595.3) < 2 and abs(float(caja.height) - 841.9) < 2
