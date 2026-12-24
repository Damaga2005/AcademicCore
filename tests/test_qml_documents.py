# SPDX-License-Identifier: MIT
"""«Documentos» en la app nueva: el puente, las páginas y las dos pantallas."""

from __future__ import annotations

import pytest

pytest.importorskip("PySide6.QtQuick")

from PySide6.QtCore import QObject  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from test_document_desk import png  # noqa: E402
from test_qml_subjects import SID, _named, _overflowing, _page, core, screen  # noqa: E402, F401 - fixtures

from academic_core.application.document_desk import Sheet  # noqa: E402
from academic_core.documents.markdown_parser import parse_markdown  # noqa: E402
from academic_core.ui import qml_documents, qml_nav  # noqa: E402
from academic_core.ui.document_pages import DocumentPages  # noqa: E402


@pytest.fixture
def desk(qapp, core):  # noqa: F811
    b = qml_documents.DocumentsBridge(qml_nav.Nav(core=core))
    b.load()
    b.heard = []
    b.said.connect(b.heard.append)
    return b


def _pages(text: str) -> DocumentPages:
    return DocumentPages(Sheet(parse_markdown(text)).doc, lambda ref: png(4000, 10) if ref.endswith("1") else None)


# -- páginas ---------------------------------------------------------------------------------------
def test_pages_and_pdf(qapp):
    one, many = _pages("hola $x^2$"), _pages("\n\n".join(["Un párrafo. " * 60] * 20))
    assert one.count == 1 and many.count > 3
    data = many.pdf()
    assert data.startswith(b"%PDF")
    from pypdf import PdfReader
    import io
    assert len(PdfReader(io.BytesIO(data)).pages) == many.count
    blank, drawn = _pages("").image(0, 400), one.image(0, 400)
    assert blank != drawn and drawn.width() == 400


def test_what_cannot_be_drawn_is_written(qapp):
    """Una fórmula que no se entiende sale como se escribió; una imagen que falta o no cabe no rompe la página."""
    p = _pages("antes $\\noexiste{x}$ después\n\n![a](cas:" + "0" * 64 + ")\n\n![b](cas:" + "0" * 63 + "1)")
    assert "\\noexiste{x}" in p.text.toPlainText() and p.count == 1
    assert p.text.idealWidth() <= 794 - 2 * 76 + 1


# -- puente ----------------------------------------------------------------------------------------
def test_write_save_and_restore(desk):
    assert desk.create("notes", "Tema 1", SID) and desk.opened and desk.subject == SID
    assert desk.status == "Versión 1" and desk.pageCount == 1
    desk.type("uno")
    desk.flush()
    assert desk.draft and desk.text == "uno"
    desk.save()
    assert desk.status == "Versión 2" and "versión 2" in desk.heard[-1]
    desk.save()
    assert "No hay cambios" in desk.heard[-1]
    desk.type("dos sin guardar")
    desk.restore(1)                       # lo de antes no se pierde: queda como versión 3
    assert desk.text.startswith("## Ideas") and desk.draft and [v["number"] for v in desk.versions] == [3, 2, 1]
    desk.restore(3)
    assert desk.text == "dos sin guardar"
    desk.typeTitle("")
    desk.save()
    assert "título" in desk.heard[-1] and desk.draft
    desk.close()
    assert not desk.opened and desk.rows[0]["subject"] == "Senyals i Sistemes"


def test_typing_is_kept_when_leaving(desk, core):  # noqa: F811
    desk.create("blank", "A", "")
    first = desk.rows[0]["id"]
    desk.type("a medias")
    desk.create("blank", "B", "")         # abrir otro deja guardado el primero
    desk.openDocument(first)
    assert desk.text == "a medias" and desk.draft
    desk.type("hasta el final")
    desk.close()
    other = qml_documents.DocumentsBridge(qml_nav.Nav(core=core))
    other.nav.go(f"do:learn/documents|{first}")     # desde Inicio o Ctrl+K
    assert other.text == "hasta el final" and other.draft


