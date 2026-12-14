# SPDX-License-Identifier: MIT
"""Batería de Certificación Oficial de Cálculo (Análisis Matemático) — UPC (2015–2022).

Este banco de pruebas valida rigurosamente las 16 capacidades examinadas en los exámenes y
problemas resueltos oficiales de la UPC (ETSETB / FIB / ETSEIAT), garantizando el cumplimiento
estricto de la doctrina AGENTS.md (Evidence Before Claims, oráculos duales independientes
y políticas fail-closed ante singularidades).
"""

from __future__ import annotations

import math
from fractions import Fraction
import pytest

from academic_core.domain.circuits.mathlab import algebra_lineal as AL
from academic_core.domain.circuits.mathlab import calculo_extra as CE
from academic_core.domain.circuits.mathlab import complejos_lugares
from academic_core.domain.circuits.mathlab import geometria_local_rn as DF
from academic_core.domain.circuits.mathlab import impropia_convergencia_valor
from academic_core.domain.circuits.mathlab import impropia_parametro
from academic_core.domain.circuits.mathlab import integracion_leibniz
from academic_core.domain.circuits.mathlab import limites_motor
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab import convergencia_base
from academic_core.domain.circuits.mathlab import convergencia_potencias
from academic_core.domain.circuits.mathlab import suma_series
from academic_core.domain.circuits.mathlab.trace import Trace


# ===========================================================================
# 1. GAP C1: Regla de Leibniz e Integrales Compuestas (Exámenes 2016, 2017, 2020)
# ===========================================================================


def test_upc_leibniz_examen_2020_funcion_constante():
    """Examen 2020, Problema 4:
    h(x) = ∫₀^{cos² x} arccos(√t) dt + ∫₀^{sin² x} arcsin(√t) dt.
    Demostrar que h'(x) ≡ 0 y deducir que h(x) = π/4 para todo x.
    """
    t = Trace()
    i1 = integracion_leibniz.IntegralDefinida(mx.parse("arccos(sqrt(t))"), "t", mx.parse("0"), mx.parse("cos(x)^2"))
    i2 = integracion_leibniz.IntegralDefinida(mx.parse("arcsin(sqrt(t))"), "t", mx.parse("0"), mx.parse("sin(x)^2"))

    res = integracion_leibniz.derivada_integral_leibniz([i1, i2], var_x="x", trace=t)

    assert res.es_constante is True
    assert res.derivada == mx.ZERO
    assert res.valor_constante is not None
    # Valor exacto pi/4
    assert mx.text(res.valor_constante) == "pi/4"
    assert res.verificacion_dual is True
    assert res.sello == "VERIFICADO_DUAL_LEIBNIZ_CUADRATURA"


def test_upc_leibniz_examen_2016_exponencial_cuadratica():
    """Examen 2016, Problema 2:
    f(x) = ∫₀^{2x+1} e^{-t²} dt.
    Derivada analítica: f'(x) = 2·e^{-(2x+1)²}.
    """
    res = DF.derivada_integral_leibniz("exp(-t^2)", "t", 0, "2*x + 1", "x")

    assert res.es_constante is False
    assert res.verificacion_dual is True
    # Evaluar en x = 0: f'(0) = 2·e^{-1} ≈ 0.73575888
    v_cero = mx.valor_real(res.derivada, {"x": 0.0})
    assert abs(float(v_cero) - 2.0 * math.exp(-1.0)) < 1e-10


def test_upc_leibniz_examen_2017_limite_seno_integral():
    """Examen 2017, Problema 2:
    F(x) = ∫₀^x sin(t²) dt.
    Por Leibniz: F'(x) = sin(x²).
    Límite indeterminado 0/0: lím_{x->0} F(x)/x³ = lím_{x->0} sin(x²)/(3x²) = 1/3.
    """
    res = integracion_leibniz.derivada_integral_leibniz("sin(t^2)", "t", 0, "x", "x")
    assert mx.text(res.derivada) == "sin(x^2)"
    assert res.verificacion_dual is True

    # Comprobar límite por L'Hôpital / Taylor de F'(x) / (3x²)
    lim_cociente = limites_motor.limite(mx.parse("sin(x^2)/(3*x^2)"), "x", "0")
    assert lim_cociente.valor in ("1/3", Fraction(1, 3)) or mx.exact_value(lim_cociente.expr) == Fraction(1, 3)


