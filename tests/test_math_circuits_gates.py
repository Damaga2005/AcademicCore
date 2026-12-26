# SPDX-License-Identifier: MIT
"""Pruebas de los gates ejecutables de Matemáticas (M-00..M-19) y Circuitos (CI-10/CI-11/CI-12)."""

from __future__ import annotations

import os
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]


def _run(script: str, *args: str) -> subprocess.CompletedProcess[str]:
    env = {**os.environ, "PYTHONPATH": str(ROOT / "src")}
    return subprocess.run(
        [sys.executable, str(ROOT / "tools" / script), *args],
        cwd=str(ROOT),
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=120,
    )


def test_math_family_gate_fails_closed_and_passes_local():
    strict = _run("math_family_gate.py")
    assert strict.returncode == 1
    assert "NO CERTIFICADO" in strict.stdout
    assert "20 / 20" in strict.stdout

    local = _run("math_family_gate.py", "--local-ok")
    assert local.returncode == 0, local.stdout + local.stderr
    assert "0 fallos" in local.stdout


def test_circuits_family_gates_fail_closed_and_pass_local():
    strict = _run("circuits_family_gates.py")
    assert strict.returncode == 1
    assert "NO CERTIFICADO" in strict.stdout
    for phase in ("CI-10", "CI-11", "CI-12"):
        assert phase in strict.stdout

    local = _run("circuits_family_gates.py", "--local-ok")
    assert local.returncode == 0, local.stdout + local.stderr
    assert "VERIFICADO EN LOCAL" in local.stdout
