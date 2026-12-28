# SPDX-License-Identifier: MIT
"""UI-4: lo que enseñan la portada de asignaturas y la ficha de cada una.

Solo lee y ordena; las notas las calcula ``domain/evaluation.py`` y la media y el avance
``domain/career.py``. ``core`` es la ``AcademicApp``. Sin Qt.
"""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass, replace
from datetime import date, timedelta
from decimal import ROUND_CEILING, ROUND_HALF_UP, Decimal
from fractions import Fraction

from academic_core.domain import evaluation as EV
from academic_core.domain.entities import EXAM_TASK_TYPES

STATES = {"superada": "Superada", "cursando": "Cursando", "pendiente": "Pendiente",
          "no_superada": "Suspendida", "no_elegida": "No elegida"}
KINDS = {"obligatoria": "Obligatoria", "optativa": "Optativa", "tfg": "TFG", "tfm": "TFM",
         "otra": "Otra"}
#: orden al ordenar por estado, como la maqueta
_STATE_ORDER = ("cursando", "pendiente", "no_superada", "superada", "no_elegida")
_CHOSEN = ("superada", "cursando", "no_superada")
GROUPS = {"curso": "Por curso", "tipo": "Por tipo", "estado": "Por estado", "ects": "Por créditos",
          "none": "Sin agrupar"}
SORTS = {"plan": "Orden del plan", "nombre": "A–Z", "ects": "Créditos", "nota": "Nota",
         "estado": "Estado"}
WEEKDAYS = ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")
MONTHS = ("ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic")
MONTH_NAMES = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
               "septiembre", "octubre", "noviembre", "diciembre")


SESSION_KINDS = {"teoria": "Teoría", "problemas": "Problemas", "laboratorio": "Laboratorio",
                 "seminario": "Seminario", "otro": "Clase"}


def session_name(kind: str) -> str:
    return SESSION_KINDS.get(kind, kind.capitalize())


def norm(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", text)
                   if not unicodedata.combining(c)).casefold()


# -- textos --------------------------------------------------------------------------------

def num(value, places: int = 2, rounding=ROUND_HALF_UP) -> str:
    """``7,2``; ``—`` si no hay. Quita los ceros de cola."""
    if value is None:
        return "—"
    exact = Fraction(value)
    d = (Decimal(exact.numerator) / Decimal(exact.denominator)).quantize(
        Decimal(1).scaleb(-places), rounding)
    text = format(d, "f")
    return (text.rstrip("0").rstrip(".") if "." in text else text).replace(".", ",")


def short_day(day: date, today: date) -> str:
    year = f" {day.year}" if abs((day - today).days) > 300 else ""
    return f"{day.day} {MONTHS[day.month - 1]}{year}"


def when(day: date, today: date) -> str:
    """«mañana», «el jueves», «en 9 días», «hace 3 días»."""
    n = (day - today).days
    if n in (-1, 0, 1):
        return ("ayer", "hoy", "mañana")[n + 1]
    if n < 0:
        return f"hace {-n} días"
    return f"el {WEEKDAYS[day.weekday()]}" if n < 7 else f"en {n} días"


def week_label(monday: date) -> str:
    end = monday + timedelta(days=6)
    first = "" if monday.month == end.month else f" {MONTH_NAMES[monday.month - 1]}"
    return f"{monday.day}{first} – {end.day} {MONTH_NAMES[end.month - 1]}"


def week_distance(monday: date, today: date) -> str:
    n = (monday - (today - timedelta(days=today.weekday()))).days // 7
    if n in (-1, 0, 1):
        return ("semana pasada", "esta semana", "semana que viene")[n + 1]
    return f"dentro de {n} semanas" if n > 0 else f"hace {-n} semanas"


# -- plan ----------------------------------------------------------------------------------

@dataclass(frozen=True)
class Row:
    id: str
    code: str
    name: str
    course: int       # 0 = sin indicar
    quarter: int      # Q del plan: 1..; 0 si no se puede saber
    ects: Decimal
    kind: str
    state: str
    grade: Decimal | None

    @property
    def optional(self) -> bool:
        return self.kind == "optativa"


