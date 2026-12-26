# SPDX-License-Identifier: MIT
"""UI-18: qué encuentra la paleta Ctrl+K, en qué orden y con qué se abre. Sin Qt.

Cada fuente da sus entradas ya con el sitio al que llevan (``go``, una clave de ``qml_nav.Nav.go``).
Las que caben en memoria se filtran aquí; dentro de los documentos busca ``UnifiedSearchService``.
"""

from __future__ import annotations

import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date

from academic_core.application.app_settings import AppSettings
from academic_core.application.projects import STATES
from academic_core.application.subject_overview import short_day
from academic_core.domain.library import EXAMS

RECENT, SOLVE, ACTION, PLACE, SUBJECT, EXAM, PROJECT, MISTAKE, CIRCUIT, DATE, PERSON, CALCULATOR, ENGINE, DOCUMENT = (
    "recent", "solve", "action", "place", "subject", "exam", "project", "mistake", "circuit", "date", "person", "calculator", "engine", "document")
#: grupos, en su orden
GROUPS = {RECENT: "Recientes", SOLVE: "Resolver", ACTION: "Acciones", PLACE: "Ir a", SUBJECT: "Asignaturas", EXAM: "Exámenes de la Biblioteca",
          PROJECT: "Proyectos", MISTAKE: "Cuaderno de errores", CIRCUIT: "Circuitos", DATE: "Calendario",
          PERSON: "Profesores y enlaces", CALCULATOR: "Calculadoras", ENGINE: "Más cálculos", DOCUMENT: "Documentos"}
PER_GROUP = 6
PER_GROUP_OF = {CALCULATOR: 8}
ENGINE_SHOWN = 4
RECENT_SHOWN = 5
AREA = "Área"  # las de la barra lateral: salen sin escribir nada


def _fold_char(c: str) -> str:
    return "".join(x for x in unicodedata.normalize("NFKD", c) if not unicodedata.combining(x)).casefold()


def fold(text: str) -> str:
    return "".join(map(_fold_char, text))


@dataclass(frozen=True)
class Entry:
    group: str
    title: str
    note: str
    go: str
    kind: str  # la etiqueta de la derecha
    words: str = ""  # por lo que también se encuentra, sin enseñarse
    own: bool = False  # la nota dice de quién es: por ella sola no se encuentra
    titled: str = field(init=False, repr=False, compare=False, default="")
    folded: str = field(init=False, repr=False, compare=False, default="")

    def __post_init__(self) -> None:
        title = " ".join(self.title.split())
        object.__setattr__(self, "title", title)
        object.__setattr__(self, "titled", fold(title))
        object.__setattr__(self, "folded", fold(f"{title} {self.note} {self.words}"))


# -- fuentes ---------------------------------------------------------------------------------------
def subject_names(core) -> dict[str, str]:
    return {s.stable_id: s.name for s in core.academic.all_subjects()}


def _subjects(core, _names: dict[str, str], _today: date) -> Iterable[Entry]:
    for s in core.academic.all_subjects():
        note = " · ".join(x for x in (s.code, f"{s.course}.º curso" if s.course else "") if x)
        yield Entry(SUBJECT, s.name, note, s.stable_id, "asignatura", s.acronym)


def _library(core, names: dict[str, str], _today: date) -> Iterable[Entry]:
    for f in core.library.files():
        exam = f.tab == EXAMS
        yield Entry(EXAM if exam else DOCUMENT, f.label, names.get(f.subject_id, ""), f"library:{f.subject_id}|{f.resource_id}",
                    "examen" if exam else "archivo", f.filename)


