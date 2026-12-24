# SPDX-License-Identifier: MIT
"""UI-14, sin interfaz: proyectos de las asignaturas y lo suyo de los laboratorios."""

from __future__ import annotations

import json
import zipfile
from datetime import date

import pytest

from academic_core.application import subject_overview as so
from academic_core.application.forms import FormError
from academic_core.domain import projects as P
from academic_core.domain.circuits.circuit import Circuit

TODAY = date(2026, 12, 7)
V1 = "V1 in 0 5V\nR1 in out 10kohm\nC1 out 0 47nF\n"
V2 = "V1 in 0 5V\nR1 in out 10kohm\nC1 out 0 100nF\nR2 out 0 1kohm\n"
INFORME = "# Informe\n\nMedidas.\n"
EJERCICIO = json.dumps({"digest": "d", "correccion_digest": "c", "plantilla": "diodo", "nivel": 1, "veredicto": "mal",
                        "puntos": "0", "total": "1", "errores": ["signo"], "pasos_fallados": ["Ecuación del diodo"]})


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.setenv("ACORE_DATA_DIR", str(tmp_path / "db"))
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    svc = app.svc
    year = svc.create_year(svc.create_degree(svc.create_university("U").stable_id, "G").stable_id, "2026-27")
    term = svc.create_term(year.stable_id, "Q1", "cuatrimestre", 1).stable_id
    for name in ("Circuitos", "Digital"):
        svc.create_subject(name, term, credits=6.0)
    return app


@pytest.fixture
def pid(app):
    return app.projects.create("Práctica 2 · Filtro", "subject:circuitos", "active").stable_id


def _update(app, pid, **changes):
    p, d = app.projects.get(pid), app.projects.details(pid)
    app.projects.update(pid, **{"title": p.title, "subject_id": p.subject_id, "state": p.status, "short": d.short,
                                "description": p.description, "today": TODAY, **changes})


def _circuit(app, project="lab", name="rc", netlist=V1):
    if app.engineering.repo.get_project(project) is None:
        app.engineering.create_project(project)
    app.engineering.save_circuit(project, Circuit.from_netlist(netlist, name))


def _file(tmp_path, name, content=b"x"):
    path = tmp_path / name
    path.write_bytes(content)
    return path


@pytest.mark.parametrize("name,kind", [("osc.PNG", "img"), ("top.vhd", "code"), ("a.csv", "data"), ("g.pdf", "pdf"),
                                       ("nota.docx", "other"), ("png", "other"), ("a.tar.gz", "other")])
def test_file_kind(name, kind):
    assert P.file_kind(name) == kind


def test_domain_refuses_unknown_values():
    for bad in (lambda: P.Details("p", color=6), lambda: P.Details("p", hidden_tabs=("summary",)),
                lambda: P.ProjectTask(1, "p", "t", state="x"), lambda: P.ProjectTask(1, "p", "t", priority="x"),
                lambda: P.ProjectFile(1, "p", "n", "vid", 1, "s", "")):
        with pytest.raises(ValueError):
            bad()


def test_create_needs_a_new_title_and_a_subject(app, pid):
    for title, subject in (("  ", "subject:circuitos"), ("practica 2 · filtro", "subject:digital"),
                           ("Otro", "subject:nada")):
        with pytest.raises(FormError):
            app.projects.create(title, subject)
    assert [p.stable_id for p in app.projects.all()] == [pid]


def test_update_and_due_date(app, pid):
    _update(app, pid, due="14/12/2026", weight="2,5 %", score="8,5", short="  P2  ")
    p = app.projects.get(pid)
    assert (p.weight, p.score, app.projects.details(pid).short) == ("2.5", "8.5", "P2")
    assert app.projects.due(pid).date() == date(2026, 12, 14)
    from datetime import datetime
    app.planning.set_deadline(pid, datetime(2026, 12, 14, 23, 59))
    _update(app, pid, due="14/12/2026")
    assert app.projects.due(pid).hour == 23  # el mismo día no pierde la hora
    for bad in ({"weight": "120"}, {"score": "11"}, {"due": "ayer"}, {"title": ""}):
        with pytest.raises(FormError):
            _update(app, pid, **{"due": "14/12/2026", **bad})
    assert app.projects.due(pid) is not None and app.projects.get(pid).title.startswith("Práctica")
    _update(app, pid, due="")
    assert app.projects.due(pid) is None


