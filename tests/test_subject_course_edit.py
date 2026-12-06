# SPDX-License-Identifier: MIT
"""Course editing and area navigation from the subject grid."""

from dataclasses import replace

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QPushButton


@pytest.fixture
def subject_window(qtbot, tmp_path, monkeypatch):
    monkeypatch.setenv("ACORE_DATA_DIR", str(tmp_path / "db"))
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    from academic_core.ui.main_window import AcademicMainWindow

    core = AcademicApp(Settings.load())
    core.settings.ensure_dirs()
    core.ensure_demo()
    win = AcademicMainWindow(core)
    qtbot.addWidget(win)
    term = next(sid for kind, sid in win._index.values() if kind == "term")
    subject = core.svc.create_subject("Circuitos", term, acronym="CIR", credits=6)
    core.svc.create_topic(subject.stable_id, "01", "Tema conservado")
    win._refresh_tree()
    win.navigate_to("learn/subjects")
    win.show()
    qtbot.waitExposed(win)
    return win, subject


def _course_button(win, subject):
    card = next(c for c in win.subjects_panel.cards() if c.info.stable_id == subject.stable_id)
    return next(b for b in card.findChildren(QPushButton) if b.text() == "Cambiar curso")


def test_course_action_is_keyboard_accessible_without_opening_card(qtbot):
    from academic_core.ui.subjects_view import SubjectCard, SubjectInfo

    card = SubjectCard(SubjectInfo("subject:x", "X", "", 6, 0, "C1", "obligatoria",
                                   "pendiente", None, None, None))
    qtbot.addWidget(card)
    card.show()
    button = next(b for b in card.findChildren(QPushButton) if b.text() == "Cambiar curso")
    opened, edited = [], []
    card.open_subject.connect(opened.append)
    card.change_course.connect(edited.append)
    button.setFocus()
    qtbot.keyClick(button, Qt.Key.Key_Space)
    assert edited == ["subject:x"]
    assert opened == []


@pytest.mark.parametrize("course", [2, 0])
def test_course_action_persists_and_regroups_without_opening_subject(
        qtbot, subject_window, monkeypatch, course):
    import academic_core.ui.main_window as mw

    win, subject = subject_window
    other = win.app.svc.create_subject("Otra asignatura", subject.term_id, acronym="OTRA")
    win.subjects_panel.refresh()
    if course == 0:
        win.app.svc.update_subject(replace(subject, course=1))
        win.subjects_panel.refresh()
    before = replace(win.app.academic.get_subject(subject.stable_id),
                     description="Descripción", notes="Apuntes", extra={"origen": "propio"})
    win.app.svc.update_subject(before)
    fields = []
    def prompt(parent, title, form_fields, **kwargs):
        fields.extend(form_fields)
        return {"course": str(course)}
    monkeypatch.setattr(mw, "prompt_form", prompt)
    button = _course_button(win, subject)
    assert button.accessibleName()
    qtbot.mouseClick(button, Qt.MouseButton.LeftButton)
    assert any(f[0] == "course" and f[2] == str(before.course) for f in fields)
    assert win.app.academic.get_subject(subject.stable_id) == replace(before, course=course)
    assert win.app.academic.get_subject(other.stable_id) == other
    assert win.app.queries.activities_by_subject(subject.stable_id)["topics"]
    card = next(c for c in win.subjects_panel.cards() if c.info.stable_id == subject.stable_id)
    assert card.info.course == course
    assert course in win.subjects_panel._headings
    assert win._route.id == "learn/subjects"


@pytest.mark.parametrize("result", [None, {"course": "-1"}, {"course": "not an integer"},
                                    {"course": "1.5"}, {"course": ""}])
def test_course_cancel_or_invalid_does_not_write(qtbot, subject_window, monkeypatch, result):
    import academic_core.ui.main_window as mw

    win, subject = subject_window
    errors = []
    monkeypatch.setattr(mw, "prompt_form", lambda *args, **kwargs: result)
    monkeypatch.setattr(mw, "show_ui_error", lambda *args: errors.append(args))
    writes = []
    original = win.app.svc.update_subject
    def update(value):
        writes.append(value)
        return original(value)
    monkeypatch.setattr(win.app.svc, "update_subject", update)
    qtbot.mouseClick(_course_button(win, subject), Qt.MouseButton.LeftButton)
    assert not writes
    assert win.app.academic.get_subject(subject.stable_id) == subject
    assert bool(errors) == (result is not None)
    assert win._route.id == "learn/subjects"


