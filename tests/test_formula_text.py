# SPDX-License-Identifier: MIT
"""La fórmula escrita en una línea: cada signo en su sitio y sin ambigüedad en las divisiones."""

from __future__ import annotations

import pytest

from academic_core.application import physics_desk as P
from academic_core.application.formula_text import write
from academic_core.application.physics_catalog import TITLES


@pytest.mark.parametrize("source, text", [
    (r"v\;=\;\sqrt{\frac{T}{\mu}}\;\approx\;134{,}9\,\mathrm{m/s}", "v = √(T/μ) ≈ 134,9 m/s"),
    (r"\frac{a+b}{2\,c}", "(a + b)/(2 c)"),
    (r"\frac{k}{m}\,x", "(k/m) x"),                         # no k/(m x)
    (r"\frac{1}{2}\,m\,v^{2}", "½ m v²"),
    (r"\frac{k}{m}+x", "k/m + x"),
    (r"3\times10^{-9}", "3·10⁻⁹"),
    (r"x\;=\;-b", "x = −b"),
    (r"a-b", "a − b"),
    (r"E^{*}", "E*"),
    (r"\sin(45^{\circ})", "sen(45°)"),
    (r"e^{x+y}", "e^(x + y)"),
    (r"\left(\frac{a}{b}\right)^{2}", "(a/b)²"),
])
def test_one_line(source, text):
    assert write(source) == text


@pytest.mark.parametrize("bad", [r"\foo", r"\frac{1}", r"\left(a", "{a", "a^"])
def test_what_is_not_understood_is_refused(bad):
    with pytest.raises(ValueError):
        write(bad)


def test_every_formula_of_physics_can_be_written_and_is_in_the_report():
    n = 0
    for op in TITLES:
        for case in [c for c, _ in P.casos(op)] or [""]:
            s = P.solve(op, P.datos(op, case), case)
            said = P.report(s)
            for line in (x for step in s.steps for x in step["lines"]):
                text = write(line)
                n += 1
                assert text in said and not set(text) & set("\\{}"), (op, line)
                assert text.count("(") + text.count("[") == text.count(")") + text.count("]"), (op, text)
    assert n > 2000


def test_the_screen_reader_gets_words_and_not_latex():
    from academic_core.ui.qml_formula import Formula
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    f = Formula()
    f.setProperty("source", r"\frac{k}{m}\,x")
    assert app and f.property("spoken") == "(k/m) x"
    f.setProperty("source", r"\foo")
    assert f.property("spoken") == ""
