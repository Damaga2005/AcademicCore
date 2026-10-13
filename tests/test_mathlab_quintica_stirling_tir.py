# SPDX-License-Identifier: MIT
"""Tres fronteras cerradas el 2026-10-13 (y una que se confirma como rechazo correcto).

1. Quínticas resolubles: la fórmula por radicales con resolventes de Lagrange.
   Oráculo independiente: ``sympy...galois_group`` decide la resolubilidad y
   ``numpy.roots`` da las raíces.
2. Stirling con expresiones polinómicas en ln(k!), como (ln n!)². Oráculo:
   ``sympy.limit`` donde lo resuelve y el término evaluado con mpmath.loggamma.
3. TIR: sin cambio de signo en los flujos se niega (es lo correcto); con cambio de
   signo y TIR > 1000 % o con dos TIR, ahora se encuentran.
"""

from __future__ import annotations

from fractions import Fraction

import pytest

from academic_core.domain.engineering.mathlab import contract as C
from academic_core.domain.engineering.mathlab import finanzas as FI
from academic_core.domain.engineering.mathlab import galois as GA
from academic_core.domain.engineering.mathlab import quintica as QU
from academic_core.domain.engineering.mathlab import stirling as ST
from academic_core.domain.engineering.mathlab import verify as V
from academic_core.errors import UnsupportedError, ValidationError

# (coeficientes ascendentes, resoluble)
QUINTICOS = [
    ([12, -5, 0, 0, 0, 1], True),          # x⁵ − 5x + 12, D₅
    ([12, 15, 0, 0, 0, 1], True),          # x⁵ + 15x + 12, F₂₀
    ([-2, 0, 0, 0, 0, 1], True),           # x⁵ − 2, F₂₀
    ([1, 3, -3, -4, 1, 1], True),          # 2cos(2πk/11), C₅
    ([-1, -1, 0, 0, 0, 1], False),         # x⁵ − x − 1, S₅
    ([16, 20, 0, 0, 0, 1], False),         # x⁵ + 20x + 16, A₅
    ([Fraction(1, 2), 3, 0, 1, 1, 2], False),
    ([-2, 0, 0, 0, 10, 1], False),
]


@pytest.mark.parametrize("coefs, resoluble", QUINTICOS)
def test_resolubilidad_contra_sympy(coefs, resoluble):
    sp = pytest.importorskip("sympy")
    from sympy.polys.numberfields.galoisgroups import galois_group

    x = sp.symbols("x")
    P = sp.Poly(sum(sp.Rational(Fraction(c).numerator, Fraction(c).denominator) * x ** k
                    for k, c in enumerate(coefs)), x)
    G, _ = galois_group(P, by_name=True)
    oraculo = G.name in ("C5", "D5", "M20")
    assert oraculo == resoluble
    assert QU.resolver(coefs).resoluble is resoluble


@pytest.mark.parametrize("coefs", [c for c, r in QUINTICOS if r])
def test_la_formula_da_las_raices_contra_numpy(coefs):
    np = pytest.importorskip("numpy")
    r = QU.resolver(coefs)
    assert r.residuo < 1e-40
    ref = sorted(np.roots([float(Fraction(c)) for c in reversed(coefs)]),
                 key=lambda z: (round(z.real, 6), round(z.imag, 6)))
    mias = sorted(r.raices, key=lambda z: (round(z.real, 6), round(z.imag, 6)))
    assert all(abs(a - b) < 1e-9 for a, b in zip(ref, mias))


def test_formula_no_monica_y_con_termino_x4():
    # 3·p(x − 1) con p = x⁵ − 5x + 12 (D₅): coeficiente principal 3 y a₄ ≠ 0
    sp = pytest.importorskip("sympy")
    x = sp.symbols("x")
    q = sp.Poly(sp.expand(3 * ((x - 1) ** 5 - 5 * (x - 1) + 12)), x)
    coefs = [int(c) for c in reversed(q.all_coeffs())]
    r = QU.resolver(coefs)
    assert r.resoluble is True and r.residuo < 1e-40


def test_desplazamiento_x4():
    # q(x) = p(x − 1) con p = x⁵ + 15x + 12 (F₂₀): misma resolubilidad, raíces desplazadas
    sp = pytest.importorskip("sympy")
    x = sp.symbols("x")
    q = sp.Poly(sp.expand((x - 1) ** 5 + 15 * (x - 1) + 12), x)
    coefs = [int(c) for c in reversed(q.all_coeffs())]
    r = QU.resolver(coefs)
    assert r.resoluble and r.residuo < 1e-40 and r.desplazamiento == Fraction(1)


def test_reducible_se_detecta():
    r = QU.resolver([-2, 0, 1, -2, 0, 1])        # (x² + 1)(x³ − 2)
    assert r.resoluble is None and "reducible" in r.texto()


