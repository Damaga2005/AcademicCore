"""LaTeX math → OMML, the native equation format of Word."""

from __future__ import annotations

from xml.sax.saxutils import escape, quoteattr

from academic_core.documents.math_tex import MathError, parse

NAMESPACE = "http://schemas.openxmlformats.org/officeDocument/2006/math"

_ACCENT_CHARS = {"hat": "\u0302", "tilde": "\u0303", "vec": "\u20d7", "lvec": "\u20d6", "dot": "\u0307",
                 "ddot": "\u0308", "dddot": "\u20db", "check": "\u030c", "breve": "\u0306", "acute": "\u0301",
                 "grave": "\u0300", "ring": "\u030a", "bar": "\u0305"}
#: an n-ary operator or a function takes the terms after it up to one of these
_BREAKS = set("=<>≤≥≠≈≡∼≃≅∝→←↔⇒⇐⇔⟹⟸⟺↦⟶+−±∓,;:")


def _attr(name: str, value: str) -> str:
    return f"<m:{name} m:val={quoteattr(value)}/>"


def _run(text: str, *, upright: bool = False, literal: bool = False) -> str:
    literal = literal or text in ("|", "∣")  # otherwise some readers take them for "or"
    props = "<m:rPr><m:nor/></m:rPr>" if literal else (f"<m:rPr>{_attr('sty', 'p')}</m:rPr>" if upright else "")
    return f'<m:r>{props}<m:t xml:space="preserve">{escape(text)}</m:t></m:r>'


def _el(tag: str, *parts: str) -> str:
    return f"<m:{tag}>{''.join(parts)}</m:{tag}>"


def _arg(tag: str, node) -> str:
    return _el(tag, _emit(node) if node is not None else "")


def _operand(nodes: list, start: int) -> tuple[list, int]:
    """Terms after an operator that belong to it (``∑ aᵢ bᵢ = …`` takes ``aᵢ bᵢ``)."""
    end = start
    while end < len(nodes) and not (nodes[end][0] == "op" and nodes[end][1] in _BREAKS and end > start):
        if nodes[end][0] == "space" and nodes[end][1] >= 1:
            break
        end += 1
    return nodes[start:end], end


def _row(nodes: list) -> str:
    out, i = [], 0
    while i < len(nodes):
        node = nodes[i]
        i += 1
        if node[0] == "script" and node[1] == ("row", []) and i < len(nodes):  # {}^{14}_{6}C
            out.append(_el("sPre", _arg("sub", node[2]), _arg("sup", node[3]), _arg("e", nodes[i])))
            i += 1
        elif node[0] == "big":
            body, i = _operand(nodes, i)
            out.append(_nary(node, body))
        elif node[0] == "func":
            body: list = []
            if i < len(nodes) and nodes[i] == ("op", "("):
                body, i = _parenthesised(nodes, i)
            elif i < len(nodes) and nodes[i][0] != "op":
                body, i = [nodes[i]], i + 1
            out.append(_function(node, body))
        else:
            out.append(_emit(node))
    return "".join(out)


def _parenthesised(nodes: list, start: int) -> tuple[list, int]:
    level = 0
    for end in range(start, len(nodes)):
        node = nodes[end]
        closing = node[1] if node[0] == "script" else node
        level += 1 if node == ("op", "(") else -1 if closing == ("op", ")") else 0
        if level == 0:
            return nodes[start:end + 1], end + 1
    return [], start


def _nary(node, body: list) -> str:
    _, symbol, sub, sup, above = node
    props = [_attr("chr", symbol), _attr("limLoc", "undOvr" if above else "subSup")]
    if sub is None:
        props.append(_attr("subHide", "1"))
    if sup is None:
        props.append(_attr("supHide", "1"))
    return _el("nary", _el("naryPr", *props), _arg("sub", sub), _arg("sup", sup), _el("e", _row(body)))


def _function(node, body: list) -> str:
    _, name, sub, sup, above = node
    label = _run(name, upright=True)
    if above:
        if sub is not None:
            label = _el("limLow", _el("e", label), _arg("lim", sub))
        if sup is not None:
            label = _el("limUpp", _el("e", label), _arg("lim", sup))
    else:
        label = _script(label, sub, sup)
    return _el("func", _el("fName", label), _el("e", _row(body)))


