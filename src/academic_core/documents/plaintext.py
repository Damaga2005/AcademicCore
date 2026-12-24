"""Document AST -> plain searchable text (one line per block, table rows whole)."""

from __future__ import annotations

from dataclasses import replace

from academic_core.documents import ast as A


def _inline(node) -> str:
    own = node.attrs.get("value") or node.attrs.get("code") or node.attrs.get("source") or node.attrs.get("alt") or ""
    return own + "".join(_inline(c) for c in node.children)


def _lines(node, out: list[str]) -> None:
    if node.kind == "table_row":
        out.append("  ".join(_inline(c).strip() for c in node.children))
        return
    if node.kind in ("paragraph", "heading", "code_block", "equation"):
        out.append(_inline(node))
        return
    if node.kind == "section" and A.section_title(node):
        out.append(A.section_title(node))
    for child in node.children:
        _lines(child, out)


def to_text(doc: A.Document) -> str:
    out: list[str] = []
    for node in doc.children:
        _lines(node, out)
    return "\n".join(line for line in out if line.strip())


def rows_as_lines(doc: A.Document) -> A.Document:
    """Same document with each table row collapsed into one paragraph."""

    def convert(node) -> list:
        if node.kind == "table":
            return [A.paragraph((A.text("  ".join(_inline(c).strip() for c in row.children)),))
                    for row in node.children]
        if node.kind == "section":
            return [replace(node, children=tuple(x for c in node.children for x in convert(c)))]
        return [node]

    return replace(doc, children=tuple(x for c in doc.children for x in convert(c)))
