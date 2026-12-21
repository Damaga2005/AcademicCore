# SPDX-License-Identifier: MIT
"""Registro unificado de procedencia (capa 86, AE-SYS-004).

Oráculo independiente: el conjunto de SHA256 esperado se recomputa en
el test desde la matriz y un escaneo regex propio de los docs de
validación/búsqueda; los hashes de la matriz se reverifican contra los
ficheros del repo (normalización LF, como el test de la matriz).
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[1]


def _load_tool():
    spec = importlib.util.spec_from_file_location(
        "aero_provenance_registry", ROOT / "tools" / "aero_provenance_registry.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_registro_reproducible_y_completo():
    tool = _load_tool()
    built = tool.build_registry(ROOT)
    on_disk = json.loads((ROOT / "docs" / "labs"
                         / "AEROSPACE_PROVENANCE_REGISTRY.json")
                        .read_text(encoding="utf-8"))
    assert built == on_disk
    matrix = json.loads((ROOT / "docs" / "labs"
                         / "AEROSPACE_SPEC_MATRIX.json")
                        .read_text(encoding="utf-8"))
    expected = {p["sha256"].lower() for p in matrix["provenance"]}
    occurrences = 0
    for pattern in ("AEROSPACE_VALIDACION_OFICIAL*.md",
                    "AEROSPACE_BUSQUEDA*.md"):
        for path in (ROOT / "docs" / "labs").glob(pattern):
            for hit in re.findall(r"\b[0-9a-fA-F]{64}\b",
                                  path.read_text(encoding="utf-8")):
                expected.add(hit.lower())
                occurrences += 1
    got = [e["sha256"] for e in on_disk["entries"]]
    assert got == sorted(expected)
    assert on_disk["summary"]["unique_sha256"] == len(expected)
    assert on_disk["summary"]["from_matrix"] == len(matrix["provenance"])
    assert on_disk["summary"]["occurrences_in_docs"] == occurrences
    by_sha = {e["sha256"]: e for e in on_disk["entries"]}
    for prov in matrix["provenance"]:
        entry = by_sha[prov["sha256"].lower()]
        assert entry["in_repo"] is True
        assert entry["matrix"][0]["path"] == prov["path"]
        assert entry["matrix"][0]["bytes"] == prov["bytes"]


def test_hashes_conocidos_y_artefactos_verificados():
    on_disk = json.loads((ROOT / "docs" / "labs"
                         / "AEROSPACE_PROVENANCE_REGISTRY.json")
                        .read_text(encoding="utf-8"))
    by_sha = {e["sha256"]: e for e in on_disk["entries"]}
    for known in ("bdde70d65b135cebfa48548d382387e385e83f828bc3823cf748a928f6fbb50e",
                  "16871c420a5a30ee396dc0b06977128dc5dedb0b76664475f13161c2bc85841b",
                  "c7d54dca3158bed1fafbef67c5a6d37e09e454686f90c5c47d179c58dc9a650f"):
        assert known in by_sha
        assert by_sha[known]["in_repo"] is False
        assert by_sha[known]["doc_occurrences"]
    matrix = json.loads((ROOT / "docs" / "labs"
                         / "AEROSPACE_SPEC_MATRIX.json")
                        .read_text(encoding="utf-8"))
    for prov in matrix["provenance"]:
        data = (ROOT / prov["path"]).read_bytes().replace(b"\r\n", b"\n")
        assert hashlib.sha256(data).hexdigest() == prov["sha256"]
        assert len(data) == prov["bytes"]


def test_fuentes_externas_citadas_por_hash_y_no_archivadas():
    """Los PDF externos no viven en el repo: el registro conserva su sha256."""
    on_disk = json.loads((ROOT / "docs" / "labs"
                         / "AEROSPACE_PROVENANCE_REGISTRY.json")
                        .read_text(encoding="utf-8"))
    by_sha = {e["sha256"]: e for e in on_disk["entries"]}
    text = (ROOT / "docs" / "labs" / "AEROSPACE_VALIDACION_OFICIAL.md"
            ).read_text(encoding="utf-8")
    cited = re.findall(r"^- `([^`]+\.pdf)` \((\d+) bytes\) sha256 `([0-9a-f]{64})`"
                       r" — origen: https://\S+", text, re.M)
    assert len(cited) == 9
    for name, _size, sha in cited:
        assert by_sha[sha]["in_repo"] is False, name
        assert "archived" not in by_sha[sha], name
    assert not (ROOT / "docs" / "labs" / "sources").exists()
    assert on_disk["summary"]["archived_files"] == 0
