# SPDX-License-Identifier: MIT
"""CI-AN-45: notch Fliege de dos op-amps (``calc_fliege``, ``calc_diseno_fliege``).

Oráculo independiente: las ecuaciones nodales del Fliege escritas **a mano** en ``mpmath``,
siguiendo el esquema de la figura 21 de TI SLOA096 (op-amps ideales: corriente de entrada
nula y cortocircuito virtual en los dos). No usa los coeficientes cerrados del módulo, ni
``h_de_circuito``, ni ``solve_ac``. Se comprueba:

* que la ``H(jω)`` del nodal coincide con la ``num/den`` que declara el módulo, en 40 juegos de
  componentes **desapareados** con semilla fija;
* que el cero está en ``ω₀`` aunque R3, R4, C1 y C2 estén desapareados (lo que afirma TI);
* que la profundidad ``|H(jω₀)|`` del nodal es la del módulo, y que es nula si y solo si
  ``R1·R5 = R2·R6``;
* que en el caso equilibrado ``|H| = 1/√2`` en los dos bordes ``ω₀(√(1+a²) ± a)``, ``a = 1/(2Q)``,
  es decir, el ``Q`` **medido** sobre la respuesta;
* el diseño (ida y vuelta, y la serie E) y las entradas inválidas.

Alcance: op-amps ideales y ganancia fija 1. No cubre el GBW ni el slew de los op-amps reales (la
nota de TI los mide en el laboratorio) ni la tolerancia de los componentes.
"""

from __future__ import annotations

import random
from decimal import Decimal

import mpmath as mp
import pytest

from academic_core.domain.circuits.circuits.contrato import VERIFICADO, EntradaInvalida
from academic_core.domain.circuits.circuits.diseno_banda import calc_diseno_fliege, calc_fliege

mp.mp.dps = 40


def m(x):
    return mp.mpf(str(x))


def h_nodal(r1, r2, r3, r4, r5, r6, c1, c2, s):
    """x = [V_a, V_b, V_out] (V_d = V_a = V_e por los dos cortocircuitos virtuales); V_in = 1."""
    A = mp.matrix(3, 3)
    b = mp.matrix(3, 1)
    # V_e = (R6·V_out + R5·V_in)/(R5 + R6) = V_a
    A[0, 0], A[0, 2], b[0] = 1, -r6 / (r5 + r6), r5 / (r5 + r6)
    # nudo a: (1 − V_a)(sC1 + 1/R1) − V_a/R2 + (V_b − V_a)/R3 = 0
    A[1, 0], A[1, 1], b[1] = -(s * c1 + 1 / r1 + 1 / r2 + 1 / r3), 1 / r3, -(s * c1 + 1 / r1)
    # nudo d (= V_a): (V_b − V_a)·sC2 + (V_out − V_a)/R4 = 0
    A[2, 0], A[2, 1], A[2, 2] = -(s * c2 + 1 / r4), s * c2, 1 / r4
    return mp.lu_solve(A, b)[2]


def juegos(n=40):
    rnd = random.Random(20261116)
    salida = []
    for _ in range(n):
        r0 = 10 ** rnd.uniform(2.5, 5)
        c0 = 10 ** rnd.uniform(-10, -7)
        q = 10 ** rnd.uniform(-0.5, 2)
        d = lambda: 1 + rnd.uniform(-0.05, 0.05)
        rq = 2 * q * r0
        r5 = 10 ** rnd.uniform(3, 5)
        salida.append(tuple(f"{x:.6g}" for x in (rq * d(), rq * d(), r0 * d(), r0 * d(), c0 * d(), c0 * d(),
                                                 r5 * d(), r5)))
    return salida


def _llama(r1, r2, r3, r4, c1, c2, r5, r6):
    return calc_fliege(f"{r1} ohm", f"{r2} ohm", f"{r3} ohm", f"{r4} ohm", f"{c1} F", f"{c2} F",
                       f"{r5} ohm", f"{r6} ohm")


