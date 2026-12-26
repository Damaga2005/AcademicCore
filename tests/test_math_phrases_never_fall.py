# SPDX-License-Identifier: MIT
"""Ninguna regla de frases puede reventar con una frase que encaja en ella: se inventan frases con la propia forma de cada regla."""

import random
import re
from re import _parser as parser

import pytest

from academic_core.application import math_detect, math_phrases, math_solver


def _class(item) -> str:
    kind, what = str(item[0]), item[1]
    if kind == "LITERAL":
        return re.escape(chr(what))
    if kind == "RANGE":
        return f"{re.escape(chr(what[0]))}-{re.escape(chr(what[1]))}"
    return {"CATEGORY_DIGIT": r"\d", "CATEGORY_SPACE": r"\s", "CATEGORY_WORD": r"\w", "CATEGORY_NOT_SPACE": r"\S", "CATEGORY_NOT_DIGIT": r"\D"}[str(what)]


def _one_of(items, r: random.Random) -> str:
    if str(items[0][0]) == "NEGATE":
        allowed = "[^" + "".join(map(_class, items[1:])) + "]"
        return next((c for c in "3x a2n5" if re.fullmatch(allowed, c)), "x")
    kind, what = r.choice(items)
    if str(kind) == "LITERAL":
        return chr(what)
    if str(kind) == "RANGE":
        return chr(r.randint(*what))
    return {"CATEGORY_DIGIT": r.choice("123456789"), "CATEGORY_SPACE": " ", "CATEGORY_WORD": r.choice("abn3")}.get(str(what), "x")


def _phrase(tree, r: random.Random) -> str:
    out = ""
    for kind, what in tree:
        kind = str(kind)
        if kind == "LITERAL":
            out += chr(what)
        elif kind in ("NOT_LITERAL", "ANY"):
            out += r.choice("x2+") if kind == "ANY" else "x"
        elif kind == "IN":
            out += _one_of(what, r)
        elif kind == "SUBPATTERN":
            out += _phrase(what[3], r)
        elif kind == "ATOMIC_GROUP":
            out += _phrase(what, r)
        elif kind == "BRANCH":
            out += _phrase(r.choice(what[1]), r)
        elif kind.endswith("_REPEAT"):
            low, high, inner = what
            out += "".join(_phrase(inner, r) for _ in range(r.randint(low, min(int(high), low + 1))))
    return out


@pytest.mark.parametrize("part", range(4))
def test_no_rule_falls(part):
    r, fits = random.Random(20261226 + part), 0
    for pattern, build, *_ in math_phrases._RULES[part::4]:
        tree = parser.parse(pattern.pattern, pattern.flags)
        for _ in range(12):
            m = pattern.fullmatch(" ".join(_phrase(tree, r).split()))
            if m:
                fits += 1
                build({k: v.strip() for k, v in m.groupdict().items() if v is not None})
    assert fits > 1000                                      # si no encajara casi ninguna, esto no probaría nada


@pytest.mark.parametrize("text, expected", [("¿Qué ángulo forman las agujas del reloj a las 3?", "90"), ("combinaciones con repetición de 5 en grupos de 3", "35"), ("variaciones de 5 elementos tomadas en grupos de 2", "20")])
def test_the_ones_that_fell(text, expected):
    g = math_detect.detect(text)[0]
    assert math_solver.solve(g.op, g.entry).rows[0]["text"].startswith(expected)