def test_order_active_first_then_nearest(app, pid):
    s = app.projects
    late = s.create("Tarde", "subject:circuitos", "active").stable_id
    planned = s.create("Plan", "subject:digital").stable_id
    _update(app, late, due="18/12/2026")
    assert [p.stable_id for p in s.all()] == [late, pid, planned]
    _update(app, pid, due="14/12/2026")
    s.set_state(late, "archived")
    assert [p.stable_id for p in s.all()] == [pid, planned, late]


def test_milestones(app, pid):
    s = app.projects
    s.add_milestone(pid, "Diseño")
    s.add_milestone(pid, "Montaje")
    with pytest.raises(FormError):
        s.add_milestone(pid, "Diseño")
    s.finish_milestone(pid, "Diseño", True)
    s.finish_milestone(pid, "Diseño", True)
    assert s.cards()[0].done == 1 and s.details(pid).done_milestones == ("Diseño",)
    s.remove_milestone(pid, "Diseño")
    s.add_milestone(pid, "Diseño")
    assert s.cards()[0].done == 0  # al volver a ponerlo no sale hecho


def test_tasks(app, pid):
    s = app.projects
    a = s.add_task(pid, "Montar", "baja", "", "", TODAY)
    b = s.add_task(pid, "Medir", "alta", "14/12", "Júlia", TODAY)
    with pytest.raises(FormError):
        s.add_task(pid, "", "alta", "", "", TODAY)
    s.change_task(a, state="done", priority="media")
    assert [(t.id, t.state, t.priority) for t in s.tasks(pid)] == [(a, "done", "media"), (b, "todo", "alta")]
    with pytest.raises(FormError):
        s.change_task(a, title=" ")
    with pytest.raises(ValueError):
        s.change_task(a, state="otra")
    s.delete_task(a)
    with pytest.raises(FormError):
        s.change_task(a, state="todo")
    assert s.tasks("project:otro") == []


def test_dated_tasks_and_due_reach_the_subject_and_the_calendar(app, pid):
    s = app.projects
    _update(app, pid, due="14/12/2026")
    t = s.add_task(pid, "Medir", "alta", "10/12", "", TODAY)
    s.add_task(pid, "Sin fecha", "alta", "", "", TODAY)
    s.add_link(pid, "https://example.org")
    got = so.dated(app, TODAY, date(2026, 12, 20))
    assert [(a.source, a.title, a.project_id) for a in got] == [
        ("project_task", "Medir", pid), ("project", "Práctica 2 · Filtro", pid)]
    s.change_task(t, state="done")
    assert not next(a for a in so.activities(app, "subject:circuitos") if a.source == "project_task").pending
    s.set_state(pid, "archived")
    assert [a.source for a in so.dated(app, TODAY, date(2026, 12, 20))] == ["project"]


def test_checklist(app, pid):
    s = app.projects
    s.add_check(pid, "bibliografia")
    n = len(s.template())
    assert s.apply_template(pid) == n - 1 and s.apply_template(pid) == 0  # sin acentos es el mismo
    s.edit_check(pid, 0, done=True)
    s.edit_check(pid, 0, to=2)
    now = s.details(pid).checklist
    assert now[2] == P.Check("bibliografia", True)
    s.uncheck_all(pid)
    assert not any(c.done for c in s.details(pid).checklist)
    s.edit_check(pid, 2, text="Bibliografía", done=True)
    s.drop_checked(pid)
    assert len(s.details(pid).checklist) == n - 1
    for bad in (lambda: s.edit_check(pid, 99, done=True), lambda: s.edit_check(pid, 0, text=" ")):
        with pytest.raises(FormError):
            bad()
    s.set_template("Uno\n\n uno  dos \nUno\n")
    assert s.template() == ["Uno", "uno dos"]


def test_files(app, pid, tmp_path):
    s = app.projects
    img = s.add_file(pid, _file(tmp_path, "osc.png", b"\x89PNG"))
    code = s.add_file(pid, _file(tmp_path, "a.py", "print('ñ')\n".encode()))
    assert [(f.name, f.kind, f.size) for f in s.files(pid)] == [("a.py", "code", 12), ("osc.png", "img", 4)]
    assert s.text(s.file(pid, code)) == "print('ñ')\n"
    s.set_cover(pid, img)
    with pytest.raises(FormError):
        s.set_cover(pid, code)
    with pytest.raises(FormError, match="ya estaba"):
        s.add_file(pid, tmp_path / "osc.png")
    with pytest.raises(FormError):
        s.add_file(pid, tmp_path)
    s.tag_file(pid, img, " Medida ", True)
    s.tag_file(pid, img, "medida", True)
    s.edit_file(pid, img, caption=" Barrido ")
    f = s.file(pid, img)
    assert (f.tags, f.caption) == (("medida",), "Barrido")
    s.save_copy(f, tmp_path / "copia.png")
    assert (tmp_path / "copia.png").read_bytes() == b"\x89PNG"
    s.delete_file(pid, img)
    assert s.details(pid).cover == 0 and (tmp_path / "osc.png").exists()


