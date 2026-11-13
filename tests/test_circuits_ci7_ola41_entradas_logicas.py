# SPDX-License-Identifier: MIT
"""CI-7 ola 41 (§8.9.1): entradas lógicas independientes (dominio
``circuits.entradas_logicas``).

Oráculos (no son el código probado):

* ``nivel_logico``: la recta a trozos evaluada con ``Fraction`` en una rejilla
  densa (que excluye los instantes de cambio del dominio) y clasificada aquí con
  ``V_IL``/``V_IH``; en cada instante de cambio la curva vale **exactamente** un
  umbral.
* diferencial: los cambios coinciden con los cruces de ``V_IL`` y ``V_IH`` de
  ``cursores.cruces`` (otra implementación, ola 29).
* ``bus``: el valor de cada punto de la rejilla compuesto aquí bit a bit.
* CSV: retención de orden cero escrita a mano.
"""

from __future__ import annotations

import random
from decimal import Decimal as D
from fractions import Fraction as F

import pytest

from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.cursores import cruces
from academic_core.domain.circuits.circuits.entradas_logicas import (
    FAMILIAS, Logico, TramoBus, bus, formatea, importa_logico_csv, nivel_logico,
    parsea_asignaciones, umbrales,
)


def _fr(d) -> F:
    return F(str(d))


def _valor(xs, ys, t):
    for i in range(1, len(xs)):
        if xs[i - 1] <= t <= xs[i] and xs[i] > xs[i - 1]:
            return ys[i - 1] + (ys[i] - ys[i - 1]) * (t - xs[i - 1]) / (xs[i] - xs[i - 1])
    return None


def _clase(v, vil, vih):
    return "0" if v <= vil else ("1" if v >= vih else "X")


def _traza(r, n):
    xs = sorted({F(r.randint(0, 400), 10) for _ in range(n)})
    ys = [F(r.randint(-10, 60), 10) for _ in xs]
    return xs, ys


def test_nivel_logico_contra_rejilla():
    r = random.Random(41)
    vil, vih = F(8, 10), F(2)
    for _ in range(60):
        xs, ys = _traza(r, r.randint(2, 14))
        if len(xs) < 2:
            continue
        lg = nivel_logico([(D(str(float(x))), D(str(float(y)))) for x, y in zip(xs, ys)],
                          D("0.8"), D("2"))
        cambios = {_fr(t) for t, _a, _b in lg.transiciones}
        # cobertura: los tramos tapan [x0, xn] sin huecos ni solapes
        assert _fr(lg.tramos[0][0]) == xs[0] and _fr(lg.tramos[-1][1]) == xs[-1]
        for a, b in zip(lg.tramos, lg.tramos[1:]):
            assert a[1] == b[0] and a[2] != b[2]
        for k in range(1, 3000):
            t = xs[0] + (xs[-1] - xs[0]) * F(k, 3000)
            if t in cambios:
                continue
            v = _valor(xs, ys, t)
            if v is None:
                continue
            esperado = _clase(v, vil, vih)
            obtenido = lg.nivel_en(D(t.numerator) / D(t.denominator))
            # cerca de un cambio la conversión a Decimal puede caer al otro lado
            if any(abs(t - c) < F(1, 10**30) for c in cambios):
                continue
            assert obtenido == esperado, (t, v)
        # en cada cambio la recta vale exactamente un umbral (salvo saltos en
        # una muestra, donde el cambio cae en la abscisa)
        for t, _a, _b in lg.transiciones:
            tf = _fr(t)
            if tf in xs:
                continue
            v = _valor(xs, ys, tf)
            assert min(abs(v - vil), abs(v - vih)) < F(1, 10**40)


def test_diferencial_contra_cruces():
    r = random.Random(42)
    for _ in range(40):
        xs, ys = _traza(r, 10)
        pts = [(D(str(float(x))), D(str(float(y)))) for x, y in zip(xs, ys)]
        if len(pts) < 2:
            continue
        lg = nivel_logico(pts, D("0.8"), D("2"))
        esperados = sorted(set(cruces(pts, D("0.8"))) | set(cruces(pts, D("2"))))
        obtenidos = [t for t, _a, _b in lg.transiciones]
        # cada cambio es un cruce (los cruces que solo tocan el umbral no cambian el nivel)
        for t in obtenidos:
            assert any(abs(t - e) < D("1e-40") for e in esperados) or t in [p[0] for p in pts]


def test_senoide_con_banda_x():
    import math
    pts = [(D(k) / 1000, D(repr(2.5 + 2.5 * math.sin(2 * math.pi * k / 1000)))) for k in range(1001)]
    lg = nivel_logico(pts, D("0.8"), D("2"))
    # 1 → X → 0 → X → 1 por periodo: los cambios en asin((u−2,5)/2,5)/2π
    t1 = (math.pi - math.asin(-0.5 / 2.5)) / (2 * math.pi)       # 2,0 V bajando
    niveles = [n for _a, _b, n in lg.tramos]
    assert niveles == ["1", "X", "0", "X", "1"]
    assert float(lg.tramos[0][1]) == pytest.approx(t1, abs=1e-5)


