"""LaTeX math → MathML (what browsers typeset natively, no JavaScript)."""

from __future__ import annotations

from html import escape

from academic_core.documents.math_tex import MathError, parse

_ACCENT_MARKS = {"hat": "^", "tilde": "~", "bar": "¯", "overline": "¯", "vec": "→", "lvec": "←", "dot": "˙",
                 "ddot": "¨", "dddot": "⃛", "check": "ˇ", "breve": "˘", "acute": "´", "grave": "`",
                 "ring": "˚", "overbrace": "⏞"}
_UNDER_MARKS = {"underline": "_", "underbrace": "⏟"}
_STRETCHY = {"overline", "vec", "lvec", "overbrace"}


def _mo(text: str, extra: str = "") -> str:
    return f"<mo{extra}>{escape(text)}</mo>"


def _wrap(node) -> str:
    """Exactly one element, as scripts and fractions require."""
    out = _emit(node)
    return f"<mrow>{out}</mrow>" if node[0] in ("row", "delim", "func", "big") else out


def _scripted(base: str, sub, sup, above: bool) -> str:
    if sub is None and sup is None:
        return base
    if sub is not None and sup is not None:
        tag, parts = ("munderover" if above else "msubsup"), _wrap(sub) + _wrap(sup)
    elif sub is not None:
        tag, parts = ("munder" if above else "msub"), _wrap(sub)
    else:
        tag, parts = ("mover" if above else "msup"), _wrap(sup)
    return f"<{tag}>{base}{parts}</{tag}>"


def _emit(node) -> str:
    kind = node[0]
    if kind == "row":
        return "".join(_emit(n) for n in node[1])
    if kind == "id":
        return f"<mi>{escape(node[1])}</mi>"
    if kind == "up":
        return f'<mi mathvariant="normal">{escape(node[1])}</mi>'
    if kind == "num":
        return f"<mn>{escape(node[1])}</mn>"
    if kind == "op":
        return _mo(node[1], ' stretchy="false"' if node[1] in "()[]{}|‖⟨⟩" else "")
    if kind == "text":
        return f"<mtext>{escape(node[1]).replace(' ', chr(160))}</mtext>"
    if kind == "space":
        return f'<mspace width="{node[1]}em"/>'
    if kind == "frac":
        bar = "" if node[3] else ' linethickness="0"'
        return f"<mfrac{bar}>{_wrap(node[1])}{_wrap(node[2])}</mfrac>"
    if kind == "root":
        if node[2] is None:
            return f"<msqrt>{_emit(node[1])}</msqrt>"
        return f"<mroot>{_wrap(node[1])}{_wrap(node[2])}</mroot>"
    if kind == "script":
        base = node[1]
        return _scripted(_wrap(base), node[2], node[3], False)
    if kind == "big":
        return _scripted(_mo(node[1], ' largeop="true" movablelimits="false"'), node[2], node[3], node[4])
    if kind == "func":
        name = f'<mi mathvariant="normal">{escape(node[1])}</mi>'
        return _scripted(name, node[2], node[3], node[4]) + _mo("\u2061")
    if kind == "delim":
        left = _mo(node[1], ' fence="true" stretchy="true"') if node[1] else ""
        right = _mo(node[2], ' fence="true" stretchy="true"') if node[2] else ""
        return f"<mrow>{left}{_wrap(node[3])}{right}</mrow>"
    if kind == "matrix":
        _, rows, left, right, align = node
        columns = max((len(r) for r in rows), default=1)
        if align == "rl":
            sides = ["right" if i % 2 == 0 else "left" for i in range(columns)]
        else:
            names = {"l": "left", "c": "center", "r": "right"}
            sides = [names[align[min(i, len(align) - 1)]] for i in range(columns)]
        body = "".join(
            "<mtr>" + "".join(f'<mtd style="text-align:{sides[i]}">{_emit(cell)}</mtd>'
                              for i, cell in enumerate(row)) + "</mtr>"
            for row in rows)
        table = f'<mtable columnalign="{" ".join(sides)}">{body}</mtable>'
        if not left and not right:
            return table
        fence = ' fence="true" stretchy="true"'
        return ("<mrow>" + (_mo(left, fence) if left else "") + table
                + (_mo(right, fence) if right else "") + "</mrow>")
    if kind == "accent":
        name, body = node[1], _wrap(node[2])
        if name in _UNDER_MARKS:
            return f'<munder accentunder="true">{body}{_mo(_UNDER_MARKS[name], _stretch(True))}</munder>'
        return f'<mover accent="true">{body}{_mo(_ACCENT_MARKS[name], _stretch(name in _STRETCHY))}</mover>'
    if kind == "stack":
        tag = "mover" if node[3] else "munder"
        return f"<{tag}>{_wrap(node[1])}{_wrap(node[2])}</{tag}>"
    if kind == "boxed":
        return f'<mrow style="border:1px solid;padding:0.25em">{_emit(node[1])}</mrow>'
    raise MathError(f"cannot write node {kind}")


def _stretch(value: bool) -> str:
    return f' stretchy="{str(value).lower()}"'


def to_mathml(source: str, display: bool = False) -> str:
    """A ``<math>`` element; keeps the LaTeX as an annotation. Raises ``MathError``."""
    body = _emit(parse(source))
    mode = "block" if display else "inline"
    return (f'<math xmlns="http://www.w3.org/1998/Math/MathML" display="{mode}"><semantics><mrow>{body}</mrow>'
            f'<annotation encoding="application/x-tex">{escape(source)}</annotation></semantics></math>')
