# SPDX-License-Identifier: MIT
"""Ejercicios de Señales y sistemas: los pone ``signals_drill_forms`` con el motor, y aquí se lee lo contestado y se corrige."""

from __future__ import annotations

import ast
import hashlib
import json
import math
import re
from dataclasses import asdict, dataclass, field
from random import Random

from academic_core.application.discrete_system import num
from academic_core.application.signals_drill_forms import FORMS, LEVELS, TOPICS, said_complex
from academic_core.domain.signals.errors import SignalsError
from academic_core.errors import ValidationError

#: Lo que se admite de diferencia con el motor: se contesta con tres cifras.
CLOSE = 0.01
SIGN = "Repasa el signo."
_LONGEST = 400
_POWERS = {"G": 1e9, "M": 1e6, "k": 1e3, "K": 1e3, "": 1.0, "m": 1e-3, "µ": 1e-6, "μ": 1e-6, "u": 1e-6, "n": 1e-9}
#: las unidades que admite cada una, como sufijo sin prefijo
_BASE = {"Hz": ("Hz", 1.0), "µs": ("s", 1e6), "ms": ("s", 1e3), "V": ("V", 1.0), "bit/s": ("bit/s|bits/s|bps|b/s", 1.0)}
_PLAIN = {"dB": "dB", "muestras": "muestras|muestra", "bits": "bits|bit"}


@dataclass
class Drill:
    topic: str
    level: str
    seed: int
    ask: str
    tex: str
    write: str
    hints: list[str]
    subject: str
    kind: str
    value: object
    unit: str
    said: str
    solved: list[list[str]]
    slips: list[list] = field(default_factory=list)
    options: list[str] = field(default_factory=list)
    entry: list = field(default_factory=list)
    op: str = ""                                            # la pantalla donde se ve entero


@dataclass(frozen=True)
class Mark:
    right: bool
    title: str
    text: str


def _bad(text: str) -> ValidationError:
    return ValidationError(f"BAD_INPUT: {text}")


def _write(kind: str, unit: str, size: int) -> str:
    return {"seq": f"{size} números separados por espacios", "complex": "a + bj", "choice": "sí o no", "whole": "un número entero"}.get(kind, f"un número en {unit}, con tres cifras" if unit else "un número o una fracción, con tres cifras")


def make(topic: str, level: str, seed: int) -> Drill:
    if (topic, level) not in FORMS:
        raise _bad("no hay ejercicios de ese tema o dificultad")
    forms = FORMS[topic, level]
    try:
        made = forms[(seed - 1) % len(forms)](Random(f"{topic}|{level}|{seed}"))
    except SignalsError as exc:
        raise _bad(exc.message) from exc
    size = len(made.value) if made.kind == "seq" else 0
    return Drill(topic, level, seed, made.ask, "", _write(made.kind, made.unit, size), list(made.hints), "Señales y sistemas", made.kind, made.value, made.unit, made.said, [list(s) for s in made.steps],
                 [[list(v) if isinstance(v, tuple) else v, why] for v, why in made.slips], list(made.options), list(made.open), made.open[0] if made.open else "")


# ---------------------------------------------------------------- lo que se escribe

def _worth(node: ast.AST) -> complex:
    match node:
        case ast.Expression(body=body):
            return _worth(body)
        case ast.Constant(value=v) if isinstance(v, (int, float, complex)) and not isinstance(v, bool):
            return complex(v)
        case ast.Name(id="pi"):
            return complex(math.pi)
        case ast.Name(id="j"):
            return 1j
        case ast.UnaryOp(op=ast.USub(), operand=x):
            return -_worth(x)
        case ast.UnaryOp(op=ast.UAdd(), operand=x):
            return _worth(x)
        case ast.BinOp(left=a, op=op, right=b):
            x, y = _worth(a), _worth(b)
            match op:
                case ast.Add():
                    return x + y
                case ast.Sub():
                    return x - y
                case ast.Mult():
                    return x * y
                case ast.Div():
                    return x / y
                case ast.Pow() if abs(y) <= 400:
                    return x ** y
        case ast.Call(func=ast.Name(id="sqrt"), args=[x], keywords=[]):
            return _worth(x) ** 0.5
    raise ValueError


