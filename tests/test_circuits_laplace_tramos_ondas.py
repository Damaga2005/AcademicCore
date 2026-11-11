# SPDX-License-Identifier: MIT
"""L7, vigesimotercera tanda (2026-11-11): oráculos para las ondas de Laplace a
tramos que la vigésima tanda dejó «sin oráculo»: `pwl`, `exp`, `am`, `sffm` y un
bloque de más de un periodo (el camino de los subarmónicos).

Oráculos (independientes del motor: no usan `cruces`, `resuelve_tramo` ni la
transformada truncada):

* `pwl` y `exp` sobre el clamp RC con diodo: la EDO
  C·v' = (v_s − v)/R1 − [v > Vγ]·(v − Vγ)/R2 integrada con DOP853 de scipy
  (rtol 10⁻¹³), los cruces del diodo como eventos y ∫ v·e^{−st} dt integrada a la
  vez. Validada contra la forma cerrada del pulso único (error ≤ 3·10⁻¹³) en
  `test_el_oraculo_de_la_edo_reproduce_el_pulso_a_mano`. Precisión de doble: se
  compara a 10⁻¹⁰, no a las 50 cifras del motor.
* `am` y `sffm` sobre la media onda sin almacenadores: v_o = max(0, v_s − Vγ) con
  v_s escrita a mano (no la serie de Bessel del motor para el SFFM), los cruces por
  `mp.findroot` y la transformada de un periodo por `mp.quad`, dividida por
  1 − e^{−sT} (es periódica desde t = 0).
* Bloque de dos periodos: el régimen q = 1 se oculta (`_cambio` no lo da) y se
  cierra con q = 2; la transformada debe ser la misma que la del periódico, contra
  el mismo oráculo. Es un subarmónico **forzado** sobre un circuito cuyo régimen es
  de periodo T: ejercita el camino de q > 1 de `laplace_tramos` con trozos reales,
  pero **no** es un subarmónico verdadero (el único circuito del repositorio que lo
  da, el oscilador forzado, tarda 23–40 min en el transitorio solo).

Coste medido (una pasada, esta máquina): `pwl` ~45 s, `exp` ~145 s, `am` ~13 s,
`sffm` ~320 s; `pwl`, `exp` y `sffm` se marcan `slow`.
"""

from __future__ import annotations

import math
from decimal import Decimal
from fractions import Fraction as F

import mpmath as mp
import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import laplace_tramos as LT
from academic_core.domain.circuits.circuits.tramos import ModeloDiodo
from academic_core.domain.circuits.units import parse_quantity as q

VG = ModeloDiodo("D1", "VGAMMA", F(7, 10))


@pytest.fixture(autouse=True)
def _precision_mp():
    previo = mp.mp.dps
    mp.mp.dps = 60
    yield
    mp.mp.dps = previo


def _s(z):
    z = complex(z)
    return (Decimal(repr(z.real)), Decimal(repr(z.imag)))


def _c(par):
    return complex(float(par[0]), float(par[1]))


def _mpc(par):
    return mp.mpc(mp.mpf(str(par[0])), mp.mpf(str(par[1])))


# --------------------------------------------------------------------------- #
# Oráculo de la EDO del clamp (scipy, independiente del motor)
# --------------------------------------------------------------------------- #

def _clamp_ode(vs, cortes, t_fin, ss, R1=3e3, R2=7e3, C=1e-6, vg=0.7, x0=0.0):
    """C·v' = (vs − v)/R1 − [v > vg]·(v − vg)/R2 por trozos, con ∫₀^{t_fin} v·e^{−st}
    de cada s. Devuelve (integrales, v(t))."""
    import numpy as np
    from scipy.integrate import solve_ivp
    ss = [complex(s) for s in ss]

    def rhs(on):
        def f(t, y):
            v = y[0]
            out = [((vs(t) - v) / R1 - on * (v - vg) / R2) / C]
            for s in ss:
                e = v * np.exp(-s * t)
                out += [e.real, e.imag]
            return out
        return f
    y = np.array([x0] + [0.0] * (2 * len(ss)))
    t, on, segs = 0.0, x0 > vg, []
    for b in sorted({c for c in cortes if 0 < c < t_fin} | {t_fin}):
        while t < b:
            def ev(_tt, yy):
                return yy[0] - vg
            ev.terminal = True
            ev.direction = -1 if on else 1
            sol = solve_ivp(rhs(on), (t, b), y, method="DOP853", rtol=1e-13, atol=1e-16,
                            events=ev, dense_output=True, max_step=(b - t) / 4)
            if sol.status == 1 and sol.t[-1] <= t:
                raise RuntimeError("evento sin avance")
            segs.append((t, sol.t[-1], sol.sol))
            y, t = sol.y[:, -1].copy(), sol.t[-1]
            if sol.status == 1:
                on = (vs(t) - vg) / R1 > 0      # sube (entra en ON) o baja (sale)
    integ = [complex(y[1 + 2 * i], y[2 + 2 * i]) for i in range(len(ss))]

    def v(tt):
        for a, b, f in segs:
            if a <= tt <= b:
                return float(f(tt)[0])
        raise ValueError(tt)
    return integ, v