def quarter_of(course: int, term) -> int:
    """Q3 = primer cuatrimestre de 2.º. Solo con curso y un periodo que parta el año en dos."""
    if course > 0 and term and term.kind in ("cuatrimestre", "semestre") and term.index in (1, 2):
        return 2 * (course - 1) + term.index
    return 0


def rows(core) -> list[Row]:
    terms = {t.stable_id: t for t in core.academic.all_terms()}
    subjects = core.academic.all_subjects()
    results = core.evaluation.evaluate_all(subjects)
    return [Row(s.stable_id, s.code, s.name, s.course, quarter_of(s.course, terms.get(s.term_id)),
                Decimal(str(s.credits)), s.kind, s.state,
                results[s.stable_id].grade)
            for s in subjects]


FACETS = {
    "state": ("Estado", lambda r: r.state, STATES.get, tuple(STATES).index),
    "kind": ("Tipo", lambda r: r.kind, KINDS.get, tuple(KINDS).index),
    "course": ("Curso", lambda r: r.course, lambda v: f"{v}.º" if v else "Sin curso", lambda v: v or 99),
    "quarter": ("Cuatrimestre", lambda r: r.quarter, lambda v: f"Q{v}" if v else "Sin indicar",
                lambda v: v or 99),
    "ects": ("Créditos", lambda r: str(r.ects), lambda v: f"{num(Decimal(v))} ECTS", Decimal),
}


def facets(all_rows: list[Row], chosen: dict[str, set]) -> list[dict]:
    """Los filtros con las opciones que existen y cuántas asignaturas tiene cada una."""
    out = []
    for key, (title, value, label, order) in FACETS.items():
        values = [value(r) for r in all_rows]
        on = chosen.get(key, set())
        options = [{"value": v, "label": label(v), "count": values.count(v), "on": v in on}
                   for v in sorted(set(values), key=order)]
        out.append({"key": key, "title": title, "options": options,
                    "summary": ", ".join(o["label"] for o in options if o["on"])})
    return out


def select(all_rows: list[Row], chosen: dict[str, set], text: str = "", sort: str = "plan") -> list[Row]:
    words = norm(text).split()
    kept = [r for r in all_rows
            if all(not on or FACETS[key][1](r) in on for key, on in chosen.items())
            and all(w in norm(f"{r.name} {r.code}") for w in words)]
    keys = {
        "plan": lambda r: (r.course or 99, r.quarter or 99, r.optional, norm(r.name)),
        "nombre": lambda r: norm(r.name),
        "ects": lambda r: (-r.ects, r.quarter or 99, norm(r.name)),
        "nota": lambda r: (r.grade is None, -(r.grade or 0), norm(r.name)),
        "estado": lambda r: (_STATE_ORDER.index(r.state), r.quarter or 99, norm(r.name)),
    }
    return sorted(kept, key=keys[sort])


def _credits(items) -> Decimal:
    return sum((r.ects for r in items), Decimal(0))


def _plural(n: int, one: str, many: str) -> str:
    return f"{n} {one if n == 1 else many}"


def _course_note(members: list[Row]) -> str:
    """Sin contar optativas, como la maqueta."""
    core = [r for r in members if not r.optional]
    if not core:
        return ""
    done, current = [r for r in core if r.state == "superada"], [r for r in core if r.state == "cursando"]
    if len(done) == len(core):
        return "completado"
    return (f"{num(_credits(done))}/{num(_credits(core))} ECTS superados"
            + (f" · {len(current)} en curso" if current else ""))


def _column(title: str, note: str, members: list[Row], open_options: bool) -> dict:
    options = [r for r in members if r.optional]
    chosen = sum(r.state in _CHOSEN for r in options)
    label = _plural(len(options), "optativa ofertada", "optativas ofertadas") if options else ""
    if chosen:
        label += " · " + _plural(chosen, "elegida", "elegidas")
    return {"title": title, "note": note, "rows": [r for r in members if not r.optional],
            "options": options, "optionsLabel": label, "open": open_options}


