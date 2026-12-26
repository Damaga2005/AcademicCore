"""numpy, con un solo hilo desde que se importa la app (ver ``academic_core/__init__.py``)."""

from __future__ import annotations

import os
import subprocess
import sys

import pytest


@pytest.mark.parametrize("given, expected", [(None, "1"), ("3", "3")])
def test_the_app_asks_for_one_thread(given, expected):
    env = {k: v for k, v in os.environ.items() if k != "OPENBLAS_NUM_THREADS"} | ({} if given is None else {"OPENBLAS_NUM_THREADS": given})
    code = "import sys, academic_core; assert 'numpy' not in sys.modules; import os; print(os.environ['OPENBLAS_NUM_THREADS'])"
    assert subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True, check=True).stdout.strip() == expected
