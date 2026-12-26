# SPDX-License-Identifier: MIT
"""Problemas de plantear ecuaciones, leídos con un modelo de lenguaje local: él escribe la ecuación y el motor la resuelve.

Aquí el modelo sí escribe (en Física y en Electrónica solo elige de una lista), así que se mira lo que ha puesto: solo letras, números, las cuatro operaciones, cuadrados y cubos; ningún
número que no esté en el enunciado; ningún dato sin usar; y la incógnita sin despejar, que resolverla es cosa del motor. Se le pide dos veces, de dos maneras: todo en
función de lo que se pregunta, y con una letra por cantidad.
"""

from __future__ import annotations

import ast
import re
from dataclasses import dataclass
from fractions import Fraction

from academic_core.application import math_solver as M
from academic_core.application.physics_detect import fold
from academic_core.application.statement_ai import Choose
from academic_core.errors import ValidationError

_NUMBER = r"[0-9]+([.][0-9]+)?"
_WORDS = {"mitad": 2, "doble": 2, "triple": 3, "tercio": 3, "tercera parte": 3, "cuadruple": 4, "cuarta parte": 4, "cuarto": 4, "quinta parte": 5, "quinto": 5, "sexta parte": 6, "decima parte": 10,
          "docena": 12, "un": 1, "una": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6, "siete": 7, "ocho": 8, "nueve": 9, "diez": 10}
#: lo que un enunciado da por sabido: la palabra que lo pide y el número
_KNOWN = ((r"patas?|ruedas?", 4), (r"triangulo", 180), (r"semanas?", 7), (r"horas?|minutos?", 60), (r"cuadrad\w+", 4))
_ONE = ("Traduces problemas de matemáticas a una sola ecuación. No la resuelvas ni calcules nada: escríbela con los números tal como salen en el enunciado, sin multiplicarlos ni sumarlos antes. "
        "x es justo la cantidad que se pregunta y es la única letra; las demás cantidades se escriben a partir de x. Si el enunciado no da datos bastantes, deja la ecuación vacía.")
_TWO = ("Traduces problemas de matemáticas a dos ecuaciones con dos letras. No las resuelvas ni calcules nada: escríbelas con los números tal como salen en el enunciado, sin multiplicarlos ni sumarlos antes. "
        "x es justo la cantidad que se pregunta; y es la otra cantidad que no se sabe. La primera ecuación dice una condición del enunciado y la segunda, otra. Si el enunciado no da datos bastantes, deja la lista vacía.")


@dataclass(frozen=True)
class Equation:
    text: str                                               # la ecuación, o varias separadas por «;»
    letter: str                                             # la que se pregunta
    means: str                                              # qué es, dicho por el modelo
    value: Fraction                                         # la única solución positiva, según el motor
    known: tuple[Fraction, ...] = ()                        # números que no están en el enunciado y se dan por sabidos

    @property
    def entry(self) -> dict:
        return {"ecuaciones": self.text} if ";" in self.text else {"ecuacion": self.text, "var": self.letter}

    @property
    def why(self) -> str:
        extra = f"; el {' y el '.join(str(v) for v in self.known)} no está en el enunciado" if self.known else ""
        return f"{self.letter} es «{self.means}»{extra}"


def worth(text: str) -> bool:
    """¿Es un problema contado, con una pregunta y algún número?"""
    return len(re.findall(r"[^\W\d_]{2,}", text)) >= 6 and bool(numbers(text)) and "?" in text and not re.search(r"\bd[xyt]\b|[∫∑√]|\bf\(", text)


def numbers(text: str) -> list[Fraction]:
    found = re.findall(r"(?<![\w.,])(\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:[.,]\d+)?)", text)
    return [Fraction(re.sub(r"\.(?=\d{3}(?:\D|$))", "", n).replace(",", ".") if re.match(r"\d{1,3}(\.\d{3})+", n) else n.replace(",", ".")) for n in found]


def _shape(letters: str) -> str:
    one = rf"({_NUMBER}|{_NUMBER} ?[{letters}(]|[{letters}])"
    return rf"^[ (-]*{one}([ +*/()=-]+{one})*[ )]*$"


def _tidy(equation: str) -> tuple[str, set[Fraction], set[str]] | None:
    """La ecuación con sus productos escritos, sus números y sus letras; o nada, si no lo es."""
    text = re.sub(r"(?<=[\dxyz)])\s*(?=[xyz(])", "*", equation.strip())
    sides = text.split("=")
    if len(sides) != 2:
        return None
    values: set[Fraction] = set()
    letters: list[set[str]] = []
    for side in sides:
        try:
            tree = ast.parse(side.strip(), mode="eval")
        except SyntaxError:
            return None
        letters.append(set())
        for node in ast.walk(tree):
            if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Pow):
                if not (isinstance(node.right, ast.Constant) and node.right.value in (2, 3)):
                    return None
            elif isinstance(node, ast.Constant) and type(node.value) in (int, float):
                values.add(Fraction(str(node.value)))
            elif isinstance(node, ast.Name) and node.id in ("x", "y", "z"):
                letters[-1].add(node.id)
            elif not isinstance(node, (ast.Expression, ast.BinOp, ast.UnaryOp, ast.Add, ast.Sub, ast.Mult, ast.Div, ast.Pow, ast.USub, ast.Load)):
                return None
    return text, values, letters[0] | letters[1]


