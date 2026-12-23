# SPDX-License-Identifier: MIT
"""Tests del paso a paso en LaTeX/KaTeX y de exactitud de las optimizaciones del motor."""

from __future__ import annotations

import random
from decimal import Decimal
from fractions import Fraction

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import etapas, latex_pasos as LP, solver
from academic_core.domain.circuits.circuits.tramos_fet import calc_regiones_fet
from academic_core.domain.circuits.math.trig import (
    decimal_cos,
    decimal_pi,
    decimal_sin,
    make_context,
)
from academic_core.domain.circuits.mna.linear import (
    LinearSolveStatus,
    solve_exact,
    solve_exact_denso,
)
from academic_core.domain.circuits.pasos_comunes import a_comunes
from academic_core.domain.circuits.units import parse_quantity as q


def test_expresion_y_numero_a_latex():
    assert LP.numero_a_latex(Fraction(3, 4)) == r"\frac{3}{4}"
    assert LP.numero_a_latex(Fraction(-5, 2)) == r"-\frac{5}{2}"
    assert r"10^{15}" in LP.numero_a_latex(Decimal("3.55e15"))

    tex = LP.expresion_a_latex("f_T = g_m / (2π(C_pi + C_mu)) >= 1.5e6 Hz")
    assert r"f_{T}" in tex
    assert r"\frac{g_{m}}{2\pi(C_{\pi} + C_{\mu})}" in tex
    assert r"\ge" in tex
    assert r"10^{6}" in tex

    # Fracción algebraica directa sin paréntesis y protección de unidades (rad/s)
    assert r"\frac{I_{C}}{V_{T}}" in LP.expresion_a_latex("g_m = I_C/V_T")
    assert "rad/s" in LP.expresion_a_latex("ω = 100 rad/s")

    # Alineación automática de varias ecuaciones separadas por ';'
    al = LP.alinear_ecuaciones_latex("g_m = I_C/V_T; r_pi = β/g_m")
    assert r"\begin{aligned}" in al and "&=" in al and r"\\" in al

    tex2 = LP.expresion_a_latex("R_th = R_1 ∥ R_2 = 4.7 kohm; V_BE = 0.7 V ∠ -90°")
    assert r"R_{\text{th}}" in tex2
    assert r"\parallel" in tex2
    assert r"\text{k}\Omega" in tex2
    assert r"\angle" in tex2
    assert r"^\circ" in tex2


def test_resultado_y_traza_a_markdown_latex_y_katex():
    res = etapas.calc_bjt_modelos(
        ic="2 mA", beta="100", vt="25 mV", va="100 V",
        rb="50 ohm", cpi="10 pF", cmu="2 pF",
    )
    md = res.a_markdown_latex()
    assert "$$" in md
    assert r"\boxed{" in md
    assert "### Paso 1" in md
    assert r"\pi" in md
    assert "VERIFICADO" in md

    doc_tex = res.a_latex()
    assert r"\begin{enumerate}" in doc_tex
    assert r"\boxed{" in doc_tex
    assert r"\[" in doc_tex

    # Integración con pasos_comunes y KaTeX (ui/latex_view.py)
    comunes = a_comunes(res.traza.pasos)
    assert len(comunes) == len(res.traza.pasos)
    assert all(s.latex for s in comunes)

    # También con traza y método a_markdown_latex/a_latex de InformeDC
    c = Circuit(name="Divisor LaTeX")
    c.add(Component("V1", "V", q("10 V"), {"+": "n1", "-": "0"}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "n1", "2": "n2"}))
    c.add(Component("R2", "R", q("1 kohm"), {"1": "n2", "2": "0"}))
    inf = solver.resolver_dc(c)
    comunes_dc = a_comunes(inf.traza.pasos)
    assert len(comunes_dc) >= 2
    assert any(s.latex for s in comunes_dc)
    assert "$$" in inf.traza.a_markdown_latex(titulo="Divisor")
    inf_md = inf.a_markdown_latex()
    assert r"\boxed{" in inf_md and "Tensiones nodales" in inf_md
    assert r"\begin{enumerate}" in inf.a_latex()

    # Y con tramos_fet
    rf = calc_regiones_fet("MOSFET", "10 V", "3 V", "2 kohm", "0 ohm", "0.5e-3", "1 V")
    assert "$$" in rf.a_markdown_latex()


