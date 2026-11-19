# SPDX-License-Identifier: MIT
"""Fase 2, tanda MathLab-A: el LaTeX de ``mvexpr`` (``mathlab/latex_expr.py``).

Tres clases de evidencia, cada una con su límite:

1. **Casos fijos** escritos a mano: fijan la notación (castellana, ``\\frac``,
   paréntesis). Solo prueban esos casos.
2. **Oráculo independiente**: árboles aleatorios (semilla fija) → LaTeX →
   ``sympy.parsing.latex.parse_latex`` (backend antlr) → valor numérico, comparado
   con ``mvexpr.evaluate`` del árbol original en varios puntos. El parser de
   sympy y el evaluador de ``mvexpr`` no comparten código con el generador. Para
   que sympy lo lea, el test aplica una **normalización documentada** (tabla
   ``_A_SYMPY``): nombres castellanos → comandos de LaTeX estándar, ``\\mathrm{e}``
   e ``\\mathrm{i}`` → símbolos, barras de valor absoluto y ``\\cdot`` delante de
   un paréntesis yuxtapuesto (sympy lo leería como llamada a función). Límites:
   solo cubre los nodos que sympy entiende (no integrales, límites, sumas,
   derivadas, W, erf…) y solo puntos donde ambos lados dan un valor; los nodos
   de cálculo se cubren con casos fijos y con KaTeX.
3. **KaTeX real** (``resources/katex/katex.min.js``, el mismo fichero que va en la
   app) en node, con las opciones de ``render.js``: cada fórmula generada tiene
   que tipografiarse sin error. Prueba que KaTeX la acepta, no que signifique lo
   que debe. Sin node, el test se salta y lo dice («no verificado»).
"""

from __future__ import annotations

import json
import math
import random
import re
import shutil
import subprocess
from fractions import Fraction
from pathlib import Path

import pytest

from academic_core.domain.circuits.mathlab import latex_expr as L
from academic_core.domain.circuits.mathlab import mvexpr as mx

RAIZ = Path(__file__).resolve().parents[1]
KATEX_JS = RAIZ / "src/academic_core/resources/katex/katex.min.js"


def _l(fuente: str) -> str:
    return L.latex(mx.parse(fuente))


# ---------------------------------------------------------------------------
# 1. casos fijos (notación)
# ---------------------------------------------------------------------------

FIJOS = [
    ("x^2*sin(3*x)/(x+1)", r"\frac{x^{2} \operatorname{sen}\left(3 x\right)}{x + 1}"),
    ("sqrt(x^2+1)", r"\sqrt{x^{2} + 1}"),
    ("raiz(x, 3)", r"\sqrt[3]{x}"),
    ("e^(2*x)", r"\mathrm{e}^{2 x}"),
    ("ln(abs(x))", r"\ln\left(\left|x\right|\right)"),
    ("-(x-1)^3", r"-\left(x - 1\right)^{3}"),
    ("cos(x+pi/6)", r"\cos\left(x + \frac{\pi}{6}\right)"),
    ("(x^2)^3", r"\left(x^{2}\right)^{3}"),
    ("sin(x)^2", r"\operatorname{sen}^{2}\left(x\right)"),
    ("asin(x)", r"\operatorname{arcsen}\left(x\right)"),
    ("atan(x)", r"\arctan\left(x\right)"),
    ("cot(x) + csc(x)", r"\operatorname{cotg}\left(x\right) + \operatorname{cosec}\left(x\right)"),
    ("sinh(x)", r"\operatorname{senh}\left(x\right)"),
    ("log(2, x)", r"\log_{2}\left(x\right)"),
    ("log10(x)", r"\log_{10}\left(x\right)"),
    ("13/4*x", r"\frac{13}{4} x"),
    ("-3/4", r"\frac{-3}{4}"),  # el parser da Div(Neg(3), 4)
    ("2*3", r"2 \cdot 3"),
    ("2*(1/3)", r"2 \cdot \frac{1}{3}"),
    ("x*(-y)", r"x \cdot \left(-y\right)"),
    ("x - (-y)", r"x - \left(-y\right)"),
    ("x - (y - z)", r"x - \left(y - z\right)"),
    ("x + (-y)", r"x - y"),
    ("-(-x)", r"-\left(-x\right)"),
    ("x*y*z", r"x y z"),
    ("i*x + 1", r"\mathrm{i} x + 1"),
    ("x_1 + y", r"x_{1} + y"),
    ("x1*x2", r"x_{1} x_{2}"),
    ("factorial(x)", r"x!"),
    ("factorial(x+1)", r"\left(x + 1\right)!"),
    ("binomial(n, k)", r"\binom{n}{k}"),
    ("floor(x) + ceil(x)", r"\left\lfloor x \right\rfloor + \left\lceil x \right\rceil"),
    ("gamma(x)", r"\Gamma\left(x\right)"),
    ("abs(x-1)", r"\left|x - 1\right|"),
    ("W(x)", r"\operatorname{W}\left(x\right)"),
    ("Wm1(x)", r"\operatorname{W}_{-1}\left(x\right)"),
    ("gcd(a, b)", r"\operatorname{mcd}\left(a, b\right)"),
]