def test_umbral_exacto_es_nivel_definido_y_bordes():
    lg = nivel_logico([(D(0), D("0.8")), (D(1), D("0.8"))], D("0.8"), D(2))
    assert lg.tramos == ((D(0), D(1), "0"),)
    lg = nivel_logico([(D(0), D(0)), (D(1), D(2)), (D(2), D(2))], D("0.8"), D(2))
    assert [n for *_t, n in lg.tramos] == ["0", "X", "1"]
    assert lg.tramos[1][1] == D(1)                # llega a V_IH en t = 1: desde ahí, 1
    # salto en una abscisa repetida
    lg = nivel_logico([(D(0), D(0)), (D(1), D(0)), (D(1), D(5)), (D(2), D(5))], D(1), D(2))
    assert lg.tramos == ((D(0), D(1), "0"), (D(1), D(2), "1"))
    assert nivel_logico([], D(1), D(2)).tramos == ()
    assert nivel_logico([(D(3), D(5))], D(1), D(2)).tramos == ((D(3), D(3), "1"),)
    assert lg.nivel_en(D(5)) is None and lg.nivel_en(D(-1)) is None
    with pytest.raises(EntradaInvalida):
        nivel_logico([(D(0), D(0))], D(2), D(1))
    with pytest.raises(EntradaInvalida):
        nivel_logico([(0.0, D(0))], D(1), D(2))


def test_familias_y_umbrales():
    assert umbrales("TTL (5 V)") == (D("0.8"), D("2.0"))
    assert umbrales("CMOS 5 V") == (D("1.5"), D("3.5"))      # 0,3·5 y 0,7·5
    assert umbrales("LVCMOS 1,8 V") == (D("0.63"), D("1.17"))  # 0,35·1,8 y 0,65·1,8
    assert umbrales("personalizada", "1", "1.5") == (D(1), D("1.5"))
    for nombre, (vil, vih, _d) in FAMILIAS.items():
        assert vil < vih, nombre
    with pytest.raises(EntradaInvalida):
        umbrales("ECL")
    with pytest.raises(EntradaInvalida):
        umbrales("personalizada", "2", "1")


def test_bus_contra_rejilla():
    r = random.Random(43)
    for _ in range(40):
        canales, fr = [], []
        for _b in range(r.randint(1, 4)):
            xs, ys = _traza(r, 12)
            xs = [F(0)] + [x for x in xs if 0 < x < 40] + [F(40)]
            ys = [F(r.randint(-10, 60), 10) for _ in xs]
            canales.append(nivel_logico([(D(str(float(x))), D(str(float(y))))
                                         for x, y in zip(xs, ys)], D("0.8"), D(2)))
            fr.append((xs, ys))
        tramos = bus(canales)
        assert tramos[0].t_ini == 0 and tramos[-1].t_fin == 40
        for k in range(1, 800):
            t = F(k, 20) + F(1, 97)
            bits = ""
            for xs, ys in reversed(fr):
                bits += _clase(_valor(xs, ys, t), F(8, 10), F(2))
            td = D(t.numerator) / D(t.denominator)
            tr = next(x for x in tramos if x.t_ini <= td <= x.t_fin)
            if any(abs(td - c) < D("1e-20") for x in tramos for c in (x.t_ini, x.t_fin)):
                continue
            assert tr.bits == bits
            assert tr.valor == (None if "X" in bits else int(bits, 2))


def test_bus_formato_y_bordes():
    t = TramoBus(D(0), D(1), 10, "1010")
    assert (formatea(t, "hex"), formatea(t, "dec"), formatea(t, "bin")) == ("0xA", "10", "1010")
    x = TramoBus(D(0), D(1), None, "1X10")
    assert formatea(x, "hex") == "X" and formatea(x, "bin") == "1X10"
    assert formatea(TramoBus(D(0), D(1), 5, "000000101"), "hex") == "0x005"
    with pytest.raises(EntradaInvalida):
        formatea(t, "oct")
    assert bus([]) == () and bus([Logico(())]) == ()
    a = Logico(((D(0), D(1), "1"),))
    b = Logico(((D(2), D(3), "1"),))
    assert bus([a, b]) == ()                   # sin intervalo común
    # el primer canal es el bit 0
    c0 = Logico(((D(0), D(2), "1"),))
    c1 = Logico(((D(0), D(1), "0"), (D(1), D(2), "1")))
    assert [(tr.bits, tr.valor) for tr in bus([c0, c1])] == [("01", 1), ("11", 3)]


def test_csv():
    texto = "t;D0;D1\n0;0;1\n1e-3;1;1\n2e-3;Z;0\n3e-3;0;0\n"
    nombres, canales = importa_logico_csv(texto)
    assert nombres == ("D0", "D1")
    assert canales[0].tramos == ((D(0), D("1e-3"), "0"), (D("1e-3"), D("2e-3"), "1"),
                                 (D("2e-3"), D("3e-3"), "X"))
    assert canales[1].tramos == ((D(0), D("2e-3"), "1"), (D("2e-3"), D("3e-3"), "0"))
    tr = bus(canales)
    assert [formatea(x, "hex") for x in tr] == ["0x2", "0x3", "X"]
    assert [x.bits for x in tr] == ["10", "11", "0X"]
    for malo in ("t,D0\n0,0\n", "t\n0\n1\n", "t,D0\n0,0\n1,2\n", "t,D0\n1,0\n0,1\n",
                 "t,D0,D0\n0,0,0\n1,1,1\n", "t,D0\n0,0,1\n1,1\n"):
        with pytest.raises(EntradaInvalida):
            importa_logico_csv(malo)


def test_asignaciones():
    assert parsea_asignaciones("D0=in, D1 = out; CLK=n2") == (("D0", "in"), ("D1", "out"),
                                                             ("CLK", "n2"))
    assert parsea_asignaciones("") == ()
    for malo in ("D0", "D0=", "=in", "D0=in, D0=out"):
        with pytest.raises(EntradaInvalida):
            parsea_asignaciones(malo)
