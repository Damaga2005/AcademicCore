# SPDX-License-Identifier: MIT
"""Aritmética exacta en torres de extensiones cuadráticas, contra SymPy.

Se contrasta contra SymPy y no contra las propias fórmulas: un test que
comprueba que el código hace lo que el código dice no comprueba nada, que es
lo que pasó con el banco canónico de CI-0.
"""

import random
from fractions import Fraction as F

import pytest
import sympy as sp

from academic_core.domain.circuits.mathlab import numeros_algebraicos as AL
from academic_core.domain.circuits.mathlab import raices as RZ


def a_sympy(e: AL.Elem) -> sp.Expr:
    """El elemento, como lo entiende SymPy, en la misma base de la torre."""
    def r(v):
        return sp.Rational(v.numerator, v.denominator)

    a = r(e.t.a)
    got = r(e.p) + r(e.q) * sp.sqrt(a)
    if e.t.b0 is not None:
        b = r(e.t.b0) + r(e.t.b1) * sp.sqrt(a)
        got += r(e.r) * sp.sqrt(b) + r(e.s) * sp.sqrt(a) * sp.sqrt(b)
    return sp.expand(got)


def iguales(e: AL.Elem, referencia) -> bool:
    """e == referencia, contrastado con SymPy. La referencia puede ser un Elem,
    un Fraction o una expresión de SymPy: se pasa siempre por el lado de SymPy,
    porque si se resta un Elem a una expresión de SymPy salta el __rsub__."""
    ref = a_sympy(referencia) if isinstance(referencia, AL.Elem) else referencia
    return sp.simplify(sp.expand(a_sympy(e)) - sp.expand(ref)) == 0


T2 = AL.base(F(2))
T3 = AL.base(F(3))
# para x⁴+2: segundo radicando b = 2√2, o sea b0=0, b1=2
T4 = AL.con_segundo(F(2), F(0), F(2))
T8 = AL.con_tercero(F(2), F(0), F(2), F(2), F(1), F(0), F(1))
T8b = AL.con_tercero(F(7), F(2), F(3), F(1), F(2), F(3), F(4))


def elem_aleatorio(torre: AL.Torre, semilla: int) -> AL.Elem:
    rnd = random.Random(semilla)
    def c():
        return F(rnd.randint(-6, 6), rnd.randint(1, 9))
    return AL.Elem(torre, *(c() for _ in range(torre.grado)))


# --------------------------------------------------------------------- grado 2

@pytest.mark.parametrize("torr", [T2, T3], ids=["sqrt2", "sqrt3"])
@pytest.mark.parametrize("semilla", range(25))
def test_grado2_completo(torr, semilla):
    x, y = elem_aleatorio(torr, semilla), elem_aleatorio(torr, semilla + 1000)
    sx, sy = a_sympy(x), a_sympy(y)
    assert iguales(x + y, sx + sy)
    assert iguales(x - y, sx - sy)
    assert iguales(x * y, sx * sy)
    if bool(y):
        assert iguales(x / y, sx / sy)


def test_grado2_inversa_y_potencia():
    x = AL.Elem(T2, p=F(3), q=F(5, 2))
    assert x * x.inversa() == AL.Elem.racional(T2, 1)
    assert x ** 5 == x * x * x * x * x


def test_grado2_cuadrados_irracionales_reconocidos():
    x = AL.Elem(T2, q=1)                     # √2: no nulo y no racional
    assert x ** 2 == AL.Elem.racional(T2, 2)
    assert bool(x)
    # √2 no es racional: no debe poder volverse Fraction
    assert x.a_fraccion() is None
    assert x.inversa().a_fraccion() is None


# --------------------------------------------------------------------- grado 4

@pytest.mark.parametrize("semilla", range(25))
def test_grado4_completo(semilla):
    x, y = elem_aleatorio(T4, semilla), elem_aleatorio(T4, semilla + 1000)
    sx, sy = a_sympy(x), a_sympy(y)
    assert iguales(x + y, sx + sy)
    assert iguales(x - y, sx - sy)
    assert iguales(x * y, sx * sy)
    if bool(y):
        assert iguales(x / y, sx / sy)
        # x·(1/y) es x/y, no x: volver a y es lo que tiene que dar x
        assert (x / y) * y == x


def test_grado4_inversa_structural():
    x = elem_aleatorio(T4, 7)
    assert x * x.inversa() == AL.Elem.racional(T4, 1)


def test_grado4_cuadrados_de_los_generadores():
    """e2² = b y e3² = a·b: lo que hace que las potencias cierren."""
    a = sp.sqrt(2)
    e2 = AL.Elem(T4, r=1)
    e3 = AL.Elem(T4, s=1)
    assert iguales(e2 ** 2, 2 * a)
    assert iguales(e3 ** 2, 4 * a)
    assert iguales(AL.Elem(T4, q=1) * e2, e3)
    assert iguales(e2 ** 4, 8)


# --------------------------------------------------------------------- grado 8
#
# Para grado 8 SymPy no sirve de contraste: simplify sobre radicales anidados de
# grado 8 no termina. En su lugar se comprueban los axiomas del anillo, que son
# exactos y no dependen de ninguna referencia externa —asociatividad,
# distributividad, conmutatividad y x·(1/x) = 1—. Si se cumplen, el objeto es un
# cuerpo, y contra eso no hay nada que contrastar.

