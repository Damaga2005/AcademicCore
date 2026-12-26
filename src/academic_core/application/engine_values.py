# SPDX-License-Identifier: MIT
"""De lo escrito al valor que pide el motor, y de lo que el motor devuelve a filas para enseñar.

Lo escrito no se ejecuta nunca: los números, listas y diccionarios se leen como literales, y una función de x solo admite cuentas y las
funciones de una lista. «#3» es el resultado guardado con ese número, y «#3.campo» o «#3[0]», una parte suya."""

from __future__ import annotations

import ast
import cmath
import dataclasses
import datetime
import enum
import importlib
import math
import operator
import re
from collections.abc import Callable, Iterable, Mapping
from decimal import Decimal, InvalidOperation
from fractions import Fraction

MAX_ROWS = 200
_NUMBER = re.compile(r"[-+−]?(?:\d+(?:[.,]\d*)?|[.,]\d+)(?:[eE][-+]?\d+)?")
_REF = re.compile(r"#(\d+)((?:\.[A-Za-z]\w*|\[\d+\])*)")

#: tipos que se pueden escribir en vez de crearlos aparte → (función que los lee, qué se escribe)
READERS = {
    "academic_core.domain.circuits.circuit:Circuit": ("academic_core.domain.circuits.circuits.spice:parse_spice", "el circuito en SPICE; la primera línea es el título"),
    "academic_core.domain.circuits.mathlab.expresiones_ast:Expr": ("academic_core.domain.circuits.mathlab.mvexpr_parser:parse_calculus", "una expresión, como x^2+1"),
    "academic_core.domain.circuits.symbolic.expr:Expr": ("academic_core.domain.circuits.symbolic.expr:parse", "una expresión, como x^2+1"),
    "academic_core.domain.digital.boolean.expr:BoolExpr": ("academic_core.domain.digital.boolean:parse_expr", "una función lógica, como A·B + C'"),
    "academic_core.domain.circuits.units:Quantity": ("academic_core.domain.circuits.units:parse_quantity", "un valor con su unidad, como 5 V"),
}


class Unreadable(ValueError):
    """Un dato que no se entiende; el mensaje es para quien lo ha escrito."""


def load(where: str) -> object:
    module, _, name = where.partition(":")
    found: object = importlib.import_module(module)
    for part in name.split("."):
        found = getattr(found, part)
    return found


# -- de texto a valor -----------------------------------------------------------------------
def _exact(text: str) -> int | Decimal | Fraction | None:
    t = text.strip().replace("−", "-").replace(" ", "")
    if (m := re.fullmatch(r"([-+]?\d+)/(\d+)", t)) and int(m[2]):
        return Fraction(int(m[1]), int(m[2]))
    if not _NUMBER.fullmatch(t):
        return None
    try:
        return int(t) if re.fullmatch(r"[-+]?\d+", t) else Decimal(t.replace(",", "."))
    except InvalidOperation:
        return None


def number(text: str, wanted: str = "") -> list[object]:
    """El mismo número en las formas que admite cada parte del motor, la más exacta delante."""
    if wanted in ("complex", "DecimalComplex") and (z := _complex(text)) is not None:
        if wanted == "complex":
            return [z]
        return [load("academic_core.domain.circuits.math.decimal_complex:DecimalComplex")(Decimal(repr(z.real)), Decimal(repr(z.imag)))]
    if (x := _exact(text)) is None:
        raise Unreadable(f"«{text.strip()[:40]}» no es un número")
    if wanted == "int":
        if x != int(x):
            raise Unreadable(f"«{text.strip()}» no es un número entero")
        return [int(x)]
    dec = x if isinstance(x, Decimal) else Decimal(x.numerator) / Decimal(x.denominator)
    forms: dict[str, object] = {"float": float(x), "Decimal": dec, "Fraction": Fraction(x)}
    return [forms[wanted]] if wanted in forms else [*([x] if isinstance(x, int) else []), dec, Fraction(x), float(x)]


