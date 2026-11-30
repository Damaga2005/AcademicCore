# SPDX-License-Identifier: MIT
"""Lógica de agrupación y emparejamiento de ``tools/catalogo_upc.py`` (sin ejecutar pytest dentro)."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

_spec = importlib.util.spec_from_file_location("catalogo_upc", Path(__file__).parents[1] / "tools" / "catalogo_upc.py")
C = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(C)


@pytest.mark.parametrize("nombre, grupo", [
    ("test_f1213_p1_fasorial_con_y_sin_la_aproximacion", "f1213_p1"),
    ("test_f1213_p5_y_f1819_p6_ecuaciones_de_estado", "f1213_p5_y_f1819_p6"),
    ("test_mos_p3_1213t", "mos_p3_1213t"),
    ("test_0809t_completo", "0809t"),
    ("test_a2_fases_impresas_a_b_c", "a2"),
])
def test_grupo(nombre, grupo):
    assert C._grupo(nombre) == grupo


@pytest.mark.parametrize("clave, grupo, casa", [
    ("F1213-P1", "f1213_p1", True), ("12/13 T (MOS P3)", "mos_p3_1213t", True),
    ("11/12 P (MOS)", "mos_1112p", True), ("08/09 T", "0809p", False), ("F1213-P1", "f1213_p2", False),
    ("P2223-P2a", "p2223_y_p2324_p2", False),
])
def test_casa(clave, grupo, casa):
    assert C._casa(clave, grupo, ()) is casa


def test_el_documento_existe_y_declara_el_examen_sin_solucion():
    t = C.SALIDA.read_text(encoding="utf-8")
    assert "SIN solución oficial: no cuenta" in t and "## Total" in t
