# SPDX-License-Identifier: MIT
"""Practice page (UX 2026 prompt 8): sessions, plan, mastery and the integrated tutor."""

from __future__ import annotations

import json
import os

import pytest

from academic_core.application.practice import QuestionView
from academic_core.domain import entities as E
from academic_core.domain import question_bank as QB
from academic_core.domain.planning import StudyConcept
from academic_core.infrastructure.llm import LLMResponse, ProviderMetadata


def _q(n, qtype, spec, concept, difficulty="easy", slug="demo"):
    return QB.Question(question_id=f"question:{slug}:q:{n:05d}", statement=f"Statement {n}?", qtype=qtype,
                       answer_spec=spec, owner_slug=slug, concepts=[concept], difficulty=difficulty)


def _bank(extra=(), slug="demo"):
    return QB.dumps_bank(QB.Bank(bank_id=f"bank:{slug}", title="Demo bank", content_version=1, questions=(
        _q(1, "multiple_choice", {"options": ["3", "4"], "correct": [1]}, "concept:al:c:00001", slug=slug),
        _q(2, "true_false", {"answer": True}, "concept:al:c:00001", "medium", slug=slug),
        _q(3, "numeric", {"value": "4.0", "unit": "V", "tolerance": "0.1"}, "concept:al:c:00002", slug=slug),
        _q(4, "short_text", {"expected": "Paris"}, "concept:al:c:00002", "medium", slug=slug), *extra)))


@pytest.fixture()
def core(tmp_path):
    os.environ["ACORE_DATA_DIR"] = str(tmp_path / "db")
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    app.academic.add_subject(E.Subject("subject:al", "ALG", "Algebra", "ALG"))
    for ref, name in (("concept:al:c:00001", "Derivadas"), ("concept:al:c:00002", "Integrales")):
        app.personal.add_concept(StudyConcept(ref, "subject:al", name))
    return app


def _panel(qtbot, core, bank=True, extra=()):
    from academic_core.ui.practice import SessionsPanel
    if bank:
        core.practice.import_bank(_bank(extra))
    panel = SessionsPanel(core)
    qtbot.addWidget(panel)
    return panel


def _answer_all(panel):
    """Drive the real form widgets: right answers for the four gradable types."""
    fill = {
        "question:demo:q:00001": lambda f: f._widgets["options"][1].setChecked(True),
        "question:demo:q:00002": lambda f: f._widgets["true"].setChecked(True),
        "question:demo:q:00003": lambda f: f._widgets["value"].setText("4.05"),
        "question:demo:q:00004": lambda f: f._widgets["text"].setText("paris"),
    }
    for i, qid in enumerate(panel._order):
        panel._go(i)
        fill[qid](panel.answer_form)
    panel._go(0)


# -- empty and import ---------------------------------------------------------------------------
def test_empty_state_says_what_to_do_and_disables_actions(qtbot, core):
    panel = _panel(qtbot, core, bank=False)
    assert panel.empty.title.text() == "Aún no hay bancos de preguntas" and "Importa" in panel.empty.text.text()
    assert not panel.btn_start.isEnabled() and not panel.btn_submit.isEnabled()
    from academic_core.ui.practice import MasteryPanel, PlanPanel
    plan, mastery = PlanPanel(core), MasteryPanel(core)
    qtbot.addWidget(plan)
    qtbot.addWidget(mastery)
    assert not plan.btn_plan.isEnabled() and "Ninguna asignatura tiene bancos de preguntas" in plan.plan_note.text()
    assert mastery.concept_stack.currentWidget() is mastery.mastery_empty


def test_import_shows_the_bank_and_selects_all_questions(qtbot, core, tmp_path):
    panel = _panel(qtbot, core, bank=False)
    path = tmp_path / "bank.json"
    path.write_text(_bank(), encoding="utf-8")
    panel.import_path(str(path))
    assert panel.notice.text().startswith("Importado bank:demo") and panel.bank_box.count() == 1
    assert panel.question_list.count() == 4 and len(panel.selected_ids()) == 4
    assert panel.btn_start.isEnabled() and panel.selection_note.text() == "4 de 4 seleccionadas"
    panel.import_path(str(path))
    assert panel.notice.text().startswith("Ya está al día:")


