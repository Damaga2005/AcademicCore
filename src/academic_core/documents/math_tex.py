"""LaTeX math → a small expression tree, shared by the MathML and OMML writers.

Strict on purpose: anything it does not understand raises :class:`MathError`, so
a writer shows the original source instead of a guessed formula.

Nodes are tuples whose first item is the kind:

``("row", [nodes])`` · ``("id", text)`` · ``("up", text)`` (upright name) ·
``("num", text)`` · ``("op", text)`` · ``("text", text)`` · ``("space", em)`` ·
``("frac", num, den, bar)`` · ``("root", body, index | None)`` ·
``("script", base, sub | None, sup | None)`` ·
``("big", symbol, sub | None, sup | None, limits_above)`` ·
``("func", name, sub | None, sup | None, limits_above)`` ·
``("delim", left, right, body)`` · ``("matrix", rows, left, right, align)`` ·
``("accent", name, body)`` · ``("stack", base, mark, above)`` · ``("boxed", body)``
"""

from __future__ import annotations

import re
import unicodedata

MAX_SOURCE = 8_000
MAX_DEPTH = 40


class MathError(ValueError):
    """The source uses something this parser does not cover."""


def _table(spec: str) -> dict[str, str]:
    items = spec.split()
    return dict(zip(items[::2], items[1::2]))


LETTERS = _table(
    "alpha α beta β gamma γ delta δ epsilon ϵ varepsilon ε zeta ζ eta η theta θ vartheta ϑ iota ι kappa κ "
    "lambda λ mu μ nu ν xi ξ omicron ο pi π varpi ϖ rho ρ varrho ϱ sigma σ varsigma ς tau τ upsilon υ "
    "phi ϕ varphi φ chi χ psi ψ omega ω Gamma Γ Delta Δ Theta Θ Lambda Λ Xi Ξ Pi Π Sigma Σ Upsilon Υ "
    "Phi Φ Psi Ψ Omega Ω ell ℓ hbar ℏ imath ı jmath ȷ aleph ℵ Re ℜ Im ℑ wp ℘ partial ∂ nabla ∇ "
    "infty ∞ emptyset ∅ varnothing ∅ angle ∠ triangle △ degree °")
OPERATORS = _table(
    "pm ± mp ∓ times × div ÷ cdot ⋅ ast ∗ star ⋆ circ ∘ bullet ∙ oplus ⊕ ominus ⊖ otimes ⊗ odot ⊙ "
    "leq ≤ le ≤ geq ≥ ge ≥ neq ≠ ne ≠ approx ≈ equiv ≡ sim ∼ simeq ≃ cong ≅ propto ∝ doteq ≐ ll ≪ gg ≫ "
    "subset ⊂ subseteq ⊆ supset ⊃ supseteq ⊇ in ∈ notin ∉ ni ∋ cup ∪ cap ∩ setminus ∖ smallsetminus ∖ "
    "wedge ∧ land ∧ vee ∨ lor ∨ neg ¬ lnot ¬ forall ∀ exists ∃ nexists ∄ top ⊤ bot ⊥ perp ⊥ parallel ∥ "
    "mid ∣ to → rightarrow → leftarrow ← gets ← leftrightarrow ↔ Rightarrow ⇒ Leftarrow ⇐ "
    "Leftrightarrow ⇔ implies ⟹ impliedby ⟸ iff ⟺ mapsto ↦ longrightarrow ⟶ longleftarrow ⟵ "
    "Longrightarrow ⟹ uparrow ↑ downarrow ↓ nearrow ↗ searrow ↘ cdots ⋯ ldots … dots … vdots ⋮ ddots ⋱ "
    "colon : therefore ∴ because ∵ prime ′ vert | lvert | rvert | Vert ‖ lVert ‖ rVert ‖ langle ⟨ "
    "rangle ⟩ lbrace { rbrace } lfloor ⌊ rfloor ⌋ lceil ⌈ rceil ⌉ backslash \\ lbrack [ rbrack ] "
    "nmid ∤ triangleq ≜ coloneqq ≔ lesssim ≲ gtrsim ≳ leqslant ⩽ geqslant ⩾")
BIG = _table("sum ∑ prod ∏ coprod ∐ int ∫ iint ∬ iiint ∭ oint ∮ oiint ∯ bigcup ⋃ bigcap ⋂ bigoplus ⨁ "
             "bigotimes ⨂ bigvee ⋁ bigwedge ⋀")
