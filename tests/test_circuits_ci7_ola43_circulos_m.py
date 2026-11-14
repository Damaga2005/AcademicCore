# SPDX-License-Identifier: MIT
"""CI-7 ola 43 (§8.9.1, «Nyquist: círculos M (opc.)»).

Oráculos (no son el código probado):

* ``circulo_m``: los dos cortes con el eje real de ``|x| = M·|1 + x|``,
  ``x = M/(1 − M)`` y ``x = −M/(1 + M)``, despejados aquí con ``mpmath``; el
  centro es su media y el radio la mitad de su distancia. Además, puntos del
  círculo evaluados con ``mpmath`` cumplen ``|L/(1+L)| = M`` a 10⁻⁴⁰.
* ``trazos_m``: los puntos de los arcos son exactamente las muestras del
  círculo que caen en la caja (recuento por fuerza bruta aquí).
* ``m_r``: fuerza bruta con ``Fraction``; y el lazo de segundo orden
  ``L = ωn²/(s(s + 2ζωn))``, cuyo lazo cerrado tiene
  ``M_r = 1/(2ζ√(1 − ζ²))`` (fórmula de libro): la muestra no lo pasa y se
  acerca con una rejilla densa.
"""

from __future__ import annotations

import math
import os
import random
from decimal import Decimal as D
from fractions import Fraction as F

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import mpmath
import pytest

from academic_core.domain.circuits.circuits.circulos_m import (
    Caja, caja, circulo_m, m_r, parsea_m, trazos_m,
)
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida

mpmath.mp.dps = 60


@pytest.fixture(autouse=True)
def _precision_mpmath():
    """Otras pruebas de la misma sesión cambian ``mpmath.mp.dps`` (global): el
    oráculo trabaja a 60 cifras pase lo que pase antes."""
    with mpmath.workdps(60):
        yield


def _mp(d):
    return mpmath.mpf(str(d))


def test_circulo_contra_cortes_con_el_eje_real():
    r = random.Random(43)
    for _ in range(200):
        m_db = D(r.randint(-400, 400)) / 20
        if m_db == 0:
            continue
        m = mpmath.power(10, _mp(m_db) / 20)
        x1, x2 = m / (1 - m), -m / (1 + m)
        forma, cx, rad = circulo_m(m_db)
        assert forma == "circulo"
        assert abs(_mp(cx) - (x1 + x2) / 2) < mpmath.mpf("1e-40")
        assert abs(_mp(rad) - abs(x1 - x2) / 2) < mpmath.mpf("1e-40")
        for k in range(8):
            th = 2 * mpmath.pi * k / 8 + mpmath.mpf("0.1")
            L = mpmath.mpc(_mp(cx) + _mp(rad) * mpmath.cos(th), _mp(rad) * mpmath.sin(th))
            assert abs(abs(L / (1 + L)) - m) < mpmath.mpf("1e-40")
    assert circulo_m(0) == ("recta", D("-0.5"))
    # M < 1 rodea el origen por la derecha, M > 1 rodea −1
    assert circulo_m(-6)[1] > 0 and circulo_m(6)[1] < -1


