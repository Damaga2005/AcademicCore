# SPDX-License-Identifier: MIT
"""Ayudante de las pruebas externas con LTspice real (`ACORE_LTSPICE`).

`ACORE_LTSPICE` es un lanzador que recibe la ruta absoluta de un netlist y deja
al lado su `.raw` en ASCII y su `.log` (en Linux, `circuits_ltspice_wine.sh`).
"""

from __future__ import annotations

import os
import re
import subprocess
import tempfile
from pathlib import Path

LANZADOR = os.environ.get("ACORE_LTSPICE", "")

_OPCIONES = ".options reltol=1e-9 abstol=1e-18 vntol=1e-12 gmin=1e-30"


def ltspice(netlist: str) -> dict[str, list[float]]:
    """Corre LTspice y devuelve {variable en minúsculas: [valores]} de su .raw ASCII."""
    cuerpo = netlist.strip()
    if cuerpo.lower().endswith(".end"):
        cuerpo = cuerpo[: -len(".end")].rstrip()
    with tempfile.TemporaryDirectory() as d:
        ruta = Path(d) / "c.net"
        ruta.write_text(f"{cuerpo}\n{_OPCIONES}\n.end\n", encoding="utf-8")
        subprocess.run([LANZADOR, str(ruta)], capture_output=True, timeout=300, check=False)
        log = (Path(d) / "c.log").read_bytes().decode("utf-8", "replace").replace("\0", "") \
            if (Path(d) / "c.log").exists() else ""
        raw = Path(d) / "c.raw"
        assert raw.exists(), f"LTspice no dejó .raw:\n{log}"
        datos = raw.read_bytes()
    texto = datos.decode("utf-16-le" if b"\0" in datos[:20] else "utf-8", "replace")
    assert "error" not in log.lower(), log
    cab, valores = texto.split("Values:", 1)
    nombres = [m.group(1).lower() for m in re.finditer(r"^\s*\d+\s+(\S+)\s+\S+\s*$",
                                                        cab.split("Variables:", 1)[1], re.MULTILINE)]
    nums = [float(x) for x in re.findall(r"[-+]?\d+\.\d+e[-+]\d+", valores)]
    n = len(nombres)
    puntos = len(nums) // n
    return {nombre: [nums[k * n + i] for k in range(puntos)] for i, nombre in enumerate(nombres)}
