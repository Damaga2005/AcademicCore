# SPDX-License-Identifier: MIT
"""Puerta ejecutable de las 20 familias (M-00..M-19) de MathLab.

    PYTHONPATH=src python tools/math_family_gate.py [--local-ok]

Comprueba en tiempo real ``pulido.certifica()`` sobre las operaciones registradas y
reconcilia las 20 familias de ``docs/labs/COVERAGE_CATALOG.md``. Falla cerrada
(código 1, NO CERTIFICADO) mientras queden familias sin certificar o sin CI remota;
con ``--local-ok`` sale con 0 si la auditoría local del motor pasa con 0 fallos y
todas las familias M-00..M-19 están inventariadas.
"""

from __future__ import annotations

import argparse
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
CATALOG = ROOT / "docs" / "labs" / "COVERAGE_CATALOG.md"
OFFICIAL = ROOT / "docs" / "labs" / "MATHLAB_VALIDACION_OFICIAL.md"

_FAMILY_HEAD = re.compile(r"^##\s+(M-\d{2})\s+(.+)$")
_STATE_LINE = re.compile(r"^\*\*Estado(?:\s+global)?:\s*([^*]+)\*\*")


def parse_math_families() -> list[tuple[str, str, str]]:
    """Devuelve ``[(id, titulo, estado_declarado), ...]`` para M-00..M-19."""
    lines = CATALOG.read_text(encoding="utf-8").splitlines()
    out: list[tuple[str, str, str]] = []
    i = 0
    while i < len(lines):
        m = _FAMILY_HEAD.match(lines[i].strip())
        if m:
            fid, title = m.group(1), m.group(2).strip()
            state = "NO_DECLARADO"
            for j in range(i + 1, min(i + 6, len(lines))):
                sm = _STATE_LINE.match(lines[j].strip())
                if sm:
                    state = sm.group(1).strip()
                    break
            out.append((fid, title, state))
        i += 1
    return out


def run_gate(*, local_ok: bool = False) -> int:
    from academic_core.domain.circuits.mathlab import pulido

    families = parse_math_families()
    cert = pulido.certifica()
    ok_ops = int(getattr(cert, "comprobadas", getattr(cert, "total", 0)))
    failed_ops = list(getattr(cert, "fallos", ()))
    missing_ops = list(getattr(cert, "sin_muestra", ()))

    cert_bounded = [f for f in families if "CERTIFICAD" in f[2].upper() and "SIN_CERTIFICAR" not in f[2].upper()]
    partial = [f for f in families if "PARCIAL" in f[2].upper()]
    unverified = [f for f in families if f not in cert_bounded and f not in partial]

    print("MathLab — Puerta de familias M-00..M-19")
    print(f"  Familias inventariadas:     {len(families)} / 20")
    print(f"  Certificadas (alc. acot.):  {len(cert_bounded)}")
    print(f"  Implementadas sin cert.:    {len(unverified)}")
    print(f"  Parciales:                  {len(partial)}")
    print(f"  pulido.certifica():         {ok_ops} comprobadas, {len(failed_ops)} fallos, {len(missing_ops)} sin muestra")
    print(f"  Validación oficial doc:     {'OK' if OFFICIAL.is_file() else 'FALTA'}")
    print("  CI remota de GitHub:        NO EJECUTADA")

    local_clean = len(families) == 20 and len(failed_ops) == 0 and len(missing_ops) == 0 and OFFICIAL.is_file()
    if not local_clean:
        print("FALLO LOCAL: inventario incompleto o fallos en pulido.certifica().")
        return 1
    if local_ok:
        print("VERIFICADO EN LOCAL (sin certificación global ni CI remota).")
        return 0
    print(f"NO CERTIFICADO: {len(families) - len(cert_bounded)} familias sin certificación de familia y sin CI remota.")
    return 1


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Gate ejecutable de familias de MathLab (M-00..M-19).")
    ap.add_argument("--local-ok", action="store_true", help="Salir con 0 si la verificación local pasa sin fallos.")
    args = ap.parse_args(argv)
    return run_gate(local_ok=args.local_ok)


if __name__ == "__main__":
    sys.exit(main())
