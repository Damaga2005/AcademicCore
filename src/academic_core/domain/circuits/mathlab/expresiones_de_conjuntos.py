# SPDX-License-Identifier: MIT
"""Cuentas con conjuntos escritas como en clase: A ∪ B, (A ∩ B)ᶜ, A \\ (B ∪ C), con los conjuntos dados por sus elementos."""

from __future__ import annotations

import re

from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import ValidationError

_OPS = {"∪": "unión", "∩": "intersección", "\\": "diferencia", "△": "diferencia simétrica"}


def _malo(t: str) -> ValidationError:
    return ValidationError("BAD_INPUT: " + t)


def _elemento(t: str) -> object:
    t = t.strip().strip("'\"")
    return int(t) if re.fullmatch(r"-?\d+", t) else t


def lee(t: str) -> frozenset:
    """«{1, 2, a}» → sus elementos; «{}» y «∅», ninguno."""
    t = t.strip()
    if t in ("∅", "{}", "{ }"):
        return frozenset()
    if not (t.startswith("{") and t.endswith("}")) or re.search(r"[{}]|\.\.|…", t[1:-1]):
        raise _malo("un conjunto se escribe con sus elementos entre llaves: {1, 2, 3}")
    trozos = [x for x in re.split(r"[;,]", t[1:-1])]
    if any(not x.strip() for x in trozos):
        raise _malo("falta un elemento entre dos comas")
    return frozenset(map(_elemento, trozos))


def escribe(c) -> str:
    orden = sorted(c, key=lambda x: (isinstance(x, str), x))
    return "{" + ", ".join(map(str, orden)) + "}" if orden else "∅"


def _normal(t: str) -> str:
    for a, b in ((r"\bunion\b|∪|\bU\b(?=\s*[A-Z({])(?<=[\w)}]\sU)", "∪"), (r"\binterseccion\b|∩", "∩"), (r"\bmenos\b|[−–∖-]", "\\\\"), (r"[△∆Δ⊕]", "△")):
        t = re.sub(a, b, t)
    return re.sub(r"(?<=[A-Z)}])\s*(?:'|′|ᶜ|\^c\b|\^C\b)", "'", t)


def _arbol(t: str, nombres: set[str]):
    """Un árbol (operación, izquierda, derecha). Sin paréntesis no se mezclan operaciones distintas: A ∪ B ∩ C no significa lo mismo para todos."""
    fichas = re.findall(r"\{[^{}]*\}|[A-Z]|[∪∩\\△()']|∅|\S", _normal(t))
    pos = 0

    def atomo():
        nonlocal pos
        if pos >= len(fichas):
            raise _malo(f"«{t}» está a medias")
        f = fichas[pos]
        pos += 1
        if f == "(":
            r = cadena()
            if pos >= len(fichas) or fichas[pos] != ")":
                raise _malo("falta cerrar un paréntesis")
            pos += 1
        elif f.startswith("{") or f == "∅":
            r = ("dado", lee(f), None)
        elif f in nombres:
            r = ("nombre", f, None)
        else:
            raise _malo(f"no se sabe qué es «{f}»")
        while pos < len(fichas) and fichas[pos] == "'":
            pos += 1
            r = ("'", r, None)
        return r

    def cadena():
        nonlocal pos
        r, usada = atomo(), ""
        while pos < len(fichas) and fichas[pos] in _OPS:
            op = fichas[pos]
            if usada and (op != usada or op == "\\"):
                raise _malo("faltan paréntesis para saber qué se hace primero")
            usada = op
            pos += 1
            r = (op, r, atomo())
        return r

    r = cadena()
    if pos != len(fichas):
        raise _malo(f"sobra «{' '.join(fichas[pos:])}»")
    return r


def calcula(cuentas: list[str], conjuntos: dict[str, object], universal: object = None, trace: Trace | None = None) -> dict[str, str]:
    """Cada cuenta, hecha con los conjuntos enteros y comprobada elemento a elemento."""
    trace = trace if trace is not None else Trace()
    datos = {k: lee(v) if isinstance(v, str) else frozenset(v) for k, v in conjuntos.items()}
    todo = None if universal is None else lee(universal) if isinstance(universal, str) else frozenset(universal)
    if todo is not None and (fuera := [k for k, v in datos.items() if v - todo]):
        raise _malo(f"{fuera[0]} tiene elementos que no están en el conjunto universal")
    trace.metodo("conjuntos.cuenta", "Se hace cada operación con los elementos", why="unión: los que están en alguno; intersección: los que están en los dos; diferencia: los del primero que no están en el segundo")
    out = {}
    for texto in cuentas:
        arbol = _arbol(texto, set(datos) | ({"U"} if todo is not None else set()))

        def hace(n) -> frozenset:
            op, a, b = n
            if op == "dado":
                return a
            if op == "nombre":
                return todo if a == "U" and a not in datos else datos[a]
            if op == "'":
                if todo is None:
                    raise _malo("para el complementario hace falta el conjunto universal U")
                return todo - hace(a)
            x, y = hace(a), hace(b)
            r = x | y if op == "∪" else x & y if op == "∩" else x - y if op == "\\" else x ^ y
            trace.regla("conjuntos.paso", f"{escribe(x)} {op} {escribe(y)} = {escribe(r)}", why=f"la {_OPS[op]}")
            return r

        def esta(n, v) -> bool:
            op, a, b = n
            if op in ("dado", "nombre"):
                return v in (a if op == "dado" else todo if a == "U" and a not in datos else datos[a])
            if op == "'":
                return not esta(a, v)
            p, q = esta(a, v), esta(b, v)
            return p or q if op == "∪" else p and q if op == "∩" else p and not q if op == "\\" else p != q

        def dentro(n) -> frozenset:
            return n[1] if n[0] == "dado" else frozenset() if n[0] == "nombre" else dentro(n[1]) | (dentro(n[2]) if n[2] else frozenset())

        r = hace(arbol)
        posibles = frozenset().union(*datos.values(), todo or (), dentro(arbol))
        if r != frozenset(v for v in posibles if esta(arbol, v)):
            raise ValidationError("DISCREPANT: la cuenta y la comprobación elemento a elemento no coinciden")
        out[re.sub(r"\s*([∪∩\\△])\s*", r" \1 ", _normal(texto)).strip()] = escribe(r)
    return out


__all__ = ["calcula", "escribe", "lee"]