@pytest.mark.parametrize("fuente,esperado", FIJOS, ids=[f for f, _ in FIJOS])
def test_casos_fijos(fuente, esperado):
    assert _l(fuente) == esperado


def test_nodos_de_calculo():
    x = mx.Sym("x")
    assert L.latex(mx.Integral(mx.Pow(x, mx.num(2)), "x")) == r"\int x^{2}\,\mathrm{d}x"
    assert L.latex(mx.Integral(mx.Add(x, mx.ONE), "x", mx.ZERO, mx.ONE)) == \
        r"\int_{0}^{1} \left(x + 1\right)\,\mathrm{d}x"
    assert L.latex(mx.Limit(mx.Div(mx.ONE, x), "x", mx.ZERO, "+")) == \
        r"\lim_{x \to 0^{+}} \frac{1}{x}"
    assert L.latex(mx.Sum(mx.Pow(mx.Sym("k"), mx.num(2)), "k", mx.ONE, mx.Sym("n"))) == \
        r"\sum_{k=1}^{n} k^{2}"
    assert L.latex(mx.Derivative(mx.Pow(x, mx.num(3)), "x")) == \
        r"\frac{\mathrm{d}}{\mathrm{d}x}\left(x^{3}\right)"
    assert L.latex(mx.Derivative(x, "x", 2)) == \
        r"\frac{\mathrm{d}^{2}}{\mathrm{d}x^{2}}\left(x\right)"
    # un límite o una suma dentro de una suma llevan paréntesis: no tienen cierre
    assert L.latex(mx.Add(mx.Limit(x, "x", mx.ZERO), mx.ONE)) == \
        r"\left(\lim_{x \to 0} x\right) + 1"
    assert L.latex(mx.Const("oo")) == r"\infty"
    assert L.latex(mx.Num(Fraction(-3, 4))) == r"-\frac{3}{4}"


def test_limite_de_tamano():
    e = mx.Sym("x")
    for _ in range(400):
        e = mx.Add(e, mx.Div(mx.Sym("y"), mx.Sym("z")))
    with pytest.raises(Exception) as info:
        L.latex(e)
    assert "EXPRESSION_LIMIT" in str(info.value)
    assert L.latex_o_vacio(e) == ""


def test_paso_antes_despues():
    assert L.paso("x^2", "2*x") == r"x^{2}\;\longrightarrow\;2 x"
    assert L.paso(mx.parse("x^2"), None) == "x^{2}"
    assert L.paso("", "2*x") == "2 x"
    assert L.paso("", "") == ""
    # si una mitad no se puede leer, el paso se queda sin LaTeX (no se adivina)
    assert L.paso("x^2", "esto no es una ) expresión") == ""
    assert L.de_texto("((") == ""


def test_nombres_raros_no_inyectan_ordenes():
    # mvexpr no produce estos nombres, pero si llegan no pueden ser órdenes LaTeX
    assert "\\" not in L.latex(mx.Sym("a\\b")).replace(r"\mathrm{", "")
    assert L.latex(mx.Call("x}\\evil", (mx.Sym("x"),))).count("\\evil") == 0


# ---------------------------------------------------------------------------
# 2. oráculo independiente: sympy.parsing.latex + evaluación numérica
# ---------------------------------------------------------------------------

#: normalización para que sympy (antlr) lea el LaTeX; cada fila dice lo mismo
#: que la convención del generador, escrito en el LaTeX que sympy conoce
_A_SYMPY = [
    (r"\operatorname{sen}", r"\sin"), (r"\operatorname{cotg}", r"\cot"),
    (r"\operatorname{cosec}", r"\csc"), (r"\operatorname{arcsen}", r"\arcsin"),
    (r"\operatorname{senh}", r"\sinh"),
    (r"\mathrm{e}", " E "), (r"\mathrm{i}", " I "),
    # sympy (antlr) lee |a|, pero no \left| … \right|; el paréntesis de fuera
    # evita que confunda barras pegadas (||x||)
    (r"\left|", r"\left(|"), (r"\right|", r"|\right)"),
]


