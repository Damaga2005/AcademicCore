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
from academic_core.documents import ast as A  # noqa: E402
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


def _tops(pages):
    from academic_core.ui.document_pages import HEIGHT, MARGIN, _top
    room, block, out = HEIGHT - 2 * MARGIN, pages.text.begin(), {}
    while block.isValid():
        out[block.text()] = int(_top(pages.text.documentLayout(), block) // room)
        block = block.next()
    return out


def _pages(text: str) -> DocumentPages:
    return DocumentPages(Sheet(parse_markdown(text)).doc, lambda ref: png(4000, 10) if ref.endswith("1") else None)


# -- páginas ---------------------------------------------------------------------------------------
def test_a_long_line_of_code_is_not_cut(qapp):
    pages = _pages("```\n" + "palabra " * 60 + "\n```")
    block = pages.text.begin()
    while not block.text().strip():
        block = block.next()
    assert block.layout().lineCount() > 1


def test_a_title_is_never_left_alone_at_the_foot(qapp):
    moved = 0
    for lines in range(20, 45):
        for title, after in (("## Fin", "Texto"), ("**Fin**", "Texto"), ("## Fin", "| Texto |\n|---|\n| 1 |")):
            tops = _tops(_pages("\n\n".join([f"renglón {i}" for i in range(lines)] + [title, after])))
            assert tops["Fin"] == tops["Texto"], (lines, title)
            moved += tops["Fin"] > tops[f"renglón {lines - 1}"]
    assert moved >= 3


@pytest.mark.parametrize("asked,shown", [({"width": 200}, (200, 100)), ({"height": 50}, (100, 50)), ({}, (400, 200)), ({"width": 90, "height": 90}, (90, 90))])
def test_a_picture_keeps_its_shape(qapp, asked, shown):
    doc = Sheet(parse_markdown("")).doc
    from dataclasses import replace
    pages = DocumentPages(replace(doc, children=(A.paragraph([A.image("cas:1", **asked)]),)), lambda _ref: png(400, 200))
    form = pages.text.begin().begin().fragment().charFormat().toImageFormat()
    assert (round(form.width()), round(form.height())) == shown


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


def test_no_page_is_blank_or_starts_with_a_stray_heading(qapp):
    """Ni hojas en blanco, ni títulos solos, ni la cabecera de una tabla repetida sin filas; y nada fuera de la última página."""
    from random import Random

    from PySide6.QtGui import QTextTable

    from academic_core.ui.document_pages import _top
    moved = 0
    for seed in (1, 11, 15, 19, 27, 34, 48, 51, 60, 61):
        r = Random(seed)
        parts = ["palabra " * r.randint(1, 200)]
        for k in range(r.randint(3, 14)):
            parts += [f"**Tabla {k}**", "| a | b |\n|---|---|\n" + "| 1 | 2 |\n" * r.randint(1, 14)]
            if r.random() < 0.4:
                parts.append("texto " * r.randint(1, 120))
        pages = _pages("\n\n".join(parts))
        layout, room = pages.text.documentLayout(), pages.text.pageSize().height()
        for n in range(pages.count):
            image = pages.image(n, 200)
            assert min(image.pixelColor(x, y).lightness() for y in range(16, 262) for x in range(18, 182, 2)) < 235, (seed, n)
        for frame in pages.text.rootFrame().childFrames():
            if isinstance(frame, QTextTable):
                last = layout.blockBoundingRect(frame.cellAt(frame.rows() - 1, 0).firstCursorPosition().block())
                assert layout.frameBoundingRect(frame).bottom() // room == last.bottom() // room, seed
        block, tops = pages.text.begin(), []
        while block.isValid():
            tops.append(layout.blockBoundingRect(block).top())
            if block.text().startswith("Tabla ") and block.next().isValid():
                assert _top(layout, block) // room == _top(layout, block.next()) // room, seed
                moved += block.blockFormat().topMargin() > 20
            block = block.next()
        count = pages.count
        pages.text.markContentsDirty(0, pages.text.characterCount())        # colocado de cero, lo mismo
        block = pages.text.begin()
        for top in tops:
            assert abs(layout.blockBoundingRect(block).top() - top) < 1, seed
            block = block.next()
        assert pages.text.pageCount() == count and tops[-1] < count * room
    assert moved >= 3


def test_a_title_after_a_table_that_ends_in_an_empty_cell_keeps_its_place(qapp):
    """Qt no contaba el margen de lo que va detrás de esa tabla: el título salía pegado y, al pie, se quedaba solo."""
    from PySide6.QtGui import QTextTable
    from academic_core.ui import document_pages as DP
    room, places = DP.HEIGHT - 2 * DP.MARGIN, {}
    for last in ("2", ""):
        for rows in range(16, 27):
            pages = _pages("| a | b |\n|---|---|\n" + "| 1 | 2 |\n" * rows + f"| 1 | {last} |\n\n**Otra**\n\n| a | b |\n|---|---|\n| 1 | 2 |\n| 1 | 2 |\n| 1 | 2 |\n")
            layout_ = pages.text.documentLayout()
            _first, second = [f for f in pages.text.rootFrame().childFrames() if isinstance(f, QTextTable)]
            title = pages.text.find("Otra").block()
            top, next_row = DP._top(layout_, title), DP._top(layout_, second.firstCursorPosition().block())
            assert int(top // room) == int(next_row // room), (last, rows)
            places.setdefault(rows, set()).add(round(top))
    assert all(len(p) == 1 for p in places.values()), places      # con la casilla vacía o llena, en el mismo sitio