def test_solve_exact_entero_identico_bit_a_bit_al_denso():
    rng = random.Random(20261217)
    for n in (3, 6, 10, 15):
        for _ in range(15):
            # Matriz dispersa con denominadores racionales variados
            A = [[Fraction(0)] * n for _ in range(n)]
            for i in range(n):
                A[i][i] = Fraction(rng.randint(1, 9), rng.choice((1, 2, 3, 5, 7)))
                for _k in range(min(3, n - 1)):
                    j = rng.randrange(n)
                    if j != i:
                        A[i][j] = Fraction(rng.randint(-5, 5), rng.choice((1, 2, 4, 10)))
            b = [Fraction(rng.randint(-7, 7), rng.choice((1, 3, 5))) for _ in range(n)]
            o_sp = solve_exact(A, b)
            o_dn = solve_exact_denso(A, b)
            assert o_sp.status == o_dn.status
            assert o_sp.rank == o_dn.rank
            assert o_sp.solution == o_dn.solution

    # Caso singular y caso inconsistente
    A_sing = [[Fraction(1), Fraction(2)], [Fraction(2), Fraction(4)]]
    assert solve_exact(A_sing, [Fraction(3), Fraction(6)]).status == LinearSolveStatus.SINGULAR
    assert solve_exact(A_sing, [Fraction(3), Fraction(7)]).status == LinearSolveStatus.INCONSISTENT


def test_trig_cuadrante_exacto_contra_mpmath():
    mpmath = pytest.importorskip("mpmath")
    ctx = make_context()
    pi = decimal_pi(ctx)
    angulos = [
        Decimal("0"),
        Decimal("0.3"),
        Decimal("-0.7853981633974483"),
        Decimal("1.2"),
        Decimal("2.5"),
        Decimal("-3.14"),
        Decimal("4.8"),
        Decimal("-5.9"),
        Decimal("123.456789"),
        Decimal("-9876.54321"),
        pi / Decimal(2),
        pi,
        Decimal(3) * pi / Decimal(2),
    ]
    with mpmath.workdps(70):
        for x in angulos:
            s_own = decimal_sin(x, ctx)
            c_own = decimal_cos(x, ctx)
            xm = mpmath.mpf(str(x))
            s_ref = mpmath.sin(xm)
            c_ref = mpmath.cos(xm)
            assert abs(mpmath.mpf(str(s_own)) - s_ref) < mpmath.mpf("1e-48"), f"sin({x})"
            assert abs(mpmath.mpf(str(c_own)) - c_ref) < mpmath.mpf("1e-48"), f"cos({x})"
            # Identidad pitagórica sin^2 + cos^2 = 1 a 48 cifras
            ident = ctx.add(ctx.multiply(s_own, s_own), ctx.multiply(c_own, c_own))
            assert abs(ident - Decimal(1)) < Decimal("1e-48")

        # Contraste de decimal_atan2 (doble reducción de ángulo medio) en los 4 cuadrantes
        from academic_core.domain.circuits.math.trig import decimal_atan2, decimal_sincos
        for y, xv in ((Decimal("1"), Decimal("1")), (Decimal("3.7"), Decimal("-0.9")),
                      (Decimal("-2.5"), Decimal("-4.1")), (Decimal("-0.3"), Decimal("2.2"))):
            got = decimal_atan2(y, xv, ctx)
            ref = mpmath.atan2(mpmath.mpf(str(y)), mpmath.mpf(str(xv)))
            assert abs(mpmath.mpf(str(got)) - ref) < mpmath.mpf("1e-48")
        for x in (Decimal("0.4"), Decimal("2.1"), Decimal("-3.9"), Decimal("100.5")):
            s_sc, c_sc = decimal_sincos(x, ctx)
            assert s_sc == decimal_sin(x, ctx)
            assert c_sc == decimal_cos(x, ctx)