_INTEGRALS = "∫∬∭∮∯"
FUNCTIONS = ("sin cos tan cot sec csc sinh cosh tanh coth arcsin arccos arctan arg deg det dim exp gcd hom ker "
             "lg ln log Pr").split()
LIMIT_FUNCTIONS = {"lim": "lim", "max": "max", "min": "min", "sup": "sup", "inf": "inf", "limsup": "lim sup",
                   "liminf": "lim inf", "argmax": "arg max", "argmin": "arg min"}
#: operator names common in Spanish and Catalan notes
LOCAL_FUNCTIONS = ("sen senh tg ctg cotg arcsen arctg rot grad div sgn rang rg tr mcm mcd".split())
ACCENTS = {"hat": "hat", "widehat": "hat", "tilde": "tilde", "widetilde": "tilde", "bar": "bar",
           "overline": "overline", "underline": "underline", "vec": "vec", "overrightarrow": "vec",
           "dot": "dot", "ddot": "ddot", "dddot": "dddot", "check": "check", "breve": "breve",
           "acute": "acute", "grave": "grave", "mathring": "ring", "overbrace": "overbrace",
           "underbrace": "underbrace", "overleftarrow": "lvec"}
_SPACES = {",": 0.17, ":": 0.22, ">": 0.22, ";": 0.28, " ": 0.25, "~": 0.25, "quad": 1.0, "qquad": 2.0,
           "enspace": 0.5, "thinspace": 0.17, "medspace": 0.22, "thickspace": 0.28, "!": -0.17}
_IGNORED = {"displaystyle", "textstyle", "scriptstyle", "nonumber", "notag", "big", "Big", "bigg", "Bigg",
            "bigl", "bigr", "Bigl", "Bigr", "biggl", "biggr", "Biggl", "Biggr", "bigm", "Bigm", "middle",
            "mathstrut", "strut", "hfill", "allowbreak"}
_ENVIRONMENTS = {"matrix": ("", "", "c"), "smallmatrix": ("", "", "c"), "pmatrix": ("(", ")", "c"),
                 "bmatrix": ("[", "]", "c"), "Bmatrix": ("{", "}", "c"), "vmatrix": ("|", "|", "c"),
                 "Vmatrix": ("‖", "‖", "c"), "cases": ("{", "", "l"), "dcases": ("{", "", "l"),
                 "aligned": ("", "", "rl"), "align": ("", "", "rl"), "align*": ("", "", "rl"),
                 "split": ("", "", "rl"), "eqnarray": ("", "", "rl"), "eqnarray*": ("", "", "rl"),
                 "gathered": ("", "", "c"), "gather": ("", "", "c"), "gather*": ("", "", "c"),
                 "array": ("", "", "c"), "equation": ("", "", "c"), "equation*": ("", "", "c"),
                 "multline": ("", "", "c"), "multline*": ("", "", "c")}
_DOUBLE = {"C": "ℂ", "H": "ℍ", "N": "ℕ", "P": "ℙ", "Q": "ℚ", "R": "ℝ", "Z": "ℤ"}
_SCRIPT = {"B": "ℬ", "E": "ℰ", "F": "ℱ", "H": "ℋ", "I": "ℐ", "L": "ℒ", "M": "ℳ", "R": "ℛ", "e": "ℯ", "g": "ℊ", "o": "ℴ"}
_FRAKTUR = {"C": "ℭ", "H": "ℌ", "I": "ℑ", "R": "ℜ", "Z": "ℨ"}
_ALPHABETS = {"mathbf": "MATHEMATICAL BOLD", "boldsymbol": "MATHEMATICAL BOLD ITALIC",
              "bm": "MATHEMATICAL BOLD ITALIC", "mathbb": "MATHEMATICAL DOUBLE-STRUCK",
              "mathcal": "MATHEMATICAL SCRIPT", "mathscr": "MATHEMATICAL SCRIPT",
              "mathfrak": "MATHEMATICAL FRAKTUR", "mathsf": "MATHEMATICAL SANS-SERIF",
              "mathtt": "MATHEMATICAL MONOSPACE", "mathit": "MATHEMATICAL ITALIC"}
