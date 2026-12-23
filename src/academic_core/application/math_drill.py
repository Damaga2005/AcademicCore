# SPDX-License-Identifier: MIT
"""Ejercicios de Matemáticas: pedir uno, leer lo que se contesta, corregirlo y enseñar la solución. Los genera y los corrige el motor (``mathlab.ejercicios``)."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import asdict, dataclass, field
from fractions import Fraction
from math import isqrt

from academic_core.application import math_solver as M
from academic_core.application.math_entry import statement, tex
from academic_core.application.math_text import pretty
from academic_core.domain.circuits.mathlab import ejercicios as EJ
from academic_core.errors import AcademicCoreError, ValidationError

TOPICS = (("limites", "Límites"), ("derivadas", "Derivadas"), ("integrales", "Integrales"), ("ecuaciones", "Ecuaciones"), ("numeros complejos", "Números complejos"), ("series", "Series"), ("varias variables", "Varias variables"), ("ecuaciones diferenciales", "Ecuaciones diferenciales"),
          ("transformadas", "Transformadas"), ("algebra lineal", "Álgebra lineal"), ("espacios vectoriales", "Espacios vectoriales"), ("probabilidad", "Probabilidad"), ("aritmetica modular", "Aritmética modular"))
LEVELS = (("facil", "Fácil"), ("media", "Media"), ("dificil", "Difícil"))
#: Cómo se escribe cada clase de respuesta.
_WRITE = {"numero": "un número: 3/2, sqrt(2), ln(3)…", "expresion": "una expresión: 4*x^3", "conjunto": "todas, separadas: 1; −2", "vector": "en orden: 1, −2, 3", "matriz": "por filas: 1, 2; 3, 4"}


SIGN = "Repasa el signo."


@dataclass
class Drill:
    topic: str
    level: str
    seed: int
    ask: str                                                # el encargo
    tex: str                                                # la fórmula del enunciado, si se dibuja aparte
    write: str                                              # cómo se contesta
    hints: list[str]
    subject: str
    op: str = ""
    entry: object = None
    made: EJ.Ejercicio | None = field(default=None, repr=False)


@dataclass(frozen=True)
class Mark:
    right: bool
    title: str
    text: str


def make(topic: str, level: str, seed: int) -> Drill:
    if topic not in dict(TOPICS) or level not in dict(LEVELS):
        raise ValidationError("BAD_INPUT: no hay ejercicios de ese tema o dificultad")
    ex = EJ.genera(topic, level, seed)
    op, entry = ex.origen or ("", None)
    drawn = statement(op, entry) if ex.pide else ""
    write = {"complejo": "a + bi: 3/2 − 2i", "primitiva": "una expresión: x^4/4 + C"}.get(ex.propiedad, _WRITE[ex.tipo])
    if ex.tipo == "expresion" and not ex.propiedad and EJ._num(ex.solucion) is not None:
        write = _WRITE["numero"]
    letter = next((v for v in "xyzts" if ex.tipo == "expresion" and not ex.propiedad and re.search(rf"(?<![A-Za-z]){v}(?![A-Za-z])", str(ex.solucion))), "")
    if letter and letter != "x":
        write = f"una expresión en {letter}"
    return Drill(topic, level, seed, ex.pide if drawn else ex.enunciado, drawn, write, list(ex.pistas), ex.asignatura, op, entry, ex)


def _rows(text: str) -> list[list[str]]:
    """«1, 2; 3, 4», «[[1, 2], [3, 4]]», «(1, 2), (3, 4)», «x = 1, y = 2» o una fila por renglón."""
    t = text.strip().replace("−", "-")
    if re.match(r"^[\[(]\s*[\[(]", t) or re.search(r"[\])]\s*,\s*[\[(]", t):
        parts = re.findall(r"[\[(]([^\[\]]*?)[\])](?=\s*(?:[,\])]|$))", t)
    else:
        if re.fullmatch(r"[\[({].*[\])}]", t, re.S):
            t = t[1:-1]
        parts = [p for p in re.split(r"[;\n]", t) if p.strip()]
    return [[c.split("=")[-1].strip() for c in (p.split(",") if "," in p else p.split())] for p in parts]


def read(ex: EJ.Ejercicio, text: str) -> object:
    if not text.strip():
        raise ValidationError("BAD_INPUT: escribe tu respuesta")
    text = text.replace("−", "-").strip()
    if ex.tipo == "matriz":
        return _rows(text)
    if ex.tipo == "vector":
        return [[c for r in _rows(text) for c in r]]
    if ex.tipo == "conjunto":
        return re.sub(r"\s+(?:y|o)\s+", ";", text)
    text = re.sub(r"^\s*(?:[A-Za-z]'*\s*(?:\([a-z]\))?)\s*=\s*", "", text)          # «x = 3», «y(t) = …»
    return re.sub(r"(?<=\d),(?=\d)", ".", text)


def check(drill: Drill, text: str) -> Mark:
    """Corrige. Lo que no se entiende es un error, no un fallo."""
    ex = drill.made
    given = read(ex, text)
    v = EJ.corrige(ex, given)
    if v.correcto:
        return Mark(True, "Correcto", {"numerico": "Coincide en los puntos probados; no es una demostración."}.get(_seal(v), "Es lo mismo que la solución." if not ex.propiedad else M.said(v.detalle if ex.propiedad.startswith("orto") else "")))
    return Mark(False, "No es correcto", _why(ex, given, v))


def _seal(v: EJ.Veredicto) -> str:
    from academic_core.domain.circuits.mathlab import verify as V
    return "numerico" if v.sello == V.NUMERIC_ONLY else ""


def _why(ex: EJ.Ejercicio, given: object, v: EJ.Veredicto) -> str:
    """Qué falla, sin descubrir la solución."""
    if ex.propiedad in ("primitiva",):
        return "Al derivar lo que has escrito no sale la función."
    if ex.propiedad == "ortonormal":
        return "No es una base ortonormal: los vectores tienen que ser perpendiculares y de módulo 1. Escribe las raíces exactas, como 1/sqrt(2)."
    if ex.propiedad:
        return M.said(v.detalle)
    if ex.tipo == "numero":
        a, b = EJ._num(given), EJ._num(ex.solucion)
        if b and abs(a - b) < 0.01 * abs(b):
            return "Estás muy cerca: escribe el valor exacto, o más decimales."
        if b and abs(a + b) < 1e-9 * abs(b):
            return SIGN
        return "Ese no es el valor."
    if ex.tipo == "conjunto":
        mine, good = EJ._elementos(given), EJ._elementos(ex.solucion)
        hit = sum(any(abs(x - y) <= 1e-9 * max(1.0, abs(x)) for y in good) for x in mine)
        if hit == len(mine):
            return "Lo que has escrito vale, pero falta alguna."
        return "Ninguno de los valores vale." if not hit else f"Solo {'vale uno' if hit == 1 else f'valen {hit}'} de los {len(mine)}."
    if ex.tipo in ("matriz", "vector"):
        good = [list(r) for r in ex.solucion]
        if [len(r) for r in given] != [len(r) for r in good]:
            return f"Se piden {len(good[0])} números." if ex.tipo == "vector" else f"La respuesta es de {len(good)} × {len(good[0])}."
        wrong = [(i, j) for i, r in enumerate(good) for j, c in enumerate(r) if (n := EJ._num(given[i][j])) is None or abs(n - EJ._num(c)) > 1e-9 * max(1.0, abs(n))]
        unread = next((given[i][j] for i, j in wrong if EJ._num(given[i][j]) is None), None)
        if unread is not None:
            raise ValidationError(f"BAD_INPUT: no entiendo «{unread}» como número")
        if len(wrong) == 1:
            i, j = wrong[0]
            return f"Casi: está mal el {j + 1}.º." if ex.tipo == "vector" else f"Casi: está mal la fila {i + 1}, columna {j + 1}."
        return f"Hay {len(wrong)} valores mal."
    return "No es equivalente a la solución."


def answer(drill: Drill) -> list[dict]:
    """La solución, para dibujarla."""
    ex = drill.made
    if ex.tipo in ("matriz", "vector"):
        rows = [[_short(c) for c in r] for r in ex.solucion]
        body = r" \\ ".join(" & ".join(tex(c) or c for c in r) for r in rows)
        return [{"tex": rf"\begin{{pmatrix}}{body}\end{{pmatrix}}", "text": "; ".join(", ".join(r) for r in rows)}]
    values = ex.solucion if isinstance(ex.solucion, list) else [ex.solucion]
    return [{"tex": tex(str(v)) if ex.propiedad != "complejo" else "", "text": str(v)} for v in values]


def _short(v: object) -> str:
    """Un decimal que es una raíz, como raíz: 0,7071… es 1/√2."""
    if not isinstance(v, float):
        return str(v)
    q = Fraction(v * v).limit_denominator(10_000)
    if abs(float(q) - v * v) > 1e-12:
        return repr(v)
    up, down = isqrt(q.numerator), isqrt(q.denominator)
    top = str(up) if up * up == q.numerator else f"sqrt({q.numerator})"
    low = str(down) if down * down == q.denominator else f"sqrt({q.denominator})"
    return ("-" if v < 0 else "") + (top if low == "1" else f"{top}/{low}")


def steps(drill: Drill) -> list[dict]:
    """Los pasos del motor. Vacío si la operación no los da."""
    if not drill.op:
        return []
    try:
        return M.at_level(M.solve(drill.op, drill.entry).steps, "paso")
    except AcademicCoreError:
        return []


def told(drill: Drill) -> list[str]:
    """Los pasos en texto, para el cuaderno y para Practicar. Sin las comprobaciones del motor, que no son parte de la cuenta."""
    rows = [s for s in steps(drill) if s["kind"] != "verificacion"]
    return ["\n".join(pretty(t) for t in (s["title"], s["plain"], s["why"]) if t) for s in rows]


def said(drill: Drill) -> str:
    """La solución en un renglón."""
    return "; ".join(pretty(r["text"]) for r in answer(drill))


def pack(drill: Drill) -> dict:
    """El ejercicio entero, para guardarlo: si mañana el generador cambia, este sigue siendo el mismo."""
    keep = {k: v for k, v in asdict(drill.made).items() if k != "solucion_pasos"}
    return json.loads(json.dumps(keep | {"nivel": drill.level, "semilla": drill.seed, "encargo": drill.ask, "tex": drill.tex, "escribe": drill.write}, ensure_ascii=False))


def unpack(kept: dict) -> Drill:
    own = {k: v for k, v in kept.items() if k not in ("nivel", "semilla", "encargo", "tex", "escribe")}
    ex = EJ.Ejercicio(**(own | {"pistas": tuple(own["pistas"]), "origen": tuple(own["origen"])}))
    op, entry = ex.origen or ("", None)
    return Drill(ex.tema, kept["nivel"], kept["semilla"], kept["encargo"], kept["tex"], kept["escribe"], list(ex.pistas), ex.asignatura, op, entry, ex)


def digest(kept: dict) -> str:
    return hashlib.sha256(json.dumps([kept["enunciado"], kept["solucion"]], ensure_ascii=False).encode()).hexdigest()


__all__ = ["LEVELS", "TOPICS", "Drill", "Mark", "answer", "check", "digest", "make", "pack", "read", "said", "steps", "told", "unpack"]
