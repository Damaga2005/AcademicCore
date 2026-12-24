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
#: maximum nesting depth for ZIP-inside-ZIP (0 = root, 1..2 = nested)
MAX_ZIP_DEPTH = 2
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
        state = {"length": 0, "members": 0}

        def walk(zf: zipfile.ZipFile, prefix: str, depth: int) -> None:
            for info in sorted(zf.infolist(), key=lambda i: i.filename):
                if info.is_dir():
                    continue
                if state["members"] >= L.MAX_ARCHIVE_FILES:
                    warnings.append(f"{prefix or filename}: archive member limit reached ({L.MAX_ARCHIVE_FILES})")
                    break
                state["members"] += 1
                full_name = f"{prefix}/{info.filename}" if prefix else info.filename
                parts.append(full_name)
                state["length"] += len(full_name) + 1
                if state["length"] >= MAX_INDEX_CHARS:
                    break
                try:
                    kind = detect_kind(info.filename, b"")
                except UnsupportedType:
                    warnings.append(f"{full_name}: listed only (not ingested)")
                    continue
                if kind == "zip":
                    if depth >= MAX_ZIP_DEPTH:
                        warnings.append(f"{full_name}: nested zip depth limit ({MAX_ZIP_DEPTH}) reached, listed only")
                        continue
                    if info.file_size > MAX_MEMBER_TEXT_BYTES:
                        warnings.append(f"{full_name}: too large, listed only")
                        continue
                    try:
                        with zf.open(info) as handle:
                            body = handle.read(MAX_MEMBER_TEXT_BYTES + 1)
                    except (RuntimeError, NotImplementedError, zipfile.BadZipFile, zlib.error, OSError) as exc:
                        warnings.append(f"{full_name}: unreadable ({exc})")
                        continue
                    if len(body) > MAX_MEMBER_TEXT_BYTES:
                        warnings.append(f"{full_name}: too large, listed only")
                        continue
                    remaining = max(L.MAX_ARCHIVE_FILES - state["members"], 1)
                    try:
                        nested = safe_open_zip(body, kind="zip", max_files=remaining)
                    except (ValidationError, AdapterError) as exc:
                        warnings.append(f"{full_name}: nested zip rejected ({exc})")
                        continue
                    with nested:
                        walk(nested, full_name, depth + 1)
                    if state["length"] >= MAX_INDEX_CHARS:
                        break
                    continue
                if kind == "file" and not dispatch.handles(info.filename) and not info.filename.lower().endswith(CODE):
                    continue
                if info.file_size > MAX_MEMBER_TEXT_BYTES:
                    warnings.append(f"{full_name}: too large, listed only")
                    continue
                try:
                    with zf.open(info) as handle:
                        body = handle.read(MAX_MEMBER_TEXT_BYTES + 1)
                except (RuntimeError, NotImplementedError, zipfile.BadZipFile, zlib.error, OSError) as exc:
                    warnings.append(f"{full_name}: unreadable ({exc})")  # encrypted or damaged
                    continue
                adapter = next(a for a in REGISTRY if a.supports(kind, info.filename))
                text = adapter.extract(body, info.filename).text
                parts.append(text)
                state["length"] += len(text) + 1
                if state["length"] >= MAX_INDEX_CHARS:
                    break

        with archive:
            walk(archive, "", 0)
        joined = "\n".join(p for p in parts if p)
        return ExtractedContent(text=joined[:MAX_INDEX_CHARS], truncated=state["length"] >= MAX_INDEX_CHARS,
                                metadata={"size": len(data), "members": state["members"]}, warnings=tuple(warnings))
