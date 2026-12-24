# SPDX-License-Identifier: MIT
"""Evalúa las expresiones de un paso de cálculo del motor recorriendo su árbol, sin ``eval``.

El corrector las necesita para recalcular un paso con los valores del alumno. Las expresiones son
código del propio motor (el alumno solo aporta números). Se admite lo que esas expresiones usan y
todo lo demás se rechaza con ``ValueError``.
"""

from __future__ import annotations

import ast
import builtins
import operator
from typing import Any

_BINARIAS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
             ast.Div: operator.truediv, ast.Pow: operator.pow, ast.Mod: operator.mod,
             ast.FloorDiv: operator.floordiv}
_UNARIAS = {ast.USub: operator.neg, ast.UAdd: operator.pos, ast.Not: operator.not_}
_COMPARACIONES = {ast.Eq: operator.eq, ast.NotEq: operator.ne, ast.Lt: operator.lt,
                  ast.LtE: operator.le, ast.Gt: operator.gt, ast.GtE: operator.ge,
                  ast.Is: operator.is_, ast.IsNot: operator.is_not,
                  ast.In: lambda a, b: a in b, ast.NotIn: lambda a, b: a not in b}
_INTERNAS = {n: getattr(builtins, n) for n in (
    "abs", "all", "any", "bool", "complex", "dict", "enumerate", "float", "int", "isinstance", "len",
    "list", "max", "min", "pow", "range", "reversed", "round", "set", "sorted", "str", "sum", "tuple",
    "zip")}


def _asignar(destino: ast.AST, valor: Any, ambito: dict[str, Any]) -> None:
    if isinstance(destino, ast.Name):
        ambito[destino.id] = valor
    elif isinstance(destino, (ast.Tuple, ast.List)):
        for hijo, parte in zip(destino.elts, valor, strict=True):
            _asignar(hijo, parte, ambito)
    else:
        raise ValueError("destino no admitido")


def _recorrer(generadores: list[ast.comprehension], ambito: dict[str, Any]):
    if not generadores:
        yield ambito
        return
    primero, *resto = generadores
    for valor in _valor(primero.iter, ambito):
        local = dict(ambito)
        _asignar(primero.target, valor, local)
        if all(_valor(c, local) for c in primero.ifs):
            yield from _recorrer(resto, local)


def _valor(n: ast.AST, a: dict[str, Any]) -> Any:
    if isinstance(n, ast.Constant):
        return n.value
    if isinstance(n, ast.Name):
        if n.id in a:
            return a[n.id]
        if n.id in _INTERNAS:
            return _INTERNAS[n.id]
        raise NameError(n.id)
    if isinstance(n, ast.BinOp) and type(n.op) in _BINARIAS:
        return _BINARIAS[type(n.op)](_valor(n.left, a), _valor(n.right, a))
    if isinstance(n, ast.UnaryOp) and type(n.op) in _UNARIAS:
        return _UNARIAS[type(n.op)](_valor(n.operand, a))
    if isinstance(n, ast.Attribute) and not n.attr.startswith("__"):
        return getattr(_valor(n.value, a), n.attr)
    if isinstance(n, ast.Subscript):
        return _valor(n.value, a)[_valor(n.slice, a)]
    if isinstance(n, ast.Slice):
        return slice(*(None if x is None else _valor(x, a) for x in (n.lower, n.upper, n.step)))
    if isinstance(n, ast.Call):
        args: list[Any] = []
        for x in n.args:
            args.extend(_valor(x.value, a)) if isinstance(x, ast.Starred) else args.append(_valor(x, a))
        return _valor(n.func, a)(*args, **{k.arg: _valor(k.value, a) for k in n.keywords})
    if isinstance(n, (ast.Tuple, ast.List)):
        elementos: list[Any] = []
        for x in n.elts:
            elementos.extend(_valor(x.value, a)) if isinstance(x, ast.Starred) else elementos.append(_valor(x, a))
        return tuple(elementos) if isinstance(n, ast.Tuple) else elementos
    if isinstance(n, ast.Dict):
        return {_valor(k, a): _valor(v, a) for k, v in zip(n.keys, n.values)}
    if isinstance(n, (ast.GeneratorExp, ast.ListComp)):
        partes = (_valor(n.elt, local) for local in _recorrer(n.generators, a))
        return list(partes) if isinstance(n, ast.ListComp) else partes
    if isinstance(n, ast.IfExp):
        return _valor(n.body if _valor(n.test, a) else n.orelse, a)
    if isinstance(n, ast.BoolOp):
        for x in n.values:
            resultado = _valor(x, a)
            if bool(resultado) is isinstance(n.op, ast.Or):
                break
        return resultado
    if isinstance(n, ast.Compare):
        izquierda = _valor(n.left, a)
        for op, derecha in zip(n.ops, n.comparators):
            derecha = _valor(derecha, a)
            if not _COMPARACIONES[type(op)](izquierda, derecha):
                return False
            izquierda = derecha
        return True
    if isinstance(n, ast.Lambda):
        nombres = [p.arg for p in n.args.args]
        return lambda *v: _valor(n.body, {**a, **dict(zip(nombres, v, strict=True))})
    raise ValueError(f"construcción no admitida: {type(n).__name__}")


def evaluar(expresion: str, ambito: dict[str, Any]) -> Any:
    """Valor de ``expresion`` (una expresión de Python) con los nombres de ``ambito``."""
    return _valor(ast.parse(expresion, mode="eval").body, ambito)
