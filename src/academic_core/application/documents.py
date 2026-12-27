"""Document service (Phase 3 application): Resource(+Version) -> Document AST.

A Resource may gain several Document derivations (html/md/pdf parsers);
each is stored once per (resource_id, version, parser) with full provenance
chain. Originals are never mutated. No Qt here.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone

from academic_core.documents import ast as A
from academic_core.documents import dispatch
from academic_core.documents.decode import decode_text
from academic_core.documents.plaintext import rows_as_lines, to_text
from academic_core.infrastructure.pdf_ocr import available_line_reader, available_ocr


MAX_INDEX_CHARS = 200_000


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


#: a faithful copy holds one picture per page
MAX_PICTURED_PAGES = 300


class DocumentService:
    def __init__(self, blobs, records, db, indexer=None):
        self.blobs = blobs
        self.records = records
        self.db = db
        self.indexer = indexer

    # -- F15 render helpers (D1 AI-001: UI never imports documents.*) ----
    def render_markdown(self, resource_id: str, version: int,
                        parser: str) -> str:
        from academic_core.documents import render_markdown as RM
        return RM.render(self.get(resource_id, version, parser))

    def render_html(self, resource_id: str, version: int, parser: str) -> str:
        from academic_core.documents import render_html as RH
        return RH.render(self.get(resource_id, version, parser))

    def original_pdf(self, resource_id: str) -> bytes | None:
        """The stored file when the resource is a PDF, else ``None``."""
        res = self.records.get(resource_id)
        if res is None or res.kind != "pdf":
            return None
        return self.blobs.get_bytes(res.current().content_hash)

    def export_pages(self, resource_id: str, fmt: str) -> bytes:
        """``html`` or ``docx`` that look exactly like the PDF: each page as a picture."""
        from academic_core.documents import export as X, render_docx
        from academic_core.pdf import pdfium
        res, data = self.records.get(resource_id), self.original_pdf(resource_id)
        if data is None or not pdfium.available():
            raise ValueError("la copia fiel solo existe para PDF (necesita pypdfium2)")
        count = pdfium.page_count(data)
        if count > MAX_PICTURED_PAGES:
            raise ValueError(f"demasiadas páginas para una copia fiel ({count} > {MAX_PICTURED_PAGES})")
        pages = tuple(A.paragraph((A.image(f"cas:{n:x}", f"Página {n + 1}"),)) for n in range(count))
        doc = A.Document(A.Metadata(title=res.title), children=pages)

        def picture(ref: str) -> bytes:
            return pdfium.render_png(data, int(ref.removeprefix("cas:"), 16), 150, colour=True)

        if fmt == "docx":
            return render_docx.render(doc, picture)
        return X.standalone_html(doc, picture).encode("utf-8")

    def export_editable(self, resource_id: str, fmt: str) -> bytes:
        """``html`` or ``docx`` from a PDF: editable prose, formulas and figures as crops."""
        from academic_core.documents import export as X, pdf_docx, pdf_hybrid
        from academic_core.pdf import pdfium
        res, data = self.records.get(resource_id), self.original_pdf(resource_id)
        if data is None or not pdfium.available():
            raise ValueError("solo disponible para PDF (necesita pypdfium2)")
        if pdfium.page_count(data) > MAX_PICTURED_PAGES:
            raise ValueError(f"demasiadas páginas (más de {MAX_PICTURED_PAGES})")
        pages = pdfium.layout(data)
        if fmt == "docx":
            cutter = pdfium.Cutter(data)
            read = available_line_reader()

            def scan(number, size):
                return pdfium.scan_lines(cutter, number, size, read)

            return pdf_docx.render(pages, cutter.cut, res.title, scan if read else None)
        read = available_line_reader()
        cutter = None

        def scan(number, size):
            nonlocal cutter
            if cutter is None:
                cutter = pdfium.Cutter(data)
            return pdfium.scan_lines(cutter, number, size, read)

        doc = pdf_hybrid.build(pages, res.title, scan=scan if read else None)
        return X.standalone_html(doc, pdfium.crops(data)).encode("utf-8")

    def image_bytes(self, ref: str) -> bytes | None:
        try:
            return self.blobs.get_bytes(ref.removeprefix("cas:"))
        except Exception:  # a missing or damaged image must not lose the export
            return None

    def export(self, resource_id: str, version: int, parser: str, fmt: str, assets: str = "") -> bytes:
        """``md``, ``html``, ``docx``, ``tex``/``latex`` or ``print`` (the page a PDF is printed from)."""
        from academic_core.documents import export as X, render_docx, render_markdown as RM
        doc = self.get(resource_id, version, parser)
        if fmt == "md":
            return RM.render(doc).encode("utf-8")
        if fmt == "html":
            return X.standalone_html(doc, self.image_bytes).encode("utf-8")
        if fmt == "docx":
            return render_docx.render(doc, self.image_bytes)
        if fmt in ("tex", "latex"):
            return X.standalone_latex(doc).encode("utf-8")
        if fmt == "print":
            return X.print_html(doc, self.image_bytes, assets).encode("utf-8")
        raise ValueError(f"unknown export format: {fmt}")

    def build(self, resource_id: str, version: int | None = None,
              parser: str = "auto") -> dict:
        """Parse the resource bytes into a Document; persist + return summary."""
        from academic_core.documents import html_parser, markdown_parser
        res = self.records.get(resource_id)
        if res is None:
            raise ValueError(f"unknown resource: {resource_id}")
        ver = next((v for v in res.versions
                    if version is None or v.version == (version or res.current_version)),
                   None)
        if ver is None:
            ver = res.current()
        raw = self.blobs.get_bytes(ver.content_hash)
        kind = res.kind
        if parser == "auto":
            parser = {"html": "html", "markdown": "markdown", "text": "markdown",
                      "pdf": "pdf"}.get(kind, "none")
            if parser == "none" and dispatch.handles(ver.provenance.original_filename):
                parser = "office"
        warnings: list[str] = []
        if parser == "html":
            doc = html_parser.parse_html(
                raw, put=self.blobs.put_bytes,
                filename=ver.provenance.original_filename)
            pname, pver = html_parser.PARSER_NAME, html_parser.PARSER_VERSION
        elif parser == "markdown":
            text = decode_text(raw) or ""
            doc = markdown_parser.parse_markdown(
                text, ver.provenance.original_filename)
            pname, pver = markdown_parser.PARSER_NAME, markdown_parser.PARSER_VERSION
        elif parser == "pdf":
            from academic_core.pdf.engine import PDFEngine, NativePDFBackend
            engine = PDFEngine(NativePDFBackend())
            doc = engine.to_document(raw, resource_id, ver.version,
                                     put=self.blobs.put_bytes, ocr=available_ocr())
            pname, pver = "pdf-native", "3.1"
        elif parser == "office":
            doc, warnings, pname, pver = dispatch.parse(raw, ver.provenance.original_filename,
                                                        put=self.blobs.put_bytes)
        else:
            raise ValueError(f"no document parser for kind={kind}")
        A.validate(doc)
        payload = json.dumps(doc.to_dict(), ensure_ascii=False, sort_keys=True)
        cx = self.db.connect()
        cx.execute("INSERT OR REPLACE INTO documents(resource_id, resource_version,"
                   " parser, parser_version, created_at, ast_json, warnings)"
                   " VALUES (?,?,?,?,?,?,?)",
                   (resource_id, ver.version, pname, pver, _utcnow(), payload,
                    json.dumps(warnings, ensure_ascii=False)))
        cx.commit()
        cx.close()
        for entry in doc.history:
            warnings.extend(w for w in entry.get("warnings", ()) if w not in warnings)
        # what was just derived (OCR included) becomes searchable
        if self.indexer is not None and ver.version == res.current_version:
            body = to_text(doc)
            if body:
                self.indexer.index(resource_id, res.kind, res.title, body[:MAX_INDEX_CHARS])
        return {"resource_id": resource_id, "version": ver.version,
                "parser": pname, "blocks": len(doc.children),
                "title": doc.meta.title, "warnings": warnings}

    def unread_scans(self) -> list[str]:
        """PDF resources with no searchable text and no derivation yet."""
        cx = self.db.connect()
        rows = cx.execute(
            "SELECT f.stable_id FROM resources_fts f JOIN resources r ON r.stable_id=f.stable_id"
            " WHERE r.kind='pdf' AND length(trim(f.body))<50 AND NOT EXISTS (SELECT 1 FROM documents d"
            " WHERE d.resource_id=r.stable_id AND d.resource_version=r.current_version)"
            " ORDER BY f.stable_id").fetchall()
        cx.close()
        return [r["stable_id"] for r in rows]

    def read_scans(self) -> dict:
        """OCR every unread scan; one broken file never stops the rest."""
        pending = self.unread_scans()
        result = {"pending": len(pending), "read": 0, "illegible": 0, "failed": 0, "ocr": available_ocr() is not None}
        if not result["ocr"]:
            return result
        for resource_id in pending:
            try:
                built = self.build(resource_id)
                result["read" if self.derived_text(resource_id, built["version"]).strip() else "illegible"] += 1
            except Exception:
                result["failed"] += 1
        return result

    def derived_text(self, resource_id: str, version: int) -> str:
        """Searchable text of the newest stored derivation ("" if none)."""
        cx = self.db.connect()
        row = cx.execute("SELECT ast_json FROM documents WHERE resource_id=? AND resource_version=?"
                         " ORDER BY created_at DESC LIMIT 1", (resource_id, version)).fetchone()
        cx.close()
        return to_text(A.Document.from_dict(json.loads(row["ast_json"])))[:MAX_INDEX_CHARS] if row else ""

    def get(self, resource_id: str, version: int, parser: str) -> A.Document:
        cx = self.db.connect()
        row = cx.execute("SELECT ast_json FROM documents WHERE resource_id=?"
                         " AND resource_version=? AND parser=?",
                         (resource_id, version, parser)).fetchone()
        cx.close()
        if not row:
            raise KeyError(f"no document {resource_id} v{version} [{parser}]")
        return A.Document.from_dict(json.loads(row["ast_json"]))

    def load_ast(self, resource_id: str, version: int | None = None, *,
                 layout: bool = True):
        """Parse resource bytes to an AST WITHOUT persisting a derivation.

        Used by Authoring imports (md/html/pdf); the subsequent save() owns
        provenance. ``layout=False`` reads a PDF as running text only (no tables,
        images or OCR), for analysers that depend on whole lines. Returns (Document, parser_name, parser_version)."""
        from academic_core.documents import html_parser, markdown_parser
        res = self.records.get(resource_id)
        if res is None:
            raise ValueError(f"unknown resource: {resource_id}")
        ver = res.current() if version is None else next(
            (v for v in res.versions if v.version == version), None)
        if ver is None:
            raise ValueError(f"unknown version: {version}")
        raw = self.blobs.get_bytes(ver.content_hash)
        name = ver.provenance.original_filename
        if res.kind == "file" and dispatch.handles(name):
            doc, _warnings, pname, pver = dispatch.parse(raw, name, put=self.blobs.put_bytes)
            return (doc if layout else rows_as_lines(doc)), pname, pver
        if res.kind == "html":
            doc = html_parser.parse_html(
                raw, put=self.blobs.put_bytes,
                filename=ver.provenance.original_filename)
            return doc, html_parser.PARSER_NAME, html_parser.PARSER_VERSION
        if res.kind in ("markdown", "text"):
            doc = markdown_parser.parse_markdown(
                (decode_text(raw) or ""),
                ver.provenance.original_filename)
            return doc, markdown_parser.PARSER_NAME, markdown_parser.PARSER_VERSION
        if res.kind == "document":
            doc = A.Document.from_dict(json.loads(raw.decode("utf-8")))
            A.validate(doc)
            return doc, "authoring", "5.0"
        if res.kind == "pdf":
            from academic_core.pdf.engine import PDFEngine, NativePDFBackend
            engine = PDFEngine(NativePDFBackend())
            extra = ({"put": self.blobs.put_bytes, "ocr": available_ocr()} if layout
                     else {"tables": False})
            doc = engine.to_document(raw, resource_id, ver.version, **extra)
            return doc, "pdf-native", "3.1"
        raise ValueError(f"no AST parser for kind={res.kind}")

    def list(self, resource_id: str) -> list[dict]:
        cx = self.db.connect()
        rows = cx.execute("SELECT resource_version, parser, parser_version, created_at"
                          " FROM documents WHERE resource_id=? ORDER BY resource_version",
                          (resource_id,)).fetchall()
        cx.close()
        return [dict(r) for r in rows]


def html_of(doc, equation=None) -> str:
    """El HTML de un documento ya construido; ``equation`` dibuja cada fórmula. Para la interfaz."""
    from academic_core.documents import render_html as RH

    return RH.render(doc, equation=equation)
