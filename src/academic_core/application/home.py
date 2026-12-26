# SPDX-License-Identifier: MIT
"""UI-2: lo que enseña Inicio: por dónde seguir, qué viene y qué se ha hecho hace poco. Sin Qt."""

from __future__ import annotations

import json
from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from academic_core.application import subject_overview as so
from academic_core.application.app_settings import AppSettings

SETTING_PROJECTS = "home.projects"  # {proyecto: cuándo se abrió}
KEPT = 8           # proyectos abiertos que se recuerdan
SOON = 7           # días del resumen
AHEAD = 365        # hasta dónde se busca lo pendiente
FREE_AHEAD = 14    # los días sin clase, solo los cercanos
UPCOMING_SHOWN = 7
LATE_SHOWN = 2
FREE_TITLES = {"festivo": "Festivo", "no_lectivo": "No lectivo", "examenes": "Exámenes"}
FREE_NOTES = {"festivo": "Festivo · sin clase", "no_lectivo": "Sin clases", "examenes": "Periodo de exámenes"}


@dataclass(frozen=True)
class Work:
    """Algo abierto o hecho hace poco."""
    key: str      # lo que entiende la navegación: subject:…, project:…, library:asignatura|archivo o una ruta
    kind: str     # subject | file | project | lab | document | result
    title: str
    where: str
    detail: str
    at: datetime


@dataclass(frozen=True)
class Upcoming:
    day: date
    last: date
    kind: str     # activity | festivo | no_lectivo | examenes
    title: str
    note: str
    subject_id: str = ""
    exam: bool = False


# -- saludo ----------------------------------------------------------------------------------

def greeting(hour: int, name: str = "") -> str:
    text = "Buenos días" if 5 <= hour < 13 else "Buenas tardes" if 13 <= hour < 21 else "Buenas noches"
    return f"{text}, {name}" if name else text


def name(core) -> str:
    return AppSettings(core.personal).get("name")


def set_name(core, text: str) -> None:
    """Vacío: sin nombre."""
    AppSettings(core.personal).set("name", text)


def pending(core, today: date) -> list[so.Activity]:
    """Lo pendiente con fecha. Un examen que ya pasó no está pendiente."""
    return [a for a in so.dated(core, today - timedelta(days=AHEAD), today + timedelta(days=AHEAD))
            if a.pending and (a.day >= today or a.family != "examen")]


def summary(todo: list[so.Activity], today: date) -> str:
    """«Domingo 6 de diciembre · 4 actividades en los próximos 7 días, 1 para mañana»"""
    head = f"{so.WEEKDAYS[today.weekday()].capitalize()} {today.day} de {so.MONTH_NAMES[today.month - 1]}"
    days = [(a.day - today).days for a in todo]
    soon = sum(0 <= n <= SOON for n in days)
    parts = [f"{soon} actividad{'' if soon == 1 else 'es'} en los próximos {SOON} días" if soon
             else f"nada en los próximos {SOON} días"]
    parts += [f"{n} para {word}" for word, n in (("hoy", days.count(0)), ("mañana", days.count(1))) if n]
    if late := sum(n < 0 for n in days):
        parts.append(f"{late} vencida{'' if late == 1 else 's'}")
    return f"{head} · {', '.join(parts)}"


# -- próximas --------------------------------------------------------------------------------

def free_days(core, today: date) -> list[Upcoming]:
    """Días sin clase cercanos; los seguidos con el mismo motivo, en una sola fila."""
    out: list[Upcoming] = []
    for info in core.school_calendar.days(today, today + timedelta(days=FREE_AHEAD)):
        if not info.kind:
            continue
        before = out[-1] if out else None
        if before and before.last == info.day - timedelta(days=1) and (before.kind, before.title) == (
                info.kind, info.title or FREE_TITLES[info.kind]):
            out[-1] = replace(before, last=info.day)
            continue
        out.append(Upcoming(info.day, info.day, info.kind, info.title or FREE_TITLES[info.kind], FREE_NOTES[info.kind]))
    ends = {(p.kind, p.title): p.last for p in core.school_calendar.periods()
            if p.first <= today + timedelta(days=FREE_AHEAD) < p.last}
    return [replace(u, last=max(u.last, ends.get((u.kind, u.title), u.last)))
            if u.last == today + timedelta(days=FREE_AHEAD) else u for u in out]


def upcoming(core, todo: list[so.Activity], today: date) -> list[Upcoming]:
    """Lo vencido más reciente y después lo que viene, con los días sin clase por medio."""
    names = {s.stable_id: s.name for s in core.academic.all_subjects()}
    rows = [Upcoming(a.day, a.day, "activity", a.title,
                     " · ".join(x for x in (names.get(a.subject_id, ""), a.label.lower() if a.subject_id in names
                                            else a.label, "vencida" if a.day < today else "") if x), a.subject_id, a.family == "examen") for a in todo]
    late = [r for r in rows if r.day < today][-LATE_SHOWN:]
    ahead = sorted([r for r in rows if r.day >= today] + free_days(core, today),
                   key=lambda r: (r.day, r.kind != "activity"))
    return late + ahead[:UPCOMING_SHOWN - len(late)]


