# SPDX-License-Identifier: MIT
"""Ayudante de las pruebas externas con PSpice real (`ACORE_PSPICE`).

`ACORE_PSPICE` es la ruta de `psp_cmd.exe` (PSpice en modo batch; probado con
PSpice 16.6 / PSpice Lite de Cadence SPB 16.6, Windows 11). Recibe el netlist y
deja al lado su `.out`; de él se leen las tensiones de nudo de «SMALL SIGNAL
BIAS SOLUTION» y las corrientes de las fuentes de tensión. PSpice no se
distribuye con el laboratorio (licencia de Cadence).
"""

from __future__ import annotations

import os
import re
import subprocess
import tempfile
from pathlib import Path

PSPICE = os.environ.get("ACORE_PSPICE", "")

_OPCIONES = ".OPTIONS NUMDGT=8 RELTOL=1e-6 VNTOL=1e-9 ABSTOL=1e-15"


def pspice_crudo(netlist: str, opciones: str = _OPCIONES) -> str:
    """Corre PSpice y devuelve el texto de su `.out`; falla si no lo dejó.

    Sin `.out` no hay ni errores que leer: tomarlo por «sin errores» daría por
    aceptado lo que no se ha ejecutado. Pasó con PSpice Lite en 4 procesos a la
    vez (pytest -n 4): las pruebas con PSpice se corren en serie (`-n 0`).
    """
    cuerpo = netlist.strip()
    if cuerpo.lower().endswith(".end"):
        cuerpo = cuerpo[: -len(".end")].rstrip()
    with tempfile.TemporaryDirectory() as d:
        ruta = Path(d) / "c.cir"
        ruta.write_text(f"{cuerpo}\n{opciones}\n.END\n", encoding="latin-1")
        subprocess.run([PSPICE, ruta.name], capture_output=True, timeout=300, check=False,
                       cwd=d)
        out = Path(d) / "c.out"
        texto = out.read_text(encoding="latin-1") if out.exists() else ""
    assert "Reading and checking circuit" in texto or "CIRCUIT DESCRIPTION" in texto, \
        f"PSpice no dejó un .out legible:\n{texto[:500]}"
    return texto


def errores(out: str) -> list[str]:
    """Las líneas `ERROR` del `.out` (PSpice sigue escribiendo el listado al fallar)."""
    return [x.strip() for x in out.splitlines() if "ERROR" in x.upper()]


def nudos(out: str) -> dict[str, float]:
    """{nudo en minúsculas: V} de la primera «SMALL SIGNAL BIAS SOLUTION»."""
    assert "SMALL SIGNAL BIAS SOLUTION" in out, out
    tramo = out.split("SMALL SIGNAL BIAS SOLUTION", 1)[1].split("VOLTAGE SOURCE CURRENTS", 1)[0]
    # PSpice escribe `.53589837` y `-.5` (sin el cero de delante)
    return {m.group(1).lower(): float(m.group(2))
            for m in re.finditer(r"\(\s*([^\s)]+)\)\s*([-+]?(?:\d+\.?\d*|\.\d+)(?:E[-+]?\d+)?)",
                                 tramo, re.IGNORECASE)}


def pspice(netlist: str) -> dict[str, float]:
    """Tensiones de nudo del punto de trabajo; falla si PSpice da algún error."""
    out = pspice_crudo(netlist)
    assert not errores(out), "\n".join(errores(out))
    return nudos(out)
