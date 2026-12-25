# SPDX-License-Identifier: MIT
"""|x − a| = x y |x² − a| = b por casos, y puntos críticos con una letra que solo cambia la escala o con denominadores.

Los oráculos son otros: buscar cambios de signo dando números a las letras, y SymPy para el gradiente y la Hessiana.
"""

from __future__ import annotations

import itertools
import re

import pytest
import sympy as sp

from academic_core.application import math_solver
from academic_core.errors import AcademicCoreError

x, y, a, b = sp.symbols("x y a b", real=True)


def _lee(t):
    t = re.sub(r"raiz\((-?\w+), (\d)\)", r"real_root(\1, \2)", t)
    t = re.sub(r"√\(", "sqrt(", re.sub(r"√(\w)", r"sqrt(\1)", t))
    return sp.sympify(t.replace("·", "*").replace("²", "**2").replace("³", "**3"), locals={"x": x, "y": y, "a": a, "b": b})


def _cumple(condicion, en):
    if condicion in ("", "Siempre"):
        return True
    for parte in condicion.removeprefix("Si ").split(" y "):
        izq, op, der = re.fullmatch(r"(.+) ([≥≤<>=]) (.+)", parte).groups()
        d = _lee(izq).subs(en) - _lee(der).subs(en)
        if not {"≥": d >= 0, "≤": d <= 0, "<": d < 0, ">": d > 0, "=": d == 0}[op]:
            return False
    return True


def _buscadas(f, g):
    """Las soluciones de |f| = g con números: las de f = ±g que lo cumplen."""
    out = set()
    for s in (1, -1):
        p = sp.expand(f - s * g)
        if p == 0:
            return None
        for r in sp.Poly(p, x).real_roots() if p.has(x) else []:
            if sp.N(g.subs(x, r)) >= -1e-12:
                out.add(round(float(r), 9))
    return out


@pytest.mark.parametrize(("ecuacion", "f", "g"), [
    ("|x-a|=x", x - a, x), ("|x²-a|=b", x**2 - a, b), ("|x+a|=2x+b", x + a, 2 * x + b), ("|x-a|=x+b", x - a, x + b), ("|x²-1|=a", x**2 - 1, a),
    ("|x²-a|=4", x**2 - a, sp.Integer(4)), ("|x²+a²|=b", x**2 + a**2, b), ("|2x-a|=x-3", 2 * x - a, x - 3), ("|x-a|=-x", x - a, -x), ("2|x-a|+x=6", 2 * (x - a), 6 - x),
])
def test_los_casos_de_la_barra(ecuacion, f, g):
    r = math_solver.solve("resolver", ecuacion)
    assert r.seal["id"] == "ok"
    filas = [(q["label"], q["text"]) for q in r.rows]
    for va, vb in itertools.product([-7, -4, -1, sp.Rational(-1, 2), 0, 1, 2, 4, 6, 9], [-5, -1, 0, 1, 3, 5] if b in (f.free_symbols | g.free_symbols) else [0]):
        en = {a: sp.nsimplify(va), b: sp.nsimplify(vb)}
        buenas = _buscadas(f.subs(en), sp.sympify(g).subs(en))
        mias, infinitas, otra = set(), False, False
        for condicion, texto in filas:
            if condicion == "En los demás casos":
                otra = True
                continue
            if not _cumple(condicion, en):
                continue
            if texto.startswith("todos los x"):
                infinitas = True
            elif "ninguna" not in texto:
                mias |= {round(float(_lee(t.split(" = ")[1]).subs(en)), 9) + 0.0 for t in texto.split(", ")}
        assert infinitas if buenas is None else mias == {s + 0.0 for s in buenas}, (en, filas)
        assert otra or buenas is None or any(_cumple(c, en) for c, _t in filas)


@pytest.mark.parametrize("f", ["x^3-3*a*x+y^2", "x^3+y^3-3*a*x*y", "x^4+y^4-4*a*x*y", "x^3+a*x^2+y^2", "x^4-2*a^2*x^2+y^2", "x*y+a/x+a/y", "x*y+a^3/x+a^3/y"])
def test_criticos_que_solo_cambian_de_escala(f):
    r = math_solver.solve("multivar", {"calculo": "criticos", "expr": f, "vars": ["x", "y"]})
    assert r.seal["id"] == "ok"
    g = _lee(f.replace("^", "**"))
    filas = {q["label"]: q["text"] for q in r.rows}
    for va in (sp.Integer(16), sp.Integer(-16), sp.Integer(1), sp.Integer(-1)):
        h = g.subs(a, va)
        n = [sp.numer(sp.together(sp.diff(h, v))) for v in (x, y)]
        den = sp.denom(sp.together(h))
        buenos = {}
        for s in sp.solve(n, [x, y], dict=True):
            p = [complex(sp.N(s[v])) for v in (x, y)]
            if all(abs(c.imag) < 1e-9 for c in p) and abs(complex(sp.N(den.subs(s)))) > 1e-9:
                hess = sp.hessian(h, (x, y)).subs(s)
                d, fxx = float(sp.re(sp.N(hess.det()))), float(sp.re(sp.N(hess[0, 0])))
                buenos[tuple(round(c.real, 7) + 0.0 for c in p)] = "silla" if d < 0 else "mínimo" if fxx > 0 else "máximo"
        texto = filas["Si a > 0" if va > 0 else "Si a < 0"]
        mios = {}
        for clase, q in re.findall(r"(silla|mínimo|máximo) en \(((?:[^()]|\((?:[^()]|\([^()]*\))*\))*)\)", texto):
            partes = re.split(r", (?!\d\))", q)
            mios[tuple(round(float(sp.N(_lee(t).subs(a, va))), 7) + 0.0 for t in partes)] = clase
        assert mios == buenos, (va, texto)


@pytest.mark.parametrize(("f", "bueno"), [
    ("x*y+1/x+1/y", ["(1, 1): mínimo"]), ("x*y+8/x+8/y", ["(2, 2): mínimo"]), ("x/y+y/x+x", ["sin puntos críticos"]),
    ("x/(x^2+y^2+1)", ["(-1, 0): mínimo", "(1, 0): máximo"]),
])
def test_criticos_con_denominadores(f, bueno):
    r = math_solver.solve("multivar", {"calculo": "criticos", "expr": f, "vars": ["x", "y"]})
    assert [q["text"] for q in r.rows] == bueno


def test_si_no_salen_exactas_se_dice():
    with pytest.raises(AcademicCoreError):
        math_solver.solve("multivar", {"calculo": "criticos", "expr": "x^2+y^2+a/(x*y)", "vars": ["x", "y"]})
