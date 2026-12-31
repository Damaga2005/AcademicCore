#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""El índice de todo lo que se puede llamar del motor, para «Más cálculos», al pie de cada laboratorio.

    python tools/engine_index.py            # reescribe resources/engine_index.json (con los ejemplos de las pruebas)
    python tools/engine_index.py --check    # falla si falta o sobra algo respecto al código

Recorre ``academic_core.domain`` entero: cada función pública, cada objeto que se puede crear y cada acción suya. Los ejemplos son
llamadas de ``tests/`` cuyos datos se pueden escribir, y solo se guardan los que
dan desde la pantalla lo mismo que la llamada hecha directamente."""

from __future__ import annotations

import ast
import collections.abc as cabc
import copy
import dataclasses
import datetime
import enum
import importlib
import inspect
import json
import pkgutil
import re
import sys
import types
import typing
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src")]
OUT = ROOT / "src/academic_core/resources/engine_index.json"
PACKAGE = "academic_core.domain"
SERVICES = "academic_core.application"
#: cálculo que está en la capa de servicios y que ninguna pantalla nueva usa. Fuera, los que lanzan otros programas o guardan en la base de datos.
EXTRA = (
    "aero_exercises", "circuits_tutor", "circuits_tutor_cobertura", "circuits_tutor_e0",
    "digital_avanzado", "digital_contadores", "digital_externos", "digital_service",
    "explain_render", "explain_service", "mathlab_bridge", "nota_final",
    "signals_service", "signals_waveform",
    "simulacion_cola", "simulacion_contraste", "simulacion_maestria",
)

#: lo que no sale en la pantalla, y por qué
EXCLUDED = {"error": "avisos de error, no hacen nada", "enum": "salen como opciones de quien los pide", "abstract": "moldes sin contenido propio", "file": "leen o escriben un archivo del disco por su ruta",
            "study": "llevan asignaturas, calendario, notas y biblioteca: no son de un laboratorio y tienen sus pantallas"}

_NUMBERS = {float: "float", Decimal: "Decimal", Fraction: "Fraction", complex: "complex"}
_AUTO = {"trace", "traza", "tr", "log"}


def _first(doc: str | None) -> str:
    text = re.sub(r"\s+", " ", inspect.cleandoc(doc or "").split("\n\n")[0]).replace("``", "").strip()
    return text if len(text) <= 240 else text[:237].rsplit(" ", 1)[0] + "…"


def _where(cls: type) -> str:
    return f"{cls.__module__}:{cls.__qualname__}"


def _options(cls: type) -> list[list[str]]:
    return [[m.name, m.value if isinstance(m.value, str) and len(m.value) > 1 else m.name.replace("_", " ").lower()] for m in cls]


def _kind(t: object) -> tuple[str, object]:
    """(clase de dato, detalle) a partir de la anotación ya resuelta."""
    if t in (typing.Any, inspect.Parameter.empty, object):
        return "any", ""
    if isinstance(t, typing.TypeVar) or isinstance(t, str):
        return "any", ""
    origin, args = typing.get_origin(t), typing.get_args(t)
    if origin in (typing.Union, types.UnionType):
        rest = [a for a in args if a is not type(None)]
        kinds = {_kind(a)[0] for a in rest}
        if len(rest) == 1:
            return _kind(rest[0])
        if kinds <= {"num", "int"}:
            return "num", next((d for a in rest if (d := _kind(a)[1]) in ("complex", "DecimalComplex")), "")
        return ("list", "") if kinds <= {"list"} else ("any", "")
    if origin is typing.Literal:
        return "choice", ["", [[repr(a), str(a)] for a in args]]
    if origin is typing.Annotated:
        return _kind(args[0])
    if origin in (cabc.Callable, typing.Callable) or t in (cabc.Callable, typing.Callable):
        return "fn", ""
    base = origin or t
    if base in (list, tuple, set, frozenset, cabc.Sequence, cabc.Iterable, cabc.Collection, cabc.Set, cabc.Iterator, cabc.MutableSequence):
        inner = [a for a in args if a is not Ellipsis]
        if not inner:
            return "list", ""
        kinds = [_kind(a) for a in inner]
        if kinds[0][0] in ("list", "table") and all(k == kinds[0] for k in kinds):
            return "table", kinds[0][1] if kinds[0][0] == "list" else ""
        if all(k == kinds[0] for k in kinds) and kinds[0][0] in ("num", "int", "text"):
            return "list", {"int": "int", "text": "str"}.get(kinds[0][0], kinds[0][1])
        return "list", ""
    if base in (dict, cabc.Mapping, cabc.MutableMapping):
        return "dict", ""
    if not isinstance(t, type):
        return "any", ""
    if issubclass(t, enum.Enum):
        return "choice", [_where(t), _options(t)]
    if t is bool:
        return "bool", ""
    if t is int:
        return "int", ""
    if t in _NUMBERS:
        return "num", _NUMBERS[t]
    if t.__name__ == "DecimalComplex":
        return "num", "DecimalComplex"
    if t is str:
        return "text", ""
    if t is bytes:
        return "bytes", ""
    if t in (datetime.date, datetime.datetime):
        return "date", t.__name__
    if t.__module__.startswith("numpy"):
        return "array", ""
    if t.__name__ in ("Trace", "Traza") and t.__module__.startswith(("academic_core.domain.circuits.mathlab", "academic_core.domain.circuits.circuits")):
        return "trace", _where(t)
    return ("object", _where(t)) if t.__module__.startswith("academic_core") else ("any", "")


def _default(p: inspect.Parameter) -> str | None:
    if p.default is inspect.Parameter.empty:
        return None
    d = p.default
    if isinstance(d, enum.Enum):
        return d.name
    text = "" if d is None else str(d) if isinstance(d, (int, float, str, Decimal, Fraction)) else re.sub(r"\s+", " ", repr(d))
    return "" if " at 0x" in text or "factory" in text or len(text) > 60 else text


def _ready(cls: type) -> bool:
    """Un servicio no lleva datos: se crea solo, y lo que hace son funciones."""
    return cls.__module__.startswith(SERVICES) and cls.__name__.endswith("Service")


def _parameters(fn: object, owner: type | None = None) -> list[list] | None:
    """[nombre, clase, detalle, por defecto (null: hace falta), modo]. Modo: «» normal, «/» solo por posición, «*» y «**» los que sobran."""
    try:
        signature = inspect.signature(fn)
    except (ValueError, TypeError):
        return None
    try:
        hints = typing.get_type_hints(fn.__init__ if isinstance(fn, type) and not dataclasses.is_dataclass(fn) else fn)
    except Exception:  # una anotación que no se puede resolver: esa función se queda sin tipos
        hints = {}
    out: list[list] = []
    for i, p in enumerate(signature.parameters.values()):
        if owner is not None and i == 0:
            out.append([p.name, "trace" if _ready(owner) else "object", _where(owner), None, "/"])
            continue
        kind, detail = _kind(hints.get(p.name, p.annotation))
        if kind == "any" and p.name in _AUTO and p.annotation is inspect.Parameter.empty:
            module = getattr(fn, "__module__", "")
            if ".mathlab" in module or ".physics" in module:
                kind, detail = "trace", "academic_core.domain.circuits.mathlab.trace:Trace"
            elif ".circuits.circuits" in module:
                kind, detail = "trace", "academic_core.domain.circuits.circuits.contrato:Traza"
        mode = {p.POSITIONAL_ONLY: "/", p.VAR_POSITIONAL: "*", p.VAR_KEYWORD: "**"}.get(p.kind, "")
        if mode == "*":
            kind, detail = "list", {"int": "int", "text": "str", "num": detail}.get(kind, "")
        elif mode == "**":
            kind, detail = "dict", ""
        out.append([p.name, kind, detail, "" if mode in ("*", "**") else _default(p), mode])
    return out


def _returns(fn: object) -> str:
    """El objeto del motor que devuelve, para saber qué se puede hacer después."""
    try:
        kind, detail = _kind(typing.get_type_hints(fn).get("return", typing.Any))
    except Exception:
        return ""
    return str(detail) if kind == "object" else ""


def _touches_disk(params: list[list]) -> bool:
    return any(p[0] == "file_path" or p[0] in ("path", "filepath") and p[1] == "text" for p in params)


def scan() -> tuple[dict, dict]:
    """(índice, lo excluido por motivo). Cada módulo con su descripción y sus entradas: [nombre, tipo, descripción, datos, devuelve]."""
    from academic_core.application.engine_run import area_of

    root = importlib.import_module(PACKAGE)
    index: dict[str, dict] = {}
    out: dict[str, list[str]] = {k: [] for k in EXCLUDED}
    names = sorted(m.name for m in pkgutil.walk_packages(root.__path__, PACKAGE + ".") if not m.name.endswith("__main__"))
    for full in [*names, *(f"{SERVICES}.{n}" for n in EXTRA)]:
        module = importlib.import_module(full)
        if not area_of(full):
            out["study"].append(full)
            continue
        items = []
        def _sort_key(p: tuple[str, object]) -> tuple[int, str]:
            obj = p[1]
            if callable(obj) and not isinstance(obj, type):
                try:
                    obj = inspect.unwrap(obj)
                except Exception:
                    pass
            code = getattr(obj, "__code__", None)
            return (code.co_firstlineno if code is not None else 0, p[0])

        for name, thing in sorted(vars(module).items(), key=_sort_key):
            if name.startswith("_") or getattr(thing, "__module__", None) != full:
                continue
            where = f"{full}:{name}"
            if inspect.isfunction(inspect.unwrap(thing) if callable(thing) and not isinstance(thing, type) else thing) and getattr(thing, "__name__", "") == name:
                params = _parameters(thing)
                if params is None:
                    continue
                if _touches_disk(params):
                    out["file"].append(where)
                    continue
                items.append([name, "f", _first(thing.__doc__), params, _returns(thing)])
            elif isinstance(thing, type) and thing.__qualname__ == name:
                if issubclass(thing, BaseException):
                    out["error"].append(where)
                    continue
                if issubclass(thing, enum.Enum):
                    out["enum"].append(where)
                    continue
                if inspect.isabstract(thing) or getattr(thing, "_is_protocol", False):
                    out["abstract"].append(where)
                elif not _ready(thing) and (params := _parameters(thing)) is not None:
                    doc = "" if (thing.__doc__ or "").startswith(name + "(") else _first(thing.__doc__)
                    items.append([name, "o", doc, params, _where(thing)])
                for word, action in vars(thing).items():
                    if word.startswith("_"):
                        continue
                    plain = isinstance(action, (classmethod, staticmethod))
                    found = getattr(thing, word) if plain else action.fget if isinstance(action, property) else action
                    if not inspect.isfunction(inspect.unwrap(found)) and not inspect.ismethod(found) or (params := _parameters(found, None if plain else thing)) is None:
                        continue
                    if _touches_disk(params):
                        out["file"].append(f"{where}.{word}")
                        continue
                    items.append([f"{name}.{word}", "p" if isinstance(action, property) else "f" if _ready(thing) else "a", _first(found.__doc__), params, _returns(found)])
        if items:
            index[full] = {"about": _first(module.__doc__), "items": items}
    return index, out


# -- los ejemplos, de las pruebas --------------------------------------------------------------
def _names(tree: ast.Module) -> dict[str, str]:
    """Nombre en la prueba → de dónde viene."""
    out = {}
    for n in ast.walk(tree):
        if isinstance(n, ast.ImportFrom) and n.module and not n.level:
            out |= {a.asname or a.name: f"{n.module}.{a.name}" for a in n.names}
        elif isinstance(n, ast.Import):
            out |= {a.asname: a.name for a in n.names if a.asname}
    for n in ast.walk(tree):                          # «svc = SignalsService()», o la fixture que lo devuelve
        made, called = "", None
        if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name):
            made, called = n.targets[0].id, n.value
        elif isinstance(n, ast.FunctionDef) and n.decorator_list and "fixture" in ast.unparse(n.decorator_list[0]) and n.body:
            made, called = n.name, getattr(n.body[-1], "value", None)
        if isinstance(called, ast.Call) and isinstance(called.func, ast.Name) and not called.args and not called.keywords and out.get(called.func.id, "").startswith(SERVICES) and called.func.id.endswith("Service"):
            out[made] = out[called.func.id]
    return out


def _written(node: ast.AST, names: dict[str, str]) -> str | None:
    """El dato de una llamada como se escribiría en la pantalla; None si no se puede."""
    if isinstance(node, ast.Call) and isinstance(node.func, (ast.Name, ast.Attribute)) and len(node.args) == 1 and not node.keywords:
        called = node.func.id if isinstance(node.func, ast.Name) else node.func.attr
        if (called in ("Decimal", "Fraction", "D", "F") or names.get(called, "").endswith((".Decimal", ".Fraction"))) and isinstance(node.args[0], ast.Constant):
            return str(node.args[0].value)
    if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.attr.isupper():
        return node.attr
    if isinstance(node, (ast.List, ast.Tuple)) and node.elts and not all(isinstance(e, ast.Constant) for e in node.elts):
        if any(isinstance(e, (ast.List, ast.Tuple)) for e in node.elts):
            try:
                return repr(ast.literal_eval(node))
            except ValueError:
                return None
        inner = [_written(e, names) for e in node.elts]
        return None if None in inner else "; ".join(inner)
    try:
        value = ast.literal_eval(node)
    except (ValueError, SyntaxError, TypeError):
        return None
    return value if isinstance(value, str) else "" if value is None else repr(value)


class _Inline(ast.NodeTransformer):
    """Cambia cada variable por el dato que la prueba le dio."""

    def __init__(self, given: dict[str, ast.expr]) -> None:
        self.given = given

    def visit_Name(self, node: ast.Name) -> ast.AST:
        return self.given.get(node.id, node) if isinstance(node.ctx, ast.Load) else node


def _data(body: list[ast.stmt], names: dict[str, str]) -> dict[str, ast.expr]:
    """Las variables a las que se da un dato, y una sola vez."""
    times, out = {}, {}
    for top in body:
        for n in ast.walk(top):
            if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store):
                times[n.id] = times.get(n.id, 0) + 1
    for n in body:
        if isinstance(n, ast.Assign) and len(n.targets) == 1:
            pairs = [(n.targets[0], n.value)]
            if isinstance(n.targets[0], ast.Tuple) and isinstance(n.value, ast.Tuple) and len(n.targets[0].elts) == len(n.value.elts):
                pairs = list(zip(n.targets[0].elts, n.value.elts, strict=True))
            out |= {t.id: v for t, v in pairs if isinstance(t, ast.Name) and times.get(t.id) == 1 and _written(v, names) is not None}
    return out


def _tables(fn: ast.FunctionDef) -> list[dict[str, ast.expr]]:
    """Las primeras filas de «parametrize»."""
    rows: list[dict[str, ast.expr]] = [{}]
    for d in fn.decorator_list:
        if isinstance(d, ast.Call) and ast.unparse(d.func).endswith("parametrize") and len(d.args) >= 2 and isinstance(d.args[1], (ast.List, ast.Tuple)):
            try:
                asked = ast.literal_eval(d.args[0])
            except ValueError:
                continue
            asked = [a.strip() for a in asked.split(",") if a.strip()] if isinstance(asked, str) else list(asked)
            found = []
            for row in d.args[1].elts[:4]:
                cells = [row] if len(asked) == 1 else row.elts if isinstance(row, (ast.Tuple, ast.List)) else []
                if len(cells) == len(asked):
                    found.append(dict(zip(asked, cells, strict=True)))
            rows = [a | b for a in rows for b in found or [{}]][:8]
    return rows


def _calls(tree: ast.Module, names: dict[str, str]):
    """Las llamadas de una prueba, cada una con sus datos ya puestos. Primero las que los traen escritos."""
    for n in ast.walk(tree):
        if isinstance(n, ast.Call):
            yield n, n
    shared = _data(tree.body, names)
    for fn in ast.walk(tree):
        if isinstance(fn, ast.FunctionDef):
            own = shared | _data(fn.body, names)
            for row in _tables(fn):
                given = {k: v for k, v in (own | row).items() if k not in names}
                if given:
                    for n in ast.walk(fn):
                        if isinstance(n, ast.Call) and any(isinstance(x, ast.Name) and x.id in given for a in [*n.args, *(k.value for k in n.keywords)] for x in ast.walk(a)):
                            yield n, _Inline(given).visit(copy.deepcopy(n))


def _known(names: dict[str, str]) -> dict[str, object]:
    """Los nombres de una prueba, para repetir su llamada tal cual."""
    out: dict[str, object] = {"D": Decimal, "F": Fraction, "Decimal": Decimal, "Fraction": Fraction}
    for name, source in names.items():
        for module, _, last in ((source, "", ""), source.rpartition(".")):
            try:
                out[name] = getattr(importlib.import_module(module), last) if last else importlib.import_module(module)
                if isinstance(out[name], type) and _ready(out[name]) and name != last:
                    out[name] = out[name]()
                break
            except (ImportError, AttributeError, ValueError):
                continue
    return out


def _same(call: ast.Call, known: dict, seen: dict) -> bool:
    """¿Da la pantalla lo mismo que la llamada de la prueba hecha directamente?"""
    from academic_core.application import engine_values as V

    try:
        direct = eval(compile(ast.fix_missing_locations(ast.Expression(call)), "tests", "eval"), dict(known))  # llamadas de nuestras propias pruebas
        return V.show(list(direct) if hasattr(direct, "__next__") else direct) == seen
    except Exception:
        return False


def examples(index: dict) -> dict[str, dict[str, str]]:
    from academic_core.application import engine_run as R
    from academic_core.application import engine_values as V

    where = {}
    for module, m in index.items():
        for item in m["items"]:
            where[f"{module}.{item[0]}"] = f"{module}:{item[0]}"
    for info in list(sys.modules.values()):           # los paquetes que vuelven a exportar lo de sus módulos
        if getattr(info, "__name__", "").startswith((PACKAGE, SERVICES)):
            for name, thing in vars(info).items():
                key = f"{getattr(thing, '__module__', '')}.{getattr(thing, '__qualname__', '')}"
                if key in where:
                    where.setdefault(f"{info.__name__}.{name}", where[key])
    tried: dict[str, int] = {}
    found: dict[str, dict[str, str]] = {}
    for path in sorted((ROOT / "tests").glob("test_*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        names = _names(tree)
        known = _known(names) if "academic_core." in " ".join(names.values()) else {}
        refused = {id(c) for n in ast.walk(tree) if isinstance(n, ast.With) and any("raises" in ast.unparse(i.context_expr) for i in n.items) for c in ast.walk(n)}
        for source, call in _calls(tree, names):
            if id(source) in refused:
                continue
            first, _, rest = ast.unparse(call.func).partition(".")
            key = where.get(names.get(first, "?") + ("." + rest if rest else ""))
            if key is None or key in found or tried.get(key, 0) >= 8 or any(isinstance(a, ast.Starred) for a in call.args) or any(k.arg is None for k in call.keywords):
                continue
            params = R.entry(key, index).params
            given = dict(zip([p.name for p in params], call.args, strict=False)) | {k.arg: k.value for k in call.keywords}
            texts = {p.name: _written(given[p.name], names) for p in params if p.name in given and p.kind != "trace"}
            if None in texts.values() or not texts and any(p.needed for p in params):
                continue
            tried[key] = tried.get(key, 0) + 1
            if sum(map(len, texts.values())) < 900 and not (r := R.run(key, texts, {}, index=index, limit=3.0)).error and _same(call, known, V.show(r.found)):
                found[key] = {k: v for k, v in texts.items() if v}
    return found


def dump(index: dict, sample: dict) -> str:
    lines = []
    for module, m in index.items():
        rows = ",\n".join("  " + json.dumps(i, ensure_ascii=False, separators=(",", ":")) for i in m["items"])
        lines.append(f"{json.dumps(module)}:{{\"about\":{json.dumps(m['about'], ensure_ascii=False)},\"items\":[\n{rows}]}}")
    tail = ",\n".join(f"  {json.dumps(k)}:{json.dumps(v, ensure_ascii=False)}" for k, v in sorted(sample.items()))
    return '{"modules":{\n' + ",\n".join(lines) + '},\n"examples":{\n' + tail + "}}\n"


def main() -> int:
    index, out = scan()
    count = {k: sum(i[1] == k for m in index.values() for i in m["items"]) for k in "foap"}
    print(f"{len(index)} módulos; funciones {count['f']}, objetos {count['o']}, acciones {count['a']}, datos de un objeto {count['p']}")
    print("fuera: " + "; ".join(f"{len(v)} {EXCLUDED[k]}" for k, v in out.items()))
    if "--check" in sys.argv:
        disk = json.loads(OUT.read_text(encoding="utf-8"))["modules"]
        cur = json.loads(json.dumps(index))
        same = disk == cur
        if not same:
            diffs = []
            for k in sorted(set(disk) | set(cur)):
                if disk.get(k) != cur.get(k):
                    diffs.append(k)
                    if len(diffs) >= 5:
                        break
            print(f"el índice no es el del código (difiere en {diffs}): ejecuta python tools/engine_index.py")
        else:
            print("al día")
        return 0 if same else 1
    sample = examples(index) if "--quick" not in sys.argv else json.loads(OUT.read_text(encoding="utf-8"))["examples"] if OUT.exists() else {}
    OUT.write_text(dump(index, sample), encoding="utf-8")
    print(f"{len(sample)} con ejemplo; {OUT.stat().st_size // 1024} kB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
