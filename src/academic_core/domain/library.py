# SPDX-License-Identifier: MIT
"""UI-5 · Biblioteca: qué es cada archivo de una asignatura, los apartados de un examen y los intentos.

Los bytes, las versiones y la categoría siguen en ``course_material``/``resources``. Aquí está lo que se
añade y cómo se **propone** al importar a partir del nombre y del texto: es una heurística para revisar;
lo que no reconoce se queda vacío, no se inventa.
"""

from __future__ import annotations

import re
import unicodedata
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass, field, replace
from decimal import Decimal

from academic_core.domain.entities import DomainError

EXAMS, NOTES, PROBLEMS, LABS, BOOKS, OTHER = "ex", "ap", "ej", "pr", "li", "ot"
TABS = {EXAMS: "Exámenes", NOTES: "Apuntes", PROBLEMS: "Ejercicios", LABS: "Prácticas", BOOKS: "Libros", OTHER: "Otros"}
CATEGORY = {EXAMS: "examenes", NOTES: "apuntes", PROBLEMS: "problemas", LABS: "laboratorios", BOOKS: "libros", OTHER: "otros"}
TAB_OF = {**{v: k for k, v in CATEGORY.items()}, "teoria": NOTES, "guia_docente": OTHER}
EXAM_TYPES = {"final": "Final", "parcial": "Parcial", "reav": "Reevaluación"}
TERMS = {"T": "otoño", "P": "primavera"}
OFFICIAL, MATE = "oficial", "compañero"
SURE, HALF, LOW = "alta", "media", "baja"


@dataclass(frozen=True)
class Meta:
    """Lo que se sabe de un archivo además de su categoría. Vacío: sin indicar."""

    title: str = ""
    exam: str = ""       # EXAM_TYPES
    year: str = ""       # «2024-25»
    term: str = ""       # T | P
    topic: str = ""      # topic:…
    practice: int = 0
    source: str = ""     # Atenea, Wuolah…
    favourite: bool = False
    old: bool = False    # formato antiguo: no cuenta en «Preparar examen»
    answers: bool = False  # este archivo es la solución (o la lleva dentro)
    solution: str = ""   # recurso con la solución
    solution_by: str = OFFICIAL
    notes: str = ""
    position: int = 0

    def __post_init__(self) -> None:
        if self.exam and self.exam not in EXAM_TYPES:
            raise DomainError(f"tipo de examen desconocido: {self.exam!r}")
        if self.year and not valid_year(self.year):
            raise DomainError("el curso se escribe como 2024-25")
        if self.term and self.term not in TERMS:
            raise DomainError(f"cuatrimestre desconocido: {self.term!r}")
        if self.solution_by not in (OFFICIAL, MATE):
            raise DomainError(f"solución de origen desconocido: {self.solution_by!r}")
        if self.practice < 0:
            raise DomainError("el número de práctica no puede ser negativo")


@dataclass(frozen=True)
class Question:
    """Un apartado de un examen. ``official``: lo que da la solución, tal cual."""

    number: str
    text: str = ""
    points: Decimal | None = None
    topic: str = ""
    page: int = 0
    tool: str = ""       # herramienta de labs_catalog
    official: str = ""
    margin: Decimal = Decimal(1)  # % que se acepta si la oficial es un número

    def __post_init__(self) -> None:
        if not self.number.strip():
            raise DomainError("cada apartado necesita su número")
        if self.points is not None and (not self.points.is_finite() or self.points < 0):
            raise DomainError("los puntos no pueden ser negativos")
        if not self.margin.is_finite() or not 0 <= self.margin <= 50:
            raise DomainError("el margen va de 0 a 50 %")
        if self.page < 0:
            raise DomainError("la página empieza en 1")


@dataclass(frozen=True)
class Attempt:
    id: int
    at: str
    minutes: int | None
    scores: tuple[tuple[str, Decimal], ...]  # apartado → puntos
    total: Decimal
    seen: bool = False  # se miró la solución


