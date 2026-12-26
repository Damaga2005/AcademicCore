# SPDX-License-Identifier: MIT
"""UI-3: lo que enseña el calendario (día, semana, mes y lista) y sus tarjetas laterales. Sin Qt."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from academic_core.application import subject_overview as so
from academic_core.domain.schedule import intervals_overlap

VIEWS = ("day", "week", "month", "list")
LIST_DAYS = 14
FIRST_HOUR, LAST_HOUR = 8, 20
SETTING_LAST_ICS = "calendar.last_ics"  # AAAA-MM-DD|n
GHOST = 0.45  # ancho de una columna donde solo hay clases que ese día no se dan


@dataclass
class Item:
    """Algo del calendario: una clase o una actividad."""
    id: str
    source: str     # class | task | exam | assignment | lab | project | project_task
    subject_id: str
    title: str      # clase: el tipo; actividad: su título
    label: str      # Teoría, Entrega…
    family: str     # clase | examen | entrega | tarea
    day: date
    start: str = ""
    end: str = ""
    room: str = ""
    day_type: str = ""
    state: str = "si"  # si | anulada | otro_tipo | hecha
    x: float = 0.0     # posición y ancho dentro del día, de 0 a 1
    width: float = 1.0
    clash: bool = False
    project_id: str = ""

    @property
    def real(self) -> bool:
        return self.state in ("si", "hecha")


def window(view: str, day: date) -> tuple[date, date]:
    """Primer y último día que se ven. El mes se ve por semanas completas."""
    if view == "day":
        return day, day
    if view == "list":
        return day, day + timedelta(days=LIST_DAYS - 1)
    if view == "week":
        first = day - timedelta(days=day.weekday())
        return first, first + timedelta(days=6)
    first = day.replace(day=1)
    last = (first + timedelta(days=31)).replace(day=1) - timedelta(days=1)
    return first - timedelta(days=first.weekday()), last + timedelta(days=6 - last.weekday())


def move(view: str, day: date, steps: int) -> date:
    if view == "month":
        month = day.year * 12 + day.month - 1 + steps
        return date(month // 12, month % 12 + 1, 1)
    return day + timedelta(days=steps * {"day": 1, "week": 7, "list": LIST_DAYS}[view])


def title(view: str, day: date) -> str:
    first, last = window(view, day)
    if view == "month":
        return f"{so.MONTH_NAMES[day.month - 1].capitalize()} {day.year}"
    if view == "day":
        return f"{so.WEEKDAYS[day.weekday()].capitalize()}, {day.day} de {so.MONTH_NAMES[day.month - 1]} de {day.year}"
    if view == "week":
        return f"{so.week_label(first)} {last.year}"
    return f"{so.short_day(first, first)} – {so.short_day(last, first)} {last.year}"


def items(core, first: date, last: date) -> list[Item]:
    out = [Item(s.ref, "class", s.series.subject_id, so.session_name(s.series.kind),
                so.session_name(s.series.kind), "clase", s.day, s.series.start, s.series.end,
                s.series.room, s.series.day_type, s.state)
           for s in core.school_calendar.sessions(first, last)]
    for a in so.dated(core, first, last):
        start, _dash, end = a.time.partition("–")
        out.append(Item(a.id, a.source, a.subject_id, a.title, a.label, a.family, a.day,
                        start if end else "", end or start, a.room,
                        project_id=a.project_id, state="si" if a.pending else "hecha"))
    return out


def lay_out(timed: list[Item]) -> None:
    """Reparte en columnas lo que coincide en un mismo día; ``clash`` si de verdad se solapa."""
    group: list[Item] = []
    ends = ""

    def close() -> None:
        columns: list[list[Item]] = []
        # las que no se dan, a la derecha
        for item in sorted(group, key=lambda i: (not i.real, i.start, i.end)):
            free = next((c for c in columns if all(
                not intervals_overlap(item.start, item.end, o.start, o.end) for o in c)), None)
            columns.append([item]) if free is None else free.append(item)
        weights = [1.0 if any(i.real for i in c) else GHOST for c in columns]
        at = 0.0
        for column, weight in zip(columns, weights):
            for item in column:
                item.x, item.width = at / sum(weights), weight / sum(weights)
                item.clash = item.state == "si" and any(
                    o is not item and o.state == "si" and intervals_overlap(item.start, item.end, o.start, o.end)
                    for o in group)
            at += weight

    for item in sorted(timed, key=lambda i: (i.start, i.end)):
        if group and item.start >= ends:
            close()
            group = []
        ends = max(ends, item.end) if group else item.end
        group.append(item)
    if group:
        close()


def clashes(found: list[Item]) -> int:
    """Parejas que coinciden."""
    timed = [i for i in found if i.start and i.state == "si"]
    return sum(a.day == b.day and intervals_overlap(a.start, a.end, b.start, b.end)
               for n, a in enumerate(timed) for b in timed[n + 1:])


def hours(found: list[Item]) -> tuple[int, int]:
    """De qué hora a qué hora se pinta: de 8 a 20, o más si algo se sale."""
    timed = [i for i in found if i.start]
    return (min([FIRST_HOUR, *(int(i.start[:2]) for i in timed)]),
            max([LAST_HOUR, *(int(i.end[:2]) + (i.end[3:] > "00") for i in timed)]))


def cancelled_text(info, here: list[Item]) -> str:
    """«Festivo · 2 clases anuladas»"""
    if not info.kind:
        return ""
    n = sum(i.state == "anulada" for i in here)
    name = {"festivo": "Festivo", "no_lectivo": "No lectivo", "examenes": "Exámenes"}[info.kind]
    return name + (f" · {n} clase{'' if n == 1 else 's'} anulada{'' if n == 1 else 's'}" if n else "")


# -- tarjetas ------------------------------------------------------------------------------

def current_terms(core) -> list:
    """Los periodos del curso más reciente (el que tiene la fecha o el nombre mayor)."""
    terms = core.academic.all_terms()
    if not terms:
        return []
    latest = max(terms, key=lambda t: (t.start or date.min, t.academic_year_id)).academic_year_id
    return sorted((t for t in terms if t.academic_year_id == latest), key=lambda t: t.index)


def term_cards(core, today: date) -> list[dict]:
    rows = core.series.all()
    subjects = {s.stable_id: s.term_id for s in core.academic.all_subjects()}
    out = []
    for t in current_terms(core):
        n = sum(subjects.get(r["subject_id"]) == t.stable_id for r in rows)
        a = b = 0
        if t.start and t.end:
            days = [d for d in core.school_calendar.days(t.start, t.end) if not d.kind]
            a, b = (sum(d.type == k for d in days) for k in ("A", "B"))
        over = t.end is not None and t.end < today
        out.append({"term": t, "classes": n, "a": a, "b": b, "over": over,
                    "note": ("Horario pendiente de añadir" if not n else
                             f"Horario de {n} clase{'' if n == 1 else 's'}" + (" · terminado" if over else ""))})
    return out


def gap(core, first: date, last: date) -> dict | None:
    """Si en esos días no hay clase porque un periodo acabó o aún no empieza."""
    terms = [t for t in current_terms(core) if t.start and t.end]
    if not terms or any(t.start <= last and first <= t.end for t in terms):
        return None
    before = [t for t in terms if t.end < first]
    after = [t for t in terms if t.start > last]
    if not after:
        return {"title": "Sin clases", "text": f"{before[-1].label} terminó el {_full(before[-1].end)}."}
    text = f"{before[-1].label} terminó el {_full(before[-1].end)}. " if before else ""
    return {"title": f"Sin clases hasta {after[0].label}",
            "text": f"{text}{after[0].label} empieza el {_full(after[0].start)}."}


def _full(day: date) -> str:
    return day.strftime("%d/%m/%Y")