def _complex(text: str) -> complex | None:
    t = text.strip().replace("−", "-").replace(" ", "").replace(",", ".")
    t = re.sub(r"(?<![\d.])([ij])", r"1\1", t).replace("i", "j")
    try:
        return complex(t)
    except ValueError:
        return None


_CALLS = {n: (getattr(math, n), getattr(cmath, n, None)) for n in ("sin", "cos", "tan", "asin", "acos", "atan", "sinh", "cosh", "tanh", "exp", "sqrt", "log", "log10")}
_CALLS |= {"sen": _CALLS["sin"], "ln": _CALLS["log"], "tg": _CALLS["tan"], "abs": (abs, abs)}
_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv, ast.Pow: operator.pow, ast.USub: operator.neg, ast.UAdd: operator.pos,
        ast.Lt: operator.lt, ast.LtE: operator.le, ast.Gt: operator.gt, ast.GtE: operator.ge, ast.Eq: operator.eq, ast.NotEq: operator.ne}
_FIXED = {"pi": math.pi, "e": math.e}


def function(text: str) -> Callable:
    """«x^2 + sen(x)» como función. Con varias letras, por orden: x, y, z, t y las demás por el alfabeto."""
    source = text.replace("^", "**").replace("−", "-").replace("·", "*").replace("π", "pi").strip()
    try:
        tree = ast.parse(source, mode="eval").body
    except (SyntaxError, ValueError, RecursionError) as exc:
        raise Unreadable(f"«{text.strip()[:60]}» no se entiende como función") from exc
    called = {id(n.func) for n in ast.walk(tree) if isinstance(n, ast.Call)}
    letters = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name) and id(n) not in called and n.id not in _FIXED}
    order = sorted(letters, key=lambda s: ("xyzt".find(s) if s in "xyzt" else 9, s)) or ["x"]
    for n in ast.walk(tree):
        fine = isinstance(n, (ast.BinOp, ast.UnaryOp)) and type(n.op) in _OPS or isinstance(n, ast.Constant) and isinstance(n.value, (int, float)) or isinstance(n, (ast.Name, ast.Load, ast.operator, ast.unaryop, ast.cmpop)) \
            or isinstance(n, ast.Compare) and len(n.ops) == 1 and type(n.ops[0]) in _OPS or isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in _CALLS and len(n.args) == 1 and not n.keywords
        if not fine:
            raise Unreadable(f"en «{text.strip()[:60]}» hay algo que no es una cuenta")

    def value(n: ast.AST, at: dict) -> object:
        if isinstance(n, ast.Constant):
            return n.value
        if isinstance(n, ast.Name):
            return at[n.id] if n.id in at else _FIXED[n.id]
        if isinstance(n, ast.BinOp):
            a, b = value(n.left, at), value(n.right, at)
            if isinstance(n.op, ast.Pow) and isinstance(b, (int, float)) and abs(b) > 1000:
                raise Unreadable("un exponente tan grande no se calcula")
            return _OPS[type(n.op)](a, b)
        if isinstance(n, ast.UnaryOp):
            return _OPS[type(n.op)](value(n.operand, at))
        if isinstance(n, ast.Compare):
            return _OPS[type(n.ops[0])](value(n.left, at), value(n.comparators[0], at))
        x = value(n.args[0], at)
        real, whole = _CALLS[n.func.id]
        return whole(x) if isinstance(x, complex) else real(x)

    return lambda *given: value(tree, dict(zip(order, given, strict=True)))


def reference(text: str, saved: Mapping[int, object]) -> object:
    m = _REF.fullmatch(text.strip())
    if not m or int(m[1]) not in saved:
        raise Unreadable(f"no hay ningún resultado guardado como «{text.strip()[:30]}»")
    found = saved[int(m[1])]
    for name, i in re.findall(r"\.([A-Za-z]\w*)|\[(\d+)\]", m[2]):
        try:
            found = found[int(i)] if i else found[name] if isinstance(found, Mapping) else getattr(found, name)
        except (LookupError, AttributeError, TypeError) as exc:
            raise Unreadable(f"«{text.strip()}»: ese resultado no tiene «{name or i}»") from exc
    return found


