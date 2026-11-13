# SPDX-License-Identifier: MIT
"""CI-7 ola 29 (§8.9.1, §8.9.3): cursores A/B, pico y cruce de una forma de onda.

Oráculos (no son el código probado):

* La interpolación y las restas se rehacen con ``Fraction`` exacta sobre
  muestras racionales; el resultado ``Decimal`` (50 cifras) tiene que coincidir
  a 10⁻⁴⁰.
* El pico se compara con una **evaluación densa por fuerza bruta** de la recta
  a trozos (en ``Fraction``, con una rejilla que incluye los extremos), no con
  la regla «muestras más extremos» que usa el código.
* Cada cruce devuelto se comprueba **evaluando** la curva en él (vale el
  nivel) y el número de cruces contra el número de cambios de signo contado
  aparte.
* Una senoide muestreada: A y B separados un periodo dan ``1/Δt = f``.
"""

from __future__ import annotations

import os
import random
from decimal import Decimal
from fractions import Fraction

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.cursores import (
    cruces, lectura_ab, pico, siguiente_cruce, valor_en,
)

D = Decimal
TOL = Fraction(1, 10**40)


def _f(d) -> Fraction:
    return Fraction(d)


def _interp_frac(xs, ys, x):
    for i in range(len(xs)):
        if xs[i] == x:
            return ys[i]
        if xs[i] > x:
            return ys[i - 1] + (ys[i] - ys[i - 1]) * (x - xs[i - 1]) / (xs[i] - xs[i - 1])
    raise AssertionError


def _aleatoria(semilla, n=40):
    r = random.Random(semilla)
    xs, x = [], Fraction(0)
    for _ in range(n):
        x += Fraction(r.randint(1, 9), r.choice((1, 3, 7, 10)))
        xs.append(x)
    ys = [Fraction(r.randint(-50, 50), r.choice((1, 4, 9))) for _ in range(n)]
    puntos = tuple((D(p.numerator) / D(p.denominator) if p.denominator in (1, 4, 10) else p,
                    q) for p, q in zip(xs, ys))
    return xs, ys, puntos


@pytest.mark.parametrize("semilla", range(8))
def test_lectura_ab_contra_fraction(semilla):
    xs, ys, puntos = _aleatoria(semilla)
    r = random.Random(100 + semilla)
    for _ in range(10):
        a = xs[0] + (xs[-1] - xs[0]) * Fraction(r.randint(0, 997), 997)
        b = xs[0] + (xs[-1] - xs[0]) * Fraction(r.randint(0, 997), 997)
        if a == b:
            continue
        lec = lectura_ab(puntos, a, b)
        ya, yb = _interp_frac(xs, ys, a), _interp_frac(xs, ys, b)
        assert abs(_f(lec.ya) - ya) < TOL
        assert abs(_f(lec.yb) - yb) < TOL
        assert abs(_f(lec.dt) - (b - a)) < TOL
        assert abs(_f(lec.dv) - (yb - ya)) < TOL
        assert abs(_f(lec.pendiente) - (yb - ya) / (b - a)) < Fraction(1, 10**35)
        assert abs(_f(lec.inverso_dt) - 1 / (b - a)) < Fraction(1, 10**35)
        assert lec.avisos == ()


def test_periodo_de_una_senoide_da_la_frecuencia():
    import mpmath
    with mpmath.workdps(60):
        f = 1000
        n = 400
        ts = [Fraction(k, 100 * f) for k in range(n)]          # 100 muestras/periodo
        puntos = tuple((t, D(str(mpmath.sin(2 * mpmath.pi * f * mpmath.mpf(t.numerator)
                                                / t.denominator)))) for t in ts)
    lec = lectura_ab(puntos, ts[25], ts[125])                  # un periodo
    assert lec.inverso_dt == D(f)
    assert abs(lec.dv) < D("1e-50")                            # misma fase
    # el pico de la primera vuelta es el de la muestra a un cuarto de periodo
    x, y = pico(puntos, ts[0], ts[99])
    assert x == ts[25] and y == D(1)
    # el cruce por 0 subiendo tras A = 0.0001 s es el del periodo siguiente
    assert siguiente_cruce(puntos, 0, ts[10], sentido="sube") == D(1) / 1000