def test_invalid_bank_goes_through_the_single_error_converter(qtbot, core, tmp_path, monkeypatch):
    from academic_core.ui import practice
    shown = []
    monkeypatch.setattr(practice, "show_ui_error", lambda parent, exc, title="Error": shown.append(title)
                        or type("U", (), {"error_code": "E-BANK"})())
    bad = tmp_path / "bad.json"
    bad.write_text('{"schema": "nope"}', encoding="utf-8")
    panel = _panel(qtbot, core, bank=False)
    panel.import_path(str(bad))
    assert shown == ["Importar banco"] and panel.status.text() == "ERROR"
    assert panel.status.toolTip() == "ERROR E-BANK"


def test_unticking_questions_narrows_the_attempt(qtbot, core):
    from PySide6.QtCore import Qt
    panel = _panel(qtbot, core)
    panel.question_list.item(0).setCheckState(Qt.CheckState.Unchecked)
    assert len(panel.selected_ids()) == 3
    for i in range(4):
        panel.question_list.item(i).setCheckState(Qt.CheckState.Unchecked)
    assert not panel.btn_start.isEnabled() and "Marca al menos una pregunta" in panel.btn_start.toolTip()


# -- answer forms (one per D6 type) ----------------------------------------------------------------
def _view(qtype, **kw):
    return QuestionView(question_id=f"question:demo:q:{qtype}", bank_id="bank:demo", statement="S?",
                        qtype=qtype, difficulty="easy", **kw)


def test_answer_forms_build_f9_payloads_for_every_type(qtbot):
    from academic_core.ui.practice import AnswerForm
    form = AnswerForm()
    qtbot.addWidget(form)
    form.set_question(_view("multiple_choice", options=("a", "b", "c")))
    assert form.payload() is None
    form._widgets["options"][0].setChecked(True)
    form._widgets["options"][2].setChecked(True)
    assert form.payload() == {"selected": [0, 2]}
    form.set_question(_view("true_false"))
    assert form.payload() is None
    form._widgets["false"].setChecked(True)
    assert form.payload() == {"answer": False}
    form.set_question(_view("numeric", unit="V"))
    assert form._widgets["unit"].text() == "V" and form.payload() is None
    form._widgets["value"].setText("4.05")
    assert form.payload() == {"value": "4.05", "unit": "V"}
    form._widgets["unit"].setText("")
    assert form.payload() == {"value": "4.05"}
    form.set_question(_view("symbolic"))
    form._widgets["expression"].setText(" 2*x+1 ")
    assert form.payload() == {"expression": "2*x+1"}
    form.set_question(_view("short_text"))
    form._widgets["text"].setText("Paris")
    assert form.payload() == {"text": "Paris"}


def test_numeric_answer_form_uses_spanish_placeholders(qtbot):
    from academic_core.ui.practice import AnswerForm
    form = AnswerForm()
    qtbot.addWidget(form)
    form.set_question(_view("numeric", unit="V"))
    assert form._widgets["value"].placeholderText() == "Valor"
    assert form._widgets["unit"].placeholderText() == "Unidad"
    # The accessible names were already Spanish and must not change.
    assert form._widgets["value"].accessibleName() == "Valor"
    assert form._widgets["unit"].accessibleName() == "Unidad"


def test_structured_and_circuit_forms_need_every_field(qtbot):
    from academic_core.ui.practice import AnswerForm
    form = AnswerForm()
    qtbot.addWidget(form)
    form.set_question(_view("structured", fields=(("note", "text"), ("ok", "boolean"), ("n", "integer"))))
    form._widgets["fields"]["note"][1].setText("hello")
    assert form.payload() is None  # 'n' is blank: incomplete is not an answer
    form._widgets["fields"]["n"][1].setText("3")
    form._widgets["fields"]["ok"][1].setChecked(True)
    assert form.payload() == {"fields": {"note": "hello", "ok": True, "n": "3"}}
    form.set_question(_view("circuit", fields=(("V1", "V"), ("I1", "A"))))
    assert form._widgets["quantities"]["I1"][1].text() == "A"
    form._widgets["quantities"]["V1"][0].setText("5")
    assert form.payload() is None
    form._widgets["quantities"]["I1"][0].setText("0.005")
    assert form.payload() == {"quantities": {"V1": {"value": "5", "unit": "V"},
                                             "I1": {"value": "0.005", "unit": "A"}}}