def _projects(core, names: dict[str, str], _today: date) -> Iterable[Entry]:
    if not AppSettings(core.personal).get("search_projects"):
        return
    projects = {p.stable_id: p for p in core.projects.all()}
    labs = {i: core.projects.labs_of(i) for i in projects}
    for i, p in projects.items():
        subject = names.get(p.subject_id, "")
        yield Entry(PROJECT, p.title, " · ".join(x for x in (subject, STATES.get(p.status, "")) if x), i, "proyecto",
                    f"{p.description} {core.projects.details(i).short}")
        for lab, name in labs[i]:
            for circuit in core.projects.names(lab, name):
                yield Entry(CIRCUIT, circuit, f"Proyecto «{p.title}»", f"{i}|circuits", "circuito", name)
    for t in core.projects.tasks():
        if t.project_id in projects:
            yield Entry(PROJECT, t.title, f"Tarea de «{projects[t.project_id].title}»", f"{t.project_id}|tasks", "tarea", own=True)
    for f in core.projects.files():
        if f.project_id in projects:
            yield Entry(PROJECT, f.name, f"Archivo de «{projects[f.project_id].title}»", f"{f.project_id}|files|{f.id}", "archivo",
                        f"{f.caption} {' '.join(f.tags)}", own=True)


def _mistakes(core, _names: dict[str, str], _today: date) -> Iterable[Entry]:
    for m in core.error_notebook.all():
        yield Entry(MISTAKE, m.title or m.ask, f"{m.place} · {m.type}", f"mistake:{m.key}", "error", f"{m.ask} {m.concept} {m.subject}")


def _dates(core, names: dict[str, str], today: date) -> Iterable[Entry]:
    for items, kind in ((core.planning.all_tasks(), "actividad"), (core.personal.milestones(), "hito")):
        for x in items:
            title = getattr(x, "title", "") or getattr(x, "name", "")
            go = f"day:{x.day.isoformat()}" if x.day else f"{x.subject_id}|activities" if x.subject_id else "calendar"
            when = short_day(x.day, today) if x.day else "sin fecha"
            yield Entry(DATE, title, " · ".join(y for y in (names.get(x.subject_id, ""), when) if y), go, kind,
                        getattr(x, "description", ""))


def _people(core, names: dict[str, str], _today: date) -> Iterable[Entry]:
    for p in core.academic.all_professors():
        for i in core.academic.subjects_of_professor(p.stable_id):
            if i in names:
                yield Entry(PERSON, p.name, names[i], f"{i}|summary", "profesor", f"{p.email} {p.office}")
    for x in core.course_material.all_externals():
        if x.subject_id in names:
            yield Entry(PERSON, x.name, names[x.subject_id], f"{x.subject_id}|summary", "enlace", f"{x.kind} {x.provider}")


#: lo que hay guardado; cada una se lee al abrir la paleta, y si una falla las demás salen
SOURCES = (_subjects, _library, _projects, _mistakes, _dates, _people)


def calculators() -> list[Entry]:
    """Las del motor. La primera vez tarda: se pide en otro hilo."""
    from academic_core.domain.circuits.circuits.calculadoras import CALC
    from academic_core.domain.circuits.circuits.resolutor import calculadoras
    accents = {"analogico": "analógico", "opamp": "operacionales", "dc": "continua", "ac": "alterna", "rf": "alta frecuencia"}
    return [Entry(CALCULATOR, title, f"Calculadora · {accents.get(CALC[key].area, CALC[key].area)}", f"calculator:{key}",
                  "calculadora", f"{key} {inputs}") for key, title, inputs in calculadoras()]


def digital_calculators() -> list[Entry]:
    """Las de «Lógica digital», que tienen su propia pantalla."""
    from academic_core.application.logic_calcs import CALCS, group_of
    return [Entry(CALCULATOR, str(c.titulo), f"Calculadora · Lógica digital · {group_of(k)}", f"digital:{k}", "calculadora", k) for k, c in CALCS.items()]


def in_the_engine(query: str) -> list[Entry]:
    """Las funciones del motor que mejor encajan, tengan o no pantalla propia."""
    from academic_core.application import engine_run as E
    return [Entry(ENGINE, t["title"], f"{E.areas()[E.area_of(t['id'].partition(':')[0])]['text']} · {g['title']}", f"engine:{t['id']}", "cálculo") for g in E.search(query)[0] for t in g["tools"]][:ENGINE_SHOWN]


