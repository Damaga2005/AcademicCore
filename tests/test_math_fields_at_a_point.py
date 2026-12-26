# SPDX-License-Identifier: MIT
"""Derivadas de campos y funciones en un punto. Lo esperado, derivado a mano."""

import pytest

from academic_core.application import math_detect, math_solver


@pytest.mark.parametrize("text, said", [
    ("Calcula la divergencia de (x^2, y^2, z) en (1,2,3)", "7"),                       # 2x + 2y + 1
    ("Calcula el rotacional de (y*z, -x, z) en el punto (1,1,1)", "(0, 1, -2)"),       # (0, y, −1 − z)
    ("Matriz hessiana de x^2*y en (1,2)", "[4, 2; 2, 0]"),
    ("Jacobiana de (x*y, x+y) en (1,2)", "[2, 1; 1, 1]"),
    ("Laplaciano de x^2+y^3 en el punto (1,2)", "14"),                                 # 2 + 6y
    ("derivada parcial respecto a x de x^2*y en (1,2)", "4"),
    ("derivada parcial de x^2*y respecto a y en (1,2)", "1"),
    ("derivada segunda de x^4 en x=2", "48"), ("Calcula la tercera derivada de x^4 en x = 2", "48"),
])
def test_at_a_point(text, said):
    g = math_detect.detect(text)[0]
    assert math_solver.solve(g.op, g.entry).rows[0]["text"] == said


def test_where_it_does_not_exist():
    g = math_detect.detect("divergencia de (1/x, y, z) en (0,1,1)")[0]
    with pytest.raises(Exception, match="no existe"):
        math_solver.solve(g.op, g.entry)
