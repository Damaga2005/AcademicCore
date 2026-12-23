"""Formula fidelity of the exporters and the Word reader, on the bank in data/formulas.tex.

The bank is a finite set of named cases; passing says nothing about formulas
outside it. ``pandoc`` (when installed) is the independent oracle.
"""

import io
import re
import shutil
import subprocess
import unicodedata
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

import pytest

from academic_core.documents import ast as A
from academic_core.documents import render_docx, render_html
from academic_core.documents.docx_adapter import parse_docx
from academic_core.documents.math_mathml import to_mathml
from academic_core.documents.math_omml import NAMESPACE, to_omml
from academic_core.documents.math_tex import MathError, parse
from academic_core.documents.omml import omml_to_latex

FORMULAS = [f for f in (Path(__file__).parent / "data" / "formulas.tex").read_text(encoding="utf-8").splitlines() if f]
M = "{%s}" % NAMESPACE
pandoc = pytest.mark.skipif(shutil.which("pandoc") is None, reason="pandoc not installed")
_SAME = (("−", "-"), ("\u0302", "^"), ("ˆ", "^"), ("\u0307", "˙"), ("‖", "∥"), ("∣", "|"), ("∼", "~"))


def symbols(latex: str) -> tuple:
    """What a formula shows: its characters in order, and how many of each construct."""
    mathml = to_mathml(latex)
    out: list[str] = []

    def walk(element):
        tag = element.tag.split("}")[-1]
        if tag == "annotation":
            return
        if tag in ("mi", "mn", "mo", "mtext"):
            out.append(element.text or "")
        for child in element:
            walk(child)

    walk(ET.fromstring(mathml))
    text = unicodedata.normalize("NFD", unicodedata.normalize("NFKC", unicodedata.normalize("NFD", "".join(out))))
    for a, b in _SAME:
        text = text.replace(a, b)
    shape = tuple(len(re.findall(rf"<{t}[ >]", mathml)) for t in ("mfrac", "msqrt", "mroot", "mtr"))
    return re.sub(r"[\s\u200b-\u2064]", "", text), shape


def _omml_element(latex: str):
    return ET.fromstring(f'<x xmlns:m="{NAMESPACE}">{to_omml(latex)}</x>').find(f".//{M}oMath")


@pytest.mark.parametrize("latex", FORMULAS)
def test_every_bank_formula_becomes_mathml_and_word_equation(latex):
    ET.fromstring(to_mathml(latex, True))
    assert _omml_element(latex) is not None


@pytest.mark.parametrize("latex", FORMULAS)
def test_word_equation_reads_back_as_the_same_formula(latex):
    assert symbols(omml_to_latex(_omml_element(latex))) == symbols(latex)


@pandoc
@pytest.mark.parametrize("latex", FORMULAS)
def test_reads_word_equations_written_by_pandoc(latex, tmp_path):
    path = tmp_path / "p.docx"
    subprocess.run(["pandoc", "-f", "markdown", "-t", "docx", "-o", str(path)], input=f"$${latex}$$",
                   text=True, encoding="utf-8", check=True)
    math = ET.fromstring(zipfile.ZipFile(path).read("word/document.xml")).find(f".//{M}oMath")
    if math is None:
        pytest.skip("pandoc could not write this one as an equation")
    assert symbols(omml_to_latex(math)) == symbols(latex)


@pandoc
@pytest.mark.parametrize("latex", FORMULAS)
def test_mathml_shows_what_pandoc_shows(latex):
    theirs = subprocess.run(["pandoc", "-f", "markdown", "-t", "html", "--mathml"], input=f"$${latex}$$",
                            capture_output=True, text=True, encoding="utf-8", check=True).stdout
    if "<math" not in theirs:
        pytest.skip("pandoc does not read this one")
    root = ET.fromstring(theirs[theirs.index("<math"):theirs.rindex("</math>") + 7])
    leaves = []

    def walk(element):
        tag = element.tag.split("}")[-1]
        if tag != "annotation":
            if tag in ("mi", "mn", "mo", "mtext"):
                leaves.append(element.text or "")
            for child in element:
                walk(child)

    walk(root)
    text = unicodedata.normalize("NFD", unicodedata.normalize("NFKC", unicodedata.normalize("NFD", "".join(leaves))))
    for a, b in _SAME:
        text = text.replace(a, b)
    assert re.sub(r"[\s\u200b-\u2064]", "", text) == symbols(latex)[0]


