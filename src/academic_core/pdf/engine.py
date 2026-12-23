"""PDF Engine (Phase 3): interface + native backend + Stirling backend.

Domain sees only `PDFEngine` over a `PDFBackend`. Native backend uses pypdf
(BSD-3, audited: maintained, Windows-safe, pure Python). `render_page` is
honestly unsupported natively (pypdf cannot rasterize) — Stirling or a later
phase covers it. PyMuPDF deliberately NOT added (AGPL; see ADR-0015).
"""

from __future__ import annotations

import io
import os
from abc import ABC, abstractmethod
from concurrent.futures import ThreadPoolExecutor

from academic_core.documents import ast as A
from academic_core.documents import limits as L
from academic_core.documents.pdf_text import repair
from academic_core.pdf import pdfium
from academic_core.pdf.layout import blocks as text_blocks, strip_running
from academic_core.pdf.tables import split_blocks, table_node

MAX_IMAGES = 500
MAX_OCR_PAGES = 200


class PDFError(ValueError):
    pass


class UnsupportedOperation(NotImplementedError):
    pass


def validate_pdf_bytes(data: bytes, max_bytes: int = 100 * 1024 * 1024) -> None:
    if not data:
        raise PDFError("empty pdf")
    if len(data) > max_bytes:
        raise PDFError(f"pdf exceeds {max_bytes} bytes")
    if not data.startswith(b"%PDF"):
        raise PDFError("not a pdf (missing %PDF magic)")


class PDFBackend(ABC):
    name: str = ""
    version: str = ""

    @abstractmethod
    def inspect(self, data: bytes) -> dict: ...
    @abstractmethod
    def extract_text(self, data: bytes, pages: list[int] | None = None) -> str: ...
    @abstractmethod
    def extract_pages(self, data: bytes) -> list[str]: ...
    @abstractmethod
    def merge(self, pdfs: list[bytes]) -> bytes: ...
    @abstractmethod
    def split(self, data: bytes, ranges: list[tuple[int, int]]) -> list[bytes]: ...
    @abstractmethod
    def rotate(self, data: bytes, angle: int, pages: list[int] | None = None) -> bytes: ...
    def layout_pages(self, data: bytes) -> list[str]:
        """Text of each page keeping column alignment; empty list if unsupported."""
        return []

    def page_images(self, data: bytes) -> list[list[tuple[str, bytes]]]:
        """``(name, PNG bytes)`` of the images of each page; empty list if unsupported."""
        return []

    def render_page(self, data: bytes, page: int, dpi: int = 150) -> bytes:
        raise UnsupportedOperation(f"{self.name} cannot rasterize pages")


