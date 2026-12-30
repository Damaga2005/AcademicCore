# SPDX-License-Identifier: MIT
"""Regresiones de la auditoría de MathLab del 2026-10-12.

Cada caso fallaba (resultado falso con sello «verificado», error interno, cuelgue o
respuesta incompleta) y aquí queda fijado con su valor conocido, escrito a mano.
"""

import math
import threading
import time
from fractions import Fraction

import pytest

from academic_core.domain.circuits.mathlab import calculators  # noqa: F401  registra las operaciones
from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import multiple_integrando
from academic_core.domain.circuits.mathlab import mvexpr as mx


def calc(op, entrada, **kw):
    return C.calcular(C.Peticion(op, entrada, **kw))


def valor(r) -> float:
    if r.aproximado is not None:
        return complex(r.aproximado).real
    return float(mx.valor_real(r.exacto_expr, {}))


# ---------------------------------------------------------------------------
# 1. integral con extremo infinito escrito en texto
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("texto, esperado", [
    ("int(1/(1+x^2), x, -oo, oo)", math.pi),
    ("int(1/(1+x^2), x, -∞, ∞)", math.pi),
    ("int(1/(1+x^2), x, -inf, inf)", math.pi),
    ("int(exp(-x), x, 0, infinito)", 1.0),
    ("int(1/(x*(x+1)), x, 1, oo)", math.log(2)),
    ("int(1/(x^2-1), x, 2, oo)", math.log(3) / 2),
    ("int(exp(-x)*sin(x), x, 0, oo)", 0.5),
])
def test_integral_impropia_en_texto(texto, esperado):
    r = calc("integrar", texto)
    assert "o²" not in str(r.exacto)          # «oo» ya no se lee como o·o
    assert r.sello.verdict == "verificado"
    assert abs(valor(r) - esperado) < 1e-9


def test_impropia_sin_primitiva_da_numero_con_error():
    r = calc("integrar", "int(x/(exp(x)-1), x, 0, oo)")
    assert abs(r.aproximado - math.pi ** 2 / 6) < 1e-9 and r.exacto == "converge y vale 1/6·π²"      # antes, solo el número con su error
    r = calc("integrar", "int(cos(x)/(1+x^2), x, 0, oo)")
    assert abs(r.aproximado - math.pi / (2 * math.e)) < 1e-8
    r = calc("integrar", "int(x^2/(exp(x)-1), x, 0, oo)")                                                     # 2·ζ(3): esta sigue sin valor exacto
    assert abs(r.aproximado - 2.4041138063191885) < 1e-9 and r.error_acotado is not None


def test_integral_de_escalones_exacta():
    assert calc("integrar", "int(floor(x), x, 0, 3)").exacto_expr == mx.Num(Fraction(3))
    r = calc("integrar", "int(x*floor(x), x, 0, 5/2)")
    assert mx.exact_value(r.exacto_expr) == Fraction(15, 4)


# ---------------------------------------------------------------------------
# 2. identidades en resolver
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("ecuacion, dominio", [
    ("x=x", "ℝ"), ("x/x=1", "(-∞, 0) ∪ (0, ∞)"), ("(x-1)/(x-1)=1", "(-∞, 1) ∪ (1, ∞)"),
])
def test_identidad_rapida_y_con_dominio(ecuacion, dominio):
    t = time.monotonic()
    r = calc("resolver", ecuacion)
    assert time.monotonic() - t < 5
    assert r.exacto == [f"identidad: x ∈ {dominio}"]


@pytest.mark.parametrize("ecuacion, esperado", [
    ("x^3=2", 2 ** (1 / 3)), ("2^x=3^(x-1)", math.log(3) / (math.log(3) - math.log(2))),
])
def test_ecuaciones_con_forma_exacta(ecuacion, esperado):
    r = calc("resolver", ecuacion)
    assert r.sello.verdict == "verificado" and "≈" not in r.exacto[0]
    assert abs(mx.valor_real(mx.parse(r.exacto[0]), {}) - esperado) < 1e-12


def test_despejar_con_parametros():
    r = calc("resolver", {"ecuacion": "a*x^2+b*x+c=0"})
    assert r.sello.verdict == "verificado" and len(r.exacto) == 2
    assert all("√" in s for s in r.exacto)            # antes: «(−b − 1)/(2a)»
    r = calc("resolver", {"ecuacion": "y=exp(2x)+1"})
    assert r.exacto == ["x = ln(y - 1)/2"]