def _literal(text: str) -> object | None:
    try:
        return ast.literal_eval(text.strip())
    except (ValueError, SyntaxError, RecursionError, MemoryError):
        return None


def _pieces(text: str) -> list[str]:
    """Las partes de una lista: por «;» o renglones; si no hay, por comas con un espacio detrás o varias comas."""
    t = text.strip().strip("[]()").strip()
    if not t:
        return []
    if re.search(r"[;\n]", t):
        return [p.strip() for p in re.split(r"[;\n]", t) if p.strip()]
    if re.fullmatch(r"[-+]?\d+,\d+", t):
        raise Unreadable(f"«{t}» puede ser un número con decimales o dos números: sepáralos con «;»")
    return [p.strip() for p in t.split(",") if p.strip()]


def anything(text: str, saved: Mapping[int, object]) -> list[object]:
    """Un dato cuyo tipo el motor no dice: guardado, número, lista o diccionario; si no, el texto tal cual."""
    t = text.strip()
    if _REF.fullmatch(t):
        return [reference(t, saved)]
    if _exact(t) is not None:
        return [*number(t), t]
    if (found := _literal(t)) is not None:
        return [found]
    if t in ("sí", "True", "no", "False"):
        return [t in ("sí", "True")]
    if ";" in t and all(_exact(p) is not None or _REF.fullmatch(p) for p in _pieces(t)):
        return _sequence(t, "", saved)
    return [t]


def _sequence(text: str, of: str, saved: Mapping[int, object]) -> list[object]:
    if _REF.fullmatch(text.strip()):
        return [reference(text, saved)]
    found = _literal(text) if re.match(r"\s*[\[({]", text) else None
    parts: list[list[object]] = []
    if isinstance(found, (list, tuple, set, frozenset)):
        parts = [number(str(p), of) if of and isinstance(p, (int, float)) and not isinstance(p, bool) and of != "str" else number(str(p)) if isinstance(p, float) else [p] for p in found]
    else:
        parts = [[p] if of == "str" else number(p, of) if of else anything(p, saved) for p in _pieces(text)]
    many = max((len(p) for p in parts), default=1)
    out: list[object] = []
    for i in range(many):
        row = [p[min(i, len(p) - 1)] for p in parts]
        out += [row, tuple(row)]
    return out


def _table(text: str, of: str, saved: Mapping[int, object]) -> list[object]:
    if _REF.fullmatch(text.strip()):
        return [reference(text, saved)]
    if (found := _literal(text)) is not None and isinstance(found, (list, tuple)):
        rows = [[str(c) for c in r] if isinstance(r, (list, tuple)) else [str(r)] for r in found]
    else:
        rows = [re.split(r"\s*,\s+|\s+", r.strip()) for r in re.split(r"[;\n]", text.strip()) if r.strip()]
    cells = [[number(c, of) if of and of != "str" else anything(c, saved) for c in r] for r in rows]
    many = max((len(c) for r in cells for c in r), default=1)
    out: list[object] = []
    for i in range(many):
        grid = [[c[min(i, len(c) - 1)] for c in r] for r in cells]
        out += [grid, tuple(map(tuple, grid))]
    return out


def _dictionary(text: str, saved: Mapping[int, object]) -> list[object]:
    if _REF.fullmatch(text.strip()):
        return [reference(text, saved)]
    if isinstance(found := _literal(text), dict):
        return [found]
    pairs = []
    for p in re.split(r"[;\n]", text):
        if p.strip():
            key, sign, value = p.partition("=") if "=" in p else p.partition(":")
            if not sign:
                raise Unreadable(f"«{p.strip()[:40]}»: escribe cada dato como nombre = valor")
            pairs.append((key.strip(), anything(value, saved)))
    many = max((len(v) for _k, v in pairs), default=1)
    return [{k: v[min(i, len(v) - 1)] for k, v in pairs} for i in range(many)]


