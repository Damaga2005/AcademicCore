# SPDX-License-Identifier: MIT
"""Qué tests elige ``tools/pruebas_afectadas.py``."""

from __future__ import annotations

import importlib.util
from pathlib import Path

_ruta = Path(__file__).resolve().parents[1] / "tools" / "pruebas_afectadas.py"
_spec = importlib.util.spec_from_file_location("pruebas_afectadas", _ruta)
P = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(P)

TESTS = {
    "tests/test_architecture.py": "",
    "tests/test_a.py": "from academic_core.application import audio_study as S",
    "tests/test_b.py": "from academic_core.application import (\n    listen,\n    audio_study,\n)",
    "tests/test_c.py": "import academic_core.application.audio_study",
    "tests/test_d.py": "from academic_core.application import audio_study_extra",
}


def test_direct_references_and_architecture_are_chosen():
    elegidos, sueltos = P.seleccion(["src/academic_core/application/audio_study.py"], TESTS)
    assert elegidos == ["tests/test_a.py", "tests/test_architecture.py", "tests/test_b.py", "tests/test_c.py"]
    assert sueltos == []


def test_a_changed_test_runs_and_unreferenced_code_is_reported():
    elegidos, sueltos = P.seleccion(["tests/test_d.py", "src/academic_core/application/zzz.py", "README.md"], TESTS)
    assert elegidos == ["tests/test_architecture.py", "tests/test_d.py"]
    assert sueltos == ["src/academic_core/application/zzz.py"]


def test_the_test_named_after_the_module_runs_too():
    elegidos, sueltos = P.seleccion(["src/academic_core/application/circuit_gate.py"],
                                    {"tests/test_circuit_gate_truth.py": "from x import y"})
    assert elegidos == ["tests/test_circuit_gate_truth.py"] and sueltos == []
