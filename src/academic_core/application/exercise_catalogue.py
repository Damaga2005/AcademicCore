# SPDX-License-Identifier: MIT
"""UI-6 · Los ejercicios de una asignatura, vengan de donde vengan, con lo que ya se ha contestado. Sin Qt.

Salen de los bancos de preguntas (F9), de los apartados de los exámenes de la Biblioteca y de los
generadores de Circuitos, Lógica digital y Matemáticas. Cada uno lo corrige el corrector de su origen, que apunta el
intento donde siempre: así aparece también en el cuaderno de errores. Lo que ningún corrector puede
decidir lo marca el alumno comparando con la solución.
"""

from __future__ import annotations

import json
import re
from collections.abc import Collection, Iterable
from dataclasses import dataclass, field, replace
from datetime import date, datetime, timezone
from decimal import Decimal
from functools import lru_cache

from academic_core.application import error_notebook as EN
from academic_core.application import subject_overview as so
from academic_core.application.app_settings import AppSettings
from academic_core.application.exercise_circuit import Figure, figure
from academic_core.application.forms import FormError
from academic_core.application.library import official_number
from academic_core.application.math_text import pretty
from academic_core.domain import library as L
from academic_core.domain import practice as P
from academic_core.domain.circuits.exercises import conceptos as circuit_concepts
from academic_core.domain.entities import DomainError
from academic_core.errors import AcademicCoreError, ValidationError

EXAM, BANK, MADE = "exam", "bank", "made"
NUMBER, TEST, TEXT, LONG = "num", "test", "expr", "dev"
KINDS = {NUMBER: "Numérico", TEST: "Test", TEXT: "Expresión o texto", LONG: "Desarrollo"}
KIND_OF = {"numeric": NUMBER, "circuit": NUMBER, "multiple_choice": TEST, "true_false": TEST, "structured": LONG}
MINUTES = {NUMBER: 10, TEST: 5, TEXT: 10, LONG: 20}  # si el ejercicio no trae su tiempo
GOAL_MINUTES = 3  # por apartado de un ejercicio de circuitos
LEVELS = {"easy": 1, "medium": 2, "hard": 3}

STUDENT = "alumno"  # el de los ejercicios de los laboratorios
CIRCUIT_TOOLS = frozenset({"solve", "simulate", "transform", "devices", "analog", "control", "measurement", "rf",
                           "power", "calculators"})
CONCEPT_MAX = 80
NO_ANSWER = "Escribe una respuesta."


@dataclass(frozen=True)
class Topic:
    id: str
    number: int
    title: str
    concepts: tuple[str, ...]
    rating: str  # estado del StudyConcept, o vacío


@dataclass(frozen=True)
class Exercise:
    key: str
    subject_id: str
    origin: str
    label: str      # «Final 24-25 · Ej 1», el nombre del banco o «generado»
    title: str
    kind: str
    level: int      # 1–3; 0 si no consta
    minutes: int
    topic: str = ""
    concept: str = ""
    points: Decimal | None = None
    standing: P.Standing = P.Standing()
    source: dict = field(default_factory=dict, compare=False, repr=False)


@dataclass(frozen=True)
class Sheet:
    """Un ejercicio abierto."""

    text: str
    data: tuple[str, ...]
    redo: EN.Redo
    hints: tuple[str, ...]
    margin: str
    solution: tuple[str, ...]
    solution_from: str
    drawn: Figure | None = None  # el circuito del que habla


@dataclass(frozen=True)
class Outcome:
    """``ok`` vacío: el corrector no ha decidido. ``share``: fracción de los puntos."""

    ok: bool | None
    text: str
    marks: dict[str, bool | None] = field(default_factory=dict)
    share: Decimal | None = None
    answered: bool = True


@dataclass(frozen=True)
class Generator:
    lab: str
    id: str
    name: str
    levels: int


@lru_cache(maxsize=1)
def _circuit_blocks() -> dict[str, str]:
    """Plantilla → nombre de su concepto. El bloque lo dice cada ejercicio, así que se genera uno."""
    from academic_core.application.circuits_exercises import CircuitExercisesService
    service = CircuitExercisesService()
    return {p["id"]: circuit_concepts.NOMBRES[service.genera(p["id"], 1)["ejercicio"]["bloque"]] for p in service.plantillas()}


