"""Readable preview of a library resource, with the searched words highlighted."""

from __future__ import annotations

import html
import re
import unicodedata

from academic_core.application.library_view import folder_of
from academic_core.pdf import pdfium

#: characters of content shown, starting a little before the first match
WINDOW = 12_000
_LEAD = 600
_STOP = {"de", "del", "la", "el", "los", "las", "en", "un", "una", "y", "o", "a", "i", "les", "els", "the", "of"}


def _fold(text: str) -> str:
    """Lower case without accents, one output character per input character."""
    return "".join(unicodedata.normalize("NFD", c)[0].lower()[:1] or c for c in text)


def matches(text: str, query: str) -> list[tuple[int, int]]:
    """Spans of the query words (word starts, accents ignored), merged and sorted."""
    words = [w for w in re.findall(r"\w+", _fold(query)) if w not in _STOP] or re.findall(r"\w+", _fold(query))
    if not words:
        return []
    pattern = r"(?<!\w)(?:" + "|".join(re.escape(w) + (r"\w*" if len(w) >= 4 else r"(?!\w)") for w in words) + ")"
    return [m.span() for m in re.finditer(pattern, _fold(text))]


def _marked(text: str, query: str, style: str) -> str:
    spans = matches(text, query)
    if not spans:
        return html.escape(text)
    out, last = [], 0
    for number, (start, end) in enumerate(spans):
        out.append(html.escape(text[last:start]))
        anchor = '<a name="hit"></a>' if number == 0 else ""
        out.append(f'{anchor}<span style="{style}">{html.escape(text[start:end])}</span>')
        last = end
    out.append(html.escape(text[last:]))
    return "".join(out)


def _size(n: int) -> str:
    return f"{n / 1_048_576:.1f} MB" if n >= 1_048_576 else f"{max(n // 1024, 1)} KB"


def preview_html(records, indexer, documents, stable_id: str, query: str = "", mark: str = "") -> str:
    """Self-contained HTML for a rich-text widget; every piece of content is escaped."""
    resource = records.get(stable_id)
    if resource is None:
        return ""
    version = resource.current()
    text = documents.derived_text(stable_id, version.version) or indexer.body(stable_id)
    spans = matches(text, query)
    start = 0
    if spans and spans[0][0] > _LEAD:
        start = text.rfind("\n", 0, spans[0][0] - _LEAD) + 1
    shown = text[start:start + WINDOW]
    facts = [folder_of(version.provenance.source, 3), resource.kind.upper(), _size(version.size)]
    if spans:
        facts.append(f"{len(spans)} coincidencia(s)")
    body = _marked(shown, query, mark or "font-weight:bold").replace("\n", "<br>")
    if not shown.strip():
        body = ("<i>Sin texto. Si es un PDF escaneado, usa «Leer PDF escaneados»; si no, ábrelo con "
                "«Abrir original».</i>")
    return (f"<h3>{html.escape(resource.title)}</h3><p>{html.escape('  ·  '.join(f for f in facts if f))}</p><hr>"
            f"<p>{'… ' if start else ''}{body}{' …' if start + WINDOW < len(text) else ''}</p>")


class PageViewer:
    """The pages of one stored PDF as images: exactly what the author laid out."""

    def __init__(self, records, blobs, stable_id: str):
        resource = records.get(stable_id)
        if resource is None or resource.kind != "pdf" or not pdfium.available():
            raise ValueError("solo los PDF tienen vista de página (necesita pypdfium2)")
        self.data = blobs.get_bytes(resource.current().content_hash)
        self.count = pdfium.page_count(self.data)

    def first_match(self, query: str) -> int:
        """Page (from 0) holding the most of the searched words; the first such one."""
        best, found = 0, 0
        if query.strip():
            for number, text in enumerate(pdfium.page_texts(self.data)):
                words = {text[a:b].casefold() for a, b in matches(text, query)}
                score = sum(len(word) for word in words)
                if score > found:
                    best, found = number, score
        return best

    def png(self, number: int, query: str = "", dpi: int = 130) -> bytes:
        marks = (lambda text: matches(text, query)) if query.strip() else None
        return pdfium.render_png(self.data, number, dpi, colour=True, marks=marks)
