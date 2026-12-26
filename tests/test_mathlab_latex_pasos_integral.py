# SPDX-License-Identifier: MIT
"""Fase 2, tanda MathLab-B: los pasos de ``integrar``, ``primitiva`` e ``impropia`` llevan LaTeX.

Mismo esquema que ``test_mathlab_latex_pasos_derivada.py``, por la entrada pública
(``contract.calcular``) y sobre un corpus fijo (``CORPUS``):

1. **Inventario cerrado**: cada regla emitida es «fórmula» (lleva LaTeX), «prosa»
   (sellos, cuadraturas, nombres de método: su texto no es una fórmula) o
   «pendiente» (fórmula sin migrar, declarada aquí y en el catálogo). Una regla sin
   clasificar hace fallar el test.
2. Todo paso «fórmula» lleva ``latex``; ningún paso «prosa» lo lleva.
3. **KaTeX real** (node) acepta todos los LaTeX.
4. **Oráculo independiente** (sympy, ``parse_latex``) sobre cada par de trozos
   consecutivos de una igualdad ``A = B = …``:

   - ``∫ f dx`` frente a una expresión ``F``: se deriva ``F`` con sympy y se compara
     con ``f`` (el teorema fundamental, no el motor);
   - integrales definidas: se evalúan con la cuadratura numérica de sympy
     (``Integral.evalf``), no con la primitiva del motor;
   - ``A ≈ B`` (cuadratura de Gauss–Kronrod del motor): se compara con la de sympy;
   - dos integrales indefinidas a la vez (cambio de variable, linealidad) no se
     comparan: se cuentan como no comprobables.

   Límites: solo los trozos que sympy lee (no ``F(…)``, ``[F]_a^b``, W, erf,
   plantillas con u, v). Se exige un mínimo de pares comprobados. Un error de
   evaluación en un trozo que sympy sí leyó hace fallar (regla 6).

No es validación contra soluciones oficiales (regla 11): gap declarado en el
catálogo ``docs/specs/PASOS-LATEX-COBERTURA.md``.
"""

from __future__ import annotations

import math

import pytest

import re

from academic_core.domain.circuits.mathlab import contrato as C
from tests.test_mathlab_latex_expr import _normaliza, katex_errores

INDEFINIDAS = [
    "x^2", "3*x^2 - 2*x + 1", "sin(x)", "cos(3*x)", "e^(2*x)", "1/x", "x*e^x", "x*sin(x)",
    "ln(x)", "x/(x^2+1)", "1/(x^2+1)", "(x+3)/(x^2-3*x+2)", "sqrt(1-x^2)", "1/sqrt(1-x^2)",
    "tan(x)", "sin(x)^2", "x^2*e^x", "e^x*sin(x)", "1/(x^3+1)", "atan(x)", "x*sqrt(x+1)",
    "sec(x)^2", "e^(-x^2)", "x^3/(x^2+1)", "2*x*cos(x^2)", "1/(x^2-1)", "x^2/(x+1)",
    "cos(x)^3", "x*ln(x)", "1/(x*ln(x))", "(2*x+1)/(x^2+x+1)", "sqrt(x)", "x^(-3)",
]
DEFINIDAS = [
    ("x^2", "0", "1"), ("sin(x)", "0", "pi"), ("e^x", "0", "1"), ("1/x", "1", "e"),
    ("x*e^x", "0", "1"), ("abs(x)", "-1", "1"), ("heaviside(x-1)*x", "0", "2"),
    ("k*x*(1-x)", "0", "1"), ("1/(1+x^2)", "0", "1"), ("sqrt(x)", "0", "4"),
    ("x^3 - x", "-1", "2"), ("cos(x)^2", "0", "pi"),
]
IMPROPIAS = [
    ("1/x^2", "1", "oo"), ("e^(-x)", "0", "oo"), ("1/sqrt(x)", "0", "1"), ("1/x", "1", "oo"),
    ("1/(1+x^2)", "-oo", "oo"), ("x*e^(-x)", "0", "oo"), ("ln(x)", "0", "1"),
]
PRIMITIVAS = [
    ("(x+3)/(x^2-3*x+2)", "fracciones_simples"), ("2*x*cos(x^2)", "sustitucion"),
    ("x*e^x", "auto"), ("1/(x^2-1)", "fracciones_simples"), ("1/(x^3-1)", "fracciones_simples"),
    # con parte entera: el integrando del LaTeX es entera + N/D
    ("x^3/(x^2-1)", "fracciones_simples"), ("(x^3+1)/(x-2)", "fracciones_simples"),
]

FORMULA = ("e01.", "integral.metodo", "integral.por_derivacion", "integral.cambio",
           "integral.partes", "integral.comprobada", "integral.especial",
           "integral.raices_de_lo_mismo",
           "integral.simpson", "impropia.primitiva", "impropia.valor", "multiple.barrow",
           "multiple.primitiva", "multiple.trozos_abs", "fracciones.descomposicion",
           "fracciones.factorizacion", "fracciones.primitiva", "fracciones.division",
           "derivada.", "presentacion.")
