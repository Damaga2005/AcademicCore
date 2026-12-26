# SPDX-License-Identifier: MIT
"""Lo que se escribe pegado, como en la pizarra: ``xcosx``, ``sen2x``, ``sen²x``, ``xln(x)``, ``2πr``.

Trabaja sobre las palabras ya separadas por el lector. Lo que tiene dos lecturas (``senx^2``, ``cosxy``) se rechaza pidiendo el paréntesis: antes se leía como un producto de letras, s·e·n·x.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Sequence
from dataclasses import replace

from academic_core.domain.circuits.mathlab.expresiones_ast import invalid
from academic_core.domain.circuits.mathlab.mvexpr_base import _SPELLING_TO_NAME

_F = "cosec|cotg|sec|csc|cot|arcsen|arcsin|arccos|arctan|arctg|asin|acos|atan|sqrt|sen|sin|cos|tan|exp|log|tg|ln"
_CON_PARENTESIS = re.compile(rf"([A-Za-z]{{1,3}}?)({_F})")
_SIN_PARENTESIS = re.compile(rf"([A-Za-z]{{0,3}}?)({_F})(\d*)(pi|[A-Za-z])?")
_EMPIEZA = re.compile(rf"({_F})[A-Za-z]{{2,}}")


_VARIAS = re.compile(rf"(?:[A-Za-z]{{0,2}}?(?:{_F})\d*[A-Za-z]){{2,3}}")
_UNA = re.compile(rf"([A-Za-z]{{0,2}}?)({_F})(\d*)([A-Za-z])")
#: v0t es v₀·t y x1y1, x₁·y₁; x1 y v_max se quedan
_CON_SUBINDICE = re.compile(r"(?=\w*\d[A-Za-z])(?:[A-Za-z]\d*){2,4}")


def en_texto(texto: str) -> str:
    """Lo mismo sobre el texto, para quien busca letras sueltas en él: «y″ + y = xsenx» → «y″ + y = x*sen(x)». Lo dudoso se deja: lo dirá el lector."""
    def parte(m: re.Match) -> str:
        w = m[0]
        if w in _SPELLING_TO_NAME or re.match(r"\s*(?:\^|\*\*|[⁰¹²³⁴-⁹⁻(])", m.string[m.end():]):
            return w
        trozos = _UNA.findall(w) if _VARIAS.fullmatch(w) else [g.groups()] if (g := _SIN_PARENTESIS.fullmatch(w)) and (g[3] or g[4]) else []
        if not trozos or any(f == "log" and n for _a, f, n, _x in trozos):
            return w
        return "*".join("".join(c + "*" for c in a) + f"{f}({n}{x or ''})" for a, f, n, x in trozos)
    return re.sub(r"(?<![A-Za-z_\\])[A-Za-z]\w*", parte, texto)


def separa(tokens: Sequence, nombres: frozenset[str], op: Callable[[str, int], object], numero: Callable[[str, int], object]) -> list:
    out: list = []
    k = 0

    def es(j: int, *valores: str) -> bool:
        return j < len(tokens) and tokens[j].kind == "op" and tokens[j].value in valores

    while k < len(tokens):
        t = tokens[k]
        k += 1
        if t.kind != "name" or t.value in nombres:
            out.append(t)
            continue
        nombre = t.value
        if nombre not in _SPELLING_TO_NAME and _VARIAS.fullmatch(nombre) and not es(k, "^", "**", "("):      # senxcosx
            for a, f, n, x in _UNA.findall(nombre):
                out += [replace(t, value=a)] * bool(a) + [replace(t, value=f), op("(", t.pos)] + ([numero(n, t.pos)] if n else []) + [replace(t, value=x), op(")", t.pos)]
            continue
        if nombre not in _SPELLING_TO_NAME and not _SIN_PARENTESIS.fullmatch(nombre) and _CON_SUBINDICE.fullmatch(nombre) and not es(k, "("):      # v0t
            out += [replace(t, value=w) for w in re.findall(r"[A-Za-z]\d*", nombre)]
            continue
        if nombre not in _SPELLING_TO_NAME and (es(k, "(") or es(k, "^", "**")) and (m := _CON_PARENTESIS.fullmatch(nombre)):
            out.append(replace(t, value=m[1]))              # xsin(x), xsin²(x)
            nombre = m[2]
            t = replace(t, value=nombre)
        if nombre in _SPELLING_TO_NAME:
            hecho = _elevada(tokens, k, t, op) if es(k, "^", "**") else None
            if hecho is None:
                out.append(t)
            else:
                out += hecho[0]
                k = hecho[1]
            continue
        if es(k, "(") or not (m := _SIN_PARENTESIS.fullmatch(nombre)) or not (m[3] or m[4]):
            if _EMPIEZA.fullmatch(nombre) and not es(k, "("):
                f = _EMPIEZA.fullmatch(nombre)[1]
                raise invalid("PARSE_ERROR", f"«{nombre}»: escribe entre paréntesis lo que va dentro, {f}({nombre[len(f):]})")
            out.append(t)
            continue
        antes, f, cifras, letra = m[1], m[2], m[3], m[4] or ""
        if es(k, "^", "**"):
            raise invalid("PARSE_ERROR", f"«{nombre}^…» se puede leer de dos maneras: escribe {f}({cifras}{letra})^… o {f}({cifras}{letra}^…)")
        if f == "log" and cifras:
            raise invalid("PARSE_ERROR", f"«{nombre}»: escribe log({cifras}{letra}), o log({cifras}, {letra or 'x'}) si {cifras} es la base")
        if antes:
            out.append(replace(t, value=antes))
        out += [replace(t, value=f), op("(", t.pos)]
        if cifras:
            out.append(numero(cifras, t.pos))
        if letra:
            out.append(replace(t, value=letra))
        out.append(op(")", t.pos))
    return out


def _elevada(tokens: Sequence, k: int, f, op: Callable) -> tuple[list, int] | None:
    """``sen^2x``, ``sen^2(x)``, ``sen²2x`` → (sen(…))^2. Un exponente negativo no: sen⁻¹ es el arco para unos y 1/sen para otros."""
    j = k + 1
    entre = j < len(tokens) and tokens[j].value == "("
    j += entre
    if not (j < len(tokens) and tokens[j].kind == "num" and tokens[j].value.isdigit()):
        return None
    grado = tokens[j]
    j += 1
    if entre:
        if not (j < len(tokens) and tokens[j].value == ")"):
            return None
        j += 1
    if j >= len(tokens):
        return None
    if tokens[j].kind == "op" and tokens[j].value == "(":
        nivel, fin = 0, j
        while fin < len(tokens):
            nivel += {"(": 1, ")": -1}.get(tokens[fin].value, 0) if tokens[fin].kind == "op" else 0
            fin += 1
            if not nivel:
                break
        dentro = list(tokens[j + 1:fin - 1])
    else:
        fin = j + (tokens[j].kind == "num")
        if fin < len(tokens) and tokens[fin].kind == "name" and (len(tokens[fin].value) == 1 or tokens[fin].value == "pi"):
            fin += 1
        dentro = list(tokens[j:fin])
    if not dentro or fin < len(tokens) and tokens[fin].kind == "op" and tokens[fin].value in ("^", "**"):
        return None
    p = f.pos
    return [f, op("(", p), *dentro, op(")", p), op("^", p), grado], fin


__all__ = ["en_texto", "separa"]
