# SPDX-License-Identifier: MIT
"""Coherencia del inventario de certificación A-04…A-07 (no exige que esté certificado).

La puerta ``tools/aero_cert_gate_a04_a07.py`` falla mientras haya huecos; este test solo comprueba que
el inventario sea coherente: ids únicos y disjuntos de los de A-01…A-03, estados válidos,
ficheros OFICIAL existentes y NA con motivo. Así un ítem no puede subir a OFICIAL sin un
fichero de validación real.
"""

from __future__ import annotations

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import aero_cert_gate_a04_a07 as G  # noqa: E402
from aero_cert_inventario import ITEMS as ITEMS_A01_A03  # noqa: E402
from aero_cert_inventario_a04_a07 import ESTADOS, ITEMS  # noqa: E402


def test_inventory_is_consistent():
    _, problems = G.check()
    structural = [p for p in problems if "id duplicado" in p or "estado desconocido" in p
                  or "sin fichero de validación" in p or "NA sin motivo" in p]
    assert structural == []


def test_families_and_ids_are_disjoint_from_a01_a03():
    assert {fam for _, fam, _, _, _ in ITEMS} <= {"A-04", "A-05", "A-06", "A-07"}
    ids = {iid for iid, *_ in ITEMS}
    assert len(ids) == len(ITEMS)
    assert ids.isdisjoint({iid for iid, *_ in ITEMS_A01_A03})


def test_every_official_item_points_to_a_validation_file():
    for iid, fam, scope, state, evidence in ITEMS:
        assert state in ESTADOS
        if state == "OFICIAL":
            assert (ROOT / evidence).is_file(), iid
            assert evidence.startswith("tests/test_aero_"), iid


def test_gate_reports_not_certified_while_gaps_remain(capsys):
    counts, problems = G.check()
    gaps = [i for i in ITEMS if i[3] not in ("OFICIAL", "NA")]
    assert (len(problems) > 0) == (len(gaps) > 0)
    assert G.main() == (1 if gaps else 0)
    capsys.readouterr()