def test_upc_leibniz_problemes_9_14_integrales_compuestas():
    """Problemes Tardor 2020, Problema 9.14:
    (a) d/dx ∫₀^{√x} e^{-t²} dt = e^{-x} / (2√x).
    (b) d/dx ∫_{x²}^{x³} t / ln(t) dt = (x⁵ - x³) / ln(x).
    (c) d/dx ∫₂^x 1 / √(1+t⁴) dt = 1 / √(1+x⁴).
    """
    # (a)
    res_a = integracion_leibniz.derivada_integral_leibniz("exp(-t^2)", "t", 0, "sqrt(x)", "x")
    assert res_a.verificacion_dual is True
    # En x = 1: e^{-1}/2 ≈ 0.1839397
    v_a = float(mx.valor_real(res_a.derivada, {"x": 1.0}))
    assert abs(v_a - math.exp(-1.0) / 2.0) < 1e-10

    # (b)
    res_b = integracion_leibniz.derivada_integral_leibniz("t / ln(t)", "t", "x^2", "x^3", "x")
    assert res_b.verificacion_dual is True
    # En x = 2: (32 - 8) / ln(2) = 24 / ln(2) ≈ 34.6238
    v_b = float(mx.valor_real(res_b.derivada, {"x": 2.0}))
    assert abs(v_b - 24.0 / math.log(2.0)) < 1e-6

    # (c)
    res_c = integracion_leibniz.derivada_integral_leibniz("1 / sqrt(1 + t^4)", "t", 2, "x", "x")
    assert res_c.verificacion_dual is True
    v_c = float(mx.valor_real(res_c.derivada, {"x": 1.0}))
    assert abs(v_c - 1.0 / math.sqrt(2.0)) < 1e-10


def test_upc_leibniz_examen_2018_limite_cociente_integrales():
    """Examen 2018, Problema 3:
    lím_{t->0⁺} ∫₀^{t⁶} f₀(x) dx / (t⁸·(1 - t²)) con f₀(x) = (x^{1/3} + 2√x) / (1 + x^{1/3}).
    Por Leibniz y L'Hôpital:
    d/dt ∫₀^{t⁶} f₀(x) dx = f₀(t⁶)·6t⁵ = [(t² + 2t³) / (1 + t²)] · 6t⁵ = (6t⁷ + 12t⁸) / (1 + t²).
    d/dt [t⁸·(1 - t²)] = 8t⁷ - 10t⁹.
    Límite del cociente = lím_{t->0} 6t⁷ / 8t⁷ = 6/8 = 3/4.
    """
    f0 = "(t^2 + 2*t^3)/(1 + t^2) * 6*t^5"
    den_deriv = "8*t^7 - 10*t^9"
    cociente = f"({f0}) / ({den_deriv})"

    lim = limites_motor.limite(mx.parse(cociente), "t", "0", lado="+")
    assert lim.valor in ("3/4", Fraction(3, 4)) or mx.exact_value(lim.expr) == Fraction(3, 4)


# ===========================================================================
# 2. GAP C2: Integrales Impropias de 3ª Especie con Parámetros (Exámenes y Problemas)
# ===========================================================================


def test_upc_impropia_examen_2018_tercera_especie_parametrica():
    """Examen 2018, Problema 1:
    f_α(x) = (x^{1/3} + 2√x) / [x^α · (1 + x^{1/3})] en (0, ∞).
    Convergencia simultánea en 0⁺ y +∞:
    En 0⁺: f_α(x) ~ x^{1/3 - α} => converge si α - 1/3 < 1 <=> α < 4/3.
    En +∞: f_α(x) ~ 2·x^{1/2 - α - 1/3} = 2·x^{1/6 - α} => converge si α - 1/6 > 1 <=> α > 7/6.
    Intersección de 3ª especie: α ∈ (7/6, 4/3).
    """
    f = mx.parse("(x^(1/3) + 2*x^(1/2)) / (x^a * (1 + x^(1/3)))")
    res = impropia_parametro.con_parametro(f, "x", "0", "+oo", "a")

    # Fronteras detectadas exactamente
    assert res.fronteras == (Fraction(7, 6), Fraction(4, 3))
    assert res.intervalos == ((Fraction(7, 6), False, Fraction(4, 3), False),)

    # Comprobación de puntos interiores y exteriores:
    # 1. Interior a = 5/4 = 1.25 -> Converge en ambos extremos
    f_int = mx.substitute(f, "a", mx.Num(Fraction(5, 4)))
    c_int = impropia_convergencia_valor.convergencia(f_int, "x", "0", "+oo", con_valor=False)
    assert c_int.converge is True
    assert all(loc.converge for loc in c_int.locales)

    # 2. Extremo inferior a = 1 <= 7/6 -> Diverge en +oo
    f_inf = mx.substitute(f, "a", mx.Num(Fraction(1, 1)))
    c_inf = impropia_convergencia_valor.convergencia(f_inf, "x", "0", "+oo", con_valor=False)
    assert c_inf.converge is False
    assert any(not loc.converge for loc in c_inf.locales)

    # 3. Extremo superior a = 3/2 >= 4/3 -> Diverge en 0+
    f_sup = mx.substitute(f, "a", mx.Num(Fraction(3, 2)))
    c_sup = impropia_convergencia_valor.convergencia(f_sup, "x", "0", "+oo", con_valor=False)
    assert c_sup.converge is False
    assert any(not loc.converge for loc in c_sup.locales)