def day_label(row: Upcoming, today: date) -> tuple[str, str]:
    """(texto, tono) de la etiqueta de fecha: «Mañana», «Mié 9», «14 ene»."""
    n = (row.day - today).days
    short = so.WEEKDAYS[row.day.weekday()][:3].capitalize()
    text = "Hoy" if n == 0 else "Mañana" if n == 1 else f"{short} {row.day.day}" if 0 < n < 14 else so.short_day(row.day, today)
    if row.kind != "activity":
        return text, "ok" if row.kind == "no_lectivo" else "bad"
    return text, "bad" if n <= 1 else "warn" if n <= 5 else "mute"


# -- lo último -------------------------------------------------------------------------------

def _at(iso: str) -> datetime | None:
    try:
        at = datetime.fromisoformat(iso)
    except (TypeError, ValueError):
        return None
    return at if at.tzinfo else at.replace(tzinfo=timezone.utc)


def _opened(core) -> dict[str, str]:
    try:
        found = json.loads(core.personal.setting(SETTING_PROJECTS) or "{}")
    except ValueError:
        return {}
    return {k: v for k, v in found.items() if isinstance(v, str)} if isinstance(found, dict) else {}


def project_opened(core, project_id: str, at: datetime | None = None) -> None:
    now = {**_opened(core), project_id: (at or datetime.now(timezone.utc)).isoformat()}
    newest = sorted(now.items(), key=lambda x: _at(x[1]) or datetime.min.replace(tzinfo=timezone.utc), reverse=True)
    core.personal.set_setting(SETTING_PROJECTS, json.dumps(dict(newest[:KEPT])))


def latest(core, labs: list[Work], today: date) -> list[Work]:
    """Todo lo abierto o hecho, lo más nuevo antes. ``labs`` lo da la interfaz, que es quien lo apunta."""
    subjects = {s.stable_id: s for s in core.academic.all_subjects()}
    out = [(w.at, w) for w in labs]

    def add(iso: str, *fields: str) -> None:
        if at := _at(iso):
            out.append((at, Work(*fields, at)))

    for r in core.search_history.list_recents():
        if r.kind == "asignatura" and (s := subjects.get(r.ref)):
            add(r.accessed, s.stable_id, "subject", s.name, "Asignatura",
                so.next_text(so.activities(core, s.stable_id), today))
    files: dict[str, list] = {}
    for f in core.library.files():
        files.setdefault(f.resource_id, []).append(f)
    for p in core.course_material.recent():
        if here := files.get(p.resource_id):  # en varias asignaturas: la primera
            f = here[0]
            add(p.last_opened, f"library:{f.subject_id}|{f.resource_id}", "file", f.title,
                subjects[f.subject_id].name if f.subject_id in subjects else "Biblioteca",
                f"página {p.last_page}" if (p.last_page or 1) > 1 else "Biblioteca")
    projects = {p.stable_id: p for p in core.projects.all()}
    for ref, iso in _opened(core).items():
        if p := projects.get(ref):
            due = core.projects.due(ref)
            subject = subjects.get(p.subject_id)
            add(iso, ref, "project", p.title, subject.name if subject else "Proyecto",
                f"entrega {so.when(due.date(), today)}" if due and due.date() >= today else "Proyecto")
    for r in core.assessment_repo.recent_results():
        add(r["evaluated_at"], "practice/sessions", "result", "Práctica" if r["title"] == "Practice" else r["title"],
            f"{so.num(Decimal(r['total_score']))} / {so.num(Decimal(r['max_possible']))}",
            subjects[r["subject_id"]].name if r["subject_id"] in subjects else "Practicar")
    for d in core.authoring_store.recent():
        if found := core.records.get(d["resource_id"]):
            add(d["updated_at"], f"do:learn/documents|{d['resource_id']}", "document", found.title or "Sin título", "Documentos", "")
    return [w for _at_, w in sorted(out, key=lambda x: x[0], reverse=True)]


def resumable(work: list[Work], count: int = 2) -> list[Work]:
    """Donde se puede seguir: un resultado ya está acabado."""
    return [w for w in work if w.kind != "result"][:count]


def errors_due(core, today: date) -> int:
    """0 también si en Ajustes se ha pedido no avisar."""
    if not AppSettings(core.personal).get("notify"):
        return 0
    return sum(m.review.is_due(today) for m in core.error_notebook.all())
