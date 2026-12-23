# SPDX-License-Identifier: MIT
"""Una función de transferencia escrita como en un examen: ``10(s+2)/(s(s²+3s+9))``."""

from __future__ import annotations

import re
from fractions import Fraction

from academic_core.application.circuit_rig import RigError
from academic_core.domain.circuits.control.ratio import MAX_DEGREE, UNIT, Ratio

_PREFIX = {"p": -12, "n": -9, "u": -6, "µ": -6, "μ": -6, "m": -3, "k": 3, "M": 6, "G": 9}
_TOKEN = re.compile(r"\s*(?:(?P<num>\d+(?:[.,]\d+)?(?:[eE][+-]?\d+)?|[.,]\d+(?:[eE][+-]?\d+)?)(?P<pre>[pnuµμmkMG](?![A-Za-z]))?|(?P<s>[sS])|(?P<op>\*\*|[-+*/^()\[\]]))")
_UPPER = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹", "0123456789")


_BITS = 2000                                                               # un exponente enorme o potencias encadenadas pedirían enteros sin fin


def _fits(r: Ratio) -> Ratio:
    if any(max(abs(c.numerator), c.denominator).bit_length() > _BITS for c in (*r.num, *r.den)):
        raise _bad("tiene números demasiado grandes o demasiado pequeños")
    return r


def _bad(why: str) -> RigError:
    return RigError(why)


def parse_ratio(text: str) -> Ratio:
    """Suma, resta, producto (también sin escribirlo), división, potencias enteras y paréntesis. La única letra es ``s``."""
    raw = str(text).replace("−", "-").replace("·", "*").replace("×", "*").replace("÷", "/").strip()
    raw = re.sub(r"[⁰¹²³⁴⁵⁶⁷⁸⁹]+", lambda m: "^" + m[0].translate(_UPPER), raw)
    if len(raw) > 400:
        raise _bad("es demasiado larga")
    tokens, at = [], 0
    while at < len(raw):
        m = _TOKEN.match(raw, at)
        if m is None:
            raise _bad(f"no se entiende «{raw[at:].strip()[:12]}». Se escribe con s, números, + − · / ^ y paréntesis")
        if m["num"]:
            if abs(int((re.search(r"[eE]([+-]?\d+)", m["num"]) or "+0")[1])) > 60:
                raise _bad(f"el número {m['num']} se sale de lo que se puede estudiar")
            value = Fraction(m["num"].replace(",", ".") if m["num"][0] not in ".," else "0." + m["num"][1:])
            tokens.append(("n", value * Fraction(10) ** _PREFIX.get(m["pre"], 0)))
        elif m["s"]:
            tokens.append(("s", None))
        else:
            tokens.append(({"**": "^", "[": "(", "]": ")"}.get(m["op"], m["op"]), None))
        at = m.end()
        at += len(raw[at:]) - len(raw[at:].lstrip())
    if not tokens:
        raise _bad("está vacía")
    where = 0

    def peek() -> str:
        return tokens[where][0] if where < len(tokens) else ""

    def take() -> tuple:
        nonlocal where
        where += 1
        return tokens[where - 1]

    def total() -> Ratio:
        out = product()
        while peek() in ("+", "-"):
            sign = take()[0]
            term = product()
            out = _fits(out + (term if sign == "+" else Ratio((Fraction(-1),)) * term))
        return out

    def product() -> Ratio:
        out = signed()
        while peek() and peek() in "*/ns(":
            if peek() == "/":
                take()
                below = signed()
                if not any(below.num):
                    raise _bad("se divide por cero")
                out = _fits(out * below.inverse())
            else:
                if peek() == "*":
                    take()
                out = _fits(out * signed())
        return out

    def signed() -> Ratio:
        if peek() in ("+", "-"):
            return (Ratio((Fraction(-1),)) if take()[0] == "-" else UNIT) * signed()
        return power()

    def power() -> Ratio:
        base = atom()
        if peek() != "^":
            return base
        take()
        minus = peek() == "-" and bool(take())
        kind, value = take() if peek() == "n" else ("", None)
        if kind != "n" or value.denominator != 1 or value > MAX_DEGREE:
            raise _bad(f"los exponentes son enteros hasta {MAX_DEGREE}")
        out = UNIT
        for _ in range(int(value)):
            out = _fits(out * base)
        if minus and not any(out.num):
            raise _bad("se divide por cero")
        return out.inverse() if minus else out

    def atom() -> Ratio:
        kind, value = take() if peek() else ("", None)
        if kind == "n":
            return Ratio((value,))
        if kind == "s":
            return Ratio((Fraction(1), Fraction(0)))
        if kind == "(":
            out = total()
            if peek() != ")":
                raise _bad("falta cerrar un paréntesis")
            take()
            return out
        raise _bad("acaba antes de tiempo" if not kind else f"sobra «{kind}»")

    out = total()
    if peek():
        raise _bad("sobra un paréntesis")
    return out


__all__ = ["parse_ratio"]