def _normaliza(tex: str) -> str:
    for a, b in _A_SYMPY:
        tex = tex.replace(a, b)
    # yuxtaposición (operando, espacio, paréntesis) = producto: sympy la leería
    # como llamada a función. Las llamadas del generador no llevan espacio
    return re.sub(r"(?<!\\cdot)(?<=[A-Za-z0-9}!)]) \\left\(", r" \\cdot \\left(", tex)


def _arbol(rng: random.Random, prof: int):
    x, y = mx.Sym("x"), mx.Sym("y")
    if prof <= 0 or rng.random() < 0.25:
        r = rng.random()
        if r < 0.35:
            return x
        if r < 0.5:
            return y
        if r < 0.6:
            return rng.choice([mx.PI, mx.E])
        if r < 0.8:
            return mx.num(rng.randint(1, 9))
        return mx.Num(Fraction(rng.randint(-7, 7) or 1, rng.randint(2, 5)))
    t = rng.choice(["add", "sub", "mul", "div", "neg", "pow", "root", "fn", "fn", "abs"])
    a = _arbol(rng, prof - 1)
    if t == "add":
        return mx.Add(a, _arbol(rng, prof - 1))
    if t == "sub":
        return mx.Sub(a, _arbol(rng, prof - 1))
    if t == "mul":
        return mx.Mul(a, _arbol(rng, prof - 1))
    if t == "div":
        return mx.Div(a, _arbol(rng, prof - 1))
    if t == "neg":
        return mx.Neg(a)
    if t == "pow":
        return mx.Pow(a, mx.num(rng.choice([2, 3, -1, -2])))
    if t == "root":
        # radicando positivo: el convenio de raíz real de mvexpr y el principal de
        # sympy difieren para radicandos negativos de raíz impar
        return mx.Root(rng.choice([2, 3]), mx.Add(mx.Call("abs", (a,)), mx.ONE))
    if t == "abs":
        return mx.Call("abs", (a,))
    nombre = rng.choice(["sin", "cos", "tan", "exp", "atan", "cot", "sec", "csc",
                         "sinh", "cosh", "tanh", "ln", "log10", "log"])
    if nombre in ("ln", "log10"):
        return mx.Call(nombre, (mx.Add(mx.Call("abs", (a,)), mx.ONE),))
    if nombre == "log":
        return mx.Call("log", (mx.num(2), mx.Add(mx.Call("abs", (a,)), mx.ONE)))
    if nombre == "exp":
        return mx.Call("exp", (mx.Div(a, mx.Add(mx.Call("abs", (a,)), mx.ONE)),))
    return mx.Call(nombre, (a,))


N_ARBOLES = 400


def test_oraculo_sympy_equivalencia_numerica():
    sympy = pytest.importorskip("sympy")
    pytest.importorskip("antlr4")
    from sympy.parsing.latex import parse_latex

    sx, sy = sympy.Symbol("x"), sympy.Symbol("y")
    rng = random.Random(20261118)
    puntos = [(0.37, 1.21), (1.13, 0.59), (1.71, 1.43), (0.83, 0.27)]
    comparados = sin_puntos = 0
    discrepancias: list[str] = []
    for _ in range(N_ARBOLES):
        e = _arbol(rng, 4)
        tex = L.latex(e)
        try:
            s = parse_latex(_normaliza(tex))
        except Exception as exc:  # el oráculo no lo lee: es un fallo, no se salta
            discrepancias.append(f"sympy no lee {tex!r}: {exc}")
            continue
        # parse_latex lee \pi como un símbolo llamado «pi», no como la constante
        s = s.subs({sympy.Symbol("E"): sympy.E, sympy.Symbol("I"): sympy.I,
                    sympy.Symbol("pi"): sympy.pi})
        extra = {str(v) for v in s.free_symbols} - {"x", "y"}
        if extra:  # sympy leyó algo que no es lo que se escribió: fallo, no se salta
            discrepancias.append(f"sympy lee símbolos {sorted(extra)} en {tex!r}")
            continue
        buenos = 0
        for px, py in puntos:
            v = mx.evaluate(e, {"x": px, "y": py})
            if v is None or not all(map(math.isfinite, (complex(v).real, complex(v).imag))):
                continue
            try:
                w = complex(s.subs({sx: px, sy: py}).evalf(30))
            except (TypeError, ValueError) as exc:
                # mvexpr sí dio un valor: que sympy no pueda es un fallo del oráculo
                # o del LaTeX, y no se convierte en «sin puntos» (regla 6)
                discrepancias.append(f"sympy no evalúa {tex!r} en ({px},{py}): {exc}")
                break
            if not all(map(math.isfinite, (w.real, w.imag))):
                continue
            buenos += 1
            if abs(complex(v) - w) > 1e-8 * max(1.0, abs(w)):
                discrepancias.append(f"{mx.text(e)} -> {tex} en ({px},{py}): {v} vs {w}")
                break
        if buenos:
            comparados += 1
        else:
            sin_puntos += 1
    print(f"oráculo de expresiones: {comparados} comparados, {sin_puntos} sin puntos comunes")
    assert not discrepancias, "\n".join(discrepancias[:10])
    # que el muestreo no se vacíe en silencio: casi todos los árboles se comparan
    assert comparados >= 0.9 * N_ARBOLES, (comparados, sin_puntos)


