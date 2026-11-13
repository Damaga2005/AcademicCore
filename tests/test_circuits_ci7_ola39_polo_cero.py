# SPDX-License-Identifier: MIT
"""CI-7 ola 39 (§8.9.1): polo-cero arrastrable (dominio).

Oráculos (no son el código probado):

* Paso bajo de 2.º orden ``ωn²/(s² + 2ζωn s + ωn²)``: módulo, fase y escalón
  en **forma cerrada** con ``math`` (el dominio usa ``ZPK`` y fracciones parciales
  con ``Decimal``).
* Sistema de 1.er orden ``1/(τs + 1)``: ``|H| = 1/√(1+(ωτ)²)``, escalón
  ``1 − e^(−t/τ)``.
* Cero real: ``(1 + s/a)/(1 + s/p)``: módulo y fase en forma cerrada.
* ``H(0) = 1`` para cualquier colocación (la ganancia se normaliza).
"""

from __future__ import annotations

import math
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.polo_cero import SistemaPC, bode, escalon


def _par(zeta, wn):
    re = -zeta * wn
    im = wn * math.sqrt(1 - zeta * zeta)
    return ((D(repr(re)), D(repr(im))), (D(repr(re)), D(repr(-im))))


@pytest.mark.parametrize("zeta,wn", [(0.1, 100.0), (0.3, 628.3), (0.7, 50.0), (0.95, 1000.0)])
def test_bode_de_2o_orden_contra_forma_cerrada(zeta, wn):
    s = SistemaPC(_par(zeta, wn))
    fr = [D(repr(wn / (2 * math.pi) * 10 ** (k / 10))) for k in range(-20, 21)]
    r = bode(s, fr)
    for f, db, fase in zip(fr, r.db, r.fase_rad):
        w = 2 * math.pi * float(f) / wn
        assert float(db) == pytest.approx(20 * math.log10(1 / math.hypot(1 - w * w, 2 * zeta * w)), abs=1e-6)
        # fase desenvuelta: de 0 a −π, continua
        assert float(fase) == pytest.approx(-math.atan2(2 * zeta * w, 1 - w * w), abs=1e-6)
    assert all(a >= b - D("1e-12") for a, b in zip(r.fase_rad, r.fase_rad[1:]))   # monótona decreciente
    assert float(r.fase_rad[-1]) > -math.pi - 1e-9


@pytest.mark.parametrize("zeta,wn", [(0.1, 100.0), (0.5, 200.0), (0.9, 80.0)])
def test_escalon_de_2o_orden_contra_forma_cerrada(zeta, wn):
    s = SistemaPC(_par(zeta, wn))
    ts = [D(k) / D(1000) * D("0.5") for k in range(0, 201, 4)]
    t, v, tags = escalon(s, ts)
    wd = wn * math.sqrt(1 - zeta ** 2)
    for tt, vv in zip(t, v):
        x = float(tt)
        esperado = 1 - math.exp(-zeta * wn * x) * (math.cos(wd * x) + zeta / math.sqrt(1 - zeta ** 2) * math.sin(wd * x))
        assert float(vv) == pytest.approx(esperado, abs=1e-9)
    assert any(tag.startswith("final-value-ok:1") for tag in tags)


def test_primer_orden_y_ganancia_en_continua():
    tau = 0.02
    s = SistemaPC(((D(repr(-1 / tau)), D(0)),))
    assert s.ganancia() == D(repr(1 / tau))             # H(0) = K/p = 1
    r = bode(s, [D(1), D(10), D(100)])
    for f, db in zip((1, 10, 100), r.db):
        w = 2 * math.pi * f * tau
        assert float(db) == pytest.approx(-10 * math.log10(1 + w * w), abs=1e-9)
    _, v, _ = escalon(s, [D("0.01"), D("0.05")])
    assert float(v[0]) == pytest.approx(1 - math.exp(-0.01 / tau), abs=1e-12)


