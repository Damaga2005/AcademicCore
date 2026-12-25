# SPDX-License-Identifier: MIT
"""Crecimiento, curvatura, asíntotas, simetría y cortes con letras. El oráculo: el estudio con números (otro código) y diferencias finitas. No hay ejercicios oficiales."""

from __future__ import annotations

import re

import pytest

from academic_core.application import math_detect, math_solver
from academic_core.domain.circuits.mathlab import mvexpr_parser
from academic_core.domain.circuits.mathlab.mvexpr_evaluacion_especiales import valor_real
from academic_core.errors import AcademicCoreError

FUNCIONES = {
    "x²-2ax+b": {}, "x³-3a²x": {}, "x³-3ax²": {}, "x·e^(-ax)": {}, "(ax+b)/(x-c)": {}, "x²/(x-a)": {}, "x³/(x²-a²)": {}, "a/(x²+b²)": {}, "x²/(x²+a²)": {},
    "e^(-ax)+b": {}, "e^(-ax²)": {}, "a/(1+b·e^(-kx))": {}, "ln(x-a)": {}, "√(x²-a²)": {}, "ax⁴+bx²": {}, "√(x-a)": {}, "x³-a³": {},
}
NUMEROS = ({"a": 0.7, "b": 1.9, "c": 2.4, "k": 0.6}, {"a": 2.3, "b": 0.4, "c": 0.9, "k": 1.7})


def filas(texto: str) -> dict[str, str]:
    g = math_detect.detect(texto)[0]
    r = math_solver.solve(g.op, g.entry)
    assert r.seal["id"] == "ok"
    return {f["label"].lower(): f["text"] for f in r.rows}


def vale(e: str, **env: float) -> float | None:
    if e.strip() in ("+∞", "∞"):
        return 1e9
    if e.strip() == "−∞":
        return -1e9
    v = valor_real(mvexpr_parser.parse(mvexpr_parser.normaliza_entrada(e)), env)
    return None if v is None else float(v)


def dentro(x: float, donde: str, env: dict[str, float]) -> bool:
    if donde in ("ℝ", "—"):
        return donde == "ℝ"
    trozos = [re.fullmatch(r"[(\[](.+), (.+)[)\]]", t).groups() for t in donde.split(" ∪ ")]
    return any(vale(a, **env) < x < vale(b, **env) for a, b in trozos)


@pytest.mark.parametrize("f", FUNCIONES)
@pytest.mark.parametrize("env", NUMEROS, ids=("unos", "otros"))
def test_crecimiento_y_curvatura_frente_a_diferencias(f, env):
    r = filas(f"crecimiento de {f}") | filas(f"curvatura de {f}")
    mirados = 0
    for i in range(-40, 41):
        x, h = i * 0.137 + 0.013, 1e-3
        ys = [vale(f, x=x + d, **env) for d in (-h, 0, h)]
        if None in ys or max(map(abs, ys)) > 1e5:
            continue
        d1, d2 = (ys[2] - ys[0]) / (2 * h), (ys[2] - 2 * ys[1] + ys[0]) / h ** 2
        if abs(d1) > 1e-3 * (1 + abs(d2)):
            assert dentro(x, r["crece en"], env) == (d1 > 0) and dentro(x, r["decrece en"], env) == (d1 < 0), (x, d1, r)
            mirados += 1
        if abs(d2) > 1e-2 * (1 + abs(d1)):
            assert dentro(x, r["cóncava hacia arriba (∪) en"], env) == (d2 > 0) and dentro(x, r["cóncava hacia abajo (∩) en"], env) == (d2 < 0), (x, d2, r)
    assert mirados > 10


ASINTOTAS = {
    "x²/(x-a)": ({"a": "2"}, "x²/(x-2)"), "(ax+b)/(x-c)": ({"a": "2", "b": "3", "c": "5"}, "(2x+3)/(x-5)"), "x³/(x²-a²)": ({"a": "2"}, "x³/(x²-4)"),
    "e^(-ax)+b": ({"a": "2", "b": "3"}, "e^(-2x)+3"), "(ax²+b)/(cx²+d)": ({"a": "3", "b": "2", "c": "5", "d": "7"}, "(3x²+2)/(5x²+7)"), "x³-3a²x": ({"a": "2"}, "x³-12x"),
}


def _asintotas(texto: str, env: dict[str, float]) -> set[tuple]:
    out = set()
    for t in texto.split("; "):
        if m := re.fullmatch(r"vertical x = (.+?) \(por la (\w+) → (.)∞\)", t):
            out.add(("v", round(vale(m[1], **env), 9), m[2], m[3]))
        elif m := re.fullmatch(r"(?:horizontal|oblicua) y = (.+) en (.)∞", t):
            out.add(("r", *(round(vale(m[1], x=v, **env), 9) for v in (0.0, 1.0)), m[2]))
        else:
            assert t == "ninguna", t
    return out


@pytest.mark.parametrize("f", ASINTOTAS)
def test_las_asintotas_frente_al_estudio_con_numeros(f):
    env, con_numeros = ASINTOTAS[f]
    env = {k: float(v) for k, v in env.items()}
    assert _asintotas(filas(f"asíntotas de {f}")["asíntotas"], env) == _asintotas(filas(f"asíntotas de {con_numeros}")["asíntotas"], {})


def test_la_inflexion_de_la_logistica():
    assert filas("curvatura de a/(1+b·e^(-kx))")["puntos de inflexión"] == "inflexión en (ln(b)/k, a/2)"


def test_simetria_y_cortes():
    assert filas("simetría de ax⁴+bx²")["simetría"].startswith("par")
    assert filas("simetría de x³-3a²x")["simetría"].startswith("impar")
    assert filas("cortes de x²-a²")["cortes"] == "eje Y en (0, -a²); eje X en (-a, 0); eje X en (a, 0)"


def test_un_dominio_con_dos_condiciones():
    assert filas("dominio de ln(x-a)/x")["dominio"] == "(a, +∞)"
    assert filas("estudia y=x³-a")["crece en"] == "ℝ"
    assert filas("recorrido de x²+a")["recorrido"] == "[a, +∞)"         # antes no se contestaba


@pytest.mark.parametrize("texto", ["crecimiento de (ax²+b)/(cx²+d)", "cortes de x²-2ax+b", "curvatura de sen(ax)", "crecimiento de |x-a|"])
def test_lo_que_depende_de_los_numeros_o_no_se_sabe_no_se_contesta(texto):
    with pytest.raises(AcademicCoreError):
        filas(texto)
