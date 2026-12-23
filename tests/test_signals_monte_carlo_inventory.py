# SPDX-License-Identifier: MIT
"""Verificador del inventario de Monte Carlo (SIG-GAP-04 punto 4): toda función sembrada
del motor está clasificada, las pruebas citadas existen y el documento está al día."""
import ast
import importlib.util
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]


def _mod():
    spec = importlib.util.spec_from_file_location("signals_mc_inv", RAIZ / "tools" / "signals_monte_carlo_inventory.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_every_seeded_function_is_classified():
    m = _mod()
    desc = m.descubrir()
    assert len(desc) >= 22
    assert not [d for d in desc if d not in m.CLASIFICACION]
    assert not [c for c in m.CLASIFICACION if c not in desc], "clasificación de una función que ya no existe"


def test_states_have_their_evidence():
    m = _mod()
    nombres = {n.name for f in m.PRUEBAS for n in ast.parse((RAIZ / "tests" / f).read_text(encoding="utf-8")).body
               if isinstance(n, ast.FunctionDef)}
    for f, (estado, pruebas, nota) in m.CLASIFICACION.items():
        assert estado in ("teoría", "teoría parcial", "no es estimación"), f
        if estado == "no es estimación":
            assert not pruebas and nota.strip(), f
        else:
            assert pruebas and all(p in nombres for p in pruebas), f
        if estado == "teoría parcial":
            assert nota.strip(), f


def test_generated_document_is_current():
    m = _mod()
    assert m.SALIDA.read_text(encoding="utf-8") == m.informe(), (
        "regenerar: python tools/signals_monte_carlo_inventory.py --write")
