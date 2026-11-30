# SPDX-License-Identifier: MIT
from types import SimpleNamespace
from PySide6.QtCore import Qt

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


def test_collect_subjects_reads_the_hierarchy_and_the_deadline():
    infos = collect_subjects(FakeQueries(), today=None)
    assert len(infos) == 1
    i = infos[0]
    assert (i.stable_id, i.acronym, i.course, i.term_label) == (
        "subject:circuitos", "CIR", 1, "Cuatrimestre 1")
    assert i.progress == 0.5
    assert i.next_deadline == "Examen — 2026-12-10"


def test_collect_subjects_uses_year_position_when_course_is_zero():
    q = FakeQueries()
    q.tree()[0]["degrees"][0]["years"][0]["terms"][0]["subjects"][0].course = 0
    assert collect_subjects(q)[0].course == 1


def test_collect_subjects_falls_back_to_year_position():
    # The brief's version mutates a throwaway tree; keep the tree stable so the
    # course fallback branch is actually exercised.
    q = FakeQueries()
    tree = q.tree()
    tree[0]["degrees"][0]["years"][0]["terms"][0]["subjects"][0].course = 0
    q.tree = lambda: tree
    assert collect_subjects(q)[0].course == 1


def test_collect_subjects_without_activities_has_no_progress():
    q = FakeQueries()
    q.activities_by_subject = lambda sid: {}
    info = collect_subjects(q)[0]
    assert info.progress is None
    assert info.next_deadline == "Examen — 2026-12-10"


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
