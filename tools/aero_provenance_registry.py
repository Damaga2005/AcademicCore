# SPDX-License-Identifier: MIT
"""Registro unificado de procedencia SHA256 (AE-SYS-004, capa 86).

Unifica en un solo JSON determinista las dos procedencias que hoy
viven separadas: el registro de la matriz (`AEROSPACE_SPEC_MATRIX.json`,
artefactos del repo con ruta/bytes/verificación) y los SHA256 citados
en los docs de validación oficial y de búsqueda de fuentes (papers y
claves externas, no archivados en el repo: quedan como hash+fuente).
Sin marcas de tiempo: mismas entradas -> mismo JSON byte a byte.

Uso: ``py -3 tools/aero_provenance_registry.py [--output RUTA]``
"""

from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[1]
MATRIX = "docs/labs/AEROSPACE_SPEC_MATRIX.json"
DEFAULT_OUTPUT = "docs/labs/AEROSPACE_PROVENANCE_REGISTRY.json"
DOC_GLOBS = ("docs/labs/AEROSPACE_VALIDACION_OFICIAL*.md",
             "docs/labs/AEROSPACE_BUSQUEDA*.md")
_SHA_RE = re.compile(r"\b[0-9a-fA-F]{64}\b")


def build_registry(root=ROOT):
    matrix = json.loads((root / MATRIX).read_text(encoding="utf-8"))
    entries = {}

    def slot(sha):
        return entries.setdefault(sha, {"sha256": sha,
                                        "in_repo": False,
                                        "matrix": [],
                                        "doc_occurrences": []})

    for prov in matrix["provenance"]:
        entry = slot(prov["sha256"].lower())
        entry["in_repo"] = True
        entry["matrix"].append({
            "path": prov["path"], "kind": prov["kind"],
            "source_id": prov["source_id"], "bytes": prov["bytes"]})
    occurrences = 0
    doc_files = set()
    for pattern in DOC_GLOBS:
        doc_files.update(root.glob(pattern))
    for path in sorted(doc_files):
        rel = path.relative_to(root).as_posix()
        lines_by_sha = {}
        for lineno, line in enumerate(
                path.read_text(encoding="utf-8").splitlines(), 1):
            for hit in _SHA_RE.findall(line):
                lines_by_sha.setdefault(hit.lower(), []).append(lineno)
                occurrences += 1
        for sha, lines in lines_by_sha.items():
            slot(sha)["doc_occurrences"].append(
                {"file": rel, "lines": sorted(lines)})
    archived = 0
    sources_dir = root / "docs" / "labs" / "sources"
    if sources_dir.is_dir():
        for path in sorted(sources_dir.rglob("*")):
            if not path.is_file():
                continue
            raw = path.read_bytes()
            sha = hashlib.sha256(raw).hexdigest()
            entry = slot(sha)
            entry["in_repo"] = True
            entry.setdefault("archived", []).append(
                {"path": path.relative_to(root).as_posix(), "bytes": len(raw)})
            archived += 1
    ordered = [entries[sha] for sha in sorted(entries)]
    for entry in ordered:
        entry["matrix"].sort(key=lambda m: m["path"])
        entry["doc_occurrences"].sort(key=lambda d: d["file"])
    from_docs = sum(1 for e in ordered if e["doc_occurrences"])
    return {
        "schema": "ae-provenance-registry/1",
        "generated_by": "tools/aero_provenance_registry.py",
        "sources": {"matrix": MATRIX, "docs_glob": list(DOC_GLOBS),
                    "archived_dir": "docs/labs/sources"},
        "summary": {
            "unique_sha256": len(ordered),
            "from_matrix": len(matrix["provenance"]),
            "from_docs_unique": from_docs,
            "in_both": sum(1 for e in ordered
                           if e["in_repo"] and e["doc_occurrences"]),
            "occurrences_in_docs": occurrences,
            "archived_files": archived,
        },
        "entries": ordered,
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", default=DEFAULT_OUTPUT)
    args = parser.parse_args(argv)
    registry = build_registry()
    out = ROOT / args.output
    out.write_text(json.dumps(registry, indent=2, sort_keys=True,
                              ensure_ascii=False) + "\n", encoding="utf-8")
    s = registry["summary"]
    print(f"{out.relative_to(ROOT)}: {s['unique_sha256']} sha256 "
          f"(matriz {s['from_matrix']}, docs {s['from_docs_unique']}, "
          f"ambos {s['in_both']})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())