def board(all_rows: list[Row], shown: list[Row], group: str = "curso",
          open_options: bool = False) -> list[dict]:
    """Secciones con sus columnas de asignaturas."""
    if group == "curso":
        out = []
        for course in sorted({r.course for r in shown}, key=lambda c: c or 99):
            mine = [r for r in shown if r.course == course]
            columns = []
            if any(r.quarter for r in mine):
                columns = [_column(f"Q{q}", "otoño" if q % 2 else "primavera",
                                   [r for r in mine if r.quarter == q], open_options)
                           for q in (2 * course - 1, 2 * course)]
            if rest := [r for r in mine if not r.quarter]:
                columns.append(_column("Sin cuatrimestre" if columns else "", "", rest, open_options))
            out.append({"title": f"{course}.º curso" if course else "Sin curso indicado",
                        "note": _course_note([r for r in all_rows if r.course == course]),
                        "columns": columns})
        return out
    value, label = {
        "tipo": FACETS["kind"][1:3], "estado": FACETS["state"][1:3], "ects": FACETS["ects"][1:3],
        "none": (lambda r: "", lambda v: "Todas")}[group]
    out = []
    for v in dict.fromkeys(value(r) for r in shown):
        mine = [r for r in shown if value(r) == v]
        half = (len(mine) + 1) // 2
        out.append({"title": label(v),
                    "note": f"{_plural(len(mine), 'asignatura', 'asignaturas')} · {num(_credits(mine))} ECTS",
                    "columns": [{"title": "", "note": "", "rows": part, "options": [],
                                 "optionsLabel": "", "open": False}
                                for part in (mine[:half], mine[half:]) if part]})
    return out


def summary(core, all_rows: list[Row]) -> dict:
    """La barra de avance. ``total`` es ``None`` hasta que el alumno indica los ECTS del título."""
    career = core.career.career()
    progress = career.progress
    done = _credits(r for r in all_rows if r.state == "superada")
    return {"done": done, "current": _credits(r for r in all_rows if r.state == "cursando"),
            "total": progress.total_credits if progress else None,
            "percent": progress.percent if progress else None,
            "optional_done": _credits(r for r in all_rows if r.optional and r.state == "superada"),
            "optional_total": progress.elective.total if progress else None,
            "mean": career.averages.weighted_by_credits}


# -- actividades ---------------------------------------------------------------------------

TASK_LABELS = {"examen": "Examen", "examen_parcial": "Parcial", "examen_final": "Examen final",
               "recuperacion": "Recuperación", "entrega": "Entrega", "tarea_general": "Tarea",
               "tutoria": "Tutoría", "evento": "Evento"}
_STATUS = {"planned": ("Pendiente", "warn"), "draft": ("Pendiente", "warn"), "active": ("Pendiente", "warn"),
           "submitted": ("Entregada", "accent"), "graded": ("Corregida", "ok"),
           "cancelled": ("Anulada", "mute"), "archived": ("Archivada", "mute"),
           "pendiente": ("Pendiente", "warn"), "hecha": ("Hecha", "ok"), "cancelada": ("Anulada", "mute")}


@dataclass(frozen=True)
class Activity:
    id: str
    source: str       # task | exam | assignment | lab | project | project_task
    family: str       # examen | entrega | tarea: el color
    label: str
    title: str
    day: date | None
    time: str
    room: str
    status: str
    weight: Decimal | None = None
    score: str = ""
    subject_id: str = ""
    project_id: str = ""

    @property
    def pending(self) -> bool:
        return _STATUS[self.status][0] == "Pendiente"

    def state(self, today: date) -> tuple[str, str]:
        if self.pending and self.day and self.day < today:
            return ("Ya pasó", "mute") if self.family == "examen" else ("Vencida", "bad")
        return _STATUS[self.status]


def task_activity(t) -> Activity:
    family = "examen" if t.kind in EXAM_TASK_TYPES else "entrega" if t.kind == "entrega" else "tarea"
    return Activity(t.stable_id, "task", family, TASK_LABELS[t.kind], t.title, t.day,
                    f"{t.start}–{t.end}" if t.start else t.end, t.room or t.location, t.state,
                    subject_id=t.subject_id)