def checked(equations: list[str], letter: str, means: str, text: str) -> Equation | None:
    """Lo que ha escrito el modelo, si pasa todas las comprobaciones y sale una sola solución positiva."""
    read = [_tidy(e) for e in equations]
    if not read or None in read:
        return None
    letters = set().union(*(r[2] for r in read))
    if letter not in letters or len(letters) != len(read):
        return None
    if any(re.fullmatch(rf"\s*{letter}\s*=[^{letter}xyz]*|[^{letter}xyz]*=\s*{letter}\s*", r[0]) for r in read):    # ya despejada: la cuenta la ha hecho él
        return None
    used, given, said = set().union(*(r[1] for r in read)), set(numbers(text)), fold(text)
    allowed = given | {Fraction(1), Fraction(2)} | {Fraction(v) for w, v in _WORDS.items() if re.search(rf"\b{w}s?\b", said)}
    known = {Fraction(v) for words, v in _KNOWN if re.search(rf"\b(?:{words})\b", said)} - allowed
    rates: set[Fraction] = set()
    if "%" in text or "por ciento" in said:
        rates = {v / 100 for v in given} | {1 - v / 100 for v in given} | {1 + v / 100 for v in given}
        allowed |= rates | {Fraction(100)}
    if not used <= allowed | known or any(v != 1 and v not in used and not {v / 100, 1 - v / 100, 1 + v / 100} & used & rates for v in given):
        return None
    try:
        rows = M.solve("resolver", {"ecuacion": read[0][0], "var": letter} if len(read) == 1 else {"ecuaciones": "; ".join(r[0] for r in read)}).rows
    except ValidationError:
        return None
    values = [Fraction(m[1]) for row in rows for m in [re.search(rf"(?:^|, ){letter} = (-?\d+(?:/\d+)?)(?=$|, [xyz] = )", row["text"].replace("−", "-"))] if m]
    good = {v for v in values if v > 0}
    if len(values) != len(rows) and len(read) == 1 or len(good) != 1:
        return None
    return Equation("; ".join(r[0] for r in read), letter, means.strip() or "lo que se pregunta", good.pop(), tuple(sorted(used & known)))


def in_one(choose: Choose, text: str) -> Equation | None:
    """Todo en función de lo que se pregunta."""
    short = {"type": "string", "maxLength": 60}
    fields = {"x_es": short, "las_demas": {"type": "string", "maxLength": 160}, "ecuacion": {"type": "string", "pattern": _shape("x")}}
    got = choose(_ONE, f"Enunciado: {text}\n\nPrimero di qué es x; luego, cómo se escriben las demás cantidades con x; y al final la ecuación.",
                 {"type": "object", "properties": fields, "required": list(fields)})
    return checked([str(got.get("ecuacion", ""))], "x", str(got.get("x_es", "")), text)


def in_two(choose: Choose, text: str) -> Equation | None:
    """Con otra letra para la otra cantidad."""
    short = {"type": "string", "maxLength": 60}
    fields = {"x_es": short, "y_es": short, "ecuaciones": {"type": "array", "items": {"type": "string", "pattern": _shape("xy")}, "maxItems": 2}}
    got = choose(_TWO, f"Enunciado: {text}\n\nPrimero di qué es x y qué es y; luego, las dos ecuaciones.", {"type": "object", "properties": fields, "required": list(fields)})
    rows = got.get("ecuaciones")
    return checked([str(e) for e in rows if str(e).strip()], "x", str(got.get("x_es", "")), text) if isinstance(rows, list) else None


def agreed(choose: Choose, text: str) -> Equation | None:
    """La ecuación, si por los dos caminos sale lo mismo: así se nota cuando la plantea para la persona que no es."""
    one = in_one(choose, text)
    two = in_two(choose, text) if one else None
    return one if two and two.value == one.value else None


def second(choose: Choose, text: str, op: str, entry: object) -> tuple[str, Equation | None]:
    """``same``, ``other`` o ``none``, frente a lo que ya se había leído. «other», solo si los dos caminos coinciden entre sí."""
    try:
        first = {v for row in M.solve(op, entry).rows for v in numbers(row["text"])} | {Fraction(m) for row in M.solve(op, entry).rows for m in re.findall(r"\b\d+/\d+\b", row["text"])}
    except (ValidationError, ZeroDivisionError):
        return "none", None
    before = None
    for way in (in_one, in_two):
        got = way(choose, text)
        if got and got.value in first:
            return "same", got
        if got is None or before and before.value != got.value:
            return "none", None
        before = before or got
    return "other", before


__all__ = ["Equation", "agreed", "checked", "in_one", "in_two", "numbers", "second", "worth"]
