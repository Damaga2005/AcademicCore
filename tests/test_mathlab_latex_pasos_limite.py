# SPDX-License-Identifier: MIT
"""Fase 2, tanda MathLab-B: los pasos de ``limite`` llevan LaTeX donde son fórmulas.

Por la entrada pública (``contract.calcular``) y sobre un corpus fijo (``CORPUS``):

1. **Inventario cerrado** por regla (y tipo de paso: ``limite.ordenes`` es prosa como
   «método» y fórmula como «regla»): «fórmula», «prosa» o «pendiente». Una regla
   sin clasificar hace fallar el test.

   Son **prosa/plantilla a propósito** los pasos de los métodos ``conjugado``,
   ``acotada`` (salvo el resultado) y ``taylor`` (salvo el resultado): su texto es
   una plantilla genérica («(√A − B)(√A + B) = A − B²», cota «M», «o(x³)» fijo) y no
   el cálculo que hizo el motor. Ponerles LaTeX los haría pasar por un desarrollo.
   Es un defecto previo del contenido pedagógico, anotado en el catálogo.
2. Todo paso «fórmula» lleva ``latex``; ningún paso «prosa» lo lleva.
3. **KaTeX real** (node) acepta todos los LaTeX.
4. **Oráculo independiente** (sympy):

   - ``A = B = …``: cada trozo con ``\\lim`` lo calcula sympy (``Limit.doit``), y los
     pares consecutivos tienen que coincidir (también ±∞);
   - ``A \\sim B`` (infinitésimos): sympy comprueba ``lim A/B = 1`` en el punto;
   - ``A \\xrightarrow{x\\to a} 0/0`` (o ∞/∞): sympy calcula por separado el límite
     del numerador y del denominador.

   Límites: solo lo que sympy lee; se cuentan los no comprobables y se exige un
   mínimo de comprobados. Un error de evaluación en algo que sympy leyó hace fallar.

No es validación contra soluciones oficiales (regla 11): gap declarado en el
catálogo ``docs/specs/PASOS-LATEX-COBERTURA.md``.
"""

from __future__ import annotations

import pytest

from academic_core.domain.circuits.mathlab import contrato as C
from tests.test_mathlab_latex_expr import _normaliza, katex_errores

CORPUS = [
    ("sin(x)/x", "0", ""), ("(1-cos(x))/x^2", "0", ""), ("(1+1/x)^x", "oo", ""),
    ("1/x", "0", "+"), ("1/x", "0", "-"), ("(x^2-1)/(x-1)", "1", ""), ("x*ln(x)", "0", "+"),
    ("(e^x-1)/x", "0", ""), ("x^2/e^x", "oo", ""), ("sqrt(x^2+x)-x", "oo", ""),
    ("(3*x^2+1)/(2*x^2-5)", "oo", ""), ("sin(3*x)/sin(2*x)", "0", ""), ("x^x", "0", "+"),
    ("(1+2/x)^(3*x)", "oo", ""), ("x*sin(1/x)", "0", ""), ("(sin(x)-x)/x^3", "0", ""),
    ("(x^3-8)/(x-2)", "2", ""), ("(2*x+1)/(x^2+3)", "oo", ""), ("(x^3+x)/(2*x-1)", "oo", ""),
    ("ln(1+x)/x", "0", ""), ("tan(x)/x", "0", ""), ("(sqrt(x+1)-1)/x", "0", ""),
    ("x^2+3*x", "2", ""), ("ln(x)/x", "oo", ""), ("(1+x)^(1/x)", "0", ""),
    ("1/x - 1/sin(x)", "0", ""), ("x*e^(-x)", "oo", ""), ("(x^2-4)/(x+2)", "-2", ""),
]

FORMULA = ("indeterminacion.", "acotada.resultado", "factorizacion.", "grados.comparacion",
           "infinitesimos.", "numero_e.formula", "numero_e.limite_exponente",
           "numero_e.resultado", "lhopital.", "taylor.resultado", "limite.exp_ln",
           "multivariable.camino", "e01.", "derivada.", "presentacion.")