def read(text: str, kind: str, detail: object, saved: Mapping[int, object]) -> list[object]:
    """Las formas en que lo escrito se le puede dar al motor, todas con el mismo valor."""
    t = text.strip()
    if kind == "bool":
        return [t in ("True", "sí", "1")]
    if kind == "choice":
        where, options = detail
        if t not in {ident for ident, _said in options}:
            raise Unreadable(f"«{t[:30]}» no es una de las opciones")
        return [getattr(load(where), t)] if where else [ast.literal_eval(t)]
    if kind == "text":
        return [text]
    if _REF.fullmatch(t):
        return [reference(t, saved)]
    if kind in ("num", "int"):
        return number(t, "int" if kind == "int" else str(detail))
    if kind == "list":
        return _sequence(t, str(detail), saved)
    if kind == "array":
        import numpy as np

        rows = isinstance(first := (_literal(t) or [0]), (list, tuple)) and first and isinstance(first[0], (list, tuple)) or any(re.search(r"\S\s+\S", r.strip()) for r in re.split(r"[;\n]", t.strip("[]")) if ";" in t or "\n" in t)
        return [np.asarray((_table if rows else _sequence)(t, "float", saved)[0])]
    if kind == "table":
        return _table(t, str(detail), saved)
    if kind == "dict":
        return _dictionary(t, saved)
    if kind == "fn":
        return [function(t)]
    if kind == "bytes":
        return [t.encode()]
    if kind == "date":
        try:
            return [datetime.date.fromisoformat(t) if detail == "date" else datetime.datetime.fromisoformat(t)]
        except ValueError as exc:
            raise Unreadable("escribe la fecha como 2026-12-31") from exc
    if kind == "object":
        if detail in READERS:
            made = load(READERS[detail][0])(text)
            return [made[0] if isinstance(made, tuple) else made]
        raise Unreadable("elige uno de los guardados")
    return anything(text, saved)


# -- de valor a filas -----------------------------------------------------------------------
_UP = str.maketrans("0123456789-", "⁰¹²³⁴⁵⁶⁷⁸⁹⁻")


def _real(x: float | Decimal) -> str:
    v = float(x)
    if math.isnan(v):
        return "sin valor"
    if math.isinf(v):
        return "∞" if v > 0 else "−∞"
    text = f"{x:.8g}" if isinstance(x, Decimal) else f"{v:.8g}"
    body, _, power = text.lower().partition("e")
    if "." in body:
        body = body.rstrip("0").rstrip(".")
    if not power and x and abs(v) < 1e-4:
        body, _, power = f"{v:.7e}".partition("e")
        body = body.rstrip("0").rstrip(".")
    return body.replace(".", ",").replace("-", "−") + (f"·10{str(int(power)).translate(_UP)}" if power else "")


def said(x: object, deep: int = 0) -> str:
    """Un valor en una línea."""
    if x is None:
        return "—"
    if isinstance(x, bool):
        return "sí" if x else "no"
    if isinstance(x, enum.Enum):
        return str(x.value) if isinstance(x.value, str) else x.name
    if isinstance(x, int):
        return str(x).replace("-", "−") if abs(x) < 10**400 else f"un entero de unas {int(math.log10(abs(x))) + 1} cifras"
    if isinstance(x, Fraction):
        return str(x.numerator) if x.denominator == 1 else f"{x.numerator}/{x.denominator} ≈ {_real(float(x))}" if abs(x) < 10**300 else str(x)
    if isinstance(x, (float, Decimal)):
        return _real(x)
    if isinstance(x, complex):
        return f"{_real(x.real)} {'−' if x.imag < 0 else '+'} {_real(abs(x.imag))}j"
    if isinstance(x, str):
        return x
    if isinstance(x, bytes):
        return f"{len(x)} bytes"
    if hasattr(x, "tolist"):
        return said(x.tolist(), deep)
    if isinstance(x, (datetime.date, datetime.datetime)):
        return x.isoformat()
    if isinstance(x, (list, tuple, set, frozenset)):
        items = list(x)
        if deep > 2:
            return f"{len(items)} elementos"
        text = "; ".join(said(i, deep + 1) for i in items[:12])
        return ("(" if deep else "") + (text or "vacío") + (f"; … ({len(items)} en total)" if len(items) > 12 else "") + (")" if deep else "")
    if isinstance(x, Mapping):
        return f"{len(x)} datos" if deep > 1 else "; ".join(f"{said(k, deep + 1)}: {said(v, deep + 1)}" for k, v in list(x.items())[:8]) + ("; …" if len(x) > 8 else "")
    own = type(x).__str__ not in (object.__str__,) and not (dataclasses.is_dataclass(x) and type(x).__str__ is object.__str__)
    if own and len(text := str(x)) < 400 and " object at 0x" not in text:
        return text
    return f"un «{type(x).__name__}»"