def activities(core, subject_id: str) -> list[Activity]:
    """Todo lo que tiene fecha o nota en la asignatura, venga de donde venga; lo pendiente antes."""
    pl = core.planning
    found = {
        "tasks": pl.tasks_of(subject_id),
        "exams": pl.exams_of(subject_id),
        "assignments": pl.assignments_of(subject_id),
        "projects": pl.projects_of(subject_id),
        "labs": pl.labs_of(subject_id),
    }
    out = [task_activity(t) for t in found["tasks"]]
    for e in found["exams"]:
        out.append(Activity(e.stable_id, "exam", "examen", "Examen", e.title, e.day, "", "", e.status,
                            Decimal(e.weight) if e.weight else None, e.score or "", subject_id))
    for key, family, label in (("assignments", "entrega", "Entrega"), ("projects", "tarea", "Proyecto"),
                               ("labs", "entrega", "Laboratorio")):
        for x in found[key]:
            due = [d.due for d in core.planning.deadlines_of(x.stable_id)]
            weight = getattr(x, "weight", None)
            out.append(Activity(
                x.stable_id, key[:-1], family, label, x.title,
                getattr(x, "day", None) or (min(due).date() if due else None),
                min(due).strftime("%H:%M") if due and min(due).time().hour else "", "", x.status,
                Decimal(weight) if weight else None, getattr(x, "score", None) or "", subject_id,
                x.stable_id if key == "projects" else ""))
    live = {p.stable_id: p for p in found["projects"] if p.status not in ("cancelled", "archived")}
    if live:
        out += [Activity(str(t.id), "project_task", "tarea", "Tarea de proyecto", t.title, t.day, "", "",
                         "hecha" if t.state == "done" else "pendiente", subject_id=subject_id,
                         project_id=t.project_id)
                for t in core.projects.tasks() if t.day and t.project_id in live]
    return sorted(out, key=lambda a: (not a.pending, a.day is None,
                                      (a.day.toordinal() if a.pending else -a.day.toordinal()) if a.day else 0,
                                      a.time, norm(a.title)))


def dated(core, start: date, end: date) -> list[Activity]:
    """Las actividades con fecha entre esos días, de todas las asignaturas y de ninguna."""
    other = core.planning.subjects_with_activities()
    out = [task_activity(t) for t in core.planning.all_tasks() if t.subject_id not in other]
    for subject_id in other:
        out += activities(core, subject_id)
    return sorted((a for a in out if a.day and start <= a.day <= end),
                  key=lambda a: (a.day, a.time, norm(a.title)))


def next_text(items: list[Activity], today: date) -> str:
    """«Entrega el jueves»; «» si no hay nada pendiente con fecha."""
    pending = [a for a in items if a.pending and a.day]
    dated = [a for a in pending if a.day >= today]
    if late := [a for a in pending if a.day < today and a.family != "examen"]:
        return (f"{late[0].label} sin entregar" if late[0].family == "entrega" and len(late) == 1
                else _plural(len(late), "actividad vencida", "actividades vencidas"))
    return f"{dated[0].label} {when(dated[0].day, today)}" if dated else ""


# -- temario -------------------------------------------------------------------------------

def topics(core, subject_id: str) -> list[dict]:
    """Los temas con lo que el alumno dice que llevan (``""`` si no lo ha dicho)."""
    rated = {norm(c.name.strip()): c.state for c in core.personal.concepts(subject_id)}
    found = sorted(core.academic.topics_of(subject_id),
                   key=lambda t: (0, int(t.index), "") if t.index.isdigit() else (1, 0, t.index))
    return [{"id": t.stable_id, "title": t.title, "description": t.description,
             "state": rated.get(norm(t.title.strip()), "")} for t in found]


# -- notas ---------------------------------------------------------------------------------