@dataclass(frozen=True)
class Erratum:
    text: str
    at: str


@dataclass(frozen=True)
class File:
    subject_id: str
    resource_id: str
    category: str
    filename: str
    kind: str
    size: int
    added: str
    meta: Meta = Meta()
    questions: tuple[Question, ...] = ()
    errata: tuple[Erratum, ...] = ()
    attempts: tuple[Attempt, ...] = ()  # del más nuevo al más antiguo

    @property
    def tab(self) -> str:
        return TAB_OF.get(self.category, OTHER)

    @property
    def title(self) -> str:
        return self.meta.title or (EXAM_TYPES[self.meta.exam] if self.tab == EXAMS and self.meta.exam else stem(self.filename))

    @property
    def label(self) -> str:
        """«Final 24-25»: para nombrarlo fuera de su grupo."""
        return f"{self.title} {self.meta.year[2:]}" if self.tab == EXAMS and self.meta.year else self.title

    @property
    def mark(self) -> Decimal | None:
        return self.attempts[0].total if self.attempts else None


def fold(text: str) -> str:
    return re.sub("[\u0300-\u036f]", "", unicodedata.normalize("NFD", text)).lower()


def stem(filename: str) -> str:
    return re.sub(r"\.[A-Za-z0-9]{1,5}$", "", filename) or filename


def valid_year(text: str) -> bool:
    m = re.fullmatch(r"(\d{4})-(\d{2})", text)
    return bool(m) and (int(m[1]) + 1) % 100 == int(m[2])


def total(questions: Iterable[Question], scores: dict[str, Decimal]) -> Decimal:
    """La suma; un apartado sin puntuar vale 0, y no se admite más de lo que vale."""
    out, limits = Decimal(0), {q.number: q.points for q in questions}
    for number, value in scores.items():
        if number not in limits:
            raise DomainError(f"el examen no tiene el apartado {number}")
        if not value.is_finite() or value < 0 or (limits[number] is not None and value > limits[number]):
            raise DomainError(f"el apartado {number} va de 0 a {str(limits[number]).replace('.', ',')}"
                              if limits[number] is not None else f"la nota del apartado {number} no puede ser negativa")
        out += value
    return out


# -- importar: qué parece cada archivo -------------------------------------------------------------
@dataclass(frozen=True)
class SubjectName:
    id: str
    name: str
    code: str = ""
    acronym: str = ""


@dataclass(frozen=True)
class Guess:
    subject_id: str = ""
    category: str = ""
    meta: Meta = field(default_factory=Meta)
    topic: int = 0       # número de tema, para buscarlo en el temario
    level: str = LOW


_SMALL = {"i", "y", "e", "de", "del", "la", "el", "els", "les", "los", "las", "a", "en", "per", "para", "d", "l", "s"}
_MONTHS = {fold(m): n for n, names in enumerate((
    "gener gen enero ene", "febrer febrero feb", "marc marzo mar", "abril abr", "maig mayo may", "juny junio jun",
    "juliol julio jul", "agost agosto ago", "setembre septiembre sep set", "octubre oct", "novembre noviembre nov",
    "desembre diciembre des dic"), 1) for m in names.split()}
_EXAM = (("reav", r"reav\w*|recup\w*|reeval\w*|extraord\w*"), ("parcial", r"parcials?|parciales|control\w*|midterm|mig ?(curs|quadri)\w*"),
         ("final", r"finals?|finales"))
_KIND = ((OTHER, r"guia (docent|docente)"), (EXAMS, r"exam\w*"), (LABS, r"practi\w*|laborat\w*|lab|guio|guion"),
         (PROBLEMS, r"proble\w*|exerci\w*|ejerci\w*|colleccio|coleccion|seminari\w*"),
         (NOTES, r"apunt\w*|teoria|temas?|temes|transpar\w*|diapo\w*|slides|resum\w*|notes|notas|bloc|bloque"),
         (BOOKS, r"llibre|libro|book|isbn"))
