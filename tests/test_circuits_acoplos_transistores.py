# SPDX-License-Identifier: MIT
"""L4 (2026-11-09): no lineales con acoplos a una ω y transistores con acoplos.

* `acoplos.solve_rps_acoplada` (una ω racional) con D, Q, M o J: antes rehusaba el D;
  ahora pequeña señal sobre el equivalente por modos (f = ω/2π a 50 cifras).
* BJT con bobinas acopladas en DC (`solve_dc_acoplada`), alterna
  (`solve_rps_acoplada`) y transitorio **numérico** (`solve_transient_acoplado`,
  nuevo: `mna.transient.solve_transient` sobre el equivalente por modos).

Oráculos **propios**, sin el motor: Ebers-Moll escrito aquí (punto de trabajo por
`mp.findroot`, jacobiano por `mp.diff`), un MNA de pequeña señal de 5 incógnitas con
la M estampada directamente, y para el transitorio un RK4 propio (paso 20 ns) con
un Newton 2×2 en cada evaluación.

No cubre: MOSFET y JFET con acoplos (mismo camino, no probados), el transitorio
exacto con transistores (no existe: solo diodos a tramos), la UI.
"""

from __future__ import annotations

import bisect
import math
from decimal import Decimal
from fractions import Fraction

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import acoplos as A
from academic_core.domain.circuits.mna.transient import TransientConfig
from academic_core.domain.circuits.units import parse_quantity as q

mp = pytest.importorskip("mpmath")
F, D = Fraction, Decimal
MUT = [("L1", "L2", F(2, 1000))]
IS, BF, BR, VT = "1e-14", 100, 1, "0.025"


def _q1():
    return Component("Q1", "Q", None, {"C": "c", "B": "b", "E": "0"}, {
        "polarity": "NPN", "Is": q("1e-14 A"), "Bf": q("100"), "Br": q("1"), "Nf": q("1"),
        "Nr": q("1"), "Vt": q("0.025 V")})


def red(v2_par, r3=False):
    c = Circuit("ce")
    c.add(Component("V1", "V", q("12 V"), {"+": "vcc", "-": "0"}))
    c.add(Component("V2", "V", q("2 V"), {"+": "s", "-": "0"}, v2_par))
    c.add(Component("R1", "R", q("100 kohm"), {"1": "s", "2": "b"}))
    c.add(_q1())
    if r3:
        c.add(Component("R3", "R", q("1 kohm"), {"1": "vcc", "2": "c"}))
    c.add(Component("L1", "L", q("1 mH"), {"1": "vcc", "2": "c"}))
    c.add(Component("L2", "L", q("10 mH"), {"1": "o", "2": "0"}))
    c.add(Component("R2", "R", q("1 kohm"), {"1": "o", "2": "0"}))
    return c


def _ic(vb, vc):
    i_s, vt = mp.mpf(IS), mp.mpf(VT)
    return i_s * (mp.exp(vb / vt) - mp.exp((vb - vc) / vt)) - i_s / BR * (mp.exp((vb - vc) / vt) - 1)


def _ib(vb, vc):
    i_s, vt = mp.mpf(IS), mp.mpf(VT)
    return i_s / BF * (mp.exp(vb / vt) - 1) + i_s / BR * (mp.exp((vb - vc) / vt) - 1)


def _vb0():
    return mp.findroot(lambda vb: (2 - vb) / mp.mpf(100000) - _ib(vb, 12), mp.mpf("0.6"))


def test_bjt_con_acoplo_en_dc_contra_ebers_moll_propio():
    with mp.workdps(40):
        dc = A.solve_dc_acoplada(red({}), MUT)
        assert abs(mp.mpf(str(dc.tension("b"))) - _vb0()) < mp.mpf("1e-20")
        assert dc.tension("c") == 12          # L1 es un corto en DC


