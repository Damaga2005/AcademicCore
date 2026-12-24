# SPDX-License-Identifier: MIT
"""Una fórmula del motor escrita en una línea de texto: «v = √(2·g·h) = √(2 · 9,8 · 45) ≈ 29,7 m/s». Para pegarla en unos apuntes o leerla en voz alta.

Con una orden que no conoce lanza ``ValueError``: mejor sin fórmula que con media.
"""

from __future__ import annotations

import re

from academic_core.application.formula_symbols import BIG, BIN, CAPITAL, FENCE, GREEK, LIMITS, NAMES, PLAIN, REL, SCRIPT

_TOKEN = re.compile(r"\\[A-Za-z]+|\\.|\d+(?:[.,]\d+)?|\s+|.", re.DOTALL)
_UP = dict(zip("0123456789+-−=()ni", "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁻⁼⁽⁾ⁿⁱ", strict=True))
_LOW = dict(zip("0123456789+-−=()aehijklmnoprstuvx", "₀₁₂₃₄₅₆₇₈₉₊₋₋₌₍₎ₐₑₕᵢⱼₖₗₘₙₒₚᵣₛₜᵤᵥₓ", strict=True))
_MARKS = {"bar": "\u0304", "overline": "\u0304", "hat": "\u0302", "tilde": "\u0303", "vec": "\u20d7", "dot": "\u0307", "ddot": "\u0308"}
_SETS = {"R": "ℝ", "C": "ℂ", "N": "ℕ", "Z": "ℤ", "Q": "ℚ"}


def _simple(t: str) -> bool:
    """¿Se puede poner al lado de una barra o de un exponente sin paréntesis?"""
    if re.fullmatch(r"[\w,.′½*\u0300-\u036f\u20d7°ℏℓ₀-ₜ⁰-ⁿ²³¹∞]+", t):
        return True
    if t[:2] == "√(":
        return _simple(t[1:])
    if t[:1] in "([" and t[-1:] in ")]":                    # ya los lleva, y son pareja
        deep = 0
        for i, c in enumerate(t):
            deep += (c in "([") - (c in ")]")
            if not deep:
                return i == len(t) - 1
    return False


def _held(t: str) -> str:
    return t if _simple(t) else f"({t})"


