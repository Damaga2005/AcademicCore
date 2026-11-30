# SPDX-License-Identifier: MIT
"""La auditoría estática de la regla 11 (``tools/auditoria_regla11.py``): los ficheros revisados a
mano quedan sin señales, el detector caza las formas que la regla prohíbe y deja pasar las que
permite, y el inventario de ``docs/labs/CIRCUITS_REGLA11_AUDITORIA.md`` está al día.

Límites: heurística sintáctica (ver el docstring de la herramienta); que no haya señales en un
fichero no prueba que cumpla la regla."""

from __future__ import annotations

import importlib.util
import textwrap
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("auditoria_regla11", RAIZ / "tools" / "auditoria_regla11.py")
A = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(A)


@pytest.mark.parametrize("nombre", A.AUDITADOS)
def test_los_ficheros_revisados_no_tienen_senales(nombre):
    assert A.senales(RAIZ / "tests" / nombre) == []


def _s(tmp_path, codigo):
    p = tmp_path / "test_x.py"
    p.write_text(textwrap.dedent(codigo), encoding="utf-8")
    return [t for _n, _l, t in A.senales(p)]


@pytest.mark.parametrize("codigo, tipo", [
    ("def test_a():\n    ae = 10e-4 * (0.25e-4 - 3)\n    f(ae)\n", "dato calculado"),
    ("def test_a():\n    f(\"x\", 2.5 - 1.2)\n", "dato calculado"),
    ("def test_a():\n    r = f()\n    f(f\"{2 * r} cm2\")\n", "dato calculado"),
    ("def test_a():\n    r = f()\n    assert 2.5 - float(r.valor['Vgs']) == 1\n", "cuenta sobre la salida"),
    ("def test_a():\n    r = f()\n    x = r.valor['a'] + 1\n", "cuenta sobre la salida"),
    ("def test_a():\n    for _ in range(40):\n        pass\n", "búsqueda"),
])
def test_el_detector_caza_lo_prohibido(tmp_path, codigo, tipo):
    assert tipo in _s(tmp_path, codigo)


@pytest.mark.parametrize("codigo", [
    "def test_a():\n    r = f()\n    assert float(r.valor['x']) * 1e6 == pytest.approx(0.037 * 2, rel=0.02)\n",
    "def test_a():\n    assert g(lambda j: 2 * j['Vi'] + 10)\n",
    "def test_a():\n    assert f(F(5, 2), -3) == F(1, 4)\n",
    "def test_a_parcial():\n    x = 2.5 - 1\n    for _ in range(3):\n        pass\n",
])
def test_el_detector_deja_pasar_lo_permitido(tmp_path, codigo):
    assert _s(tmp_path, codigo) == []


def test_el_inventario_esta_al_dia():
    assert (RAIZ / "docs" / "labs" / "CIRCUITS_REGLA11_AUDITORIA.md").read_text(encoding="utf-8") == A.informe()