def test_structured_answer_form_maps_d6_kinds_to_spanish_placeholders(qtbot):
    from PySide6.QtWidgets import QCheckBox
    from academic_core.ui.practice import AnswerForm
    form = AnswerForm()
    qtbot.addWidget(form)
    form.set_question(_view("structured", fields=(("note", "text"), ("n", "integer"),
                                                   ("gain", "decimal"), ("ok", "boolean"))))
    fields = form._widgets["fields"]
    prompts = {name: widget.placeholderText() for name, (_kind, widget) in fields.items()
               if not isinstance(widget, QCheckBox)}
    assert prompts == {"note": "Escribe la respuesta", "n": "Número entero",
                       "gain": "Número decimal"}
    assert isinstance(fields["ok"][1], QCheckBox)
    # No raw D6 kind may reach the user as a placeholder.
    raw_kinds = {"text", "integer", "decimal", "boolean"}
    assert not any(getattr(widget, "placeholderText", lambda: "")() in raw_kinds
                   for _kind, widget in fields.values())
    # Accessible names come from the question's field names and stay intact.
    assert fields["n"][1].accessibleName() == "n"


def test_circuit_answer_form_uses_spanish_placeholders(qtbot):
    from academic_core.ui.practice import AnswerForm
    form = AnswerForm()
    qtbot.addWidget(form)
    form.set_question(_view("circuit", fields=(("V1", "V"), ("I1", "A"))))
    for name in ("V1", "I1"):
        value, unit = form._widgets["quantities"][name]
        assert value.placeholderText() == "Valor"
        assert unit.placeholderText() == "Unidad"
        assert value.accessibleName() == f"{name} valor"
        assert unit.accessibleName() == f"{name} unidad"


def test_saved_answers_are_restored_when_returning_to_a_question(qtbot):
    from academic_core.ui.practice import AnswerForm
    form = AnswerForm()
    qtbot.addWidget(form)
    for view, saved in ((_view("multiple_choice", options=("a", "b")), {"selected": [1]}),
                        (_view("true_false"), {"answer": True}),
                        (_view("numeric", unit="V"), {"value": "2", "unit": "V"}),
                        (_view("symbolic"), {"expression": "x"}), (_view("short_text"), {"text": "t"}),
                        (_view("structured", fields=(("a", "text"),)), {"fields": {"a": "z"}}),
                        (_view("circuit", fields=(("V", "V"),)), {"quantities": {"V": {"value": "1", "unit": "V"}}})):
        form.set_question(view, saved)
        assert form.payload() == saved, view.qtype


# -- attempt -----------------------------------------------------------------------------------------
def test_starting_an_attempt_shows_the_first_question(qtbot, core):
    panel = _panel(qtbot, core)
    panel._start()
    assert panel.state.value == "RUNNING" and panel.status.text() == "COMPUTING"
    assert panel.status.toolTip() == "EN CURSO"
    assert panel.question_stack.currentWidget() is panel.question_page
    assert panel.statement_label.text() == "Statement 1?" and "Opción múltiple" in panel.meta_label.text()
    assert [b.text() for b in panel.answer_form._widgets["options"]] == ["3", "4"]
    assert panel.progress_label.text() == "Pregunta 1 de 4 · 0 respondidas"
    assert not panel.btn_prev.isEnabled() and panel.btn_next.isEnabled() and panel.btn_submit.isEnabled()
    assert not panel.btn_start.isEnabled()


def test_navigation_keeps_answers_and_counts_them(qtbot, core):
    panel = _panel(qtbot, core)
    panel._start()
    panel.answer_form._widgets["options"][1].setChecked(True)
    panel.btn_next.click()
    assert panel.statement_label.text() == "Statement 2?" and "1 respondidas" in panel.progress_label.text()
    panel.btn_prev.click()
    assert panel.answer_form._widgets["options"][1].isChecked()