def _clamp(wave):
    c = Circuit("clamp con onda")
    c.add(Component("V1", "V", q("0 V"), {"+": "n1", "-": "0"}, {"wave": wave}))
    c.add(Component("R1", "R", q("3 kohm"), {"1": "n1", "2": "n2"}))
    c.add(Component("C1", "C", q("1 uF"), {"1": "n2", "2": "0"}))
    c.add(Component("D1", "D", None, {"A": "n2", "K": "n3"}))
    c.add(Component("R2", "R", q("7 kohm"), {"1": "n3", "2": "0"}))
    return c


def test_el_oraculo_de_la_edo_reproduce_el_pulso_a_mano():
    """El oráculo, contra la forma cerrada del pulso único de
    `test_circuits_laplace_tramos.test_pulso_unico_sobre_el_clamp_a_mano`."""
    integ, v = _clamp_ode(lambda t: 5.0 if 1e-3 <= t < 3e-3 else 0.0, [1e-3, 3e-3], 0.06,
                          [200, complex(50, 900)])
    tau1, tau2 = mp.mpf(3) / 1000, mp.mpf(21) / 10000
    ta = mp.mpf(1) / 1000
    tb = ta + tau1 * mp.log(5 / mp.mpf("4.3"))
    tc = mp.mpf(3) / 1000
    vc = mp.mpf("3.71") + (mp.mpf("0.7") - mp.mpf("3.71")) * mp.exp(-(tc - tb) / tau2)
    vinf = mp.mpf("0.21")
    td = tc + tau2 * mp.log((vc - vinf) / (mp.mpf("0.7") - vinf))

    def mano(t):
        if t < ta:
            return mp.mpf(0)
        if t < tb:
            return 5 * (1 - mp.exp(-(t - ta) / tau1))
        if t < tc:
            return mp.mpf("3.71") + (mp.mpf("0.7") - mp.mpf("3.71")) * mp.exp(-(t - tb) / tau2)
        if t < td:
            return vinf + (vc - vinf) * mp.exp(-(t - tc) / tau2)
        return mp.mpf("0.7") * mp.exp(-(t - td) / tau1)
    for s, i in zip([200, mp.mpc(50, 900)], integ):
        e = complex(mp.quad(lambda t: mano(t) * mp.exp(-s * t), [0, ta, tb, tc, td, 0.06]))
        assert abs(e - i) < 1e-11 * abs(e)
    for t in (0.0005, 0.0012, 0.002, 0.004, 0.02):
        assert abs(v(t) - float(mano(mp.mpf(t)))) < 1e-11


S_EDO = [1000, complex(300, 2000), 150]


def _contra_edo(tr, vs, cortes):
    integ, v = _clamp_ode(vs, cortes, 0.4, S_EDO)      # e^{−150·0,4} = e^{−60}
    for s, i in zip(S_EDO, integ):
        assert abs(_c(tr.en_s(_s(s))) - i) < 1e-10 * abs(i), s
    for t in (0.0005, 0.0015, 0.0035, 0.006, 0.012, 0.03):
        assert abs(float(tr.evalua(Decimal(repr(t)))) - v(t)) < 1e-10, t