def test_upc_impropia_problemes_10_13_parametrica():
    """Problemes Tardor 2020, Problema 10.13:
    ∫₀^∞ x^r / [(1 + x²)(1 + x)] dx.
    En 0⁺: x^r => r > -1.
    En +∞: x^{r - 3} => 3 - r > 1 <=> r < 2.
    Convergencia simultánea: r ∈ (-1, 2).
    """
    f = mx.parse("x^r / ((1 + x^2)*(1 + x))")
    res = impropia_parametro.con_parametro(f, "x", "0", "+oo", "r")

    assert res.fronteras == (Fraction(-1, 1), Fraction(2, 1))
    assert res.intervalos == ((Fraction(-1, 1), False, Fraction(2, 1), False),)


# ===========================================================================
# 3. GAP C3: Suma Analítica de Series Numéricas vía Taylor (Exámenes UPC)
# ===========================================================================


def test_upc_series_suma_taylor_logaritmica_reciproca():
    """Examen 2021 / Examen 2017:
    Σ_{n≥1} 1 / (n · 5ⁿ).
    Identificada como serie generadora de -ln(1 - x) en x = 1/5:
    -ln(1 - 1/5) = -ln(4/5) = ln(5/4) = ln 5 - ln 4.
    """
    t = convergencia_base.leer("1 / (n * 5^n)", "n")
    s = suma_series.suma(t, n0=1)

    assert mx.text(s) in ("-ln(4/5)", "ln(5/4)")
    val_num = float(mx.valor_real(s, {}))
    assert abs(val_num - math.log(1.25)) < 1e-12

    # Verificación contra suma parcial numérica S_200
    s_parcial = suma_series.suma_parcial(t, 1, 200)
    assert abs(val_num - s_parcial) < 1e-10


def test_upc_series_suma_taylor_trigonometricas_seno_coseno():
    """Series clásicas con factoriales (Taylor de sin(1) y cos(1)):
    Σ_{n≥0} (-1)ⁿ / (2n + 1)! = sin(1)
    Σ_{n≥0} (-1)ⁿ / (2n)! = cos(1)
    """
    # Seno
    t_sin = convergencia_base.leer("(-1)^n / (2*n + 1)!", "n")
    s_sin = suma_series.suma(t_sin, n0=0)
    assert mx.text(s_sin) == "sin(1)"
    assert abs(float(mx.valor_real(s_sin, {})) - math.sin(1.0)) < 1e-12

    # Coseno
    t_cos = convergencia_base.leer("(-1)^n / (2*n)!", "n")
    s_cos = suma_series.suma(t_cos, n0=0)
    assert mx.text(s_cos) == "cos(1)"
    assert abs(float(mx.valor_real(s_cos, {})) - math.cos(1.0)) < 1e-12


def test_upc_series_suma_taylor_exponencial():
    """Serie de la exponencial:
    Σ_{n≥0} 1 / n! = e¹
    Σ_{n≥0} 2ⁿ / n! = e²
    """
    t_e1 = convergencia_base.leer("1 / n!", "n")
    s_e1 = suma_series.suma(t_e1, n0=0)
    assert mx.text(s_e1) == "exp(1)"
    assert abs(float(mx.valor_real(s_e1, {})) - math.e) < 1e-12

    t_e2 = convergencia_base.leer("2^n / n!", "n")
    s_e2 = suma_series.suma(t_e2, n0=0)
    assert mx.text(s_e2) == "exp(2)"
    assert abs(float(mx.valor_real(s_e2, {})) - math.exp(2.0)) < 1e-12


def test_upc_series_suma_polinomio_por_geometrica():
    """Examen 2019:
    Σ_{n≥1} n / 4ⁿ = 4/9.
    Demostración: d/dx [ 1/(1-x) ] = Σ n·x^{n-1} => Σ n·xⁿ = x/(1-x)².
    Para x = 1/4: (1/4) / (3/4)² = (1/4) / (9/16) = 4/9.
    """
    t = convergencia_base.leer("n / 4^n", "n")
    s = suma_series.suma(t, n0=1)
    assert mx.exact_value(s) == Fraction(4, 9)

    s_parcial = suma_series.suma_parcial(t, 1, 100)
    assert abs(float(Fraction(4, 9)) - s_parcial) < 1e-10