def human(name: str) -> str:
    words = name.strip("_").replace("_", " ")
    return words[:1].upper() + words[1:]


def parts(x: object) -> list[tuple[str, object]]:
    """Los campos de un objeto del motor, con su nombre."""
    if dataclasses.is_dataclass(x) and not isinstance(x, type):
        return [(f.name, getattr(x, f.name)) for f in dataclasses.fields(x) if not f.name.startswith("_") and hasattr(x, f.name)]
    if hasattr(x, "_fields") and isinstance(x, tuple):
        return list(zip(x._fields, x, strict=True))
    names = list(getattr(x, "__dict__", {}))
    for c in type(x).__mro__ if not names else ():
        own = getattr(c, "__slots__", ())
        names += [own] if isinstance(own, str) else own
    return [(n, getattr(x, n)) for n in names if not n.startswith("_") and hasattr(x, n)]


def _plain(x: object) -> bool:
    return x is None or isinstance(x, (bool, int, float, complex, Decimal, Fraction, str, enum.Enum, datetime.date))


def _grid(title: str, x: Iterable) -> dict | None:
    """Una lista, como tabla: de números sueltos, de filas o de objetos iguales."""
    items = list(x)
    if not items:
        return None
    note = f"{len(items)} filas, se ven {MAX_ROWS}" if len(items) > MAX_ROWS else ""
    shown = items[:MAX_ROWS]
    if all(isinstance(i, (list, tuple)) and not hasattr(i, "_fields") for i in shown) and 0 < max(map(len, shown)) <= 12:
        wide = max(map(len, shown))
        return {"title": title, "note": note, "heads": [str(k + 1) for k in range(wide)], "rows": [[said(c, 1) for c in r] + [""] * (wide - len(r)) for r in shown]}
    if all(isinstance(i, Mapping) for i in shown) and (keys := list(dict.fromkeys(str(k) for i in shown for k in i))) and len(keys) <= 12:
        return {"title": title, "note": note, "heads": [human(k) for k in keys], "rows": [[said({str(a): b for a, b in i.items()}[k], 1) if k in {str(a) for a in i} else "" for k in keys] for i in shown]}
    names = [[n for n, _v in parts(i)] for i in shown]
    if names[0] and not _plain(shown[0]) and all(n == names[0] for n in names) and len(names[0]) <= 12:
        return {"title": title, "note": note, "heads": [human(n) for n in names[0]], "rows": [[said(v, 1) for _n, v in parts(i)] for i in shown]}
    return {"title": title, "note": note, "heads": ["n.º", "Valor"], "rows": [[str(k + 1), said(i, 1)] for k, i in enumerate(shown)]}


def _points(x: object) -> list[tuple[Decimal, Decimal]]:
    real = lambda v: isinstance(v, (int, float, Decimal, Fraction)) and not isinstance(v, bool) and math.isfinite(v)  # noqa: E731
    items = list(x) if isinstance(x, (list, tuple)) else []
    if len(items) < (3 if items and isinstance(items[0], (list, tuple)) else 8) or len(items) > 20000:
        return []
    if all(isinstance(p, (list, tuple)) and len(p) == 2 and all(map(real, p)) for p in items):
        pairs = items
    elif all(map(real, items)):
        pairs = list(enumerate(items))
    else:
        return []
    return [(Decimal(str(float(a))), Decimal(str(float(b)))) for a, b in pairs]