@pytest.mark.slow
def test_pwl_sobre_el_clamp_contra_la_edo():
    """PWL (0, 0) → (1 ms, 5 V) → (3 ms, 5 V) → (4 ms, 0): el diodo entra durante la
    rampa y sale tras la bajada; los quiebres de la onda parten trozos."""
    wave = {"type": "pwl", "points": [(Decimal(0), q("0 V")), (Decimal("0.001"), q("5 V")),
                                      (Decimal("0.003"), q("5 V")),
                                      (Decimal("0.004"), q("0 V"))]}
    tr = LT.resolver_laplace_a_tramos(_clamp(wave), "n2", {"D1": VG})
    assert [x.estados["D1"] for x in tr.trozos] == ["OFF", "ON", "ON", "ON", "ON", "OFF"]
    assert [x.t_ini for x in tr.trozos][2:5] == [Decimal("0.001"), Decimal("0.003"),
                                                  Decimal("0.004")]
    assert tr.ciclo is None and tr.exacto is False

    def vs(t):
        pts = [(0, 0), (1e-3, 5), (3e-3, 5), (4e-3, 0)]
        for (a, va), (b, vb) in zip(pts, pts[1:]):
            if t < b:
                return va + (vb - va) * (t - a) / (b - a)
        return 0.0
    _contra_edo(tr, vs, [1e-3, 3e-3, 4e-3])
    # el primer cruce, a mano: en la rampa v_s = 5000·t, v = 5000·(t − τ(1 − e^{−t/τ}))
    tau = mp.mpf(3) / 1000
    t1 = mp.findroot(lambda t: 5000 * (t - tau * (1 - mp.exp(-t / tau))) - mp.mpf("0.7"),
                     mp.mpf("0.00096"))
    assert abs(mp.mpf(str(tr.trozos[1].t_ini)) - t1) < mp.mpf(10) ** -40


@pytest.mark.slow
def test_exp_sobre_el_clamp_contra_la_edo():
    """EXP 0 → 5 V (td1 = 1 ms, τ1 = 1 ms; td2 = 5 ms, τ2 = 2 ms): el último trozo no
    tiene final y la fuente sigue decayendo en él (dos exponenciales)."""
    wave = {"type": "exp", "v1": q("0 V"), "v2": q("5 V"), "td1": Decimal("0.001"),
            "tau1": Decimal("0.001"), "td2": Decimal("0.005"), "tau2": Decimal("0.002")}
    tr = LT.resolver_laplace_a_tramos(_clamp(wave), "n2", {"D1": VG})
    assert [x.estados["D1"] for x in tr.trozos] == ["OFF", "OFF", "ON", "ON", "OFF"]
    assert tr.trozos[-1].t_fin is None

    def vs(t):
        v = 0.0
        if t >= 1e-3:
            v += 5 * (1 - math.exp(-(t - 1e-3) / 1e-3))
        if t >= 5e-3:
            v -= 5 * (1 - math.exp(-(t - 5e-3) / 2e-3))
        return v
    _contra_edo(tr, vs, [1e-3, 5e-3])


# --------------------------------------------------------------------------- #
# AM y SFFM en la media onda sin almacenadores (forma cerrada + quad)
# --------------------------------------------------------------------------- #

def _media_onda(wave):
    c = Circuit("media onda con onda")
    c.add(Component("V1", "V", q("0 V"), {"+": "s", "-": "0"}, {"wave": wave}))
    c.add(Component("D1", "D", None, {"A": "s", "K": "o"}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "o", "2": "0"}))
    return c


def _cruces(f, per, n=4000):
    """Los ceros de f en [0, per): muestreo y `findroot` (bisección de Anderson)."""
    out = []
    h = per / n
    for k in range(n):
        a, b = k * h, (k + 1) * h
        if f(a) * f(b) < 0:
            out.append(mp.findroot(f, (a, b), solver="anderson"))
    return out


def _periodica_contra_quad(tr, vs, per, ss, ts):
    def v(t):
        return max(mp.mpf(0), vs(t) - mp.mpf("0.7"))
    nodos = [mp.mpf(0)] + _cruces(lambda t: vs(t) - mp.mpf("0.7"), per) + [per]
    for s in ss:
        uno = mp.quad(lambda t: v(t) * mp.exp(-s * t), nodos)
        esperado = uno / (1 - mp.exp(-s * per))
        assert abs(_mpc(tr.en_s(_s(s))) - esperado) < mp.mpf(10) ** -35 * abs(esperado), s
    for t in ts:
        assert abs(mp.mpf(str(tr.evalua(Decimal(t)))) - v(mp.mpf(t))) < mp.mpf(10) ** -35, t
    return nodos


AM = {"type": "am", "va": q("3 V"), "oc": Decimal(1), "fm": Decimal(50), "fc": Decimal(100),
      "td": Decimal(0)}


def _vs_am(t):
    w = 2 * mp.pi
    return 3 * (1 + mp.sin(w * 50 * t)) * mp.sin(w * 100 * t)