@pytest.mark.parametrize("latex", [r"\unknown{x}", r"\frac{1}", r"x^{1}^{2}", r"\begin{tikzpicture}\end{tikzpicture}", "{x", ""])
def test_what_is_not_understood_is_shown_as_source_never_guessed(latex):
    with pytest.raises(MathError):
        parse(latex)
    doc = A.Document(children=(A.paragraph((A.equation(latex, "latex", False),)),))
    page = render_html.render(doc)
    assert "<math" not in page and ("math-source" in page)
    assert "oMath" not in zipfile.ZipFile(io.BytesIO(render_docx.render(doc))).read("word/document.xml").decode()


def test_docx_round_trip_keeps_equations_in_place_once_and_in_tables():
    cell = A.table_cell((A.equation(r"\frac{1}{2}", "latex", False),))
    doc = A.Document(children=(
        A.paragraph((A.text("Sea "), A.equation("x^2", "latex", False), A.text(" y luego "),
                     A.equation(r"\vec{v}", "latex", False), A.text("."))),
        A.paragraph((A.equation(r"\oint_C \vec{F}\cdot d\vec{r} = 0", "latex", True),)),
        A.table(None, (A.table_row((cell,)),)),
    ))
    back, warnings = parse_docx(render_docx.render(doc))
    first, second = back.children[0], back.children[1]
    assert [n.kind for n in first.children] == ["text", "equation", "text", "equation", "text"]
    assert r"\vec{v}" in first.children[3].attrs["source"]
    assert [n.kind for n in second.children] == ["equation"] and second.children[0].attrs["display"]
    assert r"\oint" in second.children[0].attrs["source"]
    assert back.children[2].children[0].children[0].children[0].kind == "equation"


def _equations(doc) -> list:
    out = []

    def walk(node):
        if node.kind == "equation":
            out.append(node.attrs["source"])
        for child in node.children:
            walk(child)

    for child in doc.children:
        walk(child)
    return out


@pytest.mark.parametrize("latex", FORMULAS)
def test_markdown_and_own_html_give_the_formula_back(latex):
    from academic_core.documents import html_parser, markdown_parser

    for source in (f"Texto $${latex}$$ fin", f"Texto \\[{latex}\\] fin"):
        assert _equations(markdown_parser.parse_markdown(source)) == [latex]
    doc = A.Document(children=(A.paragraph((A.equation(latex, "latex", False),)),))
    (back,) = _equations(html_parser.parse_html(render_html.render(doc)))
    assert symbols(back) == symbols(latex)


@pytest.mark.parametrize("text,found", [("Cuesta $5 y luego $10.", []), ("Usa `$HOME` y `$PATH`.", []),
                                        (r"Precio: \$3 y $x$ listo", ["x"]), ("$$\n- x = 1\n= y\n$$", ["- x = 1\n= y"])])
def test_markdown_dollars_that_are_not_math(text, found):
    from academic_core.documents import markdown_parser

    assert _equations(markdown_parser.parse_markdown(text)) == found


def _png(width: int, height: int) -> bytes:
    import struct
    import zlib

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    rows = b"".join(b"\x00" + b"\x80" * width for _ in range(height))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 0, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))


def test_exports_carry_their_images_and_declare_their_encoding():
    from academic_core.documents import export

    png = _png(2000, 1000)
    doc = A.Document(A.Metadata(title="Límites"), children=(
        A.paragraph((A.text("Función ñ "), A.image("cas:ab12", "figura"), A.equation("x^2", "latex", False))),))
    page = export.standalone_html(doc, lambda ref: png)
    assert '<meta charset="utf-8">' in page and "data:image/png;base64," in page and "cas:" not in page
    assert "<script" not in page and "<math" in page
    package = zipfile.ZipFile(io.BytesIO(render_docx.render(doc, lambda ref: png)))
    assert package.read("word/media/image1.png") == png
    body = package.read("word/document.xml").decode("utf-8")
    ET.fromstring(body.encode("utf-8"))
    assert 'r:embed="rIdImg1"' in body and 'cx="6120' in body  # never wider than the page
    assert 'Target="media/image1.png"' in package.read("word/_rels/document.xml.rels").decode()
    printed = export.print_html(doc, lambda ref: png, "file:///k")
    assert 'data-tex="x^2"' in printed and "katex.min.js" in printed