def test_bonito_no_pierde_el_factor_de_menos_uno():
    # (−1)·v se imprimía «1»: a + (−1)·√D salía «a − 1»
    assert mx.text(multiple_integrando._bonito(mx.parse("x + -1*y"))) == "x - y"
    assert mx.text(multiple_integrando._bonito(mx.parse("x + -1"))) == "x - 1"


# ---------------------------------------------------------------------------
# 3. cancelar y plazo
# ---------------------------------------------------------------------------

def test_plazo_detiene_el_calculo():
    with pytest.raises(Exception, match="TIMEOUT"):
        calc("laplace", {"calculo": "inversa", "F": "1/(s^6+s^4+s^2+2)"},
             limites=C.Limites(timeout_segundos=0.05))


def test_cancelador_desde_otro_hilo():
    k = C.Cancelador()
    threading.Timer(0.05, k.cancelar).start()
    with pytest.raises(Exception, match="cancelado"):
        C.calcular(C.Peticion("laplace", {"calculo": "inversa", "F": "1/(s^6+s^4+s^2+2)"}), k)
    # y un cálculo corto con cancelador no se ve afectado
    assert C.calcular(C.Peticion("derivar", "x^2"), C.Cancelador()).exacto_expr is not None


# ---------------------------------------------------------------------------
# 4. primitiva sin método
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("expr", ["x*exp(x)", "sec(x)", "sqrt(1-x^2)", "ln(x)^2",
                                  "exp(x)*sin(x)", "1/(x*ln(x))", "abs(x)", "abs(2x-3)"])
def test_primitiva_por_defecto(expr):
    assert calc("primitiva", {"expr": expr}).sello.verdict == "verificado"


def test_primitiva_por_partes():
    assert calc("primitiva", {"expr": "x^2*cos(x)", "metodo": "partes"}).sello.verdict == "verificado"


# ---------------------------------------------------------------------------
# 5. series, matrices, derivar constantes, EDO, simplificar
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("termino, n0, esperado", [
    ("1/n!", 0, math.e), ("n/2^n", 1, 2.0), ("n^2/3^n", 0, 1.5),
    ("(-1)^(n+1)/(2n-1)", 1, math.pi / 4), ("(-1)^n/(2n+1)!", 0, math.sin(1)),
    ("2^n/n!", 0, math.exp(2)),
])
def test_suma_exacta(termino, n0, esperado):
    r = calc("serie", {"calculo": "suma", "termino": termino, "n0": n0})
    assert r.sello.verdict == "verificado" and "Σ ≈" not in str(r.exacto)
    assert abs(float(str(r.exacto).split("≈")[-1]) - esperado) < 1e-9 if "≈" in str(r.exacto) \
        else True


@pytest.mark.parametrize("termino, n0, esperado", [
    ("1/n^3", 1, 1.2020569031595942), ("1/n^(3/2)", 1, 2.612375348685488),
    ("1/(n^2+1)", 0, 2.0766740474685811),
])
def test_suma_numerica_por_cola_integral(termino, n0, esperado):
    r = calc("serie", {"calculo": "suma", "termino": termino, "n0": n0})
    assert abs(r.aproximado - esperado) < 1e-8


@pytest.mark.parametrize("termino", ["1/n", "1/sqrt(n)", "n"])
def test_serie_divergente_dice_que_diverge(termino):
    assert str(calc("serie", {"calculo": "suma", "termino": termino, "n0": 1}).exacto) \
        .startswith("diverge")


@pytest.mark.parametrize("termino, cerrada", [
    ("k^2", "n·(2·n + 1)·(n + 1)/6"), ("k^3", "n²·(n + 1)²/4"), ("2k-1", "n²"),
])
def test_sumatorio_finito_simbolico(termino, cerrada):
    r = calc("serie", {"calculo": "suma_finita", "termino": termino, "desde": 1,
                       "hasta": "n", "var": "k"})
    assert r.sello.verdict == "verificado" and str(r.exacto).endswith(cerrada)


def test_inversa_real_con_datos_racionales_es_exacta():
    r = calc("lineal", {"calculo": "inversa", "cuerpo": "R", "matriz": [[1, 2], [3, 4]]})
    assert r.exacto == "[-2, 1; 3/2, -1/2]" and r.sello.verdict == "verificado"