def grades(core, subject_id: str, scheme_id: str = "", target: Decimal = EV.PASS_MARK) -> dict | None:
    """Tabla de partes y posición de un esquema (el que se aplica, si no se dice cuál)."""
    result = core.evaluation.evaluate(subject_id)
    schemes = core.evaluation.schemes(subject_id)
    if not schemes:
        return None
    scheme = next((s for s in schemes if s.stable_id == (scheme_id or result.applied_scheme_id)), schemes[0])
    shares = {x.component.stable_id: x.share for x in EV.leaves(scheme)}
    at = EV.standing(scheme, target)
    parts = []
    for item in sorted((*scheme.components, *scheme.blocks), key=lambda i: (i.order, i.stable_id)):
        members = item.members() if isinstance(item, EV.AssessmentBlock) else [item]
        share = sum((shares.get(m.stable_id, Fraction(0)) for m in members), Fraction(0))
        marked = [m for m in members if m.score is not None]
        seen = sum((shares.get(m.stable_id, Fraction(0)) for m in marked), Fraction(0))
        got = sum((shares.get(m.stable_id, Fraction(0)) * Fraction(m.score) for m in marked), Fraction(0))
        parts.append({"id": item.stable_id, "name": item.name, "weight": item.weight,
                      "block": isinstance(item, EV.AssessmentBlock), "members": members,
                      "progress": seen / share if share else Fraction(0),
                      "mean": got / seen if seen else None,
                      "points": got if marked else None, "max": share * 10})
    return {"scheme": scheme, "schemes": schemes, "applied": result.applied_scheme_id,
            "parts": parts, "standing": at, "weights": sum((p["weight"] for p in parts), Decimal(0)),
            "below": [c.name for c in scheme.all_components() if c.below_minimum()],
            "minimums": [(c.name, c.min_grade) for c in scheme.all_components()
                         if c.min_grade is not None and c.score is None],
            "final": result.grade if core.academic.get_subject(subject_id).final_grade else None}


def needed_text(at: EV.Standing) -> tuple[str, str]:
    """(cifra, explicación) de lo que hace falta en lo que queda. Se redondea hacia arriba."""
    goal = num(at.target)
    if at.required is None:
        return ("✓", f"llegas al {goal}") if at.obtained >= at.target else ("—", "no queda nada por evaluar")
    if at.required <= 0:
        return "✓", f"ya llegas al {goal}"
    if at.required > 10:
        return "—", f"no se llega al {goal} ni con un 10"
    return num(at.required, 1, ROUND_CEILING), "de media en lo pendiente"


GOALS = (("Aprobado", 5), ("Notable", 7), ("Sobresaliente", 9), ("Diez", 10))


def goals(scheme) -> list[dict]:
    """Lo que hace falta en lo que queda para cada nota."""
    out = []
    for name, mark in GOALS:
        figure, note = needed_text(EV.standing(scheme, Decimal(mark)))
        out.append({"name": name, "mark": mark, "needed": figure, "note": note, "reachable": figure != "—"})
    return out


def suppose(scheme, marks: dict[str, Decimal]) -> dict | None:
    """¿Y si en lo que queda saco…? Con las notas supuestas ``{prueba: nota}``, sin guardar nada."""
    here = {c.stable_id for c in scheme.all_components() if c.score is None}
    marks = {k: v for k, v in marks.items() if k in here}
    if not marks:
        return None

    def with_mark(c):
        return replace(c, score=marks.get(c.stable_id, c.score))
    tried = replace(scheme, components=[with_mark(c) for c in scheme.components],
                    blocks=[replace(b, components=[with_mark(c) for c in b.components]) for b in scheme.blocks])
    at = EV.standing(tried)
    low = [f"{c.name} pide al menos un {num(c.min_grade)}" for c in tried.all_components() if c.below_minimum()]
    if at.pending == 0:
        enough = Decimal(num(at.obtained).replace(",", ".")) >= at.target       # con dos decimales, como la nota final
        passed = enough and not low
        text = f"Te quedaría un {num(at.obtained)}: " + (
            "aprobarías" if passed else "suspenderías" if not enough
            else "no aprobarías, por la nota mínima")
    else:
        figure, note = needed_text(at)
        text = f"Llevarías {num(at.obtained)} de {num(at.evaluated)} evaluados; " + (
            f"para el 5, un {figure} de media en lo demás" if note.startswith("de media") else note)
        passed = figure != "—" and not low
    return {"text": text + ".", "low": [x + "." for x in low], "good": passed}


# -- semana --------------------------------------------------------------------------------

