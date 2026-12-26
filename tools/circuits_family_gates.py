# SPDX-License-Identifier: MIT
"""Puertas ejecutables propias para CI-10 (RF), CI-11 (Energía) y CI-12 (Control y medida).

    PYTHONPATH=src python tools/circuits_family_gates.py [--local-ok]

Lee la tabla canónica de ``docs/labs/CIRCUITS_INVENTARIO_FAMILIAS.md``, verifica
la importación limpia de los paquetes de dominio y el corpus de tests oficiales,
y falla cerrada (código 1, NO CERTIFICADO) mientras existan ítems parciales o sin
CI remota. Con ``--local-ok`` sale con 0 si la estructura local está íntegra
(0 SIN_PRUEBA, 0 SIN_ENLACE, módulos importables).
"""

from __future__ import annotations

import argparse
import importlib
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
INV = ROOT / "docs" / "labs" / "CIRCUITS_INVENTARIO_FAMILIAS.md"
TESTS = ROOT / "tests"

PHASES: dict[str, tuple[str, str, tuple[str, ...]]] = {
    "CI-10": ("C-11", "RF y alta frecuencia", (
        "academic_core.domain.circuits.rf",
        "academic_core.domain.circuits.circuits.diseno_rapido",
    )),
    "CI-11": ("C-12", "Energía y tecnología", (
        "academic_core.domain.circuits.circuits.diseno_rapido",
    )),
    "CI-12": ("C-13", "Control y medida (GUM)", (
        "academic_core.domain.circuits.control",
        "academic_core.domain.circuits.metrology",
        "academic_core.domain.circuits.gum",
        "academic_core.domain.circuits.circuits.trazabilidad_metrologica",
    )),
}

_ROW = re.compile(
    r"^\|\s*(C-\d{2})\b[^|]*\|\s*(\d+)\s*\|\s*(\d+)\s*\|\s*(\d+)\s*\|\s*(\d+)\s*\|\s*(\d+)\s*\|\s*(\d+)\s*\|\s*(\d+)\s*\|"
)


def parse_inventory() -> dict[str, dict[str, int]]:
    out: dict[str, dict[str, int]] = {}
    for line in INV.read_text(encoding="utf-8").splitlines():
        m = _ROW.match(line.strip())
        if m:
            out[m.group(1)] = {
                "vinetas": int(m.group(2)),
                "enlazado": int(m.group(3)),
                "enlazado_con_limite": int(m.group(4)),
                "parcial": int(m.group(5)),
                "sin_prueba": int(m.group(6)),
                "sin_enlace": int(m.group(7)),
                "regla11": int(m.group(8)),
            }
    return out


def run_gates(*, local_ok: bool = False) -> int:
    inv = parse_inventory()
    import_errors: list[str] = []
    local_problems: list[str] = []

    print("CircuitsLab — Puertas propias CI-10 / CI-11 / CI-12")
    print(f"{'Fase':<7} {'Fam':<5} {'Viñ':>4} {'Enl':>4} {'Lim':>4} {'Par':>4} {'NoPr':>4} {'NoEn':>4} {'R11':>4}  Estado")
    for phase, (fam, _label, modules) in PHASES.items():
        for mod in modules:
            try:
                importlib.import_module(mod)
            except Exception as exc:  # noqa: BLE001
                import_errors.append(f"{phase}/{mod}: {exc!r}")
        row = inv.get(fam)
        if row is None:
            local_problems.append(f"{phase}: falta familia {fam} en {INV.name}")
            continue
        if row["sin_prueba"] > 0 or row["sin_enlace"] > 0:
            local_problems.append(f"{phase}/{fam}: sin_prueba={row['sin_prueba']}, sin_enlace={row['sin_enlace']}")
        print(
            f"{phase:<7} {fam:<5} {row['vinetas']:>4} {row['enlazado']:>4} {row['enlazado_con_limite']:>4} "
            f"{row['parcial']:>4} {row['sin_prueba']:>4} {row['sin_enlace']:>4} {row['regla11']:>4}  NO CERTIFICADO (sin CI)"
        )

    ci9_official_files = sorted(p.name for p in TESTS.glob("test_circuits_*oficial*.py"))
    print(f"  Corpus pytest oficial de Circuitos (CI-9 y afines): {len(ci9_official_files)} ficheros")
    print("  CI remota de GitHub: NO EJECUTADA")

    if import_errors or local_problems:
        for err in (*import_errors, *local_problems):
            print(f"  ERROR: {err}")
        return 1
    if local_ok:
        print("VERIFICADO EN LOCAL (0 SIN_PRUEBA, 0 SIN_ENLACE, módulos importables; falta CI remota).")
        return 0
    print("NO CERTIFICADO: existen límites/parciales abiertos y CI remota no ejecutada.")
    return 1


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Gates ejecutables CI-10, CI-11 y CI-12 de CircuitsLab.")
    ap.add_argument("--local-ok", action="store_true", help="Salir con 0 si la verificación estructural local pasa.")
    args = ap.parse_args(argv)
    return run_gates(local_ok=args.local_ok)


if __name__ == "__main__":
    sys.exit(main())