def test_upc_series_criterio_raiz_cauchy_stirling():
    """Examen 2020 / Problemes 11.8:
    Σ_{n≥1} [ (2n - 2) / (2n + 1) ]^{n²}.
    Por el criterio de la raíz de Cauchy:
    lím_{n->∞} a_n^{1/n} = lím_{n->∞} [ (2n - 2) / (2n + 1) ]ⁿ = lím ( 1 - 3/(2n+1) )ⁿ = e^{-3/2}.
    Como e^{-3/2} ≈ 0.2231 < 1, la serie converge.
    """
    t = convergencia_base.leer("((2*n - 2)/(2*n + 1))^(n^2)", "n")
    veredicto = convergencia_potencias.convergencia(t, n0=2)
    assert veredicto.converge is True


# ===========================================================================
# 4. GAP C4: Lugares Geométricos en el Plano Complejo (Examen 2021 y Cónicas)
# ===========================================================================


def test_upc_complejos_lugar_geometrico_parabola_examen_2021():
    """Examen 2021, Problema 1:
    |z - 2i| = Im(z).
    Desarrollo cartesiano con z = x + iy:
    |x + i(y - 2)| = y => x² + (y - 2)² = y² => x² - 4y + 4 = 0 <=> y = x²/4 + 1.
    Clasificada como parábola con foco en (0, 2) y directriz y = 0.
    """
    res = complejos_lugares.resolver_lugar_geometrico("|z - 2i| = Im(z)")

    assert res.tipo == "parabola"
    assert res.coeficientes_conica == (Fraction(1), Fraction(0), Fraction(0), Fraction(0), Fraction(-4), Fraction(4))
    assert res.verificacion_dual is True
    assert res.sello == "VERIFICADO_DUAL_CONICA_Y_PUNTOS"

    # Verificar que los puntos test cumplen la ecuación compleja |z - 2i| == Im(z)
    for xt, yt in res.puntos_test:
        zt = complex(xt, yt)
        assert abs(abs(zt - 2j) - zt.imag) < 1e-12


def test_upc_complejos_lugar_geometrico_mediatriz_recta():
    """Ecuación de mediatriz:
    |z - 1| = |z + 2i|.
    Equidistante de (1, 0) y (0, -2): recta -2x - 4y - 3 = 0.
    """
    res = complejos_lugares.resolver_lugar_geometrico("|z - 1| = |z + 2i|")

    assert res.tipo == "recta"
    assert res.verificacion_dual is True
    for xt, yt in res.puntos_test:
        zt = complex(xt, yt)
        assert abs(abs(zt - 1.0) - abs(zt + 2j)) < 1e-12


def test_upc_complejos_lugar_geometrico_circunferencia():
    """Ecuación de circunferencia:
    |z - (2 + 3i)| = 5.
    Centro en (2, 3) y radio 5: (x - 2)² + (y - 3)² = 25.
    """
    res = complejos_lugares.resolver_lugar_geometrico("|z - (2 + 3i)| = 5")

    assert res.tipo == "circunferencia"
    assert res.verificacion_dual is True
    for xt, yt in res.puntos_test:
        zt = complex(xt, yt)
        assert abs(abs(zt - complex(2, 3)) - 5.0) < 1e-12


# ===========================================================================
# 5. Fail-Closed ante Singularidades y Teoremas de Cierre (Rolle, Bolzano)
# ===========================================================================


def test_upc_rolle_fail_closed_no_derivable_en_punto_interior():
    """Examen Oficial UPC / Problemes 6.4:
    f(x) = ln(x - |2x - 3|) en el intervalo cerrado [4/3, 2].
    Puntos extremos: f(4/3) = ln(4/3 - 1/3) = ln(1) = 0.
                     f(2)   = ln(2 - 1) = ln(1) = 0.
    f(a) = f(b) = 0.
    f es continua en [4/3, 2].
    SIN EMBARGO, en x = 3/2 ∈ (4/3, 2), |2x - 3| tiene un punto anguloso y f no es derivable.
    Política Fail-Closed obligatoria (AGENTS.md):
      El motor debe RECHAZAR la aplicación del Teorema de Rolle (aplica = False),
      identificando explícitamente el punto x = 3/2 donde falla la derivabilidad.
    """
    f = mx.parse("ln(x - abs(2*x - 3))")
    a = mx.Num(Fraction(4, 3))
    b = mx.Num(Fraction(2, 1))

    res = CE.rolle(f, "x", a, b)

    assert res.aplica is False
    # Localizar la hipótesis de derivabilidad y confirmar el fallo defensivo
    hip_derivable = [h for h in res.hipotesis if "derivable" in h[0]][0]
    assert hip_derivable[1] is False
    assert "3/2" in hip_derivable[2]