def inside_documents(core, query: str, limit: int = PER_GROUP) -> list[Entry]:
    """Donde aparece ``query`` dentro de los documentos, con su página si se sabe."""
    files = {}
    for f in core.library.files():
        files[f.resource_id] = (f, False)
        if f.meta.solution:
            files[f.meta.solution] = (f, True)
    subjects, written = subject_names(core), set(core.authoring_store.authored_ids())
    out = []
    for hit in core.unified_search.documents(query, limit * 3):
        if hit.ref in written:
            out.append(Entry(DOCUMENT, hit.title or "Sin título", f"Documentos — {' '.join(hit.snippet.split())}",
                             f"do:learn/documents|{hit.ref}", "dentro"))
            continue
        if hit.ref not in files:
            continue  # sin asignatura: aún no hay pantalla que lo abra
        f, solution = files[hit.ref]
        page = hit.page if hit.page and not solution else 0
        where = " · ".join(x for x in (subjects.get(f.subject_id, ""), "solución" if solution else "",
                                       f"página {hit.page}" if hit.page else "") if x)
        out.append(Entry(DOCUMENT, f.label, f"{where} — {' '.join(hit.snippet.split())}",
                         f"library:{f.subject_id}|{f.resource_id}" + (f"|{page}" if page else ""), "dentro"))
    return out[:limit]


# -- buscar ----------------------------------------------------------------------------------------
def score(entry: Entry, words: list[str]) -> int:
    """0 si falta alguna palabra; puntúa más al principio del título, luego de una palabra, luego dentro."""
    total = 0
    if entry.own and not any(w in entry.titled or w in fold(entry.words) for w in words):
        return 0
    for w in words:
        if w not in entry.folded:
            return 0
        t = entry.titled
        total += 6 if t.startswith(w) else 4 if f" {w}" in t else 3 if w in t else 1
    return total


def find(items: Iterable[Entry], query: str) -> list[Entry]:
    """Por grupos en el orden de ``GROUPS``, los mejores de cada uno."""
    words = fold(query).split()
    if not words:
        return []
    found: dict[str, dict[tuple, tuple[int, Entry]]] = {}
    for e in items:
        points = score(e, words)
        if points:
            found.setdefault(e.group, {}).setdefault((e.title, e.note, e.go), (points, e))
    return [e for group in GROUPS for _p, e in sorted(found.get(group, {}).values(), key=lambda x: -x[0])[:PER_GROUP_OF.get(group, PER_GROUP)]]


def start(items: Iterable[Entry], recents: Iterable[str]) -> list[tuple[str, Entry]]:
    """Sin escribir nada: lo último abierto que siga existiendo, las acciones y las áreas."""
    items = list(items)
    known = {}
    for e in items:
        known.setdefault(e.go, e)
    return ([(RECENT, known[go]) for go in recents if go in known][:RECENT_SHOWN]
            + [(ACTION, e) for e in items if e.group == ACTION]
            + [(PLACE, e) for e in items if e.group == PLACE and e.note == AREA])


def spans(text: str, query: str) -> list[tuple[str, bool]]:
    """``text`` en trozos, con lo que coincide marcado."""
    at = [i for i, c in enumerate(text) for _ in _fold_char(c)]
    folded, on = fold(text), [False] * len(text)
    for w in fold(query).split():
        i = folded.find(w)
        while i >= 0:
            for j in at[i:i + len(w)]:
                on[j] = True
            i = folded.find(w, i + len(w))
    out: list[tuple[str, bool]] = []
    for c, marked in zip(text, on):
        if out and out[-1][1] == marked:
            out[-1] = (out[-1][0] + c, marked)
        else:
            out.append((c, marked))
    return out