def test_coherente_con_dedekind():
    # lo que Dedekind prueba no resoluble, la resolvente también lo dice
    for coefs, _ in QUINTICOS:
        cert = GA.certifica([Fraction(c) for c in coefs])
        if cert.resoluble is False:
            assert QU.resolver(coefs).resoluble is False


def test_calculadora_quintica():
    r = C.calcular(C.peticion("quintica", "x^5-5*x+12"))
    assert r.ok and r.sello.verdict == V.VERIFIED and "resoluble" in r.exacto
    r = C.calcular(C.peticion("quintica", "x^5-x-1"))
    assert "NO existe fórmula" in r.exacto
    with pytest.raises(ValidationError, match="grado 3"):
        C.calcular(C.peticion("quintica", "x^3-2"))


def test_resolver_ecuacion_lleva_la_formula_en_la_traza():
    r = C.calcular(C.peticion("resolver", "x^5-5*x+12=0"))
    assert "quintica" in r.traza.to_text()


# ---------------------------------------------------------------------------
# Stirling polinómico en ln(k!)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("expr, valor", [
    ("ln(n!)^2 - n", "+∞"),
    ("ln(n!)^2 - (n*ln(n))^2", "−∞"),
    ("ln((2*n)!)*ln(n!) - 2*ln(n!)^2", "+∞"),
    ("(ln(n!) - n*ln(n) + n)^2/ln(n)^2", "1/4"),
    ("ln(n!)^2/(n*ln(n))^2", "1"),
    ("(ln(n!) - n*ln(n))^2/n^2", "1"),
])
def test_stirling_polinomico(expr, valor):
    r = ST.limite(expr)
    assert r.valor.texto == valor
    ok, _ = ST.comprueba(expr, r.valor)
    assert ok


@pytest.mark.parametrize("expr", ["ln(n!)^2 - n", "ln(n!)^2/(n*ln(n))^2"])
def test_stirling_polinomico_contra_sympy(expr):
    sp = pytest.importorskip("sympy")
    n = sp.symbols("n", positive=True, integer=True)
    s = sp.sympify(expr.replace("ln", "log").replace("n!", "factorial(n)"), locals={"n": n})
    oraculo = sp.limit(s, n, sp.oo)
    r = ST.limite(expr)
    assert str(oraculo) == {"+∞": "oo", "−∞": "-oo"}.get(r.valor.texto, r.valor.texto)


def test_stirling_calculadora_verificada():
    r = C.calcular(C.peticion("limite", {"expr": "(ln(n!) - n*ln(n) + n)^2/ln(n)^2",
                                         "punto": "oo"}))
    assert r.exacto == "1/4" and r.sello.verdict == V.VERIFIED


def test_stirling_lo_no_polinomico_se_sigue_negando():
    for e in ("sqrt(ln(n!)) - n", "ln(n! + 1) - n", "n! - n"):
        with pytest.raises(ST.NoAplica):
            ST.limite(e)


# ---------------------------------------------------------------------------
# TIR
# ---------------------------------------------------------------------------


def test_tir_sin_cambio_de_signo_se_niega_con_motivo():
    # rechazo correcto: VAN(r) tiene el signo de los flujos para todo r > −1
    with pytest.raises(UnsupportedError, match="no existe TIR"):
        FI.tir([100, 200, 300])
    with pytest.raises(UnsupportedError, match="no existe TIR"):
        FI.tir([-5, -1])


def test_tir_por_encima_del_1000_por_ciento():
    # antes: «no hay TIR que encerrar» con TIR = 9900 %
    assert abs(FI.tir([-1, 100])["TIR"] - 99) < 1e-9


def test_tir_dos_soluciones():
    # −1 + 5u − 6u² = 0, u = 1/(1+r): r = 1 y r = 2
    r = FI.tir([-1, 5, -6])
    assert [round(x, 9) for x in r["todas"]] == [1.0, 2.0]


def test_tir_sin_raiz_real_con_cambios_de_signo():
    # −1 + 2u − 2u² no tiene raíces reales
    with pytest.raises(UnsupportedError):
        FI.tir([-1, 2, -2])


def test_tir_regresion():
    r = FI.tir([-1000, 500, 500, 500])
    assert abs(r["TIR"] - 0.2337519285) < 1e-9 and "todas" not in r


# ---------------------------------------------------------------------------
# T-18: «integrar» tiene el mismo integrador racional que «primitiva»
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("integrando", ["1/(1+u^4)^2", "1/(u^2+1)^3", "1/(u^4+u^2+1)"])
def test_integrar_racional_cuartico_exacto(integrando):
    # antes: ∫du/(1 + u⁴)² salía «solo numérico» sin forma en «integrar»
    r = C.calcular(C.peticion("integrar", {"integrando": integrando, "var": "u"}))
    assert r.sello.verdict == V.VERIFIED and r.exacto is not None
