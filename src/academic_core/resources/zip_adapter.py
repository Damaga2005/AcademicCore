"""ZIP resources: index member names and the text of the members we understand.

Nothing is ever written to disk or executed: members are read in memory
through the guarded opener (path traversal, symlinks, member count and
decompressed size). The archive itself stays the canonical blob.
"""

from __future__ import annotations

import zipfile
import zlib

from academic_core.documents import dispatch
from academic_core.documents import limits as L
from academic_core.documents.office_security import safe_open_zip
from academic_core.domain.ports import ExtractedContent, ResourceExtractor
from academic_core.errors import AdapterError, ValidationError

#: per member, so one huge file cannot spend the whole budget
MAX_MEMBER_TEXT_BYTES = 5 * 1024 * 1024
CODE = (".py", ".c", ".h", ".cpp", ".java", ".m", ".v", ".vhd", ".vhdl", ".asm", ".tex")


class ZipAdapter(ResourceExtractor):
    kind = "zip"
    name = "zip"
    version = "1"

    def supports(self, kind: str, filename: str) -> bool:
        return kind == "zip"

    def extract(self, data: bytes, filename: str) -> ExtractedContent:
        from academic_core.resources.adapters import MAX_INDEX_CHARS, REGISTRY, UnsupportedType, detect_kind

        try:
            archive = safe_open_zip(data, kind="zip", max_files=L.MAX_ARCHIVE_FILES)
        except (ValidationError, AdapterError) as exc:
            return ExtractedContent(status="failed", metadata={"size": len(data)}, warnings=(str(exc),))
        parts: list[str] = []
        warnings: list[str] = []
        length = members = 0
        with archive:
            for info in sorted(archive.infolist(), key=lambda i: i.filename):
                if info.is_dir():
                    continue
                members += 1
                parts.append(info.filename)
                length += len(info.filename) + 1
                if length >= MAX_INDEX_CHARS:
                    break
                try:
                    kind = detect_kind(info.filename, b"")
                except UnsupportedType:
                    warnings.append(f"{info.filename}: listed only (not ingested)")
                    continue
                if kind == "zip" or (kind == "file" and not dispatch.handles(info.filename)
                                     and not info.filename.lower().endswith(CODE)):  # nested zips stay closed
                    continue
                if info.file_size > MAX_MEMBER_TEXT_BYTES:
                    warnings.append(f"{info.filename}: too large, listed only")
                    continue
                try:
                    with archive.open(info) as handle:
                        body = handle.read(MAX_MEMBER_TEXT_BYTES + 1)
                except (RuntimeError, NotImplementedError, zipfile.BadZipFile, zlib.error, OSError) as exc:
                    warnings.append(f"{info.filename}: unreadable ({exc})")  # encrypted or damaged
                    continue
                adapter = next(a for a in REGISTRY if a.supports(kind, info.filename))
                text = adapter.extract(body, info.filename).text
                parts.append(text)
                length += len(text) + 1
                if length >= MAX_INDEX_CHARS:
                    break
        joined = "\n".join(p for p in parts if p)
        return ExtractedContent(text=joined[:MAX_INDEX_CHARS], truncated=length >= MAX_INDEX_CHARS,
                                metadata={"size": len(data), "members": members}, warnings=tuple(warnings))
