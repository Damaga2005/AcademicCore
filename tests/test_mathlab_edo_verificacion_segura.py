"""Regresiones de verificación exacta para el solver de EDO."""

from academic_core.domain.engineering.mathlab import edo
from academic_core.domain.engineering.mathlab import mvexpr as mx


def test_eq0_acepta_una_identidad_demostrable():
    assert edo._eq0(mx.parse("x - x"))


def test_eq0_no_confunde_ceros_en_puntos_fijos_con_identidad():
    # Se anula en los cuatro puntos que usaba el antiguo fallback numérico,
    # pero no es el polinomio cero.
    expresion = mx.parse("(2*x-1)*(5*x-6)*(10*x-23)*(10*x-37)")
    assert not edo._eq0(expresion)
