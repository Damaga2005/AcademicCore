# SPDX-License-Identifier: MIT
"""La función del enunciado, escrita como venga, contra lo leído en una foto y contra el logigrama."""

from __future__ import annotations

from itertools import product

import pytest

from academic_core.application import asked_function as A
from academic_core.application import logic_drawing as D
from academic_core.application import logic_photo as P
from academic_core.errors import ValidationError

SAME = ("C + B·A", "F = C + B·A", "F(A,B,C) = C + B·A", "F(C,B,A) = C + B·A", "Σm(1,3,5,6,7)", "F = Σm(1,3,5,6,7)", "F(A,B,C) = ΠM(0,2,4)", "F = Σm(1,3,5) + d(6,7)", "F(C,B,A) = Σm(3,4,5,6,7)")
OTHER = ("F = A", "Σm(1,3)", "F = Σm(1,3,5,6)", "F(C,B,A) = Σm(1,3,5,6,7)", "ΠM(0,2)")


def _table(ones, free=()):
    return P.understand("tabla", "", (("A", "B", "C", "F"), *((*f"{m:03b}", "X" if m in free else str(int(m in ones))) for m in range(8))))


def _reads():
    yield P.understand("expresion", "F = A·B + C")
    yield P.understand("esquema", "G1 = AND(A, B)\nG2 = OR(G1, C)\nF = G2")
    yield _table((1, 3, 5, 6, 7))


def test_however_it_is_written():
    drawn = D.from_text("F = A·B + C")
    for text, right in ((*((t, True) for t in SAME), *((t, False) for t in OTHER))):
        assert D.compare(drawn, text)[0] is right, text
        for m in _reads():
            assert P.compare(m, "F", text)[0] is right, text


def test_a_list_has_the_variables_of_what_is_compared():
    """Σm(1,3) no usa el 4: sin las variables del circuito se leería con dos."""
    text = "F = A'·C + A'·B·C"
    assert D.compare(D.from_text(text), "Σm(1,3)")[0] and P.compare(P.understand("expresion", text), "F", "Σm(1,3)")[0]
    assert P.compare(_table((1, 3)), "F", "Σm(1,3)")[0]


def test_free_rows_of_both_sides():
    t = _table((1,), free=(3,))
    assert P.compare(t, "F", "Σm(1,3)")[0] and P.compare(t, "F", "Σm(1)")[0] and P.compare(t, "F", "Σm(3) + d(1)")[0] and not P.compare(t, "F", "Σm(1,2)")[0]
    assert P.compare(t, "F", "F(C,B,A) = Σm(4,6)")[0] and not P.compare(t, "F", "F(C,B,A) = Σm(4,1)")[0]


def test_every_order_of_the_variables():
    had = ("A", "B", "C")
    for names in (("C", "A", "B"), ("B", "A", "C"), ("D", "C", "B", "A")):
        for m in range(8):
            row = dict(zip(had, f"{m:03b}", strict=True))
            want = {int("".join({**row, "D": d}[x] for x in names), 2) for d in "01"}
            assert set(A.moved((m,), had, names)) == want


def test_all_functions_of_two_variables():
    for ones in product((0, 1), repeat=4):
        on = tuple(m for m, b in enumerate(ones) if b)
        text = " + ".join(f"A{'' if m & 2 else chr(39)}·B{'' if m & 1 else chr(39)}" for m in on)
        if not text:
            continue
        design = D.from_text(f"F = {text}")
        for other in product((0, 1), repeat=4):
            asked = f"Σm({','.join(str(m) for m, b in enumerate(other) if b)})"
            assert D.compare(design, asked)[0] is (ones == other), (on, asked)


def test_what_cannot_be_compared():
    drawn = D.from_text("F = A·B + C")
    two = P.understand("esquema", "G1 = AND(A, B)\nG2 = OR(A, B)\nY = G1\nZ = G2")
    for text, word in (("G = A", "llame G"), ("F(A,B,E) = A", "entrada E"), ("Σm(9)", "9"), ("F(A,A) = Σm(1)", "repetida"), ("Σm(1,1)", "repetid")):
        with pytest.raises(ValidationError, match=word):
            D.compare(drawn, text)
    for text, word in (("Z = A + B", "Elige arriba la salida Z"), ("W = A", "llame W"), ("Y = Σm(7)", "7")):
        with pytest.raises(ValidationError, match=word):
            P.compare(two, "Y", text)
    with pytest.raises(ValidationError, match="no está C"):
        P.compare(P.understand("expresion", "F = A·B + C"), "F", "F(A,B) = Σm(3)")