@pytest.mark.parametrize("w", [F(1000), F(250), F(40000)])
def test_bjt_con_acoplo_en_alterna_contra_mna_propio(w):
    with mp.workdps(40):
        vb0 = _vb0()
        gbb = mp.diff(lambda x: _ib(x, 12), vb0)
        gbc = mp.diff(lambda y: _ib(vb0, y), 12)
        gcb = mp.diff(lambda x: _ic(x, 12), vb0)
        gcc = mp.diff(lambda y: _ic(vb0, y), 12)
        om, j = mp.mpf(w.numerator) / w.denominator, mp.mpc(0, 1)
        l1, l2, m = mp.mpf("1e-3"), mp.mpf("1e-2"), mp.mpf("2e-3")
        # incógnitas: vb, vc, vo, i1 (vcc→c), i2 (o→0)
        a = mp.matrix([[1 / mp.mpf(100000) + gbb, gbc, 0, 0, 0],
                       [gcb, gcc, 0, -1, 0],
                       [0, 1, 0, j * om * l1, j * om * m],
                       [0, 0, 1, -j * om * m, -j * om * l2],
                       [0, 0, 1 / mp.mpf(1000), 0, 1]])
        x = mp.lu_solve(a, mp.matrix([mp.mpf("0.001") / 100000, 0, 0, 0, 0]))
        o = A.solve_rps_acoplada(red({"ac_mag": q("0.001 V")}), w, MUT)
        for nudo, k in (("b", 0), ("c", 1), ("o", 2)):
            z = o.tensiones[nudo]
            got = mp.mpc(str(z.re), str(z.im))
            assert abs(got - x[k]) < mp.mpf("1e-15") * abs(x[k]), (nudo, got, x[k])
        i2 = o.corrientes["L2"]
        assert abs(mp.mpc(str(i2.re), str(i2.im)) - x[4]) < mp.mpf("1e-15") * abs(x[4])
        assert not o.exacto and "pequeña señal" in o.comprobaciones[0]


def test_diodo_a_una_omega_contra_la_malla_a_mano():
    """Antes rehusaba el D. Malla serie: L_eq = 1 + 2 + 2·1 = 5 H, r_d = V_T/I_D."""
    c = Circuit("x")
    c.add(Component("V1", "V", q("10 V"), {"+": "s", "-": "0"}, {"ac_mag": q("1 V")}))
    c.add(Component("R1", "R", q("2 ohm"), {"1": "s", "2": "a"}))
    c.add(Component("L1", "L", q("1 H"), {"1": "a", "2": "b"}))
    c.add(Component("L2", "L", q("2 H"), {"1": "b", "2": "d"}))
    c.add(Component("D1", "D", None, {"A": "d", "K": "e"},
                    {"Is": q("1e-14 A"), "Vt": q("0.025 V"), "n": q("1")}))
    c.add(Component("R2", "R", q("3 ohm"), {"1": "e", "2": "0"}))
    o = A.solve_rps_acoplada(c, F(3), [("L1", "L2", F(1))])
    with mp.workdps(40):
        i_d = mp.findroot(lambda i: 10 - 5 * i - mp.mpf("0.025") * mp.log(1 + i / mp.mpf("1e-14")),
                          mp.mpf("1.8"))
        z = 3 / (5 + mp.mpf("0.025") / (i_d + mp.mpf("1e-14")) + 3j * 5)
        ve = o.tensiones["e"]
        assert abs(mp.mpc(str(ve.re), str(ve.im)) - z) < mp.mpf("1e-14") * abs(z)


