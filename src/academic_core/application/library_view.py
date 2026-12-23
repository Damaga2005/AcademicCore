"""What the library screen shows for each resource, and opening the original."""

from __future__ import annotations

import os
import tempfile
from dataclasses import dataclass
from pathlib import Path, PurePosixPath, PureWindowsPath

#: handed to the system viewer on double click; anything that could run is left out
OPENABLE = (".pdf", ".docx", ".pptx", ".xlsx", ".odt", ".odp", ".ods", ".rtf", ".txt", ".md", ".csv",
            ".png", ".jpg", ".jpeg")


@dataclass(frozen=True)
class Entry:
    stable_id: str
    title: str
    kind: str
    folder: str
    snippet: str = ""
    partial: bool = False  # matched only some of the words

    def label(self) -> str:
        head = f"{self.title}  ·  {self.folder}" if self.folder else self.title
        return f"{head}\n{self.snippet}" if self.snippet else head


def folder_of(source: str, parts: int = 2) -> str:
    """Last folders of the path a resource came from ("Cálculo / Teoría")."""
    path = PureWindowsPath(source) if "\\" in source else PurePosixPath(source)
    names = [p for p in path.parts[:-1] if p not in ("/", "\\") and not p.endswith((":", ":\\"))]
    return " / ".join(names[-parts:])


def entries(records, indexer, query: str = "", limit: int = 100) -> list[Entry]:
    rows = {row["stable_id"]: row for row in records.listing()}
    if not query.strip():
        return [Entry(sid, r["title"], r["kind"], folder_of(r["source"])) for sid, r in rows.items()]
    out = []
    for hit in indexer.search(query, limit=limit):
        row = rows.get(hit["stable_id"])
        out.append(Entry(hit["stable_id"], hit["title"], hit["kind"], folder_of(row["source"]) if row else "",
                         " ".join(hit["snippet"].replace("»", "").replace("«", "").split()),
                         hit.get("partial", False)))
    return out


def original_file(records, blobs, stable_id: str) -> Path:
    """A copy of the stored original, safe to hand to the system viewer."""
    resource = records.get(stable_id)
    if resource is None:
        raise ValueError(f"unknown resource: {stable_id}")
    version = resource.current()
    name = os.path.basename(version.provenance.original_filename.replace("\\", "/")) or "recurso"
    if not name.lower().endswith(OPENABLE):
        raise ValueError(f"no se abre directamente este tipo de archivo: {name}")
    folder = Path(tempfile.mkdtemp(prefix="acore-open-"))
    target = folder / name
    target.write_bytes(blobs.get_bytes(version.content_hash))
    return target
