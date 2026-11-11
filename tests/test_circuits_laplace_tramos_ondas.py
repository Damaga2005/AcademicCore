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

Vigesimocuarta tanda (2026-11-11):

* `_clamp_cerrado`: el clamp resuelto a mano en mpmath (60 cifras), validado contra la
  forma a mano del pulso único (10⁻⁴⁵); con él `pwl` y `exp` se contrastan a 10⁻⁴⁰
  (cruces, V(s), v(t)) además de contra la EDO de doble.
* `pwl` con `td` y `r`: régimen periódico (ciclo con P = 12 ms) contra la EDO (10⁻¹⁰)
  y contra la forma cerrada truncada en 0,9 s. V(s) a 10⁻³⁰ y v(t) tras el cierre a
  10⁻²⁴: el ciclo se cierra numéricamente con TOL_REPITE = 10⁻²⁵, no a 50 cifras.
  Coste ~75 s, `slow`.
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



def test_el_oraculo_cerrado_reproduce_el_pulso_a_mano():
    """`_clamp_cerrado` (vigesimocuarta tanda), contra la misma forma a mano del pulso
    único: cruces y V(s) a 10⁻⁴⁵, v(t) a 10⁻⁵⁰."""
    tau1, tau2 = mp.mpf(3) / 1000, mp.mpf(21) / 10000
    ta, tc = mp.mpf(1) / 1000, mp.mpf(3) / 1000
    tb = ta + tau1 * mp.log(5 / mp.mpf("4.3"))
    vc = mp.mpf("3.71") + (mp.mpf("0.7") - mp.mpf("3.71")) * mp.exp(-(tc - tb) / tau2)
    vinf = mp.mpf("0.21")
    td = tc + tau2 * mp.log((vc - vinf) / (mp.mpf("0.7") - vinf))
    cruces, vt, Vs = _clamp_cerrado([(0, 0, 0, ()), ("0.001", 5, 0, ()), ("0.003", 0, 0, ())])
    assert len(cruces) == 2
    assert abs(cruces[0] - tb) < mp.mpf(10) ** -45 and abs(cruces[1] - td) < mp.mpf(10) ** -45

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
    for t in ("0.0005", "0.0012", "0.002", "0.004", "0.02"):
        assert abs(vt(t) - mano(mp.mpf(t))) < mp.mpf(10) ** -50
    for s in (mp.mpf(200), mp.mpc(50, 900)):
        # la cola desde td es 0,7·e^{−(t−td)/τ1}: ∫ a mano, el resto por quad
        e = mp.quad(lambda t: mano(t) * mp.exp(-s * t), [0, ta, tb, tc, td])
        e += mp.mpf("0.7") * mp.exp(-s * td) / (s + 1 / tau1)
        assert abs(Vs(s) - e) < mp.mpf(10) ** -45 * abs(e)


# --------------------------------------------------------------------------- #
# Oráculo en forma cerrada del clamp a 50 cifras (vigesimocuarta tanda)
# --------------------------------------------------------------------------- #