# «integral.parametrica» (fórmula) se compara exacto: «integral.parametrica.cuadratura» es prosa
FORMULA_EXACTA = ("integral.parametrica",)
PROSA = ("objetivo.", "verificacion.", "convencion.", "integral.cuadratura",
         "integral.sin_exacta", "integral.verificacion.metodo",
         "integral.parametrica.cuadratura", "integral.dominio_e01", "integral.discrepancia",
         "impropia.comparacion", "impropia.cuadratura", "impropia.puntos",
         "impropia.sin_primitiva", "impropia.", "multiple.fubini", "multiple.gauss",
         "multiple.sin_exacta", "multiple.otro_orden", "primitiva.", "fracciones.sistema",
         "simpson.")
#: fórmulas aún sin LaTeX (coeficientes en una extensión algebraica): gap declarado
PENDIENTE = ("fracciones.factorizacion_extension", "fracciones.descomposicion_extension")


def _clase(regla: str) -> str:
    if regla in PENDIENTE:
        return "pendiente"
    if regla in FORMULA_EXACTA or regla.startswith(FORMULA):
        return "formula"
    if regla.startswith(PROSA):
        return "prosa"
    return "?"


def _todos():
    casos = [("integrar", {"integrando": f, "var": "x"}) for f in INDEFINIDAS]
    casos += [("integrar", {"integrando": f, "var": "x", "a": a, "b": b}) for f, a, b in DEFINIDAS]
    casos += [("impropia", {"expr": f, "a": a, "b": b}) for f, a, b in IMPROPIAS]
    casos += [("primitiva", {"expr": f, "metodo": m}) for f, m in PRIMITIVAS]
    out = []
    for op, entrada in casos:
        r = C.calcular(C.peticion(op, entrada))
        out += [(f"{op}:{entrada}", p) for p in r.traza.steps]
    return out


@pytest.fixture(scope="module")
def pasos():
    return _todos()


def test_cada_paso_esta_clasificado(pasos):
    sin_clase = sorted({p.rule for _, p in pasos if _clase(p.rule) == "?"})
    assert not sin_clase, f"reglas sin clasificar: {sin_clase}"


def test_todo_paso_formula_lleva_latex(pasos):
    faltan = [(c, p.rule, p.label[:80]) for c, p in pasos
              if _clase(p.rule) == "formula" and not p.latex]
    assert not faltan, faltan[:10]


def test_los_pasos_de_prosa_no_llevan_latex(pasos):
    assert all(not p.latex for _, p in pasos if _clase(p.rule) == "prosa")


def test_katex_acepta_los_latex_de_los_pasos(pasos):
    formulas = sorted({p.latex for _, p in pasos if p.latex})
    assert len(formulas) > 150
    assert katex_errores(formulas) == []


def _a_sympy(tex: str) -> str:
    return _normaliza(tex.replace(r"\frac{\mathrm{d}}{\mathrm{d}", r"\frac{d}{d")
                      .replace(r"\mathrm{d}", "d"))


