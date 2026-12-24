# SPDX-License-Identifier: MIT
"""«Documentos»: el texto, el borrador, las versiones y los ficheros; y los arreglos del Markdown que han hecho falta."""

from __future__ import annotations

import io
import random
import struct
import zipfile
import zlib

import pytest

from academic_core.application.document_desk import TEMPLATES, DocumentDesk, Sheet
from academic_core.application.forms import FormError
from academic_core.documents import ast as A
from academic_core.documents import export, render_docx, render_html, render_latex, render_markdown, templates
from academic_core.documents.markdown_parser import parse_markdown
from academic_core.documents.plaintext import to_text
from academic_core.documents.toc import toc_entries


@pytest.fixture
def core(tmp_path, monkeypatch):
    monkeypatch.setenv("ACORE_DATA_DIR", str(tmp_path / "db"))
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    return app


@pytest.fixture
def desk(core):
    return DocumentDesk(core)


@pytest.fixture
def subject(core):
    svc = core.svc
    year = svc.create_year(svc.create_degree(svc.create_university("U").stable_id, "G").stable_id, "2026-27")
    term = svc.create_term(year.stable_id, "Q1", "cuatrimestre", 1)
    return [svc.create_subject(n, term.stable_id, code=n, credits=6.0, course=1).stable_id for n in ("Uno", "Dos")]


def png(w=3, h=2) -> bytes:
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) \
        + chunk(b"IDAT", zlib.compress((b"\0" + b"\xff\0\0" * w) * h)) + chunk(b"IEND", b"")


# -- motor de documentos ---------------------------------------------------------------------------
def test_a_section_title_is_written_once():
    """Las plantillas repiten el título de la sección en su primer bloque: salía dos veces en todos los formatos."""
    doc = templates.TEMPLATES["lab-report"]()
    docx = zipfile.ZipFile(io.BytesIO(render_docx.render(doc))).read("word/document.xml").decode()
    for out in (render_markdown.render(doc), render_html.render(doc), render_latex.render(doc), export.standalone_latex(doc), docx, to_text(doc)):
        assert out.count("Procediment") == 1, out[:300]
    assert [t for _l, t, _s in toc_entries(doc)].count("Procediment") == 1
    alone = A.Document(A.Metadata(), (), (A.section("Suelta", (A.paragraph([A.text("x")]),)),))
    assert render_markdown.render(alone) == "## Suelta\n\nx\n" and "<h2>Suelta</h2>" in render_html.render(alone)


def test_nested_lists_keep_their_level():
    text = "- uno\n  - dos\n    - tres\n  - cuatro\n- cinco"
    doc = parse_markdown(text)
    (top,) = doc.children
    assert len(top.children) == 2 and [c.kind for c in top.children[0].children] == ["paragraph", "list"]
    assert render_markdown.render(doc).strip() == text
    docx = zipfile.ZipFile(io.BytesIO(render_docx.render(doc))).read("word/document.xml").decode()
    assert "      • " in docx and "   • " in docx
    mixed = parse_markdown("1. a\n   - b\n2. c").children[0]
    assert mixed.attrs["ordered"] and not mixed.children[0].children[1].attrs["ordered"]
    deep = parse_markdown("\n".join("  " * n + "- x" for n in range(3000)))    # no agota la pila
    A.validate(deep)


def test_underscores_inside_words_are_not_italics():
    (p,) = parse_markdown("V_in y V_out, pero _esto_ sí y __esto__ también").children
    assert [c.kind for c in p.children] == ["text", "emphasis", "text", "strong", "text"]
    assert p.children[0].attrs["value"] == "V_in y V_out, pero "


# -- el texto --------------------------------------------------------------------------------------
def _merged_table() -> A.Node:
    cell = lambda t, **k: A.table_cell([A.text(t)], **k)  # noqa: E731
    return A.table(None, [A.table_row([cell("alta", rowspan=2), cell("b")]), A.table_row([cell("c")])])


def test_untouched_blocks_survive_whole():
    """Una tabla con celdas unidas y una imagen con tamaño no caben en Markdown: solo se conservan si no se tocan."""
    picture = A.paragraph([A.image("cas:" + "0" * 64, "x", width=300, height=20)])
    s = Sheet(A.Document(A.Metadata(title="T"), (), (A.paragraph([A.text("uno")]), _merged_table(), A.paragraph([A.text("dos")]), picture)))
    s.write(s.text.replace("uno", "uno y medio\n\n- nuevo"))
    s.write(s.text.replace("dos", "tres"))
    s.write(s.text + "\n\nfin")
    assert [n.kind for n in s.doc.children] == ["paragraph", "list", "table", "paragraph", "paragraph", "paragraph"]
    assert s.doc.children[2] == _merged_table() and s.doc.children[4] == picture
    s.write("")
    assert s.doc.children == () and s.text == ""


def test_writing_in_pieces_gives_the_same_as_reading_it_all():
    """Contraste: tras muchos cambios al azar, los bloques son los de leer el texto entero de una vez."""
    pieces = ["# T", "hola $x_1$", "- a\n- b\n  - c", "| a | b |\n| --- | --- |\n| 1 | 2 |", "> cita", "---", "**n** y *c*", "", "\n", "1. z"]
    rng = random.Random(7)
    for _ in range(60):
        s = Sheet(parse_markdown("\n\n".join(rng.choices(pieces, k=6))))
        for _ in range(8):
            blocks = s.text.split("\n\n")
            at = rng.randrange(len(blocks) + 1)
            blocks[at:at + rng.randrange(3)] = rng.choices(pieces, k=rng.randrange(3))
            text = "\n\n".join(blocks)
            s.write(text)
            assert s.text == text
            assert render_markdown.render(s.doc) == render_markdown.render(parse_markdown(text)), text