def _script(base: str, sub, sup) -> str:
    if sub is not None and sup is not None:
        return _el("sSubSup", _el("e", base), _arg("sub", sub), _arg("sup", sup))
    if sub is not None:
        return _el("sSub", _el("e", base), _arg("sub", sub))
    if sup is not None:
        return _el("sSup", _el("e", base), _arg("sup", sup))
    return base


def _delimited(left: str, right: str, inner: str) -> str:
    return _el("d", _el("dPr", _attr("begChr", left), _attr("endChr", right)), _el("e", inner))


def _cell(node) -> str:
    """A matrix cell; one opening with "=" gets an invisible left operand."""
    content = _emit(node)
    first = node[1][0] if node[0] == "row" and node[1] else None
    if first and first[0] == "op" and first[1] in _BREAKS and first[1] not in "+−±∓":
        return _run("\u200b") + content
    return content


def _matrix(node) -> str:
    _, rows, left, right, align = node
    columns = max((len(r) for r in rows), default=1)
    if align == "rl" and columns > 1:  # aligned equations: right/left column pairs
        align = "rl" * columns
    if left == "{" and not right and columns == 1:
        lines = [_el("e", _emit(row[0])) for row in rows]
        table = _el("eqArr", *lines)
    else:
        names = {"l": "left", "c": "center", "r": "right"}
        props = "".join(
            _el("mc", _el("mcPr", _attr("count", "1"), _attr("mcJc", names[align[min(i, len(align) - 1)]])))
            for i in range(columns))
        body = "".join(
            _el("mr", *[_el("e", _cell(row[i]) if i < len(row) else "") for i in range(columns)]) for row in rows)
        table = _el("m", _el("mPr", _el("mcs", props)), body)
    return _delimited(left, right, table) if left or right else table


def _emit(node) -> str:
    kind = node[0]
    if kind == "row":
        return _row(node[1])
    if kind == "id":
        return _run(node[1])
    if kind == "up":
        return _run(node[1], upright=True)
    if kind == "num":
        return _run(node[1], literal="," in node[1])  # keeps a decimal comma together
    if kind == "op":
        return _run(node[1])
    if kind == "text":
        return _run(node[1], literal=True)
    if kind == "space":
        wide = node[1]
        return _run("\u2003" * int(wide) if wide >= 1 else "\u2009" if wide > 0 else "")
    if kind == "frac":
        props = "" if node[3] else _el("fPr", _attr("type", "noBar"))
        return _el("f", props, _arg("num", node[1]), _arg("den", node[2]))
    if kind == "root":
        props = _el("radPr", _attr("degHide", "1")) if node[2] is None else ""
        return _el("rad", props, _arg("deg", node[2]), _arg("e", node[1]))
    if kind == "script":
        return _script(_emit(node[1]), node[2], node[3])
    if kind == "big":
        return _nary(node, [])
    if kind == "func":
        return _function(node, [])
    if kind == "delim":
        inner = node[3]
        return _delimited(node[1], node[2], _emit(inner))
    if kind == "matrix":
        return _matrix(node)
    if kind == "accent":
        name, body = node[1], _arg("e", node[2])
        if name in ("overline", "underline"):
            position = "top" if name == "overline" else "bot"
            return _el("bar", _el("barPr", _attr("pos", position)), body)
        if name in ("overbrace", "underbrace"):
            char, position, justify = ("⏞", "top", "bot") if name == "overbrace" else ("⏟", "bot", "top")
            return _el("groupChr", _el("groupChrPr", _attr("chr", char), _attr("pos", position),
                                       _attr("vertJc", justify)), body)
        return _el("acc", _el("accPr", _attr("chr", _ACCENT_CHARS[name])), body)
    if kind == "stack":
        tag = "limUpp" if node[3] else "limLow"
        base = node[1]
        content = _run("\u200b" + base[1] + "\u200b") if base[0] == "op" else _emit(base)
        return _el(tag, _el("e", content), _arg("lim", node[2]))
    if kind == "boxed":
        return _el("borderBox", _arg("e", node[1]))
    raise MathError(f"cannot write node {kind}")


def to_omml(source: str, display: bool = False) -> str:
    """``m:oMath`` (or ``m:oMathPara`` for display). Raises ``MathError``."""
    math = _el("oMath", _emit(parse(source)))
    return _el("oMathPara", math) if display else math
