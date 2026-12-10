# SPDX-License-Identifier: MIT
"""Puerta de certificación de A-04, A-05, A-06 y A-07.

Uso: ``python tools/aero_cert_gate_a04_a07.py`` (desde la raíz). Sale con 0 solo si todos los ítems del
inventario son OFICIAL (con su fichero de validación presente) o NA con motivo. En otro caso
lista los huecos y sale con 1. No ejecuta los tests: certificar exige además que la suite pase
(local y CI); la puerta solo impide declarar completo lo que el inventario no respalda.
Es independiente de la puerta de A-01…A-03 (``tools/aero_cert_gate.py``): ninguno de los dos
sustituye al otro.
"""

from __future__ import annotations

import collections
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from aero_cert_inventario_a04_a07 import ESTADOS, ITEMS  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[1]


def check() -> tuple[dict, list]:
    problems = []
    counts = collections.Counter()
    seen = set()
    for item in ITEMS:
        iid, fam, scope, state, evidence = item
        if iid in seen:
            problems.append(f"{iid}: id duplicado")
        seen.add(iid)
        if state not in ESTADOS:
            problems.append(f"{iid}: estado desconocido {state!r}")
            continue
        counts[(fam, state)] += 1
        if state == "OFICIAL":
            if not evidence.startswith("tests/") or not (ROOT / evidence).is_file():
                problems.append(f"{iid}: OFICIAL sin fichero de validación existente ({evidence})")
        elif state == "NA":
            if not evidence.strip():
                problems.append(f"{iid}: NA sin motivo")
        else:
            problems.append(f"{iid} [{fam}] {state}: {scope} — {evidence}")
    return counts, problems


def main() -> int:
    counts, problems = check()
    fams = sorted({f for f, _ in counts})
    print("familia  " + "  ".join(f"{s:>9s}" for s in ESTADOS))
    for f in fams:
        print(f"{f:8s} " + "  ".join(f"{counts[(f, s)]:9d}" for s in ESTADOS))
    if problems:
        print(f"\nNO CERTIFICADO: {len(problems)} ítems pendientes")
        for p in problems:
            print("  -", p)
        return 1
    print("\nInventario respaldado (falta además la suite local y la CI).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())