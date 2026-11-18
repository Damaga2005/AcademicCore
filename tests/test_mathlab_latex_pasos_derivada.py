# SPDX-License-Identifier: MIT
"""Fase 2, tanda MathLab-A: los pasos de ``derivar`` (y ``gradiente``) llevan LaTeX.

Pasa por la entrada pública (``contract.calcular``), no por los productores.

Qué comprueba, sobre un corpus fijo de funciones (``CORPUS``):

1. **Inventario cerrado**: cada paso emitido se clasifica por su regla como
   «fórmula» (tiene que llevar LaTeX) o «prosa» (su antes/después es texto, no una
   fórmula: objetivo declarado, sello de verificación, convenciones). Una regla sin
   clasificar hace fallar el test (regla 3 de AGENTS.md).
2. Todo paso «fórmula» lleva ``latex`` no vacío.
3. **KaTeX real** acepta todos esos LaTeX (node + el ``katex.min.js`` de la app).
4. **Oráculo independiente**: en los pasos que son una igualdad
   (``\\frac{d}{dx}(f) = g``, ``antes = después``) sympy lee los dos lados y
   comprueba numéricamente que la igualdad es **cierta** (derivando con sympy el
   lado izquierdo). Esto valida a la vez el LaTeX y el paso del motor. Límites: solo
   los lados que sympy lee tras la normalización de ``test_mathlab_latex_expr``
   (no W, erf, Si…; no las plantillas con u', v'); se cuentan los pasos
   comprobados y los no comprobables, y se exige un mínimo.

No es validación contra soluciones oficiales (regla 11): en el repositorio no hay
ejercicios de derivadas con solución oficial trazable. Queda como gap declarado
en ``docs/specs/PASOS-LATEX-COBERTURA.md``.
"""

from __future__ import annotations

import math

import pytest

from academic_core.domain.circuits.mathlab import contract as C
from tests.test_mathlab_latex_expr import _normaliza, katex_errores

CORPUS = [
    "x^2", "x^3 - 3*x", "x^2*sin(3*x)", "ln(x)/x", "sqrt(1 + x^2)", "2^x", "e^(2*x)",
    "sin(x)*cos(x)", "tan(x)", "atan(x^2)", "1/(x^2 + 1)", "(x + 1)^5", "x*e^x",
    "ln(x^2 + 1)", "cos(x)^3", "sqrt(x)", "raiz(x, 3)", "x^(-2)", "asin(x)", "sinh(x)",
    "cosh(2*x)", "x/(x - 1)", "e^(-x^2)", "sin(x)/x", "x^x", "W(x)", "erf(x)", "7",
    "pi*x", "log10(x)", "abs(x)", "sec(x)", "x*ln(x) - x", "(x^2 - 1)/(x^2 + 1)",
    "sin(cos(x))", "e^sin(x)", "3*x^4 - 2*x^2 + 5", "1/sqrt(x)",
]

#: prefijos de regla → clase. Una regla que no encaje en ninguno hace fallar.
FORMULA = ("e01.", "derivada.", "presentacion.", "gradiente.")
PROSA = ("objetivo.", "verificacion.", "convencion.")


def _pasos(op: str, entrada: dict):
    r = C.calcular(C.peticion(op, entrada))
    return [p for p in r.traza.steps]


def _todos():
    out = []
    for f in CORPUS:
        out += [(f, p) for p in _pasos("derivar", {"expr": f, "var": "x"})]
    for f in ("x*y^2", "x^2 + y^2", "sin(x*y)"):
        out += [(f, p) for p in _pasos("gradiente", {"expr": f})]
    return out


@pytest.fixture(scope="module")
def pasos():
    return _todos()


def test_cada_paso_esta_clasificado(pasos):
    sin_clase = sorted({p.rule for _, p in pasos
                        if not p.rule.startswith(FORMULA) and not p.rule.startswith(PROSA)})
    assert not sin_clase, f"reglas sin clasificar: {sin_clase}"


def test_todo_paso_formula_lleva_latex(pasos):
    faltan = [(f, p.rule, p.before, p.after) for f, p in pasos
              if p.rule.startswith(FORMULA) and not p.latex]
    assert not faltan, faltan[:10]


def test_los_pasos_de_prosa_no_llevan_latex(pasos):
    # su «antes/después» es texto; si llevaran LaTeX sería una fórmula inventada
    assert all(not p.latex for _, p in pasos if p.rule.startswith(PROSA))


def test_katex_acepta_los_latex_de_los_pasos(pasos):
    formulas = sorted({p.latex for _, p in pasos if p.latex})
    assert len(formulas) > 100
    assert katex_errores(formulas) == []


def _a_sympy(tex: str) -> str:
    return _normaliza(tex.replace(r"\frac{\mathrm{d}}{\mathrm{d}", r"\frac{d}{d")
                      .replace(r"\mathrm{d}", "d"))


def test_oraculo_las_igualdades_son_ciertas(pasos):
    sympy = pytest.importorskip("sympy")
    pytest.importorskip("antlr4")
    from sympy.parsing.latex import parse_latex

    # variables reales: con símbolos complejos sympy deja d/dx |x| sin evaluar
    simbolos = {n: sympy.Symbol(n, real=True) for n in ("x", "y", "u")}
    puntos = [{"x": 0.43, "y": 0.71, "u": 0.37}, {"x": 1.37, "y": 0.29, "u": 1.13}]
    comprobados = no_comprobables = 0
    falsos = []
    for f, p in pasos:
        if r"\;=\;" not in p.latex or p.latex.count(r"\;=\;") != 1:
            continue
        izq, der = p.latex.split(r"\;=\;")
        try:
            constantes = {sympy.Symbol("E"): sympy.E, sympy.Symbol("pi"): sympy.pi,
                          **{sympy.Symbol(n): s for n, s in simbolos.items()}}
            a = parse_latex(_a_sympy(izq)).subs(constantes).doit()
            b = parse_latex(_a_sympy(der)).subs(constantes).doit()
        except Exception:
            no_comprobables += 1
            continue
        libres = {s.name for s in (a.free_symbols | b.free_symbols)}
        if not libres <= set(simbolos):
            no_comprobables += 1
            continue
        valores = []
        for env in puntos:
            sub = {simbolos[k]: v for k, v in env.items()}
            try:
                va, vb = complex(a.subs(sub).evalf(30)), complex(b.subs(sub).evalf(30))
            except (TypeError, ValueError) as exc:  # no se convierte en «no comprobable»
                falsos.append(f"{f}: {p.rule}: sympy no evalúa {p.latex}: {exc}")
                break
            if all(map(math.isfinite, (va.real, va.imag, vb.real, vb.imag))):
                valores.append((va, vb))
        if not valores:
            no_comprobables += 1
            continue
        comprobados += 1
        for va, vb in valores:
            if abs(va - vb) > 1e-8 * max(1.0, abs(vb)):
                falsos.append(f"{f}: {p.rule}: {p.latex}  ({va} ≠ {vb})")
                break
    print(f"oráculo de igualdades: {comprobados} comprobadas, {no_comprobables} no comprobables")
    assert not falsos, "\n".join(falsos[:10])
    # el oráculo tiene que haber mirado de verdad, no saltarse casi todo
    assert comprobados >= 120, (comprobados, no_comprobables)