def test_latex_matrices_fasores_transferencia_salidas_y_tutor():
    from academic_core.domain.circuits.circuits.salidas import informe_practica, render_informe
    from academic_core.domain.circuits.math.decimal_complex import DecimalComplex as DC
    from academic_core.domain.circuits.tutor.explicable import desde_informe_dc
    from academic_core.domain.circuits.tutor.niveles import explica_latex
    from academic_core.ui.latex_view import pasos_html

    # Complejos (rectangular y polar), polinomios, H(s) y sistema matricial MNA
    z = DC(Decimal("3"), Decimal("4"))
    assert LP.complejo_a_latex(z) == "3 + j4"
    polar = LP.complejo_a_latex(z, modo="polar")
    assert r"\angle" in polar and "5" in polar
    hs = LP.funcion_transferencia_a_latex([10], [1, 3, 2, 0])
    assert hs == r"H(s) = \frac{10}{s^{3} + 3s^{2} + 2s}"
    mat = LP.matriz_sistema_a_latex([[Fraction(1, 2), Fraction(-1, 2)], [Fraction(-1, 2), Fraction(1)]], ["V_1", "V_2"], [10, 0])
    assert r"\begin{bmatrix}" in mat and r"\frac{1}{2}" in mat

    # Informe de práctica con traza LaTeX en MD, HTML y LaTeX
    c = Circuit(name="Divisor Informe")
    c.add(Component("V1", "V", q("10 V"), {"+": "n1", "-": "0"}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "n1", "2": "n2"}))
    c.add(Component("R2", "R", q("1 kohm"), {"1": "n2", "2": "0"}))
    inf = solver.resolver_dc(c)
    doc = informe_practica(c, enunciado="Divisor resistivo", traza=inf)
    md_out = render_informe(doc, "md")
    tex_out = render_informe(doc, "latex")
    assert "Desarrollo paso a paso" in md_out
    assert r"\[" in tex_out or "$$" in tex_out or "equation" in tex_out

    # Tutor en LaTeX (los 5 niveles) + render KaTeX (pasos_html)
    exp = desde_informe_dc(inf)
    for nivel in ("frase", "resumen", "pasos", "detallado", "demostracion"):
        out = explica_latex(exp, nivel)
        assert "$$" in out
    html_katex = pasos_html(a_comunes(inf.traza.pasos))
    assert "data-tex=" in html_katex

    # AC fasorial y transitorio en Markdown + LaTeX
    from academic_core.domain.circuits.ac.solver import solve_ac
    from academic_core.domain.circuits.mna.transient import TransientConfig, solve_transient
    c_rc = Circuit(name="RC AC/Tran")
    c_rc.add(Component("V1", "V", q("5 V"), {"+": "in", "-": "0"}))
    c_rc.add(Component("R1", "R", q("1 kohm"), {"1": "in", "2": "out"}))
    c_rc.add(Component("C1", "C", q("1 uF"), {"1": "out", "2": "0"}))
    ac_md = LP.fasorial_a_markdown_latex(solve_ac(c_rc, q("1 kHz")))
    assert r"\angle" in ac_md and r"\boxed{" in ac_md
    cfg = TransientConfig(
        method="BE", tstop=Decimal("1e-3"), h_init=Decimal("1e-4"),
        h_min=Decimal("1e-9"), h_max=Decimal("1e-4"),
        reltol=Decimal("1e-4"), abstol=Decimal("1e-9"), adaptive=False,
    )
    tran_md = LP.transitorio_a_markdown_latex(solve_transient(c_rc, cfg))
    assert r"\boxed{" in tran_md and "Evolución nodal" in tran_md