def _rk4_vo(muestras, tfin, h=2e-8):
    """El CE con R3 ∥ L1: estados i1, i2; vb y vc por Newton 2×2 (floats).
    Devuelve {t: (vo, i1)}."""
    i_s, vt, rb, r3, rl = 1e-14, 0.025, 1e5, 1e3, 1e3
    l1, l2, m = 1e-3, 1e-2, 2e-3

    def ic(vb, vc):
        return i_s * (math.exp(vb / vt) - math.exp((vb - vc) / vt)) - i_s * (math.exp((vb - vc) / vt) - 1)

    def ib(vb, vc):
        return i_s / 100 * (math.exp(vb / vt) - 1) + i_s * (math.exp((vb - vc) / vt) - 1)
    est = [0.64, 12.0]

    def nudos(t, i1):
        vs = 2 + 0.05 * math.sin(2 * math.pi * 1000 * t)
        vb, vc = est
        for _ in range(60):
            f1 = (vs - vb) / rb - ib(vb, vc)
            f2 = (12 - vc) / r3 + i1 - ic(vb, vc)
            e = 1e-7
            a11 = (((vs - vb - e) / rb - ib(vb + e, vc)) - f1) / e
            a12 = (((vs - vb) / rb - ib(vb, vc + e)) - f1) / e
            a21 = (((12 - vc) / r3 + i1 - ic(vb + e, vc)) - f2) / e
            a22 = (((12 - vc - e) / r3 + i1 - ic(vb, vc + e)) - f2) / e
            det = a11 * a22 - a12 * a21
            dvb, dvc = (-f1 * a22 + f2 * a12) / det, (-f2 * a11 + f1 * a21) / det
            vb, vc = vb + dvb, vc + dvc
            if abs(dvb) < 1e-15 and abs(dvc) < 1e-13:
                break
        est[:] = [vb, vc]
        return vb, vc

    def rhs(t, y):
        _vb, vc = nudos(t, y[0])
        a, b, det = 12 - vc, -rl * y[1], l1 * l2 - m * m
        return [(l2 * a - m * b) / det, (-m * a + l1 * b) / det]
    vb0 = 0.64
    for _ in range(80):
        f = (2 - vb0) / rb - ib(vb0, 12)
        vb0 -= f / ((((2 - vb0 - 1e-8) / rb - ib(vb0 + 1e-8, 12)) - f) / 1e-8)
    y, t, out = [ic(vb0, 12), 0.0], 0.0, {}
    while t < tfin - 1e-15:
        k1 = rhs(t, y)
        k2 = rhs(t + h / 2, [y[i] + h / 2 * k1[i] for i in range(2)])
        k3 = rhs(t + h / 2, [y[i] + h / 2 * k2[i] for i in range(2)])
        k4 = rhs(t + h, [y[i] + h * k3[i] for i in range(2)])
        y = [y[i] + h / 6 * (k1[i] + 2 * k2[i] + 2 * k3[i] + k4[i]) for i in range(2)]
        t += h
        for s in muestras:
            if abs(t - s) < h / 2:
                out[s] = (-rl * y[1], y[0])
    return out


@pytest.mark.slow
def test_bjt_con_acoplo_en_transitorio_contra_rk4_propio():
    onda = {"type": "sine", "vo": q("2 V"), "va": q("0.05 V"), "freq": D(1000), "td": D(0)}
    cfg = TransientConfig(method="TR", tstop=D("0.0002"), h_init=D("1e-8"), h_min=D("1e-12"),
                          h_max=D("1e-6"), reltol=D("1e-7"), abstol=D("1e-12"))
    s = A.solve_transient_acoplado(red({"wave": onda}, r3=True), MUT, cfg)
    muestras = [k * 2e-5 for k in range(1, 11)]
    ref = _rk4_vo(muestras, 2e-4)
    ts, vo = [float(x) for x in s.tiempos], s.tension("o")
    i1 = s.corriente("L1")      # i = Λ⁻ᵀ·m: combina los dos modos
    pico = max(abs(v) for v, _i in ref.values())
    pico_i = max(abs(i) for _v, i in ref.values())

    def interp(tr, m):
        i = max(1, bisect.bisect_left(ts, m))
        return float(tr[i - 1]) + (float(tr[i]) - float(tr[i - 1])) * (m - ts[i - 1]) / (ts[i] - ts[i - 1])
    for m, (r, ri) in ref.items():
        assert abs(interp(vo, m) - r) < 1e-5 * pico, (m, interp(vo, m), r)
        assert abs(interp(i1, m) - ri) < 1e-6 * pico_i, (m, interp(i1, m), ri)
    # la corriente de L2 por Λ⁻ᵀ·m es la de la carga: i2 = −vo/RL
    i2 = s.corriente("L2")
    assert all(abs(float(a) + float(b) / 1000) < 1e-12 for a, b in zip(i2, vo))
    with pytest.raises(Exception, match="interno"):
        s.tension(next(iter(s.equivalente.internos)))