def test_trazos_dentro_de_la_caja_y_recuento():
    r = random.Random(44)
    for _ in range(40):
        m_db = D(r.choice([-12, -6, -3, -1, 1, 2, 3, 6, 12]))
        cj = Caja(D(r.randint(-40, 0)) / 10, D(r.randint(1, 30)) / 10,
                  D(r.randint(-30, -1)) / 10, D(r.randint(1, 30)) / 10)
        n = 181
        trazos = trazos_m(m_db, cj, n=n)
        _f, cx, rad = circulo_m(m_db)
        dentro = 0
        for k in range(n):
            th = 2 * mpmath.pi * k / n
            x, y = _mp(cx) + _mp(rad) * mpmath.cos(th), _mp(rad) * mpmath.sin(th)
            # lejos del borde (el redondeo puede caer a un lado u otro)
            dentro += (_mp(cj.x_min) <= x <= _mp(cj.x_max) and _mp(cj.y_min) <= y <= _mp(cj.y_max))
        pts = [p for t in trazos for p in t]
        assert all(cj.dentro(x, y) for x, y in pts)
        unicos = {(round(float(x), 12), round(float(y), 12)) for x, y in pts}
        # un arco aislado de una sola muestra se descarta (no es una línea)
        assert dentro - len(trazos) - 2 <= len(unicos) <= dentro
        m = mpmath.power(10, _mp(m_db) / 20)
        for x, y in pts:
            L = mpmath.mpc(_mp(x), _mp(y))
            assert abs(abs(L / (1 + L)) - m) < mpmath.mpf("1e-35")
    # el círculo entero en la caja: un trazo cerrado
    grande = Caja(D(-10), D(10), D(-10), D(10))
    (t,) = trazos_m(6, grande)
    assert t[0] == t[-1] and len(t) == 362
    # una caja que solo atrapa una muestra (θ = 0): un punto no es una línea
    _f, cx, rad = circulo_m(6)
    eps = D("1e-6")
    sola = Caja(cx + rad - eps, cx + rad + eps, -eps, eps)
    assert sola.dentro(cx + rad, D(0)) and trazos_m(6, sola) == ()
    # la recta de 0 dB va de borde a borde; fuera de la caja, nada
    assert trazos_m(0, grande) == (((D("-0.5"), D(-10)), (D("-0.5"), D(10))),)
    assert trazos_m(0, Caja(D(0), D(1), D(0), D(1))) == ()
    assert trazos_m(6, Caja(D(5), D(6), D(5), D(6))) == ()


def test_arco_que_cruza_theta_cero_no_se_parte():
    # M = −6 dB: centro 0,335, radio 0,669; la caja corta la parte de la izquierda
    cj = Caja(D("0.2"), D(3), D(-3), D(3))
    trazos = trazos_m(-6, cj)
    assert len(trazos) == 1
    xs = [float(x) for x, _y in trazos[0]]
    ys = [float(y) for _x, y in trazos[0]]
    # el arco sigue el círculo sin saltos: pasos pequeños entre muestras consecutivas
    assert max(math.hypot(a - c, b - d) for a, b, c, d in zip(xs, ys, xs[1:], ys[1:])) < 0.05
    assert min(ys) < 0 < max(ys)


def test_caja():
    c = caja([(D(1), D(0)), (D(-3), D(2))], (D(-1), D(0)))
    assert c == Caja(D("-3.4"), D("1.4"), D("-0.2"), D("2.2"))
    plana = caja([(D(2), D(0))], (D(-1), D(0)))
    assert plana.y_min == D("-0.5") and plana.y_max == D("0.5")


def test_m_r_fuerza_bruta():
    r = random.Random(45)
    for _ in range(200):
        pts = [(F(r.randint(-40, 40), 10), F(r.randint(-40, 40), 10)) for _ in range(r.randint(1, 30))]
        pts = [p for p in pts if p != (F(-1), F(0))]
        if not pts:
            continue
        m2 = [(x * x + y * y) / ((1 + x) ** 2 + y * y) for x, y in pts]
        i = m2.index(max(m2))
        pico = m_r([(D(x.numerator) / D(x.denominator), D(y.numerator) / D(y.denominator))
                    for x, y in pts])
        assert pico.indice == i
        if m2[i] > 0:
            assert abs(_mp(pico.m_db) - 10 * mpmath.log10(mpmath.mpf(m2[i].numerator) / m2[i].denominator)) < mpmath.mpf("1e-40")
    assert m_r([]) is None
    assert m_r([(D(0), D(1)), (D(-1), D(0))]).m_db is None
    with pytest.raises(EntradaInvalida):
        m_r([(0.5, D(0))])


def test_m_r_segundo_orden_contra_la_formula():
    zeta = 0.3
    exacto = 20 * math.log10(1 / (2 * zeta * math.sqrt(1 - zeta ** 2)))
    pts = []
    for k in range(1, 20001):
        w = 0.5 + k * 1e-4 * 1.0
        L = 1 / (1j * w * (1j * w + 2 * zeta))
        pts.append((D(repr(L.real)), D(repr(L.imag))))
    pico = m_r(pts)
    assert float(pico.m_db) <= exacto + 1e-12
    assert float(pico.m_db) == pytest.approx(exacto, abs=1e-6)