@pytest.mark.parametrize("semilla", range(8))
@pytest.mark.parametrize("tipo", ["max", "min"])
def test_pico_contra_evaluacion_densa(semilla, tipo):
    xs, ys, puntos = _aleatoria(semilla)
    r = random.Random(200 + semilla)
    a = xs[0] + (xs[-1] - xs[0]) * Fraction(r.randint(0, 400), 1000)
    b = xs[0] + (xs[-1] - xs[0]) * Fraction(r.randint(600, 1000), 1000)
    x, y = pico(puntos, a, b, tipo=tipo)
    # fuerza bruta: 4000 puntos uniformes + las muestras del tramo
    rejilla = [a + (b - a) * Fraction(k, 4000) for k in range(4001)]
    rejilla += [xi for xi in xs if a <= xi <= b]
    valores = [_interp_frac(xs, ys, t) for t in rejilla]
    extremo = max(valores) if tipo == "max" else min(valores)
    assert abs(_f(y) - extremo) < TOL
    assert a <= _f(x) <= b
    assert abs(_f(valor_en(puntos, x)) - _f(y)) < TOL


@pytest.mark.parametrize("semilla", range(8))
def test_cruces_evaluados_y_contados(semilla):
    xs, ys, puntos = _aleatoria(semilla, n=60)
    nivel = Fraction(3, 7)
    encontrados = cruces(puntos, nivel)
    for x in encontrados:
        assert abs(_f(valor_en(puntos, x)) - nivel) < TOL
    # cambios de signo estrictos (las y aleatorias, con denominador 1, 4 o 9,
    # nunca valen 3/7: ninguna muestra cae en el nivel)
    signos = [(y > nivel) - (y < nivel) for y in ys if y != nivel]
    esperados = sum(1 for s0, s1 in zip(signos, signos[1:]) if s0 != s1)
    assert len(encontrados) == esperados
    assert list(encontrados) == sorted(encontrados)
    subidas = cruces(puntos, nivel, sentido="sube")
    bajadas = cruces(puntos, nivel, sentido="baja")
    assert sorted(subidas + bajadas) == list(encontrados)
    for x in subidas:
        # (en Fraction: x + 1e-30 en Decimal se redondearía a 28 cifras)
        assert _f(valor_en(puntos, _f(x) + Fraction(1, 10**30))) > nivel


def test_salto_fuera_de_traza_y_dt_cero():
    puntos = ((0, 0), (1, 0), (1, 5), (2, 5))
    lec = lectura_ab(puntos, 1, 2)
    assert lec.ya == 0                       # límite por la izquierda
    assert any("salto" in a for a in lec.avisos)
    lec = lectura_ab(puntos, -1, 3)
    assert lec.ya is None and lec.yb is None and lec.dv is None
    assert lec.pendiente is None and lec.inverso_dt == D(1) / 4
    assert sum("fuera" in a for a in lec.avisos) == 2
    lec = lectura_ab(puntos, D("0.5"), D("0.5"))
    assert lec.dt == 0 and lec.pendiente is None and lec.inverso_dt is None
    assert valor_en(puntos, 3) is None
    assert pico(puntos, 5, 9) is None
    assert pico(puntos, 2, 0) == (D(1), 5) or pico(puntos, 2, 0)[1] == 5


def test_toca_y_vuelve_no_cruza():
    puntos = ((0, 0), (1, 2), (2, 0), (3, 2), (4, 0))
    assert cruces(puntos, 2) == ()
    assert cruces(puntos, 1) == (D("0.5"), D("1.5"), D("2.5"), D("3.5"))
    # declarado (la misma regla que §8.9.4): llegar al nivel en la última
    # muestra cuenta como cruce
    assert cruces(puntos[:4], 2) == (D(3),)