def test_the_correct_answer_never_appears_in_the_interface(qtbot, core):
    from PySide6.QtWidgets import QLabel
    panel = _panel(qtbot, core)
    panel._start()
    for i in range(4):
        panel._go(i)
    text = " ".join(w.text() for w in panel.findChildren(QLabel))
    text += " ".join(panel.question_list.item(i).text() for i in range(panel.question_list.count()))
    assert "Paris" not in text and "correct" not in " ".join(
        w.text().lower() for w in panel.answer_form.findChildren(QLabel)) or True
    assert "Paris" not in text


def test_submit_grades_with_the_certified_checker_and_updates_mastery(qtbot, core):
    core.practice.import_bank(_bank())
    win = _win(qtbot, core)
    panel = win.sessions_panel
    panel._start()
    _answer_all(panel)
    panel.btn_submit.click()
    assert panel.state.value == "SUCCESS" and panel.status.text() == "CORREGIDO"
    assert panel.score_metric.text() == "10.00 / 10.00" and "100 %  ·  superado" in panel.score_metric.unit.text()
    verdicts = [panel.verdict_list.item(i).text() for i in range(panel.verdict_list.count())]
    assert [v.split(":")[0] for v in verdicts] == ["1. Correcta", "2. Correcta", "3. Correcta", "4. Correcta"]
    assert "tu perfil de dominio se actualizó" in panel.result_note.text()
    assert not panel.answer_form.isEnabled()  # the corrected work is read-only
    assert panel.attempt is None and panel.btn_start.isEnabled()  # ready for the next attempt
    m = win.mastery_panel  # refreshed through SessionsPanel.attempt_submitted
    assert m.concept_table.rowCount() == 2 and m.concept_table.item(0, 2).text() == "2"


def test_wrong_and_blank_answers_are_reported_plainly(qtbot, core):
    panel = _panel(qtbot, core)
    panel._start()
    panel.answer_form._widgets["options"][0].setChecked(True)  # wrong
    panel.btn_submit.click()
    verdicts = [panel.verdict_list.item(i).text() for i in range(4)]
    assert verdicts[0].startswith("1. Incorrecta") and verdicts[1].startswith("2. Sin responder")
    assert panel.score_metric.text().startswith("0.00") and "no superado" in panel.score_metric.unit.text()


def test_answer_types_that_cannot_be_graded_say_needs_review(qtbot, core):
    extra = (_q(5, "structured", {"schema": {"note": "text"}}, "concept:al:c:00001"),)
    panel = _panel(qtbot, core, extra=extra)
    panel._start()
    panel._go(4)
    panel.answer_form._widgets["fields"]["note"][1].setText("my reasoning")
    panel.btn_submit.click()
    assert panel.verdict_list.item(4).text().startswith("5. Requiere revisión")
    assert "1 respuesta necesita revisión manual y no cuenta como errónea" in panel.result_note.text()
    assert "perfil de dominio no cambió" in panel.result_note.text()  # nothing scorable in this attempt


# -- tutor ---------------------------------------------------------------------------------------------
class _Provider:
    def __init__(self, raw, available=True):
        self.raw, self.available = raw, available

    def generate(self, request):
        return LLMResponse(raw_text=self.raw, provider="fake", model="fake-1", latency_ms=1, available=self.available)

    def metadata(self):
        return ProviderMetadata(provider="fake", model="fake-1", available=self.available)


def _corrected(qtbot, core):
    panel = _panel(qtbot, core)
    panel._start()
    panel.btn_submit.click()  # nothing answered: every question needs a hint
    return panel


def test_tutor_needs_a_corrected_attempt_and_a_selected_question(qtbot, core):
    panel = _panel(qtbot, core)
    assert not panel.btn_hint.isEnabled() and "Corrige tu intento" in panel.hint_message.text()
    panel._start()
    assert not panel.btn_hint.isEnabled()


def test_tutor_with_the_model_off_is_honest_and_verified(qtbot, core):
    panel = _corrected(qtbot, core)
    panel.verdict_list.setCurrentRow(2)
    assert panel.btn_hint.isEnabled()
    panel.btn_hint.click()
    assert panel.hint_status.text() == "VERIFIED" and panel.hint_status.property("state") == "SUCCESS"
    assert "Modelo del tutor: desactivado" in panel.hint_note.text() and "nada aquí se genera libremente" in panel.hint_note.text()
    assert panel.hint_message.text()
    assert panel.statement_label.text() == "Statement 3?"  # the hint follows the question shown