TORRES8 = [T8, T8b]


@pytest.mark.parametrize("torre", TORRES8, ids=["grado8-a", "grado8-b"])
def test_grado8_es_un_cuerpo(torre):
    uno = AL.Elem.racional(torre, 1)
    cero = AL.Elem.racional(torre, 0)
    for semilla in range(8):
        x = elem_aleatorio(torre, semilla)
        y = elem_aleatorio(torre, semilla + 500)
        z = elem_aleatorio(torre, semilla + 900)
        if not bool(x) or not bool(y):
            continue
        assert x * uno == x
        assert x * cero == cero
        assert (x * y) * z == x * (y * z)
        assert (x + y) * z == x * z + y * z
        assert x * y == y * x
        assert x * x.inversa() == uno
        assert x / y == x * y.inversa()
        assert uno / x == x.inversa()
        assert (x / y) * y == x
        assert x ** 0 == uno
        assert x ** 3 == x * x * x


def test_grado8_generadores_al_cuadrado():
    """El tercer generador al cuadrado da su radicando, que vive en la torre baja.

    En la base de grado 8 — {1, g₁, g₂, g₁g₂, g₃, g₁g₃, g₂g₃, g₁g₂g₃} — los
    generadores no están en 1, 2, 3 sino en 1, 2 y 4: el que multiplica es
    g₂g₂, y ese hueco es justo lo que distingue una torre de una simple lista.
    """
    T = T8
    e = [AL.Elem(T, *([1 if i == k else 0 for i in range(T.grado)])) for k in range(T.grado)]
    esperados = [(1, [T.a]),
                 (2, [T.radicandos[1][0], T.radicandos[1][1]]),
                 (4, list(T.radicandos[2]))]
    for pos, coef in esperados:
        got = e[pos] * e[pos]
        for i, want in enumerate(coef):
            assert got.v[i] == want, (pos, got.v, coef)
        assert all(c == 0 for c in got.v[len(coef):]), got.v


def test_torres_distintas_no_se_mezclan():
    with pytest.raises(ValueError):
        AL.Elem.racional(T2, 1) + AL.Elem.racional(T3, 1)
    with pytest.raises(ValueError):
        AL.Elem.racional(T2, 1) * AL.Elem.racional(T4, 1)


def test_solo_el_cero_no_es_invertible():
    """El cuerpo es un cuerpo: el único sin inversa es el cero.

    √b sí tiene inversa (su norma es −b, que no es cero); escribirlo al revés
    hace que un test que «comprueba» que algo falla termine verde sin comprobar
    nada.
    """
    assert bool(AL.Elem(T4, r=1).inversa())          # √b es invertible
    with pytest.raises(ZeroDivisionError):
        AL.Elem.racional(T4, 0).inversa()
    with pytest.raises(ZeroDivisionError):
        AL.Elem.racional(T2, 1) / AL.Elem.racional(T2, 0)


def test_texto_legible():
    assert "·√2" in AL.Elem(T2, p=1, q=1).como_texto()
    assert AL.Elem.racional(T2, 0).como_texto() == "0"


# ------------------------------------------------------- polinomios sobre una torre
#
# raices._divmod no tiene ningún Fraction escrito: usa +, −, × y ÷ sobre los
# coeficientes. Con Fraction eso es ℚ; con elementos de una torre, la extensión.
# Es lo que permite factorizar sobre ℚ(√d) sin duplicar el integrador entero.

def test_divmod_sobre_torre_separa_x8_mas_1():
    T = AL.base(F(2))
    uno, cero = AL.Elem.racional(T, 1), AL.Elem.racional(T, 0)
    raiz2 = AL.Elem(T, q=1)
    p = [uno] + [cero] * 7 + [uno]              # x^8 + 1
    cand = [uno, cero, raiz2, cero, uno]         # x^4 + √2·x^2 + 1
    cociente, resto = RZ._divmod(p, cand)
    assert not resto, [r.como_texto() for r in resto]
    assert [c.como_texto() for c in cociente] == ["1", "0", "-1·√2", "0", "1"]

    # y el producto de los dos factores vuelve a x^8 + 1
    prod = [cero] * 9
    for i, a in enumerate(cand):
        for j, b in enumerate(cociente):
            prod[i + j] = prod[i + j] + a * b
    assert prod == p


def test_divmod_sobre_torre_no_es_exacta_cuando_no_debe():
    T = AL.base(F(2))
    uno = AL.Elem.racional(T, 1)
    p = [uno, AL.Elem.racional(T, 0), uno]        # x^2 + 1
    q = [uno, AL.Elem(T, q=1)]                    # x + √2
    _, resto = RZ._divmod(p, q)
    assert resto, "x^2+1 no es divisible por x+√2"


def test_divmod_sobre_torre_con_enteros_planos():
    """Los coeficientes se multiplican por índices, que son enteros: si eso no
    se promueve al cuerpo, el polinomio entero revienta al cortarse."""
    T = AL.base(F(2))
    uno = AL.Elem.racional(T, 1)
    assert (uno * 3).como_texto() == "3"
    assert (uno + 2).como_texto() == "3"
    assert (uno - 2).como_texto() == "-1"
    assert (uno / 2).como_texto() == "1/2"
    assert (2 * uno).como_texto() == "2"
    assert (2 - uno).como_texto() == "1"
    assert (2 / uno).como_texto() == "2"