_GREEK_NAMES = {c: unicodedata.name(c).split("LETTER ")[1] for c in "αβγδεζηθικλμνξοπρστυφχψωΓΔΘΛΞΠΣΥΦΨΩ"}


def styled(char: str, style: str) -> str:
    """``char`` in a mathematical alphabet (bold, double-struck…), or unchanged."""
    special = {"mathbb": _DOUBLE, "mathcal": _SCRIPT, "mathscr": _SCRIPT, "mathfrak": _FRAKTUR}.get(style, {})
    if char in special:
        return special[char]
    prefix = _ALPHABETS[style]
    if char.isascii() and char.isalpha():
        name = f"{prefix} {'CAPITAL' if char.isupper() else 'SMALL'} {char.upper()}"
    elif char.isascii() and char.isdigit():
        name = f"{prefix.replace(' ITALIC', '')} DIGIT {unicodedata.name(char).split()[-1]}"
    elif char in _GREEK_NAMES:
        name = f"{prefix} {'CAPITAL' if char.isupper() else 'SMALL'} {_GREEK_NAMES[char]}"
    else:
        return char
    try:
        return unicodedata.lookup(name)
    except KeyError:
        return char


_TOKEN = re.compile(r"\\(?:[A-Za-z]+\*?|.)|%[^\n]*|\d+(?:(?:\{,\}|[.,])\d+)*|\s+|.", re.DOTALL)


def _pair_bars(nodes: list) -> list:
    """``|x|`` and ``‖v‖`` written with plain bars become delimiters that grow."""
    for bar in ("|", "‖"):
        plain = ("op", bar)
        marks = [i for i, n in enumerate(nodes)
                 if n == plain or (n[0] == "script" and n[1] == plain)]
        if not marks or len(marks) % 2:
            continue  # an odd bar is a "such that", left as it is
        for opening, closing in reversed(list(zip(marks[::2], marks[1::2]))):
            if nodes[opening] != plain or closing == opening + 1:
                continue
            node = ("delim", bar, bar, ("row", nodes[opening + 1:closing]))
            end = nodes[closing]
            if end[0] == "script":
                node = ("script", node, end[2], end[3])
            nodes = nodes[:opening] + [node] + nodes[closing + 1:]
    return nodes


