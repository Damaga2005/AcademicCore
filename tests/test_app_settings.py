# SPDX-License-Identifier: MIT
"""NX-10: los ajustes se comprueban al guardarlos y los servicios los usan de verdad."""

from __future__ import annotations

import json
from datetime import timedelta

import pytest
from test_projects import TODAY, _file, app, pid  # noqa: F401 - fixtures

from academic_core.application.app_settings import SETTINGS, AppSettings, read_file
from academic_core.application.forms import FormError
from academic_core.domain import error_notebook as N
from academic_core.domain import practice as P
from academic_core.domain import reports as R


class Store(dict):
    def setting(self, key, default=None):
        return self.get(key, default)

    def set_setting(self, key, value):
        self[key] = value


@pytest.fixture
def s():
    return AppSettings(Store())


def test_defaults_are_valid_and_survive_a_round_trip(s):
    for name, setting in SETTINGS.items():
        assert s.get(name) == setting.default, name
        s.set(name, setting.default)
        assert s.get(name) == setting.default, name
    assert s.rule() == N.Rule() and s.practice_gaps() == P.GAPS and s.members() == ()


@pytest.mark.parametrize("name,value,kept", [
    ("name", "  Ana   María ", "Ana María"), ("name", "x" * 99, "x" * 40), ("partners", " Leo, ,Leo,Mar ", ["Leo", "Mar"]),
    ("gaps", "1, 2,7,", [1, 2, 7]), ("gaps", [365], [365]), ("practice_gaps", "2,5,20", [2, 5, 20]),
    ("types", "pdf,img", ["img", "pdf"]), ("types", [], []), ("max_mb", "200", 200), ("max_mb", 7, 7), ("hits", 3, 3), ("cover", False, False),
    ("template", ["b", " a  c", "", "b"], ["b", "a c"]), ("template", [], [])])
def test_accepted(s, name, value, kept):
    s.set(name, value)
    assert s.get(name) == kept


@pytest.mark.parametrize("name,value", [
    ("name", 3), ("gaps", ""), ("gaps", "0"), ("gaps", "366"), ("gaps", "1,x"), ("gaps", "1.5"), ("gaps", [True]),
    ("gaps", list(range(1, 12))), ("practice_gaps", "1,4"), ("practice_gaps", "1,2,3,4"), ("types", "exe"), ("types", "[["),
    ("max_mb", 0), ("max_mb", 1001), ("max_mb", "mucho"), ("hits", 0), ("hits", 4), ("hits", 2.0), ("cover", "quizá"), ("lang", "fr"),
    ("lang", ["ca"]), ("template", None)])
def test_refused_and_nothing_changes(s, name, value):
    before = dict(s.personal)
    with pytest.raises(FormError, match=SETTINGS[name].title):
        s.set(name, value)
    assert s.personal == before


@pytest.mark.parametrize("name,saved", [("gaps", "[0]"), ("gaps", "[" * 9000), ("max_mb", "-1"), ("hits", ""), ("cover", "?"),
                                        ("template", '{"a": 1}')])
def test_a_broken_saved_value_counts_as_none(s, name, saved):
    s.personal[SETTINGS[name].key] = saved
    if name == "template":  # un texto cualquiera es una línea
        assert s.get(name) == [saved]
    else:
        assert s.get(name) == SETTINGS[name].default


def test_reset_keeps_the_profile(s):
    s.set("name", "Ana")
    s.set("gaps", "9")
    s.set("cover", False)
    s.reset()
    assert (s.get("name"), s.get("gaps"), s.get("cover")) == ("Ana", [2], True)


def test_export_and_import(s, tmp_path):
    s.set("partners", "Leo,Mar")
    s.set("hits", 3)
    path = tmp_path / "a.json"
    path.write_text(s.export({"mode": "dark"}), "utf-8")
    other = AppSettings(Store())
    assert other.load(read_file(path)) == ({"mode": "dark"}, [])
    assert {k: other.get(k) for k in SETTINGS} == {k: s.get(k) for k in SETTINGS}
    data = json.loads(path.read_text("utf-8"))
    data["ajustes"] |= {"hits": 9, "gaps": "x", "cover": False, "de_otra_version": 1}
    data["aspecto"] = 3
    assert other.load(json.dumps(data)) == ({}, ["Aciertos seguidos para superar", "Días entre repasos"])
    assert (other.get("hits"), other.get("cover")) == (3, False)
    for wrong in ("no", "[]", "{}", '{"formato": "otra-cosa", "ajustes": {}}', "[" * 100_000):
        with pytest.raises(FormError):
            other.load(wrong)
    path.write_bytes(b"\xff\xfe\x00")
    for bad in (path, tmp_path / "no_esta.json"):
        with pytest.raises(FormError, match="no se pudo leer"):
            read_file(bad)
    path.write_bytes(b" " * 1_000_001)
    with pytest.raises(FormError, match="grande"):
        read_file(path)


