# SPDX-License-Identifier: MIT
"""Los programas de fuera que la app sabe usar y si están en este equipo. Puede tardar: se llama desde otro hilo."""

from __future__ import annotations

import shutil


def found(core) -> list[dict]:
    from academic_core.infrastructure.ngspice import NgSpiceDiscovery
    from academic_core.infrastructure.vision import tesseract
    spice = NgSpiceDiscovery.detect(core.settings.simulation.ngspice_path, 5.0)
    model = core.statement_reader.ready() if core.statement_reader else ""
    rows = [("Motor PDF integrado", "Informes en A4 (Qt)", True),
            (f"ngspice {spice.version}" if spice.verified else "ngspice", "Comprobar las simulaciones con otro programa",
             spice.verified),
            ("ffmpeg", "Exportar el paso a paso en MP4", shutil.which("ffmpeg")),
            ("Tesseract", "Leer circuitos desde una foto", tesseract()),
            (f"Ollama · {model}" if model else "Ollama", "Segunda lectura de los enunciados", model),
            ("Stirling PDF", "Servidor aparte para trabajar con PDF", core.stirling.detect()["alive"])]
    return [{"name": name, "note": note, "found": bool(ok),
             "state": "Integrado" if name == rows[0][0] else "Encontrado" if ok else "No encontrado"} for name, note, ok in rows]