PROSA = ("objetivo.", "verificacion.", "convencion.", "acotada.", "conjugado.",
         "taylor.deteccion", "taylor.simplificacion", "grados.identificacion",
         "numero_e.indeterminacion", "limite.clasificacion", "limite.indeterminacion",
         "limite.numerico")
#: fórmulas aún sin LaTeX: el término principal y los desarrollos van en un formato
#: interno del motor; las reescrituras del núcleo de límites, sin migrar
PENDIENTE = ("taylor.desarrollos", "limite.principal", "limite.potencias", "limite.por_ln",
             "limite.signo_fijo", "limite.junta_ln", "limite.reescritura", "limite.puiseux",
             "limite.caso", "limite.logaritmo", "limite.dominio", "limite.moivre",
             "limite.stirling", "limite.stirling_resto", "limite.lgamma")


def _clase(p) -> str:
    if p.rule == "limite.ordenes":
        return "prosa" if p.kind == "metodo" else "formula"
    if p.rule in PENDIENTE:
        return "pendiente"
    if p.rule.startswith(FORMULA):
        return "formula"
    if p.rule.startswith(PROSA):
        return "prosa"
    # el paso «método» que abre cada procedimiento: «limite.lhopital», «limite.taylor»…
    if p.rule.startswith("limite.") and p.kind == "metodo":
        return "prosa"
    return "?"


def _todos():
    out = []
    for f, punto, lado in CORPUS:
        entrada = {"expr": f, "var": "x", "punto": punto, **({"lado": lado} if lado else {})}
        r = C.calcular(C.peticion("limite", entrada))
        out += [((f, punto, lado), p) for p in r.traza.steps]
    return out


@pytest.fixture(scope="module")
def pasos():
    return _todos()


def test_cada_paso_esta_clasificado(pasos):
    sin_clase = sorted({(p.rule, p.kind) for _, p in pasos if _clase(p) == "?"})
    assert not sin_clase, f"reglas sin clasificar: {sin_clase}"


def test_todo_paso_formula_lleva_latex(pasos):
    faltan = [(c, p.rule, p.label[:80]) for c, p in pasos
              if _clase(p) == "formula" and not p.latex]
    assert not faltan, faltan[:10]


def test_los_pasos_de_prosa_no_llevan_latex(pasos):
    con = [(c, p.rule) for c, p in pasos if _clase(p) == "prosa" and p.latex]
    assert not con, con[:10]


def test_el_lado_del_limite_se_respeta(pasos):
    # bilateral: sin superíndice; lateral: con el suyo (no se confunde con s = +1)
    for (f, punto, lado), p in pasos:
        if r"\lim_{" not in p.latex or punto.lstrip("+-") == "oo":
            continue
        if lado == "+":
            assert "^{+}}" in p.latex, (f, p.latex)
        elif lado == "-":
            assert "^{-}}" in p.latex, (f, p.latex)
        else:
            assert "^{+}}" not in p.latex and "^{-}}" not in p.latex, (f, p.latex)


def test_katex_acepta_los_latex_de_los_pasos(pasos):
    formulas = sorted({p.latex for _, p in pasos if p.latex})
    assert len(formulas) > 40
    assert katex_errores(formulas) == []


def _a_sympy(tex: str) -> str:
    return _normaliza(tex)