def _clamp_cerrado(fuente, t_fin=None, R1=3000, R2=7000, n=600):
    """El clamp con v_s = A + B·t + Σ c·e^{−β·t} (t absoluto) en cada tramo
    `(t0, A, B, ((c, β), ...))` de `fuente`, resuelto a mano en mpmath: en cada estado
    v' = −λ·v + g(t), con solución particular a + b·t + Σ d·e^{−βt} y homogénea
    K·e^{−λt}; los cruces de v = Vγ por muestreo (n puntos por tramo; uno de [t0,
    t0 + 1 s] en el último) y `findroot`; la transformada de cada trozo, integrada a
    mano. Con `t_fin` se trunca ahí (para un régimen periódico; error ≤ e^{−Re s·t_fin}).
    Devuelve (cruces, v(t), V(s))."""
    vg, R1, R2, C = mp.mpf("0.7"), mp.mpf(R1), mp.mpf(R2), mp.mpf(10) ** -6   # a 60 cifras
    trozos, cruces = [], []          # (t0, t1, a, b, ((d, β), ...), K, λ)
    v0, on = mp.mpf(0), False
    bordes = [mp.mpf(f[0]) for f in fuente] + [mp.mpf(t_fin) if t_fin else None]
    for (t0, A, B, ex), t1 in zip(fuente, bordes[1:]):
        t0 = mp.mpf(t0)
        while True:
            lam = (1 / R1 + (1 / R2 if on else 0)) / C
            p = (mp.mpf(A) / R1 + (vg / R2 if on else 0)) / C
            qq = mp.mpf(B) / R1 / C
            b = qq / lam
            a = (p - b) / lam
            ds = tuple((mp.mpf(c) / R1 / C / (lam - mp.mpf(be)), mp.mpf(be)) for c, be in ex)
            vp = a + b * t0 + sum(d * mp.exp(-be * t0) for d, be in ds)
            K = (v0 - vp) * mp.exp(lam * t0)

            def v(t, a=a, b=b, ds=ds, K=K, lam=lam):
                return a + b * t + sum(d * mp.exp(-be * t) for d, be in ds) + K * mp.exp(-lam * t)
            fin = t1 if t1 is not None else t0 + 1
            h = (fin - t0) / n
            corte = None
            for k in range(n):
                x, y = t0 + k * h + (h / 10 ** 6 if k == 0 else 0), t0 + (k + 1) * h
                if (v(x) - vg) * (v(y) - vg) < 0:
                    corte = mp.findroot(lambda t: v(t) - vg, (x, y), solver="anderson")
                    break
            if corte is None:
                trozos.append((t0, t1, a, b, ds, K, lam, on))
                v0 = v(t1) if t1 is not None else None
                break
            trozos.append((t0, corte, a, b, ds, K, lam, on))
            cruces.append(corte)
            t0, v0, on = corte, vg, not on

    def vt(t):
        t = mp.mpf(t)
        for t0, t1, a, b, ds, K, lam, _on in trozos:
            if t0 <= t and (t1 is None or t < t1):
                return a + b * t + sum(d * mp.exp(-be * t) for d, be in ds) + K * mp.exp(-lam * t)
        raise ValueError(t)

    def Vs(s):
        tot = mp.mpc(0)
        for t0, t1, a, b, ds, K, lam, _on in trozos:
            def prim(t):          # primitiva de v·e^{−st}; en t = ∞ vale 0 (Re s > 0)
                if t is None:
                    return 0
                e = mp.exp(-s * t)
                return (-a * e / s - b * (t / s + 1 / s ** 2) * e
                        - sum(d * mp.exp(-(be + s) * t) / (be + s) for d, be in ds)
                        - K * mp.exp(-(lam + s) * t) / (lam + s))
            tot += prim(t1) - prim(t0)
        return tot
    return cruces, vt, Vs


def _contra_cerrado(tr, fuente, ss, ts, t_fin=None, tol=mp.mpf(10) ** -40):
    cruces, vt, Vs = _clamp_cerrado(fuente, t_fin)
    ultimo = mp.mpf(str(tr.trozos[-1].t_ini)) + mp.mpf(10) ** -20
    cruces = [c for c in cruces if c <= ultimo]      # el periódico cierra antes de t_fin
    nuestros = [mp.mpf(str(x.t_ini)) for x in tr.trozos
                if any(abs(mp.mpf(str(x.t_ini)) - c) < mp.mpf(10) ** -20 for c in cruces)]
    assert len(nuestros) == len(cruces) and len(cruces) > 0
    for a, b in zip(nuestros, cruces):
        assert abs(a - b) < tol, (a, b)
    for s in ss:
        e = Vs(mp.mpc(s))
        assert abs(_mpc(tr.en_s(_s(s))) - e) < tol * abs(e), s
    for t in ts:
        assert abs(mp.mpf(str(tr.evalua(Decimal(t)))) - vt(mp.mpf(t))) < tol, t
    return cruces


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
    # a 50 cifras, contra la forma cerrada
    _contra_cerrado(tr, [(0, 0, 5000, ()), ("0.001", 5, 0, ()), ("0.003", 20, -5000, ()),
                         ("0.004", 0, 0, ())],
                    S_EDO, ["0.0005", "0.0015", "0.0035", "0.006", "0.03"])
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
    # a 50 cifras: v_s = 5 − 5e·e^{−1000t} en [td1, td2) y −5e·e^{−1000t} + 5e^{2,5}·e^{−500t}
    e1, e2 = 5 * mp.e, 5 * mp.exp(mp.mpf("2.5"))
    _contra_cerrado(tr, [(0, 0, 0, ()), ("0.001", 5, 0, ((-e1, 1000),)),
                         ("0.005", 0, 0, ((-e1, 1000), (e2, 500)))],
                    S_EDO, ["0.0005", "0.0015", "0.0035", "0.006", "0.012", "0.03"])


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


# --------------------------------------------------------------------------- #
# Vigesimocuarta tanda (2026-11-11): PWL con `td` y repetición `r`
# --------------------------------------------------------------------------- #

def _base_pwlr(u):
    if u < 1e-3:
        return 5000 * u
    if u < 2e-3:
        return 5.0
    if u < 3e-3:
        return 5.0 - 5000 * (u - 2e-3)
    return 0.0


