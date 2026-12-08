# SPDX-License-Identifier: MIT
"""Coherencia del inventario de certificación A-01/A-02/A-03 (no exige que esté certificado).

La puerta ``tools/aero_cert_gate.py`` falla mientras haya huecos; este test solo comprueba que
el inventario sea coherente: ids únicos, estados válidos, ficheros OFICIAL existentes y NA con
motivo. Así un ítem no puede subir a OFICIAL sin un fichero de validación real.
"""

from __future__ import annotations

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import aero_cert_gate as G  # noqa: E402
from aero_cert_inventario import ESTADOS, ITEMS  # noqa: E402


def test_inventory_is_consistent():
    _, problems = G.check()
    structural = [p for p in problems if "duplicado" in p or "desconocido" in p or "sin fichero" in p
                  or "sin motivo" in p]
    assert structural == []


def test_every_official_item_points_to_a_validation_file():
    for iid, fam, scope, state, evidence in ITEMS:
        assert state in ESTADOS
        if state == "OFICIAL":
            assert (ROOT / evidence).is_file(), iid
            assert "validacion" in evidence or "nptel" in evidence or "atmosfera_superior" in evidence \
                or "propagacion" in evidence, iid


def test_gate_reports_not_certified_while_gaps_remain():
    counts, problems = G.check()
    gaps = [i for i in ITEMS if i[3] not in ("OFICIAL", "NA")]
    assert (len(problems) > 0) == (len(gaps) > 0)
    assert G.main() == (1 if gaps else 0)
