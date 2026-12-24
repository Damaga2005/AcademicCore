"""ZIP ingest (F2) and PDF tables, images and OCR (F3)."""

from __future__ import annotations

import io
import zipfile

import pytest

from academic_core.documents import ast as A
from academic_core.pdf.engine import NativePDFBackend, PDFEngine
from academic_core.pdf.tables import split_blocks
from academic_core.resources.adapters import UnsupportedType, adapter_for, detect_kind


def _zip(members: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for name, data in members.items():
            z.writestr(name, data)
    return buf.getvalue()


def _extract(data: bytes):
    return adapter_for(detect_kind("pack.zip", data[:8]), "pack.zip").extract(data, "pack.zip")


def test_zip_indexes_names_and_readable_text():
    got = _extract(_zip({"a/notas.md": b"# Tema\nmaquina de estados", "p.html": b"<p>hola<script>x()</script></p>",
                         "dentro.zip": _zip({"s.txt": b"secreto"}), "x.exe": b"MZ", "b.bin": b"\x00\x01"}))
    assert "maquina de estados" in got.text and "hola" in got.text and "a/notas.md" in got.text
    assert "dentro.zip/s.txt" in got.text and "secreto" in got.text and "x()" not in got.text
    assert got.metadata["members"] == 6
    assert any("x.exe" in w for w in got.warnings)


def test_zip_nested_depth_limit_and_traversal_safety():
    lvl3 = _zip({"fondo.txt": b"demasiado profundo"})
    lvl2 = _zip({"n3.zip": lvl3, "dos.txt": b"nivel dos"})
    lvl1 = _zip({"n2.zip": lvl2, "uno.txt": b"nivel uno"})
    outer = _zip({"n1.zip": lvl1, "malo.zip": _zip({"../escape.txt": b"bad"})})
    got = _extract(outer)
    assert got.status == "ok"
    assert "nivel uno" in got.text and "nivel dos" in got.text
    assert "demasiado profundo" not in got.text
    assert "bad" not in got.text
    assert any("depth limit" in w for w in got.warnings)
    assert any("nested zip rejected" in w for w in got.warnings)


@pytest.mark.parametrize("name", ["../fuera.txt", "/abs.txt"])
def test_zip_with_traversal_is_rejected(name):
    got = _extract(_zip({name: b"x"}))
    assert got.status == "failed" and got.text == ""


def test_broken_zip_fails_without_raising():
    assert _extract(b"PK\x03\x04 roto").status == "failed"


def test_other_archives_stay_refused():
    for name in ("a.7z", "a.rar", "a.exe"):
        with pytest.raises(UnsupportedType):
            detect_kind(name, b"")


def test_layout_table_detected_and_prose_left_alone():
    blocks = split_blocks("Resultados\nR (ohm)    I (mA)    P (mW)\n100        50        250\n220        22.7      113\n")
    assert [k for k, _ in blocks] == ["text", "table"]
    assert blocks[1][1][2] == ["220", "22.7", "113"]
    prose = "Uno dos     tres cuatro\ncinco seis     siete ocho\nnueve diez     once doce\n"
    assert [k for k, _ in split_blocks(prose)] == ["text"]


def _pdf_with_table() -> bytes:
    canvas = pytest.importorskip("reportlab.pdfgen.canvas")
    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    for i, row in enumerate([("Res", "Int", "Pot"), ("100", "50", "250"), ("220", "22", "113")]):
        for j, cell in enumerate(row):
            c.drawString(72 + 120 * j, 700 - 16 * i, cell)
    c.save()
    return buf.getvalue()


def _kinds(node):
    yield node.kind
    for child in node.children:
        yield from _kinds(child)


def test_pdf_table_becomes_table_node():
    doc = PDFEngine(NativePDFBackend()).to_document(_pdf_with_table())
    A.validate(doc)
    assert "table" in [k for n in doc.children for k in _kinds(n)]
    assert any("detected" in w for w in doc.history[0]["warnings"])


def _scanned_pdf(text: str) -> bytes:
    Image = pytest.importorskip("PIL.Image")
    from PIL import ImageDraw, ImageFont

    img = Image.new("RGB", (900, 200), "white")
    ImageDraw.Draw(img).text((40, 60), text, fill="black", font=ImageFont.load_default(size=56))
    buf = io.BytesIO()
    img.save(buf, "PDF", resolution=100)
    return buf.getvalue()


def test_pdf_image_is_stored_and_ocr_is_declared():
    stored = []

    def put(data):
        stored.append(data)
        return "h" * 64

    doc = PDFEngine(NativePDFBackend()).to_document(_scanned_pdf("X"), put=put, ocr=lambda png: "texto leido")
    A.validate(doc)
    kinds = [k for n in doc.children for k in _kinds(n)]
    assert "image" in kinds and "text" in kinds and stored[0].startswith(b"\x89PNG")
    assert any("OCR" in w for w in doc.history[0]["warnings"])


def test_scanned_pdf_without_ocr_is_reported_empty():
    doc = PDFEngine(NativePDFBackend()).to_document(_scanned_pdf("X"))
    assert doc.children == () and any("scanned" in w for w in doc.history[0]["warnings"])


def test_real_tesseract_reads_a_scanned_page():
    from academic_core.infrastructure.pdf_ocr import available_ocr

    ocr = available_ocr()
    if ocr is None:
        pytest.skip("tesseract not installed")
    doc = PDFEngine(NativePDFBackend()).to_document(_scanned_pdf("Voltage divider 1234"), ocr=ocr)
    text = " ".join(c.attrs.get("value", "") for s in doc.children for p in s.children for c in p.children)
    assert "Voltage divider 1234" in text


def test_running_text_mode_keeps_rows_on_one_line():
    doc = PDFEngine(NativePDFBackend()).to_document(_pdf_with_table(), tables=False)
    assert "table" not in [k for n in doc.children for k in _kinds(n)]


def test_unreadable_image_is_reported():
    class Broken(NativePDFBackend):
        def page_images(self, data):
            return [[("x", b"")]]

    doc = PDFEngine(Broken()).to_document(_scanned_pdf("X"), put=lambda b: "h" * 64)
    assert any("could not be read" in w for w in doc.history[0]["warnings"])
