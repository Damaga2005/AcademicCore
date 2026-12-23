# SPDX-License-Identifier: MIT
"""Extrae de los modelos SPICE de SKY130 (SkyWater, Apache-2.0) los *bins* de nfet_01v8 y
pfet_01v8 (esquina tt) que cubren las geometrías que usan las pruebas de metaestabilidad de
DL-8b, y escribe ``tests/spice/sky130/`` (modelos reducidos, licencia y procedencia).

Uso (una vez, con red): ``python tools/sky130_subconjunto.py DIRECTORIO_CON_LOS_ORIGINALES``.
El directorio tiene la estructura del repositorio ``google/skywater-pdk-libs-sky130_fd_pr``
(``cells/...``, ``models/parameters/lod.spice``). Se comprueba el SHA-256 de cada original
antes de usarlo; si no coincide con el anotado aquí, el script se para.

Qué se cambia respecto al original (Apache-2.0 §4b): de cada archivo ``*__tt.pm3.spice`` solo
se quedan las líneas hasta el primer ``.model``, los ``.model`` cuyo intervalo [lmin, lmax] ×
[wmin, wmax] (cerrado) contiene alguna de las geometrías de ``GEOMETRIAS`` y el ``.ends``; el resto del
texto no se toca. Los demás archivos se copian enteros (todos van al mismo directorio, así
que el ``.include`` del ``tt.corner`` del pfet encuentra el reducido sin cambiarlo).
"""

from __future__ import annotations

import hashlib
import re
import sys
from pathlib import Path

COMMIT = "f62031a1be9aefe902d6d54cddd6f59b57627436"
ORIGINALES = {
    "cells/nfet_01v8/sky130_fd_pr__nfet_01v8__tt.pm3.spice":
        "3d706d50cf2e57175aea78bcf27e4ee07d9f750b154a4b06e6090531364a831b",
    "cells/nfet_01v8/sky130_fd_pr__nfet_01v8__mismatch.corner.spice":
        "24a3b29d7d7f26f99098811c31eb5497950a3aed520ab83768a96f35467fe818",
    "cells/pfet_01v8/sky130_fd_pr__pfet_01v8__tt.pm3.spice":
        "bf40d8c358fc11998f60f3734208dce44c206b0007a51c7bb5680f55d41a5c55",
    "cells/pfet_01v8/sky130_fd_pr__pfet_01v8__tt.corner.spice":
        "641d251a08bf9ddcfc67ba4bd4698ae1978d09447eb6ebf90055fdf3d21917ab",
    "cells/pfet_01v8/sky130_fd_pr__pfet_01v8__mismatch.corner.spice":
        "f4d560668712678ea60641de923fce7691e64acda951949f840986837c31741a",
    "models/parameters/lod.spice":
        "6200b50c14eebb68d8009ca68e452d4c045e2d25d7438ee417c155883527fd7c",
}
#: (L, W) en µm de cada transistor de los circuitos de las pruebas
GEOMETRIAS = {
    "nfet": [(0.15, 0.42), (0.15, 0.65), (0.15, 1.0), (0.15, 2.0), (0.5, 1.0)],
    "pfet": [(0.15, 0.84), (0.15, 1.0), (0.15, 2.0), (0.15, 4.0), (0.5, 2.0)],
}
DESTINO = Path(__file__).resolve().parent.parent / "tests" / "spice" / "sky130"


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _reduce(texto: str, geoms) -> tuple[str, int, int]:
    lineas = texto.splitlines(keepends=True)
    inicios = [i for i, x in enumerate(lineas) if x.startswith(".model")]
    fin = next(i for i, x in enumerate(lineas) if x.startswith(".ends"))
    out = lineas[:inicios[0]]
    quedan = 0
    for a, b in zip(inicios, [*inicios[1:], fin], strict=True):
        bloque = "".join(lineas[a:b])
        v = {k: float(x) for k, x in re.findall(r"\b([lw]m(?:in|ax))\s*=\s*([-+0-9.eE]+)",
                                                  bloque)}
        # intervalos cerrados con holgura relativa: una geometría en el borde de dos bins
        # (p. ej. W = 0,42 µm) se queda con los dos, elija el que elija el simulador
        def dentro(x, lo, hi):
            return lo * (1 - 1e-9) <= x * 1e-6 <= hi * (1 + 1e-9)
        if any(dentro(L, v["lmin"], v["lmax"]) and dentro(W, v["wmin"], v["wmax"])
               for L, W in geoms):
            out.append(bloque)
            quedan += 1
    out += lineas[fin:]
    return "".join(out), quedan, len(inicios)


def main(origen: str) -> None:
    raiz = Path(origen)
    for rel, sha in ORIGINALES.items():
        if _sha(raiz / rel) != sha:
            sys.exit(f"{rel}: el SHA-256 no es el del commit {COMMIT}")
    DESTINO.mkdir(parents=True, exist_ok=True)
    resumen = []
    for rel in ORIGINALES:
        texto = (raiz / rel).read_text(encoding="utf-8")
        nombre = Path(rel).name
        if rel.endswith("__tt.pm3.spice"):
            tipo = "nfet" if "nfet" in rel else "pfet"
            texto, q, n = _reduce(texto, GEOMETRIAS[tipo])
            resumen.append(f"{nombre}: {q} de {n} bins")
        (DESTINO / nombre).write_text(texto, encoding="utf-8")
    print("\n".join(resumen))


if __name__ == "__main__":
    main(sys.argv[1])