def test_parsea_m():
    assert parsea_m("-3, 0; 3") == (D(-3), D(0), D(3))
    assert parsea_m("−6") == (D(-6),)
    assert parsea_m("") == ()
    for malo in ("a", "3, 3", "inf", "nan"):
        with pytest.raises(EntradaInvalida):
            parsea_m(malo)


# ── la vista ────────────────────────────────────────────────────────────────


def _nyquist_segundo_orden(zeta=0.3):
    from academic_core.domain.circuits.circuits.nyquist import nyquist_desde_bode
    from academic_core.domain.circuits.lab.model import BodeData, BodePointData
    pts = []
    for k in range(1201):
        f = 10 ** (-2 + 3 * k / 1200)
        w = 2 * math.pi * f
        h = 1 / (1j * w * (1j * w + 2 * zeta))
        pts.append(BodePointData(D(repr(f)), D(repr(20 * math.log10(abs(h)))), None,
                                 D(repr(math.atan2(h.imag, h.real)))))
    return nyquist_desde_bode(BodeData(tuple(pts), None, None, None, "L(jω)"))


def test_vista_dibuja_los_circulos(qtbot):
    from academic_core.ui.nyquist import NyquistPlot
    w = NyquistPlot()
    qtbot.addWidget(w)
    w.fijar(_nyquist_segundo_orden())
    assert not any(c.nombre.startswith("M = ") for c in w.grafica.curvas)
    assert w.etiqueta_m.text() == ""
    w.valores_m.setText("-3, 0, 3, 6")
    w.ver_m.setChecked(True)
    nombres = {c.nombre for c in w.grafica.curvas}
    assert {"M = -3 dB", "M = 0 dB", "M = 3 dB", "M = 6 dB"} <= nombres
    tray = [c for c in w.grafica.curvas if c.nombre in ("H(jω)", "H(−jω)")]
    cj = caja([p for c in tray for p in c.puntos], (D(-1), D(0)))
    for c in w.grafica.curvas:
        if c.nombre.startswith("M = "):
            assert all(cj.dentro(x, y) for x, y in c.puntos)
            m = 10 ** (float(c.nombre.split()[2]) / 20)
            for x, y in c.puntos:
                L = complex(float(x), float(y))
                assert abs(abs(L / (1 + L)) - m) < 1e-9
    # M_r de las muestras: por debajo del de libro y cerca
    exacto = 20 * math.log10(1 / (2 * 0.3 * math.sqrt(1 - 0.09)))
    assert float(w.pico_m.m_db) <= exacto + 1e-9
    assert float(w.pico_m.m_db) == pytest.approx(exacto, abs=0.05)
    assert "M_r =" in w.etiqueta_m.text() and "ganancia de lazo" in w.etiqueta_m.text()
    assert any(m.etiqueta.startswith("M_r") for m in w.grafica.marcadores)
    # el margen de módulo no ve los círculos (sigue siendo de la trayectoria)
    d_sin = w.margen.distancia
    w.ver_m.setChecked(False)
    assert w.margen.distancia == d_sin
    w.ver_m.setChecked(True)
    # un círculo que no entra en el encuadre se dice: una trayectoria lejos, a
    # la izquierda de −1, y M = −40 dB (un círculo minúsculo junto al origen)
    from types import SimpleNamespace

    from academic_core.domain.circuits.circuits.nyquist import PuntoNyquist
    lejos = SimpleNamespace(puntos=tuple(PuntoNyquist(D(-10) + D(k) / 10, D(k % 3) / 10, D(k + 1))
                                         for k in range(10)))
    w.valores_m.setText("-40, 40")
    w.fijar(lejos)
    assert "fuera del encuadre: M = -40 dB" in w.etiqueta_m.text()
    assert any(c.nombre == "M = 40 dB" for c in w.grafica.curvas)
    w.fijar(_nyquist_segundo_orden())
    w.valores_m.setText("3, 3")
    w.valores_m.editingFinished.emit()
    assert "no válidos" in w.etiqueta_m.text()
    assert not any(c.nombre.startswith("M = ") for c in w.grafica.curvas)