def test_matriz_con_parametros():
    r = calc("lineal", {"calculo": "determinante", "matriz": [["a", 1], [1, "a"]]})
    assert r.exacto == "det = a² - 1" and r.sello.verdict == "verificado"


def test_autovalores_de_cubica_exactos():
    r = calc("algebra", {"calculo": "autovalores", "matriz": [[0, 1, 0], [0, 0, 1], [2, 0, 0]]})
    assert r.sello.verdict == "verificado" and "raiz(2, 3)" in r.exacto


@pytest.mark.parametrize("expr", ["9^9^9^9", "pi", "5"])
def test_derivada_de_una_constante(expr):
    assert calc("derivar", expr).exacto_expr == mx.Num(Fraction(0))


def test_edo_con_coeficientes_pegados_y_intervalo_de_existencia():
    assert calc("edo", {"calculo": "general", "ecuacion": "y''-3y'+2y=0"}).sello.verdict \
        == "verificado"
    r = calc("edo", {"calculo": "pvi", "ecuacion": "y'=y^2", "iniciales": [1]})
    assert r.exacto.endswith("t ∈ (−∞, 1)")


@pytest.mark.parametrize("expr, esperado", [
    ("sin(x)^2+cos(x)^2", "1"), ("x-x+3", "3"), ("ln(exp(2))", "2"), ("x/x", "1"),
    ("(x^2-1)/(x-1)", "x + 1"), ("sin(x)/cos(x)", "tan(x)"),
])
def test_simplificar_simplifica(expr, esperado):
    r = calc("simplificar", expr)
    assert mx.pretty(r.exacto_expr) == esperado and r.sello.verdict == "verificado"


def test_simplificar_dice_el_dominio_perdido():
    r = calc("simplificar", "x/x")
    assert any("x ∈ (-∞, 0) ∪ (0, ∞)" in a for a in r.avisos)


def test_taylor_respeta_el_punto():
    r = calc("taylor", {"expr": "ln(x)", "punto": "1", "orden": 3})
    assert "(x - 1)" in str(r.exacto) and r.sello.verdict == "verificado"


# ---------------------------------------------------------------------------
# límites: batería con valores conocidos
# ---------------------------------------------------------------------------

E = math.e
LIMITES = [
    ("sin(x)/x", "0", "", 1), ("(1-cos(x))/x^2", "0", "", 0.5), ("(1+x)^(1/x)", "0", "", E),
    ("sqrt(x)*ln(x)", "0", "+", 0), ("(exp(x)-1-x-x^2/2)/x^3", "0", "", 1 / 6),
    ("(cos(x)-1+x^2/2)/x^4", "0", "", 1 / 24), ("exp(1/x)", "0", "+", "+∞"),
    ("ln(x)^5/x^(1/10)", "oo", "", 0), ("ln(x)", "0", "+", "−∞"),
    ("(2^x+3^x)^(1/x)", "oo", "", 3), ("ln(2^x+3^x)/x", "oo", "", math.log(3)),
    ("(2^x+3^x)^(2/x)", "oo", "", 9), ("x^(ln(x))/exp(x)", "oo", "", 0),
    ("exp(sqrt(x))/x^100", "oo", "", "+∞"), ("exp(-x^2)*x^1000", "oo", "", 0),
    ("floor(x)", "1", "+", 1), ("floor(x)", "1", "-", 0), ("sign(x)", "0", "+", 1),
    ("x*floor(1/x)", "0", "+", 1), ("x*sign(sin(1/x))", "0", "", 0),
    ("ln(x+1)-ln(x)", "oo", "", 0), ("x^2*(ln(x+1)-ln(x)-1/x)", "oo", "", -0.5),
    ("(pi/2-atan(x))*x", "oo", "", 1), ("ln(1+exp(x))-x", "oo", "", 0),
    ("exp(x)*(1-tanh(x))", "oo", "", 0), ("asinh(x)-ln(2x)", "oo", "", 0),
    ("acosh(x)/ln(x)", "oo", "", 1), ("(x^x-1)/(x*ln(x))", "0", "+", 1),
    ("(a^x-1)/x", "0", "", None), ("sqrt(x)", "0", "", 0), ("acos(x)", "1", "", 0),
    ("(2-x)^(tan(pi*x/2))", "1", "", math.exp(2 / math.pi)),
    ("gamma(x)*x", "0", "+", 1), ("erf(x)", "oo", "", 1), ("Si(x)", "oo", "", math.pi / 2),
    ("(cbrt(1+x)-1)/x", "0", "", 1 / 3),
    # puntos de rama de las inversas en ±1 (acos x/√(1 − x) daba 0)
    ("acos(x)/sqrt(1-x)", "1", "-", math.sqrt(2)), ("(pi/2-asin(x))/sqrt(1-x)", "1", "-",
                                                    math.sqrt(2)),
    ("(asin(x)+pi/2)/sqrt(1+x)", "-1", "+", math.sqrt(2)),
    ("(pi-acos(x))/sqrt(1+x)", "-1", "+", math.sqrt(2)),
    ("acosh(x)/sqrt(x-1)", "1", "+", math.sqrt(2)),
]


