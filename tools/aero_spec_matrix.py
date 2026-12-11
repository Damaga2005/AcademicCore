# SPDX-License-Identifier: MIT
"""Generador de la matriz requisito–evidencia machine-readable (AE-SYS-002).

Lee las filas ``| AE-… |`` de ``docs/labs/AEROSPACE_SPEC_RECONCILIACION.md``
(fuente única) y escribe ``docs/labs/AEROSPACE_SPEC_MATRIX.json`` con:
estado normalizado, refs de evidencia extraídas entre backticks, rutas a
ficheros, resumen por estado y registro de procedencia con SHA256 de los
artefactos del repo listados abajo. Determinista (sin marcas de tiempo; hashes LF):
mismas entradas -> mismo JSON byte a byte.

Uso: ``py -3 tools/aero_spec_matrix.py [--output RUTA]``
"""

from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[1]
SOURCE = "docs/labs/AEROSPACE_SPEC_RECONCILIACION.md"
DEFAULT_OUTPUT = "docs/labs/AEROSPACE_SPEC_MATRIX.json"

_STATUS_CODE = {
    "IMPLEMENTADO": "implemented",
    "IMPLEMENTADO (ORACULO)": "oracle",
    "IMPLEMENTADO (básico)": "basic",
    "PARCIAL": "partial",
    "AUSENTE": "absent",
}

_PROVENANCE_FILES = (
    ("spec-maestra", "spec", "docs/labs/AEROSPACE_LAB.md"),
    ("reconciliacion", "spec", SOURCE),
    ("estado-limitaciones", "spec", "docs/labs/AEROSPACE_ESTADO_Y_LIMITACIONES.md"),
    ("catalogo-cobertura", "spec", "docs/labs/COVERAGE_CATALOG.md"),
    ("modelo-sistema", "code", "src/academic_core/domain/circuits/orbital/system_model.py"),
    ("motor-orbital-avanzado", "code", "src/academic_core/domain/circuits/orbital/advanced_orbit.py"),
    ("motor-mision", "code", "src/academic_core/domain/circuits/orbital/mission.py"),
    ("registro-cuerpos", "code", "src/academic_core/domain/circuits/orbital/bodies.py"),
    ("constantes-procedencia", "code", "src/academic_core/domain/circuits/orbital/constants.py"),
    ("marcos-elementos", "code", "src/academic_core/domain/circuits/orbital/elements.py"),
    ("tiempo-calendario", "code", "src/academic_core/domain/circuits/orbital/calendar_dates.py"),
    ("inventario-a01-a03", "code", "tools/aero_cert_inventario.py"),
    ("inventario-a04-a07", "code", "tools/aero_cert_inventario_a04_a07.py"),
    ("puerta-a01-a03", "code", "tools/aero_cert_gate.py"),
    ("puerta-a04-a07", "code", "tools/aero_cert_gate_a04_a07.py"),
    ("generador-matriz", "code", "tools/aero_spec_matrix.py"),
)


def parse_reconciliation(root: pathlib.Path) -> list:
    rows = []
    for line in (root / SOURCE).read_text(encoding="utf-8").splitlines():
        if not line.startswith("| AE-"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) != 3:
            raise ValueError(f"fila de reconciliación no parseable: {line[:120]}")
        req_id, status, evidence = cells
        if status not in _STATUS_CODE:
            raise ValueError(f"{req_id}: estado desconocido {status!r}")
        refs = re.findall(r"`([^`]+)`", evidence)
        paths = [r for r in refs
                 if "/" in r and " " not in r and r.endswith((".py", ".md", ".json"))]
        rows.append({
            "req_id": req_id,
            "status": status,
            "status_code": _STATUS_CODE[status],
            "evidence": evidence,
            "evidence_refs": refs,
            "evidence_paths": paths,
        })
    return rows


def build_matrix(root: pathlib.Path = ROOT) -> dict:
    rows = parse_reconciliation(root)
    by_status = {}
    for row in rows:
        by_status[row["status_code"]] = by_status.get(row["status_code"], 0) + 1
    provenance = []
    for source_id, kind, rel in _PROVENANCE_FILES:
        data = (root / rel).read_bytes().replace(b"\r\n", b"\n")  # hash sobre LF canónico
        provenance.append({
            "source_id": source_id, "kind": kind, "path": rel,
            "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data),
        })
    return {
        "schema": "aero-spec-matrix/1",
        "source": SOURCE,
        "requirements": rows,
        "summary": {"total": len(rows), "by_status_code": by_status},
        "provenance": provenance,
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", default=DEFAULT_OUTPUT)
    args = parser.parse_args(argv)
    matrix = build_matrix()
    out = ROOT / args.output
    out.write_text(json.dumps(matrix, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
                   encoding="utf-8")
    s = matrix["summary"]
    print(f"{out.relative_to(ROOT)}: {s['total']} requisitos {s['by_status_code']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())