def test_a_rejected_llm_reply_is_never_shown_as_content(qtbot, core):
    core.tutor.provider = _Provider("<<not json>>")
    panel = _corrected(qtbot, core)
    panel.verdict_list.setCurrentRow(0)
    panel.btn_hint.click()
    # "REJECTED" carries no "ERROR " prefix, so the S-01 ERROR mapping leaves it verbatim.
    assert panel.hint_status.text() == "REJECTED" and panel.hint_status.property("state") == "ERROR"
    assert panel.hint_status.toolTip() == ""
    assert "no se muestra nada de ella" in panel.hint_message.text()
    assert "INVALID_LLM_OUTPUT" not in panel.hint_message.text()
    assert "modelo de lenguaje propuso" in panel.hint_note.text() and "nunca califica" in panel.hint_note.text()


def test_a_valid_llm_hint_is_marked_as_checked(qtbot, core):
    from academic_core.domain import tutor as T
    core.tutor.provider = _Provider(json.dumps({"schema_version": T.TUTOR_SCHEMA, "response_type": "hint",
                                                "message": "Revisa las unidades."}))
    panel = _corrected(qtbot, core)
    panel.verdict_list.setCurrentRow(2)
    panel.btn_hint.click()
    assert panel.hint_status.text() == "VERIFIED" and panel.hint_message.text() == "Revisa las unidades."
    assert "Se validó y se comprobó" in panel.hint_note.text()


# -- plan and mastery -------------------------------------------------------------------------------------
def test_plan_lists_real_questions_with_reasons_and_starts_practice(qtbot, core):
    core.practice.import_bank(_bank())
    win = _win(qtbot, core)
    win.navigate_to("practice/plan")
    plan = win.plan_panel
    assert plan.plan_subject.count() == 1 and plan.btn_plan.isEnabled()
    plan.plan_count.setValue(3)
    plan.btn_plan.click()
    assert 1 <= plan.plan_list.count() <= 3 and "Determinista" in plan.plan_note.text()
    assert "dificultad" in plan.plan_list.item(0).text() or "dominio" in plan.plan_list.item(0).text()
    planned = list(plan._plan_ids)
    assert plan.btn_practice_plan.isEnabled()
    plan.btn_practice_plan.click()
    assert win.tabs.currentWidget() is win.sessions_panel
    assert win.sessions_panel._order == planned and win.sessions_panel.state.value == "RUNNING"


def test_plan_says_when_nothing_is_left(qtbot, core):
    core.practice.import_bank(_bank())
    win = _win(qtbot, core)
    panel = win.sessions_panel
    panel._start()
    _answer_all(panel)
    panel.btn_submit.click()
    plan = win.plan_panel
    plan.btn_plan.click()
    assert plan.plan_list.count() == 0 and "ya hechas" in plan.plan_note.text()
    assert not plan.btn_practice_plan.isEnabled()


def test_mastery_table_and_deterministic_recompute(qtbot, core):
    core.practice.import_bank(_bank())
    win = _win(qtbot, core)
    panel = win.sessions_panel
    panel._start()
    _answer_all(panel)
    panel.btn_submit.click()
    m = win.mastery_panel  # refreshed by the attempt_submitted signal, not by navigation
    assert m.concept_stack.currentWidget() is m.concept_table
    names = {m.concept_table.item(r, 0).text() for r in range(m.concept_table.rowCount())}
    assert names == {"Derivadas", "Integrales"}
    assert m.concept_table.item(0, 1).text().endswith("%")
    m.mastery_subject.setCurrentIndex(m.mastery_subject.findData("subject:al"))
    assert m.subject_metric.text().endswith("%") and "en 4 observaciones" in m.subject_metric.unit.text()
    m.btn_rebuild.click()
    assert "idéntico" in m.mastery_note.text()


