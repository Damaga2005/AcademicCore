# SPDX-License-Identifier: MIT
"""UI-6 · Plan para hoy: qué hacer con el tiempo que hay. Sin Qt.

Orden: lo que vence antes; lo fallado y los temas flojos; los repasos que tocan. Los minutos son
estimaciones fijas de esta app, no medidas. No es el plan adaptativo de F11, que elige preguntas de banco
de una sola asignatura.

Una tarea que ya no hace falta (el ejercicio se ha vuelto a hacer, la entrega está marcada como hecha) sale
sola como hecha: por eso se guarda lo que el plan ha ido enseñando durante el día.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date

from academic_core.application import home as H
from academic_core.application import subject_overview as so
from academic_core.application import topic_mastery as TM
from academic_core.application.exercise_catalogue import Exercise, ExerciseCatalogue
from academic_core.application.mock_exams import MockExams
from academic_core.domain import practice as P

AVAILABLE = ((30, "30 min"), (60, "1 h"), (120, "2 h"), (180, "3 h"))
DEADLINES = 14     # días hacia delante
LATE = 7           # días que sigue saliendo lo vencido
WORK_MINUTES, STUDY_MINUTES, TOPIC_MINUTES, REDO_MINUTES = 40, 30, 20, 10
SETTING_MINUTES, SETTING_OFF, SETTING_DAY = "plan.minutes", "plan.off", "plan.day"


@dataclass(frozen=True)
class Row:
    task: P.Task
    done: bool = False
    auto: bool = False  # hecha porque ya no hace falta


@dataclass(frozen=True)
class Day:
    rows: tuple[Row, ...]    # lo que cabe, con lo hecho
    extra: tuple[P.Task, ...]

    @property
    def minutes(self) -> int:
        return sum(r.task.minutes for r in self.rows)

    @property
    def done_minutes(self) -> int:
        return sum(r.task.minutes for r in self.rows if r.done)


class DailyPlan:
    def __init__(self, core, catalogue: ExerciseCatalogue, mocks: MockExams):
        self.core, self.catalogue, self.mocks = core, catalogue, mocks

    # -- ajustes ---------------------------------------------------------------------------------
    @property
    def minutes(self) -> int:
        text = self.core.personal.setting(SETTING_MINUTES) or ""
        return int(text) if text in {str(n) for n, _name in AVAILABLE} else 120

    def set_minutes(self, minutes: int) -> None:
        self.core.personal.set_setting(SETTING_MINUTES, str(minutes))

    def _json(self, key: str, empty):
        try:
            found = json.loads(self.core.personal.setting(key) or "null")
        except ValueError:
            return empty
        return found if isinstance(found, type(empty)) else empty

    @property
    def off(self) -> set[str]:
        return set(self._json(SETTING_OFF, []))

    def switch(self, subject_id: str, on: bool) -> None:
        now = self.off - {subject_id} if on else self.off | {subject_id}
        self.core.personal.set_setting(SETTING_OFF, json.dumps(sorted(now)))

    def subjects(self) -> list:
        return sorted((s for s in self.core.academic.all_subjects() if s.state == "cursando"), key=lambda s: so.norm(s.name))

    # -- tareas --------------------------------------------------------------------------------------
    def tasks(self, today: date) -> list[P.Task]:
        subjects = self.subjects()
        catalogue = {s.stable_id: self.catalogue.all(s.stable_id) for s in subjects}
        return [*self._deadlines(today, catalogue), *self._mistakes(today, catalogue),
                *(t for s in subjects for t in self._weak(s.stable_id, catalogue[s.stable_id])), *self._reviews(today, catalogue)]

    def _deadlines(self, today: date, catalogue: dict[str, list[Exercise]]) -> list[P.Task]:
        out, taken = [], set()
        for a in H.pending(self.core, today):
            days = (a.day - today).days
            if not -LATE <= days <= DEADLINES:
                continue
            reason = f"{a.label.lower()} {so.when(a.day, today)}"
            tone, order = "bad" if days <= 1 else "warn" if days <= 5 else "accent", (0, days)
            if a.family != "examen":
                out.append(P.Task(f"activity|{a.source}|{a.id}", a.subject_id, a.title, reason, tone, WORK_MINUTES, order,
                                  "Abrir proyecto" if a.project_id else "Ver en el calendario", a.project_id or "calendar"))
            elif e := self._from_exam(a.subject_id, today, catalogue.get(a.subject_id, []), taken):
                taken.add(e.key)
                out.append(P.Task(f"exercise|{e.key}", a.subject_id, f"{e.label}: {e.title}", reason, tone, e.minutes, order,
                                  "Hacer", f"exercise:{e.key}"))
            else:
                out.append(P.Task(f"study|{a.source}|{a.id}", a.subject_id, f"Repasar para {a.title}", reason, tone, STUDY_MINUTES,
                                  order, "Abrir apuntes" if a.subject_id else "Ver en el calendario",
                                  f"library:{a.subject_id}" if a.subject_id else "calendar"))
        return out

    def _from_exam(self, subject_id: str, today: date, exercises: list[Exercise], taken: set[str]) -> Exercise | None:
        """El primer apartado sin acertar de los exámenes que preparan ese."""
        coming = self.core.library.next_exam(subject_id, today) if subject_id else None
        for f in coming.files if coming else ():
            for e in exercises:
                if e.key not in taken and e.source.get("file") and e.source["file"].resource_id == f.resource_id \
                        and e.standing.result != P.OK:
                    return e
        return None

    def _mistakes(self, today: date, catalogue: dict[str, list[Exercise]]) -> list[P.Task]:
        """Los fallos que tocan hoy en el cuaderno, y los que se ha corregido el propio alumno."""
        exercises = {e.key: e for found in catalogue.values() for e in found}
        out: dict[str, P.Task] = {}
        noted = set()
        for m in self.core.error_notebook.all():
            key = m.key.rpartition("|")[0] if m.origin == "circuits" else m.key
            noted.add(key)
            if not m.review.is_due(today) or key in out:
                continue
            e = exercises.get(key)
            out[key] = P.Task(f"exercise|{key}", e.subject_id if e else m.subject_id, f"Repetir: {e.title if e else m.title or m.ask}",
                              "fallado", "warn", e.minutes if e else REDO_MINUTES, (1, 0, m.review.due.toordinal()),
                              "Hacer", f"exercise:{key}" if e else "errors")
        for key, e in exercises.items():
            if key not in noted and e.standing.result == P.FAILED:
                out[key] = P.Task(f"exercise|{key}", e.subject_id, f"Repetir: {e.title}", "fallado", "warn", e.minutes, (1, 0, 0),
                                  "Hacer", f"exercise:{key}")
        return list(out.values())

    def _weak(self, subject_id: str, exercises: list[Exercise]) -> list[P.Task]:
        out = []
        for r in TM.standings(self.catalogue, self.mocks, subject_id, exercises):
            left = any(e.topic == r.topic.id and e.standing.result != P.OK for e in exercises)
            if left and r.evidence.count >= P.ENOUGH and r.evidence.mean < P.WEAK:
                out.append(P.Task(f"topic|{r.topic.id}", subject_id, f"Practicar {r.topic.title}",
                                  f"tema flojo · {round(r.evidence.mean * 100)} %", "accent", TOPIC_MINUTES, (1, 1, r.evidence.mean),
                                  "Practicar", f"topic:{subject_id}|{r.topic.id}"))
        return out

    @staticmethod
    def _reviews(today: date, catalogue: dict[str, list[Exercise]]) -> list[P.Task]:
        return [P.Task(f"exercise|{e.key}", e.subject_id, f"Repaso: {e.title}", "toca repasar", "mute", e.minutes,
                       (2, (e.standing.due or today).toordinal()), "Hacer", f"exercise:{e.key}")
                for found in catalogue.values() for e in found if e.standing.state(today) == P.REVIEW]

    # -- el día ------------------------------------------------------------------------------------------
    def _stored(self, today: date) -> tuple[dict[str, P.Task], set[str]]:
        """Lo enseñado hoy y lo marcado como hecho."""
        found = self._json(SETTING_DAY, {})
        if found.get("day") != today.isoformat():
            return {}, set()
        try:
            shown = {t["key"]: P.Task(**{**t, "order": tuple(t["order"])}) for t in found["shown"]}
            return shown, set(found["done"])
        except (KeyError, TypeError):  # guardado por otra versión
            return {}, set()

    def _store(self, today: date, shown: dict[str, P.Task], done: set[str]) -> None:
        self.core.personal.set_setting(SETTING_DAY, json.dumps(
            {"day": today.isoformat(), "shown": [vars(t) for t in shown.values()], "done": sorted(done)}, ensure_ascii=False))

    def day(self, today: date) -> Day:
        now: dict[str, P.Task] = {}
        for t in self.tasks(today):
            now.setdefault(t.key, t)
        shown, done = self._stored(today)
        off = self.off
        gone = {k for k in shown if k not in now}
        finished = [Row(shown.get(k) or now[k], True, k in gone) for k in (*shown, *(k for k in now if k not in shown))
                    if (k in gone or k in done)]
        finished = [r for r in finished if r.task.subject_id not in off]
        used = sum(r.task.minutes for r in finished)
        inside, extra = P.fit((t for k, t in now.items() if k not in done and t.subject_id not in off), self.minutes - used)
        rows = sorted((*finished, *(Row(t) for t in inside)), key=lambda r: r.task.order)
        self._store(today, {**shown, **{t.key: t for t in inside}}, done)
        return Day(tuple(rows), tuple(extra))

    def finish(self, key: str, done: bool, today: date) -> None:
        shown, marked = self._stored(today)
        if key not in shown:  # de «si te sobra tiempo»
            shown = {**shown, **{t.key: t for t in self.tasks(today) if t.key == key}}
        self._store(today, shown, marked | {key} if done else marked - {key})