_ANSWERS = r"sol|sols|soluci\w*|solved|resolt\w*|resuelt\w*|resolucio\w*"
_SOURCES = ("Atenea", "Wuolah", "Studocu")


def _has(pattern: str, text: str) -> re.Match | None:
    return re.search(rf"\b(?:{pattern})\b", text)


def words(text: str) -> str:
    """Minúsculas, sin acentos y con espacios entre letras y números: «QT24_final» → «qt 24 final»."""
    plain = re.sub(r"(?<=[a-z])(?=\d)|(?<=\d)(?=[a-z])", " ", fold(re.sub(r"(?<=[a-z])(?=[A-Z])", " ", text)))
    return " ".join(re.sub(r"[^a-z0-9]+", " ", plain).split())


def _academic(year: int, month: int) -> tuple[str, str]:
    first = year if month >= 9 else year - 1
    return f"{first}-{(first + 1) % 100:02d}", "T" if month in (9, 10, 11, 12, 1, 2) else "P"


def when(text: str) -> tuple[str, str]:
    """``(curso, cuatrimestre)`` de «2024-25», «QT24», «gener 2025» o «9-1-2025»; vacío lo que no conste."""
    plain = fold(text).replace("_", " ")
    if m := re.search(r"(?<!\d)(\d{1,2})[-/. ](\d{1,2})[-/. ](20\d\d)(?!\d)", plain):
        if 1 <= int(m[1]) <= 31 and 1 <= int(m[2]) <= 12:
            return _academic(int(m[3]), int(m[2]))
    spaced = words(text)
    if m := re.search(r"\bq ?([tp]) (\d\d)\b", spaced):
        year = 2000 + int(m[2])
        return (f"{year}-{(year + 1) % 100:02d}", "T") if m[1] == "t" else (f"{year - 1}-{year % 100:02d}", "P")
    if m := re.search(rf"\b({'|'.join(_MONTHS)}) (?:de |del )?(20\d\d)\b", spaced):
        return _academic(int(m[2]), _MONTHS[m[1]])
    term = "T" if _has(r"tardor|otono", spaced) else "P" if _has("primavera", spaced) else ""
    if m := re.search(r"(?<!\d)(20\d\d)[-/ ](?:20)?(\d\d)(?!\d)", plain):
        if (int(m[1]) + 1) % 100 == int(m[2]):
            return f"{m[1]}-{m[2]}", term
    if m := re.search(r"(?<![\d-])(\d\d)-(\d\d)(?![\d-])", plain):
        if (int(m[1]) + 1) % 100 == int(m[2]):
            return f"20{m[1]}-{m[2]}", term
    return "", term


def _initials(name: str) -> set[str]:
    parts = words(name).split()
    return {"".join(w[0] for w in parts), "".join(w[0] for w in parts if w not in _SMALL)}


def _subject(name: str, text: str, subjects: Iterable[SubjectName]) -> tuple[str, bool]:
    """``(asignatura, seguro)``. Con empate, ninguna."""
    found: Counter[str] = Counter()
    # sin partir por las mayúsculas: «SiS» daría «si», que son las siglas de otra
    file_words = set(re.split(r"[^a-z0-9]+", fold(name))) | set(words(name.lower()).split())
    for s in subjects:
        full = f" {words(s.name)} "
        found[s.id] = max(4 if s.code and re.search(rf"(?<!\d){re.escape(s.code)}(?!\d)", f"{name} {text}") else 0,
                          4 if full in f" {words(name)} " else 0,
                          3 if s.acronym and fold(s.acronym) in file_words else 0,
                          3 if full in f" {words(text)} " else 0,
                          2 if any(len(i) > 1 and i in file_words for i in _initials(s.name)) else 0)
    best = found.most_common(2)
    if not best or not best[0][1] or (len(best) > 1 and best[1][1] == best[0][1]):
        return "", False
    return best[0][0], best[0][1] >= 3