def test_list_filters_remove_and_missing(desk):
    desk.create("blank", "Álgebra lineal", SID)
    desk.create("lab", "Práctica", "")
    desk.close()
    desk.search("algebra")
    assert [r["title"] for r in desk.rows] == ["Álgebra lineal"]
    desk.search("")
    desk.setOnly(SID)
    assert len(desk.rows) == 1 and len(desk.filters) == 2
    gone = desk.rows[0]["id"]
    desk.openDocument(gone)
    desk.type("no debe volver")
    desk.remove(gone)
    assert not desk.opened and desk.total == 1
    desk.openDocument(gone)
    assert not desk.opened and "ya no existe" in desk.heard[-1]


def test_files(desk, tmp_path):
    src = tmp_path / "x.md"
    src.write_text("# Hola\n\ntexto", encoding="utf-8")
    desk.bring_file(str(src))
    assert desk.title == "Hola"
    for kind in ("pdf", "docx", "html", "md", "tex"):
        desk.export_to(str(tmp_path / f"o.{kind}"), kind)
        assert (tmp_path / f"o.{kind}").stat().st_size > 10, kind
    desk.export_to(str(tmp_path / "no" / "o.pdf"), "pdf")
    assert not desk.heard[-1].startswith("Guardado")
    (tmp_path / "f.png").write_bytes(png())
    assert desk.picture(str(tmp_path / "f.png")).startswith("![f](cas:")
    assert desk.picture(str(src)) == "" and "PNG" in desk.heard[-1]
    desk.bring_file(str(tmp_path / "f.png"))
    assert "No se puede editar" in desk.heard[-1]


def test_without_data(qapp):
    b = qml_documents.DocumentsBridge(qml_nav.Nav())
    for go in (b.load, b.flush, b.save, b.close, lambda: b.openDocument("x"), lambda: b.type("x"), lambda: b.restore(1), lambda: b.export("pdf")):
        go()
    assert not b.create("blank", "", "") and b.rows == [] and not b.opened


# -- pantallas -------------------------------------------------------------------------------------
@pytest.mark.parametrize("width, mode", [(1440, "light"), (390, "dark")])
def test_screens(screen, width, mode):  # noqa: F811
    widget, nav = screen("learn/documents", width=width, height=900, mode=mode)
    find = lambda name: widget.rootObject().findChild(QObject, name)  # noqa: E731
    desk = widget.rootContext().contextProperty("desk")
    assert find("noDocuments").property("visible") and _overflowing(_page(widget)) == []
    find("newDocument").clicked.emit()
    QTest.qWait(60)
    find("newTitle").setProperty("text", "Un título bastante largo para que tenga que partirse en dos líneas en el móvil")
    find("formSave").clicked.emit()
    QTest.qWait(120)
    assert desk.opened and _overflowing(_page(widget)) == []
    area = find("documentText")
    area.setProperty("text", "Una línea\n\notra $x$")
    find("putTable").clicked.emit()
    find("putBold").clicked.emit()       # sobre lo elegido: la palabra de ejemplo de la tabla
    assert area.property("text").startswith("Una línea\n\n| **Magnitud** | Valor |")
    desk.flush()
    assert desk.text == area.property("text") and [n.kind for n in desk._sheet.doc.children] == ["paragraph", "table", "paragraph"]
    if width < 900:
        assert find("writeOrSee").property("visible")
        find("writeOrSee").picked.emit(1)
    QTest.qWait(80)
    assert find("sheets").property("count") == desk.pageCount == 1 and _overflowing(_page(widget)) == []
    find("saveDocument").clicked.emit()
    find("showVersions").clicked.emit()
    QTest.qWait(80)
    _named(widget, "restoreVersion").clicked.emit()
    QTest.qWait(60)
    assert area.property("text") == desk.text
    find("backToDocuments").clicked.emit()
    QTest.qWait(80)
    assert not desk.opened and _named(widget, "documentRow") and _overflowing(_page(widget)) == []
    _named(widget, "removeDocument").clicked.emit()
    QTest.qWait(60)
    find("removeDialog").accept()
    QTest.qWait(60)
    assert desk.total == 0