class NativePDFBackend(PDFBackend):
    name = "native"
    version = "pypdf"

    def _reader(self, data: bytes):
        from pypdf import PdfReader
        validate_pdf_bytes(data)
        try:
            return PdfReader(io.BytesIO(data))
        except Exception as e:
            raise PDFError(f"unreadable pdf: {e}")

    def inspect(self, data: bytes) -> dict:
        r = self._reader(data)
        info = dict(r.metadata or {})
        return {"backend": self.name, "pages": len(r.pages),
                "encrypted": r.is_encrypted,
                "metadata": {str(k).lstrip("/"): str(v) for k, v in info.items()},
                "size": len(data)}

    def extract_text(self, data: bytes, pages: list[int] | None = None) -> str:
        r = self._reader(data)
        idx = range(len(r.pages)) if pages is None else pages
        return "\n".join(repair(r.pages[p].extract_text() or "") for p in idx
                         if 0 <= p < len(r.pages))

    def extract_pages(self, data: bytes) -> list[str]:
        r = self._reader(data)
        if pdfium.available() and not r.is_encrypted:
            try:
                return pdfium.page_texts(data)
            except Exception:  # a file PDFium rejects may still be readable by pypdf
                pass
        return [repair(r.pages[p].extract_text() or "") for p in range(len(r.pages))]

    def layout_pages(self, data: bytes) -> list[str]:
        if pdfium.available():
            try:
                return pdfium.page_layouts(data)
            except Exception:
                pass
        out = []
        for page in self._reader(data).pages:
            try:
                out.append(repair(page.extract_text(extraction_mode="layout") or ""))
            except Exception:  # a page layout mode cannot handle keeps its plain text only
                out.append("")
        return out

    def page_images(self, data: bytes) -> list[list[tuple[str, bytes]]]:
        out, total = [], 0
        for page in self._reader(data).pages:
            found: list[tuple[str, bytes]] = []
            try:
                count = len(page.images)
            except Exception:
                count = 0
            for i in range(count):
                if total >= MAX_IMAGES:
                    break
                try:  # decoding needs Pillow and fails on exotic filters: skip that image
                    image = page.images[i]
                    buf = io.BytesIO()
                    image.image.save(buf, "PNG")
                except Exception:
                    found.append((f"image {i + 1}", b""))  # reported as unreadable
                    continue
                if buf.tell() <= L.MAX_ASSET_BYTES:
                    found.append((image.name, buf.getvalue()))
                    total += 1
                else:
                    found.append((image.name, b""))
            out.append(found)
        return out

    def render_page(self, data: bytes, page: int, dpi: int = 200) -> bytes:
        if not pdfium.available():
            raise UnsupportedOperation("rendering needs pypdfium2")
        return pdfium.render_png(data, page, dpi)

    def extract_layout(self, data: bytes) -> list[str]:
        """El texto de cada página colocado como se ve: columnas con espacios y huecos con líneas vacías."""
        try:
            return [p.extract_text(extraction_mode="layout") or "" for p in self._reader(data).pages]
        except PDFError:
            raise
        except Exception as e:
            raise PDFError(f"unreadable pdf: {e}")

    def merge(self, pdfs: list[bytes]) -> bytes:
        from pypdf import PdfWriter
        if not pdfs:
            raise PDFError("nothing to merge")
        w = PdfWriter()
        for data in pdfs:
            r = self._reader(data)
            for page in r.pages:
                w.add_page(page)
        buf = io.BytesIO()
        w.write(buf)
        return buf.getvalue()

    def split(self, data: bytes, ranges: list[tuple[int, int]]) -> list[bytes]:
        from pypdf import PdfWriter
        r = self._reader(data)
        out = []
        for start, end in ranges:
            if not (0 <= start <= end < len(r.pages)):
                raise PDFError(f"range out of bounds: {(start, end)}")
            w = PdfWriter()
            for p in range(start, end + 1):
                w.add_page(r.pages[p])
            buf = io.BytesIO()
            w.write(buf)
            out.append(buf.getvalue())
        return out

    def rotate(self, data: bytes, angle: int, pages: list[int] | None = None) -> bytes:
        from pypdf import PdfReader, PdfWriter
        if angle % 90 != 0:
            raise PDFError("angle must be a multiple of 90")
        r = self._reader(data)
        w = PdfWriter()
        idx = set(range(len(r.pages)) if pages is None else pages)
        for p, page in enumerate(r.pages):
            if p in idx:
                w.add_page(page)
                w.pages[-1].rotate(angle)
            else:
                w.add_page(page)
        _ = PdfReader  # keep import explicit for linters
        buf = io.BytesIO()
        w.write(buf)
        return buf.getvalue()


def _has_table(layouts: list[str], i: int) -> bool:
    return i < len(layouts) and any(kind == "table" for kind, _ in split_blocks(layouts[i]))


def _read_pages(backend, data: bytes, numbers: list[int], images: list, ocr) -> dict[int, list]:
    """OCR text of the given pages. Rendering is serial (PDFium is not thread safe);
    reading is parallel, with only a few rendered pages held in memory at once."""

    def read(png: bytes) -> str:
        try:
            return ocr(png).strip()
        except Exception:  # one unreadable image must not lose the document
            return ""

    workers = max(1, min(4, os.cpu_count() or 1))
    out: dict[int, list] = {}
    with ThreadPoolExecutor(workers) as pool:
        for start in range(0, len(numbers), workers):
            jobs = []
            for i in numbers[start:start + workers]:
                # the rendered page covers vector ink and tiled scans too
                try:
                    sources = [backend.render_page(data, i)]
                except Exception:  # no renderer: fall back to the embedded images
                    sources = [png for _name, png in (images[i] if i < len(images) else []) if png]
                if sources:
                    jobs.append((i, [pool.submit(read, png) for png in sources]))
            for i, futures in jobs:
                out[i] = [f.result() for f in futures]
    return out


