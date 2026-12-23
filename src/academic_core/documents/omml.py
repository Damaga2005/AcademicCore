# SPDX-License-Identifier: MIT
"""OMML → LaTeX (F3.1 §9): adapted from Conversor `omml_to_latex`.

Covers fractions, scripts, roots, delimiters, matrices, n-ary operators,
functions, limits, accents, bars, braces, cases and aligned equations. The
output is checked in the tests by reading it back (``tests/test_math_fidelity.py``).
Safe XML: stdlib ElementTree (no external entities), explicit depth/node
limits, byte cap. Never executes macros. Stdlib-only: safe in documents layer.
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET

from academic_core.documents import limits as L
from academic_core.documents import math_tex as T
from academic_core.errors import AdapterError, ValidationError

OMML_OPERATOR_MAP = {
    "∑": r"\sum", "∫": r"\int", "∏": r"\prod", "±": r"\pm", "×": r"\times",
    "÷": r"\div", "·": r"\cdot", "≤": r"\le", "≥": r"\ge", "≠": r"\ne",
    "∈": r"\in", "→": r"\to", "∞": r"\infty", "∂": r"\partial", "∇": r"\nabla",
    "α": r"\alpha", "β": r"\beta", "γ": r"\gamma", "δ": r"\delta",
    "ε": r"\varepsilon", "ζ": r"\zeta", "η": r"\eta", "θ": r"\theta",
    "λ": r"\lambda", "μ": r"\mu", "π": r"\pi", "ρ": r"\rho", "σ": r"\sigma",
    "τ": r"\tau", "φ": r"\phi", "ϕ": r"\varphi", "χ": r"\chi", "ψ": r"\psi",
    "ω": r"\omega", "Γ": r"\Gamma", "Δ": r"\Delta", "Θ": r"\Theta",
    "Λ": r"\Lambda", "Ξ": r"\Xi", "Π": r"\Pi", "Σ": r"\Sigma",
    "Φ": r"\Phi", "Ψ": r"\Psi", "Ω": r"\Omega",
}

_M_NS = "{http://schemas.openxmlformats.org/officeDocument/2006/math}"


def _local(tag: str) -> str:
    return tag.split("}", 1)[1] if "}" in tag else tag


class _Budget:
    def __init__(self) -> None:
        self.nodes = 0

    def tick(self) -> None:
        self.nodes += 1
        if self.nodes > L.MAX_XML_NODES:
            raise AdapterError("TRACE_LIMIT: OMML exceeds node budget",
                               code="AC-ADP-221")


def parse_omml_fragment(xml_text: str | bytes) -> ET.Element:
    """Parse an OMML fragment/element safely (raises AdapterError/ValidationError)."""
    if isinstance(xml_text, str):
        raw = xml_text.encode("utf-8", "surrogatepass")
    else:
        raw = bytes(xml_text)
    if len(raw) > L.MAX_ZIP_MEMBER_BYTES:
        raise AdapterError("TRACE_LIMIT: OMML fragment too large", code="AC-ADP-220")
    if b"<!ENTITY" in raw.upper() or b"<!DOCTYPE" in raw.upper():
        raise AdapterError("SECURITY: OMML with DOCTYPE/ENTITY rejected",
                           code="AC-ADP-222")
    try:
        return ET.fromstring(raw)
    except ET.ParseError as e:
        raise ValidationError(f"MALFORMED_OMML: {e}", code="AC-VAL-220") from None


_ESCAPE = {"{": r"\{", "}": r"\}", "%": r"\%", "#": r"\#", "$": r"\$", "_": r"\_", "&": r"\&",
           "\\": r"\backslash ", "^": r"\text{^}", "~": r"\sim "}
#: one LaTeX command per character (the first name in the parser's tables wins)
_COMMANDS: dict[str, str] = {}
for _table in (T.LETTERS, T.OPERATORS, T.BIG):
    for _name, _char in _table.items():
        if len(_char) == 1 and not _char.isascii():
            _COMMANDS.setdefault(_char, "\\" + _name)
_COMMANDS.update({a: b for a, b in OMML_OPERATOR_MAP.items()})
_COMMANDS.update({"−": "-", "′": "'", "″": "''", "‖": r"\Vert", "∣": r"\mid"})
_ACCENTS = {"\u0302": "hat", "^": "hat", "ˆ": "hat", "\u0303": "tilde", "~": "tilde", "˜": "tilde",
            "\u20d7": "vec", "→": "vec", "\u20d6": "overleftarrow", "\u0307": "dot", ".": "dot", "˙": "dot",
            "\u0308": "ddot", "..": "ddot", "¨": "ddot", "\u20db": "dddot", "\u030c": "check",
            "\u0306": "breve", "\u0301": "acute", "\u0300": "grave", "\u030a": "mathring",
            "\u0305": "bar", "\u0304": "bar", "¯": "bar", "‾": "bar"}
_DELIMITERS = {"(": "(", ")": ")", "[": "[", "]": "]", "{": r"\{", "}": r"\}", "|": "|", "∣": "|",
               "‖": r"\Vert", "∥": r"\Vert", "⟨": r"\langle", "⟩": r"\rangle", "〈": r"\langle",
               "〉": r"\rangle", "⌊": r"\lfloor", "⌋": r"\rfloor", "⌈": r"\lceil", "⌉": r"\rceil"}
_MATRICES = {("(", ")"): "pmatrix", ("[", "]"): "bmatrix", ("{", "}"): "Bmatrix", ("|", "|"): "vmatrix",
             ("‖", "‖"): "Vmatrix"}
_NAMED = set(T.FUNCTIONS) | set(T.LOCAL_FUNCTIONS)
_LIMITS = {value: key for key, value in T.LIMIT_FUNCTIONS.items()}
#: mathematical alphabets back to their plain letter and LaTeX command
_PLAIN: dict[str, tuple[str, str]] = {}
for _style in ("mathbf", "boldsymbol", "mathbb", "mathcal", "mathfrak", "mathsf", "mathtt"):
    for _char in "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789αβγδθλμπρστφωΓΔΘΛΠΣΦΨΩ":
        _styled = T.styled(_char, _style)
        if _styled != _char:
            _PLAIN.setdefault(_styled, (_style, _char))


def _join(parts) -> str:
    """Concatenate LaTeX, keeping a command apart from a letter that follows it."""
    out = ""
    for part in parts:
        if out and part[:1].isalpha() and re.search(r"\\[A-Za-z]+$", out):
            out += " "
        out += part
    return out


def _symbol(char: str) -> str:
    if char in _PLAIN:
        style, plain = _PLAIN[char]
        return f"\\{style}{{{_symbol(plain)}}}"
    if char in _ESCAPE:
        return _ESCAPE[char]
    command = _COMMANDS.get(char)
    if command:
        return command + " " if command[-1].isalpha() else command
    return char


class _Reader:
    def __init__(self, budget: _Budget):
        self.budget = budget
        self.depth = 0

    @staticmethod
    def child(node, name: str):
        for c in node:
            if isinstance(c.tag, str) and _local(c.tag) == name:
                return c
        return None

    def prop(self, node, group: str, name: str) -> str | None:
        """``m:val`` of ``group/name``; ``None`` when the element is absent."""
        properties = self.child(node, group)
        element = self.child(properties, name) if properties is not None else None
        if element is None:
            return None
        return element.get(f"{_M_NS}val", element.get("val", ""))

    def part(self, node, name: str) -> str:
        found = self.child(node, name)
        return self.children(found).strip() if found is not None else ""

    def children(self, node) -> str:
        return _join(self.read(c) for c in node if isinstance(c.tag, str)).replace("\u200b", "")

    def read(self, node) -> str:
        self.depth += 1
        if self.depth > L.MAX_XML_DEPTH:
            raise AdapterError("TRACE_LIMIT: OMML nesting too deep", code="AC-ADP-223")
        self.budget.tick()
        name = _local(node.tag) if isinstance(node.tag, str) else ""
        handler = getattr(self, "_" + name, None) if name.isalpha() else None
        if handler is not None:
            out = handler(node)
        elif name.endswith("Pr"):
            out = ""
        else:
            out = self.children(node) or (node.text or "" if name == "t" else "")
        self.depth -= 1
        return out

    # -- runs -------------------------------------------------------------------
    def _r(self, node) -> str:
        text = "".join(c.text or "" for c in node if _local(c.tag) == "t").replace("\u200b", "")
        if not text:
            return ""
        properties = self.child(node, "rPr")
        if properties is not None and self.child(properties, "nor") is not None:
            if text.strip() in ("|", "∣", "&"):
                return text.strip()
            if re.fullmatch(r"[\d.,]+", text):
                return text.replace(",", "{,}")
            return r"\text{" + "".join(_ESCAPE.get(c, c) if c in "%&#_$" else c for c in text) + "}"
        if not text.strip():
            return r"\quad " if "\u2003" in text else r"\, "
        style = self.prop(node, "rPr", "sty")
        script = self.prop(node, "rPr", "scr")
        stripped = text.strip()
        if script == "double-struck" or script == "script":
            return ("\\mathbb" if script == "double-struck" else "\\mathcal") + "{" + stripped + "}"
        if style == "b" and stripped.isalnum():
            return "\\mathbf{" + stripped + "}"
        if style == "p" and len(stripped) > 1 and stripped.isalpha() and stripped.isascii():
            return "\\" + stripped + " " if stripped in _NAMED else "\\mathrm{" + stripped + "}"
        return "".join(_symbol(c) if c != " " else " " for c in text)

    def _t(self, node) -> str:
        return "".join(_symbol(c) for c in node.text or "")

    # -- constructs ---------------------------------------------------------------
    def _f(self, node) -> str:
        num, den = self.part(node, "num"), self.part(node, "den")
        if self.prop(node, "fPr", "type") == "noBar":
            return f"\\genfrac{{}}{{}}{{0pt}}{{}}{{{num}}}{{{den}}}"
        return f"\\frac{{{num}}}{{{den}}}"

    def _base(self, node) -> str:
        base = self.part(node, "e")
        # one atom can take a script as it is; anything longer needs braces
        if re.fullmatch(r"\\[A-Za-z]+ ?|.|\\left.*\\right[^ ]*|\\math[a-z]+\{[^{}]*\}", base):
            return base
        return "{" + base + "}"

    def _scripts(self, node, base: str) -> str:
        out = base.strip()
        for role, mark in (("sub", "_"), ("sup", "^")):
            part = self.part(node, role)
            if part and role == "sup" and set(part) == {"'"}:
                out += part  # primes
            elif part:
                out += f"{mark}{{{part}}}"
        return out

    def _sSup(self, node) -> str:
        return self._scripts(node, self._base(node))

    _sSub = _sSubSup = _sSup

    def _sPre(self, node) -> str:
        return self._scripts(node, "{}") + self.part(node, "e")

    def _rad(self, node) -> str:
        degree, body = self.part(node, "deg"), self.part(node, "e")
        return f"\\sqrt[{degree}]{{{body}}}" if degree else f"\\sqrt{{{body}}}"

    def _nary(self, node) -> str:
        char = self.prop(node, "naryPr", "chr")
        out = _symbol(char).strip() if char else r"\int"
        for role, mark in (("sub", "_"), ("sup", "^")):
            part = self.part(node, role)
            if part and self.prop(node, "naryPr", role + "Hide") not in ("1", "on", "true"):
                out += f"{mark}{{{part}}}"
        body = self.part(node, "e")
        return out + (" " + body if body else " ")

    def _func(self, node) -> str:
        name_node = self.child(node, "fName")
        label = self.children(name_node).strip() if name_node is not None else ""
        plain = re.sub(r"^\\mathrm\{([A-Za-z ]+)\}", r"\1", label)
        head = re.match(r"[A-Za-z]+(?: (?:sup|inf|max|min))?", plain)
        if head and not label.startswith(("\\underset", "\\overset")):
            word, rest = head.group(0), plain[head.end():]
            if word in _LIMITS:
                label = "\\" + _LIMITS[word] + rest
            elif word in _NAMED:
                label = "\\" + word + rest
            else:
                label = "\\operatorname{" + word + "}" + rest
        body = self.part(node, "e")
        return label + " " + body if body else label + " "

    def _limit(self, node, mark: str, command: str) -> str:
        base, limit = self.part(node, "e"), self.part(node, "lim")
        word = re.sub(r"^\\(?:mathrm\{)?|\}$", "", base).strip()
        if word in _LIMITS or word in T.LIMIT_FUNCTIONS:
            return f"\\{_LIMITS.get(word, word)}{mark}{{{limit}}}"
        if base.startswith((r"\underbrace", r"\overbrace")):
            return f"{base}{mark}{{{limit}}}"
        return f"\\{command}{{{limit}}}{{{base}}}"

    def _limLow(self, node) -> str:
        return self._limit(node, "_", "underset")

    def _limUpp(self, node) -> str:
        return self._limit(node, "^", "overset")

    def _d(self, node) -> str:
        begin, end = self.prop(node, "dPr", "begChr"), self.prop(node, "dPr", "endChr")
        begin = "(" if begin is None else begin  # absent means parentheses; empty means none
        end = ")" if end is None else end
        parts = [c for c in node if _local(c.tag) == "e"]
        if len(parts) == 1:
            inside = [c for c in parts[0] if not _local(c.tag).endswith("Pr")]
            only = _local(inside[0].tag) if len(inside) == 1 else ""
            if only == "m" and (begin, end) in _MATRICES:
                return self._matrix(inside[0], _MATRICES[(begin, end)])
            if only in ("m", "eqArr") and begin == "{" and not end:
                return self._matrix(inside[0], "cases")
            if only == "f" and (begin, end) == ("(", ")") and self.prop(inside[0], "fPr", "type") == "noBar":
                return f"\\binom{{{self.part(inside[0], 'num')}}}{{{self.part(inside[0], 'den')}}}"
        separator = self.prop(node, "dPr", "sepChr") or "|"
        inner = f" {_symbol(separator).strip()} ".join(self.children(c).strip() for c in parts)
        left = _DELIMITERS.get(begin, ".") if begin else "."
        right = _DELIMITERS.get(end, ".") if end else "."
        return f"\\left{left} {inner} \\right{right}"

    def _rows(self, node) -> list[str]:
        if _local(node.tag) == "eqArr":
            return [self.children(e).strip() for e in node if _local(e.tag) == "e"]
        return [" & ".join(self.children(e).strip() for e in row if _local(e.tag) == "e")
                for row in node if _local(row.tag) == "mr"]

    def _matrix(self, node, environment: str) -> str:
        rows = " \\\\ ".join(self._rows(node))
        return f"\\begin{{{environment}}} {rows} \\end{{{environment}}}"

    def _m(self, node) -> str:
        justify = [self.prop(mc, "mcPr", "mcJc") for mc in node.iter() if _local(mc.tag) == "mc"]
        if len(justify) > 1 and justify == ["right", "left"] * (len(justify) // 2):
            return self._matrix(node, "aligned")
        return self._matrix(node, "matrix")

    def _eqArr(self, node) -> str:
        return self._matrix(node, "aligned")

    def _bar(self, node) -> str:
        command = "underline" if self.prop(node, "barPr", "pos") == "bot" else "overline"
        return f"\\{command}{{{self.part(node, 'e')}}}"

    def _acc(self, node) -> str:
        char = self.prop(node, "accPr", "chr")
        command = _ACCENTS.get(char if char else "\u0302", "hat")
        return f"\\{command}{{{self.part(node, 'e')}}}"

    def _box(self, node) -> str:
        inner = re.sub(r"^\\boxed\{(.*)\}$", r"\1", self.part(node, "e") or self.children(node))
        return f"\\boxed{{{inner}}}"

    _borderBox = _box

    def _groupChr(self, node) -> str:
        position = self.prop(node, "groupChrPr", "pos")
        char = self.prop(node, "groupChrPr", "chr")
        above = position == "top" or char == "⏞"
        if char in ("→", "←"):
            return f"\\{'overrightarrow' if char == '→' else 'overleftarrow'}{{{self.part(node, 'e')}}}"
        return f"\\{'overbrace' if above else 'underbrace'}{{{self.part(node, 'e')}}}"


def omml_to_latex(node: ET.Element | None, *, _budget: _Budget | None = None) -> str:
    """OMML element → LaTeX (pure, deterministic)."""
    if node is None:
        return ""
    return _Reader(_budget or _Budget()).read(node).strip()
