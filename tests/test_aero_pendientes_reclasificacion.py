# SPDX-License-Identifier: MIT
"""Reclasificación de pendientes (capa 43): el anexo generado coincide con los
inventarios y cubre exactamente los ítems que hacen fallar ambas puertas."""

from __future__ import annotations

import importlib.util
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from aero_cert_inventario import ITEMS as ITEMS_A01  # noqa: E402
from aero_cert_inventario_a04_a07 import ITEMS as ITEMS_A04  # noqa: E402


def _load_tool():
    spec = importlib.util.spec_from_file_location(
        "aero_pendientes_reclasificacion",
        ROOT / "tools" / "aero_pendientes_reclasificacion.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_anexo_reproducible_y_cubre_las_dos_puertas():
    tool = _load_tool()
    on_disk = (ROOT / "docs" / "labs" / "AEROSPACE_PENDIENTES_RECLASIFICACION.md").read_text(
        encoding="utf-8")
    assert on_disk == tool.build_markdown()
    pending = {it[0] for it in ITEMS_A01 + ITEMS_A04
               if it[3] in ("PUBLICADA", "ORACULO", "PARCIAL", "HUECO")}
    assert len(pending) == 65
    rows = re.findall(r"^\| ([A-Z]{2}-\d{2}[a-z]?) \| A-0\d \|", on_disk, flags=re.M)
    assert set(rows) == pending and len(rows) == 65
    allowed = {"SIN_CASO_OFICIAL", "FUENTE_PUBLICADA_NO_OFICIAL", "ALCANCE_PARCIAL",
               "ERRATA_O_MODELO", "DATOS_AUSENTES_EN_ENUNCIADO", "EXCLUIDO_MOTIVADO",
               "SIN_IMPLEMENTAR"}
    cats = set(re.findall(r"^\| [A-Z]{2}-\d{2}[a-z]? \| A-0\d \| \w+ \| ([A-Z_]+) \|",
                          on_disk, flags=re.M))
    assert cats <= allowed
    assert "| PH-15 | A-06 | HUECO | EXCLUIDO_MOTIVADO |" in on_disk
    assert "| AS-14b |" in on_disk and "DATOS_AUSENTES_EN_ENUNCIADO" in on_disk