def test_file_limit(app, pid, tmp_path):
    app.personal.set_setting("projects.max_mb", "1")
    app.projects.add_file(pid, _file(tmp_path, "justo.bin", b"a" * 1024 * 1024))
    with pytest.raises(FormError, match="pasa de 1 MB"):
        app.projects.add_file(pid, _file(tmp_path, "gordo.bin", b"a" * (1024 * 1024 + 1)))
    assert len(app.projects.files(pid)) == 1


def test_circuit_versions(app, pid):
    s, e = app.projects, app.engineering
    _circuit(app)
    assert s.free_labs() == [("circuits", "lab")] and s.circuits(pid) == []
    s.link_lab(pid, "circuits", "lab")
    with pytest.raises(FormError):
        s.link_lab(pid, "circuits", "lab")
    c, = s.circuits(pid)
    assert c.size == 3 and c.versions == () and c.unsaved
    s.save_version("circuits", "lab", "rc", "primer diseño")
    assert not s.circuits(pid)[0].unsaved
    _circuit(app, netlist=V2)
    assert s.circuits(pid)[0].unsaved
    assert s.changes("circuits", "lab", "rc", 1, 0) == [("+", "R2 1kΩ"), ("~", "C1: 47nF → 100nF")]
    assert s.changes("circuits", "lab", "rc", 0, 1) == [("-", "R2 1kΩ"), ("~", "C1: 100nF → 47nF")]
    assert s.changes("circuits", "lab", "rc", 0, 0) == []
    s.restore("circuits", "lab", "rc", 1)  # lo no guardado se guarda antes
    c, = s.circuits(pid)
    assert [v.label for v in c.versions] == ["como la v1", "antes de volver a la v1", "primer diseño"]
    assert not c.unsaved and c.size == 3 and s.changes("circuits", "lab", "rc", 2, 1)
    e.repo.rename_project("lab", "nuevo")
    assert s.labs_of(pid) == [("circuits", "nuevo")]
    s.unlink_lab("circuits", "nuevo")
    assert s.circuits(pid) == [] and e.repo.circuits_of("nuevo") == ["rc"]


def test_digital_versions(app, pid):
    from academic_core.application.digital_design import DigitalDesign
    s, d = app.projects, app.projects.digital
    d.crea_proyecto("sumador")
    x = DigitalDesign("s")
    x.add_input()
    d.guarda("sumador", "s", x)
    s.link_lab(pid, "digital", "sumador")
    x.add_input()
    d.guarda("sumador", "s", x)
    c, = s.circuits(pid)
    assert c.size == 2 and len(c.versions) == 2 and not c.unsaved
    assert [op for op, _t in s.changes("digital", "sumador", "s", 1, 2)][0] == "+"
    s.restore("digital", "sumador", "s", 1)
    assert s.circuits(pid)[0].size == 1
    d.renombra_proyecto("sumador", "otro")
    assert s.labs_of(pid) == [("digital", "otro")]


def test_attachments(app, pid, tmp_path):
    s = app.projects
    s.attach(pid, "informe", _file(tmp_path, "informe-p2.md", INFORME.encode()))
    s.attach(pid, "ejercicio", _file(tmp_path, "e.json", EJERCICIO.encode()), "Diodo")
    assert s.labs_of(pid) == [("circuits", "Práctica 2 · Filtro")]  # se crea al adjuntar
    items = {i.kind: i for i in s.items(pid)}
    assert items["informe"].title == "informe-p2" and s.item_text(items["informe"]) == INFORME
    assert items["ejercicio"].note == "1 error · paso fallado: Ecuación del diodo" and items["ejercicio"].intact
    assert s.cards()[0].items == {"informe": 1, "ejercicio": 1}
    for kind, name, raw in (("cuaderno", "x.json", b"{}"), ("informe", "b.md", b"\xff\xfe"),
                            ("informe", "vacio.md", b" ")):
        with pytest.raises(FormError):
            s.attach(pid, kind, _file(tmp_path, name, raw))
    s.remove_item(items["informe"])
    assert [i.kind for i in s.items(pid)] == ["ejercicio"]


def test_failed_attachment_creates_nothing(app, pid, tmp_path):
    with pytest.raises(FormError):
        app.projects.attach(pid, "informe", _file(tmp_path, "vacio.md", b""))
    assert app.projects.labs_of(pid) == [] and app.engineering.repo.list_projects() == []