def value(text: str) -> complex:
    """Una cuenta escrita a mano: «−3/4», «2,5·10^−3», «√2/2», «1 − 2j»."""
    said = text.strip().translate(str.maketrans({"−": "-", "–": "-", "·": "*", "×": "*", ",": ".", "^": "~"})).replace("~", "**")
    said = said.translate(str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁻", "0123456789-")) if not re.search("[⁰¹²³⁴⁵⁶⁷⁸⁹⁻]", said) else re.sub("[⁰¹²³⁴⁵⁶⁷⁸⁹⁻]+", lambda m: "**(" + m[0].translate(str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁻", "0123456789-")) + ")", said)
    said = re.sub(r"√\s*(\d+(?:\.\d+)?|\([^()]*\))", lambda m: f"sqrt({m[1].strip('()')})", said.replace("π", " pi ").replace("raíz", "sqrt"))
    said = re.sub(r"\bi\b|(?<=\d)i\b", "j", said)
    said = re.sub(r"\bj\s*\*?\s*(\d+(?:\.\d+)?)", r"\1*j", said)
    said = re.sub(r"(?<![\w.])(\d+(?:\.\d+)?)\s*(?=j\b|pi\b|sqrt\b|\()", r"\1*", said)
    try:
        found = _worth(ast.parse(" ".join(said.split()), mode="eval"))
        if not (math.isfinite(found.real) and math.isfinite(found.imag)):
            raise ValueError
    except ZeroDivisionError:
        raise _bad("eso divide por cero") from None
    except (SyntaxError, ValueError, OverflowError, RecursionError, MemoryError):
        raise _bad(f"no entiendo «{text.strip()[:40]}»") from None
    return found


def _real(text: str) -> float:
    z = value(text)
    if abs(z.imag) > 1e-12 * max(1.0, abs(z)):
        raise _bad("se pide un número real")
    return z.real


def _measured(text: str, unit: str) -> float:
    """Un número en su unidad o en otra de la misma clase: «4 kHz» si va en Hz. Los millares pueden ir separados."""
    text = re.sub(r"(?<![\d.,])\d{1,3}(?:[ \u00a0\u202f]\d{3})+(?!\d)", lambda m: re.sub(r"\s", "", m[0]), text)
    if unit in _PLAIN:
        return _real(re.sub(rf"\s*(?:{_PLAIN[unit]})\s*$", "", text))
    base, scale = _BASE.get(unit, ("", 1.0))
    if not unit:
        return _real(text)
    m = re.fullmatch(rf"(.*?[\d)π⁰¹²³⁴⁵⁶⁷⁸⁹])\s*([GMkKmµμun]?)({base})\s*", text.strip())
    if m:
        return _real(m[1]) * _POWERS[m[2]] * scale
    if re.search(r"[A-Za-zµμ]+\s*$", text.strip()) and not re.search(r"(pi|sqrt)\s*$", text.strip()):
        raise _bad(f"la respuesta va en {unit}")
    return _real(text)


def _split(text: str) -> list[str]:
    said = text.strip().strip("{}[]()").replace("↑", "").strip()
    if ";" in said:
        parts = said.split(";")
    elif re.search(r"\s", said):
        parts = [p.rstrip(",") for p in re.sub(r"\s*,\s+", " ", said).split()]
    else:
        parts = said.split(",")
    return [p.strip() for p in parts if p.strip()]


def read(drill: Drill, text: str):
    """Lo contestado: un número, una lista, un complejo u «Sí»/«No»."""
    if not text.strip():
        raise _bad("escribe tu respuesta")
    if len(text) > _LONGEST:
        raise _bad("la respuesta es demasiado larga")
    if drill.kind == "choice":
        said = text.strip().strip(".").lower().replace("í", "i")
        found = {"si": "Sí", "s": "Sí", "no": "No", "n": "No"}.get(said)
        if found is None:
            raise _bad("contesta sí o no")
        return found
    said = re.sub(r"^[^=]*=\s*", "", text)
    if drill.kind == "seq":
        parts = _split(said)
        if not parts:
            raise _bad("escribe tu respuesta")
        return [_real(p) for p in parts]
    if drill.kind == "complex":
        return value(said)
    return _measured(said, drill.unit)


def _tell(drill: Drill, v) -> str:
    if drill.kind == "seq":
        return "{" + "; ".join(num(x) for x in v) + "}"
    if drill.kind == "complex":
        return said_complex(complex(*v) if isinstance(v, (list, tuple)) else v)
    if drill.kind == "choice":
        return v
    big = drill.unit in ("Hz", "bit/s") and v >= 1e4 and abs(v - round(v)) < 1e-6      # se lee mejor en cifras que en potencias
    text = f"{v:,.0f}".replace(",", " ") if big else num(v)
    return f"{text} {drill.unit}".strip()


def shown(drill: Drill, text: str) -> str:
    return _tell(drill, read(drill, text))


# ---------------------------------------------------------------- corregir

def _near(a: complex, b: complex, much: float = CLOSE) -> bool:
    return abs(a - b) <= much * abs(b) if b else abs(a) <= 1e-9


def _same(drill: Drill, mine, good, much: float = CLOSE) -> bool:
    if drill.kind == "seq":
        top = max(map(abs, good), default=0.0)
        return len(mine) == len(good) and all(abs(a - b) <= max(much * abs(b), 1e-9 * max(top, 1.0)) for a, b in zip(mine, good, strict=True))
    if drill.kind == "complex":
        return _near(mine, complex(*good), much)
    if drill.kind == "whole":
        return abs(mine - good) < 1e-9 * max(1.0, abs(good))
    return _near(mine, good, much)