# -- lo que cambia de verdad -----------------------------------------------------------------------
def test_new_projects_and_reports_use_the_profile(app, pid):  # noqa: F811
    s = AppSettings(app.personal)
    before = app.reports.get(pid, TODAY)
    assert (before.design, before.lang, before.cover, before.meta["group"], before.meta["authors"]) == (
        "lliurament", "ca", True, "", "")
    app.reports.save(pid, before)
    for name, value in {"name": "Ana", "partners": "Leo", "group": "12", "school": "ETSETB", "course": "3A", "degree": "GREELEC",
                        "design": "cem", "cover": False, "toc": False, "auto_date": False}.items():
        s.set(name, value)
    sid = app.projects.get(pid).subject_id
    new = app.projects.create("Otro", sid).stable_id
    assert app.projects.details(new).members == ("Ana", "Leo") and app.projects.details(pid).members == ()
    r = app.reports.get(new, TODAY)
    assert (r.design, r.style, r.lang, r.cover, r.toc, r.meta["date"]) == ("cem", R.DESIGNS["cem"].style, "es", False, False, "")
    assert r.meta["authors"] == "Ana, Leo" and r.meta["group"] == "12" and r.meta["header"].endswith("Grupo 12")
    assert r.meta["top"].endswith("GREELEC · ETSETB") and " · 3A · " in r.meta["top"]
    assert app.reports.get(pid, TODAY) == before  # el que ya estaba no cambia
    s.set("lang", "ca")
    s.set("design", "borrado")
    r = app.reports.get(new, TODAY)
    assert (r.design, r.lang) == ("lliurament", "ca")


def test_bank_accepts_only_the_chosen_types(app, pid, tmp_path):  # noqa: F811
    s = AppSettings(app.personal)
    s.set("types", "pdf")
    with pytest.raises(FormError, match="tipo no admitido"):
        app.projects.add_file(pid, _file(tmp_path, "datos.csv", b"1"))
    app.projects.add_file(pid, _file(tmp_path, "otra.zip", b"2"))
    s.set("types", "data")
    app.projects.add_file(pid, _file(tmp_path, "datos.csv", b"1"))
    assert {f.name for f in app.projects.files(pid)} == {"otra.zip", "datos.csv"}


def test_the_checklist_template(app, pid):  # noqa: F811
    AppSettings(app.personal).set("template", ["Uno", "Dos"])
    assert app.projects.apply_template(pid) == 2
    assert [c.text for c in app.projects.details(pid).checklist] == ["Uno", "Dos"]


def test_search_finds_project_files_unless_told_not_to(app, pid, tmp_path):  # noqa: F811
    fid = app.projects.add_file(pid, _file(tmp_path, "Osciloscopi.csv", b"1"))
    app.projects.edit_file(pid, fid, caption="La rampa", tags=("càrrega",))
    for word in ("oscilo", "RAMPA", "carrega"):
        hit, = [h for h in app.unified_search.search(word) if h.kind == "project_file"]
        assert hit.ref == f"{pid}|{fid}", word
    assert not [h for h in app.unified_search.search("oscilo", subject_id="subject:otra") if h.kind == "project_file"]
    title = app.projects.get(pid).title
    assert "project" in {h.kind for h in app.unified_search.search(title)}
    AppSettings(app.personal).set("search_projects", False)
    assert not {h.kind for w in (title, "oscilo") for h in app.unified_search.search(w)} & {"project", "project_file"}


def test_review_rule_is_read_each_time(app):  # noqa: F811
    assert app.error_notebook.rule == N.Rule(2, (2,))
    s = AppSettings(app.personal)
    s.set("hits", 3)
    s.set("gaps", "1, 7")
    assert app.error_notebook.rule == N.Rule(3, (1, 7))


def test_practice_gaps_move_the_date():
    from datetime import datetime, timezone
    at = datetime(2026, 12, 10, 12, tzinfo=timezone.utc)
    history = (P.Entry(at, "try", True), P.Entry(at + timedelta(minutes=1), "rate", False, P.GOOD))
    day = P.standing(history).due
    assert P.standing(history, {**P.GAPS, P.GOOD: 9}).due == day + timedelta(days=5)
