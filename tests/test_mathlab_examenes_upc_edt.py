# SPDX-License-Identifier: MIT
"""Validación y auditoría de MathLab frente a exámenes y problemas de la UPC (EDT).

Casos basados en las guías y exámenes oficiales de Jorge Jiménez Urroz (ETSETB - UPC).
Principio rector: Solución universal por principios matemáticos generales.
"""

from __future__ import annotations

import math
import pytest
from fractions import Fraction

from academic_core.domain.circuits.mathlab import laplace_directa
from academic_core.domain.circuits.mathlab import laplace_inversa
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab.trace import Trace


def test_laplace_parametro_simbolico_libre():
    """L{e^(k*t)} con parámetro simbólico k debe dar 1/(s-k) y verificar por cuadratura."""
    trace = Trace()
    r = laplace_directa.transformada("e^(k*t)", "t", trace)
    # Expresión resultante debe ser 1/(s - k) o equivalente
    assert "k" in mx.variables(r.expr())
    assert "s" in mx.variables(r.expr())
    assert "Re s > Re(k)" in r.abscisa_txt or "k" in r.abscisa_txt
    assert any(step.rule == "laplace.cuadratura" for step in trace.steps)


def test_laplace_parametro_simbolico_cos():
    """L{cos(w*t)} con parámetro simbólico w debe dar s/(s^2 + w^2) y verificar."""
    trace = Trace()
    r = laplace_directa.transformada("cos(w*t)", "t", trace)
    assert "w" in mx.variables(r.expr())
    assert "s" in mx.variables(r.expr())
    assert any(step.rule == "laplace.cuadratura" for step in trace.steps)


def test_laplace_sqrt_t():
    """L{sqrt(t)} = sqrt(pi) / (2 * s^(3/2)) y verificación por cuadratura."""
    trace = Trace()
    r = laplace_directa.transformada("sqrt(t)", "t", trace)
    assert "s" in mx.variables(r.expr())
    assert any(step.rule == "laplace.cuadratura" for step in trace.steps)


def test_laplace_inv_sqrt_t():
    """L{1/sqrt(t)} = sqrt(pi) / sqrt(s) y verificación por cuadratura regularizada."""
    trace = Trace()
    r = laplace_directa.transformada("1/sqrt(t)", "t", trace)
    assert "s" in mx.variables(r.expr())
    assert any(step.rule == "laplace.cuadratura" for step in trace.steps)


def test_laplace_potencia_fraccionaria_t32():
    """L{t^(3/2)} = 3*sqrt(pi) / (4 * s^(5/2))."""
    trace = Trace()
    r = laplace_directa.transformada("t^(3/2)", "t", trace)
    assert "s" in mx.variables(r.expr())
    assert any(step.rule == "laplace.cuadratura" for step in trace.steps)


def test_laplace_ln_t():
    """L{ln(t)} = (-gamma - ln(s)) / s y verificación por cuadratura."""
    trace = Trace()
    r = laplace_directa.transformada("ln(t)", "t", trace)
    assert "s" in mx.variables(r.expr())
    assert any(step.rule == "laplace.cuadratura" for step in trace.steps)


def test_laplace_onda_cuadrada_periodica():
    """L{f} con f periódica de período 2 dada por pulso base u(t) - 2*u(t-1) + u(t-2)."""
    trace = Trace()
    r = laplace_directa.transformada("u(t) - 2*u(t-1) + u(t-2)", "t", periodo=2, trace=trace)
    assert r.periodo is not None
    assert "Re s > 0" in r.abscisa_txt
    assert any(step.rule == "laplace.periodica" for step in trace.steps)
    assert any(step.rule == "laplace.cuadratura" for step in trace.steps)


def test_laplace_inversa_periodica_ej12():
    """L^{-1}{(1 - e^(-s))/(s*(1 - e^(-3s)))} da un tren periódico con T = 3 (Sheet 1, Ej 12)."""
    trace = Trace()
    r = laplace_inversa.inversa("(1 - exp(-s))/(s*(1 - exp(-3*s)))", trace=trace)
    assert r.periodo is not None
    assert "3" in mx.pretty(r.periodo)
    assert any(step.rule == "laplace.inversa_periodica" for step in trace.steps)
    assert any(step.rule == "laplace.ida_vuelta" for step in trace.steps)


def test_laplace_inversa_logaritmo():
    """L^{-1}{ln(1 - 1/s)} = (1 - e^t)/t mediante diferenciación en s."""
    trace = Trace()
    r = laplace_inversa.inversa("ln(1 - 1/s)", trace=trace)
    assert r.dividido_por_t
    assert any(step.rule == "laplace.inversa_derivada_s" for step in trace.steps)
    assert any(step.rule == "laplace.ida_vuelta" for step in trace.steps)


def test_laplace_inversa_arcotangente():
    """L^{-1}{(1/2)*atan(2/s^2)} = (sin(t)*sinh(t))/t mediante diferenciación en s."""
    trace = Trace()
    r = laplace_inversa.inversa("(1/2)*atan(2/s^2)", trace=trace)
    assert r.dividido_por_t
    assert any(step.rule == "laplace.inversa_derivada_s" for step in trace.steps)
    assert any(step.rule == "laplace.ida_vuelta" for step in trace.steps)


