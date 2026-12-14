"""Regresiones de verificación exacta para el solver de EDO."""

from academic_core.domain.circuits.mathlab import edo_base
from academic_core.domain.circuits.mathlab import mvexpr as mx


def test_eq0_acepta_una_identidad_demostrable():
    assert edo_base._eq0(mx.parse("x - x"))


def test_eq0_no_confunde_ceros_en_puntos_fijos_con_identidad():
    # Se anula en los cuatro puntos que usaba el antiguo fallback numérico,
    # pero no es el polinomio cero.
    expresion = mx.parse("(2*x-1)*(5*x-6)*(10*x-23)*(10*x-37)")
    assert not edo_base._eq0(expresion)


def test_certificacion_no_se_declara_completa_si_hay_operaciones_sin_muestra():
    from academic_core.domain.circuits.mathlab.pulido import Auditoria

    auditoria = Auditoria(comprobadas=1, sin_muestra=("operacion_sin_caso",))
    assert not auditoria.certifica


def test_eq0_pliega_los_productos_por_cero_dentro_de_una_llamada():
    # exp(a*0) = 1: sin el plegado el verificador simbólico no lo veía y el
    # PVI de y'' = exp(a*y) (examen EDT) quedaba sin resolver
    assert edo_base._eq0(mx.parse("sqrt(2*exp(a*0)/a) - sqrt(2/a)"))
    assert edo_base._eq0(mx.parse("ln(1 + x*0) + 0/(x + 1)"))


def test_eq0_el_plegado_no_convierte_en_cero_lo_que_no_lo_es():
    assert not edo_base._eq0(mx.parse("exp(a*0) - 2"))
    assert not edo_base._eq0(mx.parse("sqrt(2*exp(a*x)/a) - sqrt(2/a)"))


def test_eq0_reconoce_ln_de_un_argumento_identicamente_uno():
    # el PVI de y'' = exp(a*y) acaba comprobando ln(·) = 0 con un argumento
    # que se simplifica exactamente a 1
    assert edo_base._eq0(mx.parse("2*ln(-2/(sqrt(2/a)*a*(0 - 2/(sqrt(2/a)*a))))/a - 0"))
    assert not edo_base._eq0(mx.parse("ln(-2/(sqrt(2/a)*a*(1 - 2/(sqrt(2/a)*a))))"))
