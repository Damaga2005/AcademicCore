# SPDX-License-Identifier: MIT
"""CI-16 F11: la trayectoria de Smith por recurrencia y el máximo de |Γ| con empates.

`trayectoria_smith` ya no evalúa un coseno y un seno en `Decimal` por punto: multiplica por el
giro de un paso y vuelve a la evaluación directa cada 256 puntos y en el último. Se comprueba:

* contra un oráculo **independiente** (`cmath`, coma flotante): ``Γ_i = Γ_L · e^{−j·2·θ_i}``
  con ``θ_i = βl · i/(n−1)`` en radianes; tolerancia 1e-12 absoluta (el doble tiene ~16 cifras,
  y el error del `float` crece con el ángulo: con βl = 10⁶ grados se usa 1e-9);
* contra la evaluación directa de antes (`rf.smith.rotate_along_line` por punto): < 1e-20, y el
  primero, los resincronizados y el último, **idénticos**;
* el módulo se conserva (giro puro) y la longitud de cada punto no cambia.

`comprueba_roe` compara |Γ|² y trata como empate lo que difiere en menos de una parte en 10³⁰:
en una línea sin pérdidas sale la carga (índice 0), no un punto cualquiera.
"""

from __future__ import annotations

import cmath
import math
import random
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.circuits.anotaciones_vistas import comprueba_roe
from academic_core.domain.circuits.circuits.smith import _RESINCRONIZA, trayectoria_smith
from academic_core.domain.circuits.math.decimal_complex import DecimalComplex
from academic_core.domain.circuits.math.trig import make_context
from academic_core.domain.circuits.rf.smith import rotate_along_line

_PI = D("3.14159265358979323846264338327950288")


def _directo(gl, beta_l, n):
    """La implementación anterior, punto a punto (la referencia que se conserva)."""
    ctx, out = make_context(), []
    for i in range(n):
        f = D(str(beta_l)) * D(i) / D(n - 1)
        g = rotate_along_line(gl, DecimalComplex(D(0), f * _PI / D(180)), D(1), ctx)
        out.append((g.re, g.im, f))
    return out


_CASOS = [(("0.3", "0.4"), "180", 1000), (("-0.5", "0"), "90", 12), (("0.99", "-0.1"), "-720", 3001),
          (("0", "0"), "45", 5), (("0.2", "0.1"), "0", 4), (("0.6", "0"), "1e6", 600),
          (("0.1", "0.7"), "33.3", 2), (("-0.25", "-0.25"), "359.99", _RESINCRONIZA + 1),
          (("0.5", "0.5"), "1e-6", 300)]


@pytest.mark.parametrize("gamma, beta_l, n", _CASOS)
def test_igual_que_la_evaluacion_directa(gamma, beta_l, n):
    gl = DecimalComplex(D(gamma[0]), D(gamma[1]))
    nuevo = trayectoria_smith(gl, D(beta_l), pasos=n)
    viejo = _directo(gl, beta_l, n)
    assert len(nuevo) == n
    for i, (p, (re, im, f)) in enumerate(zip(nuevo, viejo, strict=True)):
        assert p.longitud == f
        if i % _RESINCRONIZA == 0 or i == n - 1:
            assert (p.re, p.im) == (re, im), i
        else:
            assert abs(p.re - re) < D("1e-20") and abs(p.im - im) < D("1e-20"), i


@pytest.mark.parametrize("gamma, beta_l, n", _CASOS)
def test_contra_cmath(gamma, beta_l, n):
    gl = complex(float(gamma[0]), float(gamma[1]))
    tol = 1e-9 if abs(float(beta_l)) > 1e4 else 1e-12
    r = trayectoria_smith(DecimalComplex(D(gamma[0]), D(gamma[1])), D(beta_l), pasos=n)
    for i, p in enumerate(r):
        theta = math.radians(float(beta_l) * i / (n - 1))
        esperado = gl * cmath.exp(-2j * theta)
        assert abs(complex(float(p.re), float(p.im)) - esperado) < tol, (i, p, esperado)


def test_aleatorios_contra_cmath_y_modulo_constante():
    rnd = random.Random(1611)
    for _ in range(30):
        m, a = rnd.uniform(0, 0.999), rnd.uniform(-math.pi, math.pi)
        gl = cmath.rect(m, a)
        bl, n = rnd.uniform(-1440, 1440), rnd.randint(2, 2000)
        g = DecimalComplex(D(repr(gl.real)), D(repr(gl.imag)))
        r = trayectoria_smith(g, D(repr(bl)), pasos=n)
        m2 = g.re * g.re + g.im * g.im
        for i, p in enumerate(r):
            esperado = gl * cmath.exp(-2j * math.radians(bl * i / (n - 1)))
            assert abs(complex(float(p.re), float(p.im)) - esperado) < 1e-12
            assert abs(p.re * p.re + p.im * p.im - m2) < D("1e-25")


def test_menos_de_dos_puntos_sigue_rechazandose():
    with pytest.raises(ValueError):
        trayectoria_smith(DecimalComplex(D("0.1"), D(0)), D(10), pasos=1)


def test_sin_perdidas_el_maximo_es_la_carga():
    g = DecimalComplex(D("0.3"), D("0.4"))
    for n in (24, 10_000):
        r = comprueba_roe((g,) + trayectoria_smith(g, D(180), pasos=n))
        assert r.indice == 0, (n, r.indice)                    # antes: 3 y 748
        assert abs(r.gamma_max - D("0.5")) < D("1e-25")


def test_empate_solo_por_debajo_de_una_parte_en_1e30():
    from decimal import localcontext
    base = D("0.25")                                            # |Γ|² de 0,5
    with localcontext() as ctx:
        ctx.prec = 60
        poco = (base * (1 + D("1e-31"))).sqrt()
        mucho = (base * (1 + D("1e-28"))).sqrt()
    assert comprueba_roe([(D("0.5"), D(0)), (poco, D(0))]).indice == 0
    assert comprueba_roe([(D("0.5"), D(0)), (mucho, D(0))]).indice == 1
    assert comprueba_roe([(D(0), D(0)), (D("1e-20"), D(0))]).indice == 1   # desde |Γ| = 0
