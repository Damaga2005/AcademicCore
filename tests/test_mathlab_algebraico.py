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

from academic_core.domain.engineering.mathlab import algebraico as AL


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


def elem_aleatorio(torre: AL.Torre, semilla: int) -> AL.Elem:
    rnd = random.Random(semilla)
    def c():
        return F(rnd.randint(-6, 6), rnd.randint(1, 9))
    if torre.grado == 2:
        return AL.Elem(torre, c(), c())
    return AL.Elem(torre, c(), c(), c(), c())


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