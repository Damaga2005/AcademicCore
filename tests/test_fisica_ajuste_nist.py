# SPDX-License-Identifier: MIT
"""El ajuste de leyes frente a los valores certificados de NIST (Statistical Reference Datasets, https://www.itl.nist.gov/div898/strd/).

Los archivos de ``tests/nist_strd`` son los originales, sin tocar: de ellos se leen los datos y también los parámetros,
sus desviaciones típicas y la desviación residual certificados. Tolerancias relativas: 1e-9 en los lineales y 1e-7 en los no
lineales para los valores (NIST da 15 y 11 cifras), y 1e-6 para las desviaciones típicas.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from academic_core.application.physics_data import Ask, study
from academic_core.domain.circuits.physics.ajuste_leyes import ajustar, derivado

HERE = Path(__file__).parent / "nist_strd"
#: archivo → (ley, cómo se lee cada parámetro certificado en los de la ley)
CASES = {
    "Norris": ("recta", (lambda p: p[1], lambda p: p[0])),
    "NoInt1": ("proporcional", (lambda p: p[0],)),
    "Pontius": ("parabola", (lambda p: p[0], lambda p: p[1], lambda p: p[2])),
    "DanWood": ("potencia", (lambda p: p[0], lambda p: p[1])),
    "Misra1a": ("carga", (lambda p: p[0], lambda p: 1 / p[1])),   # NIST da b2 = 1/τ
    "BoxBOD": ("carga", (lambda p: p[0], lambda p: 1 / p[1])),
}


def _read(name: str):
    lines = (HERE / f"{name}.dat").read_text(encoding="latin-1").splitlines()
    first, last = map(int, re.search(r"Data\s+\(lines (\d+) to (\d+)\)", "\n".join(lines)).groups())
    points = [(float(x), float(y)) for y, x in (t.split() for t in lines[first - 1:last])]
    head = lines[:first - 1]
    certified = [tuple(map(float, t.split()[-2:])) for t in head if re.match(r"\s+(B\d\s|b\d =)", t)]
    residual = next(float(t.split()[-1]) for t in head if re.search(r"Standard Deviation[: ]+[\d.]", t))
    return points, certified, residual


@pytest.mark.parametrize("name", CASES)
def test_certified_values(name):
    law, reads = CASES[name]
    points, certified, residual = _read(name)
    assert len(certified) == len(reads)
    fit = ajustar(law, points)
    close = 1e-9 if name in ("Norris", "NoInt1", "Pontius") else 1e-7
    for read, (value, spread) in zip(reads, certified, strict=True):
        v, u = derivado(fit, read)
        assert v == pytest.approx(value, rel=close) and u == pytest.approx(spread, rel=1e-6)
    assert fit.desviacion == pytest.approx(residual, rel=1e-7)


def test_the_screen_path_gives_the_same():
    """El mismo camino que la pantalla: el texto de la tabla, con su cabecera."""
    points, certified, _s = _read("DanWood")
    s = study(Ask("T (K), E\n" + "\n".join(f"{x!r}, {y!r}" for x, y in points), law="potencia"))
    assert s.lines[0].value == pytest.approx(certified[1][0], rel=1e-7) and s.lines[0].text == "3,86 ± 0,05"
