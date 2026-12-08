# SPDX-License-Identifier: MIT
from types import SimpleNamespace
import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel, QProgressBar

from academic_core.ui import theme
from academic_core.domain.entities import SUBJECT_TYPES
from academic_core.ui.subjects_view import SubjectInfo, SubjectCard, collect_subjects


class FakeQueries:
    def tree(self):
        return [{
            "university": SimpleNamespace(name="U"),
            "degrees": [{
                "degree": SimpleNamespace(name="Grado"),
                "years": [{
                    "year": SimpleNamespace(label="2025-26"),
                    "terms": [{
                        "term": SimpleNamespace(label="Cuatrimestre 1"),
                        "subjects": [SimpleNamespace(
                            stable_id="subject:circuitos", name="Circuitos", acronym="CIR",
                            credits=6.0, course=1, kind="obligatoria", state="cursando",
                            final_grade=None, term_id="term:c1")],
                    }],
                }],
            }],
        }]

    def activities_by_subject(self, sid):
        return {"assignments": [SimpleNamespace(status="graded")],
                "tasks": [SimpleNamespace(state="pendiente")],
                "exams": [], "projects": [], "labs": []}

    def upcoming_deadlines(self, today, limit=20):
        return [SimpleNamespace(subject_id="subject:circuitos", title="Examen",
                                due="2026-12-10T09:00:00")]


def test_collect_subjects_reads_the_hierarchy_without_guessing_progress_or_deadline():
    infos = collect_subjects(FakeQueries(), today=None)
    assert len(infos) == 1
    i = infos[0]
    assert (i.stable_id, i.acronym, i.course, i.term_label) == (
        "subject:circuitos", "CIR", 1, "Cuatrimestre 1")
    assert i.progress is None
    assert i.next_deadline is None


def test_collect_subjects_preserves_unspecified_course():
    q = FakeQueries()
    tree = q.tree()
    tree[0]["degrees"][0]["years"][0]["terms"][0]["subjects"][0].course = 0
    q.tree = lambda: tree
    assert collect_subjects(q)[0].course == 0


def test_collect_subjects_without_activities_has_no_progress():
    q = FakeQueries()
    q.activities_by_subject = lambda sid: {}
    info = collect_subjects(q)[0]
    assert info.progress is None
    assert info.next_deadline is None


def test_collected_card_omits_unverified_activity_completion(qtbot):
    q = FakeQueries()
    q.activities_by_subject = lambda sid: {
        "tasks": [SimpleNamespace(state="cancelada")],
        "assignments": [SimpleNamespace(status="archived")],
    }
    info = collect_subjects(q)[0]
    card = SubjectCard(info)
    qtbot.addWidget(card)
    assert info.progress is None
    assert card.findChildren(QProgressBar) == []


def test_only_primary_mouse_button_opens_card(qtbot):
    from PySide6.QtTest import QTest
    info = SubjectInfo("subject:x", "X", "", 6, 1, "C1", "obligatoria",
                       "cursando", None, None, None)
    card = SubjectCard(info)
    qtbot.addWidget(card)
    card.show()
    opened = []
    card.open_subject.connect(opened.append)
    QTest.mouseClick(card, Qt.MouseButton.RightButton)
    assert opened == []
    QTest.mouseClick(card, Qt.MouseButton.LeftButton)
    assert opened == ["subject:x"]


@pytest.mark.parametrize("kind,label", [
    ("obligatoria", "Obligatoria"), ("optativa", "Optativa"),
    ("tfg", "TFG"), ("tfm", "TFM"), ("otra", "Otra"),
])
def test_card_labels_every_supported_type(qtbot, kind, label):
    assert kind in SUBJECT_TYPES
    info = SubjectInfo("subject:x", "X", "X", 6, 1, "C1", kind,
                       "cursando", None, None, None)
    card = SubjectCard(info)
    qtbot.addWidget(card)
    badges = [b.text() for b in card.findChildren(QLabel)
              if b.property("role") == "subject-badge"]
    assert label in badges


def test_collected_card_identifies_degree_and_university(qtbot):
    info = collect_subjects(FakeQueries())[0]
    card = SubjectCard(info)
    qtbot.addWidget(card)
    labels = [label.text() for label in card.findChildren(QLabel)]
    assert "U · Grado · 2025-26" in labels


def test_cards_distinguish_identical_names_in_different_degrees(qtbot):
    q = FakeQueries()
    first = q.tree()[0]
    second = q.tree()[0]
    second["university"].name = "Otra universidad"
    second["degrees"][0]["degree"].name = "Otro grado"
    second["degrees"][0]["years"][0]["terms"][0]["subjects"][0].stable_id = "subject:other"
    q.tree = lambda: [first, second]
    cards = [SubjectCard(info) for info in collect_subjects(q)]
    for card in cards:
        qtbot.addWidget(card)
    labels = [[label.text() for label in card.findChildren(QLabel)] for card in cards]
    assert "U · Grado · 2025-26" in labels[0]
    assert "Otra universidad · Otro grado · 2025-26" in labels[1]


def test_collected_card_omits_capped_deadline(qtbot):
    info = collect_subjects(FakeQueries())[0]
    card = SubjectCard(info)
    qtbot.addWidget(card)
    assert info.next_deadline is None
    assert not any("Examen" in label.text() for label in card.findChildren(QLabel))


def test_card_shows_the_greelec_fields_and_emits_on_enter(qtbot):
    info = SubjectInfo("subject:circuitos", "Circuitos", "CIR", 6.0, 1,
                       "Cuatrimestre 1", "obligatoria", "cursando", "7,5", 0.5,
                       "Examen — 2026-12-10")
    card = SubjectCard(info)
    qtbot.addWidget(card)
    assert "CIR" in card.accessibleName() and "Circuitos" in card.accessibleName()
    assert "6 créditos" in card.meta.text()
    assert "1º curso" in card.meta.text()
    assert "7,5" in card.grade_label.text()
    with qtbot.waitSignal(card.open_subject, timeout=1000) as sig:
        qtbot.keyClick(card, Qt.Key.Key_Return)
    assert sig.args == ["subject:circuitos"]


def test_subject_badges_have_no_inline_colours_and_carry_theme_properties(qtbot):
    info = SubjectInfo("subject:circuitos", "Circuitos", "CIR", 6.0, 1,
                       "Cuatrimestre 1", "obligatoria", "cursando", None, None, None)
    card = SubjectCard(info)
    qtbot.addWidget(card)
    badges = {b.text(): b for b in card.findChildren(QLabel)
              if b.property("role") == "subject-badge"}
    assert badges["Cursando"].property("state") == "RUNNING"
    assert badges["Obligatoria"].property("state") == "IDLE"
    assert all(not b.styleSheet() for b in badges.values())


def test_badge_qss_follows_the_selected_theme(qtbot):
    selector = 'QLabel[role="subject-badge"][state="RUNNING"]'
    for variant in (theme.tokens_de("dark"), theme.tokens_de("dark", "high")):
        bg, fg = theme.status_colors("RUNNING", variant)
        rule = f"{selector} {{ background: {bg}; color: {fg}; }}"
        assert rule in theme.stylesheet(variant)
