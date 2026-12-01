# SPDX-License-Identifier: MIT
from types import SimpleNamespace

from academic_core.ui.subjects_view import SubjectsView


class Queries:
    def tree(self):
        return [{
            "university": SimpleNamespace(name="U"),
            "degrees": [{
                "degree": SimpleNamespace(name="Grado"),
                "years": [
                    {"year": SimpleNamespace(label="1"),
                     "terms": [{"term": SimpleNamespace(label="C1"), "subjects": [
                         SimpleNamespace(stable_id="subject:a", name="Alpha", acronym="AL",
                                         credits=6.0, course=1, kind="obligatoria",
                                         state="cursando", final_grade=None)]}]},
                    {"year": SimpleNamespace(label="2"),
                     "terms": [{"term": SimpleNamespace(label="C2"), "subjects": [
                         SimpleNamespace(stable_id="subject:b", name="Beta", acronym="BE",
                                         credits=4.0, course=2, kind="optativa",
                                         state="pendiente", final_grade=None)]}]},
                ],
            }],
        }]

    def activities_by_subject(self, sid):
        return {"assignments": [], "tasks": [], "exams": [], "projects": [], "labs": []}

    def upcoming_deadlines(self, today, limit=20):
        return []


def test_view_renders_one_card_per_subject(qtbot):
    view = SubjectsView(Queries())
    qtbot.addWidget(view)
    assert len(view.cards()) == 2


def test_filter_by_course_and_type(qtbot):
    view = SubjectsView(Queries())
    qtbot.addWidget(view)
    view.course_box.setCurrentIndex(2)  # "2º curso"
    assert [c.info.stable_id for c in view.cards()] == ["subject:b"]
    view.course_box.setCurrentIndex(0)
    view.type_chips["optativa"].click()
    assert [c.info.stable_id for c in view.cards()] == ["subject:b"]


def test_search_and_empty_state(qtbot):
    view = SubjectsView(Queries())
    qtbot.addWidget(view)
    view.show()  # Qt reports children of a hidden parent as not visible
    view.search.setText("zzz")
    assert view.cards() == []
    assert view.empty.isVisible()


def test_click_emits_subject_id(qtbot):
    view = SubjectsView(Queries())
    qtbot.addWidget(view)
    with qtbot.waitSignal(view.open_subject, timeout=1000) as sig:
        view.cards()[0].mousePressEvent(None)
    assert sig.args == ["subject:a"]
