# SPDX-License-Identifier: MIT
"""UI-16: puente del cuaderno de errores (``notebook`` en QML).

Los fallos, el estado y la corrección son de ``application/error_notebook.py``; aquí solo se
filtran, se cuentan y se ponen en textos.
"""

from __future__ import annotations

import json
from collections import Counter
from datetime import date
from pathlib import Path

from PySide6.QtCore import Property, QObject, Signal, Slot
from PySide6.QtWidgets import QFileDialog

from academic_core.application import error_notebook as EN
from academic_core.application import subject_overview as so
from academic_core.application.exercise_circuit import figure
from academic_core.domain import error_notebook as N

from . import exercise_figure
from .save_file import save
from .qml_subjects import DataBridge

STATES = {N.OPEN: ("Abierto", "bad"), N.REVIEW: ("Repasando", "warn"), N.DONE: ("Superado", "ok")}
FILTERS = (("due", "Para hoy"), ("all", "Todos"), (N.OPEN, "Abiertos"), (N.REVIEW, "Repasando"), (N.DONE, "Superados"))
OPEN_AT = {EN.PRACTICE: ("practice/exercises", "Abrir el ejercicio"), EN.LIBRARY: ("learn/library", "Abrir el examen"), EN.CIRCUITS: ("engineering/circuits", "Abrir Circuitos"),
           EN.DIGITAL: ("engineering/digital-logic", "Abrir Lógica digital"), EN.AERO: ("engineering/aerospace", "Abrir Aeroespacial"),
           EN.SOLVER: ("engineering/circuits", "Abrir en Resolver"), EN.MATH: ("learn/math", "Abrir en la calculadora"),
           EN.PHYSICS: ("learn/physics", "Abrir en la calculadora"), EN.SIGNALS: ("engineering/signals-drill", "Abrir los ejercicios")}
SHORT_OPTIONS = 48  # letras en total: hasta ahí las opciones caben en una fila


def hits_text(n: int, total: int) -> str:
    return f"{n} acierto{'' if n == 1 else 's'} de {total}"