def test_latex_editorial_funciones_anidadas_y_documento_completo():
    """Verifica funciones matemáticas, fracciones anidadas balanceadas, delimitadores
    autoajustables, etiquetas de fase en español y compilado LaTeX autónomo."""
    from academic_core.domain.circuits.circuits import latex_pasos as LP

    # Funciones matemáticas estándar y griegas ASCII
    f_trig = LP.expresion_a_latex("V(t) = V_m * sin(omega * t + phi) + exp(-t/tau)")
    assert r"\sin(" in f_trig and r"\exp\left(" in f_trig
    assert r"\omega" in f_trig and r"\phi" in f_trig and r"\tau" in f_trig
    f_log = LP.expresion_a_latex("G_dB = 20 * log10(abs(H_0)) + ln(x)")
    assert r"\log_{10}(" in f_log and r"\left|H_{0}\right|" in f_log and r"\ln(" in f_log

    # Fracciones balanceadas anidadas y delimitadores autoajustables \left(...\right)
    frac_anid = LP.expresion_a_latex("H = (R_2 + s*L)/(R_1 + (R_2 + s*L))")
    assert r"\frac{" in frac_anid
    par_auto = LP.expresion_a_latex("V_out = V_in * (R_2/(R_1 + R_2))")
    assert r"\left(" in par_auto and r"\right)" in par_auto and r"\frac{" in par_auto

    # Etiquetas de fase en español y documento LaTeX autónomo
    assert LP.FASE_ES["CLASSIFY"] == "Clasificación"
    assert LP.FASE_ES["VERIFY"] == "Verificación"

    c = Circuit(name="Divisor LaTeX")
    c.add(Component("V1", "V", q("12 V"), {"+": "n1", "-": "0"}))
    c.add(Component("R1", "R", q("2 kohm"), {"1": "n1", "2": "n2"}))
    c.add(Component("R2", "R", q("4 kohm"), {"1": "n2", "2": "0"}))
    inf = solver.resolver_dc(c)
    doc_tex = LP.documento_latex_completo(inf, titulo="Resolución del divisor")
    assert r"\documentclass" in doc_tex
    assert r"\begin{document}" in doc_tex
    assert r"\end{document}" in doc_tex
    assert r"\boxed{" in doc_tex
    assert "Clasificación" in doc_tex or "Resolución" in doc_tex


def test_validar_latex_casos_complejos_y_trazas_mathlab():
    """Audita el validador LaTeX en expresiones difíciles y en trazas paso a paso de MathLab."""
    from academic_core.domain.circuits.circuits import latex_pasos as LP
    from academic_core.domain.circuits.mathlab import algebra_lineal as AL
    from academic_core.domain.circuits.mathlab import autovalores_exactos as AV
    from academic_core.domain.circuits.mathlab import derive_mv as DMV
    from academic_core.domain.circuits.mathlab import mvexpr as mx
    from academic_core.domain.circuits.mathlab.trace import Trace

    # Casos críticos de llaves anidadas, raíces en denominador, porcentajes y símbolos MathLab
    casos = [
        ("BV_CEO = BV_CBO / beta^(1/n)", r"\frac{BV_{\text{CBO}}}{\beta^{1/n}}"),
        ("P_max(T_a) = (T_j,max - T_a) / theta_ja", r"\frac{T_{\text{j,max}} - T_{a}}{\theta_{\text{ja}}}"),
        ("v_p = c / sqrt(eps_eff)", r"\frac{c}{\sqrt{eps_{\text{eff}}}}"),
        ("R_th = 4.7 kohm ± 5%", r"5\%"),
        ("Z_in = R_1 || (R_2 + 1/(j*omega*C))", r"\parallel"),
        ("x̂ = (AᵀA)⁻¹Aᵀb", r"\hat{x}"),
        ("∫ (2x + 3)/(x² + 3x + 2) dx = ln|x + 1| + C", r"\int"),
    ]
    for entrada, fragmento in casos:
        tex = LP.expresion_a_latex(entrada)
        assert fragmento in tex, f"Esperado {fragmento!r} en {tex!r}"
        assert LP.validar_latex(tex) == [], f"LaTeX inválido para {entrada!r}: {tex!r}"

    # Trazas paso a paso de MathLab con render LaTeX y validación sintáctica
    M3 = [[Fraction(4), Fraction(1), Fraction(0)], [Fraction(1), Fraction(4), Fraction(0)], [Fraction(0), Fraction(0), Fraction(2)]]
    M_svd = [[Fraction(2), Fraction(1), Fraction(0)], [Fraction(1), Fraction(2), Fraction(0)], [Fraction(0), Fraction(0), Fraction(5)]]
    for nombre, fn in (
        ("charpoly", lambda t: AV.polinomio_caracteristico(M3, t)),
        ("cramer", lambda t: AL.cramer(M3, [Fraction(1), Fraction(2), Fraction(3)], t)),
        ("svd", lambda t: AL.svd_completa(M_svd, t)),
        ("derivada", lambda t: DMV.differentiate(mx.parse("sin(x^2 + 1) * exp(3*x)"), "x", t)),
    ):
        tr = Trace()
        fn(tr)
        assert len(tr.steps) > 0, f"{nombre} sin pasos"
        for s in tr.steps:
            tex = s.latex_auto()
            if tex:
                assert LP.validar_latex(tex) == [], f"{nombre} paso {s.index}: {tex!r}"
        assert "$$" in tr.a_markdown_latex(titulo=nombre)
        doc = tr.documento_latex(titulo=nombre)
        assert r"\documentclass" in doc and r"\begin{enumerate}" in doc