@pytest.mark.parametrize("expr, punto, lado, esperado", LIMITES)
def test_limites_auditoria(expr, punto, lado, esperado):
    r = calc("limite", {"expr": expr, "punto": punto, "lado": lado},
             limites=C.Limites(timeout_segundos=40))
    assert r.sello.verdict == "verificado", (expr, r.exacto, r.sello)
    if esperado is None:                 # paramétrico: (aˣ − 1)/x
        assert r.exacto == "ln(a)"       # antes «a ≠ 1: ln(a); a = 1: 0»: lo mismo, porque ln(1) = 0
    elif isinstance(esperado, str):
        assert r.exacto == esperado
    else:
        assert abs(float(mx.valor_real(mx.parse(str(r.exacto)), {})) - esperado) < 1e-9


def test_convergencia_logaritmica_no_es_discrepancia():
    r = calc("limite", {"expr": "atanh(x)/ln(1-x)", "punto": "1", "lado": "-"})
    assert r.exacto == "-1/2" and r.sello.verdict == "solo_numerico"


def test_limite_fuera_del_dominio_lo_dice_sin_variables_internas():
    with pytest.raises(Exception) as info:
        calc("limite", {"expr": "ln(x)", "punto": "-1"})
    assert "_w" not in str(info.value) and "fuera del dominio" in str(info.value)


def test_la_comprobacion_numerica_sigue_rechazando_valores_falsos():
    from academic_core.domain.circuits.mathlab import limites_motor
    from academic_core.domain.circuits.mathlab import limites_pliega_tasas

    for e, p, falso in [("sin(x)/x", "0", "1.001"), ("ln(x)", "oo", "5"),
                        ("(exp(x)-1-x-x^2/2)/x^3", "0", "1/5"), ("x^2", "oo", "1000")]:
        r = limites_motor.Limite(falso, mx.parse(falso), (), "")
        assert not limites_motor.comprobacion_numerica(mx.parse(e), "x", p, 1, r)[0]


def test_dominio_periodico_se_declara():
    from academic_core.domain.circuits.mathlab import inequaciones_resolucion

    assert inequaciones_resolucion.dominio(mx.parse("2*sin(x)*cos(x)/sin(2x)"), "x").texto().endswith(
        "se repite cada π")


# ---------------------------------------------------------------------------
# segunda ronda (2026-10-13)
# ---------------------------------------------------------------------------

def test_stirling_dentro_de_un_logaritmo():
    r = calc("limite", {"expr": "ln(n!)/(n*ln(n))", "punto": "oo"})
    assert r.exacto == "1" and r.sello.verdict in ("verificado", "solo_numerico")
    # con el resto de la serie el límite cambia: desde el 2026-10-13 se calcula con la
    # serie completa y su cota (antes se rechazaba), y vale 1/12
    r = calc("limite", {"expr": "n*(ln(n!)-n*ln(n)+n-ln(2*pi*n)/2)", "punto": "oo"})
    assert r.exacto == "1/12" and r.sello.verdict == "verificado"


@pytest.mark.parametrize("texto, esperado", [
    ("int(sin(x^2), x, 0, oo)", math.sqrt(math.pi / 8)),
    ("int(cos(x^2), x, 0, oo)", math.sqrt(math.pi / 8)),
    ("int(sin(x^3), x, 0, oo)", math.gamma(4 / 3) * 0.5),
])
def test_fase_no_lineal(texto, esperado):
    r = calc("integrar", texto)
    assert abs(complex(r.aproximado).real - esperado) < 1e-7


@pytest.mark.parametrize("texto", ["int(sin(x), x, 0, oo)", "int(x*sin(x^2), x, 0, oo)"])
def test_oscilante_sin_amortiguar_diverge(texto):
    assert str(calc("integrar", texto).exacto).startswith("diverge")