class _Reader:
    def __init__(self, source: str) -> None:
        self.t, self.i = [w for w in _TOKEN.findall(source)], 0

    def peek(self) -> str:
        while self.i < len(self.t) and self.t[self.i].isspace():
            self.i += 1
        return self.t[self.i] if self.i < len(self.t) else ""

    def take(self) -> str:
        t = self.peek()
        self.i += 1
        return t

    def raw(self) -> str:
        if self.take() != "{":
            raise ValueError("esperaba {")
        out, deep = [], 1
        while self.i < len(self.t):
            t = self.t[self.i]
            self.i += 1
            deep += (t == "{") - (t == "}")
            if not deep:
                return "".join(out)
            out.append(t)
        raise ValueError("falta }")

    def group(self) -> str:
        return write(self.raw()) if self.peek() == "{" else self.atom()

    def row(self, *ends: str) -> str:
        out: list[str] = []
        while (t := self.peek()) not in ends:
            if not t:
                raise ValueError(f"falta {' o '.join(ends)}")
            out.append(self.scripted(out))
        text = re.sub(r" {2,}", " ", "".join(out))
        text = re.sub(r"([(\[]|^|[=≈≤≥<>→⇒,] ?) ?− ", r"\1−", text)          # signo, no resta
        return re.sub(r"(?<=[(\[]) +| +(?=[)\]])", "", text).strip()

    def scripted(self, before: list[str]) -> str:
        what = self.peek()
        base = self.atom()
        while (t := self.peek()) in ("^", "_", "'", "!") and t:
            self.take()
            if t in "'!":
                base += "′" if t == "'" else "!"
                continue
            body = self.group()
            if t == "^" and body in ("°", "·"):             # E^{*}: el asterisco es una marca, no un producto
                base += "°" if body == "°" else "*"
                continue
            if t == "^" and what in (r"\frac", r"\dfrac", r"\tfrac", r"\sqrt"):
                base = f"({base})"
            table = _UP if t == "^" else _LOW
            if body and all(c in table for c in body):
                base += "".join(table[c] for c in body)
            else:
                base += ("^" if t == "^" else "_") + (body if t == "_" and "," not in body and " " not in body else _held(body))
        if what in (r"\frac", r"\dfrac", r"\tfrac") and "/" in base and self._factor():
            base = f"({base})"                               # (k/m) x, para que no se lea k/(m x)
        if (what.lstrip("\\") in (*NAMES, *LIMITS) or what == r"\operatorname") and (after := self.peek()) not in ("", r"\left", "(", "}", ")"):
            return base + (" " if after != r"\," else "")
        return base

    def atom(self) -> str:  # noqa: C901 - un caso por orden
        t = self.take()
        if t == "{":
            self.i -= 1
            return self.group()
        if not t:
            raise ValueError("fórmula sin acabar")
        if not t.startswith("\\"):
            if t[0].isdigit():
                return t.replace(".", ",")
            if t in "+-−":
                return f" {'−' if t != '+' else '+'} "
            if t in "=<>≤≥≈→∈≠":
                return f" {t} "
            if t in "^_&~#%$":
                raise ValueError(f"no esperaba {t!r}")
            return {"*": "·", ",": ", ", ";": "; ", ":": ": "}.get(t, t)
        name = t[1:]
        if name in (",", ":", ";", " ", "quad", "qquad"):
            return "   " if name.endswith("quad") else " "
        if name == "!":
            return ""
        if name in ("frac", "dfrac", "tfrac"):
            top, low = self.group(), self.group()
            if (top, low) == ("1", "2"):
                return "½"
            return f"{top if _simple(top) else f'({top})'}/{_held(low)}"
        if name == "sqrt":
            degree = ""
            if self.peek() == "[":
                self.take()
                degree = self.row("]")
                self.take()
            body = self.group()
            return ({"": "√", "3": "∛", "4": "∜"}.get(degree) or f"raíz {degree} de ") + (body if len(body) == 1 or body.isdigit() else f"({body})")
        if name == "left":
            a = FENCE.get(self.take())
            body = self.row(r"\right")
            self.take()
            b = FENCE.get(self.take())
            if a is None or b is None:
                raise ValueError("delimitador desconocido")
            return body if a == "(" and b == ")" and _simple(body) and body[:1] == "(" else a + body + b
        if name == "mathrm" and re.search(r"[\^_\\]", self.t[self.i + 1] + "".join(self.t[self.i + 1:self.i + 12]).split("}")[0]):
            return self.group()
        if name in ("mathrm", "text", "textrm", "mathit", "mathbf"):
            return self.raw().replace("\\", "").replace(".", "." if name == "text" else "·")
        if name == "operatorname":
            return self.raw()
        if name in _MARKS:
            body = self.group()
            return body[:1] + _MARKS[name] + body[1:]
        if name in BIG:
            return BIG[name] + ("" if self.peek() == "_" else " ")
        for table in (LIMITS, NAMES, GREEK, CAPITAL):
            if name in table:
                return table[name]
        if name in BIN:
            return f" {BIN[name]} " if name != "times" else "·" if self._power() else " × "
        if name in REL and REL[name]:
            return f" {REL[name]} "
        if name in PLAIN and PLAIN[name]:
            return PLAIN[name]
        if FENCE.get(t):
            return FENCE[t]
        if name in "%#&_$":
            return name
        if name == "mathcal":
            return "".join(SCRIPT.get(c, c) for c in self.raw())
        if name == "mathbb":
            return _SETS.get(x := self.raw(), x)
        raise ValueError(f"no conozco {t}")

    def _factor(self) -> bool:
        """¿Sigue algo que multiplica sin signo?"""
        t = next((t for t in self.t[self.i:] if not t.isspace() and t not in (r"\,", r"\;", r"\:", r"\ ", r"\!")), "")
        return t[:1].isalnum() or t in ("(", "{", "[", r"\left", r"\sqrt", r"\frac", r"\vec", r"\bar", r"\mathrm") or t[1:] in GREEK or t[1:] in CAPITAL or t[1:] in NAMES

    def _power(self) -> bool:
        """¿Es la notación científica: «3 \\times 10^{…}»?"""
        return self.peek() == "10" and "".join(self.t[self.i:self.i + 2]) == "10^"


def write(source: str) -> str:
    """La fórmula en una línea; ``ValueError`` si no se entiende."""
    return _Reader(source).row("")


__all__ = ["write"]