def test_oraculo_limites(pasos):
    sympy = pytest.importorskip("sympy")
    pytest.importorskip("antlr4")
    from sympy.core.function import AppliedUndef
    from sympy.parsing.latex import parse_latex

    x = sympy.Symbol("x", real=True)
    sustituye = {sympy.Symbol("E"): sympy.E, sympy.Symbol("pi"): sympy.pi, sympy.Symbol("x"): x}

    def lee(trozo):
        try:
            s = parse_latex(_a_sympy(trozo.strip())).subs(sustituye)
        except Exception:
            return None
        if not isinstance(s, sympy.Expr) or s.atoms(AppliedUndef):
            return None
        if not {str(v) for v in s.free_symbols} <= {"x"}:
            return None
        return s

    def punto_sympy(punto):
        p = punto.strip()
        return {"oo": sympy.oo, "-oo": -sympy.oo}.get(p, sympy.Rational(p) if p.lstrip("-").isdigit()
                                                      else sympy.sympify(p))

    def lim(e, punto, lado):
        d = {"+": "+", "-": "-"}.get(lado, "+-")
        if punto.lstrip("+-") == "oo":
            d = "-" if not punto.startswith("-") else "+"
        return sympy.limit(e, x, punto_sympy(punto), dir=d)

    def iguales(a, b):
        a, b = sympy.simplify(a.doit()), sympy.simplify(b.doit())
        if a.has(sympy.oo, -sympy.oo, sympy.zoo) or b.has(sympy.oo, -sympy.oo, sympy.zoo):
            return a == b
        # identidad con x libre (reescritura, factorización): se compara en puntos
        # alejados de los del corpus; sin x, un solo valor
        puntos = (0.37, 1.43, 2.71) if (a.free_symbols | b.free_symbols) else (None,)
        for v in puntos:
            va = complex((a if v is None else a.subs(x, v)).evalf(30))
            vb = complex((b if v is None else b.subs(x, v)).evalf(30))
            if abs(va - vb) > 1e-9 * max(1.0, abs(vb)):
                return False
        return True

    comprobados = no_comprobables = 0
    falsos: list[str] = []
    for (f, punto, lado), p in pasos:
        tex = p.latex
        if not tex:
            continue
        try:
            if r"\;\sim\;" in tex:
                for par in tex.split(r";\quad "):
                    a, b = (lee(t) for t in par.split(r"\;\sim\;"))
                    if a is None or b is None:
                        no_comprobables += 1
                        continue
                    comprobados += 1
                    if sympy.simplify(lim(a / b, punto, lado) - 1) != 0:
                        falsos.append(f"{f}: {p.rule}: {par} (lim A/B ≠ 1)")
                continue
            if r"\xrightarrow" in tex:
                e = lee(tex.split(r"\;\xrightarrow")[0])
                if e is None:
                    no_comprobables += 1
                    continue
                num, den = sympy.fraction(sympy.together(e))
                ln, ld = lim(num, punto, lado), lim(den, punto, lado)
                comprobados += 1
                cero = tex.endswith(r"\frac{0}{0}")
                ok = (ln == 0 and ld == 0) if cero else (abs(ln) == sympy.oo and abs(ld) == sympy.oo)
                if not ok:
                    falsos.append(f"{f}: {p.rule}: {tex} (lím num = {ln}, lím den = {ld})")
                continue
            trozos = tex.split(r"\;=\;")
            if len(trozos) < 2:
                continue
            leidos = [lee(t) for t in trozos]
            for a, b in zip(leidos, leidos[1:]):
                if a is None or b is None:
                    no_comprobables += 1
                    continue
                comprobados += 1
                if not iguales(a, b):
                    falsos.append(f"{f}: {p.rule}: {tex}  ({a.doit()} ≠ {b.doit()})")
                    break
        except (TypeError, ValueError, NotImplementedError) as exc:
            falsos.append(f"{f}: {p.rule}: sympy no evalúa {tex}: {exc}")
    print(f"oráculo de límites: {comprobados} comprobados, {no_comprobables} no comprobables")
    assert not falsos, "\n".join(falsos[:10])
    assert comprobados >= 40, (comprobados, no_comprobables)


def test_lado_sin_el_orquestador():
    # un método llamado directamente solo recibe ±1: el izquierdo se conserva y
    # el derecho se escribe bilateral (no se puede distinguir de «sin lado»)
    from academic_core.domain.circuits.mathlab import limites_e_lhopital_taylor
    from academic_core.domain.circuits.mathlab import mvexpr as mx

    izq = limites_e_lhopital_taylor.resolver_lhopital(mx.parse("(e^x-1)/x"), "x", "0", -1)
    der = limites_e_lhopital_taylor.resolver_lhopital(mx.parse("(e^x-1)/x"), "x", "0", 1)
    assert izq is not None and der is not None
    assert all("^{-}}" in p.latex for p in izq.pasos if r"\lim_{" in p.latex)
    assert not any("^{+}}" in p.latex or "^{-}}" in p.latex for p in der.pasos)