def concepts_of(description: str) -> tuple[str, ...]:
    """La descripción de un tema de la guía: «Convolució · Mostratge». Un párrafo no es una lista."""
    parts = [" ".join(p.split()) for p in re.split(r"\s*·\s*|\n|;", description)]
    return tuple(dict.fromkeys(p for p in parts if p and len(p) <= CONCEPT_MAX))


def _first_line(text: str) -> str:
    return next((" ".join(line.split()) for line in text.splitlines() if line.strip()), "")


def _at(iso: str) -> datetime:
    at = datetime.fromisoformat(iso)
    return at if at.tzinfo else at.replace(tzinfo=timezone.utc)


class ExerciseCatalogue:
    def __init__(self, core, store):
        self.core, self.store = core, store

    # -- temario ---------------------------------------------------------------------------------
    def topics(self, subject_id: str) -> list[Topic]:
        return [Topic(t["id"], n, t["title"], concepts_of(t["description"]), t["state"])
                for n, t in enumerate(so.topics(self.core, subject_id), 1)]

    # -- historia ----------------------------------------------------------------------------------
    def _history(self) -> dict[str, list[P.Entry]]:
        """Todos los intentos con veredicto, por ejercicio, y lo que el alumno ha dicho de cada uno."""
        out: dict[str, list[P.Entry]] = {}

        def add(key: str, at: str, ok: bool) -> None:
            out.setdefault(key, []).append(P.Entry(_at(at), "try", ok))
        for r in self.store.bank_tries():
            add(f"{EN.PRACTICE}|{r['question_id']}", r["evaluated_at"], bool(r["is_correct"]))
        for r in self.core.library.repo.answers():
            add(f"{EN.LIBRARY}|{r['resource_id']}|{r['number']}", r["at"], bool(r["correct"]))
        for r in self.core.error_answers.answers(EN.DIGITAL):
            verdict = {"correcto": True, "incorrecto": False, "incumple": False}.get(r["result"]["veredicto"])
            if verdict is not None and not (verdict and r["hint"]):  # con pistas no cuenta, como en el cuaderno
                add(f"{EN.DIGITAL}|{r['exercise']}", r["at"], verdict)
        for lab in EN.DRILLS:
            for r in self.core.error_answers.answers(lab):
                add(f"{lab}|{r['exercise']}", r["at"], bool(r["result"]["ok"]))
        steps: dict[str, list[tuple[datetime, dict[str, bool]]]] = {}  # en Circuitos se corrige por apartados
        goals: dict[str, set[str]] = {}
        for r in self.core.error_answers.answers(EN.CIRCUITS):
            key = f"{EN.CIRCUITS}|{r['exercise']}"
            goals[key] = {s["id"] for s in r["result"]["por_paso"]}
            found = {s["id"]: v for s in r["result"]["por_paso"] if (v := EN._step_verdict(s)) is not None}
            if found:
                steps.setdefault(key, []).append((_at(r["at"]), found))
        for mistake, rows in self.core.error_answers.tries().items():
            for r in rows:
                if r["kind"] != "try":
                    continue
                if mistake.startswith(f"{EN.CIRCUITS}|"):
                    key, _bar, goal = mistake.rpartition("|")
                    steps.setdefault(key, []).append((_at(r["at"]), {goal: bool(r["correct"])}))
                else:
                    add(mistake, r["at"], bool(r["correct"]))
        for key, events in steps.items():
            now: dict[str, bool] = {}
            for at, found in sorted(events, key=lambda e: e[0]):
                now.update(found)
                if False in now.values() or set(now) >= goals.get(key, {""}):
                    out.setdefault(key, []).append(P.Entry(at, "try", all(now.values())))
        for r in self.store.logged():
            kind = "try" if r["kind"] == "self" else r["kind"]
            out.setdefault(r["exercise"], []).append(P.Entry(_at(r["at"]), kind, r["value"] == "1", r["value"]))
        return out

    # -- lista --------------------------------------------------------------------------------------
    def all(self, subject_id: str) -> list[Exercise]:
        """Por tema (los que no tienen, al final) y, dentro, los de examen antes."""
        topics, history = self.topics(subject_id), self._history()
        number = {t.id: t.number for t in topics}
        tags, gaps = self.store.tags(), self.gaps()
        out = []
        for e in (*self._exams(subject_id), *self._bank(subject_id, topics), *self._made(subject_id)):
            topic, concept = tags.get(e.key, ("", ""))
            topic, concept = topic or e.topic, concept or e.concept
            if concept and not topic:
                topic = next((t.id for t in topics if so.norm(concept) in map(so.norm, (*t.concepts, t.title))), "")
            out.append(replace(e, topic=topic if topic in number else "", concept=concept,
                               standing=P.standing(history.get(e.key, ()), gaps)))
        order = {EXAM: 0, BANK: 1, MADE: 2}
        return sorted(out, key=lambda e: (number.get(e.topic, 999), order[e.origin]))

    def find(self, key: str, subjects: Iterable[str]) -> Exercise | None:
        return next((e for sid in subjects for e in self.all(sid) if e.key == key), None)

    def _exams(self, subject_id: str) -> list[Exercise]:
        out = []
        for f in self.core.library.files(subject_id):
            if f.tab != L.EXAMS or f.meta.answers:
                continue
            for q in f.questions:
                graded = official_number(q.official) is not None
                out.append(Exercise(
                    f"{EN.LIBRARY}|{f.resource_id}|{q.number}", subject_id, EXAM, f"{f.label} · Ej {q.number}",
                    _first_line(q.text) or f"Apartado {q.number}", NUMBER if graded else LONG, 0,
                    MINUTES[NUMBER if graded else LONG], q.topic, points=q.points, source={"file": f, "question": q}))
        return out

    def _bank(self, subject_id: str, topics: list[Topic]) -> list[Exercise]:
        names = {c.stable_id: c.name for c in self.core.personal.concepts(subject_id)}
        prefix = f"concept:{subject_id.partition(':')[2]}:"
        mine = {t.id for t in topics}
        out = []
        banks = {b["bank_id"]: b["title"] for b in self.core.practice.banks()}
        for row in self.core.qbank.all_questions():
            raw = json.loads(row["canonical_json"])
            refs = [r["ref"] for r in raw.get("knowledge_refs", ()) if r["kind"] == "topic" and r["ref"] in mine]
            concepts = [c for c in raw.get("concepts", ()) if c.startswith(prefix)]
            if not refs and not concepts:
                continue
            kind = KIND_OF.get(raw["qtype"], TEXT)
            seconds = raw.get("estimated_time_s")
            out.append(Exercise(
                f"{EN.PRACTICE}|{row['question_id']}", subject_id, BANK, banks.get(row["bank_id"], "") or "colección",
                _first_line(raw["statement"]), kind, LEVELS.get(raw.get("difficulty", ""), 0),
                max(1, round(seconds / 60)) if seconds else MINUTES[kind], next(iter(refs), ""),
                next((names[c] for c in concepts if c in names), ""),
                source={"canonical_json": row["canonical_json"], "question_id": row["question_id"],
                        "content_version": row["content_version"]}))
        return out

    def _made(self, subject_id: str) -> list[Exercise]:
        out = []
        for r in self.store.exercises(subject_id):
            circuit, text = r["lab"] == EN.CIRCUITS, str(r["source"]["enunciado"])
            level = min(3, (r["level"] + 2) // 2) if circuit else r["level"]
            out.append(Exercise(
                r["id"], subject_id, MADE, "generado", _first_line(pretty(text) if r["lab"] == EN.MATH else text), NUMBER if circuit or r["lab"] in (EN.PHYSICS, EN.SIGNALS) else TEXT,
                level, GOAL_MINUTES * len(r["source"]["objetivos"]) if circuit else MINUTES[TEXT],
                concept=r["name"], source=r["source"]))
        return out

    # -- un ejercicio -------------------------------------------------------------------------------
    @staticmethod
    def lab_of(e: Exercise) -> str:
        return e.key.partition("|")[0]

    def sheet(self, e: Exercise) -> Sheet:
        return {EN.PRACTICE: self._bank_sheet, EN.LIBRARY: self._exam_sheet, EN.CIRCUITS: self._circuit_sheet,
                EN.DIGITAL: self._digital_sheet, **dict.fromkeys(EN.DRILLS, self._drill_sheet)}[self.lab_of(e)](e)

    def _bank_sheet(self, e: Exercise) -> Sheet:
        raw = json.loads(e.source["canonical_json"])
        spec = raw["answer_spec"]
        right, origin = EN._right_text(raw)
        margin = f"Se acepta ±{EN.comma(spec['tolerance'])}{' ' + spec['unit'] if spec.get('unit') else ''}." \
            if spec.get("tolerance") not in (None, "0") else ""
        lines = [right] if right else []
        if raw["qtype"] == "digital_circuit":
            lines = [str(s) for s in (json.loads(spec["ejercicio"]).get("solucion") or {}).get("pasos", ())] + lines
        return Sheet(raw["statement"], (), EN._practice_redo(raw), (), margin, tuple(lines), origin)

    def _exam_sheet(self, e: Exercise) -> Sheet:
        q: L.Question = e.source["question"]
        number = official_number(q.official)
        redo = EN.Redo("fields", (EN.Field("value", "Respuesta", unit=number["unit"]),)) if number else \
            EN.Redo("none", note="Hazlo en papel y compáralo con la solución." if q.official or e.source["file"].meta.solution
                    else "Este examen no tiene la solución en la Biblioteca: corrígelo con tus apuntes.")
        by = EN.MATE if e.source["file"].meta.solution_by == L.MATE else EN.OFFICIAL
        return Sheet(q.text or f"{e.source['file'].label}, apartado {q.number}: el enunciado está en el examen.", (), redo, (),
                     f"Se acepta ±{so.num(q.margin)} %." if number else "", (q.official,) if q.official else (), by)

    def _circuit_sheet(self, e: Exercise) -> Sheet:
        raw = e.source
        drawn = figure(raw)
        text, fields = str(raw["enunciado"]) + (f"\n{drawn.words}" if drawn and drawn.words else ""), []
        for goal in raw["objetivos"]:
            name = goal.get("magnitud") or goal["id"]
            if ask := goal.get("afirmacion") or goal.get("pregunta"):
                reasons = goal.get("razones") or {}
                text += f"\n{name}: {ask}" + "".join(f"\n   {k}) {v}" for k, v in reasons.items())
            fields.append(EN.Field(goal["id"], name, goal.get("tipo", "numerico"), goal.get("unidad", "")))
        steps = self.core.circuit_exercises.pista(raw, raw["objetivos"][-1]["id"], 3).splitlines()
        return Sheet(text, tuple(f"{k} = {EN.comma(v)}" for k, v in raw.get("datos", {}).items()),
                     EN.Redo("fields", tuple(fields)),
                     tuple(f"{g.get('magnitud') or g['id']}: {g['pista']}" for g in raw["objetivos"] if g.get("pista")),
                     "Las tolerancias son las del ejercicio.", tuple(EN.comma(s) for s in steps), EN.ENGINE, drawn)

    def _digital_sheet(self, e: Exercise) -> Sheet:
        solution = e.source.get("solucion") or {}
        return Sheet(str(e.source["enunciado"]), (), EN.Redo("fields", (EN.Field("answer", "Expresión", "p. ej. A'B + C"),)), (), "",
                     tuple([*(str(s) for s in solution.get("pasos", ())), solution.get("expresion", "")]), EN.ENGINE)

    def _drill_sheet(self, e: Exercise) -> Sheet:
        lab = self.lab_of(e)
        X, tip = EN.drill_of(lab), "Vale cualquier forma equivalente." if lab == EN.MATH else "Con tres cifras. Puedes contestar en otra unidad si la escribes."
        d = X.unpack(e.source)
        return Sheet(EN.drill_text(d), (), EN.Redo("fields", (EN.Field("answer", "Respuesta", d.write),)), tuple(pretty(h) for h in d.hints), tip,
                     tuple(EN.comma(s) for s in (*X.told(d), X.said(d))), EN.ENGINE)

    # -- corregir -------------------------------------------------------------------------------------
    def check(self, e: Exercise, answer: dict) -> Outcome:
        """Corrige y apunta el intento. ``answer``: casilla → texto o ``{"selected": [n…]}``."""
        if not any(v if isinstance(v, list) else str(v).strip() for v in answer.values()):
            return Outcome(None, NO_ANSWER, answered=False)
        try:
            return {EN.PRACTICE: self._check_bank, EN.LIBRARY: self._check_exam, EN.CIRCUITS: self._check_circuit,
                    EN.DIGITAL: self._check_digital, **dict.fromkeys(EN.DRILLS, self._check_drill)}[self.lab_of(e)](e, answer)
        except (AcademicCoreError, DomainError, ValueError) as exc:
            return Outcome(None, f"No se ha podido corregir: {exc}", answered=False)

    def _check_bank(self, e: Exercise, answer: dict) -> Outcome:
        raw = json.loads(e.source["canonical_json"])
        payload = EN.payload_of(raw, EN._practice_redo(raw), answer)
        if isinstance(payload, str):
            return Outcome(None, payload, answered=False)
        qid, practice = e.source["question_id"], self.core.practice
        result = practice.submit(practice.start_attempt([qid], e.subject_id, e.title[:80] or "Ejercicio"), {qid: payload}).items[0]
        if result.is_correct is None:
            return Outcome(None, "El corrector no puede decidir si es correcta: compárala con la solución.")
        why = "" if result.is_correct else EN.ErrorNotebookService._practice_type(
            {**e.source, "reason": result.reason, "qtype": raw["qtype"]}, raw, payload)[1]
        return Outcome(result.is_correct, why, share=Decimal(result.ratio) if result.ratio else Decimal(int(result.is_correct)))

    def _check_exam(self, e: Exercise, answer: dict) -> Outcome:
        f, q = e.source["file"], e.source["question"]
        r = self.core.library.answer(e.subject_id, f.resource_id, q.number, str(answer.get("value", "")))
        return Outcome(r.ok, "" if r.ok else r.text, share=None if r.ok is None else Decimal(int(r.ok)), answered=r.ok is not None)

    def _check_circuit(self, e: Exercise, answer: dict) -> Outcome:
        given = {k: str(v) for k, v in answer.items() if str(v).strip()}
        r = self.core.circuit_exercises.corrige_auto(STUDENT, e.source, given)
        marks = {s["id"]: EN._step_verdict(s) for s in r["por_paso"]}
        notes = EN._sentences([*(f"{s['id']}: {n}" for s in r["por_paso"] for n in s["notas"]), *r["errores_tipicos"]])
        ok = False if False in marks.values() else True if all(marks.values()) else None
        text = EN.comma(" ".join(notes))
        if ok is None and not text:
            text = "Falta algún apartado por contestar."
        return Outcome(ok, text, marks, Decimal(r["puntos"]) / Decimal(r["total"]))

    def _check_digital(self, e: Exercise, answer: dict) -> Outcome:
        r = self.core.error_notebook.digital.corrige_suelto(STUDENT, e.source, str(answer.get("answer", "")))
        ok = {"correcto": True, "incorrecto": False, "incumple": False}.get(r["veredicto"])
        return Outcome(ok, "" if ok else str(r["mensaje"]), share=None if ok is None else Decimal(int(ok)), answered=ok is not None)

    def _check_drill(self, e: Exercise, answer: dict) -> Outcome:
        lab = self.lab_of(e)
        X = EN.drill_of(lab)
        d, given = X.unpack(e.source), str(answer.get("answer", ""))
        try:
            r = X.check(d, given)
        except ValidationError as exc:
            why = str(exc).split(": ", 1)[-1]
            return Outcome(None, why[:1].upper() + why[1:] + ".", answered=False)
        book = self.core.error_notebook
        {EN.MATH: book.note_math, EN.PHYSICS: book.note_physics, EN.SIGNALS: book.note_signals}[lab](d, given, r.right, "" if r.right else r.text)
        return Outcome(r.right, "" if r.right else r.text, share=Decimal(int(r.right)))

    # -- lo que dice el alumno ---------------------------------------------------------------------
    def mark(self, e: Exercise, ok: bool) -> None:
        """Corregido por el alumno, comparando con la solución."""
        self.store.log(e.key, "self", str(int(ok)))

    def gaps(self) -> dict[str, int]:
        """Días hasta que vuelve a salir, los de Ajustes."""
        return AppSettings(self.core.personal).practice_gaps()

    def rate(self, e: Exercise, how: str) -> None:
        if how not in P.GAPS:
            raise ValueError(how)
        self.store.log(e.key, "rate", how)

    def review(self, e: Exercise, on: bool) -> None:
        self.store.log(e.key, "review", str(int(on)))

    def saw_solution(self, e: Exercise) -> None:
        self.store.log(e.key, "seen")

    def file_under(self, e: Exercise, topic_id: str, concept: str) -> None:
        if e.origin == EXAM:  # el tema de un apartado es el de la Biblioteca
            f, number = e.source["file"], e.source["question"].number
            self.core.library.set_questions(e.subject_id, f.resource_id, [
                replace(q, topic=topic_id) if q.number == number else q for q in f.questions])
        self.store.tag(e.key, topic_id, concept)

    # -- generar --------------------------------------------------------------------------------------
    def generators(self, tools: Collection[str]) -> list[Generator]:
        """Los del motor para las herramientas de la asignatura. En digital, solo los que se contestan escribiendo."""
        out = []
        if CIRCUIT_TOOLS & set(tools):
            out += [Generator(EN.CIRCUITS, k, name, 5) for k, name in _circuit_blocks().items()]
        if "digital" in tools:
            service = self.core.error_notebook.digital
            out += [Generator(EN.DIGITAL, k, str(name), 3) for k, name in service.plantillas()
                    if service.genera(k, 1).get("entrega") == "expresion"]
        for lab in EN.DRILLS:
            if lab in tools:
                out += [Generator(lab, k, name, 3) for k, name in EN.drill_of(lab).TOPICS]
        return sorted(out, key=lambda g: so.norm(g.name))

    def generate(self, subject_id: str, generator: Generator, level: int, topic_id: str = "") -> str:
        """Uno que no se haya entregado antes. Devuelve su clave."""
        if generator.lab in EN.DRILLS and 1 <= level <= generator.levels:
            return self._generate_drill(subject_id, generator, level, topic_id)
        service = self.core.circuit_exercises if generator.lab == EN.CIRCUITS else self.core.error_notebook.digital
        if not 1 <= level <= generator.levels:
            raise FormError(f"El nivel va de 1 a {generator.levels}")
        made = service.siguiente(STUDENT, generator.id, level)
        key = f"{generator.lab}|{made['digest' if generator.lab == EN.CIRCUITS else 'contenido']}"
        self.store.add_exercise(key, subject_id, generator.lab, generator.name, level, made["ejercicio"])
        if topic_id:
            self.store.tag(key, topic_id, "")
        return key

    def _generate_drill(self, subject_id: str, generator: Generator, level: int, topic_id: str) -> str:
        lab = generator.lab
        X = EN.drill_of(lab)
        used = {r["exercise"] for r in self.core.error_answers.answers(lab)} | {k.partition("|")[2] for k in self.store.exercise_ids()}
        for seed in range(1, 400):
            kept = X.pack(X.make(generator.id, X.LEVELS[level - 1][0], seed))
            if X.digest(kept) not in used:
                key = f"{lab}|{X.digest(kept)}"
                self.store.add_exercise(key, subject_id, lab, generator.name, level, kept)
                if topic_id:
                    self.store.tag(key, topic_id, "")
                return key
        raise FormError("Ya has hecho todos los de este tema y nivel")

    def remove(self, e: Exercise) -> None:
        if e.origin != MADE:
            raise FormError("Solo se pueden quitar los ejercicios generados")
        self.store.remove_exercise(e.key)

    # -- lo que cae en el próximo examen -----------------------------------------------------------------
    def exam_topics(self, subject_id: str, today: date) -> tuple[str, set[str]]:
        """``(examen, temas que han caído en los de ese tipo)``; vacío si no hay fecha o no hay exámenes con temas."""
        coming = self.core.library.next_exam(subject_id, today)
        if coming is None:
            return "", set()
        found = {q.topic for f in coming.files for q in f.questions if q.topic}
        return (coming.title, found) if found else ("", set())