@pytest.fixture(scope="module")
def am_periodico():
    return LT.resolver_laplace_a_tramos(_media_onda(AM), "o", {"D1": VG})


def test_am_en_la_media_onda_contra_quad(am_periodico):
    """v_s = 3·(1 + sin 2π50t)·sin 2π100t, periodo 20 ms."""
    tr = am_periodico
    assert tr.ciclo is not None and tr.ciclo[1] == Decimal("0.02")
    nodos = _periodica_contra_quad(tr, _vs_am, mp.mpf(1) / 50,
                                   [mp.mpf(30), mp.mpc(10, 300), mp.mpc(200, -40)],
                                   ("0.0031", "0.0137", "0.4519"))
    # los instantes de cambio del primer periodo, uno por uno contra findroot
    mios = [mp.mpf(str(x.t_ini)) for x in tr.trozos[1:] if x.t_ini < Decimal("0.02")]
    assert len(mios) == len(nodos) - 2
    for a, b in zip(mios, nodos[1:-1]):
        assert abs(a - b) < mp.mpf(10) ** -40


@pytest.mark.slow
def test_sffm_en_la_media_onda_contra_quad():
    """v_s = 5·sin(2π50t + sin 2π10t) (mdi = 1), periodo 100 ms: la fuente del oráculo
    es la fórmula, no la serie de Bessel del motor (cola ≤ 10⁻³⁰ relativa)."""
    wave = {"type": "sffm", "vo": q("0 V"), "va": q("5 V"), "fc": Decimal(50),
            "mdi": Decimal(1), "fs": Decimal(10)}
    tr = LT.resolver_laplace_a_tramos(_media_onda(wave), "o", {"D1": VG})
    assert tr.ciclo is not None and tr.ciclo[1] == Decimal("0.1")

    def vs(t):
        w = 2 * mp.pi
        return 5 * mp.sin(w * 50 * t + mp.sin(w * 10 * t))
    # la serie de Bessel truncada a 10⁻³⁰·va acota lo que puede coincidir: 10⁻²⁸
    def v(t):
        return max(mp.mpf(0), vs(t) - mp.mpf("0.7"))
    per = mp.mpf(1) / 10
    nodos = [mp.mpf(0)] + _cruces(lambda t: vs(t) - mp.mpf("0.7"), per) + [per]
    for s in (mp.mpf(20), mp.mpc(5, 400)):
        esperado = mp.quad(lambda t: v(t) * mp.exp(-s * t), nodos) / (1 - mp.exp(-s * per))
        assert abs(_mpc(tr.en_s(_s(s))) - esperado) < mp.mpf(10) ** -28 * abs(esperado), s
    for t in ("0.0042", "0.0571", "0.3333"):
        assert abs(mp.mpf(str(tr.evalua(Decimal(t)))) - v(mp.mpf(t))) < mp.mpf(10) ** -28, t


# --------------------------------------------------------------------------- #
# Un bloque de dos periodos (camino de q > 1), forzado
# --------------------------------------------------------------------------- #

def test_bloque_de_dos_periodos_da_la_misma_transformada(monkeypatch, am_periodico):
    """Con q = 1 oculto el régimen se cierra cada 2 periodos: V(s) con
    1/(1 − e^{−2sT}) debe ser la misma (y la del oráculo)."""
    from academic_core.domain.circuits.circuits import transitorio_periodico as P
    real = P._cambio
    monkeypatch.setattr(P, "_cambio",
                        lambda xs, fi, k, q_: None if q_ == 1 else real(xs, fi, k, q_))
    init = P._Periodos.__init__

    def con_q2(self, *a, **k):
        init(self, *a, **k)
        self.seguidos = {2}
    monkeypatch.setattr(P._Periodos, "__init__", con_q2)
    tr = LT.resolver_laplace_a_tramos(_media_onda(AM), "o", {"D1": VG})
    assert tr.ciclo is not None and tr.ciclo[1] == Decimal("0.04")
    for s in (mp.mpf(30), mp.mpc(10, 300)):
        a, b = _mpc(tr.en_s(_s(s))), _mpc(am_periodico.en_s(_s(s)))
        assert abs(a - b) < mp.mpf(10) ** -40 * abs(b)
    _periodica_contra_quad(tr, _vs_am, mp.mpf(1) / 50, [mp.mpc(200, -40)], ("0.0517",))