@pytest.mark.slow
def test_pwl_con_retardo_y_repeticion_sobre_el_clamp_contra_la_edo():
    """PWL (0, 0) → (1 ms, 5) → (2 ms, 5) → (3 ms, 0) → (12 ms, 0) con `td` = 0,5 ms
    y `r` = 0: vale 0 hasta td y luego repite el trapecio cada 12 ms. El diodo entra y
    sale en cada periodo; el régimen se cierra (ciclo con P = 12 ms) y la transformada
    lleva el factor 1/(1 − e^{−sP}). Oráculo: la EDO integrada hasta 0,4 s (e^{−60}),
    con la fuente escrita a mano (retardo y módulo), no con `quiebres`."""
    wave = {"type": "pwl", "points": [(Decimal(0), q("0 V")), (Decimal("0.001"), q("5 V")),
                                      (Decimal("0.002"), q("5 V")),
                                      (Decimal("0.003"), q("0 V")),
                                      (Decimal("0.012"), q("0 V"))],
            "r": Decimal(0), "td": Decimal("0.0005")}
    tr = LT.resolver_laplace_a_tramos(_clamp(wave), "n2", {"D1": VG})
    assert tr.ciclo is not None and tr.ciclo[1] == Decimal("0.012")
    assert tr.truncada_en is None
    # el retardo: OFF en [0, td) con la fuente a 0 y quiebres desplazados td
    assert [x.t_ini for x in tr.trozos[:2]] == [Decimal(0), Decimal("0.0005")]
    assert [x.estados["D1"] for x in tr.trozos[:8]] == ["OFF", "OFF", "ON", "ON", "ON",
                                                         "ON", "OFF", "OFF"]
    assert tr.trozos[7].t_ini == Decimal("0.0125")          # segundo periodo: td + P
    # el primer cruce, a mano: en la rampa v_s = 5000·(t − td) desde v = 0
    tau, td = mp.mpf(3) / 1000, mp.mpf(5) / 10000
    t1 = mp.findroot(lambda t: 5000 * ((t - td) - tau * (1 - mp.exp(-(t - td) / tau)))
                     - mp.mpf("0.7"), mp.mpf("0.00146"))
    assert abs(mp.mpf(str(tr.trozos[2].t_ini)) - t1) < mp.mpf(10) ** -40

    def vs(t):
        return 0.0 if t < 5e-4 else _base_pwlr((t - 5e-4) % 0.012)
    cortes = [5e-4 + n * 0.012 + o for n in range(40) for o in (0, 1e-3, 2e-3, 3e-3)]
    integ, v = _clamp_ode(vs, cortes, 0.4, S_EDO)
    for s, i in zip(S_EDO, integ):
        assert abs(_c(tr.en_s(_s(s))) - i) < 1e-10 * abs(i), s
    # en el tiempo, antes y muy después del cierre del ciclo (t_a ≈ 0,15 s)
    for t in (0.0003, 0.0015, 0.0035, 0.006, 0.013, 0.03, 0.2005, 0.31, 0.3871):
        assert abs(float(tr.evalua(Decimal(repr(t)))) - v(t)) < 1e-10, t
    # contra la forma cerrada truncada en 0,9 s (e^{−135} con Re s ≥ 150). No a 10⁻⁴⁰:
    # el régimen se cierra cuando el estado cambia ≤ TOL_REPITE = 10⁻²⁵ en un periodo
    # (cierre numérico declarado en `transitorio_periodico`) y lo que queda del
    # transitorio tras t_a entra en el error. Medido: V(s) 7·10⁻⁵⁰ (s = 1000),
    # 2·10⁻⁴⁶ (300 + 2000j), 10⁻³⁶ (150) relativo; v(t) ≤ 10⁻⁴⁹ antes de t_a y
    # 1,5·10⁻²⁷, 1,4·10⁻²⁶ en 0,2005 y 0,3871 s; los cruces, 5·10⁻⁵¹
    fuente = [(0, 0, 0, ())]
    for n in range(75):
        t0 = mp.mpf("0.0005") + n * mp.mpf("0.012")
        fuente += [(t0, -5000 * t0, 5000, ()), (t0 + mp.mpf("0.001"), 5, 0, ()),
                   (t0 + mp.mpf("0.002"), 5 + 5000 * (t0 + mp.mpf("0.002")), -5000, ()),
                   (t0 + mp.mpf("0.003"), 0, 0, ())]
    cruces = _contra_cerrado(tr, fuente, S_EDO, [], t_fin="0.9", tol=mp.mpf(10) ** -30)
    assert len(cruces) > 20
    _c2, vt, _V = _clamp_cerrado(fuente, "0.9")
    t_a = mp.mpf(str(tr.trozos[tr.ciclo[0]].t_ini))
    for t in ("0.0003", "0.0015", "0.0035", "0.006", "0.1"):
        assert mp.mpf(t) < t_a
        assert abs(mp.mpf(str(tr.evalua(Decimal(t)))) - vt(t)) < mp.mpf(10) ** -40, t
    for t in ("0.2005", "0.3871"):        # tras el cierre: acotado por TOL_REPITE
        assert mp.mpf(t) > t_a
        assert abs(mp.mpf(str(tr.evalua(Decimal(t)))) - vt(t)) < mp.mpf(10) ** -24, t