def _kind(text: str) -> tuple[str, str]:
    for exam, pattern in _EXAM:
        if _has(pattern, text):
            return EXAMS, exam
    return next((tab for tab, pattern in _KIND if _has(pattern, text)), ""), ""


def classify(filename: str, text: str, subjects: Iterable[SubjectName], subject_id: str = "") -> Guess:
    """``text``: el principio del documento. ``subject_id``: si ya se sabe (se importa desde su página)."""
    name, spaced, head = stem(filename), words(stem(filename)), words(text[:1500])
    found, sure = _subject(name, text[:1500], subjects)
    if subject_id:  # el alumno ya ha dicho cuál; si el archivo parece de otra, que lo mire
        found, sure = subject_id, found in ("", subject_id)
    tab, exam = _kind(spaced)
    named = bool(tab)
    if not tab:
        tab, exam = _kind(head)
    year, term = when(name) if tab == EXAMS else ("", "")
    if tab == EXAMS and not year:
        year, other = when(text[:600])
        term = term or other
    number = re.search(r"\b(?:temas?|temes|bloc|bloque|capitol|capitulo|unitat|unidad) (\d{1,2})\b", spaced)
    practice = re.search(r"\b(?:practica|practiques|practicas|lab|laboratori|laboratorio|pr|p) (\d{1,2})\b", spaced) if tab == LABS else None
    source = next((s for s in _SOURCES if _has(s.lower(), spaced)), "")
    meta = Meta(exam=exam, year=year, term=term, practice=int(practice[1]) if practice else 0, source=source,
                answers=bool(_has(_ANSWERS, spaced)) and tab in (EXAMS, PROBLEMS, LABS))
    complete = bool(year and exam) if tab == EXAMS else True
    level = LOW if not found or not tab else SURE if sure and named and complete else HALF
    category = "guia_docente" if tab == OTHER else CATEGORY.get(tab, "")
    return Guess(found, category, meta, int(number[1]) if number else 0, level)


def same_exam(a: Meta, b: Meta) -> bool:
    return bool(a.exam and a.year) and (a.exam, a.year, a.term) == (b.exam, b.year, b.term)


# -- preparar examen ----------------------------------------------------------------------------------
def frequency(exams: Iterable[File]) -> tuple[int, dict[str, int]]:
    """``(finales con apartados, tema → en cuántos cae)``, solo del formato actual."""
    finals = [f for f in exams if f.meta.exam == "final" and not f.meta.old and any(q.topic for q in f.questions)]
    return len(finals), dict(Counter(t for f in finals for t in {q.topic for q in f.questions if q.topic}))


def repeated(exams: Iterable[File], topic: str) -> list[tuple[str, list[tuple[File, Question]]]]:
    """Lo que ha caído de un tema, junto si el enunciado es el mismo; lo más repetido antes."""
    groups: dict[str, list[tuple[File, Question]]] = {}
    for f in exams:
        if not f.meta.old:
            for q in f.questions:
                if q.topic == topic:
                    groups.setdefault(words(q.text) or f"{f.resource_id}·{q.number}", []).append((f, q))
    return [(found[0][1].text or f"Ej. {found[0][1].number}", found)
            for found in sorted(groups.values(), key=lambda g: -len(g))]


def renumber(files: list[File], moved: str, before: str) -> dict[str, int]:
    """Posiciones tras soltar ``moved`` delante de ``before`` (al final si está vacío)."""
    ids = [f.resource_id for f in files if f.resource_id != moved]
    ids.insert(ids.index(before) if before in ids else len(ids), moved)
    return {rid: n for n, rid in enumerate(ids, 1)}


def with_meta(f: File, **changes) -> File:
    return replace(f, meta=replace(f.meta, **changes))
