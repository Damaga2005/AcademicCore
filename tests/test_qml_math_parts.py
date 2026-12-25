# SPDX-License-Identifier: MIT
"""Matemáticas dice en pantalla qué apartados no ha entendido."""

from __future__ import annotations

import pytest

pytest.importorskip("PySide6.QtQuickWidgets")

from academic_core.ui.qml_math import MathBridge


def test_the_parts_it_cannot_read_are_named(qtbot):
    from academic_core.ui.qml_nav import Nav

    desk = MathBridge(Nav(core=None))
    desk.detect("Sea f(x) = x^2 - 4. a) Calcula f'(x). b) ¿De qué color es? c) Calcula la integral de f entre 0 y 3.")
    g = desk.guess
    assert g["found"] and g["parts"] and g["unread"] == "b)" and len(g["others"]) == 1
    desk.detect("Deriva x^2")
    assert desk.guess["unread"] == ""