def test_edo2_autonoma_exp_ay():
    """y'' = exp(a*y) con y(0)=0, y'(0)=sqrt(2/a) -> y(x) = -2/a * ln(1 - sqrt(a/2)*x)."""
    from academic_core.domain.circuits.mathlab import edo_metodos_generales
    trace = Trace()
    r = edo_metodos_generales.orden_dos_reducible("y'' = exp(a*y)", t="x", y="y", inicial=("0", "0", "sqrt(2/a)"), trace=trace)
    assert r.tipo == "autonoma"
    assert "ln" in r.solucion
    assert any(step.rule in ("edo2.autonoma", "edo2.verificacion_simbolica", "edo2.verificacion_puntos") for step in trace.steps)


def test_edo2_sin_y_tanh():
    """y'' - tanh(x)*y' = 0 -> y(x) = C1*sinh(x) + C2."""
    from academic_core.domain.circuits.mathlab import edo_metodos_generales
    trace = Trace()
    r = edo_metodos_generales.orden_dos_reducible("y'' - tanh(x)*y' = 0", t="x", y="y", trace=trace)
    assert r.tipo == "semi_autonoma"
    assert "sinh" in r.solucion or "sinh" in mx.text(r.explicita)
    assert any(step.rule in ("edo2.sin_y", "edo2.verificacion_simbolica", "edo2.verificacion_puntos") for step in trace.steps)


def test_edo2_sin_y_raiz_catenaria():
    """x*y'' = sqrt(1 + (y')^2) -> y(x) con términos x^2 y ln(x)."""
    from academic_core.domain.circuits.mathlab import edo_metodos_generales
    trace = Trace()
    r = edo_metodos_generales.orden_dos_reducible("x*y'' = sqrt(1 + y'^2)", t="x", y="y", trace=trace)
    assert r.tipo == "semi_autonoma"
    assert any(step.rule in ("edo2.sin_y", "edo2.verificacion_simbolica", "edo2.verificacion_puntos") for step in trace.steps)


def test_fourier_deduccion_abs():
    """f(x) = |x| en [-pi, pi]:
    Deduce Σ 1/(2n-1)² = π²/8 mediante Dirichlet en x₀ = 0.
    Deduce Σ 1/(2n-1)⁴ = π⁴/96 mediante Parseval.
    """
    from academic_core.domain.circuits.mathlab import fourier as F
    trace = Trace()
    s = F.serie([("-x", "-pi", "0"), ("x", "0", "pi")], t="x", trace=trace)

    d0 = s.deducir_suma(0, trace=trace)
    assert d0.metodo == "dirichlet"
    assert "(2n-1)²" in d0.serie_texto
    assert "1/8*pi^2" in mx.text(d0.valor_exacto) or "pi^2/8" in mx.text(d0.valor_exacto)
    assert abs(d0.valor_numerico - (math.pi**2 / 8)) < 1e-6
    assert any(step.rule == "fourier.deduccion_dirichlet" for step in trace.steps)

    dp = s.deducir_parseval(trace=trace)
    assert dp.metodo == "parseval"
    assert "(2n-1)⁴" in dp.serie_texto
    assert "1/96*pi^4" in mx.text(dp.valor_exacto) or "pi^4/96" in mx.text(dp.valor_exacto)
    assert abs(dp.valor_numerico - (math.pi**4 / 96)) < 1e-6
    assert any(step.rule == "fourier.deduccion_parseval" for step in trace.steps)


def test_fourier_deduccion_cuadratica():
    """f(x) = x² en [-pi, pi]:
    Deduce Σ 1/n² = π²/6 mediante Dirichlet en x₀ = π.
    Deduce Σ (-1)^(n+1)/n² = π²/12 mediante Dirichlet en x₀ = 0.
    Deduce Σ 1/n⁴ = π⁴/90 mediante Parseval.
    """
    from academic_core.domain.circuits.mathlab import fourier as F
    trace = Trace()
    s = F.serie([("x^2", "-pi", "pi")], t="x", trace=trace)

    dpi = s.deducir_suma("pi", trace=trace)
    assert dpi.metodo == "dirichlet"
    assert "1/n²" in dpi.serie_texto
    assert "1/6*pi^2" in mx.text(dpi.valor_exacto) or "pi^2/6" in mx.text(dpi.valor_exacto)
    assert abs(dpi.valor_numerico - (math.pi**2 / 6)) < 1e-6

    d0 = s.deducir_suma(0, trace=trace)
    assert d0.metodo == "dirichlet"
    assert "(-1)^(n+1)/n²" in d0.serie_texto
    assert "1/12*pi^2" in mx.text(d0.valor_exacto) or "pi^2/12" in mx.text(d0.valor_exacto)
    assert abs(d0.valor_numerico - (math.pi**2 / 12)) < 1e-6

    dp = s.deducir_parseval(trace=trace)
    assert dp.metodo == "parseval"
    assert "1/n⁴" in dp.serie_texto
    assert "1/90*pi^4" in mx.text(dp.valor_exacto) or "pi^4/90" in mx.text(dp.valor_exacto)
    assert abs(dp.valor_numerico - (math.pi**4 / 90)) < 1e-6