def show(x: object) -> dict:
    """Lo que ha dado el motor: titular, fichas, tablas, texto largo y puntos para dibujar."""
    out: dict = {"headline": "", "values": [], "tables": [], "text": "", "points": [], "of": ""}
    if hasattr(x, "tolist"):
        x = x.tolist()
    if isinstance(x, str) and (len(x) > 160 or "\n" in x):
        return out | {"text": x[:20000]}
    if x is None:
        return out | {"headline": "Sin valor: el motor no ha devuelto nada"}
    if _plain(x):
        return out | {"headline": said(x) or "Un texto vacío"}
    if isinstance(x, (set, frozenset)):
        x = sorted(x, key=str)
    if isinstance(x, (list, tuple)) and not hasattr(x, "_fields"):
        if not x:
            return out | {"headline": "Una lista vacía"}
        if isinstance(x, tuple) and len(x) <= 8 and not all(isinstance(i, type(x[0])) for i in x):
            fields = [(str(k + 1), v) for k, v in enumerate(x)]
        else:
            short = said(x) if len(x) <= 12 and all(map(_plain, x)) else ""
            return out | {"headline": short if len(short) <= 160 else "", "tables": [] if short and len(short) <= 160 else [_grid("Resultado", x)], "points": _points(x), "of": "Resultado"}
    elif isinstance(x, Mapping):
        if not x:
            return out | {"headline": "Sin datos"}
        fields = [(said(k, 1), v) for k, v in x.items()]
    else:
        fields = parts(x)
        text = said(x)
        out["headline"] = text if not text.startswith("un «") and len(text) <= 160 else ""
        if not fields:
            return out | {"headline": out["headline"] or f"Un «{type(x).__name__}»: guárdalo para usarlo en otra función"}
    if len(fields) > 40 and all(_plain(v) for _n, v in fields):
        return out | {"tables": [{"title": "Resultado", "note": f"{len(fields)} filas, se ven {MAX_ROWS}" if len(fields) > MAX_ROWS else "", "heads": ["Dato", "Valor"], "rows": [[n, said(v)] for n, v in fields[:MAX_ROWS]]}]}
    for name, v in fields:
        v = v.tolist() if hasattr(v, "tolist") else v
        if isinstance(v, (list, tuple, set, frozenset)) and v and (len(said(v)) > 60 or any(not _plain(i) for i in v)) and (grid := _grid(human(name), v)):
            out["tables"].append(grid)
        elif isinstance(v, Mapping) and v and len(said(v)) > 60:
            out["tables"].append({"title": human(name), "note": "", "heads": ["Dato", "Valor"], "rows": [[said(k), said(w, 1)] for k, w in list(v.items())[:MAX_ROWS]]})
        elif isinstance(v, str) and len(v) > 160:
            out["tables"].append({"title": human(name), "note": "", "heads": ["", "Texto"], "rows": [[str(i + 1), line] for i, line in enumerate(v.splitlines()[:MAX_ROWS])]})
        else:
            out["values"].append({"name": human(name), "value": said(v) or "—", "note": ""})
        if not out["points"] and (found := _points(v)):
            out["points"], out["of"] = found, human(name)
    return out


def steps(x: object) -> list[dict]:
    """Los pasos que ha apuntado el motor, si los hay."""
    found = next((v for n in ("pasos", "steps", "events") if isinstance(v := getattr(x, n, None), (list, tuple)) and v), ())
    out = []
    for s in found[:400]:
        get = lambda *names, s=s: next((str(v) for n in names if (v := getattr(s, n, None)) not in (None, "", ())), "")  # noqa: E731
        title = get("label", "etiqueta", "title", "regla", "rule", "metodo")
        if title:
            out.append({"title": title, "before": get("before", "antes", "formula"), "after": get("after", "despues", "result"), "why": get("why", "motivo")})
    return out


__all__ = ["READERS", "Unreadable", "anything", "function", "human", "load", "number", "parts", "read", "reference", "said", "show", "steps"]