def test_course_service_error_is_shown_and_cards_remain_unchanged(qtbot, subject_window, monkeypatch):
    import academic_core.ui.main_window as mw

    win, subject = subject_window
    errors = []
    monkeypatch.setattr(mw, "prompt_form", lambda *args, **kwargs: {"course": "2"})
    monkeypatch.setattr(mw, "show_ui_error", lambda *args: errors.append(args))
    def fail(_subject):
        raise RuntimeError("write failed")
    monkeypatch.setattr(win.app.svc, "update_subject", fail)
    qtbot.mouseClick(_course_button(win, subject), Qt.MouseButton.LeftButton)
    assert len(errors) == 1 and isinstance(errors[0][1], RuntimeError)
    assert win.app.academic.get_subject(subject.stable_id) == subject
    assert next(c for c in win.subjects_panel.cards() if c.info.stable_id == subject.stable_id).info.course == 0


def test_course_save_preserves_changes_made_while_dialog_is_open(subject_window, monkeypatch):
    import academic_core.ui.main_window as mw
    win, subject = subject_window
    def prompt(*args, **kwargs):
        current = win.app.academic.get_subject(subject.stable_id)
        win.app.svc.update_subject(replace(current, notes="Apuntes nuevos"))
        return {"course": "2"}
    monkeypatch.setattr(mw, "prompt_form", prompt)
    win._change_subject_course(subject.stable_id)
    result = win.app.academic.get_subject(subject.stable_id)
    assert result.course == 2
    assert result.notes == "Apuntes nuevos"


def test_course_save_keeps_moved_subject_visible_when_old_course_is_filtered(subject_window, monkeypatch):
    import academic_core.ui.main_window as mw
    win, subject = subject_window
    win.app.svc.create_subject("Otra", subject.term_id, acronym="OTRA")
    win.subjects_panel.refresh()
    win.subjects_panel.course_box.setCurrentIndex(win.subjects_panel.course_box.findData(0))
    monkeypatch.setattr(mw, "prompt_form", lambda *args, **kwargs: {"course": "2"})
    win._change_subject_course(subject.stable_id)
    assert subject.stable_id in [card.info.stable_id for card in win.subjects_panel.cards()]


def test_course_prompt_accepts_nonnegative_integer_without_spinbox_cap(qtbot, subject_window, monkeypatch):
    import academic_core.ui.main_window as mw

    win, subject = subject_window
    errors, fields = [], []
    def prompt(parent, title, form_fields, **kwargs):
        fields.extend(form_fields)
        return {"course": "2000001"}
    monkeypatch.setattr(mw, "prompt_form", prompt)
    monkeypatch.setattr(mw, "show_ui_error", lambda *args: errors.append(args))
    qtbot.mouseClick(_course_button(win, subject), Qt.MouseButton.LeftButton)
    assert fields[0][3] == "text"
    assert not errors
    assert win.app.academic.get_subject(subject.stable_id).course == 2000001


def test_course_action_saves_from_real_dialog(qtbot, subject_window):
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication, QLineEdit

    win, subject = subject_window
    def fill_dialog():
        dialog = QApplication.activeModalWidget()
        field = dialog.findChild(QLineEdit)
        field.setText("3")
        dialog.btn_primary.click()
    QTimer.singleShot(0, fill_dialog)
    qtbot.mouseClick(_course_button(win, subject), Qt.MouseButton.LeftButton)
    assert win.app.academic.get_subject(subject.stable_id).course == 3
    assert win._route.id == "learn/subjects"


def test_course_dialog_cancel_writes_nothing(qtbot, subject_window, monkeypatch):
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication, QLineEdit

    win, subject = subject_window
    writes = []
    monkeypatch.setattr(win.app.svc, "update_subject", writes.append)
    def cancel_dialog():
        dialog = QApplication.activeModalWidget()
        dialog.findChild(QLineEdit).setText("3")
        dialog.btn_secondary.click()
    QTimer.singleShot(0, cancel_dialog)
    qtbot.mouseClick(_course_button(win, subject), Qt.MouseButton.LeftButton)
    assert writes == []
    assert win.app.academic.get_subject(subject.stable_id) == subject
    assert win._route.id == "learn/subjects"


def test_learn_area_returns_to_grid_while_other_areas_remember_last_section(subject_window):
    win, subject = subject_window
    win._open_subject(subject.stable_id)
    assert win._route.id == "learn/subject/summary"
    win.navigate_to("engineering/lab")
    win._open_area("learn")
    assert win._route.id == "learn/subjects"
    win._open_area("engineering")
    assert win._route.id == "engineering/lab"
