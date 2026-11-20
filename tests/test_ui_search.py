# SPDX-License-Identifier: MIT
"""Foco: paleta Ctrl+K (SearchDialog) — pista en español y mensaje sin resultados.

Estas pruebas son de UI pura: usan un ``core`` falso con ``unified_search.search``
y no tocan el motor ni la ventana principal.
"""
from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest  # noqa: E402
from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QDialog, QLabel  # noqa: E402

from academic_core.ui.search import SearchDialog  # noqa: E402


class FakeHit:
    def __init__(self, title: str, kind: str = "nota"):
        self.title = title
        self.kind = kind


class FakeSearch:
    """Imita el service real: mínimo 2 caracteres y filtro por substring."""

    def __init__(self, hits):
        self._hits = list(hits)
        self.calls = []

    def search(self, query, limit=30):
        self.calls.append((query, limit))
        q = (query or "").strip().lower()
        if len(q) < 2:
            return []
        return [h for h in self._hits if q in h.title.lower()][:limit]


class FakeCore:
    def __init__(self, hits=()):
        self.unified_search = FakeSearch(hits)


DEFAULT_GOTO = [("Ir a Inicio", "home"), ("Ir a Notas", "notes")]


@pytest.fixture
def make_dialog(qtbot):
    def _make(hits=(), goto=None):
        dlg = SearchDialog(FakeCore(hits), goto=DEFAULT_GOTO if goto is None else goto)
        qtbot.addWidget(dlg)
        dlg.show()
        return dlg
    return _make


def test_no_query_shows_goto_rows_only(make_dialog):
    dlg = make_dialog(hits=[FakeHit("Derivada de x^2")])
    assert dlg._rows == [("route", "home"), ("route", "notes")]
    assert dlg.result_list.count() == 2
    # Hay filas: el mensaje de "sin resultados" permanece oculto.
    assert dlg.no_results.isHidden()


def test_no_results_message_visible(make_dialog):
    dlg = make_dialog()
    dlg.search_box.setText("zzzz")  # textChanged -> refresh() sincrónico
    assert dlg.result_list.count() == 0
    assert dlg._rows == []
    assert not dlg.no_results.isHidden()
    assert dlg.no_results.isVisible()


def test_some_hits_hide_message(make_dialog):
    dlg = make_dialog(hits=[FakeHit("Derivada de x^2"), FakeHit("Integral definida")])
    dlg.search_box.setText("derivada")
    assert dlg.result_list.count() >= 1
    assert dlg._rows[0][0] == "hit"
    assert dlg.no_results.isHidden()


def test_up_down_navigation(make_dialog):
    goto = [("Ir a Inicio", "home"), ("Ir a Notas", "notes"), ("Ir a Docs", "docs")]
    dlg = make_dialog(goto=goto)  # sin consulta: solo filas "Ir a"
    assert dlg.result_list.count() == 3
    assert dlg.result_list.currentRow() == 0
    QTest.keyClick(dlg.search_box, Qt.Key_Down)
    assert dlg.result_list.currentRow() == 1
    QTest.keyClick(dlg.search_box, Qt.Key_Down)
    assert dlg.result_list.currentRow() == 2
    QTest.keyClick(dlg.search_box, Qt.Key_Down)  # tope inferior
    assert dlg.result_list.currentRow() == 2
    QTest.keyClick(dlg.search_box, Qt.Key_Up)
    assert dlg.result_list.currentRow() == 1
    QTest.keyClick(dlg.search_box, Qt.Key_Up)
    assert dlg.result_list.currentRow() == 0
    QTest.keyClick(dlg.search_box, Qt.Key_Up)  # tope superior
    assert dlg.result_list.currentRow() == 0


def test_enter_accepts_and_selection_returns_chosen_row(make_dialog):
    dlg = make_dialog()
    dlg.result_list.setCurrentRow(1)
    assert dlg.selection() == ("route", "notes")
    QTest.keyClick(dlg.search_box, Qt.Key_Return)
    assert dlg.result() == QDialog.Accepted
    assert dlg.selection() == ("route", "notes")


def test_selection_none_when_no_rows(make_dialog):
    dlg = make_dialog()
    dlg.search_box.setText("zzzz")
    assert dlg.result_list.count() == 0
    assert dlg.selection() is None


def test_chosen_returns_selected_hit(make_dialog):
    first = FakeHit("Derivada de x^2")
    second = FakeHit("Otra derivada")
    dlg = make_dialog(hits=[first, second])
    dlg.search_box.setText("derivada")
    # Sin "Ir a" que coincida: ambas filas son hits.
    dlg.result_list.setCurrentRow(1)
    assert dlg._rows[1] == ("hit", second)
    assert dlg.chosen() is second


def test_chosen_falls_back_to_first_hit_when_route_selected(make_dialog):
    first = FakeHit("Derivada de x^2")
    dlg = make_dialog(
        hits=[first, FakeHit("Otra derivada")],
        goto=[("Ir a Derivadas", "derivadas")],
    )
    dlg.search_box.setText("derivada")  # coincide con la ruta y con los hits
    assert [row[0] for row in dlg._rows] == ["route", "hit", "hit"]
    dlg.result_list.setCurrentRow(0)  # fila "Ir a Derivadas"
    assert dlg._rows[0][0] == "route"
    assert dlg.chosen() is first


def test_chosen_none_when_no_hits(make_dialog):
    dlg = make_dialog()
    assert dlg.result_list.count() == 2  # solo rutas
    assert dlg.chosen() is None


def test_spanish_hint_text(make_dialog):
    dlg = make_dialog()
    hint = dlg.findChild(QLabel, "Caption")
    assert hint is not None
    assert hint.text() == "↑↓ elegir · Enter abrir · Esc cerrar"


def test_no_results_label_is_accessible(make_dialog):
    dlg = make_dialog()
    label = dlg.findChild(QLabel, "NoResults")
    assert label is not None
    assert label.accessibleName() == "Sin resultados"
    assert "Sin resultados" in label.text()


def test_message_hides_after_typing_matching_query(make_dialog):
    dlg = make_dialog(hits=[FakeHit("Derivada de x^2")])
    dlg.search_box.setText("zzzz")
    assert not dlg.no_results.isHidden()
    dlg.search_box.setText("derivada")
    assert dlg.result_list.count() >= 1
    assert dlg.no_results.isHidden()