def test_cero_real_contra_forma_cerrada():
    a, p = 50.0, 200.0                                  # H = (1 + s/a)/(1 + s/p)
    s = SistemaPC(((D(repr(-p)), D(0)),), ((D(repr(-a)), D(0)),))
    assert float(s.ganancia()) == pytest.approx(p / a, rel=1e-12)
    fr = [D(1), D(10), D(100), D(1000)]
    r = bode(s, fr)
    for f, db, fase in zip(fr, r.db, r.fase_rad):
        w = 2 * math.pi * float(f)
        h = complex(1, w / a) / complex(1, w / p)
        assert float(db) == pytest.approx(20 * math.log10(abs(h)), abs=1e-9)
        assert float(fase) == pytest.approx(math.atan2(h.imag, h.real), abs=1e-9)


@pytest.mark.parametrize("semilla", range(15))
def test_h0_es_uno_en_sistemas_aleatorios(semilla):
    import random
    r = random.Random(semilla)
    a, b = -D(r.randint(1, 50)), -D(r.randint(1, 50))
    wn = D(r.randint(10, 300))
    zeta = D(r.randint(5, 95)) / 100
    par = ((-zeta * wn, wn * (1 - zeta * zeta).sqrt()), (-zeta * wn, -wn * (1 - zeta * zeta).sqrt()))
    cero = ((-D(r.randint(1, 40)), D(0)),)
    s = SistemaPC(((a, D(0)), (b, D(0))) + par, cero)
    h0 = bode(s, [D("1e-9")])
    assert abs(float(h0.db[0])) < 1e-6                  # |H(j·2π·1e-9)| ≈ 1
    _, v, tags = escalon(s, [D(60)])
    assert float(v[0]) == pytest.approx(1.0, abs=1e-5)


def test_estado_estable_marginal_inestable():
    assert SistemaPC(((D(-1), D(0)),)).estado() == "estable"
    assert SistemaPC(((D(0), D(1)), (D(0), D(-1)))).estado() == "marginal"
    assert SistemaPC(((D("0.1"), D(1)), (D("0.1"), D(-1)))).estado() == "inestable"
    assert SistemaPC(((D(-1), D(0)), (D(2), D(0)))).estado() == "inestable"


def test_simetria_y_validaciones():
    with pytest.raises(EntradaInvalida):
        SistemaPC(((D(-1), D(2)),))                     # complejo sin conjugado
    with pytest.raises(EntradaInvalida):
        SistemaPC(((D(-1), D(2)), (D(-2), D(-2))))      # conjugado que no es el suyo
    with pytest.raises(EntradaInvalida):
        SistemaPC(())
    with pytest.raises(EntradaInvalida):
        SistemaPC(((D(-1), D(0)),), ((D(-1), D(0)), (D(-2), D(0))))   # impropio
    with pytest.raises(EntradaInvalida):
        SistemaPC(((-1.0, D(0)),))                      # float
    with pytest.raises(EntradaInvalida):
        SistemaPC(((D("NaN"), D(0)),))
    with pytest.raises(EntradaInvalida):
        bode(SistemaPC(((D(-1), D(0)),)), [D(0)])


def test_mover_conserva_la_simetria():
    s = SistemaPC(((D(-1), D(0)), (D(-3), D(5)), (D(-3), D(-5))))
    # un polo real sigue real; solo cambia re
    m = s.mover("polo", 0, D(-7), D(99))
    assert m.polos[0] == (D(-7), D(0)) and m.polos[1:] == s.polos[1:]
    # un complejo arrastra a su conjugado a la imagen especular
    m = s.mover("polo", 1, D(-2), D(8))
    assert m.polos[1] == (D(-2), D(8)) and m.polos[2] == (D(-2), D(-8))
    m = s.mover("polo", 2, D(-2), D(-8))                # arrastrar el conjugado: igual
    assert m.polos[1] == (D(-2), D(8)) and m.polos[2] == (D(-2), D(-8))
    # el original no cambia (inmutable)
    assert s.polos[1] == (D(-3), D(5))
    # un par no se vuelve real arrastrando a im = 0
    m = s.mover("polo", 1, D(-3), D(0))
    assert m.polos[1][1] != 0 and m.polos[2][1] == -m.polos[1][1]
    # cero
    s2 = SistemaPC(((D(-1), D(0)), (D(-2), D(0))), ((D(-5), D(0)),))
    assert s2.mover("cero", 0, D(-9), D(0)).ceros == ((D(-9), D(0)),)
    for malo in (("polo", 9), ("cero", 1), ("otro", 0)):
        with pytest.raises(EntradaInvalida):
            s2.mover(malo[0], malo[1], D(-1), D(0))