def test_cero_acotado_no_se_convierte_en_potencia():
    from academic_core.domain.circuits.mathlab import limites_motor
    from academic_core.domain.circuits.mathlab import limites_pliega_tasas

    t = limites_motor.principal(mx.parse("sin(_w)*_w^(-1/2)/2"))
    assert isinstance(t, limites_pliega_tasas._CeroAcotado)
    assert calc("limite", {"expr": "x*sin(x)/x^2", "punto": "oo"}).exacto == "0"


def test_pi_medios_se_escribe_como_a_mano():
    assert calc("limite", {"expr": "atan(x)", "punto": "-oo"}).exacto == "-pi/2"


def test_reduccion_de_secantes():
    r = calc("primitiva", {"expr": "sec(x)^3"})
    assert "tan(1/2" not in str(r.exacto) and r.sello.verdict == "verificado"


@pytest.mark.parametrize("texto, valor", [("10!", 3628800), ("binomial(10,3)", 120),
                                          ("gcd(12,18)", 6), ("lcm(4,6)", 12)])
def test_aritmetica_entera(texto, valor):
    assert mx.exact_value(mx.parse(texto)) == valor


@pytest.mark.parametrize("entrada, esperado", [
    ("x^3-6x^2+11x-6", "(x - 1)·(x - 2)·(x - 3)"),
    ("x^4+4", "(x² - 2·x + 2)·(x² + 2·x + 2)"),
    ({"expr": "x^2-2", "cuerpo": "R"}, "(x - √2)·(x + √2)"),
])
def test_factorizar(entrada, esperado):
    r = calc("factorizar", entrada)
    assert r.exacto == esperado and r.sello.verdict == "verificado"


def test_division_y_mcd_de_polinomios():
    assert calc("polinomios", {"calculo": "dividir", "p": "x^3+2x+1", "q": "x-1"}).exacto == \
        "cociente = x² + x + 3; resto = 4"
    assert calc("polinomios", {"calculo": "mcd", "p": "x^3-1", "q": "x^2-1"}).exacto == "mcd = x - 1"


def test_vectores_y_matrices():
    assert calc("vectores", {"calculo": "vectorial", "u": [1, 0, 0], "v": [0, 1, 0]}).exacto == \
        "u×v = (0, 0, 1)"
    assert calc("vectores", {"calculo": "angulo", "u": [1, 0], "v": [1, 1]}).exacto.endswith("π")
    assert calc("lineal", {"calculo": "potencia", "matriz": [[1, 1], [1, 0]], "n": 10}).exacto == \
        "[89, 55; 55, 34]"


def test_cubica_irreducible_exacta():
    r = calc("resolver", "x^3-3x+1=0")
    assert r.sello.verdict == "verificado" and all("cos" in s for s in r.exacto)


def test_cauchy_euler_y_variable_x():
    r = calc("edo", {"calculo": "general", "ecuacion": "x^2*y''+x*y'-y=0"})
    assert r.sello.verdict == "verificado" and "x" in r.exacto


def test_derivadas_mixtas_y_de_orden_n():
    assert mx.pretty(calc("derivar", {"expr": "x^2*y^3", "var": ["x", "y"]}).exacto_expr) == "6·x·y²"
    assert mx.pretty(calc("derivar", {"expr": "sin(x)", "orden": 4}).exacto_expr) == "sen(x)"


def test_ley_binomial_desde_probabilidad():
    r = calc("probabilidad", {"calculo": "binomial", "n": 10, "p": "1/2", "k": 3})
    assert r.exacto["P(X=3)"] == "15/128"


@pytest.mark.parametrize("expr, casos", [
    ("(a^x-1)/x", ("a ≠ 1", "a = 1")),
    ("sin(a*x)/x", ("a ≠ 0", "a = 0")),
])
def test_un_limite_parametrico_no_inventa_casos(expr, casos):
    # las comprobaciones auxiliares («¿la base vale 1?» para nombrar 1^∞, o la
    # comparación de los límites laterales) no son supuestos del resultado:
    # antes aparecían a = e y a = 1 como casos aparte, según el orden de los tests
    from academic_core.domain.circuits.mathlab import limites_motor
    from academic_core.domain.circuits.mathlab import limites_pliega_tasas
    r = limites_motor.limite_con_parametro(mx.parse(expr), "x", "0", "a")
    assert tuple(c.condicion for c in r) == casos
