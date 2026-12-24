# SPDX-License-Identifier: MIT
"""Crear actividades nunca pisa una anterior (hasta 2026-12-22 la tercera borraba la segunda)."""

from __future__ import annotations

from datetime import date

import pytest


@pytest.fixture
def core(tmp_path, monkeypatch):
    monkeypatch.setenv("ACORE_DATA_DIR", str(tmp_path / "db"))
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    app.ensure_demo()
    term = app.queries.tree()[0]["degrees"][0]["years"][0]["terms"][0]["term"].stable_id
    for name in ("Uno", "Dos"):
        app.svc.create_subject(name, term, acronym=name)
    return app


def _makers(core):
    plan = core.planning
    return {
        "exam": (lambda s, t: core.svc.create_exam(plan, s, t), plan.exams_of),
        "project": (lambda s, t: core.svc.create_project(plan, s, t), plan.projects_of),
        "task": (lambda s, t: core.svc.create_task(plan, core.study, s, t), plan.tasks_of),
        "assignment": (lambda s, t: core.svc.create_assignment(plan, s, t), plan.assignments_of),
        "calendar": (lambda s, t: core.calendar.create_task(t, date(2026, 12, 18), subject_id=s),
                     plan.tasks_of),
    }


@pytest.mark.parametrize("kind", ["exam", "project", "task", "assignment", "calendar"])
@pytest.mark.parametrize("stuck", [False, True])
def test_every_activity_is_kept(core, kind, stuck):
    make, listed = _makers(core)[kind]
    for i, title in enumerate("ABCDE"):
        make("subject:uno" if i % 2 else "subject:dos", title)
        if stuck:  # como en las bases ya escritas
            core.academic.save_counters({"task" if kind == "calendar" else kind: 1})
    titles = [x.title for s in ("subject:uno", "subject:dos") for x in listed(s)]
    assert sorted(titles) == list("ABCDE")


def test_both_ways_of_creating_a_task_share_the_numbering(core):
    makers = _makers(core)
    for i, title in enumerate("ABCD"):
        makers["calendar" if i % 2 else "task"][0]("subject:uno", title)
    assert sorted(t.title for t in core.planning.tasks_of("subject:uno")) == list("ABCD")
