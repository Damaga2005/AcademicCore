# SPDX-License-Identifier: MIT
"""El texto del motor de Matemáticas, como se lee en un libro."""

from __future__ import annotations

import re

_POWER = re.compile(r"\^\(([^()]{1,24})\)|\^\{([^{}]{1,24})\}|\^([−-]?\w+)")
_UP = dict(zip("0123456789+-−=abcdefghijklmnoprstuvwxyz ", "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁻⁼ᵃᵇᶜᵈᵉᶠᵍʰⁱʲᵏˡᵐⁿᵒᵖʳˢᵗᵘᵛʷˣʸᶻ ", strict=True))
_LOW = str.maketrans("-0123456789", "₋₀₁₂₃₄₅₆₇₈₉")


def _raise(m: re.Match) -> str:
    inside = next(g for g in m.groups() if g is not None)
    up = "".join(_UP.get(c, "\0") for c in inside).replace(" ", "")
    return m[0] if "\0" in up else up


def _exponentials(t: str) -> str:
    """exp(−2t) → e^(−2t); con una potencia detrás, (e^x)^2, que e^x^2 se lee de otra manera."""
    at = 0
    while m := re.compile(r"(?<![A-Za-zÀ-ÿ])exp\(").search(t, at):
        deep, end = 0, -1
        for j in range(m.end() - 1, len(t)):
            deep += (t[j] == "(") - (t[j] == ")")
            if not deep:
                end = j
                break
        at = m.start() + 1
        if end < 0:
            continue
        new = "e" if t[m.end():end] == "1" else "e^" + t[m.end() - 1:end + 1]
        t = t[:m.start()] + (f"({new})" if t[end + 1:end + 2] == "^" and new != "e" else new) + t[end + 1:]
    return t


def pretty(text: str) -> str:
    """El texto del motor para leer: exponentes arriba, · y π. No interpreta nada más; lo que no se puede subir se queda como estaba."""
    t = re.sub(r"∫_(-?\d+)\^", lambda m: "∫" + m[1].translate(_LOW) + "^", str(text).replace("**", "^").replace("+ -", "− "))
    t = _exponentials(t)
    t = _POWER.sub(_raise, t)
    t = re.sub(r"(?<=[\w)\]⁰-⁹²³¹])\s?\*\s?(?=[\w(\[])", "·", t)
    for word, sign in (("pi", "π"), ("oo", "∞"), ("inf", "∞"), ("sqrt", "√"), ("theta", "θ"), ("lambda", "λ"), ("alpha", "α")):
        t = re.sub(rf"(?<![A-Za-zÀ-ÿ]){word}(?![A-Za-zÀ-ÿ])", sign, t)
    t = re.sub(r"(?<![A-Za-zÀ-ÿ])raiz\(((?:[^(),]|\([^()]*\))+), ([34])\)", lambda m: {"3": "∛", "4": "∜"}[m[2]] + (m[1] if re.fullmatch(r"\d+|[a-zπ]", m[1]) else f"({m[1]})"), t)
    t = re.sub(r"(?<![A-Za-zÀ-ÿ])raiz\(((?:[^(),]|\([^()]*\))+), (\d+)\)", lambda m: "".join(_UP[c] for c in m[2]) + "√" + (m[1] if re.fullmatch(r"\d+|[a-zπ]", m[1]) else f"({m[1]})"), t)
    t = re.sub(r"√\((\d+|[a-zπ])\)(?![\w(\[⁰-⁹²³¹^])", r"√\1", t)
    return t.replace("<=", "≤").replace(">=", "≥")


__all__ = ["pretty"]
