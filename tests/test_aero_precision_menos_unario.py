"""Guardia: sin menos unario de Python sobre expresiones ``ctx.…`` en satcom y orbital.

``-x`` sobre un ``Decimal`` redondea con el contexto global (28 cifras), no con el de
50 del motor; se usa ``ctx.minus``. Es un escaneo textual del código: detecta la forma
``-ctx.<op>(…)`` tras ``(``, ``=``, ``,`` o espacio. No detecta ``-variable`` en general
ni demuestra la precisión numérica de ningún resultado.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1] / "src" / "academic_core" / "domain" / "circuits"
_PATTERN = re.compile(r"(?<=[(=,\s])-ctx\.")


@pytest.mark.parametrize("package", ["satcom", "orbital"])
def test_sin_menos_unario_sobre_ctx(package):
    hits = []
    for path in sorted((ROOT / package).rglob("*.py")):
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            code = line.split("#", 1)[0]
            if _PATTERN.search(code):
                hits.append(f"{path.name}:{n}: {line.strip()}")
    assert not hits, "\n".join(hits)


def test_el_guardia_detecta_la_forma():
    assert _PATTERN.search("x = ctx.exp(-ctx.divide(h, 2))")
    assert not _PATTERN.search("x = ctx.exp(ctx.minus(ctx.divide(h, 2)))")
    assert not _PATTERN.search("y = a - ctx.divide(h, 2)")
