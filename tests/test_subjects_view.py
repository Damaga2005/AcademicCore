# SPDX-License-Identifier: MIT
from types import SimpleNamespace

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel

from academic_core.ui import theme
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
    from PySide6.QtTest import QTest
    view = SubjectsView(Queries())
    qtbot.addWidget(view)
    view.show()
    with qtbot.waitSignal(view.open_subject, timeout=1000) as sig:
        QTest.mouseClick(view.cards()[0], Qt.MouseButton.LeftButton)
    assert sig.args == ["subject:a"]


class GroupedQueries(Queries):
    def __init__(self):
        self.calls = 0
        self.data = super().tree()
        terms = self.data[0]["degrees"][0]["years"][0]["terms"]
        for sid, course, name in [("c", 1, "Gamma"), ("d", 1, "Delta"),
                                  ("e", 0, "Unknown")]:
            terms[0]["subjects"].append(SimpleNamespace(
                stable_id=f"subject:{sid}", name=name, acronym=sid.upper(),
                credits=6.0, course=course, kind="obligatoria",
                state="cursando", final_grade=None))

    def tree(self):
        self.calls += 1
        return self.data


def headings(view):
    return [view.grid.itemAt(i).widget().text() for i in range(view.grid.count())
            if isinstance(view.grid.itemAt(i).widget(), QLabel)
            and view.grid.itemAt(i).widget().objectName() == "SubjectCourseHeading"]


def test_grouped_headings_and_unknown_course_filter(qtbot):
    view = SubjectsView(GroupedQueries())
    qtbot.addWidget(view)
    assert headings(view) == ["1.º curso", "2.º curso", "Sin curso especificado"]
    assert [card.info.stable_id for card in view.cards()] == [
        "subject:a", "subject:c", "subject:d", "subject:b", "subject:e"]
    unknown = next(c for c in view.cards() if c.info.stable_id == "subject:e")
    assert "Sin curso especificado" in unknown.meta.text()
    view.course_box.setCurrentIndex(view.course_box.findData(0))
    assert headings(view) == ["Sin curso especificado"]
    assert [card.info.stable_id for card in view.cards()] == ["subject:e"]
    view.refresh()
    assert view.course_box.currentData() == 0
    assert [card.info.stable_id for card in view.cards()] == ["subject:e"]


def test_filters_update_groups_without_reloading_data(qtbot):
    queries = GroupedQueries()
    view = SubjectsView(queries)
    qtbot.addWidget(view)
    view.search.setText("beta")
    assert headings(view) == ["2.º curso"]
    assert [c.info.stable_id for c in view.cards()] == ["subject:b"]
    view.type_chips["obligatoria"].click()
    assert headings(view) == []
    assert view.cards() == []
    view.search.clear()
    assert headings(view) == ["1.º curso", "Sin curso especificado"]
    assert queries.calls == 1
    view.refresh()
    assert queries.calls == 2


def test_sort_by_name_within_courses(qtbot):
    view = SubjectsView(GroupedQueries())
    qtbot.addWidget(view)
    view.sort_box.setCurrentIndex(view.sort_box.findData("name"))
    assert [c.info.name for c in view.cards()] == ["Alpha", "Delta", "Gamma", "Beta", "Unknown"]


def test_state_filter_supports_failed_and_not_chosen(qtbot):
    queries = GroupedQueries()
    subjects = queries.data[0]["degrees"][0]["years"][0]["terms"][0]["subjects"]
    subjects[0].state = "no_superada"
    subjects[1].state = "no_elegida"
    view = SubjectsView(queries)
    qtbot.addWidget(view)
    view.state_chips["no_superada"].click()
    assert [c.info.name for c in view.cards()] == ["Alpha"]
    view.state_chips["no_elegida"].click()
    assert [c.info.name for c in view.cards()] == ["Gamma"]


def test_resize_reflows_cards_without_reloading_or_recreating_them(qtbot):
    queries = GroupedQueries()
    view = SubjectsView(queries)
    qtbot.addWidget(view)
    view.resize(1200, 700)
    view.show()
    qtbot.waitUntil(lambda: view.viewport().width() > 1000)
    cards = view.cards()
    def position(card):
        return view.grid.getItemPosition(view.grid.indexOf(card))[:2]
    qtbot.waitUntil(lambda: position(cards[0])[1] != position(cards[1])[1])
    view.resize(500, 700)
    qtbot.waitUntil(lambda: view.viewport().width() < 600)
    qtbot.waitUntil(lambda: position(cards[0])[1] == position(cards[1])[1])
    assert position(cards[0])[0] < position(cards[1])[0]
    qtbot.waitUntil(lambda: view.horizontalScrollBar().maximum() == 0)
    assert cards[0].width() <= view.viewport().width()
    assert view.cards() == cards
    view.resize(1200, 700)
    qtbot.waitUntil(lambda: position(cards[0])[1] != position(cards[1])[1])
    with qtbot.waitSignal(view.open_subject, timeout=1000) as signal:
        qtbot.keyClick(cards[1], Qt.Key.Key_Return)
    assert signal.args == ["subject:c"]
    assert queries.calls == 1


def test_narrow_grouped_view_fits_with_academic_core_theme(qtbot):
    view = SubjectsView(GroupedQueries())
    qtbot.addWidget(view)
    view.setStyleSheet(theme.stylesheet(theme.tokens_de("dark")))
    view.resize(500, 700)
    view.show()
    qtbot.waitUntil(lambda: view.isVisible())
    qtbot.waitUntil(lambda: view.cards()[0].width() > 0)
    qtbot.wait(100)  # allow the layout and scrollbar ranges to settle
    assert view.cards()[0].minimumSizeHint().width() + 24 <= view.viewport().width()
    qtbot.waitUntil(lambda: view.horizontalScrollBar().maximum() == 0)
    view.resize(1200, 700)
    qtbot.waitUntil(lambda: view.viewport().width() > 1000)
    qtbot.wait(50)  # allow the scroll area to settle after the grid reflow
    qtbot.waitUntil(lambda: view.horizontalScrollBar().maximum() == 0)
    assert view.grid.getItemPosition(view.grid.indexOf(view.cards()[1]))[1] > 0


def test_long_subject_title_fits_narrow_themed_view(qtbot):
    queries = GroupedQueries()
    queries.data[0]["degrees"][0]["years"][0]["terms"][0]["subjects"][0].name = (
        "Fundamentos de sistemas electrónicos y circuitos integrados"
    )
    view = SubjectsView(queries)
    qtbot.addWidget(view)
    view.setStyleSheet(theme.stylesheet(theme.tokens_de("dark")))
    view.resize(500, 700)
    view.show()
    qtbot.waitUntil(lambda: view.isVisible())
    qtbot.waitUntil(lambda: view.cards()[0].width() > 0)
    qtbot.wait(100)  # the initial scrollbar range may be zero before layout
    assert view.cards()[0].minimumSizeHint().width() + 24 <= view.viewport().width()
    qtbot.waitUntil(lambda: view.horizontalScrollBar().maximum() == 0)