def check(drill: Drill, text: str) -> Mark:
    """Corrige. Lo que no se entiende es un error, no un fallo."""
    mine, good = read(drill, text), drill.value
    if drill.kind == "choice":
        return Mark(mine == good, "Correcto" if mine == good else "No es correcto", drill.solved[-1][1] if mine == good else drill.hints[0])
    if _same(drill, mine, good):
        exact = _same(drill, mine, good, 1e-4)
        return Mark(True, "Correcto", "" if exact else f"Con más cifras: {_tell(drill, good)}.")
    return Mark(False, "No es correcto", _why(drill, mine, good))


def _why(drill: Drill, mine, good) -> str:
    for wrong, why in drill.slips:
        wrong_is = wrong if isinstance(wrong, list) else [wrong] if drill.kind == "seq" else wrong
        if not _same(drill, _as(drill, wrong_is), good) and _same(drill, mine, wrong_is, 0.005):
            return why
    if drill.kind == "seq":
        if len(mine) != len(good):
            return f"Has puesto {len(mine)} {'número' if len(mine) == 1 else 'números'} y tienen que ser {len(good)}."
        wrong = [i for i, (a, b) in enumerate(zip(mine, good, strict=True)) if abs(a - b) > max(CLOSE * abs(b), 1e-9)]
        if len(wrong) < len(good):
            return "Falla " + (f"el número {wrong[0] + 1}" if len(wrong) == 1 else f"en {len(wrong)} de {len(good)}, y el primero es el número {wrong[0] + 1}") + "."
        return SIGN if _same(drill, [-v for v in mine], good) else "No sale ninguno: repasa qué se multiplica con qué."
    target = complex(*good) if drill.kind == "complex" else good
    if _near(-mine, target):
        return SIGN
    if drill.kind == "complex":
        if _near(mine.conjugate(), target):
            return "Repasa el signo de la parte imaginaria."
        if _near(mine.real, target.real) != _near(mine.imag, target.imag):
            return "Está bien la parte " + ("real" if _near(mine.real, target.real) else "imaginaria") + "; repasa la otra."
        return "Ese no es el valor. Repasa los factores de cada muestra."
    if mine and good:
        ratio = abs(mine / good)
        power = round(math.log10(ratio))
        if power and drill.unit in _BASE and _near(ratio, 10.0 ** power):
            return f"Las cifras están bien, pero te has ido en un factor {num(10.0 ** abs(power))}: revisa las unidades y los prefijos."
        for factor, name in ((2.0, "2"), (0.5, "2"), (math.pi, "π"), (1 / math.pi, "π"), (2 * math.pi, "2π"), (1 / (2 * math.pi), "2π")):
            if _near(ratio, factor, 0.005):
                return f"Te {'sobra' if factor > 1 else 'falta'} un factor {name}: repasa la fórmula."
        if _near(mine, good, 0.05) and drill.kind == "number":
            return "Estás muy cerca: puede que hayas redondeado demasiado pronto."
        if drill.kind == "whole" and not float(mine).is_integer():
            return "Tiene que ser un número entero."
    return "Ese no es el valor. Pide una pista si no ves por dónde empezar."


def _as(drill: Drill, wrong):
    return complex(*wrong) if drill.kind == "complex" else wrong


# ---------------------------------------------------------------- la solución y el cuaderno

def said(drill: Drill) -> str:
    text = _tell(drill, drill.value)
    return f"{drill.said} = {text}" if drill.said else text


def answer(drill: Drill) -> list[dict]:
    return [{"tex": "", "text": said(drill)}]


def steps(drill: Drill) -> list[dict]:
    return [{"title": t, "lines": [{"tex": "", "show": line}], "why": ""} for t, line in drill.solved]


def told(drill: Drill) -> list[str]:
    return [*drill.hints, said(drill)]


def pack(drill: Drill) -> dict:
    """El ejercicio entero: si mañana cambian los enunciados, este sigue siendo el mismo."""
    kept = asdict(drill)
    return json.loads(json.dumps({"enunciado": kept.pop("ask"), **kept}, ensure_ascii=False))


def unpack(kept: dict) -> Drill:
    own = json.loads(json.dumps(kept))
    return Drill(ask=own.pop("enunciado"), **own)


def digest(kept: dict) -> str:
    return hashlib.sha256(json.dumps([kept["enunciado"], kept["said"]], ensure_ascii=False).encode()).hexdigest()


__all__ = ["CLOSE", "LEVELS", "SIGN", "TOPICS", "Drill", "Mark", "answer", "check", "digest", "make", "pack", "read", "said", "shown", "steps", "told", "unpack", "value"]
