# SPDX-License-Identifier: MIT
"""Cúbicas sin raíces bonitas dentro de una EDO o de los autovalores. El patrón es integrar la EDO con SciPy y los autovalores
de NumPy, que no usan el motor. No son problemas oficiales."""

from __future__ import annotations

import math
import re

import numpy as np
import pytest

from academic_core.application import math_solver as M

FUNCIONES = {"cos": math.cos, "sen": math.sin, "sin": math.sin, "exp": math.exp, "u": lambda x: float(x >= 0), "raiz": lambda a, n: math.copysign(abs(a) ** (1 / n), a),
             "sqrt": math.sqrt}


def _python(t: str) -> str:
    t = re.sub(r"(\d),(\d)", r"\1.\2", t).replace("−", "-").replace("·", "*").replace("^", "**").replace("²", "**2").replace("³", "**3")
    return re.sub(r"√(\w+)", r"sqrt(\1)", t)


@pytest.mark.parametrize("coefs,derecha,f,iniciales", [
    ((2, -1, 0), "0", lambda t: 0.0, (1, 2, -1)),
    ((8, 5, -1), "t*exp(-2*t)+t^2*exp(-t)", lambda t: t * math.exp(-2 * t) + t * t * math.exp(-t), (3, 0, 0)),
    ((2, 1, 4), "u(t-1)", lambda t: float(t >= 1), (0, 0, 0))])
def test_la_edo_de_orden_tres_se_resuelve(coefs, derecha, f, iniciales):
    """Se rechazaba con «la expresión crece a más de 3000 caracteres»."""
    from scipy.integrate import solve_ivp
    a, b, c = coefs
    r = M.solve("edo", {"calculo": "pvi", "ecuacion": f"{a}*y+{b}*y'+{c}*y''+y'''={derecha}".replace("+-", "-"), "iniciales": [str(v) for v in iniciales]})
    assert r.seal["id"] == "warn"
    y = _python(re.sub(r"\(t ≥ 0\)|\(coeficientes numéricos\)", "", r.rows[0]["text"].split("=", 1)[1]))
    s = solve_ivp(lambda t, v: [v[1], v[2], f(t) - a * v[0] - b * v[1] - c * v[2]], (0, 3), iniciales, rtol=1e-10, atol=1e-12, dense_output=True, max_step=0.01)
    for t in (0.4, 0.9, 1.7, 2.8):
        assert eval(y, {"__builtins__": {}, "t": t, **FUNCIONES}) == pytest.approx(float(s.sol(t)[0]), abs=1e-6, rel=1e-6)  # noqa: S307
    if len(r.rows) > 1:                                     # a trozos: lo mismo, sin fracciones de diecisiete cifras
        trozo = r.rows[2]["text"].split(" si ")[0]
        assert not re.search(r"\d{12}", trozo)
        assert eval(_python(trozo), {"__builtins__": {}, "t": 2.2, **FUNCIONES}) == pytest.approx(float(s.sol(2.2)[0]), abs=1e-6)  # noqa: S307


def test_los_autovalores_complejos_llevan_parentesis():
    """«a·√3 + b·√3·i» se lee con la i solo en el segundo sumando, y era de los dos."""
    A = [[-1, 5, 3], [-2, 5, 4], [-3, 1, -4]]
    texto = M.solve("lineal", {"calculo": "autovalores", "matriz": A}).rows[0]["text"].split("=", 1)[1]
    tengo = []
    for parte in re.split(r"; (?=-1/2)|, (?=-1/2)", texto):
        parte = _python(parte.split("≈")[0].replace("; 3)", ", 3)")).replace("*i", "*1j")
        tengo.append(complex(eval(parte, {"__builtins__": {}, **FUNCIONES})))  # noqa: S307
    for v in np.linalg.eigvals(np.array(A, float)):
        assert min(abs(v - w) for w in tengo) < 1e-9, (v, tengo)