def test_own_circuits_name_does_not_take_another_project(app, pid, tmp_path):
    app.engineering.create_project("Práctica 2 · Filtro")
    app.projects.attach(pid, "informe", _file(tmp_path, "i.md", b"hola"))
    assert app.projects.labs_of(pid) == [("circuits", "Práctica 2 · Filtro (2)")]


def test_recent_is_newest_first(app, pid, tmp_path):
    s = app.projects
    _circuit(app)
    s.link_lab(pid, "circuits", "lab")
    s.save_version("circuits", "lab", "rc", "primera")
    s.add_file(pid, _file(tmp_path, "a.csv"))
    got = s.recent(pid, s.circuits(pid), s.items(pid))
    assert {t for _w, t in got} == {"rc: guardada la v1 — primera", "Archivo: a.csv"}
    assert [w for w, _t in got] == sorted((w for w, _t in got), reverse=True)


def test_delete_takes_its_own_things_and_not_the_labs(app, pid, tmp_path):
    s = app.projects
    _circuit(app)
    s.link_lab(pid, "circuits", "lab")
    s.add_task(pid, "T", "alta", "", "", TODAY)
    s.add_file(pid, _file(tmp_path, "a.csv"))
    s.add_check(pid, "c")
    s.delete(pid)
    assert s.all() == [] and s.tasks() == [] and s.files() == [] and s.details(pid) == P.Details(pid)
    assert s.free_labs() == [("circuits", "lab")] and app.engineering.repo.circuits_of("lab") == ["rc"]


def test_deleting_a_lab_project_drops_the_link(app, pid):
    app.engineering.create_project("vacio")
    app.projects.link_lab(pid, "circuits", "vacio")
    app.engineering.repo.delete_project("vacio")
    app.engineering.create_project("vacio")
    assert app.projects.labs_of(pid) == []


def _fill(app, pid, tmp_path):
    s = app.projects
    _update(app, pid, due="14/12/2026", short="P2")
    s.add_task(pid, "Medir", "alta", "10/12", "Júlia", TODAY)
    s.add_check(pid, "Uno")
    s.set_cover(pid, s.add_file(pid, _file(tmp_path, "osc.png", b"img")))
    s.add_file(pid, _file(tmp_path, "a.csv", b"1,2"))
    _circuit(app)
    s.link_lab(pid, "circuits", "lab")
    s.save_version("circuits", "lab", "rc", "v")


def test_export_and_import_keep_everything(app, pid, tmp_path):
    s = app.projects
    _fill(app, pid, tmp_path)
    payload = json.loads(json.dumps(app.io.export(), default=str))
    before = s.snapshot(pid)
    s.delete(pid)
    got = app.io.import_(payload)
    assert not [e for e in got["errors"] if "project" in e] and got["imported"]["project_workspace"] == 1
    after = s.snapshot(pid)

    def plain(x):  # los números internos cambian
        return {**x, "tasks": [{**t, "id": 0} for t in x["tasks"]], "files": [{**f, "id": 0} for f in x["files"]],
                "details": {**x["details"], "cover": 0}}
    assert plain(after) == plain(before)
    assert s.file(pid, s.details(pid).cover).name == "osc.png"
    app.io.import_(payload)
    assert len(s.tasks(pid)) == 1 and len(s.files(pid)) == 2  # importar otra vez no duplica


def test_import_says_which_files_are_not_here(app, pid, tmp_path):
    _fill(app, pid, tmp_path)
    payload = json.loads(json.dumps(app.io.export(), default=str))
    app.blobs.delete(app.projects.files(pid)[0].sha)
    got = app.io.import_(payload)
    assert any("a.csv" in e for e in got["errors"]) and [f.name for f in app.projects.files(pid)] == ["osc.png"]


def test_export_zip(app, pid, tmp_path):
    _fill(app, pid, tmp_path)
    app.projects.export_zip(pid, tmp_path / "p.zip")
    with zipfile.ZipFile(tmp_path / "p.zip") as z:
        names = z.namelist()
        assert json.loads(z.read("proyecto.json"))["project"]["title"] == "Práctica 2 · Filtro"
        assert z.read(next(n for n in names if n.endswith("osc.png"))) == b"img"
        bundle = json.loads(z.read("circuitos/1-lab.json"))
    assert "versions" in json.dumps(bundle) and all(".." not in n for n in names)


def test_search_finds_projects(app, pid):
    hit, = [h for h in app.unified_search.search("filtro") if h.kind == "project"]
    assert (hit.ref, hit.subject_id) == (pid, "subject:circuitos")