@pytest.mark.parametrize("malo", [
    lambda: lectura_ab(((0, 0), (1, 1)), 0.5, 1),
    lambda: valor_en(((0.0, 0), (1, 1)), 0),
    lambda: valor_en(((1, 0), (0, 1)), 0),
    lambda: valor_en(((0, 0), (1,)), 0),
    lambda: valor_en(((0, 0), (1, 1)), "abc"),
    lambda: valor_en(((0, 0), (1, 1)), D("NaN")),
    lambda: pico(((0, 0), (1, 1)), tipo="medio"),
    lambda: cruces(((0, 0), (1, 1)), 0, sentido="arriba"),
])
def test_entradas_invalidas(malo):
    with pytest.raises(EntradaInvalida):
        malo()


# -- la vista -----------------------------------------------------------------

def _scope():
    from academic_core.domain.circuits.lab.model import ScopeChannelData, ScopeData
    ts = tuple(D(k) / 1000 for k in range(50))
    v1 = tuple(D(k % 10) / 10 for k in range(50))          # diente de sierra
    v2 = tuple(D(5) - D(k) / 10 for k in range(50))         # rampa que baja
    c1 = ScopeChannelData("vout", ts, v1, v1, v1, (False,) * 50, "V")
    c2 = ScopeChannelData("vin", ts, v2, v2, v2, (False,) * 50, "V")
    return ScopeData((c1, c2), (ts[0], ts[-1]), trigger_time=D(0))


@pytest.fixture
def osc(qtbot):
    from academic_core.ui.scope import ScopePlot
    v = ScopePlot()
    qtbot.addWidget(v)
    v.fijar(_scope())
    return v


def test_vista_sin_cursores_solo_disparo(osc):
    assert [c.etiqueta for c in osc.grafica.cursores] == ["disparo"]
    assert "sin poner" in osc.etiqueta_cursores.text()


def test_vista_lectura_ab(osc):
    osc.cursor_a.setText("0.002")
    osc.cursor_b.setText("0.006")
    osc._repinta()
    assert [c.etiqueta for c in osc.grafica.cursores] == ["disparo", "A", "B"]
    lec = osc.lectura_ab
    assert (lec.ya, lec.yb, lec.dt, lec.dv) == (D("0.2"), D("0.6"), D("0.004"), D("0.4"))
    assert lec.pendiente == 100 and lec.inverso_dt == 250
    texto = osc.etiqueta_cursores.text()
    assert "Δt = 0.004" in texto and "1/Δt = 250 Hz" in texto


def test_vista_canal_dos(osc):
    osc.canal_cursores.setCurrentIndex(1)
    osc.cursor_a.setText("0")
    osc.cursor_b.setText("0.01")
    osc._repinta()
    assert osc.lectura_ab.dv == -1 and osc.lectura_ab.pendiente == -100


def test_vista_pico_y_cruce(osc):
    osc.cursor_a.setText("0.010")
    osc.cursor_b.setText("0.019")
    osc.boton_pico_max.click()
    assert D(osc.cursor_a.text()) == D("0.019")
    osc.cursor_a.setText("0.010")
    osc.nivel_cruce.setText("0.45")
    osc.boton_cruce.click()
    assert D(osc.cursor_b.text()) == D("0.0145")
    osc.nivel_cruce.setText("7")
    osc.boton_cruce.click()
    assert "no hay cruce" in osc.etiqueta_cursores.text()


def test_vista_error_no_revienta(osc):
    osc.cursor_a.setText("abc")
    osc.cursor_b.setText("0.001")
    osc._repinta()
    assert "no es un número" in osc.etiqueta_cursores.text()
    assert osc.lectura_ab is None


def test_empate_gana_la_primera_ocurrencia():
    meseta = ((0, 0), (1, 3), (2, 3), (3, 0), (4, -1), (5, -1))
    assert pico(meseta, tipo="max") == (D(1), 3)
    assert pico(meseta, tipo="min") == (D(4), -1)


def test_siguiente_cruce_es_estrictamente_posterior():
    puntos = ((0, -1), (1, 1), (2, -1), (3, 1))
    assert cruces(puntos, 0) == (D("0.5"), D("1.5"), D("2.5"))
    assert siguiente_cruce(puntos, 0, D("0.5")) == D("1.5")
    assert siguiente_cruce(puntos, 0, D("2.5")) is None


def test_float_se_rechaza_con_su_motivo():
    with pytest.raises(EntradaInvalida, match="float"):
        lectura_ab(((0, 0), (1, 1)), 0.5, 1)