# ---------------------------------------------------------------------------
# 3. KaTeX real (node + el katex.min.js vendido)
# ---------------------------------------------------------------------------

_NODE_KATEX = r"""
const katex = require(process.argv[1]);
const opciones = {displayMode: true, throwOnError: true, trust: false, strict: "ignore",
                  maxSize: 20, maxExpand: 500, output: "htmlAndMathml"};
let datos = "";
process.stdin.on("data", d => datos += d);
process.stdin.on("end", () => {
  const res = JSON.parse(datos).map(t => {
    try { katex.renderToString(t, opciones); return null; }
    catch (e) { return t + "  ->  " + e.message; }
  });
  process.stdout.write(JSON.stringify(res.filter(x => x !== null)));
});
"""


def katex_errores(formulas: list[str]) -> list[str]:
    node = shutil.which("node")
    if node is None:
        pytest.skip("no verificado: no hay node para ejecutar KaTeX")
    p = subprocess.run([node, "-e", _NODE_KATEX, str(KATEX_JS)], input=json.dumps(formulas),
                       capture_output=True, text=True, timeout=120, check=False)
    assert p.returncode == 0, p.stderr
    return json.loads(p.stdout)


def test_katex_acepta_todo_lo_generado():
    rng = random.Random(7)
    formulas = [L.latex(_arbol(rng, 5)) for _ in range(300)]
    formulas += [_l(f) for f, _ in FIJOS]
    x = mx.Sym("x")
    formulas += [
        L.latex(mx.Integral(mx.Pow(x, mx.num(2)), "x", mx.ZERO, mx.ONE)),
        L.latex(mx.Limit(mx.Div(mx.Call("sin", (x,)), x), "x", mx.ZERO, "-")),
        L.latex(mx.Sum(mx.Div(mx.ONE, mx.Pow(mx.Sym("k"), mx.num(2))), "k", mx.ONE,
                       mx.Const("oo"))),
        L.latex(mx.Derivative(mx.Call("ln", (x,)), "x", 3)),
        L.latex(mx.parse("raizsuma(x^5 - x - 1, x, ln(abs(y - x)))")),
        L.latex(mx.parse("raizpol(x^5 - x - 1, x, 1)")),
        L.latex(mx.parse("erf(x) + erfi(x) + Si(x) + Ci(x) + Ei(x) + FresnelS(x) + FresnelC(x)")),
        L.latex(mx.parse("heaviside(x) + delta(x) + sign(x) + lcm(a, b)")),
        L.latex(mx.parse("acos(x) + acosh(x) + asinh(x) + atanh(x) + coth(x) + sech(x) + csch(x)")),
        L.latex(mx.Sym("alpha")), L.paso("x^2", "2*x"),
    ]
    assert katex_errores(formulas) == []


def test_katex_si_rechaza_lo_invalido():
    # control del propio test: si KaTeX no rechazara nada, el anterior no probaría nada
    assert len(katex_errores([r"\frac{1}{", r"\arcsen x", "x^{2"])) == 3


def test_el_estilo_antiguo_no_se_usa():
    # el estilo "latex" de mvexpr._print generaba \arcsen; mx.latex ya delega aquí
    assert mx.latex(mx.parse("asin(x)")) == L.latex(mx.parse("asin(x)"))
    assert re.search(r"\\arcsen\b", mx.latex(mx.parse("asin(x)"))) is None