def test_sections_open_into_titles():
    s = Sheet(templates.TEMPLATES["lecture-notes"]())
    assert s.text.startswith("# Apunts — Tema\n\n## Objectius\n\n…\n\n## Conceptes clau")
    assert s.to_print() is s.doc      # ya empieza por su título
    s.write("solo texto")
    s.entitle("  Un   título ")
    assert render_markdown.render(s.to_print()) == "# Un título\n\nsolo texto\n"


# -- guardar ---------------------------------------------------------------------------------------
@pytest.mark.parametrize("template", TEMPLATES)
def test_templates_open_and_save(desk, template):
    doc_id = desk.create(template)
    sheet, draft = desk.open(doc_id)
    assert not draft and sheet.text == TEMPLATES[template][3] and sheet.doc.meta.title == TEMPLATES[template][2]
    assert desk.save(doc_id, sheet) == (1, False) and desk.problems(sheet) == []


def test_draft_versions_and_restore(desk, core):
    doc_id = desk.create("blank", "Tema 1")
    sheet, _ = desk.open(doc_id)
    sheet.write("primera")
    desk.keep(doc_id, sheet)
    again, draft = DocumentDesk(core).open(doc_id)
    assert draft and again.text == "primera" and len(desk.versions(doc_id)) == 1
    assert desk.save(doc_id, again) == (2, True)
    assert desk.open(doc_id)[1] is False
    again.write("segunda")
    desk.save(doc_id, again)
    assert [n for n, _ in desk.versions(doc_id)] == [3, 2, 1]
    assert desk.version(doc_id, 2).text == "primera" and desk.version(doc_id, 1).text == ""
    again.entitle(" ")
    with pytest.raises(FormError, match="título"):
        desk.save(doc_id, again)


def test_a_broken_draft_does_not_block_the_document(desk, core):
    doc_id = desk.create("notes")
    desk.keep(doc_id, desk.open(doc_id)[0])
    path = core.authoring._auto_path(doc_id)
    for damage in (b"{", b"[]", b'{"children": 3}', b"\xff\xfe", b'{"a": null}'):
        path.write_bytes(damage)
        sheet, draft = desk.open(doc_id)
        assert not draft and sheet.text == TEMPLATES["notes"][3], damage


def test_subject_list_search_and_forget(desk, core, subject):
    a, b = desk.create("blank", "Álgebra", subject[0]), desk.create("notes", "Otro")
    assert {i.title: i.subject_id for i in desk.items()} == {"Álgebra": subject[0], "Otro": ""}
    desk.put_in(a, subject[1])
    desk.put_in(b, "")
    assert desk.subject_of(a) == subject[1]
    desk.put_in(a, "")
    assert desk.subject_of(a) == ""
    sheet = desk.open(b)[0]
    sheet.write("la palabra murciélago")
    desk.save(b, sheet)
    from academic_core.application.palette import inside_documents
    assert [e.go for e in inside_documents(core, "murciélago")] == [f"do:learn/documents|{b}"]
    desk.forget(b)
    assert [i.id for i in desk.items()] == [a] and inside_documents(core, "murciélago") == []
    with pytest.raises(FormError):
        desk.open(b)


# -- ficheros --------------------------------------------------------------------------------------
def test_bring_a_file(desk, tmp_path):
    md = tmp_path / "apuntes.md"
    md.write_bytes("# Señales\n\nmás".encode("cp1252"))        # guardado por un editor viejo
    doc_id, warnings = desk.bring(md)
    assert desk.open(doc_id)[0].text == "# Señales\n\nmás" and not warnings and desk.items()[0].title == "Señales"
    word = tmp_path / "informe.docx"
    word.write_bytes(desk.export(desk.open(doc_id)[0], "docx"))
    assert "Señales" in desk.open(desk.bring(word)[0])[0].text
    for name in ("foto.png", "sin"):
        (tmp_path / name).write_bytes(b"x")
        with pytest.raises(FormError):
            desk.bring(tmp_path / name)


def test_pictures_and_exports(desk, tmp_path):
    (tmp_path / "mi [foto].png").write_bytes(png())
    (tmp_path / "no.png").write_bytes(b"nada")
    with pytest.raises(FormError, match="PNG"):
        desk.picture(tmp_path / "no.png")
    s = Sheet(parse_markdown("V_in: " + desk.picture(tmp_path / "mi [foto].png") + "\n\n$$x^2$$"))
    s.entitle("Con foto")
    assert desk.problems(s) == []
    md = desk.export(s, "md").decode()
    assert md.startswith("# Con foto\n\n") and "](data:image/png;base64," in md and "cas:" not in md
    assert b"data:image/png;base64," in desk.export(s, "html") and b"<math" in desk.export(s, "html")
    assert any(n.startswith("word/media/") for n in zipfile.ZipFile(io.BytesIO(desk.export(s, "docx"))).namelist())
    assert b"\\begin{document}" in desk.export(s, "tex")
    with pytest.raises(FormError):
        desk.export(s, "xyz")
    s.write("![x](cas:" + "0" * 64 + ")\n\n$\\frac{a$\n\n# A\n\n### B")
    assert desk.problems(s) == ["Falta el fichero de una imagen.", "En una fórmula no cuadran las llaves { }.", "Un título baja más de un nivel de golpe."]
