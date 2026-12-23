"""Office documents, notebooks and spreadsheets: index the text they contain."""

from __future__ import annotations

from academic_core.documents import dispatch
from academic_core.documents.plaintext import to_text
from academic_core.domain.ports import ExtractedContent, ResourceExtractor

_MAX = 200_000


class OfficeAdapter(ResourceExtractor):
    kind = "file"
    name = "office"
    version = "1"

    def supports(self, kind: str, filename: str) -> bool:
        return kind == "file" and dispatch.handles(filename)

    def extract(self, data: bytes, filename: str) -> ExtractedContent:
        try:
            doc, warnings, _name, _version = dispatch.parse(data, filename)
            text = to_text(doc)
        except Exception as exc:  # hostile or damaged file: stored, not indexed
            return ExtractedContent(status="failed", metadata={"size": len(data)},
                                    warnings=(f"document parse failed: {exc}",))
        meta = {"size": len(data)}
        if doc.meta.title:
            meta["title"] = doc.meta.title
        return ExtractedContent(text=text[:_MAX], truncated=len(text) > _MAX, metadata=meta,
                                warnings=tuple(warnings) if text else tuple(warnings) + ("no text found",))
