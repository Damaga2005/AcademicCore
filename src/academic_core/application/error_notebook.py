# SPDX-License-Identifier: MIT
"""NX-5 / UI-16 · Cuaderno de errores: los fallos corregidos de toda la app, juntos.

No corrige nada por su cuenta. Lee lo que ya corrigieron Practicar (F9), los ejercicios de
Circuitos, los de Lógica digital y los de Aeroespacial, y al rehacer una pregunta vuelve a llamar
a ese mismo corrector, con su tolerancia y sus unidades. La regla de repaso está en
``domain/error_notebook.py``.

Un fallo es una pregunta (en Circuitos, un apartado) corregida como incorrecta. Lo que no tiene
veredicto —sin responder, ilegible, pendiente de revisión, bien hecho con un valor arrastrado—
no entra.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from academic_core.application.app_settings import AppSettings
from academic_core.application.correction import _question_from_snapshot
from academic_core.domain import error_notebook as N
from academic_core.domain.circuits.circuits.lectura_respuesta import magnitud
from academic_core.domain.circuits.exercises import conceptos as circuit_concepts
from academic_core.domain.circuits.exercises.respuesta import RespuestaIlegible, lee
from academic_core.application.math_text import pretty
from academic_core.domain.circuits.units import UnitError, parse_unit
from academic_core.domain.correction import correct_answer
from academic_core.domain.digital import conceptos as digital_concepts
from academic_core.domain.entities import DomainError
from academic_core.errors import AcademicCoreError, ConfigurationError

PRACTICE, LIBRARY, CIRCUITS, DIGITAL, AERO, SOLVER, MATH, PHYSICS, SIGNALS = "practice", "library", "circuits", "digital", "aero", "solver", "math", "physics", "signals"
ORIGINS = {PRACTICE: "Examen de prueba", LIBRARY: "Examen de la Biblioteca", CIRCUITS: "Ejercicio de circuitos", DIGITAL: "Ejercicio digital",
           AERO: "Ejercicio aeroespacial", SOLVER: "Circuito de Resolver", MATH: "Ejercicio de Matemáticas",
           PHYSICS: "Ejercicio de Física", SIGNALS: "Ejercicio de Señales"}
LAB_SUBJECTS = {CIRCUITS: ("subject:circuits", "Circuitos"), DIGITAL: ("subject:digital", "Diseño digital"),
                AERO: ("subject:aerospace", "Aeroespacial"), SOLVER: ("subject:circuits", "Circuitos"), MATH: ("subject:math", "Matemáticas"),
                PHYSICS: ("subject:physics", "Física"), SIGNALS: ("subject:signals", "Señales y sistemas")}
#: laboratorios cuyos ejercicios los pone y los corrige un módulo con las mismas funciones
DRILLS = (MATH, PHYSICS, SIGNALS)
BANK, ENGINE, GIVEN_KEY = "clave del banco", "motor de la app", "clave del ejercicio"
OFFICIAL, MATE = "solución oficial", "solución de un compañero"
NO_CONCEPT = "Sin concepto"

REASONS = {
    "value_mismatch": "valor distinto", "unit_mismatch": "unidad distinta", "dimension_mismatch": "magnitud distinta",
    "selected_mismatch": "opción distinta", "boolean_mismatch": "verdadero por falso, o al revés",
    "symbolic_mismatch": "expresión distinta", "symbol_mismatch": "variables distintas", "text_mismatch": "texto distinto",
    "quantity_mismatch": "magnitud distinta", "quantity_set_mismatch": "faltan magnitudes",
    "field_set_mismatch": "faltan apartados", "simulation_mismatch": "la simulación no coincide",
    "digital_incorrect": "la función no coincide", "digital_constraint": "no cumple las restricciones",
    "incorrecto": "valor distinto", "dimension": "magnitud distinta", "cifras": "faltan cifras significativas",
    "circuits_partial": "respuesta incompleta",
}
#: errores típicos del catálogo de Circuitos → tipo que se enseña
CIRCUIT_TYPES = {
    "signo": N.SIGN, "fase-signo": N.SIGN, "factor-2": N.FACTOR_2, "mitad": N.FACTOR_2,
    "factor-2pi": "ω por f", "sin-2pi": "ω por f", "pico-eficaz": "Pico o eficaz", "eficaz-pico": "Pico o eficaz",
    "unidad-mil": N.PREFIX, "unidad-milesima": N.PREFIX, "db-10-por-20": "10·log o 20·log",
    "db-20-por-10": "10·log o 20·log", "fase-radianes": "Grados o radianes",
}
CONSTRAINT = "No cumple lo pedido"


def drill_of(lab: str):
    """Quien pone y corrige los ejercicios de ese laboratorio. Se carga al usarlo: trae el motor entero."""
    if lab == PHYSICS:
        from academic_core.application import physics_drill
        return physics_drill
    if lab == SIGNALS:
        from academic_core.application import signals_drill
        return signals_drill
    from academic_core.application import math_drill
    return math_drill


def drill_text(d) -> str:
    """El enunciado en texto."""
    return pretty(d.made.enunciado) if hasattr(d, "made") else d.ask



@dataclass(frozen=True)
class Field:
    """Una casilla de «Rehacer». ``unit``: la que hay que escribir."""

    name: str
    label: str
    hint: str = ""
    unit: str = ""


@dataclass(frozen=True)
class Redo:
    """``kind``: fields | one | many (opciones) | none, con el motivo en ``note``."""

    kind: str
    fields: tuple[Field, ...] = ()
    options: tuple[str, ...] = ()
    note: str = ""


@dataclass(frozen=True)
class Mistake:
    key: str
    origin: str
    place: str  # «Banco «…» · intento del 3 dic · pregunta 2»
    subject_id: str
    subject: str
    concept: str
    ask: str
    given: str
    correct: str
    correct_from: str
    reason: str
    type: str
    where: str  # dónde te separaste; vacío si el corrector no lo sabe
    day: date
    review: N.Review
    redo: Redo
    data: tuple[tuple[str, str], ...] = ()
    concept_ref: str = ""
    exercise: str = ""  # digest, para enlazar con el proyecto
    title: str = ""  # en la lista, si el enunciado es común a varios apartados
    source: dict = field(default_factory=dict, compare=False, repr=False)


@dataclass(frozen=True)
class Checked:
    """``ok`` vacío: no se pudo corregir, y no cuenta como intento."""

    ok: bool | None
    text: str


def comma(text: str) -> str:
    """Coma decimal; «0.5 1» (sin unidad) → «0,5»."""
    return re.sub(r"(?<=\d)\.(?=\d)", ",", re.sub(r"(?<=\d) 1$", "", str(text)))


def figures(value: Decimal, digits: int = 6) -> str:
    shown = value if value == 0 else value.quantize(Decimal(1).scaleb(value.adjusted() - digits + 1)) \
        if value.adjusted() < digits else value.quantize(Decimal(1))
    text = format(shown, "f")
    return comma(text.rstrip("0").rstrip(".") if "." in text else text)


def _day(at: str) -> date:
    return datetime.fromisoformat(at).astimezone().date()


def _decimal(text) -> Decimal | None:
    try:
        d = Decimal(str(text).strip().replace(",", "."))
    except InvalidOperation:
        return None
    return d if d.is_finite() else None


class ErrorNotebookService:
    def __init__(self, repo, *, circuits, digital, aero, academic, personal, projects=None, library=None):
        self.repo, self.circuits, self.digital, self.aero = repo, circuits, digital, aero
        self.academic, self.personal, self.projects = academic, personal, projects
        self.library = library
        self._rule = self.rule

    @property
    def rule(self) -> N.Rule:
        """La de Ajustes. El estado se calcula siempre de nuevo: cambiarla vale también para los fallos de antes."""
        return AppSettings(self.personal).rule()

    # -- lectura ----------------------------------------------------------------------------
    def all(self) -> list[Mistake]:
        """El fallo más reciente antes."""
        self._again, self._rule = self.repo.tries(), self.rule
        found = [*self._practice(), *self._library(), *self._circuits(), *self._digital(), *self._aero(), *self._solver(), *(m for lab in DRILLS for m in self._drills(lab))]
        return sorted(found, key=lambda m: -m.day.toordinal())

    def without_answer(self) -> int:
        """Fallos antiguos que no se pueden enseñar: la app no guardaba lo que se contestó."""
        return self.repo.without_answer()

    def _review(self, key: str, tries: Iterable[tuple[str, bool]]) -> N.Review | None:
        """``tries``: (instante, acierto) de donde se hizo; se mezclan con los del cuaderno."""
        events = [(datetime.fromisoformat(at), N.Try(_day(at), ok)) for at, ok in tries]
        events += [(datetime.fromisoformat(r["at"]), N.Try(_day(r["at"]), bool(r["correct"]), True, r["kind"] == "known"))
                   for r in self._again.get(key, ())]
        return N.review((t for _at, t in sorted(events, key=lambda e: e[0])), self._rule)

    # Practicar (F9)
    def _practice(self) -> list[Mistake]:
        groups: dict[str, list[dict]] = {}
        for row in self.repo.practice():
            groups.setdefault(row["question_id"], []).append(row)
        if not groups:
            return []
        subjects = {s.stable_id: s.name for s in self.academic.all_subjects()}
        concepts = {c.stable_id: c.name for c in self.personal.concepts()}
        out = []
        for qid, rows in groups.items():
            key = f"{PRACTICE}|{qid}"
            state = self._review(key, ((r["evaluated_at"], bool(r["is_correct"])) for r in rows))
            last = [r for r in rows if not r["is_correct"]][-1]
            raw = json.loads(last["canonical_json"])
            answer = json.loads(last["answer"] or "{}")
            order = json.loads(last["item_order_json"])
            number = order.index(last["item_id"]) + 1 if last["item_id"] in order else 0
            ref = next(iter(raw.get("concepts", ())), "")
            kind, why = self._practice_type(last, raw, answer)
            out.append(Mistake(
                key, PRACTICE, f"{last['bank'] or last['title']}" + (f" · pregunta {number}" if number else ""),
                last["subject_id"], subjects.get(last["subject_id"], last["subject_id"].rpartition(":")[2]),
                concepts.get(ref, ref) or NO_CONCEPT, raw.get("statement", ""), _answer_text(raw, answer),
                *_right_text(raw), last["reason"], kind, why, _day(last["evaluated_at"]), state, _practice_redo(raw),
                concept_ref=ref, source={"canonical_json": last["canonical_json"], "question_id": qid,
                                         "content_version": last["content_version"]}))
        return out

    @staticmethod
    def _practice_type(row: dict, raw: dict, answer: dict) -> tuple[str, str]:
        reason, spec = row["reason"], raw.get("answer_spec", {})
        if reason in ("unit_mismatch", "dimension_mismatch"):
            asked = spec.get("unit") or "un número sin unidad"
            return N.UNITS, f"Has contestado en «{answer.get('unit', '')}» y se pedía {asked}."
        if reason == "digital_constraint":
            return CONSTRAINT, "La función es correcta, pero no cumple las restricciones del enunciado."
        if row["qtype"] != "numeric" or reason != "value_mismatch":
            return N.UNCLASSIFIED, ""
        question = _question_from_snapshot(row)
        expected, given = _decimal(spec["value"]), _in_unit(answer, spec.get("unit", ""))
        if expected is None or given is None:
            return N.UNCLASSIFIED, ""

        def accepts(value: Decimal) -> bool:
            return correct_answer(question, {"value": str(value)}).is_correct is True
        return N.relation(given, expected, accepts, counts=not spec.get("unit"))

    # Exámenes de la Biblioteca con solución numérica
    def _library(self) -> list[Mistake]:
        groups: dict[tuple[str, str], list[dict]] = {}
        for row in self.library.answers() if self.library is not None else ():
            groups.setdefault((row["resource_id"], row["number"]), []).append(row)
        if not groups:
            return []
        subjects = {s.stable_id: s.name for s in self.academic.all_subjects()}
        topics: dict[str, dict[str, str]] = {}
        out = []
        for (resource, number), rows in groups.items():
            wrong = [r for r in rows if not r["correct"]]
            if not wrong:
                continue
            row, key = wrong[-1], f"{LIBRARY}|{resource}|{number}"
            source = json.loads(row["source"]) | {"subject_id": row["subject_id"], "resource_id": resource}
            raw, answer, sid = json.loads(source["canonical_json"]), json.loads(row["answer"]), row["subject_id"]
            if sid not in topics:
                topics[sid] = {t.stable_id: t.title for t in self.academic.topics_of(sid)}
            kind, why = self._practice_type({**source, "reason": row["reason"], "qtype": "numeric"}, raw, answer)
            out.append(Mistake(
                key, LIBRARY, f"{source['exam']} · apartado {number}", sid, subjects.get(sid, sid.rpartition(":")[2]),
                topics[sid].get(source["topic"], NO_CONCEPT), raw["statement"], _answer_text(raw, answer), _right_text(raw)[0],
                OFFICIAL if source["by"] == "oficial" else MATE, row["reason"], kind, why, _day(row["at"]),
                self._review(key, ((r["at"], bool(r["correct"])) for r in rows)), _practice_redo(raw), source=source))
        return out

    # Circuitos
    def _circuits(self) -> list[Mistake]:
        rows = self.repo.answers(CIRCUITS)
        tries: dict[str, list[tuple[str, bool]]] = {}
        failed: dict[str, tuple[dict, dict]] = {}
        for row in rows:
            for step in row["result"]["por_paso"]:
                verdict = _step_verdict(step)
                if verdict is None:
                    continue
                key = f"{CIRCUITS}|{row['exercise']}|{step['id']}"
                tries.setdefault(key, []).append((row["at"], verdict))
                if not verdict:
                    failed[key] = (row, step)
        return [self._circuit(key, row, step, tries[key]) for key, (row, step) in failed.items()]

    def _circuit(self, key: str, row: dict, step: dict, tries) -> Mistake:
        raw = row["source"]
        steps = row["result"]["por_paso"]
        number = next(i for i, s in enumerate(steps, 1) if s["id"] == step["id"])
        first = next(s for s in steps if _step_verdict(s) is False)
        goal = next(o for o in raw["objetivos"] if o["id"] == step["id"])
        block = raw.get("bloque", "")
        name = step["magnitud"] if goal.get("magnitud") else step["id"]
        where = _sentences([*(t for t in step["notas"] if not t.startswith("unidad convertida")),
                             *(m.partition(": ")[2] for m in row["result"]["errores_tipicos"]
                                              if m.startswith(step["id"] + ": "))])
        if first["id"] != step["id"]:
            where.append(f"En ese intento, el primer apartado fallado fue «{first['id']}».")
        kinds = {CIRCUIT_TYPES.get(e, "Error típico del ejercicio") for e in step["errores"]}
        kind = N.UNITS if step["estado"] == "dimension" else "Cifras significativas" if step["estado"] == "cifras" \
            else kinds.pop() if len(step["errores"]) == 1 else N.UNCLASSIFIED
        ask = goal.get("afirmacion") or goal.get("pregunta") or ""
        return Mistake(
            key, CIRCUITS, f"{raw.get('id', '').split('/')[0]} · apartado {number} de {len(steps)}", *LAB_SUBJECTS[CIRCUITS],
            circuit_concepts.NOMBRES.get(block, NO_CONCEPT),
            raw["enunciado"] + (f"\n{ask}" if ask else "") + f"\nSe pide: {name}",
            comma(step["dado"] or ""), comma(step["esperado"]), ENGINE if row["generated"] else GIVEN_KEY,
            "circuits_partial" if Decimal(step["puntos"]) > 0 else step["estado"], kind, comma(" ".join(where)), _day(row["at"]),
            self._review(key, tries),
            Redo("fields", (Field(step["id"], name, goal.get("tipo", "numerico")),)),
            data=tuple((k, comma(v)) for k, v in raw.get("datos", {}).items()),
            concept_ref=circuit_concepts.concepto_de(block) or "", exercise=row["exercise"], source=raw,
            title=f"{name} · {raw['enunciado']}")

    def method(self, m: Mistake) -> list[str]:
        """Las cuentas hasta el apartado fallado, como las da el corrector de Circuitos."""
        if m.origin == SOLVER:
            from academic_core.application.circuit_desk import answer
            steps = answer(m.source["netlist"], m.source["ask"]).steps
            return [comma("\n".join([s["rule"], *map(str, s["lines"])])) for s in steps if s["rule"] or s["lines"]]
        if m.origin in DRILLS:
            X = drill_of(m.origin)
            return [comma(t) for t in X.told(X.unpack(m.source))]
        if m.origin != CIRCUITS:
            return []
        try:
            goal = m.redo.fields[0].name
            tip = next(o.get("pista", "") for o in m.source["objetivos"] if o["id"] == goal)
            return ([tip] if tip else []) + [comma(t) for t in self.circuits.pista(m.source, goal, 3).splitlines()]
        except AcademicCoreError:
            return []

    # Lógica digital
    def _digital(self) -> list[Mistake]:
        groups: dict[str, list[dict]] = {}
        for row in self.repo.answers(DIGITAL):
            verdict = {"correcto": True, "incorrecto": False, "incumple": False}.get(row["result"]["veredicto"])
            if verdict is None or (verdict and row["hint"]):  # con pistas no cuenta como acierto
                continue
            groups.setdefault(row["exercise"], []).append(row | {"ok": verdict})
        out = []
        for exercise, rows in groups.items():
            wrong = [r for r in rows if not r["ok"]]
            if not wrong:
                continue
            row, key = wrong[-1], f"{DIGITAL}|{exercise}"
            raw, result = row["source"], row["result"]
            block, measures = raw.get("bloque", ""), result["medidas"]
            text = raw.get("entrega") == "expresion"
            gates = measures.get("puertas") or 0
            broken = result["veredicto"] == "incumple"
            where = " ".join([result["mensaje"], *(f"{i}." for i in result["incumplimientos"] if i not in result["mensaje"])])
            out.append(Mistake(
                key, DIGITAL, digital_concepts.NOMBRES.get(block, raw.get("id", "")), *LAB_SUBJECTS[DIGITAL],
                digital_concepts.NOMBRES.get(block, NO_CONCEPT), raw["enunciado"],
                row["answer"] if text else f"Circuito con {gates} puerta{'' if gates == 1 else 's'}",
                _digital_solution(raw), ENGINE if row["generated"] else GIVEN_KEY,
                "digital_constraint" if broken else "digital_incorrect", CONSTRAINT if broken else N.UNCLASSIFIED, where,
                _day(row["at"]), self._review(key, ((r["at"], r["ok"]) for r in rows)),
                Redo("fields", (Field("answer", "Expresión", "p. ej. A'B + C"),)) if text else
                Redo("none", note="Se rehace dibujando el circuito: guarda el ejercicio y ábrelo en Lógica digital › "
                                  "Ejercicios. Si lo aciertas allí sin pistas, cuenta aquí."),
                concept_ref=digital_concepts.concepto_de(block) or "", exercise=exercise, source=raw))
        return out

    # Aeroespacial
    def _aero(self) -> list[Mistake]:
        groups: dict[tuple[str, str], list[dict]] = {}
        for row in self.repo.aero():
            groups.setdefault((row["student_id"], row["clave"]), []).append(row)
        out = []
        for (student, name), rows in groups.items():
            wrong = [r for r in rows if not r["correcta"]]
            if not wrong:
                continue
            try:
                ex = self.aero.get(name, student)
            except ConfigurationError:  # ejercicio propio ya borrado: no hay enunciado que enseñar
                continue
            row, key = wrong[-1], f"{AERO}|{name}"
            expected, given = Decimal(row["valor_motor"]), _decimal(row["respuesta"])
            tolerance = self.aero.tolerance

            def accepts(value: Decimal, right: Decimal = expected) -> bool:
                return abs(value - right) <= abs(right) * tolerance
            kind, why = N.relation(given, expected, accepts) if given is not None else (N.UNCLASSIFIED, "")
            out.append(Mistake(
                key, AERO, name, *LAB_SUBJECTS[AERO], "Transferencias y maniobras", ex.statement,
                f"{comma(row['respuesta'])} {ex.unit}", f"{figures(expected)} {ex.unit}", ENGINE, "value_mismatch", kind,
                why, _day(row["creado"]), self._review(key, ((r["creado"], bool(r["correcta"])) for r in rows)),
                Redo("fields", (Field("answer", "Respuesta", f"número, en {ex.unit}"),)), source={"student": student, "key": name}))
        return out

    # Circuitos › Resolver, «Comprueba tu resultado»
    def note_solver(self, netlist: str, ask: str, given: str, right: float, unit: str, ok: bool, why: str) -> None:
        """Apunta lo comprobado en Resolver. Solo entra en el cuaderno si alguna vez falló."""
        exercise = hashlib.sha256(f"{netlist}|{ask}".encode()).hexdigest()
        self.repo.record(SOLVER, "", exercise, hashlib.sha256(given.encode()).hexdigest(),
                         {"netlist": netlist, "ask": ask, "unit": unit, "right": right}, given, {"ok": ok, "why": why}, True)

    def _solver(self) -> list[Mistake]:
        from academic_core.application.circuit_desk import parse_given
        groups: dict[str, list[dict]] = {}
        for row in self.repo.answers(SOLVER):
            groups.setdefault(row["exercise"], []).append(row)
        out = []
        for exercise, rows in groups.items():
            wrong = [r for r in rows if not r["result"]["ok"]]
            if not wrong:
                continue
            row, key = wrong[-1], f"{SOLVER}|{exercise}"
            src = row["source"]
            given = Decimal(repr(parse_given(row["answer"], src["unit"])))
            right = Decimal(repr(float(src["right"])))
            kind = N.relation(given, right, lambda v, r=right: abs(v - r) <= abs(r) / 100)[0]
            out.append(Mistake(
                key, SOLVER, "Circuito comprobado en Resolver", *LAB_SUBJECTS[SOLVER], NO_CONCEPT,
                f"En este circuito:\n{src['netlist']}\nSe pide: {src['ask']}", comma(row["answer"]), comma(magnitud(src["right"], src["unit"])),
                ENGINE, "value_mismatch", kind, row["result"]["why"], _day(row["at"]),
                self._review(key, ((r["at"], bool(r["result"]["ok"])) for r in rows)),
                Redo("fields", (Field("answer", src["ask"], f"número con su unidad{', en ' + src['unit'] if src['unit'] else ''}"),)),
                exercise=exercise, source=src, title=f"{src['ask']} · {len(src['netlist'].splitlines())} líneas de circuito"))
        return out

    # Matemáticas › Ejercicios, y los que se generan en Practicar
    def note_math(self, drill, given: str, ok: bool, why: str) -> None:
        """Apunta lo contestado. Solo entra en el cuaderno si alguna vez falló."""
        self._note(MATH, drill, given, ok, why)

    def note_physics(self, drill, given: str, ok: bool, why: str) -> None:
        self._note(PHYSICS, drill, given, ok, why)

    def note_signals(self, drill, given: str, ok: bool, why: str) -> None:
        self._note(SIGNALS, drill, given, ok, why)

    def _note(self, lab: str, drill, given: str, ok: bool, why: str) -> None:
        X = drill_of(lab)
        kept = X.pack(drill)
        self.repo.record(lab, "", X.digest(kept), hashlib.sha256(given.encode()).hexdigest(), kept, given, {"ok": ok, "why": why}, True)

    def _drills(self, lab: str) -> list[Mistake]:
        X = drill_of(lab)
        groups: dict[str, list[dict]] = {}
        for row in self.repo.answers(lab):
            groups.setdefault(row["exercise"], []).append(row)
        out = []
        for exercise, rows in groups.items():
            wrong = [r for r in rows if not r["result"]["ok"]]
            if not wrong:
                continue
            row, key = wrong[-1], f"{lab}|{exercise}"
            d, why = X.unpack(row["source"]), row["result"]["why"]
            out.append(Mistake(
                key, lab, f"{dict(X.TOPICS)[d.topic]}, dificultad {dict(X.LEVELS)[d.level].lower()}", *LAB_SUBJECTS[lab], dict(X.TOPICS)[d.topic],
                drill_text(d), comma(pretty(row["answer"])), comma(X.said(d)), ENGINE,
                "symbolic_mismatch" if lab == MATH and d.made.tipo == "expresion" else "value_mismatch", N.SIGN if why == X.SIGN else N.UNCLASSIFIED, why, _day(row["at"]),
                self._review(key, ((r["at"], bool(r["result"]["ok"])) for r in rows)),
                Redo("fields", (Field("answer", "Respuesta", d.write),)), exercise=exercise, source=row["source"]))
        return out

    @staticmethod
    def _check_drill(m: Mistake, answer: dict) -> tuple[bool | None, str]:
        X = drill_of(m.origin)
        try:
            r = X.check(X.unpack(m.source), str(answer.get("answer", "")))
        except AcademicCoreError as exc:
            why = str(exc).split(": ", 1)[-1]
            return None, why[:1].upper() + why[1:] + "."
        return r.right, f"Correcto. {r.text}".strip() if r.right else f"Todavía no. {r.text}"

    # -- repaso --------------------------------------------------------------------------------
    def check(self, m: Mistake, answer: dict) -> Checked:
        """Corrige con el corrector de donde salió la pregunta y lo apunta. ``answer``: casilla → texto o
        ``{"selected": [n…]}``."""
        try:
            ok, why = {PRACTICE: self._check_practice, LIBRARY: self._check_practice, CIRCUITS: self._check_circuit, DIGITAL: self._check_digital,
                       AERO: self._check_aero, SOLVER: self._check_solver, **dict.fromkeys(DRILLS, self._check_drill)}[m.origin](m, answer)
        except (AcademicCoreError, DomainError, UnitError) as exc:
            return Checked(None, f"No se ha podido corregir: {exc}")
        if ok is not None:
            self.repo.add_try(m.key, json.dumps(answer, ensure_ascii=False), ok)
        return Checked(ok, why)

    def mark_known(self, m: Mistake) -> None:
        self.repo.mark_known(m.key)

    def unmark_known(self, m: Mistake) -> None:
        self.repo.unmark_known(m.key)

    def _check_practice(self, m: Mistake, answer: dict) -> tuple[bool | None, str]:
        raw = json.loads(m.source["canonical_json"])
        kind, spec = raw["qtype"], raw["answer_spec"]
        payload = payload_of(raw, m.redo, answer)
        if isinstance(payload, str):
            return None, payload
        verdict = correct_answer(_question_from_snapshot(m.source), payload)
        if verdict.is_correct is None:
            return None, "El corrector no puede decidir si es correcta."
        if verdict.is_correct:
            tolerance = f" (dentro de la tolerancia, ±{comma(spec['tolerance'])}{' ' + spec['unit'] if spec.get('unit') else ''})" \
                if verdict.reason == "tolerance_match" else ""
            return True, f"Correcto{tolerance}."
        row = {**m.source, "reason": verdict.reason, "qtype": kind}
        why = self._practice_type(row, raw, payload)[1]
        return False, f"Todavía no. {why}".strip()

    def _check_circuit(self, m: Mistake, answer: dict) -> tuple[bool | None, str]:
        goal = m.redo.fields[0].name
        if not str(answer.get(goal, "")).strip():
            return None, "Escribe una respuesta."
        result = self.circuits.corrige(m.source, {goal: answer[goal]})
        step = next(s for s in result["por_paso"] if s["id"] == goal)
        verdict = _step_verdict(step)
        why = " ".join(_sentences([*step["notas"], *(t.partition(": ")[2] for t in result["errores_tipicos"])]))
        if verdict is None:
            return None, comma(why) or "El corrector no puede decidir si es correcta."
        return verdict, ("Correcto. " if verdict else "Todavía no. ") + comma(why)

    def _check_digital(self, m: Mistake, answer: dict) -> tuple[bool | None, str]:
        if not str(answer.get("answer", "")).strip():
            return None, "Escribe una respuesta."
        r = self.digital.corrige(m.source, answer["answer"])
        if r["veredicto"] not in ("correcto", "incorrecto", "incumple"):
            return None, str(r["mensaje"])
        ok = r["veredicto"] == "correcto"
        return ok, "Correcto." if ok else f"Todavía no. {r['mensaje']}"

    def _check_aero(self, m: Mistake, answer: dict) -> tuple[bool | None, str]:
        given = _decimal(answer.get("answer", ""))
        if given is None:
            return None, "Escribe solo el número, por ejemplo 1234,5."
        r = self.aero.grade(m.source["key"], str(given), m.source["student"])
        if not r.verified:
            return None, "El motor no ha podido verificar su propio resultado."
        if r.correct:
            return True, f"Correcto (dentro del ±{comma(str((self.aero.tolerance * 100).normalize()))} %)."

        def accepts(value: Decimal) -> bool:
            return abs(value - r.engine_value) <= abs(r.engine_value) * self.aero.tolerance
        return False, f"Todavía no. {N.relation(given, r.engine_value, accepts)[1]}".strip()

    @staticmethod
    def _check_solver(m: Mistake, answer: dict) -> tuple[bool | None, str]:
        from academic_core.application.circuit_desk import check
        try:
            r = check(m.source["right"], str(answer.get("answer", "")), m.source["unit"])
        except ValueError as exc:
            return None, str(exc)[:1].upper() + str(exc)[1:] + "."
        return r["ok"], r["text"] if r["ok"] else f"Todavía no. {r['text']}"

    # -- enlaces ---------------------------------------------------------------------------------
    def project_of(self, m: Mistake) -> tuple[str, str]:
        """``(id, nombre)`` del proyecto que tiene adjunto ese ejercicio corregido."""
        if m.origin == CIRCUITS and self.projects is not None:
            for p in self.projects.all():
                for lab, name in self.projects.labs_of(p.stable_id):
                    if lab != "circuits":
                        continue
                    for item in self.projects.engineering.adjuntos(name, "ejercicio"):
                        try:
                            if json.loads(item["contenido"]).get("digest") == m.exercise:
                                return p.stable_id, self.projects.details(p.stable_id).short or p.title
                        except (ValueError, AttributeError):
                            continue
        return "", ""

    def exercise_json(self, m: Mistake) -> str:
        """El ejercicio digital, para abrirlo en Lógica digital."""
        return json.dumps(m.source, ensure_ascii=False, indent=1)


# -- textos y lectura de respuestas --------------------------------------------------------------
def _sentences(texts: Iterable[str]) -> list[str]:
    return [t[0].upper() + t[1:] + ("" if t[-1] in ".?!" else ".") for t in texts if t]


def payload_of(raw: dict, redo: Redo, answer: dict) -> dict | str:
    """La carga de F9 de lo escrito en las casillas de una pregunta de banco, o por qué no se puede leer."""
    kind, spec = raw["qtype"], raw["answer_spec"]
    if kind in ("multiple_choice", "true_false"):
        chosen = [int(i) for i in answer.get("selected", ())]
        if not chosen:
            return "Elige una respuesta."
        return {"selected": chosen} if kind == "multiple_choice" else {"answer": chosen == [0]}
    if any(not str(answer.get(f.name, "")).strip() for f in redo.fields):
        return "Escribe una respuesta." if len(redo.fields) == 1 else "Falta algún apartado por contestar."
    if kind == "numeric":
        return _read(answer["value"], spec.get("unit", ""))
    if kind == "circuit":
        out = {}
        for f in redo.fields:
            entry = _read(answer[f.name], f.unit)
            if isinstance(entry, str):
                return f"{f.name}: {entry}"
            out[f.name] = entry
        return {"quantities": out}
    name = {"symbolic": "expression", "digital_circuit": "expression", "short_text": "text"}[kind]
    return {name: answer["value"].strip()}


def _step_verdict(step: dict) -> bool | None:
    points, most = Decimal(step["puntos"]), Decimal(step["maximo"])
    if points == most:
        return True
    return None if step["estado"] in ("sin_respuesta", "no_verificado", "ilegible", "arrastrado", "respaldo") else False


def _read(text: str, unit: str) -> dict | str:
    """La carga de F9 de un número con su unidad, o por qué no se puede leer."""
    try:
        r = lee(str(text))
    except RespuestaIlegible as exc:
        return f"No se entiende la respuesta ({exc}). Escribe, por ejemplo, 4,545 V o -0,8."
    if unit and r.sin_unidad:
        return f"Falta la unidad: la respuesta va en {unit}."
    if not unit and not r.sin_unidad:
        return "Esta magnitud no lleva unidad."
    return {"value": str(r.valor), "unit": r.unidad.symbol if r.unidad else r.especial} if unit else {"value": str(r.valor)}


def _in_unit(answer: dict, unit: str) -> Decimal | None:
    value = _decimal(answer.get("value"))
    if value is None or not unit or not answer.get("unit"):
        return value
    try:
        return value * parse_unit(answer["unit"]).factor / parse_unit(unit).factor
    except UnitError:
        return None


def _with_unit(entry: dict) -> str:
    return comma(f"{entry.get('value', '')} {entry.get('unit', '')}".strip())


def _answer_text(raw: dict, answer: dict) -> str:
    kind, spec = raw.get("qtype"), raw.get("answer_spec", {})
    if kind == "multiple_choice":
        return "; ".join(str(spec["options"][i]) for i in answer.get("selected", ()))
    if kind == "true_false":
        return "Verdadero" if answer.get("answer") else "Falso"
    if kind == "numeric":
        return _with_unit(answer)
    if kind == "circuit":
        return "; ".join(f"{k} = {_with_unit(v)}" for k, v in sorted(answer.get("quantities", {}).items()))
    if "circuit" in answer:
        return f"Circuito con {len(answer['circuit'].get('elements') or {})} elementos"
    return str(answer.get("expression") or answer.get("text") or json.dumps(answer, ensure_ascii=False))


def _right_text(raw: dict) -> tuple[str, str]:
    """La respuesta correcta y de dónde sale."""
    kind, spec = raw.get("qtype"), raw.get("answer_spec", {})
    if kind == "multiple_choice":
        return "; ".join(str(spec["options"][i]) for i in spec["correct"]), BANK
    if kind == "true_false":
        return "Verdadero" if spec["answer"] else "Falso", BANK
    if kind == "numeric":
        margin = f" (se acepta ±{comma(spec['tolerance'])})" if "tolerance" in spec else ""
        return _with_unit(spec) + margin, BANK
    if kind == "digital_circuit":
        return _digital_solution(json.loads(spec["ejercicio"])), BANK
    if kind == "circuit":  # el banco no la trae: la calcula el simulador al corregir
        return "", ENGINE
    return str(spec.get("expression") or spec.get("expected") or ""), BANK


def _digital_solution(raw: dict) -> str:
    solution = raw.get("solucion") or {}
    if solution.get("expresion"):
        return solution["expresion"]
    return "; ".join(f"{k} = {v}" for k, v in (solution.get("ecuaciones") or {}).items())


def _practice_redo(raw: dict) -> Redo:
    kind, spec = raw["qtype"], raw["answer_spec"]
    if kind == "multiple_choice":
        return Redo("one" if len(spec["correct"]) == 1 else "many", options=tuple(str(o) for o in spec["options"]))
    if kind == "true_false":
        return Redo("one", options=("Verdadero", "Falso"))
    if kind == "circuit":
        return Redo("fields", tuple(Field(q["name"], q["name"], unit=q.get("unit", "")) for q in spec["quantities"]))
    if kind == "structured":
        return Redo("none", note="El banco no trae la respuesta de esta pregunta: solo la puedes corregir tú.")
    if kind == "digital_circuit" and json.loads(spec["ejercicio"]).get("entrega") != "expresion":
        return Redo("none", note="Esta pregunta se contesta con un circuito dibujado y eso todavía no se puede entregar aquí.")
    return Redo("fields", (Field("value", "Expresión" if kind in ("symbolic", "digital_circuit") else "Respuesta",
                                 unit=spec.get("unit", "") if kind == "numeric" else ""),))