class PDFEngine:
    """Backend-agnostic operations + PDF→Document derivation."""

    def __init__(self, backend: PDFBackend):
        self.backend = backend

    def inspect(self, data: bytes) -> dict:
        return self.backend.inspect(data)

    def merge(self, pdfs: list[bytes]) -> bytes:
        out = self.backend.merge(pdfs)
        validate_pdf_bytes(out)
        return out

    def to_document(self, data: bytes, resource_id: str = "",
                    resource_version: int = 0, *, put=None, ocr=None,
                    tables: bool = True) -> A.Document:
        """One section per page: text, detected tables and, with ``put``, its images.

        ``put(bytes) -> hash`` stores an image; ``ocr(png) -> str`` reads pages
        that carry no text but do carry images.
        """
        info = self.backend.inspect(data)
        pages = self.backend.extract_pages(data)
        layouts = self.backend.layout_pages(data) if tables else []
        images = self.backend.page_images(data) if put or ocr else []
        blocks: list = []
        illegible = empty = found_tables = pictures = read_by_ocr = unreadable = 0
        removed = 0
        if tables:
            pages, removed = strip_running(pages)
            layouts, _same_lines = strip_running(layouts)
        ocr_text: dict[int, list] = {}
        if ocr is not None:
            blank = [i for i, text in enumerate(pages)
                     if not text.strip() and not _has_table(layouts, i)]
            ocr_text = _read_pages(self.backend, data, blank[:MAX_OCR_PAGES], images, ocr)
        for i, text in enumerate(pages):
            body: list = []
            parts = split_blocks(layouts[i]) if i < len(layouts) else []
            if any(kind == "table" for kind, _ in parts):
                for kind, value in parts:
                    if kind == "table":
                        body.append(table_node(value))
                        found_tables += 1
                    else:
                        body.extend(text_blocks(value))
            elif text.strip():
                body.extend(text_blocks(text) if tables else [A.paragraph((A.text(text.strip()),))])
            every = images[i] if i < len(images) else []
            found = [(name, png) for name, png in every if png]
            unreadable += len(every) - len(found)
            if i in ocr_text and not body:
                joined = "\n".join(x for x in ocr_text[i] if x)
                if joined:
                    body.extend(text_blocks(joined))
                    read_by_ocr += 1
                else:
                    illegible += 1
            if not body:
                empty += 1
            if put is not None:
                for name, png in found:
                    body.append(A.image(f"cas:{put(png)}", name))
                    pictures += 1
            if body:
                blocks.append(A.section(f"Page {i + 1}", tuple(body)))
        warnings = []
        if empty:
            warnings.append("some pages without extractable text (scanned?)")
        if found_tables:
            warnings.append(f"{found_tables} table(s) detected from column alignment: check them")
        if read_by_ocr:
            warnings.append(f"{read_by_ocr} page(s) read by OCR: text may contain errors")
        if illegible:
            warnings.append(f"{illegible} scanned page(s) OCR could not read reliably (handwriting?)")
        if removed:
            warnings.append(f"{removed} repeated header/footer or page-number line(s) removed")
        if unreadable:
            warnings.append(f"{unreadable} image(s) could not be read (unsupported image format, or Pillow missing)")
        history = [{"parser": f"pdf-{self.backend.name}", "version": self.backend.version,
                    "source": resource_id, "source_version": resource_version,
                    "pages": info.get("pages", 0), "images": pictures,
                    "warnings": warnings}]
        title = (info.get("metadata", {}) or {}).get("Title", "")
        return A.Document(A.Metadata(title=title, origin="pdf"), tuple(history), tuple(blocks))
