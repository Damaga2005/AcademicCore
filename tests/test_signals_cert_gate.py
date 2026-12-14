# SPDX-License-Identifier: MIT
"""Tests del gate global de SignalsLab (tools/signals_cert_gate.py)."""

import importlib.util
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]


def _load_gate():
    spec = importlib.util.spec_from_file_location("signals_cert_gate", ROOT / "tools" / "signals_cert_gate.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_signals_gate_inventory_and_structure_pass():
    gate = _load_gate()
    counts, problems = gate.check(include_ui=False, include_delegation=True)
    assert problems == []
    total_impl = sum(v for (fam, st), v in counts.items() if st == "IMPLEMENTADO")
    assert total_impl >= 25


def test_signals_gate_inventory_has_no_partial_states():
    gate = _load_gate()
    _counts, problems = gate.check_inventory()
    assert problems == []
    assert not any("PARCIAL" in str(p) or "PENDIENTE" in str(p) for p in problems)
