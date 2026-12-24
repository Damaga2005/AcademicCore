"""Office formats, legacy encodings, search, batch import and PDF structure."""

from __future__ import annotations

import io
import zipfile
from collections import Counter

import pytest

from academic_core.application.facade import AcademicApp
from academic_core.application.ingest_batch import folder_files, import_folder
from academic_core.config import Settings
from academic_core.documents import ast as A
from academic_core.documents import dispatch
from academic_core.documents.decode import decode_text
from academic_core.documents.pdf_text import repair
from academic_core.documents.plaintext import rows_as_lines, to_text
from academic_core.pdf.engine import NativePDFBackend, PDFEngine
from academic_core.pdf.layout import blocks, strip_running

P = 'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"'
AN = 'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"'
W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'


def _zip(members: dict[str, str]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for name, data in members.items():
            z.writestr(name, data)
    return buf.getvalue()


def _slide(title: str, body: str) -> str:
    shape = ('<p:sp><p:nvSpPr><p:nvPr>{ph}</p:nvPr></p:nvSpPr><p:txBody><a:p><a:r><a:t>{t}</a:t></a:r></a:p>'
             '</p:txBody></p:sp>')
    return (f'<p:sld {P} {AN}><p:cSld><p:spTree>' + shape.format(ph='<p:ph type="title"/>', t=title)
            + shape.format(ph="", t=body) + '</p:spTree></p:cSld></p:sld>')


def _pptx() -> bytes:
    return _zip({"ppt/slides/slide2.xml": _slide("Histeresis", "umbral doble"),
                 "ppt/slides/slide1.xml": _slide("Comparadores", "salida saturada")})


def _docx() -> bytes:
    cell = "<w:tc><w:p><w:r><w:t>{}</w:t></w:r></w:p></w:tc>"
    rows = "".join(f"<w:tr>{cell.format(a)}{cell.format(b)}</w:tr>" for a, b in (("Examen final", "60%"),
                                                                                ("Practicas", "40%")))
    return _zip({"word/document.xml":
                 f'<w:document {W}><w:body><w:p><w:r><w:t>Transformada de Laplace</w:t></w:r></w:p>'
                 f'<w:tbl>{rows}</w:tbl></w:body></w:document>'})


def _odt() -> bytes:
    ns = ('xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" '
          'xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0"')
    return _zip({"content.xml": f'<office:document-content {ns}><office:body><office:text>'
                                '<text:h text:outline-level="1">Semiconductores</text:h>'
                                '<text:p>nivel de <text:span>Fermi</text:span> intrinseco</text:p>'
                                '</office:text></office:body></office:document-content>'})


@pytest.fixture
def core(tmp_path, monkeypatch):
    monkeypatch.setenv("ACORE_DATA_DIR", str(tmp_path / "data"))
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    yield app


def test_pptx_slides_in_order():
    doc, _w, name, _v = dispatch.parse(_pptx(), "t.pptx")
    assert name == "pptx" and [s.attrs["title"] for s in doc.children] == ["1. Comparadores", "2. Histeresis"]
    assert "salida saturada" in to_text(doc)


def test_docx_rows_stay_on_one_line():
    doc, *_ = dispatch.parse(_docx(), "g.docx")
    assert "Examen final  60%" in to_text(doc)
    assert "table" not in [n.kind for n in rows_as_lines(doc).children]


def test_odt_headings_and_nested_text():
    doc, *_ = dispatch.parse(_odt(), "a.odt")
    assert [n.kind for n in doc.children] == ["heading", "paragraph"] and "Fermi intrinseco" in to_text(doc)


def test_entity_declarations_are_rejected():
    bomb = '<!DOCTYPE x [<!ENTITY a "aaaa">]><office:x xmlns:office="o">&a;</office:x>'
    with pytest.raises(Exception, match="SECURITY"):
        dispatch.parse(_zip({"content.xml": bomb}), "a.odt")


def test_legacy_encoding_is_read():
    assert decode_text("tensión àèç".encode("cp1252")) == "tensión àèç"
    assert decode_text("hola".encode("utf-16")) == "hola"
    assert decode_text(b"\x00\x01\x02") is None


def test_office_files_are_searchable_and_buildable(core, tmp_path):
    folder = tmp_path / "apuntes"
    (folder / "sub").mkdir(parents=True)
    (folder / "temas.pptx").write_bytes(_pptx())
    (folder / "sub" / "guia.docx").write_bytes(_docx())
    (folder / "sub" / "viejo.txt").write_bytes("señal periódica".encode("cp1252"))
    (folder / ".oculto").write_text("x")
    (folder / "setup.exe").write_bytes(b"MZ")
    (folder / "malo.zip").write_bytes(b"PK\x03\x04 roto")
    report = import_folder(core.ingest, folder)
    assert (report.imported, report.skipped, [n for n, _ in report.failed]) == (3, 1, ["malo.zip"])
    assert import_folder(core.ingest, folder).duplicates == 3
    for query in ("saturada", "Laplace", "periódica", "comparador"):
        assert core.fts.search(query), query
    sid = core.fts.search("Laplace")[0]["stable_id"]
    built = core.documents.build(sid)
    assert built["parser"] == "docx-adapter" and built["blocks"] == 2
    assert "Laplace" in core.documents.render_markdown(sid, 1, "docx-adapter")


def test_title_hits_rank_first_and_quotes_mean_phrase(core):
    core.ingest.import_bytes(b"una nota sobre filtros y algo de laplace y mas", "a.txt")
    core.ingest.import_bytes(b"# laplace\ntexto", "laplace.md")
    assert core.fts.search("laplace")[0]["title"] == "laplace"
    assert core.fts.search('"sobre filtros"') and not core.fts.search('"filtros sobre"')


def test_scanned_pdf_becomes_searchable_and_survives_reindex(core, monkeypatch):
    Image = pytest.importorskip("PIL.Image")
    buf = io.BytesIO()
    Image.new("RGB", (100, 100), "white").save(buf, "PDF")
    rep = core.ingest.import_bytes(buf.getvalue(), "escaneo.pdf")
    monkeypatch.setattr("academic_core.application.documents.available_ocr", lambda: lambda png: "amperimetro")
    assert not core.fts.search("amperimetro")
    core.documents.build(rep.stable_id)
    assert core.fts.search("amperimetro")
    core.ingest.reindex()
    assert core.fts.search("amperimetro")


def test_running_headers_and_page_numbers_removed():
    pages = [f"Apuntes de Circuitos\ncontenido {w}\nmas texto {w}\nfin {w}\n{n}"
             for n, w in enumerate(("uno", "dos", "tres", "cuatro"), 1)]
    cleaned, removed = strip_running(pages)
    assert removed == 8 and cleaned[0] == "contenido uno\nmas texto uno\nfin uno"


def test_structure_from_running_text():
    text = ("2.1 Amplificador operacional\nEl amplificador tiene ganancia muy alta y se usa con realimenta-\n"
            "ción negativa en casi todos los montajes habituales.\n• entrada inversora\n• entrada no inversora\n"
            "y su corriente es nula.\n1. Abrir el fichero.\n2. Compilar.")
    got = blocks(text)
    assert [n.kind for n in got] == ["heading", "paragraph", "list", "paragraph", "paragraph"]
    assert got[0].attrs["level"] == 3 and "realimentación" in got[1].children[0].attrs["value"]
    assert len(got[2].children) == 2 and "corriente es nula" in to_text(A.Document(children=(got[2],)))
    A.validate(A.Document(children=tuple(got)))


def test_nothing_but_furniture_is_lost():
    text = "Primera linea\nV = I R\nTABLA DE VALORES\n10 ohm"
    joined = " ".join(to_text(A.Document(children=tuple(blocks(text)))).split())
    assert joined == " ".join(text.split())


def test_folder_listing_does_not_follow_links(tmp_path):
    (tmp_path / "fuera").mkdir()
    (tmp_path / "fuera" / "s.txt").write_text("x")
    inside = tmp_path / "dentro"
    inside.mkdir()
    try:
        (inside / "enlace").symlink_to(tmp_path / "fuera", target_is_directory=True)
        (inside / "s2").symlink_to(tmp_path / "fuera" / "s.txt")
    except OSError:
        pytest.skip("symlinks not available")
    assert folder_files(inside) == ([], 0)


def test_pdf_document_keeps_every_word():
    canvas = pytest.importorskip("reportlab.pdfgen.canvas")
    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    for page in range(1, 5):
        c.drawString(72, 800, "Curso de prueba")
        c.drawString(72, 700, f"Contenido propio de la hoja {'abcd'[page - 1]}.")
        c.drawString(300, 40, str(page))
        c.showPage()
    c.save()
    doc = PDFEngine(NativePDFBackend()).to_document(buf.getvalue())
    text = to_text(doc)
    assert "Curso de prueba" not in text and all(f"hoja {x}." in text for x in "abcd")
    assert any("removed" in w for w in doc.history[0]["warnings"])


def test_xlsx_inline_and_rich_shared_strings():
    ns = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
    rel = 'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"'
    data = _zip({
        "xl/workbook.xml": f'<workbook {ns} {rel}><sheets><sheet name="N" r:id="r1"/></sheets></workbook>',
        "xl/_rels/workbook.xml.rels": '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/'
                                      'relationships"><Relationship Id="r1" Target="worksheets/sheet1.xml"/>'
                                      '</Relationships>',
        "xl/sharedStrings.xml": f'<sst {ns}><si><r><t>Poten</t></r><r><t>cia</t></r></si><si><t>Masa</t></si></sst>',
        "xl/worksheets/sheet1.xml": f'<worksheet {ns}><sheetData><row><c r="A1" t="s"><v>0</v></c>'
                                    '<c r="B1" t="s"><v>1</v></c></row><row><c r="A2" t="inlineStr"><is><t>Ana'
                                    '</t></is></c><c r="B2"><v>7.5</v></c></row></sheetData></worksheet>'})
    text = to_text(dispatch.parse(data, "c.xlsx")[0])
    assert "Potencia  Masa" in text and "Ana  7.5" in text


def test_files_written_by_openpyxl_and_python_docx():
    openpyxl = pytest.importorskip("openpyxl")
    docx = pytest.importorskip("docx")
    book, out = openpyxl.Workbook(), io.BytesIO()
    book.active.append(["Alumno", "Nota"])
    book.active.append(["Ana", 7.5])
    book.save(out)
    assert "Alumno  Nota" in to_text(dispatch.parse(out.getvalue(), "c.xlsx")[0])
    document, out = docx.Document(), io.BytesIO()
    document.add_heading("Filtros activos", 1)
    document.add_paragraph("frecuencia de corte")
    document.save(out)
    doc = dispatch.parse(out.getvalue(), "a.docx")[0]
    assert doc.children[0].kind == "heading" and "frecuencia de corte" in to_text(doc)


def test_odp_slides_without_page_number_fields():
    ns = ('xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" '
          'xmlns:draw="urn:oasis:names:tc:opendocument:xmlns:drawing:1.0" '
          'xmlns:presentation="urn:oasis:names:tc:opendocument:xmlns:presentation:1.0" '
          'xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0"')
    frame = '<draw:frame presentation:class="{c}"><draw:text-box><text:p>{t}</text:p></draw:text-box></draw:frame>'
    page = "<draw:page>" + frame.format(c="title", t="Diodos") + frame.format(c="page-number", t="99") + "</draw:page>"
    data = _zip({"content.xml": f"<office:document-content {ns}><office:body><office:presentation>{page}{page}"
                                "</office:presentation></office:body></office:document-content>"})
    doc = dispatch.parse(data, "b.odp")[0]
    assert [n.attrs["title"] for n in doc.children] == ["Slide 1", "Slide 2"] and "99" not in to_text(doc)


def test_rtf_keeps_text_and_drops_markup_and_pictures():
    rtf = (b"{\\rtf1\\ansi\\ansicpg1252{\\fonttbl{\\f0 Calibri;}}\\uc1 Teorema espectral\\par "
           b"matriz sim\\'e9trica \\u945? y {\\b base} ortonormal\\par{\\pict\\wmetafile8 0102abff}fin}")
    doc = dispatch.parse(rtf, "t.rtf")[0]
    assert to_text(doc) == "Teorema espectral\nmatriz simétrica α y base ortonormal\nfin"


def test_valid_zip_is_imported_through_the_app(core):
    report = core.ingest.import_bytes(_zip({"notas.txt": "condensador en serie"}), "p.zip")
    assert report.kind == "zip" and core.fts.search("condensador")


def test_build_output_is_left_out_of_folder_imports(tmp_path):
    (tmp_path / "main.o").write_bytes(b"\x7fELF")
    (tmp_path / "main.c").write_text("int main(void){return 0;}")
    paths, skipped = folder_files(tmp_path)
    assert [p.name for p in paths] == ["main.c"] and skipped == 1


def test_tex_accents_are_recomposed():
    broken = "Integraci´ o de S` eries, m´ ınim relatiu, ling¨ u´ ıstica, fran¸ca, funci´ on i ﬁnal"
    assert repair(broken) == "Integració de Sèries, mínim relatiu, lingüística, frança, función i final"
    assert repair("usa `a` en el código") == "usa `a` en el código"


@pytest.mark.parametrize("line", ["14. Tres cuerpos A, B y C de capacidades distintas", "90 Integrals de linia 101",
                                  "8.6. EL TEOREMA DE GAUSS 101", "MAX_TAS", "CGAAGCTGAGTGGCTCGCGCTTCG", "1 A B A B"])
def test_statements_and_running_headers_are_not_headings(line):
    assert [n.kind for n in blocks(line)] != ["heading"]


@pytest.mark.parametrize("title", ["2 Primitives", "1.5 Conjunts compactes", "LLEI DE GAUSS", "RESOLUCIÓ"])
def test_real_titles_stay_headings(title):
    assert [n.kind for n in blocks(title)] == ["heading"]


def test_prose_in_columns_is_not_a_table():
    from academic_core.pdf.tables import split_blocks

    text = "(a)    a = 0    ib = 1\n(b)    a = 1    ib = 1\n(c)    a = |x|    ib = 1\n(d)    a = 1    ib = 0\n"
    assert [k for k, _ in split_blocks(text)] == ["text"]


def test_ocr_noise_is_discarded():
    from academic_core.infrastructure.pdf_ocr import reliable_text

    def row(line, word, conf, text):
        return f"5\t1\t1\t1\t{line}\t{word}\t0\t0\t1\t1\t{conf}\t{text}"

    tsv = "\n".join(["header", row(1, 1, 96, "Examen"), row(1, 2, 91, "parcial"), row(2, 1, 31, "Ela"),
                     row(2, 2, 22, "fp"), row(2, 3, 40, "Gi")])
    assert reliable_text(tsv) == "Examen parcial"


def test_read_scans_builds_only_unread_pdfs(core, monkeypatch):
    Image = pytest.importorskip("PIL.Image")
    buf = io.BytesIO()
    Image.new("RGB", (100, 100), "white").save(buf, "PDF")
    core.ingest.import_bytes(buf.getvalue(), "escaneo.pdf")
    core.ingest.import_bytes(b"texto normal", "n.txt")
    monkeypatch.setattr("academic_core.application.documents.available_ocr", lambda: lambda png: "osciloscopio")
    got = core.documents.read_scans()
    assert (got["pending"], got["read"], got["failed"]) == (1, 1, 0)
    assert core.fts.search("osciloscopio") and core.documents.unread_scans() == []


def test_symbol_font_hyphen_breaks_and_junk():
    broken = "\uf072 \uf03d m/V, \uf0f2 f\ue123, expli\ufffe\ncació\x04 y /H11005 fin\n\uf0b7 punto"
    assert repair(broken) == "ρ = m/V, ∫ f, explicació y  fin\n• punto"


def test_leftover_accents_are_removed():
    assert repair("Es ´ clar: la Secció´ és ´ aquesta, es´ 2") == "És clar: la Secció és  aquesta, és 2"


def test_pdfium_is_used_and_pypdf_is_the_fallback(monkeypatch):
    from academic_core.pdf import pdfium

    if not pdfium.available():
        pytest.skip("pypdfium2 not installed")
    canvas = pytest.importorskip("reportlab.pdfgen.canvas")
    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    c.drawString(72, 700, "Teorema de Gauss")
    c.save()
    backend = NativePDFBackend()
    assert backend.extract_pages(buf.getvalue())[0].strip() == "Teorema de Gauss"
    assert backend.render_page(buf.getvalue(), 0).startswith(b"\x89PNG")
    monkeypatch.setattr(pdfium, "available", lambda: False)
    assert backend.extract_pages(buf.getvalue())[0].strip() == "Teorema de Gauss"


def test_page_with_only_vector_drawing_is_rendered_for_ocr():
    from academic_core.pdf import pdfium

    canvas = pytest.importorskip("reportlab.pdfgen.canvas")
    if not pdfium.available():
        pytest.skip("pypdfium2 not installed")
    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    c.line(72, 700, 300, 700)
    c.save()
    doc = PDFEngine(NativePDFBackend()).to_document(buf.getvalue(), ocr=lambda png: "trazo leído")
    assert "trazo leído" in to_text(doc)


def test_large_course_archive_is_accepted(core):
    data = _zip({f"p{n}/notas{n}.txt": f"apunte{n}" for n in range(1500)})
    assert core.ingest.import_bytes(data, "curso.zip").kind == "zip"
    assert core.fts.search("apunte1499")


def test_contents_page_becomes_one_entry_per_line():
    got = blocks("2.1 Posición ........ 30\n2.2 Momento cinético . . . . . . . 34\nel texto sigue aquí.")
    assert [n.kind for n in got] == ["list", "paragraph"] and len(got[0].children) == 2
    assert "Posición … 30" in to_text(A.Document(children=(got[0],)))


def test_mt_extra_accents_are_not_read_as_greek():
    from academic_core.documents import symbol_font as sf

    assert sf.is_accent_font("MT-Extra", Counter()) and sf.is_accent_font("F4", Counter({0xF072: 90, 0xF03D: 1}))
    assert not sf.is_accent_font("F3", Counter({0xF072: 5, 0xF03D: 9}))
    assert not sf.is_accent_font("SymbolMT", Counter({0xF072: 9}))
    text = "v\uf072 y \uf072 \uf029 densidad \uf072"
    assert repair(sf.accents(text, [True, True, True, False])) == "v\u20d7 y   densidad ρ"
    assert sf.accents("Dado v\n\uf072\nes tangente", [True]) == "Dado v\nes tangente"


def test_library_entries_show_folder_and_snippet(core, tmp_path):
    from academic_core.application.library_view import entries, folder_of, original_file

    assert folder_of("C:\\uni\\Cálculo\\Teoría\\tema1.pdf") == "Cálculo / Teoría"
    folder = tmp_path / "Cálculo" / "Teoría"
    folder.mkdir(parents=True)
    (folder / "tema1.txt").write_text("teorema de Stokes y flujo")
    core.ingest.import_file(folder / "tema1.txt")
    (entry,) = entries(core.records, core.fts, "stokes")
    assert entry.folder == "Cálculo / Teoría" and "Stokes" in entry.snippet and "»" not in entry.snippet and not entry.partial
    (some,) = entries(core.records, core.fts, "stokes inexistente")
    assert some.partial
    assert original_file(core.records, core.blobs, entry.stable_id).read_text() == "teorema de Stokes y flujo"


def test_scripts_are_never_handed_to_the_system(core):
    from academic_core.application.library_view import original_file

    rep = core.ingest.import_bytes(b"print(1)", "a.py")
    with pytest.raises(ValueError, match="no se abre"):
        original_file(core.records, core.blobs, rep.stable_id)


def test_split_exponents_and_geminated_l_are_rejoined():
    assert repair("circumferència x\n2 + y\n2 = R2\n, z = 0") == "circumferència x2 + y2 = R2, z = 0"
    assert repair("C, el.\nlipse i col.laboració") == "C, el·lipse i col·laboració"
    assert repair("apartado a\n2 ejercicios resueltos") == "apartado a\n2 ejercicios resueltos"


def test_preview_highlights_the_query_and_escapes_content(core):
    from academic_core.application.library_preview import matches, preview_html

    assert [("Teorema de Stokes"[a:b]) for a, b in matches("Teorema de Stokes", "teorema de stokes")] == [
        "Teorema", "Stokes"]
    assert matches("integración", "integracion") == [(0, 11)]
    rep = core.ingest.import_bytes(b"<script>x()</script>\n" + b"relleno\n" * 200 + b"flujo de Stokes", "n.txt")
    page = preview_html(core.records, core.fts, core.documents, rep.stable_id, "stokes")
    assert 'name="hit"' in page and "Stokes</span>" in page and "<script>" not in page and "1 coincidencia" in page
    assert "&lt;script&gt;" in preview_html(core.records, core.fts, core.documents, rep.stable_id)


def test_scanned_pages_are_read_once_each_and_in_order():
    from academic_core.pdf.engine import _read_pages

    class Backend:
        def render_page(self, data, page, dpi=200):
            return str(page).encode()

    seen = []

    def ocr(png):
        seen.append(png)
        if png == b"3":
            raise RuntimeError("unreadable")
        return f"page {png.decode()} "

    out = _read_pages(Backend(), b"", list(range(11)), [], ocr)
    assert list(out) == list(range(11)) and sorted(seen) == sorted(str(i).encode() for i in range(11))
    assert out[10] == ["page 10"] and out[3] == [""]


def test_import_and_reindex_keep_one_index_row_per_resource(core, tmp_path):
    from academic_core.application.ingest_batch import import_files

    path = tmp_path / "n.txt"
    path.write_text("condensador")
    import_files(core.ingest, [path])
    path.write_text("condensador y bobina")
    assert import_files(core.ingest, [path]).new_versions == 1
    assert len(core.fts.search("condensador")) == 1 and core.fts.search("bobina")
    core.ingest.reindex()
    core.ingest.reindex()
    assert len(core.fts.search("condensador")) == 1


def test_pdfium_is_really_what_reads_the_pdf():
    """A silent fallback to pypdf would pass every content test and be ten times slower."""
    pytest.importorskip("pypdfium2")
    canvas = pytest.importorskip("reportlab.pdfgen.canvas")
    import io

    from academic_core.pdf import pdfium
    from academic_core.resources.adapters import _pdfium_texts

    buffer = io.BytesIO()
    page = canvas.Canvas(buffer)
    page.drawString(72, 700, "condensador")
    page.save()
    assert pdfium.page_texts(buffer.getvalue()) == ["condensador"]
    assert _pdfium_texts(buffer.getvalue()) == (["condensador"], 1)


def test_tall_bracket_leftovers_do_not_split_the_text():
    assert repair("A =\n\x0c\n\x0c\n1 0\x0c\n\x0c") == "A =\n1 0\n"


def test_fragments_of_one_visual_line_are_joined():
    pytest.importorskip("pypdfium2")
    canvas = pytest.importorskip("reportlab.pdfgen.canvas")
    import io

    from academic_core.pdf import pdfium

    buffer = io.BytesIO()
    page = canvas.Canvas(buffer)
    page.drawString(72, 700, "x")
    page.setFont("Helvetica", 8)
    page.drawString(79, 705, "2")  # exponent
    page.setFont("Helvetica", 12)
    page.drawString(72, 660, "segunda línea")
    page.drawString(400, 660, "")
    page.drawString(72, 640, "tercera")
    page.save()
    assert pdfium.page_texts(buffer.getvalue())[0].split("\n") == ["x2", "segunda línea", "tercera"]
    assert repair("Aquests s on´ els punts") == "Aquests són els punts"


def _two_page_pdf() -> bytes:
    canvas = pytest.importorskip("reportlab.pdfgen.canvas")
    import io

    buffer = io.BytesIO()
    page = canvas.Canvas(buffer)
    page.drawString(72, 700, "introducción")
    page.showPage()
    page.drawString(72, 700, "teorema de Stokes")
    page.save()
    return buffer.getvalue()


def test_page_view_opens_at_the_match_and_highlights_it(core):
    pytest.importorskip("pypdfium2")
    import io

    from PIL import Image

    from academic_core.application.library_preview import PageViewer

    rep = core.ingest.import_bytes(_two_page_pdf(), "s.pdf")
    viewer = PageViewer(core.records, core.blobs, rep.stable_id)
    assert viewer.count == 2 and viewer.first_match("stokes") == 1 and viewer.first_match("") == 0

    def yellow(png):
        colours = Image.open(io.BytesIO(png)).convert("RGB").getcolors(1 << 20)
        return sum(n for n, (r, g, b) in colours if r > 200 and g > 180 and b < 120)

    assert yellow(viewer.png(1, "stokes")) > 100 and yellow(viewer.png(1)) == 0


def test_a_pdf_exports_as_itself_or_as_pictures_of_its_pages(core):
    pytest.importorskip("pypdfium2")
    import io
    import zipfile

    data = _two_page_pdf()
    rep = core.ingest.import_bytes(data, "s.pdf")
    assert core.documents.original_pdf(rep.stable_id) == data
    page = core.documents.export_pages(rep.stable_id, "html").decode("utf-8")
    assert page.count("data:image/png;base64,") == 2 and "cas:" not in page
    package = zipfile.ZipFile(io.BytesIO(core.documents.export_pages(rep.stable_id, "docx")))
    assert [n for n in package.namelist() if n.startswith("word/media/")] == [
        "word/media/image1.png", "word/media/image2.png"]
    text = core.ingest.import_bytes(b"hola", "n.txt")
    assert core.documents.original_pdf(text.stable_id) is None
    with pytest.raises(ValueError, match="copia fiel"):
        core.documents.export_pages(text.stable_id, "html")


def test_word_powers_stay_text_not_loose_equations():
    import xml.etree.ElementTree as ET

    from academic_core.documents.docx_adapter import _W, _run

    run = ET.fromstring(f'<w:r xmlns:w="{_W[1:-1]}"><w:rPr><w:vertAlign w:val="superscript"/></w:rPr>'
                        "<w:t xml:space=\'preserve\'>−12 </w:t></w:r>")
    (node,) = _run(run)
    assert node.kind == "text" and node.attrs["value"] == "⁻¹² "


def _line(text, left, baseline, size=10.0, font="CMR10"):
    from academic_core.documents.pdf_hybrid import Glyph

    return [Glyph(c, left + 5 * i, baseline, left + 5 * i + 4, baseline + 0.7 * size, size, baseline, font)
            for i, c in enumerate(text)]


def test_editable_pdf_keeps_prose_as_text_and_formulas_as_pictures():
    from academic_core.documents import pdf_hybrid as H

    prose = _line("Sea la funcion continua", 72, 700) + _line("2", 190, 704, 7.0)
    fraction = _line("x+1", 200, 660, font="CMMI10") + _line("x-1", 200, 649, font="CMMI10")
    arrow = _line("campo electrico S", 72, 600, font="MathematicalPi-One")
    blocks = H.page_blocks(prose + fraction + arrow)
    assert [kind for kind, _ in blocks] == ["text", "picture", "picture"]
    assert blocks[0][1] == "Sea la funcion continua²"
    placed = sum(len([g for g in r.glyphs if not g.char.isspace()]) for r in H.regions(prose + fraction + arrow))
    assert placed == sum(not g.char.isspace() for g in prose + fraction + arrow)  # nothing is lost


def test_two_column_and_empty_pages_in_editable_html():
    from academic_core.documents import pdf_hybrid as H

    left_col = [g for row in range(14) for g in _line(f"izq{row} columna izquierda", 50, 700 - 20 * row)]
    right_col = [g for row in range(14) for g in _line(f"der{row} columna derecha", 330, 700 - 20 * row)]
    # Clean two-column page -> editable paragraphs in reading order; empty page -> crop
    doc = H.build([(left_col + right_col, [], (600.0, 800.0)), ([], [], (600.0, 800.0))])
    txt = to_text(doc)
    assert "izq0 columna izquierda" in txt and "der0 columna derecha" in txt
    assert txt.index("izq0") < txt.index("der0")
    assert doc.children[-1].children[0].attrs["blob_ref"] == "crop:1:0.00:0.00:600.00:800.00"
    # Non-clean two-column page (wide background box) -> stays whole as a single crop
    bg_doc = H.build([(left_col + right_col, [(10.0, 10.0, 590.0, 790.0)], (600.0, 800.0))])
    assert [n.children[0].attrs["blob_ref"] for n in bg_doc.children] == ["crop:0:0.00:0.00:600.00:800.00"]
    # Scanned/empty page with OCR scan callback -> editable paragraphs
    scan = lambda number, size: [("Linea escaneada", 72.0, 700.0, 300.0, 712.0, (255, 255, 255), 0)]  # noqa: E731
    ocr_doc = H.build([([], [], (600.0, 800.0))], scan=scan)
    assert to_text(ocr_doc) == "Linea escaneada"


def test_editable_export_of_a_real_pdf(core):
    pytest.importorskip("pypdfium2")
    import io
    import zipfile

    rep = core.ingest.import_bytes(_two_page_pdf(), "s.pdf")
    page = core.documents.export_editable(rep.stable_id, "html").decode("utf-8")
    assert "teorema de Stokes" in page and "crop:" not in page
    package = zipfile.ZipFile(io.BytesIO(core.documents.export_editable(rep.stable_id, "docx")))
    assert "teorema de Stokes" in package.read("word/document.xml").decode("utf-8")


def test_loose_accents_tex_alphabets_and_wide_gaps():
    from academic_core.documents import pdf_hybrid as H

    accent = _line("`", 75, 705, font="CMR10")  # over the A, but drawn after the whole word
    word = _line("CALCUL", 70, 700)
    assert "".join(g.char for g in H.compose(word + accent)) == "CÀLCUL"
    line = _line("R", 72, 700, font="MSBM10") + _line(" C", 80, 700, font="CMSY10") + _line("fecha", 300, 700)
    (region,) = H.regions(line)
    assert [t for t, _, _ in H.line_runs(region, 10.0)] == ["ℝ ", "𝒞\t", "fecha"]


def test_word_from_a_pdf_keeps_page_font_colour_and_raised_text():
    import io
    import xml.etree.ElementTree as ET
    import zipfile

    from academic_core.documents import pdf_docx

    title = _line("Teorema", 72, 760, 14.0, "CMBX12")
    body = _line("Sea la funcion continua", 72, 720, font="Arial-ItalicMT") + _line("2", 188, 724, 7.0, "Arial")
    for glyph in title:
        glyph.colour = 0x1F4E79
    data = pdf_docx.render([(title + body, [], (600.0, 800.0)), ([], [], (800.0, 600.0))],
                           lambda number, box, trim=False, hide=None: (_png(), box), "t")
    xml = zipfile.ZipFile(io.BytesIO(data)).read("word/document.xml").decode("utf-8")
    ET.fromstring(xml.encode("utf-8"))
    for expected in ('w:ascii="Cambria"', "<w:b/>", "<w:i/>", 'w:ascii="Arial"', 'w:val="1F4E79"',
                     'w:val="superscript"', '<w:sz w:val="28"/>', 'w:pStyle w:val="Heading2"',
                     'w:w="12000" w:h="16000"', 'w:orient="landscape"', "<w:drawing>"):
        assert expected in xml, expected
    assert data == pdf_docx.render([(title + body, [], (600.0, 800.0)), ([], [], (800.0, 600.0))],
                                   lambda number, box, trim=False, hide=None: (_png(), box), "t")


def _png() -> bytes:
    import io

    from PIL import Image

    buffer = io.BytesIO()
    Image.new("L", (4, 4), 0).save(buffer, "PNG")
    return buffer.getvalue()


def test_a_full_page_is_squeezed_rather_than_spilled():
    from academic_core.documents import pdf_docx

    assert pdf_docx._fit([10.0, 10.0], 100.0, 50.0, 200.0) == (1.0, 1.0)
    gaps, pictures = pdf_docx._fit([40.0], 100.0, 100.0, 220.0)
    assert gaps == pytest.approx(0.5) and pictures == 1.0
    assert pdf_docx._fit([10.0], 100.0, 100.0, 180.0) == (0.0, 0.8)


def test_accent_and_position_survive_a_real_pdf(core):
    pytest.importorskip("pypdfium2")
    from academic_core.pdf import pdfium

    ((glyphs, _boxes, (width, height)), _) = pdfium.layout(_two_page_pdf())
    assert "".join(g.char for g in glyphs).startswith("introducción")
    assert glyphs[0].left == pytest.approx(72, abs=1.5) and glyphs[0].baseline == pytest.approx(700, abs=0.5)
    assert glyphs[0].size == pytest.approx(12, abs=0.1) and "Helvetica" in glyphs[0].font


def _tex(text, left, baseline, size=10.0, font="CMMI10"):
    return _line(text, left, baseline, size, font)


def test_formula_rebuilt_from_glyph_positions():
    from academic_core.documents import pdf_math

    bar = (100.0, 703.0, 120.0, 703.4)
    fraction = _tex("a", 105, 706) + _tex("b", 105, 694)
    assert pdf_math.to_latex(fraction, [bar]) == r"\frac{a}{b}"
    power = _tex("x", 72, 700) + _tex("2", 78, 704, 7.0, "CMR7") + _tex("+1", 84, 700, font="CMR10")
    assert pdf_math.to_latex(power) == "x^{2} + 1"
    integral = _tex("Z", 72, 697, font="CMEX10") + _tex("x", 80, 700) + _tex("dx", 86, 700)
    assert pdf_math.to_latex(integral) == r"\int x d x"
    prime = _tex("y", 72, 700) + _tex("0", 78, 704, 7.0, "CMSY7")
    assert pdf_math.to_latex(prime) == "y'"


@pytest.mark.parametrize("glyphs,drawings", [
    (_tex("x", 72, 700), [(70.0, 690.0, 90.0, 712.0)]),  # a drawn radical or arrow would be lost
    (_tex("n", 72, 700, font="CMEX10"), []),  # a big brace with no name
    (_tex("a=b", 72, 700) + _tex("c=d", 72, 680), []),  # two lines
    (_tex("x", 72, 700, font="Arial"), []),  # not a TeX font: codes not to be trusted
    (_tex("lim", 72, 700, font="CMR10") + _tex("n", 72, 693, 7.0), []),  # a limit set underneath
    (_tex("entonces la funcion", 72, 700, font="CMR10") + _tex("=x", 180, 700), []),  # a sentence
])
def test_formula_that_cannot_be_read_whole_stays_a_picture(glyphs, drawings):
    from academic_core.documents import pdf_math

    assert pdf_math.to_latex(glyphs, drawings) is None


def test_words_beside_a_symbol_or_around_a_gap_are_not_retyped():
    from academic_core.documents import pdf_hybrid as H

    plain = _line("titulo de la figura", 72, 760)
    beside = _line("sea x", 72, 700) + _line("=1", 98, 700, font="CMSY10")
    around = _line("vector", 72, 640) + _line("y modulo", 108, 640)
    vector = _line("B", 102, 640, font="Palatino-BoldItalic")
    glyphs = plain + beside + around + vector
    for number, part in enumerate((plain, beside[:5], beside[5:], around[:6], around[6:], vector), 1):
        for g in part:
            g.obj, g.x = number, g.left
    lifted = ["".join(g.char for g in piece).strip() for piece in H.editable_pieces(glyphs, 10.0)]
    assert "titulo de la figura" in lifted and "sea x" in lifted  # words beside a symbol are retyped
    assert not any("=" in text for text in lifted)  # the symbol itself stays painted
    assert "vector" in lifted and "y modulo" in lifted  # split around what sits in the gap


def test_two_columns_become_cells_and_a_decorated_page_is_retyped_on_top():
    import io
    import xml.etree.ElementTree as ET
    import zipfile

    from academic_core.documents import pdf_docx

    two = [g for row in range(14) for x in (50, 330) for g in _line("palabras de una columna", x, 700 - 20 * row)]
    for number, g in enumerate(two):
        g.obj, g.x = number // 23 + 1, g.left
    for boxes, expected, absent in (([], "<w:tbl>", "<wps:wsp>"),
                                    ([(20.0, 300.0, 580.0, 760.0)], "<wps:wsp>", "<w:tbl>")):
        data = pdf_docx.render([(two, boxes, (600.0, 800.0))], lambda n, box, trim=False, hide=None: (_png(), box))
        xml = zipfile.ZipFile(io.BytesIO(data)).read("word/document.xml").decode("utf-8")
        ET.fromstring(xml.encode("utf-8"))
        assert expected in xml and absent not in xml and "palabras" in xml


def test_hidden_text_leaves_the_page_and_nothing_else(core):
    pytest.importorskip("pypdfium2")
    import io

    from PIL import Image

    from academic_core.documents import pdf_hybrid as H
    from academic_core.pdf import pdfium

    data = _two_page_pdf()
    glyphs = pdfium.layout(data)[0][0]
    cutter = pdfium.Cutter(data, 72)

    def inked(png):
        return sum(1 for value in Image.open(io.BytesIO(png)).convert("L").getdata() if value < 128)

    box = (0.0, 0.0, 595.0, 842.0)
    assert inked(cutter.cut(0, box)[0]) > 50
    assert inked(cutter.cut(0, box, hide=H.origins([glyphs]))[0]) == 0
    assert inked(cutter.cut(0, box, hide=H.origins([glyphs[:3]]))[0]) > 50  # an object hides only whole


def test_matrices_systems_accents_and_signs_without_unicode():
    from academic_core.documents import pdf_math
    from academic_core.pdf import pdfium

    def big(code, left, font="CMEX10"):
        return _tex(chr(code), left, 700, font=font)

    cells = _tex("a", 80, 706) + _tex("b", 110, 706) + _tex("c", 80, 694) + _tex("d", 110, 694)
    opening, closing = big(0xE030, 70), big(0xE031, 122)
    for g in opening + closing:
        g.bottom, g.top = 688.0, 718.0
    assert pdf_math.to_latex(opening + cells + closing) == r"\begin{pmatrix} a & b \\ c & d \end{pmatrix}"
    brace = big(0xE038, 70)
    brace[0].bottom, brace[0].top = 688.0, 718.0
    assert pdf_math.to_latex(brace + cells) == r"\begin{cases} a & b \\ c & d \end{cases}"
    accent = _tex("x", 80, 700) + _tex("ˆ", 81, 704.5, font="CMR10")
    assert pdf_math.to_latex(accent) == r"\hat{x}"
    assert pdfium._slot("ABC+CMSY10", 0, 0) == "−" and pdfium._slot("CMMI10", 11, 0) == "α"
    assert pdfium._slot("CMR10", 2, 0, 0.6) == "-" and pdfium._slot("CMR10", 2, 0, 7.0) == "Θ"
    assert pdfium._slot("CMSY10", 0, 1) is None and pdfium._slot("Arial", 0, 0) is None


def test_scanned_page_retypes_only_what_was_surely_read():
    import io
    import zipfile

    from academic_core.documents import pdf_docx

    seen = []

    def cut(number, box, trim=False, hide=None, erase=()):
        seen.append(erase)
        return _png(), box

    scan = lambda number, size: [("Texto leido con seguridad", 72.0, 700.0, 300.0, 712.0, (255, 255, 255), 0x3366CC)]  # noqa: E731
    data = pdf_docx.render([([], [(0.0, 0.0, 600.0, 800.0)], (600.0, 800.0))], cut, "t", scan)
    xml = zipfile.ZipFile(io.BytesIO(data)).read("word/document.xml").decode("utf-8")
    assert "Texto leido con seguridad" in xml and "<wps:wsp>" in xml and seen[0] and "3366CC" in xml


def test_line_reader_drops_a_line_with_a_doubtful_word(monkeypatch):
    from academic_core.infrastructure import pdf_ocr

    head = "level\tpage\tblock\tpar\tline\tword\tleft\ttop\twidth\theight\tconf\ttext\n"
    rows = ["5\t1\t1\t1\t1\t1\t10\t10\t40\t12\t96\tsegura", "5\t1\t1\t1\t2\t1\t10\t30\t40\t12\t96\tdudosa",
            "5\t1\t1\t1\t2\t2\t60\t30\t40\t12\t40\tl1nea"]

    class Done:
        stdout = head + "\n".join(rows)

    monkeypatch.setattr(pdf_ocr, "tesseract", lambda: "tesseract")
    monkeypatch.setattr(pdf_ocr, "_languages", lambda program: "spa")
    monkeypatch.setattr(pdf_ocr.subprocess, "run", lambda *a, **k: Done())
    assert [line[0] for line in pdf_ocr.available_line_reader()(b"png")] == ["segura"]


def test_tex_controls_recovered_for_library_reading_and_search():
    from academic_core.pdf import pdfium

    # Simulate a TeX PDF without ToUnicode where CMSY slot 0 is \x00 ('−'),
    # CMMI slot 11 is \x0b ('α'), and CMR10 slot 2 is \x02 (height 0.6 -> '-', height 7.0 -> 'Θ')
    text = "V = \x005 + \x0b \x02 \x02"
    fonts = {4: b"ABC+CMSY10", 9: b"CMMI10", 11: b"CMR10", 13: b"CMR10"}
    heights = {4: 10.0, 9: 10.0, 11: 0.6, 13: 7.0}

    class FakeTextPage:
        raw = object()

        def count_chars(self):
            return len(text)

    class FakeRaw:
        @staticmethod
        def FPDFText_IsGenerated(_tp, _idx):
            return 0

        @staticmethod
        def FPDFText_GetFontInfo(_tp, idx, buf, _size, _flags):
            buf.value = fonts.get(idx, b"CMR10")
            return len(buf.value) + 1

        @staticmethod
        def FPDFText_GetCharBox(_tp, idx, left, right, bottom, top):
            left._obj.value = 0.0
            right._obj.value = 5.0
            bottom._obj.value = 0.0
            top._obj.value = heights.get(idx, 10.0)
            return 1

    recovered = pdfium._recover_tex_controls(FakeTextPage(), FakeRaw(), text)
    assert recovered == "V = −5 + α - Θ"
    assert repair(recovered) == "V = −5 + α - Θ"
    # Fast path: text without control characters is untouched
    assert pdfium._recover_tex_controls(FakeTextPage(), FakeRaw(), "normal text") == "normal text"


def test_pdf_hybrid_reconstructs_tex_equations_to_mathml():
    from academic_core.documents import export as X, pdf_hybrid as H

    prose = _line("Resultado principal", 72, 740)
    # A TeX fraction (x+1)/(x-1) with a fraction rule box
    num = _tex("x", 100, 706) + _tex("+", 106, 706, font="CMR10") + _tex("1", 112, 706, font="CMR10")
    den = _tex("x", 100, 694) + _tex("−", 106, 694, font="CMSY10") + _tex("1", 112, 694, font="CMR10")
    rule = (98.0, 702.0, 120.0, 702.6)
    doc = H.build([(prose + num + den, [rule], (600.0, 800.0))], title="Formula")
    eqs = [c for p in doc.children for c in p.children if c.kind == "equation"]
    assert eqs and r"\frac" in eqs[0].attrs["source"]
    html = X.standalone_html(doc, lambda _ref: None)
    assert "<math" in html and "<mfrac>" in html


def test_standalone_latex_export_preamble_escaping_and_math(core):
    from academic_core.documents import export as X

    doc = A.Document(
        A.Metadata(title="Filtro RC & 50% de carga", author="Equipo_1", language="es"),
        children=(
            A.heading(1, [A.text("Introducción")]),
            A.paragraph([
                A.text("Cuesta 10$ y 50% en "),
                A.strong([A.text("fase_1")]),
                A.text(" con "),
                A.equation(r"\omega_c = \frac{1}{RC}", display=False),
                A.text("."),
            ]),
            A.paragraph([A.equation(r"H(j\omega) = \frac{1}{1 + j\omega RC}", display=True)]),
            A.bullet_list([A.list_item([A.paragraph([A.text("Item A")])])], ordered=False),
            A.table(
                A.table_row([A.table_cell([A.text("R")], header=True), A.table_cell([A.text("C")], header=True)]),
                (A.table_row([A.table_cell([A.text("1k")]), A.table_cell([A.text("1uF")])]),),
            ),
            A.code_block("x = 1 # comment", "python"),
        ),
    )
    tex = X.standalone_latex(doc)
    assert r"\documentclass[11pt,a4paper]{article}" in tex
    assert r"\usepackage{amsmath,amssymb}" in tex
    assert r"\usepackage[spanish]{babel}" in tex
    assert r"\title{Filtro RC \& 50\% de carga}" in tex
    assert r"\author{Equipo\_1}" in tex
    assert r"Cuesta 10\$ y 50\% en \textbf{fase\_1}" in tex
    assert r"$\omega_c = \frac{1}{RC}$" in tex
    assert r"\[" in tex and r"H(j\omega) = \frac{1}{1 + j\omega RC}" in tex
    assert r"\begin{itemize}" in tex and r"\begin{tabular}{|l|l|}" in tex and r"\begin{verbatim}" in tex
    assert r"\end{document}" in tex

    # Also through DocumentService.export(..., "tex") and "latex"
    rep = core.ingest.import_bytes(b"# Tema 1\nEcuacion $E = mc^2$.\n", "nota.md")
    built = core.documents.build(rep.stable_id)
    out_tex = core.documents.export(rep.stable_id, 1, built["parser"], "tex").decode("utf-8")
    out_latex = core.documents.export(rep.stable_id, 1, built["parser"], "latex").decode("utf-8")
    assert out_tex == out_latex and r"\documentclass" in out_tex and r"$E = mc^2$" in out_tex