def test_guia_estudiante_completa_circuits_y_mathlab():
    """Verifica que la hoja completa de estudio/examen incluye datos, fórmula, pasos LaTeX,
    caja \\boxed, comprobación independiente, hipótesis/límites y errores típicos en ambos motores."""
    from academic_core.domain.circuits.circuits import latex_pasos as LP
    from academic_core.domain.circuits.circuits.tramos_fet import calc_regiones_fet
    from academic_core.domain.circuits.mathlab import algebra_lineal as AL
    from academic_core.domain.circuits.mathlab.trace import Trace

    # 1. Circuits DC (InformeDC)
    c = Circuit(name="Divisor Examen")
    c.add(Component("V1", "V", q("12 V"), {"+": "n1", "-": "0"}))
    c.add(Component("R1", "R", q("2 kohm"), {"1": "n1", "2": "n2"}))
    c.add(Component("R2", "R", q("4 kohm"), {"1": "n2", "2": "0"}))
    inf = solver.resolver_dc(c)
    guia_dc = LP.guia_estudiante_markdown_latex(
        inf,
        titulo="Problema 1 — Divisor resistivo",
        enunciado="Calcular la tensión en n2 y comprobar el balance de potencias.",
        datos={"V_1": "12 V", "R_1": "2 kohm", "R_2": "4 kohm"},
    )
    assert "1. Datos de partida" in guia_dc
    assert "Comprobación («¿Cómo sé que está bien?»)" in guia_dc
    assert "Errores típicos a evitar en examen" in guia_dc
    assert r"\boxed{" in guia_dc

    guia_tex = LP.guia_estudiante_latex_doc(inf, titulo="Problema 1", enunciado="Calcular n2.")
    assert r"\documentclass" in guia_tex and r"\begin{itemize}" in guia_tex

    # 2. Circuits calculadora con sello + hipótesis (MOSFET)
    res_fet = calc_regiones_fet("mosfet", "10 V", "3 V", "1 kohm", "500 ohm", "0.001", "1 V")
    guia_fet = LP.guia_estudiante_markdown_latex(res_fet, enunciado="Determinar la región del NMOS.")
    assert "Comprobación («¿Cómo sé que está bien?»)" in guia_fet
    assert "Verificación independiente" in guia_fet
    assert "desigualdad de consistencia" in guia_fet
    assert r"\boxed{" in guia_fet

    # 3. MathLab Trace (hoja de examen completa)
    M3 = [[Fraction(4), Fraction(1), Fraction(0)], [Fraction(1), Fraction(4), Fraction(0)], [Fraction(0), Fraction(0), Fraction(2)]]
    tr = Trace()
    sol = AL.cramer(M3, [Fraction(1), Fraction(2), Fraction(3)], tr)
    guia_ml = tr.guia_estudiante_markdown_latex(
        titulo="Sistema 3x3 por Cramer",
        enunciado="Resolver A·x = b exactamente.",
        resultado="x = " + str(sol),
    )
    assert "Desarrollo paso a paso" in guia_ml
    assert "Resultado final" in guia_ml and r"\boxed{" in guia_ml
    assert "Comprobación («¿Cómo sé que está bien?»)" in guia_ml
    assert "Errores típicos a evitar en examen" in guia_ml

    # 4. Métodos directos en Resultado e InformeDC
    assert r"\boxed{" in inf.guia_estudiante(enunciado="Divisor resistivo")
    assert r"\documentclass" in inf.guia_estudiante_latex(enunciado="Divisor resistivo")
    assert r"\boxed{" in res_fet.guia_estudiante(enunciado="Región NMOS")
    assert r"\documentclass" in res_fet.guia_estudiante_latex(enunciado="Región NMOS")
