# SPDX-License-Identifier: MIT
"""Regresiones del hash memorizado de ``mathlab`` y de la carga perezosa de ``signals``."""

from __future__ import annotations

import copy
import pickle
import subprocess
import sys
from dataclasses import fields

import pytest

from academic_core.domain.circuits.mathlab import expresiones_ast as A

_X = A.Sym("x")


@pytest.mark.parametrize("node", [
    A.Add(_X, _X), A.Sub(_X, _X), A.Mul(_X, _X), A.Div(_X, _X), A.Pow(_X, _X),
    A.Neg(_X), A.Call("sin", (_X,)), A.Root(2, _X),
], ids=lambda n: type(n).__name__)
def test_hashed_node_keeps_only_its_fields(node):
    before = hash(node)
    names = [f.name for f in fields(node)]
    assert list(node.__dict__) == names
    assert type(node)(**node.__dict__) == node
    for other in (copy.copy(node), copy.deepcopy(node), pickle.loads(pickle.dumps(node))):
        assert other == node and hash(other) == before
        assert list(other.__dict__) == names


@pytest.mark.parametrize("first", [
    "from academic_core.domain.signals import BackendAdapter",
    "import academic_core.domain.signals.backend",
    "from academic_core.domain.signals.model import *",
    "pass",
])
def test_signals_backend_is_the_object_in_any_import_order(first):
    code = (f"{first}\n"
            "from academic_core.domain.signals import backend, BackendAdapter\n"
            "assert isinstance(backend, BackendAdapter), backend\n")
    subprocess.run([sys.executable, "-c", code], check=True)
