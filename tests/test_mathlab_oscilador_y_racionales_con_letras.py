# SPDX-License-Identifier: MIT
"""Oscilador forzado y con datos iniciales, e integrales de fracciones, con letras. SciPy integra lo mismo por su cuenta. No hay ejercicios oficiales."""

from __future__ import annotations

import re

import pytest
from scipy.integrate import quad, solve_ivp

from academic_core.application import math_detect, math_solver
from academic_core.domain.circuits.mathlab import mvexpr_parser
from academic_core.domain.circuits.mathlab.mvexpr_evaluacion_especiales import valor_real
from academic_core.errors import AcademicCoreError


def pide(texto: str):
    g = math_detect.detect(texto)[0]
    r = math_solver.solve(g.op, g.entry)
    assert r.seal["id"] == "ok"
    return r


def vale(e: str, **env: float) -> float:
    v = valor_real(mvexpr_parser.parse(mvexpr_parser.normaliza_entrada(e)), env)
    assert v is not None, e
    return float(v)


RACIONALES = ["x²/(x²+a²)", "1/(x(x+a)²)", "1/(x²+a²)²", "x²/(x²+a²)²", "(x+1)/(x²+a²)", "1/(x(x²+a²))", "1/((x+a)(x²+b²))", "x³/(x²+a²)", "1/(x²+2ax+b)", "x/(ax+b)²",
              "x²/(ax+b)", "1/(x²-a²)²", "1/(ax²+bx+c)", "(px+q)/(ax²+bx+c)", "1/(x³+a³)", "1/(x⁴-a⁴)"]


@pytest.mark.parametrize("f", RACIONALES)
def test_la_integral_de_una_fraccion_frente_a_scipy(f):
    env = {"a": 0.4, "b": 1.7, "c": 2.9, "p": 1.3, "q": -0.6}
    F = pide(f"integral de {f}").rows[0]["text"].removesuffix(" + C")
    assert vale(F, x=2.0, **env) - vale(F, x=0.7, **env) == pytest.approx(quad(lambda x: vale(f, x=x, **env), 0.7, 2.0)[0], rel=1e-8)


def test_la_condicion_del_arco_tangente():
    assert "Si 4·a·c - b² > 0" in pide("integral de 1/(ax²+bx+c)").notes


def _cumple(cond: str, env: dict[str, float]) -> bool:
    for parte in cond.split(" y "):
        izq, signo, der = re.fullmatch(r"(.+?) (>|=|≠) (.+)", parte).groups()
        d = vale(izq, **env) - vale(der, **env)
        if not {">": d > 1e-12, "=": abs(d) < 1e-12, "≠": abs(d) > 1e-12}[signo]:
            return False
    return True


def solucion(texto: str, env: dict[str, float]) -> str:
    """La fórmula del caso que toca con esos números."""
    casos = []
    for fila in pide(texto).rows:
        m = re.fullmatch(r"(?:Si (?P<si>.+?): )?\w(?:\(t\))? = (?P<y>.+?)(?: \([^()]* > 0.*\))?", fila["text"] if not fila["label"] else f"{fila['label']}: {fila['text']}")
        if m and (not m["si"] or _cumple(m["si"], env)):
            casos.append(m["y"])
    assert len(casos) == 1, casos
    y, _coma, constantes = casos[0].partition(", con C1 = ")
    if constantes:
        c1, c2 = constantes.split(", C2 = ")
        y = y.replace("C1", f"({c1})").replace("C2", f"({c2})")
    return y


OSCILADORES = [
    ("y''+w²y=F·cos(vt), y(0)=0, y'(0)=0", {"w": 2.0, "v": 1.3, "F": 0.7}, lambda e: (1, 0, e["w"] ** 2, "F*cos(v*t)", 0, 0)),
    ("y''+w²y=F·cos(wt), y(0)=0, y'(0)=0", {"w": 2.0, "F": 0.7}, lambda e: (1, 0, e["w"] ** 2, "F*cos(w*t)", 0, 0)),
    ("y''+w²y=t, y(0)=A, y'(0)=0", {"w": 2.0, "A": 0.7}, lambda e: (1, 0, e["w"] ** 2, "t", e["A"], 0)),
    ("m·x''+b·x'+k·x=0, x(0)=A, x'(0)=0", {"m": 1.0, "b": 0.6, "k": 4.0, "A": 1.5}, lambda e: (e["m"], e["b"], e["k"], "0", e["A"], 0)),
    ("m·x''+b·x'+k·x=0, x(0)=A, x'(0)=0", {"m": 1.0, "b": 4.0, "k": 4.0, "A": 1.5}, lambda e: (e["m"], e["b"], e["k"], "0", e["A"], 0)),
    ("m·x''+b·x'+k·x=0, x(0)=A, x'(0)=0", {"m": 1.0, "b": 6.0, "k": 4.0, "A": 1.5}, lambda e: (e["m"], e["b"], e["k"], "0", e["A"], 0)),
    ("y''+2by'+w²y=g, y(0)=0, y'(0)=0", {"b": 0.5, "w": 2.0, "g": 9.8}, lambda e: (1, 2 * e["b"], e["w"] ** 2, "g", 0, 0)),
    ("m·x''+b·x'+k·x=F·cos(wt), x(0)=0, x'(0)=0", {"m": 1.0, "b": 0.6, "k": 4.0, "F": 1.5, "w": 1.1}, lambda e: (e["m"], e["b"], e["k"], "F*cos(w*t)", 0, 0)),
    ("y''-a²y=e^(bt), y(0)=0, y'(0)=1", {"a": 0.8, "b": 0.3}, lambda e: (1, 0, -e["a"] ** 2, "exp(b*t)", 0, 1)),
]


@pytest.mark.parametrize("texto, env, datos", OSCILADORES, ids=[f"{t} {e}" for t, e, _d in OSCILADORES])
def test_el_oscilador_con_datos_frente_a_scipy(texto, env, datos):
    a, b, c, f, y0, v0 = datos(env)
    y = solucion(texto, env)
    s = solve_ivp(lambda t, u: [u[1], (vale(f, t=t, **env) - b * u[1] - c * u[0]) / a], (0, 3), [y0, v0], rtol=1e-10, atol=1e-12, t_eval=[0.5, 1.5, 3])
    for t, esperado in zip(s.t, s.y[0]):
        assert vale(y, t=t, **env) == pytest.approx(esperado, rel=1e-6, abs=1e-8)


def test_la_condicion_para_que_no_haya_resonancia():
    assert "v - w ≠ 0" in pide("y''+w²y=F·cos(vt)").rows[0]["text"]
    assert "t*sin(w*t)" in pide("y''+w²y=F·cos(wt)").rows[0]["text"]


def test_un_segundo_miembro_que_no_se_sabe_se_rechaza():
    with pytest.raises(AcademicCoreError, match="segundo miembro"):
        pide("y''+w²y=tan(t)")