class ErrorsBridge(DataBridge):
    changed = Signal()

    def __init__(self, nav, parent: QObject | None = None) -> None:
        super().__init__(nav.core, parent)
        self.nav = nav
        self._all: list[EN.Mistake] = []
        self._state, self._subject, self._type = "due", "", ""
        self._key = ""
        self._answers: dict[str, dict] = {}
        self._results: dict[str, EN.Checked] = {}
        self._old = 0
        self._covered = False
        self._extra: dict = {}  # lo del fallo elegido que cuesta calcular
        nav.asked.connect(self._asked)
        nav.mistakeRequested.connect(self.showMistake)

    def _asked(self, where: str, _what: str) -> None:
        if where == "errors":
            self.reviewToday()

    @Slot(str)
    def showMistake(self, key: str) -> None:
        """Uno concreto, desde la búsqueda."""
        self._filter(_state="all", _subject="", _type="")
        if any(m.key == key for m in self._all):
            self.open(key)

    @property
    def service(self) -> EN.ErrorNotebookService:
        return self.core.error_notebook

    @property
    def rule(self) -> N.Rule:
        return self.service.rule

    @Slot()
    def load(self) -> None:
        """Al entrar: empieza sin respuestas a medias."""
        self._answers, self._results = {}, {}
        self.refresh()

    @Slot()
    def refresh(self) -> None:
        if self.core is None:
            return
        try:
            self._all = self.service.all()
            self._old = self.service.without_answer()
        except Exception as exc:  # frontera con la interfaz
            self._all = []
            self._show(exc)
        for name in ("_subject", "_type"):  # lo que ya no está no puede dejar la lista vacía
            if getattr(self, name) and getattr(self, name) not in {self._facet(name, m) for m in self._all}:
                setattr(self, name, "")
        self._pick()
        self.changed.emit()

    @staticmethod
    def _facet(name: str, m: EN.Mistake) -> str:
        return m.subject_id if name == "_subject" else m.type

    # -- lista ----------------------------------------------------------------------------------
    def _matches(self, m: EN.Mistake) -> bool:
        return (self._state == "all" or (m.review.is_due(self.today()) if self._state == "due" else m.review.state == self._state)) \
            and self._subject in ("", m.subject_id) and self._type in ("", m.type)

    def _shown(self) -> list[EN.Mistake]:
        """Los del filtro y el que se está mirando: al acertarlo no desaparece de golpe."""
        return [m for m in self._all if self._matches(m) or (m.key == self._key and m.key in self._results)]

    def _pick(self) -> None:
        shown = [m.key for m in self._shown()]
        if self._key not in shown:
            self._key = next((k for g in self._groups() for k in g[1]), "")
        self._load_extra()

    def _load_extra(self) -> None:
        m = self._now()
        if m is None or self._extra.get("key") != m.key:
            self._extra = {}
            if m is not None:
                project, name = self.service.project_of(m)
                self._extra = {"key": m.key, "method": self.service.method(m), "project": project, "projectName": name}

    def _groups(self) -> list[tuple[str, list[str]]]:
        groups: dict[str, list[str]] = {}
        for m in self._shown():
            groups.setdefault(m.concept, []).append(m.key)
        return list(groups.items())

    def _now(self) -> EN.Mistake | None:
        return next((m for m in self._all if m.key == self._key), None)

    @Property("QVariantList", notify=changed)
    def groups(self) -> list[dict]:
        by_key = {m.key: m for m in self._all}
        return [{"name": name, "rows": [self._row(by_key[k]) for k in keys]} for name, keys in self._groups()]

    def _row(self, m: EN.Mistake) -> dict:
        label, tone = STATES[m.review.state]
        return {"key": m.key, "ask": " ".join((m.title or m.ask).split()), "place": f"{m.place} · {so.short_day(m.day, self.today())}",
                "state": label, "tone": tone, "type": m.type, "active": m.key == self._key}

    @Property(int, notify=changed)
    def total(self) -> int:
        return len(self._all)

    @Property(str, notify=changed)
    def shownText(self) -> str:
        return f"{len(self._shown())} de {len(self._all)}"

    @Property(int, notify=changed)
    def due(self) -> int:
        return sum(m.review.is_due(self.today()) for m in self._all)

    @Property(str, notify=changed)
    def oldText(self) -> str:
        if not self._old:
            return ""
        one = self._old == 1
        return (f"{self._old} ejercicio{'' if one else 's'} de Circuitos o Lógica digital que corregiste antes de que existiera "
                f"este cuaderno {'tiene' if one else 'tienen'} fallos que no se pueden enseñar: la app no guardaba tu respuesta.")

    @Property("QVariantList", notify=changed)
    def figures(self) -> list[dict]:
        count = Counter(m.review.state for m in self._all)
        hits = self.rule.hits if self.core is not None else N.Rule().hits
        return [{"label": "Para hoy", "value": str(self.due), "note": "abiertos y repasos que tocan"},
                {"label": "Abiertos", "value": str(count[N.OPEN]), "note": "sin acertar todavía"},
                {"label": "Repasando", "value": str(count[N.REVIEW]), "note": hits_text(1, hits) if hits == 2 else "con algún acierto"},
                {"label": "Superados", "value": str(count[N.DONE]),
                 "note": f"{hits} aciertos en días distintos" if hits > 1 else "con un acierto"}]

    def _tally(self, name: str) -> list[dict]:
        count = Counter(getattr(m, name) for m in self._all if m.review.state != N.DONE)
        most = max(count.values(), default=1)
        return [{"name": k, "count": n, "share": n / most} for k, n in sorted(count.items(), key=lambda x: (-x[1], x[0]))]

    @Property("QVariantList", notify=changed)
    def byType(self) -> list[dict]:
        return self._tally("type")

    @Property("QVariantList", notify=changed)
    def byConcept(self) -> list[dict]:
        return self._tally("concept")

    # -- filtros --------------------------------------------------------------------------------
    @Property("QVariantList", constant=True)
    def filters(self) -> list[str]:
        return [label for _id, label in FILTERS]

    @Property(int, notify=changed)
    def filter(self) -> int:
        return [f[0] for f in FILTERS].index(self._state)

    @Property("QVariantList", notify=changed)
    def subjects(self) -> list[dict]:
        found = {m.subject_id: m.subject for m in self._all}
        return [{"id": "", "name": "Todas las asignaturas"}] + \
            [{"id": k, "name": v} for k, v in sorted(found.items(), key=lambda x: x[1].casefold())]

    @Property("QVariantList", notify=changed)
    def types(self) -> list[dict]:
        return [{"id": "", "name": "Todos los tipos"}] + [{"id": t, "name": t} for t in sorted({m.type for m in self._all})]

    @Property(str, notify=changed)
    def subject(self) -> str:
        return self._subject

    @Property(str, notify=changed)
    def type(self) -> str:
        return self._type

    def _filter(self, **values) -> None:
        for name, value in values.items():
            setattr(self, name, value)
        self._results = {}
        self._pick()
        self.changed.emit()

    @Slot(int)
    def setFilter(self, index: int) -> None:
        self._filter(_state=FILTERS[index][0])

    @Slot(str)
    def setSubject(self, subject_id: str) -> None:
        self._filter(_subject=subject_id)

    @Slot(str)
    def setType(self, name: str) -> None:
        self._filter(_type=name)

    @Slot()
    def reviewToday(self) -> None:
        self._filter(_state="due", _subject="", _type="", _key="")

    @Slot(str)
    def open(self, key: str) -> None:
        if key != self._key:
            self._results.pop(self._key, None)
        self._key = key
        self._load_extra()
        self.changed.emit()

    @Slot(int)
    def showExercise(self, index: int) -> None:
        """Desde un ejercicio corregido adjunto al proyecto abierto: sus fallos, si están."""
        self.refresh()
        self._filter(_state="all", _subject="", _type="")
        try:
            item = self.core.projects.items(self.nav.projectId)[index]
            digest = json.loads(self.core.projects.item_text(item)).get("digest")
        except (IndexError, ValueError, AttributeError):
            return
        found = next((m.key for m in self._all if digest and m.exercise == digest), "")
        if found:
            self.open(found)
        else:
            self.said.emit("Ese ejercicio no está en el cuaderno: no se guardó lo que contestaste")

    # -- el fallo elegido -------------------------------------------------------------------------
    @Property("QVariantMap", notify=changed)
    def detail(self) -> dict:
        m = self._now()
        if m is None:
            return {}
        label, tone = STATES[m.review.state]
        route, opens = OPEN_AT[m.origin]
        drawn = figure(m.source) if m.origin == EN.CIRCUITS else None
        if m.origin == EN.LIBRARY:
            route = f"library:{m.source['subject_id']}|{m.source['resource_id']}"
        elif m.origin == EN.PRACTICE:
            route = f"exercise:{m.key}"
        elif drawn:
            route, opens = exercise_figure.route(drawn, not self._covered), "Abrir el circuito en Resolver"
        elif m.origin == EN.SOLVER:
            route = f"do:engineering/circuits|netlist|{m.source['ask']}|{m.source['netlist']}"
        elif m.origin == EN.PHYSICS:
            route = f"do:learn/physics|{json.dumps([m.source[k] for k in ('op', 'caso', 'entrada')], ensure_ascii=False)}"
        elif m.origin == EN.MATH:
            if m.source["origen"]:
                route = f"do:learn/math|{json.dumps(m.source['origen'], ensure_ascii=False)}"
            else:
                opens = "Abrir Matemáticas"
        return {"key": m.key, "state": label, "tone": tone, "done": m.review.state == N.DONE, "byHand": m.review.by_hand,
                "subject": m.subject, "origin": EN.ORIGINS[m.origin], "place": f"{m.place} · {so.short_day(m.day, self.today())}",
                "ask": m.ask, "data": [f"{k} = {v}" for k, v in m.data], "words": drawn.words if drawn else "", "box": exercise_figure.drawing(drawn),
                "given": m.given or "—", "correct": m.correct or "El banco no la trae escrita", "correctFrom": m.correct_from,
                "where": m.where or "El corrector de esta pregunta solo mira el resultado: no sabe en qué paso te separaste.",
                "known": m.where != "", "method": self._extra.get("method", []),
                "reason": m.reason, "reasonText": EN.REASONS.get(m.reason, ""), "type": m.type, "concept": m.concept,
                "project": self._extra.get("project", ""), "projectName": self._extra.get("projectName", ""),
                "progress": self._progress(m), "route": route, "opens": opens, "savable": m.origin == EN.DIGITAL and m.redo.kind == "none"}

    def _progress(self, m: EN.Mistake) -> str:
        text = f"aciertos: {m.review.hits} de {self.rule.hits}"
        return text if m.review.due is None else f"{text} · próximo repaso: {self._when(m.review.due)}"

    def _when(self, day: date) -> str:
        return "hoy" if day <= self.today() else so.when(day, self.today())

    @Property("QVariantMap", notify=changed)
    def redo(self) -> dict:
        m = self._now()
        if m is None:
            return {}
        answer, r = self._answers.get(m.key, {}), m.redo
        chosen = answer.get("selected", [])
        return {"kind": r.kind, "note": r.note, "chosen": chosen,
                "inline": r.kind == "one" and sum(map(len, r.options)) <= SHORT_OPTIONS,
                "options": [{"name": o, "on": i in chosen} for i, o in enumerate(r.options)],
                "fields": [{"name": f.name, "label": f.label, "unit": f.unit, "value": answer.get(f.name, ""),
                            "hint": f"valor y unidad, p. ej. 1,5 {f.unit}" if f.unit else self._hint(m, f)} for f in r.fields]}

    @staticmethod
    def _hint(m: EN.Mistake, f: EN.Field) -> str:
        if m.origin == EN.CIRCUITS:
            from .circuits_ejercicios import AYUDA_TIPO
            return AYUDA_TIPO.get(f.hint, "")
        return f.hint or "respuesta"

    @Property("QVariantMap", notify=changed)
    def result(self) -> dict:
        r = self._results.get(self._key)
        return {} if r is None else {"text": r.text, "tone": "warn" if r.ok is None else "ok" if r.ok else "bad"}

    @Slot(str, str)
    def write(self, name: str, text: str) -> None:
        self._answers.setdefault(self._key, {})[name] = text

    @Slot(int)
    def choose(self, index: int) -> None:
        m = self._now()
        answer = self._answers.setdefault(m.key, {})
        chosen = [index] if m.redo.kind == "one" else sorted(set(answer.get("selected", [])) ^ {index})
        answer["selected"] = chosen
        self.changed.emit()

    @Slot()
    def check(self) -> None:
        m = self._now()
        if m is None:
            return
        before = m.review
        try:
            r = self.service.check(m, self._answers.get(m.key, {}))
        except Exception as exc:  # frontera con la interfaz
            self._show(exc)
            r = EN.Checked(None, f"{self.errorMessage} {self.errorAction}".strip())
        self._results[m.key] = r
        self.refresh()
        now = self._now()
        if r.ok and now is not None:
            self._results[m.key] = EN.Checked(True, f"{r.text} {self._after(before, now.review)}")
            self.changed.emit()

    def _after(self, before: N.Review, now: N.Review) -> str:
        if before.state == N.DONE:
            return "Ya lo tenías superado."
        if now.state == N.DONE:
            return "Pasa a superado."
        when = f"vuelve {self._when(now.due)}"
        if now.hits == before.hits:
            return f"Hoy ya habías acertado una vez, así que no suma: {when}."
        return f"Llevas {hits_text(now.hits, self.rule.hits)}: {when}."

    @Slot()
    def markKnown(self) -> None:
        self._mark(self.service.mark_known, "Marcado como superado")

    @Slot()
    def unmarkKnown(self) -> None:
        self._mark(self.service.unmark_known, "Vuelve al repaso")

    def _mark(self, action, said: str) -> None:
        m = self._now()
        if m is not None:
            self._results.pop(m.key, None)
            if not self._try(lambda: action(m), said):
                self.said.emit(self._form_error)

    @Property(bool, notify=changed)
    def covered(self) -> bool:
        return self._covered

    @Slot(bool)
    def cover(self, on: bool) -> None:
        self._covered = on
        self.changed.emit()

    @Slot()
    def saveExercise(self) -> None:
        m = self._now()
        path, _filter = QFileDialog.getSaveFileName(None, "Guardar el ejercicio", "ejercicio.json", "Ejercicio (*.json)")
        if path:
            try:
                save(path, self.service.exercise_json(m))
                self.said.emit(f"Guardado en {Path(path).name}")
            except OSError:
                self.said.emit("No se pudo guardar ahí")
