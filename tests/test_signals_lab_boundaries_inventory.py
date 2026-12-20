# SPDX-License-Identifier: MIT
"""Verifier of the SignalsLab boundary inventory (SIG-GAP-07, 2026-12-20).

It checks:
* every public boundary name (discovered by AST) is classified;
* every DELEGA really reaches a canonical engine (transitive AST analysis);
* every name is referenced by at least one test;
* there are no reimplementation fingerprints and no forbidden TRS 230918 ↔
  communications imports;
* the generated document is up to date;
* the verifier is not vacuous."""
import importlib.util
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]


def _mod():
    spec = importlib.util.spec_from_file_location("signals_lab_boundaries", RAIZ / "tools" / "signals_lab_boundaries.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_inventory_has_no_problems():
    assert _mod().problemas() == []


def test_counts_are_not_trivial():
    m = _mod()
    nombres = m.descubrir()
    assert len(nombres) >= 71
    clases = [m.INVENTARIO[q][0] for q in nombres]
    assert clases.count("DELEGA") >= 35 and clases.count("PROPIO") >= 10
    assert sum(m.alcanza_canonico().values()) >= 35
    assert len(m.matriz_separacion()) == len(m.TRS_230918) + len(m.COMUNICACIONES)


def test_document_is_up_to_date():
    m = _mod()
    assert m.DOC.read_text(encoding="utf-8") == m.informe(), "regenerar con tools/signals_lab_boundaries.py --write"


def test_verifier_is_not_vacuous(monkeypatch):
    m = _mod()
    inv = dict(m.INVENTARIO)
    inv["transmission_lines.phase_velocity_from_velocity_factor"] = ("DELEGA", "falso")
    del inv["transmission_lines.calculate_vswr"]
    inv["transmission_lines.fantasma"] = ("PROPIO", "x")
    inv["gaussian_q.q_func"] = ("PROPIO", " ")
    monkeypatch.setattr(m, "INVENTARIO", inv)
    probs = m.problemas()
    assert any("phase_velocity_from_velocity_factor: DELEGA pero no alcanza" in p for p in probs)
    assert any("sin clasificar: transmission_lines.calculate_vswr" in p for p in probs)
    assert any("inexistente: transmission_lines.fantasma" in p for p in probs)
    assert any("gaussian_q.q_func: sin motivo" in p for p in probs)
    monkeypatch.setattr(m, "INVENTARIO", dict(m.INVENTARIO))
    monkeypatch.setattr(m, "HUELLAS", {"prueba": r"\bLIGHT_SPEED\b"})
    assert any("huella de reimplementación" in p for p in m.problemas())
    monkeypatch.setattr(m, "COMUNICACIONES", m.COMUNICACIONES + ("error_surface",))
    assert any("importación cruzada no permitida: error_surface" in p for p in m.problemas())
    monkeypatch.setattr(m, "FUERA_DE_ALCANCE", (("no/existe.py", "x"),))
    assert any("ruta citada inexistente" in p for p in m.problemas())


def test_transitive_analysis_sees_through_local_imports_and_reexports():
    a = _mod().alcanza_canonico()
    assert a["ofdm_modulation.constellation_points"]  # local import inside the function
    assert a["trs_digital.q_func"]  # re-export of gaussian_q
    assert a["biquad_sos.FixedPointQuantizer"]  # fixed-point engine shared with DigitalLab
    assert not a["fixed_point_dsp.quantize_fixed_point"]  # the engine itself is not a delegator
    assert not a["transmission_lines.solve_double_stub_matching"]
