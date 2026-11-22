# SPDX-License-Identifier: MIT
"""U-10 diagnostics: resizable splitters in the four main panel bodies.

The small-window checks below are OFFSCREEN DIAGNOSTICS only. They run with
``QT_QPA_PLATFORM=offscreen`` and merely assert that both splitter sides keep
positive geometry at 900x600. They do NOT verify layout at real DPI or on a
physical display.
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QSizePolicy, QSplitter, QTextEdit, QWidget


def _core(tmp_path, monkeypatch):
    monkeypatch.setenv("ACORE_DATA_DIR", str(tmp_path / "db"))
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    core = AcademicApp(Settings.load())
    core.settings.ensure_dirs()
    return core


def _horizontal_splitter(widget):
    """The single horizontal, two-sided QSplitter inside ``widget`` (or None)."""
    hits = [sp for sp in widget.findChildren(QSplitter)
            if sp.orientation() == Qt.Orientation.Horizontal and sp.count() == 2]
    return hits[0] if len(hits) == 1 else None


def _is_descendant(widget, ancestor):
    parent = widget.parentWidget()
    while parent is not None:
        if parent is ancestor:
            return True
        parent = parent.parentWidget()
    return False


def _assert_splitter_contract(host, sidebar, old_fixed_width, key_widgets):
    sp = _horizontal_splitter(host)
    assert sp is not None, "expected one horizontal QSplitter with exactly two sides"
    assert sp.widget(0) is sidebar, "first splitter side must be the left sidebar"
    assert sp.widget(1) is not None, "second splitter side must hold the right layout(s)"
    # sidebar is no longer fixed: it can grow past the old width and shrink
    # down to a reduced minimum.
    assert sidebar.sizePolicy().horizontalPolicy() != QSizePolicy.Policy.Fixed
    assert 0 < sidebar.minimumWidth() < old_fixed_width
    assert sidebar.maximumWidth() >= 1000
    for w in key_widgets:
        assert w is not None
    return sp


def _offscreen_small_window_diagnostic(panel, sp, qtbot, qapp):
    """OFFSCREEN DIAGNOSTIC (NOT real-DPI verification): both sides stay positive."""
    qtbot.addWidget(panel)
    panel.resize(900, 600)
    panel.show()
    qapp.processEvents()
    qapp.processEvents()
    for i in (0, 1):
        side = sp.widget(i)
        assert side.width() > 0 and side.height() > 0, (
            f"splitter side {i} collapsed in 900x600 offscreen window: "
            f"{side.width()}x{side.height()}"
        )


# --------------------------------------------------------------------------- aerospace
def test_aerospace_has_resizable_splitter_and_keeps_widgets(qtbot, tmp_path, monkeypatch):
    from academic_core.ui.aerospace import OrbitPanel
    panel = OrbitPanel(_core(tmp_path, monkeypatch))
    qtbot.addWidget(panel)
    sp = _horizontal_splitter(panel)
    assert sp is not None
    sidebar = sp.widget(0)  # left_w
    _assert_splitter_contract(
        panel, sidebar, 320,
        [panel.altitude_km, panel.btn_compute, panel.orbit_view, panel.result_label,
         panel.history_list, panel.btn_replay],
    )
    assert _is_descendant(panel.altitude_km, sidebar)
    assert _is_descendant(panel.history_list, sidebar)
    assert _is_descendant(panel.orbit_view, sp.widget(1))
    assert _is_descendant(panel.result_label, sp.widget(1))


def test_aerospace_offscreen_small_window_diagnostic(qapp, qtbot, tmp_path, monkeypatch):
    """OFFSCREEN DIAGNOSTIC only: both sides visible in a 900x600 window."""
    from academic_core.ui.aerospace import OrbitPanel
    panel = OrbitPanel(_core(tmp_path, monkeypatch))
    sp = _horizontal_splitter(panel)
    assert sp is not None
    _offscreen_small_window_diagnostic(panel, sp, qtbot, qapp)


# --------------------------------------------------------------------------- circuits
def test_circuits_has_resizable_splitter_and_keeps_widgets(qtbot, tmp_path, monkeypatch):
    from academic_core.ui.circuits import EngineeringPanel
    panel = EngineeringPanel(_core(tmp_path, monkeypatch))
    qtbot.addWidget(panel)
    host = panel
    sp = _horizontal_splitter(host)
    assert sp is not None
    sidebar = sp.widget(0)  # explorer_w
    _assert_splitter_contract(
        host, sidebar, 260,
        [panel.projects, panel.circuits, panel.view_stack, panel.calc_table,
         panel.btn_snapshot, panel.detail],
    )
    assert _is_descendant(panel.projects, sidebar)
    assert _is_descendant(panel.circuits, sidebar)
    # right side holds both the view and the results panels
    assert _is_descendant(panel.view_stack, sp.widget(1))
    assert _is_descendant(panel.calc_table, sp.widget(1))


def test_circuits_offscreen_small_window_diagnostic(qapp, qtbot, tmp_path, monkeypatch):
    """OFFSCREEN DIAGNOSTIC only: both sides visible in a 900x600 window."""
    from academic_core.ui.circuits import EngineeringPanel
    panel = EngineeringPanel(_core(tmp_path, monkeypatch))
    host = panel
    sp = _horizontal_splitter(host)
    assert sp is not None
    _offscreen_small_window_diagnostic(panel, sp, qtbot, qapp)


# --------------------------------------------------------------------------- practice (three workspaces)
def _page(cls_name, qtbot, tmp_path, monkeypatch):
    from academic_core.ui import practice
    panel = getattr(practice, cls_name)(_core(tmp_path, monkeypatch))
    qtbot.addWidget(panel)
    return panel


def _sessions_panel(qtbot, tmp_path, monkeypatch):
    return _page("SessionsPanel", qtbot, tmp_path, monkeypatch)


def _plan_panel(qtbot, tmp_path, monkeypatch):
    return _page("PlanPanel", qtbot, tmp_path, monkeypatch)


def _mastery_panel(qtbot, tmp_path, monkeypatch):
    return _page("MasteryPanel", qtbot, tmp_path, monkeypatch)


def test_practice_sessions_has_resizable_splitter_and_keeps_widgets(qtbot, tmp_path, monkeypatch):
    panel = _sessions_panel(qtbot, tmp_path, monkeypatch)
    host = panel
    sp = _horizontal_splitter(host)
    assert sp is not None
    sidebar = sp.widget(0)  # the "Preguntas" Panel
    _assert_splitter_contract(
        host, sidebar, 340,
        [panel.bank_box, panel.question_list, panel.question_panel,
         panel.result_panel, panel.answer_form, panel.tutor_panel],
    )
    assert sidebar.minimumWidth() == 230
    assert sidebar is panel.question_list.parentWidget()
    assert _is_descendant(panel.question_panel, sp.widget(1))
    assert _is_descendant(panel.result_panel, sp.widget(1))
    assert _is_descendant(panel.tutor_panel, sp.widget(1))


def test_practice_sessions_offscreen_small_window_diagnostic(qapp, qtbot, tmp_path, monkeypatch):
    """OFFSCREEN DIAGNOSTIC only: both sides visible in a 900x600 window."""
    panel = _sessions_panel(qtbot, tmp_path, monkeypatch)
    sp = _horizontal_splitter(panel)
    assert sp is not None
    _offscreen_small_window_diagnostic(panel, sp, qtbot, qapp)


def test_practice_plan_has_resizable_splitter_and_keeps_widgets(qtbot, tmp_path, monkeypatch):
    panel = _plan_panel(qtbot, tmp_path, monkeypatch)
    host = panel
    sp = _horizontal_splitter(host)
    assert sp is not None
    sidebar = sp.widget(0)  # the "Plan" Panel
    _assert_splitter_contract(
        host, sidebar, 340,
        [panel.plan_subject, panel.plan_count, panel.btn_plan,
         panel.plan_list, panel.plan_note],
    )
    assert sidebar.minimumWidth() == 230
    # visual-shell §8.2: «Crear plan» left the sidebar for the page header, as its primary
    assert panel.page_header.primary is panel.btn_plan
    assert _is_descendant(panel.btn_plan, panel.page_header)
    assert _is_descendant(panel.plan_list, sp.widget(1))
    assert _is_descendant(panel.plan_note, sp.widget(1))


def test_practice_plan_offscreen_small_window_diagnostic(qapp, qtbot, tmp_path, monkeypatch):
    """OFFSCREEN DIAGNOSTIC only: both sides visible in a 900x600 window."""
    panel = _plan_panel(qtbot, tmp_path, monkeypatch)
    sp = _horizontal_splitter(panel)
    assert sp is not None
    _offscreen_small_window_diagnostic(panel, sp, qtbot, qapp)


def test_practice_mastery_has_resizable_splitter_and_keeps_widgets(qtbot, tmp_path, monkeypatch):
    panel = _mastery_panel(qtbot, tmp_path, monkeypatch)
    host = panel
    sp = _horizontal_splitter(host)
    assert sp is not None
    sidebar = sp.widget(0)  # the "Dominio" Panel
    _assert_splitter_contract(
        host, sidebar, 340,
        [panel.mastery_subject, panel.subject_metric, panel.btn_rebuild,
         panel.concept_table, panel.concept_stack],
    )
    assert sidebar.minimumWidth() == 230
    # visual-shell §8.1: «Recalcular desde la evidencia» is the header's secondary
    assert panel.btn_rebuild in panel.page_header.secondaries
    assert _is_descendant(panel.btn_rebuild, panel.page_header)
    assert _is_descendant(panel.concept_table, sp.widget(1))


def test_practice_mastery_offscreen_small_window_diagnostic(qapp, qtbot, tmp_path, monkeypatch):
    """OFFSCREEN DIAGNOSTIC only: both sides visible in a 900x600 window."""
    panel = _mastery_panel(qtbot, tmp_path, monkeypatch)
    sp = _horizontal_splitter(panel)
    assert sp is not None
    _offscreen_small_window_diagnostic(panel, sp, qtbot, qapp)


# --------------------------------------------------------------------------- lab_view (shared LabKit)
def _lab_kit(qtbot):
    from academic_core.ui.lab_view import LabKit
    host = QWidget()
    output = QTextEdit()
    kit = LabKit(host, output)
    qtbot.addWidget(host)
    return host, kit


def test_lab_view_has_resizable_splitter_and_keeps_widgets(qtbot):
    host, kit = _lab_kit(qtbot)
    sp = _horizontal_splitter(host)
    assert sp is not None
    sidebar = sp.widget(0)  # left_w
    _assert_splitter_contract(
        host, sidebar, 340,
        [kit.experiment, kit.setup, kit.viz, kit.instruments, kit.results,
         kit.verification, kit.log_toggle],
    )
    assert _is_descendant(kit.experiment, sidebar)
    assert _is_descendant(kit.setup, sidebar)
    assert _is_descendant(kit.viz, sp.widget(1))
    assert _is_descendant(kit.instruments, sp.widget(1))
    assert _is_descendant(kit.results, sp.widget(1))


def test_lab_view_offscreen_small_window_diagnostic(qapp, qtbot):
    """OFFSCREEN DIAGNOSTIC only: both sides visible in a 900x600 window."""
    host, _kit = _lab_kit(qtbot)
    sp = _horizontal_splitter(host)
    assert sp is not None
    _offscreen_small_window_diagnostic(host, sp, qtbot, qapp)