def test_mover_cambia_el_bode_y_el_escalon_como_dice_la_teoria():
    # alejar el polo del eje jω: más amortiguado → menos pico (Mp)
    s = SistemaPC(_par(0.2, 100.0))
    pico = lambda sis: max(float(v) for v in escalon(sis, [D(k) / 1000 for k in range(0, 300, 3)])[1])
    antes = pico(s)
    mas_lejos = s.mover("polo", 0, s.polos[0][0] * 3, s.polos[0][1])
    assert pico(mas_lejos) < antes
    assert mas_lejos.estado() == "estable"
    cruza = s.mover("polo", 0, D(5), s.polos[0][1])
    assert cruza.estado() == "inestable"


# -- parsea -------------------------------------------------------------------------
from academic_core.domain.circuits.circuits.polo_cero import parsea


def test_parsea_reales_complejos_y_conjugados():
    assert parsea("-10") == ((D(-10), D(0)),)
    assert parsea("-10 -3+4j") == ((D(-10), D(0)), (D(-3), D(4)), (D(-3), D(-4)))
    # si se escriben los dos conjugados, no se duplican
    assert parsea("-3+4j -3-4j") == ((D(-3), D(4)), (D(-3), D(-4)))
    assert parsea("-3-4j") == ((D(-3), D(4)), (D(-3), D(-4)))        # el representante lleva im > 0
    assert parsea("-2i") == ((D(0), D(2)), (D(0), D(-2)))
    assert parsea("j") == ((D(0), D(1)), (D(0), D(-1)))
    assert parsea("+5j; -1") == ((D(0), D(5)), (D(0), D(-5)), (D(-1), D(0)))
    assert parsea("1e2-2.5e1j") == ((D("1e2"), D(25)), (D("1e2"), D(-25)))
    assert parsea("-1,5 -2") == ((D("-1.5"), D(0)), (D(-2), D(0)))     # coma decimal
    assert parsea("-2 -2") == ((D(-2), D(0)), (D(-2), D(0)))           # polo doble
    assert parsea("") == () and parsea("  ;  ") == ()
    # lo que sale siempre se acepta como sistema real
    SistemaPC(parsea("-1 -3+4j 0.5-2j"))


@pytest.mark.parametrize("malo", ["abc", "3+", "1+2", "--3", "3j4", "inf", "nan", "1e999999999j"])
def test_parsea_rechaza_lo_que_no_es(malo):
    with pytest.raises(EntradaInvalida):
        parsea(malo)


def test_fase_desenvuelta_de_3er_orden_pasa_de_menos_pi():
    # 1/(s+1)³: fase = −3·atan(ω), llega a −3π/2 (el atan2 «crudo» saltaría de −π a +π)
    s = SistemaPC(((D(-1), D(0)),) * 3)
    fr = [D(repr(10 ** (k / 10) / (2 * math.pi))) for k in range(-20, 31)]
    r = bode(s, fr)
    for f, fase in zip(fr, r.fase_rad):
        w = 2 * math.pi * float(f)
        assert float(fase) == pytest.approx(-3 * math.atan(w), abs=1e-9)
    assert float(r.fase_rad[-1]) < -math.pi
