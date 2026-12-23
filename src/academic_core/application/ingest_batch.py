"""Import several files or a whole folder, one failure never stopping the rest."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from academic_core.resources.adapters import REFUSED_EXTENSIONS

MAX_FILES = 2_000
_SHOWN = 8
#: compiled build artefacts: no text to find
_BUILD_OUTPUT = {".o", ".obj", ".pyc", ".class", ".elf"}


@dataclass
class BatchImport:
    imported: int = 0
    new_versions: int = 0
    duplicates: int = 0
    failed: list[tuple[str, str]] = field(default_factory=list)
    skipped: int = 0  # refused types and anything over the file limit

    def summary(self) -> str:
        lines = [f"Nuevos: {self.imported}", f"Versiones nuevas: {self.new_versions}",
                 f"Duplicados: {self.duplicates}"]
        if self.skipped:
            lines.append(f"Omitidos: {self.skipped}")
        if self.failed:
            lines.append(f"Con error: {len(self.failed)}")
            lines.extend(f"  {name}: {why}" for name, why in self.failed[:_SHOWN])
        return "\n".join(lines)


def folder_files(folder: str | Path) -> tuple[list[Path], int]:
    """Importable files under ``folder`` (sorted) and how many were left out.

    Hidden entries and symbolic links are never followed.
    """
    found, skipped = [], 0
    for root, dirs, names in os.walk(folder, followlinks=False):
        dirs[:] = sorted(d for d in dirs if not d.startswith(".") and d != "__pycache__")
        for name in sorted(names):
            path = Path(root) / name
            if name.startswith((".", "~$")) or path.is_symlink():
                continue
            if path.suffix.lower() in REFUSED_EXTENSIONS | _BUILD_OUTPUT or len(found) >= MAX_FILES:
                skipped += 1
                continue
            found.append(path)
    return found, skipped


def import_files(ingest, paths, subject_id: str | None = None, skipped: int = 0) -> BatchImport:
    result = BatchImport(skipped=skipped)
    # while one connection stays open, closing the others does not checkpoint
    # the database to disk, which is most of the cost of a large import
    keep = ingest.records.db.connect()
    try:
        _import_each(ingest, paths, subject_id, result)
    finally:
        keep.close()
    return result


def _import_each(ingest, paths, subject_id, result: BatchImport) -> None:
    for path in paths:
        try:
            report = ingest.import_file(path, subject_id=subject_id)
        except Exception as exc:  # one bad file must not stop a folder import
            result.failed.append((Path(path).name, str(exc)))
            continue
        if report.outcome == "duplicate":
            result.duplicates += 1
        elif report.outcome == "new_version":
            result.new_versions += 1
        else:
            result.imported += 1


def import_folder(ingest, folder: str | Path, subject_id: str | None = None) -> BatchImport:
    paths, skipped = folder_files(folder)
    return import_files(ingest, paths, subject_id, skipped)