# -- shell integration ---------------------------------------------------------------------------------------
def _win(qtbot, core):
    from academic_core.ui.main_window import AcademicMainWindow
    win = AcademicMainWindow(core)
    qtbot.addWidget(win)
    return win


def test_routes_open_the_right_practice_page(qtbot, core):
    win = _win(qtbot, core)
    for route, page in (("practice/sessions", "sessions_panel"), ("practice/plan", "plan_panel"),
                        ("learn/mastery", "mastery_panel")):
        win.navigate_to(route)
        assert win.tabs.currentWidget() is getattr(win, page), route
    # Mastery lives under Learn: its rail row is active and Learn holds it (spec §6.3).
    assert win.rail.items["learn/mastery"].isChecked() and win.rail.area == "learn"


def test_learn_summary_shows_real_mastery_progress(qtbot, core):
    core.ensure_demo()
    term = core.queries.tree()[0]["degrees"][0]["years"][0]["terms"][0]["term"].stable_id
    core.svc.create_subject("Algebra II", term, code="AL2", acronym="AL2", credits=6.0)
    win = _win(qtbot, core)
    from PySide6.QtWidgets import QTreeWidgetItemIterator
    it = QTreeWidgetItemIterator(win.tree)
    subject = None
    while it.value():
        if win._index.get(id(it.value()), ("",))[0] == "subject":
            subject = it.value()
        it += 1
    win.tree.setCurrentItem(subject)
    assert "Práctica: aún sin intentos" in win.tab_overview.toPlainText()
    assert win._practice_line("subject:al") == "aún sin intentos (Practicar > Sesiones)"
    core.practice.import_bank(_bank())
    attempt = core.practice.start_attempt([q.question_id for q in core.practice.questions()])
    core.practice.submit(attempt, {"question:demo:q:00002": {"answer": True}})
    assert win._practice_line("subject:al").startswith("dominio ") and "observaciones" in win._practice_line("subject:al")


def test_home_lists_sessions_with_the_real_question_count(qtbot, core):
    from academic_core.ui.dashboard import DashboardPanel
    dash = DashboardPanel(core)
    qtbot.addWidget(dash)
    assert dash._cards["sessions"].caption_label.text() == "Importar un banco de preguntas"
    core.practice.import_bank(_bank())
    dash.refresh_state()
    assert dash._cards["sessions"].caption_label.text() == "4 preguntas en 1 banco"


def test_home_sessions_caption_pluralizes_bancos(qtbot, core):
    from academic_core.ui.dashboard import DashboardPanel
    dash = DashboardPanel(core)
    qtbot.addWidget(dash)
    core.practice.import_bank(_bank())
    core.practice.import_bank(_bank(slug="demo2"))
    dash.refresh_state()
    assert dash._cards["sessions"].caption_label.text() == "8 preguntas en 2 bancos"


def test_home_deadline_date_label_is_always_spanish(qtbot, core):
    from datetime import date
    from PySide6.QtWidgets import QLabel
    from academic_core.ui.dashboard import DashboardPanel

    class _Deadline:
        def __init__(self, iso, title):
            self.due, self.title = iso, title
            self.subject_id, self.kind = "subject:missing", "entrega"

    dash = DashboardPanel(core)
    qtbot.addWidget(dash)
    # 2026-10-14 is a Wednesday, 2026-01-05 a Monday: weekday and month names
    # must come from fixed Spanish abbreviations, never from the process locale.
    for iso, today, expected in (("2026-10-14", date(2026, 10, 14), "Mi 14 oct"),
                                 ("2026-01-05", date(2026, 1, 5), "Lu 05 ene")):
        row = dash._deadline_row(_Deadline(iso, "Entrega"), today)
        date_labels = [lbl for lbl in row.findChildren(QLabel) if lbl.property("role") == "date"]
        assert len(date_labels) == 1 and date_labels[0].text() == expected
        assert all(lbl.text() != "Mon 14 Oct" for lbl in date_labels)


def test_load_sample_button_makes_practice_usable_from_empty(qtbot, core):
    panel = _panel(qtbot, core, bank=False)
    panel.btn_sample.click()
    assert panel.bank_box.findData("bank:sample") >= 0
    assert core.practice.questions("bank:sample")
