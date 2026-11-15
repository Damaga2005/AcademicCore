# SPDX-License-Identifier: MIT
"""Descarga los zips oficiales de MIT OCW y los PDF de TU Delft y comprueba las huellas SHA-256 del manifiesto.

Uso: python tools/verify_ocw_manifest.py [directorio_de_trabajo]   (necesita red; descarga ~280 MB)
Salida: una linea por PDF (OK / DISTINTO / FALTA) y un resumen; codigo de salida 1 si algun PDF no es OK.
Los PDF no se versionan (CC BY-NC-SA 4.0); el directorio de trabajo debe quedar fuera del repositorio.
"""
from __future__ import annotations

import hashlib
import sys
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
from ocw_manifest import MANIFEST_ROWS, MIT_ZIPS, TUDELFT_BASE  # noqa: E402


def _get(url: str, dest: Path) -> None:
    if not dest.exists():
        urllib.request.urlretrieve(url, dest)  # noqa: S310 (URLs fijas del manifiesto)


def main(work: Path) -> int:
    work.mkdir(parents=True, exist_ok=True)
    zips = {}
    for key, url in MIT_ZIPS.items():
        _get(url, work / Path(url).name)
        zips[key] = zipfile.ZipFile(work / Path(url).name)
    bad = 0
    for path, _estado, sha in MANIFEST_ROWS:
        course, rest = path.split("/", 1)
        if course == "tudelft":
            f = work / rest
            _get(TUDELFT_BASE + rest, f)
            data = f.read_bytes()
        else:
            hits = [n for n in zips[course].namelist() if n.endswith("/" + Path(rest).name)]
            if not hits:
                print("FALTA", path)
                bad += 1
                continue
            data = zips[course].read(hits[0])
        ok = hashlib.sha256(data).hexdigest() == sha
        bad += not ok
        print("OK" if ok else "DISTINTO", path)
    print(f"{len(MANIFEST_ROWS) - bad}/{len(MANIFEST_ROWS)} OK")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1] if len(sys.argv) > 1 else "ocw_work")))