class _Parser:
    def __init__(self, source: str):
        self.tokens = [t for t in _TOKEN.findall(source) if not t.startswith("%")]
        self.pos = 0
        self.depth = 0

    # -- token stream ---------------------------------------------------------
    def peek(self) -> str | None:
        while self.pos < len(self.tokens) and self.tokens[self.pos].isspace():
            self.pos += 1
        return self.tokens[self.pos] if self.pos < len(self.tokens) else None

    def take(self) -> str:
        token = self.peek()
        if token is None:
            raise MathError("unexpected end of formula")
        self.pos += 1
        return token

    def raw_group(self) -> str:
        """The literal contents of the next ``{...}`` (for text and names)."""
        if self.take() != "{":
            raise MathError("expected {")
        parts, level = [], 1
        while self.pos < len(self.tokens):
            token = self.tokens[self.pos]
            self.pos += 1
            level += {"{": 1, "}": -1}.get(token, 0)
            if not level:
                return "".join(parts)
            parts.append(token)
        raise MathError("unclosed group")

    # -- grammar --------------------------------------------------------------
    def row(self, stop: tuple = ()) -> list:
        """Nodes up to (not including) one of the ``stop`` tokens or the end."""
        self.depth += 1
        if self.depth > MAX_DEPTH:
            raise MathError("formula nested too deeply")
        out: list = []
        while (token := self.peek()) is not None and token not in stop:
            if token in ("}", "&", "\\\\", "\\end", "\\right"):
                raise MathError(f"unexpected {token}")
            if token == "\\over":
                self.take()
                out = [("frac", ("row", out), ("row", self.row(stop)), True)]
                continue
            node = self.scripted()
            if node is not None:
                out.append(node)
        self.depth -= 1
        return _pair_bars(out)

    def argument(self):
        """One group or one token, as LaTeX reads a macro argument."""
        token = self.peek()
        if token is None:
            raise MathError("missing argument")
        if token == "{":
            self.take()
            body = self.row(("}",))
            if self.take() != "}":
                raise MathError("unclosed group")
            return ("row", body)
        if token[0].isdigit() and len(token) > 1:  # \frac12 takes one digit at a time
            self.tokens[self.pos:self.pos + 1] = [token[0], token[1:]]
        node = self.atom()
        if node is None:
            raise MathError("empty argument")
        return node

    def scripted(self):
        base = self.atom() if self.peek() not in ("^", "_") else ("row", [])
        if base is None:
            return None
        sub = sup = None
        primes = ""
        limits = base[0] in ("big", "func") and base[4]
        while (token := self.peek()) in ("^", "_", "'", "\\limits", "\\nolimits"):
            self.take()
            if token == "'":
                primes += "′"
            elif token == "\\limits":
                limits = True
            elif token == "\\nolimits":
                limits = False
            elif token == "^":
                if sup is not None:
                    raise MathError("double superscript")
                sup = self.argument()
            else:
                if sub is not None:
                    raise MathError("double subscript")
                sub = self.argument()
        if primes:
            marks = ("op", primes)
            sup = marks if sup is None else ("row", [marks, sup])
        if base[0] in ("big", "func"):
            return (base[0], base[1], sub, sup, limits)
        if base[0] == "accent" and base[1] in ("overbrace", "underbrace"):
            mark = sup if base[1] == "overbrace" else sub
            if mark is not None:
                return ("stack", base, mark, base[1] == "overbrace")
        if sub is None and sup is None:
            return base
        return ("script", base, sub, sup)

    def delimiter(self) -> str:
        token = self.take()
        if token == ".":
            return ""
        if token in "()[]|/":
            return token
        if token in ("<", ">"):
            return "⟨" if token == "<" else "⟩"
        name = token[1:]
        if name in ("{", "}"):
            return name
        if name == "|":
            return "‖"
        if name in OPERATORS or name in ("uparrow", "downarrow"):
            return OPERATORS[name]
        raise MathError(f"unknown delimiter {token}")

    def environment(self):
        name = self.raw_group().strip()
        if name not in _ENVIRONMENTS:
            raise MathError(f"unknown environment {name}")
        left, right, align = _ENVIRONMENTS[name]
        if name == "array" and self.peek() == "{":
            columns = self.raw_group()
            align = "".join(c for c in columns if c in "lcr") or "c"
        rows, cells = [], []
        while True:
            cells.append(("row", self.row(("&", "\\\\", "\\end", "\\hline"))))
            token = self.take()
            if token == "&":
                continue
            if token == "\\hline":
                cells.pop()
                continue
            if token == "\\\\":
                if self.peek() == "[":  # row spacing such as \\[2pt]
                    while self.take() != "]":
                        pass
                rows.append(cells)
                cells = []
                continue
            if self.raw_group().strip() != name:
                raise MathError(f"unbalanced environment {name}")
            break
        if len(cells) > 1 or cells[0][1]:
            rows.append(cells)
        if name.rstrip("*") in ("equation", "multline", "gather") and len(rows) == 1 and len(rows[0]) == 1:
            return rows[0][0]
        return ("matrix", rows, left, right, align)

    def atom(self):
        token = self.take()
        if token == "{":
            body = self.row(("}",))
            if self.take() != "}":
                raise MathError("unclosed group")
            return ("row", body)
        if token[0].isdigit():
            return ("num", token.replace("{,}", ","))
        if token == "~":
            return ("space", _SPACES["~"])
        if not token.startswith("\\"):
            if token in "#$":
                raise MathError(f"unexpected {token}")
            if token.isalpha():
                return ("id", token)
            return ("op", "−" if token == "-" else token)
        return self.command(token[1:])

    def command(self, name: str):
        if name in LETTERS:
            char = LETTERS[name]
            return ("id", char)
        if name in BIG:
            return ("big", BIG[name], None, None, BIG[name] not in _INTEGRALS)
        if name in OPERATORS:
            return ("op", OPERATORS[name])
        if name in FUNCTIONS or name in LOCAL_FUNCTIONS:
            return ("func", name, None, None, False)
        if name in LIMIT_FUNCTIONS:
            return ("func", LIMIT_FUNCTIONS[name], None, None, True)
        if name in ("frac", "dfrac", "tfrac", "cfrac"):
            num = self.argument()
            return ("frac", num, self.argument(), True)
        if name == "genfrac":
            left, right, rule, _style = [self.raw_group() for _ in range(4)]
            num = self.argument()
            node = ("frac", num, self.argument(), rule != "0pt")
            return ("delim", left, right, node) if left or right else node
        if name in ("binom", "dbinom", "tbinom"):
            num = self.argument()
            return ("delim", "(", ")", ("frac", num, self.argument(), False))
        if name == "sqrt":
            index = None
            if self.peek() == "[":
                self.take()
                index = ("row", self.row(("]",)))
                self.take()
            return ("root", self.argument(), index)
        if name in ACCENTS:
            return ("accent", ACCENTS[name], self.argument())
        if name in _ALPHABETS:
            return _restyle(self.argument(), name)
        if name in ("mathrm", "operatorname", "operatorname*"):
            text = self.raw_group().replace("\\,", " ").replace("\\ ", " ").replace("~", " ")
            if "\\" in text or "{" in text or "^" in text or "_" in text:
                raise MathError("unsupported content in an upright name")
            text = text.strip()
            if name.startswith("operatorname"):
                return ("func", text, None, None, name.endswith("*"))
            return ("up", text)
        if name in ("text", "textrm", "mbox", "textbf", "textit", "textsf", "texttt"):
            text = re.sub(r"\\([%&#_$ ,])", r"\1", self.raw_group()).replace("~", " ")
            if "\\" in text or "$" in text:
                raise MathError("commands inside \\text are not supported")
            return ("text", text)
        if name in _SPACES:
            return ("space", _SPACES[name])
        if name == "substack":
            if self.take() != "{":
                raise MathError("expected {")
            rows = [[("row", self.row(("\\\\", "}")))]]
            while self.take() == "\\\\":
                rows.append([("row", self.row(("\\\\", "}")))])
            return ("matrix", rows, "", "", "c")
        if name in ("{", "}", "%", "&", "#", "_", "$"):
            return ("op", name)
        if name == "|":
            return ("op", "‖")
        if name == "left":
            left = self.delimiter()
            body = self.row(("\\right",))
            self.take()
            return ("delim", left, self.delimiter(), ("row", body))
        if name == "begin":
            return self.environment()
        if name in ("overset", "stackrel", "underset"):
            mark = self.argument()
            return ("stack", self.argument(), mark, name != "underset")
        if name in ("xrightarrow", "xleftarrow"):
            return ("stack", ("op", "⟶" if name == "xrightarrow" else "⟵"), self.argument(), True)
        if name in ("boxed", "fbox"):
            return ("boxed", self.argument())
        if name == "not":
            negated = {"=": "≠", "∈": "∉", "⊂": "⊄", "≡": "≢", "∃": "∄", "→": "↛", "⇒": "⇏"}
            node = self.atom()
            if node and node[0] == "op" and node[1] in negated:
                return ("op", negated[node[1]])
            raise MathError("unsupported \\not")
        if name == "pmod":
            return ("delim", "(", ")", ("row", [("up", "mod"), ("space", 0.25), self.argument()]))
        if name == "bmod":
            return ("up", "mod")
        if name == "tag":
            return ("row", [("space", 2.0), ("text", f"({self.raw_group()})")])
        if name == "label":
            self.raw_group()
            return None
        if name in _IGNORED:
            return None
        raise MathError(f"unknown command \\{name}")


def _restyle(node, style: str):
    if node[0] in ("id", "num", "up"):
        return ("up" if node[0] == "up" else node[0], "".join(styled(c, style) for c in node[1]))
    if node[0] == "row":
        return ("row", [_restyle(n, style) for n in node[1]])
    if node[0] == "accent":
        return ("accent", node[1], _restyle(node[2], style))
    if node[0] == "script":
        return ("script", _restyle(node[1], style), node[2], node[3])
    return node


def parse(source: str) -> tuple:
    """The expression tree of a LaTeX math fragment (without ``$``)."""
    if not source or not source.strip():
        raise MathError("empty formula")
    if len(source) > MAX_SOURCE:
        raise MathError("formula too long")
    parser = _Parser(source.strip())
    rows: list[list] = [[]]
    while True:
        rows[-1].extend(parser.row(("\\\\", "&")))
        if parser.peek() is None:
            break
        if parser.take() == "&":
            raise MathError("alignment mark outside an environment")
        rows.append([])
    if len(rows) > 1:  # bare line breaks in display math
        return ("matrix", [[("row", r)] for r in rows if r], "", "", "c")
    return ("row", rows[0])
