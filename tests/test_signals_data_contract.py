# SPDX-License-Identifier: MIT
"""Verificador del contrato de adquisición y procedencia (SIG-GAP-05, 2026-12-20): cada
flujo y cada campo está clasificado (✔ con pruebas existentes, o n/a con motivo), no hay
celdas ✘, las funciones sembradas son exactamente las descubiertas por AST y el documento
generado está al día. Incluye pruebas de que el verificador no es vacuo."""
import copy
import importlib.util
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]


def _mod():
    spec = importlib.util.spec_from_file_location("signals_data_contract", RAIZ / "tools" / "signals_data_contract.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_contract_has_no_problems():
    m = _mod()
    assert m.problemas() == []


def test_every_seeded_function_has_a_row():
    m = _mod()
    filas = {f.split(" · ", 1)[1] for f in m.flujos() if f.startswith("Función sembrada · ")}
    assert filas == set(m.mc_inv.descubrir()) and len(filas) >= 22


def test_user_callable_rows_match_the_recorder_refusals():
    """The rows marked as 'user callable' are exactly the specs the recorder refuses."""
    import sys

    sys.path.insert(0, str(RAIZ / "tests"))
    from test_signals_experiment_record import SPECS

    m = _mod()
    assert set(m.CALLABLE_USUARIO) == {n for n, s in SPECS.items() if not s[2]}


def test_document_is_up_to_date():
    m = _mod()
    assert m.DOC.read_text(encoding="utf-8") == m.informe(), "regenerar con tools/signals_data_contract.py --write"


def test_verifier_is_not_vacuous(monkeypatch):
    m = _mod()
    fijos = copy.deepcopy(m.FLUJOS_FIJOS)
    flujo = next(iter(fijos))
    fijos[flujo]["fs"] = ("✘", "falta")
    monkeypatch.setattr(m, "FLUJOS_FIJOS", fijos)
    assert any("falta" in p for p in m.problemas())
    fijos = copy.deepcopy(m.FLUJOS_FIJOS)
    del fijos[flujo]["fs"]
    fijos[flujo]["duración"] = ("✔", ["test_signals_data_provenance_io.py::no_existe"])
    fijos[flujo]["N"] = ("✔", [])
    fijos[flujo]["semilla"] = ("n/a", " ")
    monkeypatch.setattr(m, "FLUJOS_FIJOS", fijos)
    probs = m.problemas()
    assert any("sin clasificar" in p for p in probs)
    assert any("inexistente" in p for p in probs)
    assert any("sin pruebas" in p for p in probs)
    assert any("sin motivo" in p for p in probs)