@pytest.mark.parametrize("v", juegos())
def test_h_del_nodal_a_mano_es_la_del_modulo_con_desapareamiento(v):
    r1, r2, r3, r4, c1, c2, r5, r6 = v
    r = _llama(*v)
    assert r.sello.veredicto == VERIFICADO, r.sello.detalle
    R = [m(x) for x in (r1, r2, r3, r4, r5, r6, c1, c2)]
    w0 = m(r.valor["w0"])
    num = [m(x) for x in r.valor["num"]]
    den = [m(x) for x in r.valor["den"]]
    for k in ("0.01", "0.7", "1.3", "50"):
        s = mp.mpc(0, w0 * m(k))
        hm = mp.polyval(num, s) / mp.polyval(den, s)
        assert abs(h_nodal(*R, s) - hm) <= mp.mpf("1e-25") * max(1, abs(hm)), k   # coeficientes Decimal de 50 cifras
    # el cero y los polos tienen el mismo ω₀; la profundidad es la del nodal
    hn = abs(h_nodal(*R, mp.mpc(0, w0)))
    assert abs(hn - m(r.valor["H_w0"])) <= mp.mpf("1e-25")
    assert abs(w0 ** 2 - R[4] / (R[6] * R[7] * R[2] * R[3] * R[5])) <= mp.mpf("1e-25") * w0 ** 2
    # el mínimo de |H| está en ω₀ (no en otra frecuencia)
    assert hn <= abs(h_nodal(*R, mp.mpc(0, w0 * mp.mpf("1.001"))))
    assert hn <= abs(h_nodal(*R, mp.mpc(0, w0 * mp.mpf("0.999"))))


@pytest.mark.parametrize("q", ["0.3", "1", "4.7", "33", "100"])
def test_caso_equilibrado_q_medido_y_notch_perfecto(q):
    d = calc_diseno_fliege("12.5 kHz", q, "2.2 nF")
    assert d.sello.veredicto == VERIFICADO, d.sello.detalle
    r0, rq = m(d.valor["R0"]), m(d.valor["RQ"])
    R = (rq, rq, r0, r0, m(1000), m(1000), m("2.2e-9"), m("2.2e-9"))
    w0 = 2 * mp.pi * 12500
    assert abs(h_nodal(*R, mp.mpc(0, w0))) < mp.mpf("1e-30")
    assert d.valor["analisis"]["H_w0"] == 0 and d.valor["analisis"]["profundidad_dB"] is None
    a = 1 / (2 * m(q))
    for borde in (mp.sqrt(1 + a * a) - a, mp.sqrt(1 + a * a) + a):
        assert abs(abs(h_nodal(*R, mp.mpc(0, w0 * borde))) - 1 / mp.sqrt(2)) < mp.mpf("1e-30")
    # ganancia 1 lejos del notch (fija en el Fliege)
    assert abs(abs(h_nodal(*R, mp.mpc(0, w0 * 1e-6))) - 1) < mp.mpf("1e-10")


def test_profundidad_finita_solo_con_r1r5_distinto_de_r2r6():
    eq = calc_fliege("20 kohm", "20 kohm", "1 kohm", "1.2 kohm", "1 nF", "1.5 nF", "1 kohm", "1 kohm")
    assert eq.valor["H_w0"] == 0                                # desapareamiento de R3,R4,C1,C2: sigue perfecto
    cruz = calc_fliege("20 kohm", "10 kohm", "1 kohm", "1 kohm", "1 nF", "1 nF", "1 kohm", "2 kohm")
    assert cruz.valor["H_w0"] == 0                              # R1·R5 = R2·R6 con R1 ≠ R2
    mal = calc_fliege("20 kohm", "19 kohm", "1 kohm", "1 kohm", "1 nF", "1 nF", "1 kohm", "1 kohm")
    assert mal.sello.veredicto == VERIFICADO
    assert abs(m(mal.valor["H_w0"]) - mp.mpf(1) / 39) < mp.mpf("1e-40")    # |20 − 19|/(1·39)


def test_diseno_ida_y_vuelta_y_serie_e():
    d = calc_diseno_fliege("1 kHz", "5", "10 nF")
    assert abs(m(d.valor["R0"]) - 1 / (2 * mp.pi * 1000 * mp.mpf("1e-8"))) < mp.mpf("1e-35")
    assert abs(m(d.valor["RQ"]) - 10 * m(d.valor["R0"])) < mp.mpf("1e-35")
    e = calc_diseno_fliege("1 kHz", "5", "10 nF", serie="E24")
    assert e.sello.veredicto == VERIFICADO
    assert (e.valor["R0"], e.valor["RQ"]) == (Decimal("16000"), Decimal("160000"))
    assert abs(m(e.valor["f0"]) - 1 / (2 * mp.pi * 16000 * mp.mpf("1e-8"))) < mp.mpf("1e-30")


@pytest.mark.parametrize("kw", [dict(f0="0 Hz", q="1", c="1 nF"), dict(f0="1 kHz", q="0", c="1 nF"),
                                dict(f0="1 kHz", q="1", c="-1 nF"), dict(f0="1 kHz", q="1", c="1 nF", serie="E7")])
def test_diseno_entradas_invalidas(kw):
    with pytest.raises(EntradaInvalida):
        calc_diseno_fliege(**kw)


def test_analisis_entradas_invalidas():
    with pytest.raises(EntradaInvalida):
        calc_fliege("0 ohm", "1 kohm", "1 kohm", "1 kohm", "1 nF", "1 nF")