def test_oraculo_las_igualdades_son_ciertas(pasos):
    sympy = pytest.importorskip("sympy")
    pytest.importorskip("antlr4")
    from sympy.parsing.latex import parse_latex

    nombres = ("x", "y", "u", "t", "k", "C")
    reales = {n: sympy.Symbol(n, real=True) for n in nombres}
    sustituye = {sympy.Symbol("E"): sympy.E, sympy.Symbol("pi"): sympy.pi,
                 **{sympy.Symbol(n): s for n, s in reales.items()}}
    puntos = [{"x": 0.43, "y": 0.71, "u": 0.37, "t": 0.61, "k": 1.3, "C": 0.0},
              {"x": 1.37, "y": 0.29, "u": 1.13, "t": 0.83, "k": 0.7, "C": 0.0}]

    barrow = re.compile(r"^\\left\[(.*)\\right\]_\{(\w+)=(.*)\}\^\{\2=(.*)\}$", re.S)

    def lee(trozo):
        trozo = trozo.strip()
        m = barrow.match(trozo)
        if m:
            # sympy no conoce [F]_{x=a}^{x=b}: se calcula F(b) − F(a) con sympy
            partes = [lee(m.group(i)) for i in (1, 3, 4)]
            if any(x is None for x in partes):
                return None
            F, a, b = partes
            v = reales.get(m.group(2))
            return None if v is None else F.subs(v, b) - F.subs(v, a)
        try:
            s = parse_latex(_a_sympy(trozo)).subs(sustituye)
        except Exception:
            return None
        # un trozo con su propio «=» (u = g, du = g' dx) es una ecuación, no un valor
        if not isinstance(s, sympy.Expr):
            return None
        # F(1), F(x): función sin definir (notación de Barrow), no tiene valor
        from sympy.core.function import AppliedUndef
        if s.atoms(AppliedUndef):
            return None
        # una integral indefinida dentro de otra expresión (k·∫f du, w − ∫v dx) no
        # tiene valor numérico: solo se compara la que está sola (∫f dx = F)
        if s.has(sympy.Integral) and not isinstance(s, sympy.Integral) and any(
                len(l) == 1 for i in s.atoms(sympy.Integral) for l in i.limits):
            return None
        if not {str(v) for v in s.free_symbols} <= set(nombres):
            return None
        return s

    def indefinida(s):
        if isinstance(s, sympy.Integral) and all(len(l) == 1 for l in s.limits):
            return s.function, s.limits[0][0]
        return None

    def valor(s, env):
        if s.has(sympy.Limit):
            # antes de sustituir: x es la variable ligada del límite
            s = s.doit()             # límites calculados por sympy, no por el motor
        s = s.subs({reales[k]: v for k, v in env.items()})
        if s.has(sympy.Integral):
            s = s.evalf(30)          # cuadratura numérica de sympy, no el motor
        return complex(s.evalf(30))

    comprobados = no_comprobables = 0
    falsos: list[str] = []
    primitiva_de: dict[str, str] = {}
    for caso, p in pasos:
        if not p.latex:
            continue
        latex = p.latex
        if p.rule == "impropia.primitiva":
            primitiva_de[caso] = latex.split(r"\;=\;")[1]
        if p.rule == "impropia.valor" and caso in primitiva_de:
            # F(x) es la primitiva del paso anterior del mismo cálculo: con ella
            # sustituida, sympy calcula los límites de Barrow por su cuenta
            # sin espacio delante: la normalización leería «\lim_{…} (» como producto
            latex = latex.replace(r" F\left(x\right)",
                                  r"\left(" + primitiva_de[caso] + r"\right)")
        if r"\;\approx\;" in latex:
            izq, der = latex.split(r"\;\approx\;")
            a = lee(izq)
            der_num = der.split(r"\pm")[0].strip()
            try:
                b = float(der_num)
            except ValueError:
                b = None
            if a is None or b is None:
                no_comprobables += 1
                continue
            comprobados += 1
            va = valor(a, puntos[0])
            if abs(va - b) > 1e-6 * max(1.0, abs(b)):
                falsos.append(f"{caso}: {p.rule}: {p.latex}  ({va} ≠ {b})")
            continue
        trozos = latex.split(r"\;=\;")
        if len(trozos) < 2:
            continue
        leidos = [lee(t) for t in trozos]
        for a, b in zip(leidos, leidos[1:]):
            if a is None or b is None:
                no_comprobables += 1
                continue
            ia, ib = indefinida(a), indefinida(b)
            if ia and ib:
                no_comprobables += 1
                continue
            if ia or ib:
                (f, var), F = (ia, b) if ia else (ib, a)
                a, b = f, sympy.diff(F, var)       # (∫f)' = f, derivando con sympy
            try:
                pares = [(valor(a, env), valor(b, env)) for env in puntos]
            except (TypeError, ValueError) as exc:
                falsos.append(f"{caso}: {p.rule}: sympy no evalúa {p.latex}: {exc}")
                continue
            pares = [(va, vb) for va, vb in pares
                     if all(map(math.isfinite, (va.real, va.imag, vb.real, vb.imag)))]
            if not pares:
                no_comprobables += 1
                continue
            comprobados += 1
            for va, vb in pares:
                if abs(va - vb) > 1e-8 * max(1.0, abs(vb)):
                    falsos.append(f"{caso}: {p.rule}: {p.latex}  ({va} ≠ {vb})")
                    break
    print(f"oráculo de integrales: {comprobados} pares comprobados, "
          f"{no_comprobables} no comprobables")
    assert not falsos, "\n".join(falsos[:10])
    assert comprobados >= 150, (comprobados, no_comprobables)


#: plantillas de regla de E0.1, escritas a mano aquí (no copiadas del módulo): el
#: oráculo no las lee (u, v, f' son nombres, no valores), así que se fijan una a una
PLANTILLAS = [
    ("u'·v + u·v'", r"u' v + u v'"),
    ("(u'·v - u·v')/v^2", r"\frac{u' v - u v'}{v^{2}}"),
    ("a^u·log(a)·u'", r"a^{u} \ln\left(a\right) u'"),
    ("f'(u)·u'", r"f'\left(u\right) u'"),
    ("u·v - ∫v du", r"u v - \int v\,\mathrm{d}u"),
]


@pytest.mark.parametrize("texto,esperado", PLANTILLAS)
def test_plantillas_de_e01(texto, esperado):
    from academic_core.domain.circuits.mathlab import latex_pasos_symbolic as latex_e01

    assert latex_e01.lado(texto) == esperado