def week(core, subject_id: str, monday: date) -> list[dict]:
    """Los siete días con las clases (también las que no se dan) y las actividades de la asignatura."""
    sunday = monday + timedelta(days=6)
    days = [{"day": i.day, "info": i, "events": []} for i in core.school_calendar.days(monday, sunday)]
    for x in core.school_calendar.sessions(monday, sunday, {subject_id}):
        why = {"si": "", "anulada": days[(x.day - monday).days]["info"].title,
               "otro_tipo": f"solo días {x.series.day_type}"}[x.state]
        days[(x.day - monday).days]["events"].append(
            {"family": "clase", "title": session_name(x.series.kind),
             "time": f"{x.series.start}–{x.series.end}", "room": why or x.series.room, "done": bool(why)})
    for a in activities(core, subject_id):
        if a.day and monday <= a.day <= sunday:
            days[(a.day - monday).days]["events"].append(
                {"family": a.family, "title": f"{a.label} · {a.title}", "time": a.time, "room": a.room,
                 "done": not a.pending})
    for d in days:
        d["events"].sort(key=lambda e: (e["time"] == "", e["time"], e["title"]))
    return days


# -- horas de estudio y fórmula de nota con máx/mín ----------------------------------------

def study_hours(core, subject_id: str) -> list[dict]:
    """Registros de horas de estudio de una asignatura."""
    import json

    raw = core.personal.setting(f"subjects.study_hours.{subject_id}", "[]")
    try:
        items = json.loads(raw)
    except json.JSONDecodeError:
        return []
    return items if isinstance(items, list) else []


def total_study_hours(core, subject_id: str) -> Decimal:
    return sum((Decimal(str(x.get("hours", "0"))) for x in study_hours(core, subject_id)), Decimal(0))


def log_study_hours(core, subject_id: str, hours: Decimal | str | int, note: str = "", day: date | None = None) -> dict:
    """Registra una sesión de horas de estudio (> 0) para ``subject_id``."""
    import hashlib
    import json

    val = EV.to_decimal(str(hours).replace(",", "."), "horas", low=0, high=24)
    if val is None or val <= 0:
        raise ValueError("Las horas de estudio deben ser mayores que cero")
    when_iso = (day or date.today()).isoformat()
    items = study_hours(core, subject_id)
    entry_id = hashlib.sha256(f"{subject_id}|{when_iso}|{val}|{note}|{len(items)}".encode("utf-8")).hexdigest()[:12]
    entry = {"id": entry_id, "date": when_iso, "hours": format(val.normalize(), "f"), "note": str(note or "").strip()}
    items.append(entry)
    core.personal.set_setting(f"subjects.study_hours.{subject_id}", json.dumps(items, ensure_ascii=False))
    return entry


def delete_study_log(core, subject_id: str, entry_id: str) -> bool:
    import json

    items = study_hours(core, subject_id)
    kept = [x for x in items if x.get("id") != entry_id]
    if len(kept) == len(items):
        return False
    core.personal.set_setting(f"subjects.study_hours.{subject_id}", json.dumps(kept, ensure_ascii=False))
    return True


def grade_formula(core, subject_id: str) -> str:
    return core.personal.setting(f"subjects.grade_formula.{subject_id}", "")


def set_grade_formula(core, subject_id: str, formula: str) -> None:
    clean = str(formula or "").strip()
    if clean:
        # Validar sintaxis (sin exigir valores todavía) comprobando AST mediante evaluate_grade_formula con 0
        import ast

        test = clean.replace("máx(", "max(").replace("mín(", "min(").replace("MÁX(", "max(").replace("MÍN(", "min(")
        tree = ast.parse(test, mode="eval")
        names = {n.id: Decimal("5") for n in ast.walk(tree) if isinstance(n, ast.Name) and n.id.lower() not in ("max", "min")}
        EV.evaluate_grade_formula(clean, names)
    core.personal.set_setting(f"subjects.grade_formula.{subject_id}", clean)


def compute_grade_formula(core, subject_id: str, scores: dict[str, Decimal]) -> Decimal | None:
    f = grade_formula(core, subject_id)
    return EV.evaluate_grade_formula(f, scores) if f else None
