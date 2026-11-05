# SPDX-License-Identifier: MIT
"""Ayudante de las pruebas externas con LTspice real (`ACORE_LTSPICE`).

`ACORE_LTSPICE` es un lanzador que recibe la ruta absoluta de un netlist y deja
al lado su `.raw` en ASCII y su `.log` (en Linux, `circuits_ltspice_wine.sh`).
En Windows puede ser directamente `LTspice.exe`: se le añaden `-b -ascii`.
"""

from __future__ import annotations

import os
import re
import subprocess
import tempfile
from pathlib import Path

LANZADOR = os.environ.get("ACORE_LTSPICE", "")

_OPCIONES = ".options reltol=1e-9 abstol=1e-18 vntol=1e-12 gmin=1e-30"


def _orden(ruta: Path) -> list[str]:
    if LANZADOR.lower().endswith(".exe"):
        return [LANZADOR, "-b", "-ascii", str(ruta)]
    return [LANZADOR, str(ruta)]


def ltspice_crudo(netlist: str, opciones: str = _OPCIONES) -> tuple[str, str | None]:
    """Corre LTspice y devuelve (`.log`, texto del `.raw` o None si no lo dejó)."""
    cuerpo = netlist.strip()
    if cuerpo.lower().endswith(".end"):
        cuerpo = cuerpo[: -len(".end")].rstrip()
    with tempfile.TemporaryDirectory() as d:
        ruta = Path(d) / "c.net"
        ruta.write_text(f"{cuerpo}\n{opciones}\n.end\n", encoding="utf-8")
        subprocess.run(_orden(ruta), capture_output=True, timeout=300, check=False)
        log = (Path(d) / "c.log").read_bytes().decode("utf-8", "replace").replace("\0", "") \
            if (Path(d) / "c.log").exists() else ""
        raw = Path(d) / "c.raw"
        if not raw.exists():
            return log, None
        datos = raw.read_bytes()
    return log, datos.decode("utf-16-le" if b"\0" in datos[:20] else "utf-8", "replace")


def ltspice(netlist: str) -> dict[str, list[float]]:
    """Corre LTspice y devuelve {variable en minúsculas: [valores]} de su .raw ASCII."""
    log, texto = ltspice_crudo(netlist)
    assert texto is not None, f"LTspice no dejó .raw:\n{log}"
    assert "error" not in log.lower(), log
    cab, valores = texto.split("Values:", 1)
    nombres = [m.group(1).lower() for m in re.finditer(r"^\s*\d+\s+(\S+)\s+\S+\s*$",
                                                        cab.split("Variables:", 1)[1], re.MULTILINE)]
    nums = [float(x) for x in re.findall(r"[-+]?\d+\.\d+e[-+]\d+", valores)]
    n = len(nombres)
    puntos = len(nums) // n
    return {nombre: [nums[k * n + i] for k in range(puntos)] for i, nombre in enumerate(nombres)}
