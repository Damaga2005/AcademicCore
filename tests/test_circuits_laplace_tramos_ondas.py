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

Vigesimoquinta tanda (2026-11-11):

* `laplace_tramos._refina` (cambio del motor): el punto fijo del régimen periódico
  por Newton y el resto lineal del transitorio; el PWL periódico pasa a 10⁻⁴⁰
  también tras el cierre (antes 10⁻³⁰ / 10⁻²⁴).
* `pwl` con `r` en un tramo que acaba a mitad de la rampa (horizonte), a 10⁻⁴⁰.
* `am` y `sffm` sobre un clamp con C (τ = 0,1 ms): `_clamp_cerrado` con
  exponenciales complejas y `_clamp_quad` (variación de constantes con `mp.quad`,
  sin series), que coinciden entre sí a 10⁻⁵⁰. AM a 10⁻⁴⁰ (~460 s), SFFM a 10⁻²⁸
  (cola de Bessel del motor; ~940 s).
* Un subarmónico verdadero de orden 2 (oscilador de resistencia negativa forzado
  por una cuadrada) contra `_vdp_cerrado` (exponencial de matriz a mano), a 10⁻⁴⁰;
  `perf` (~57 min de motor).

Vigesimosexta tanda (2026-11-11):

* `transitorio_general.COLA_SFFM` de 10⁻³⁰ a 10⁻⁵⁵: las dos pruebas del SFFM pasan
  de 10⁻²⁸ a 10⁻⁴⁰.
* `laplace_tramos._refina_ciclo`: el ciclo límite con fuentes constantes, contra
  `_vdp_cerrado(forzado=False)`, a 10⁻⁴⁰ (antes 10⁻²⁴ en V(s) y 10⁻²² en v(t)).
* El SFFM de fs = 10 Hz y mdi = 1 sobre el clamp con C, sin cortarlo: `perf`
  (~78 min), a 10⁻⁴⁰ contra `_clamp_quad`.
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

def _clamp_cerrado(fuente, t_fin=None, R1=3000, R2=7000, n=600, paso=None):
    """El clamp con v_s = A + B·t + Σ c·e^{−β·t} (t absoluto) en cada tramo
    `(t0, A, B, ((c, β), ...))` de `fuente`, resuelto a mano en mpmath: en cada estado
    v' = −λ·v + g(t), con solución particular a + b·t + Σ d·e^{−βt} y homogénea
    K·e^{−λt}; los cruces de v = Vγ por muestreo (n puntos por tramo, o pasos de
    `paso` s si son más; uno de [t0, t0 + 1 s] en el último) y `findroot`; la
    transformada de cada trozo, integrada a mano. c y β pueden ser complejos (una
    senoide son dos, conjugados: la suma es real). Con `t_fin` se trunca ahí (para un régimen periódico; error ≤ e^{−Re s·t_fin}).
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
            ds = tuple((mp.mpmathify(c) / R1 / C / (lam - mp.mpmathify(be)), mp.mpmathify(be))
                       for c, be in ex)
            vp = mp.re(a + b * t0 + sum(d * mp.exp(-be * t0) for d, be in ds))
            K = (v0 - vp) * mp.exp(lam * t0)

            def v(t, a=a, b=b, ds=ds, K=K, lam=lam):     # c, β complejos en pares conjugados
                return mp.re(a + b * t + sum(d * mp.exp(-be * t) for d, be in ds)
                             + K * mp.exp(-lam * t))
            fin = t1 if t1 is not None else t0 + 1
            nn = n if paso is None else max(n, int(mp.ceil((fin - t0) / mp.mpf(paso))))
            h = (fin - t0) / nn
            corte = None
            for k in range(nn):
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
                return mp.re(a + b * t + sum(d * mp.exp(-be * t) for d, be in ds)
                             + K * mp.exp(-lam * t))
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


def _clamp_quad(vs, t_fin, ss, cortes=(), R1=3000, R2=7000, paso="1e-4"):
    """Otro oráculo del clamp, para cualquier fuente: variación de constantes,
    v(t) = v(t_k)·e^{−λ(t − t_k)} + ∫_{t_k}^t e^{−λ(t − u)}·g(u) du con `mp.quad` y la
    fuente `vs(t)` escrita a mano (sin series), paso a paso (`paso` s; los `cortes`
    de la fuente también parten); los cruces por `findroot` sobre esa integral, y
    ∫ v·e^{−st} de cada paso por la identidad de la EDO lineal
    (s + λ)·∫ v·e^{−st} = ∫ g·e^{−st} − [v·e^{−st}] (una `quad` más por s).
    Devuelve (cruces, v(t), {s: V(s) truncada en t_fin})."""
    vg, R1, R2, C = mp.mpf("0.7"), mp.mpf(R1), mp.mpf(R2), mp.mpf(10) ** -6
    t_fin, paso = mp.mpf(t_fin), mp.mpf(paso)
    ss = [mp.mpmathify(z) for z in ss]
    acc = [mp.mpc(0) for _ in ss]
    marcas, cruces = [], []          # (t, v, on) al empezar cada paso
    bordes = sorted({mp.mpf(c) for c in cortes if 0 < mp.mpf(c) < t_fin} | {t_fin})

    def avanza(t0, v0, on, t):
        lam = (1 / R1 + (1 / R2 if on else 0)) / C
        if t == t0:
            return v0
        g = mp.quad(lambda u: mp.exp(-lam * (t - u)) * (vs(u) / R1 + (vg / R2 if on else 0)),
                    [t0, t]) / C
        return v0 * mp.exp(-lam * (t - t0)) + g

    def integra(t0, v0, on, t1, v1):
        lam = (1 / R1 + (1 / R2 if on else 0)) / C
        for i, z in enumerate(ss):
            gi = mp.quad(lambda u: (vs(u) / R1 + (vg / R2 if on else 0)) / C * mp.exp(-z * u),
                         [t0, t1])
            acc[i] += (gi - v1 * mp.exp(-z * t1) + v0 * mp.exp(-z * t0)) / (z + lam)

    t, v, on = mp.mpf(0), mp.mpf(0), False
    for b in bordes:
        while t < b:
            t1 = min(t + paso, b)
            v1 = avanza(t, v, on, t1)
            marcas.append((t, v, on))
            if (v1 - vg) * (1 if on else -1) < 0:          # sale del estado en (t, t1)
                tc = mp.findroot(lambda x: avanza(t, v, on, x) - vg, (t + (t1 - t) / 10 ** 9, t1),
                                 solver="anderson")
                integra(t, v, on, tc, vg)
                cruces.append(tc)
                t, v, on = tc, vg, not on
                continue
            integra(t, v, on, t1, v1)
            t, v = t1, v1

    def vt(x):
        x = mp.mpf(x)
        t0, v0, on0 = max((m for m in marcas if m[0] <= x), key=lambda m: m[0])
        return avanza(t0, v0, on0, x)
    return cruces, vt, dict(zip(ss, acc))


def _contra_cerrado(tr, fuente, ss, ts, t_fin=None, tol=mp.mpf(10) ** -40, **red):
    cruces, vt, Vs = _clamp_cerrado(fuente, t_fin, **red)
    todos = cruces
    if tr.ciclo is not None:
        # los trozos del ciclo son los de la órbita periódica (refinada): sus cambios
        # se comparan con los del oráculo muchos periodos después, donde el
        # transitorio ya no cuenta; los de antes de t_a, uno a uno
        t_a = mp.mpf(str(tr.trozos[tr.ciclo[0]].t_ini))
        per = mp.mpf(str(tr.ciclo[1]))
        m = int(mp.floor((mp.mpf(t_fin) - t_a) / per)) - 2
        assert m >= 5
        for x in tr.trozos[tr.ciclo[0]:]:
            t = mp.mpf(str(x.t_ini)) + m * per
            cerca = [c for c in todos if abs(c - t) < mp.mpf(10) ** -15]
            assert len(cerca) <= 1
            if cerca:
                assert abs(cerca[0] - t) < tol, (x.t_ini, m)
        assert any(abs(c - (mp.mpf(str(x.t_ini)) + m * per)) < tol
                   for x in tr.trozos[tr.ciclo[0]:] for c in todos)
        cruces = [c for c in cruces if c < t_a]
    else:
        ultimo = mp.mpf(str(tr.trozos[-1].t_ini)) + mp.mpf(10) ** -20
        cruces = [c for c in cruces if c <= ultimo]
    nuestros = [mp.mpf(str(x.t_ini)) for x in tr.trozos
                if any(abs(mp.mpf(str(x.t_ini)) - c) < mp.mpf(10) ** -20 for c in cruces)]
    assert len(nuestros) == len(cruces) and len(cruces) > 0
    for a, b in zip(nuestros, cruces):
        assert abs(a - b) < tol, (a, b)
    cruces = todos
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
    es la fórmula, no la serie de Bessel del motor (cola ≤ 10⁻⁵⁵ relativa desde la
    vigesimosexta tanda; antes 10⁻³⁰ y la prueba pedía 10⁻²⁸)."""
    wave = {"type": "sffm", "vo": q("0 V"), "va": q("5 V"), "fc": Decimal(50),
            "mdi": Decimal(1), "fs": Decimal(10)}
    tr = LT.resolver_laplace_a_tramos(_media_onda(wave), "o", {"D1": VG})
    assert tr.ciclo is not None and tr.ciclo[1] == Decimal("0.1")

    def vs(t):
        w = 2 * mp.pi
        return 5 * mp.sin(w * 50 * t + mp.sin(w * 10 * t))
    # la serie de Bessel truncada a 10⁻⁵⁵·va: a 10⁻⁴⁰
    def v(t):
        return max(mp.mpf(0), vs(t) - mp.mpf("0.7"))
    per = mp.mpf(1) / 10
    nodos = [mp.mpf(0)] + _cruces(lambda t: vs(t) - mp.mpf("0.7"), per) + [per]
    for s in (mp.mpf(20), mp.mpc(5, 400)):
        esperado = mp.quad(lambda t: v(t) * mp.exp(-s * t), nodos) / (1 - mp.exp(-s * per))
        assert abs(_mpc(tr.en_s(_s(s))) - esperado) < mp.mpf(10) ** -40 * abs(esperado), s
    for t in ("0.0042", "0.0571", "0.3333"):
        assert abs(mp.mpf(str(tr.evalua(Decimal(t)))) - v(mp.mpf(t))) < mp.mpf(10) ** -40, t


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
    # contra la forma cerrada truncada en 0,9 s (e^{−135} con Re s ≥ 150), a 10⁻⁴⁰ también
    # tras el cierre: el régimen se cierra cuando el estado cambia ≤ 10⁻²⁵ en un periodo
    # y, desde la vigesimoquinta tanda, `laplace_tramos._refina` refina el punto fijo y
    # suma el resto lineal del transitorio. Medido: V(s) 7·10⁻⁵⁰ (s = 1000), 10⁻⁴⁹
    # (300 + 2000j), 2·10⁻⁵⁰ (150); v(t) ≤ 8·10⁻⁵⁰ (antes de refinar: 10⁻³⁶ en V(150)
    # y 1,4·10⁻²⁶ en v(0,3871))
    assert tr.lineal is not None and len(tr.lineal.e0) == 1
    assert Decimal("1e-30") < abs(tr.lineal.e0[0]) < Decimal("1e-25")   # cierre a 10⁻²⁵
    cruces = _contra_cerrado(tr, _fuente_pwlr(), S_EDO + [complex(150, 700)],
                             ["0.0003", "0.0015", "0.0035", "0.006", "0.1", "0.15",
                              "0.1505", "0.2005", "0.3871", "0.8"], t_fin="0.9")
    assert len(cruces) > 20
    t_a = mp.mpf(str(tr.trozos[tr.ciclo[0]].t_ini))
    assert mp.mpf("0.1") < t_a < mp.mpf("0.1505")


def _fuente_pwlr(n=75):
    fuente = [(0, 0, 0, ())]
    for k in range(n):
        t0 = mp.mpf("0.0005") + k * mp.mpf("0.012")
        fuente += [(t0, -5000 * t0, 5000, ()), (t0 + mp.mpf("0.001"), 5, 0, ()),
                   (t0 + mp.mpf("0.002"), 5 + 5000 * (t0 + mp.mpf("0.002")), -5000, ()),
                   (t0 + mp.mpf("0.003"), 0, 0, ())]
    return fuente


PWL_R = {"type": "pwl", "points": [(Decimal(0), q("0 V")), (Decimal("0.001"), q("5 V")),
                                   (Decimal("0.002"), q("5 V")), (Decimal("0.003"), q("0 V")),
                                   (Decimal("0.012"), q("0 V"))],
         "r": Decimal(0), "td": Decimal("0.0005")}


@pytest.mark.parametrize("hor", [
    "0.025",                                         # 1 periodo y medio
    pytest.param("0.121", marks=pytest.mark.slow),   # 9 periodos y medio (~70 s)
])
def test_pwl_con_r_en_un_tramo_que_acaba_a_mitad_de_periodo(hor):
    """El tramo [0, T) acaba a 0,5 ms de empezar la rampa de un periodo (el PWL con
    `td` y `r` de arriba): la transformada finita ∫₀^T, contra la forma cerrada
    truncada en T, a 10⁻⁴⁰ (cruces, V(s) también con Re s < 0, v(t) hasta T). Con
    diodos y un tramo con final no hay mapa de periodos (`transitorio_periodico.
    con_diodos` solo lo usa sin final): los dos casos van por `quiebres` con b finito,
    que parte el PWL repetido periodo a periodo hasta T."""
    tr = LT.resolver_laplace_a_tramos(_clamp(PWL_R), "n2", {"D1": VG}, horizonte=hor)
    T = Decimal(hor)
    assert tr.ciclo is None and tr.truncada_en == T
    ult = tr.trozos[-1]
    assert ult.t_fin == T and ult.t_ini == T - Decimal("0.0005")    # mitad de la rampa
    fuente = [f for f in _fuente_pwlr() if mp.mpf(f[0]) < mp.mpf(hor)]
    cruces = _contra_cerrado(tr, fuente, S_EDO + [-50],
                             ["0.0003", "0.006", str(T - Decimal("0.0001"))], t_fin=hor)
    assert len(cruces) == (4 if hor == "0.025" else 20)
    with pytest.raises(Exception, match="horizonte"):
        tr.evalua(T + Decimal("0.001"))


# --------------------------------------------------------------------------- #
# Vigesimoquinta tanda (2026-11-11): AM y SFFM con almacenadores
# --------------------------------------------------------------------------- #
#
# Sobre el clamp de arriba (τ = 3 ms) el motor no acabó en 17–25 min. Con
# R1 = 100 Ω, C = 1 µF, R2 = 200 Ω (τ = 0,1 ms y 67 µs) el transitorio muere en
# un periodo de la fuente y el régimen se cierra pronto.

def _clamp_rapido(wave):
    c = Circuit("clamp rápido con onda")
    c.add(Component("V1", "V", q("0 V"), {"+": "n1", "-": "0"}, {"wave": wave}))
    c.add(Component("R1", "R", q("100 ohm"), {"1": "n1", "2": "n2"}))
    c.add(Component("C1", "C", q("1 uF"), {"1": "n2", "2": "0"}))
    c.add(Component("D1", "D", None, {"A": "n2", "K": "n3"}))
    c.add(Component("R2", "R", q("200 ohm"), {"1": "n3", "2": "0"}))
    return c


def _am_exponenciales():
    """3·(1 + sin ωm·t)·sin ωc·t = 3 sin ωc·t + 1,5 cos(ωc − ωm)t − 1,5 cos(ωc + ωm)t,
    en pares conjugados c·e^{−βt} (a mano, no `componentes_am`)."""
    w = 2 * mp.pi
    wc, wm = w * 100, w * 50
    j = mp.mpc(0, 1)
    return ((-1.5 * j, -j * wc), (1.5 * j, j * wc),
            (0.75, -j * (wc - wm)), (0.75, j * (wc - wm)),
            (-0.75, -j * (wc + wm)), (-0.75, j * (wc + wm)))


def test_los_dos_oraculos_del_clamp_coinciden_con_am():
    """`_clamp_cerrado` (exponenciales complejas) y `_clamp_quad` (variación de
    constantes con la fórmula del AM) no comparten código: cruces, V(s) y v(t) a 10⁻⁵⁰."""
    cr1, vt1, Vs1 = _clamp_cerrado([(0, 0, 0, _am_exponenciales())], "0.06", R1=100, R2=200,
                                   paso="1e-4")
    cr2, vt2, V2 = _clamp_quad(lambda u: _vs_am(u), "0.06", [mp.mpc(2000, 3000)], R1=100,
                               R2=200, paso="1e-4")
    assert len(cr1) == len(cr2) == 12
    assert max(abs(a - b) for a, b in zip(cr1, cr2)) < mp.mpf(10) ** -50
    z = mp.mpc(2000, 3000)
    assert abs(Vs1(z) - V2[z]) < mp.mpf(10) ** -50 * abs(V2[z])
    assert abs(vt1("0.0331") - vt2("0.0331")) < mp.mpf(10) ** -50


@pytest.mark.slow
def test_am_sobre_el_clamp_con_condensador():
    """AM (fc = 100 Hz, fm = 50 Hz, periodo 20 ms) sobre el clamp con C: el régimen
    se cierra y se refina; contra la forma cerrada a 10⁻⁴⁰ (cruces, V(s), v(t) antes y
    después del cierre) y V(1000) también contra `_clamp_quad`."""
    tr = LT.resolver_laplace_a_tramos(_clamp_rapido(AM), "n2", {"D1": VG})
    assert tr.ciclo is not None and tr.ciclo[1] == Decimal("0.02")
    assert [x.estados["D1"] for x in tr.trozos[:5]] == ["OFF", "ON", "OFF", "ON", "OFF"]
    ss = [1000, complex(300, 2000), 250]                 # e^{−125} en t_fin = 0,5
    cruces = _contra_cerrado(tr, [(0, 0, 0, _am_exponenciales())], ss,
                             ["0.0003", "0.0071", "0.0199", "0.0331", "0.0777", "0.3141"],
                             t_fin="0.5", R1=100, R2=200, paso="1e-4")
    assert len(cruces) >= 4
    _cr, _vt, V = _clamp_quad(lambda u: _vs_am(u), "0.12", [1000], R1=100, R2=200)
    e = V[mp.mpf(1000)]
    assert abs(_mpc(tr.en_s(_s(1000))) - e) < mp.mpf(10) ** -40 * abs(e)


# --------------------------------------------------------------------------- #
# El refinado del régimen periódico falla cerrado
# --------------------------------------------------------------------------- #

def test_refinado_sin_residuo_aceptable_no_se_refina_y_se_dice(monkeypatch, am_periodico):
    """Si |F(x*) − x*| pasa de la tolerancia, se queda el cierre a 10⁻²⁵ (lineal None)
    y la traza lo dice; la transformada es la del cierre sin refinar."""
    from academic_core.domain.circuits.circuits.pasos import Traza
    monkeypatch.setattr(LT, "_TOL_PUNTO_FIJO", Decimal(-1))
    tz = Traza()
    tr = LT.resolver_laplace_a_tramos(_media_onda(AM), "o", {"D1": VG}, traza=tz)
    assert tr.lineal is None and am_periodico.lineal is not None
    assert any(p.regla == "régimen periódico sin refinar" and "residuo" in p.despues
               for p in tz.pasos)
    for s in (mp.mpf(30), mp.mpc(10, 700)):
        a, b = _mpc(tr.en_s(_s(s))), _mpc(am_periodico.en_s(_s(s)))
        assert abs(a - b) < mp.mpf(10) ** -40 * abs(b)     # aquí e₀ = 0: no cambia


def test_refinado_que_cambia_la_secuencia_no_se_refina(monkeypatch):
    """Si un bloque rehecho no da la misma secuencia de estados de los diodos, no se
    refina (no se combinan bloques distintos)."""
    from academic_core.domain.circuits.circuits import transitorio_periodico as TP
    from academic_core.domain.circuits.circuits.pasos import Traza
    original = TP._Periodos.simula

    def corta(self, a0, q, x):
        sols, xf = original(self, a0, q, x)
        return sols[:-1], xf                    # un periodo menos: otra secuencia
    monkeypatch.setattr(TP._Periodos, "simula", corta)
    tz = Traza()
    tr = LT.resolver_laplace_a_tramos(_media_onda(AM), "o", {"D1": VG}, traza=tz)
    assert tr.lineal is None
    assert any(p.regla == "régimen periódico sin refinar" and "secuencia" in p.despues
               for p in tz.pasos)


# --------------------------------------------------------------------------- #
# Un subarmónico verdadero (vigesimoquinta tanda)
# --------------------------------------------------------------------------- #
#
# El mapa de Poincaré de una red de un solo estado es monótono (las soluciones de
# una EDO escalar no se cruzan), así que no puede dar periodo 2: hace falta una red
# de dos estados con elemento activo. Es el oscilador de resistencia negativa de
# `test_circuits_ci2_diodos_sin_limites._vdp` (C = 100 µF, L = 10 mH con 1 Ω,
# G = −50 mS, diodos Vγ = 0,7 V + 5 Ω contra ±1 V), forzado por una cuadrada de
# ±12 V y periodo T = 3,25 ms a través de 100 Ω. Un barrido en float (scipy,
# 160 periodos) da |x(t + T) − x(t)| ≈ 3,4 y |x(t + 2T) − x(t)| en el ruido: se
# engancha 1:2 (la natural es ≈ 153,7 Hz ≈ 1/(2T)).

def _vdp_parametros():
    """Se construyen a la precisión del momento (60 cifras en las pruebas): hechos al
    importar el módulo saldrían con las 15 por defecto de mpmath (0,05 y 3,25·10⁻³
    no son exactos en binario) y el oráculo perdería 35 cifras."""
    return {"C": mp.mpf(10) ** -4, "L": mp.mpf(10) ** -2, "RL": mp.mpf(1),
            "g": mp.mpf("0.05"), "Rd": mp.mpf(5), "VU": mp.mpf("1.7"), "Rf": mp.mpf(100),
            "A": mp.mpf(12), "T": mp.mpf("0.00325")}


def _vdp_cerrado(t_fin, ss, x0=("0.1", "0"), paso="2e-5", forzado=True):
    """El oscilador forzado resuelto a mano en mpmath: en cada estado de los diodos
    y cada medio periodo de la cuadrada, x' = A·x + b con x = (v_C, i_L), así que
    x(t) = e^{A(t − t0)}·(x0 + A⁻¹b) − A⁻¹b (`mp.expm`); los cambios de los diodos
    (v = ±1,7 V) por muestreo y `findroot`; ∫ v·e^{−st} de cada trozo con
    (A − sI)⁻¹·(e^{(A − sI)Δ} − I). Devuelve (cambios, v(t), {s: V(s) hasta t_fin}).
    Con `forzado=False`, el oscilador solo (sin la fuente ni los 100 Ω): ciclo límite."""
    p = _vdp_parametros()
    gf = 1 / p["Rf"] if forzado else 0
    t_fin, paso = mp.mpf(t_fin), mp.mpf(paso)
    ss = [mp.mpmathify(z) for z in ss]
    acc = {z: mp.mpc(0) for z in ss}
    trozos, cambios = [], []

    def sistema(d, nivel):        # d: +1 D1 ON, −1 D2 ON, 0 los dos OFF
        gd = 1 / p["Rd"] if d else 0
        A = mp.matrix([[(p["g"] - gf - gd) / p["C"], -1 / p["C"]],
                       [1 / p["L"], -p["RL"] / p["L"]]])
        b = mp.matrix([(nivel * gf + d * p["VU"] * gd) / p["C"], 0])
        return A, b

    def sale(d, v):               # > 0 mientras el estado vale
        if d == 1:
            return v - p["VU"]
        if d == -1:
            return -p["VU"] - v
        return min(p["VU"] - v, v + p["VU"])

    def entra(v):
        return 1 if v > p["VU"] else (-1 if v < -p["VU"] else 0)

    x = mp.matrix([mp.mpf(x0[0]), mp.mpf(x0[1])])
    d = entra(x[0])
    t, k = mp.mpf(0), 0
    while t < t_fin:
        borde = min((k + 1) * p["T"] / 2, t_fin)
        nivel = p["A"] if k % 2 == 0 else -p["A"]
        while t < borde:
            A, b = sistema(d, nivel)
            xp = mp.lu_solve(A, b)
            c0 = x + xp

            def xt(tt, A=A, c0=c0, xp=xp, t0=t):
                return mp.expm(A * (tt - t0)) * c0 - xp
            n = max(2, int(mp.ceil((borde - t) / paso)))
            h = (borde - t) / n
            fin = borde
            for j in range(n):
                a, bb = t + j * h + (h / 10 ** 9 if j == 0 else 0), t + (j + 1) * h
                if sale(d, xt(bb)[0]) < 0:
                    if sale(d, xt(a)[0]) < 0:
                        raise AssertionError("estado sin validez al empezar el paso")
                    fin = mp.findroot(lambda tt: sale(d, xt(tt)[0]), (a, bb), solver="anderson")
                    break
            trozos.append((t, fin, A, c0, xp, d))
            for z in ss:
                M = A - z * mp.eye(2)
                integ = mp.lu_solve(M, (mp.expm(M * (fin - t)) - mp.eye(2)) * c0)
                acc[z] += mp.exp(-z * t) * integ[0] - xp[0] * (mp.exp(-z * t) - mp.exp(-z * fin)) / z
            x = xt(fin)
            if fin < borde:
                cambios.append(fin)
                d = 0 if d else (1 if x[0] > 0 else -1)
            t = fin
        k += 1

    def vt(tt):
        tt = mp.mpf(tt)
        for t0, t1, A, c0, xp, _d in trozos:
            if t0 <= tt < t1:
                return (mp.expm(A * (tt - t0)) * c0 - xp)[0]
        raise ValueError(tt)
    return cambios, vt, acc


SFFM_C = {"type": "sffm", "vo": q("0 V"), "va": q("5 V"), "fc": Decimal(100),
          "mdi": Decimal("0.5"), "fs": Decimal(50)}


def _vs_sffm_c(t):
    w = 2 * mp.pi
    return 5 * mp.sin(w * 100 * t + mp.sin(w * 50 * t) / 2)


@pytest.mark.slow
def test_sffm_sobre_el_clamp_con_condensador():
    """SFFM (fc = 100 Hz, fs = 50 Hz, mdi = 0,5; periodo 20 ms) sobre el clamp con C,
    contra `_clamp_quad` con la fórmula sin(ωc·t + m·sin ωs·t) (no la serie de Bessel
    del motor): V(s) en dos puntos, los cruces y v(t) antes y después del cierre, a
    10⁻⁴⁰ (la cola de Bessel del motor es ≤ 10⁻⁵⁵·va desde la vigesimosexta tanda;
    antes 10⁻³⁰ y la prueba pedía 10⁻²⁸)."""
    tr = LT.resolver_laplace_a_tramos(_clamp_rapido(SFFM_C), "n2", {"D1": VG})
    assert tr.ciclo is not None and tr.ciclo[1] == Decimal("0.02")
    ss = [mp.mpf(1000), mp.mpc(1200, 2500)]                 # e^{−120} en t_fin = 0,12
    cruces, vt, V = _clamp_quad(_vs_sffm_c, "0.12", ss, R1=100, R2=200)
    tol = mp.mpf(10) ** -40
    for z in ss:
        assert abs(_mpc(tr.en_s(_s(complex(z)))) - V[z]) < tol * abs(V[z]), z
    nuestros = [mp.mpf(str(x.t_ini)) for x in tr.trozos[1:]]
    for c in cruces:
        if c < nuestros[-1]:
            assert min(abs(c - m) for m in nuestros) < tol, c
    for t in ("0.0003", "0.0071", "0.0331", "0.0777", "0.1111"):
        assert abs(mp.mpf(str(tr.evalua(Decimal(t)))) - vt(t)) < tol, t


def _vdp_forzado():
    from tests.test_circuits_ci2_diodos_sin_limites import _vdp
    c = _vdp()
    c.add(Component("V7", "V", q("0 V"), {"+": "s", "-": "0"},
                    {"wave": {"type": "pulse", "v1": q("-12 V"), "v2": q("12 V"),
                              "td": Decimal(0), "tr": Decimal(0), "tf": Decimal(0),
                              "width": Decimal("0.001625"), "period": Decimal("0.00325")}}))
    c.add(Component("R7", "R", q("100 ohm"), {"1": "s", "2": "x"}))
    return c


def test_el_oraculo_del_oscilador_contra_scipy():
    """`_vdp_cerrado` contra la EDO integrada por scipy (DOP853, paso ≤ 1 µs) en los
    primeros 50 ms: 10⁻⁹ (lo que da la doble con las discontinuidades de la cuadrada)."""
    import numpy as np  # noqa: F401
    from scipy.integrate import solve_ivp
    _ch, vt, _acc = _vdp_cerrado("0.05", [300])

    def rhs(t, y):
        v, i = y
        nivel = 12.0 if (t % 0.00325) < 0.001625 else -12.0
        idd = (v - 1.7) / 5 if v > 1.7 else (v + 1.7) / 5 if v < -1.7 else 0.0
        return [(0.05 * v - i - idd + (nivel - v) / 100) / 1e-4, (v - i) / 1e-2]
    sol = solve_ivp(rhs, (0, 0.05), [0.1, 0.0], method="DOP853", rtol=1e-12, atol=1e-14,
                    max_step=1e-6, dense_output=True)
    for t in (0.001, 0.0123, 0.0301, 0.0499):
        assert abs(float(vt(repr(t))) - sol.sol(t)[0]) < 1e-9, t


@pytest.mark.perf
def test_subarmonico_verdadero_de_orden_2_en_laplace_a_tramos():
    """Lenta (~57 min medidos, una pasada: 261 periodos hasta el cierre y unos 1000
    trozos). El régimen se cierra cada 2 periodos (subarmónico verdadero: el de
    orden 1 no se repite) y se refina con dos estados; contra `_vdp_cerrado`
    (exponencial de matriz a mano, 60 cifras) truncado en 5,3 s (e^{−106} con
    Re s ≥ 20): V(s), v(t) antes y después del cierre y los instantes de cambio, a
    10⁻⁴⁰. Con s = 20 el tramo tras el cierre (t_a ≈ 0,84 s) pesa ~10⁻⁷ en V(s): se
    contrasta a ~10⁻³³ relativo."""
    from academic_core.domain.circuits.circuits.pasos import Traza
    modelos = {r: ModeloDiodo(r, "VGAMMA_RS", F(7, 10), F(5)) for r in ("D1", "D2")}
    tz = Traza()
    tr = LT.resolver_laplace_a_tramos(_vdp_forzado(), "x", modelos, {"C1": F(1, 10)},
                                      traza=tz)
    assert any("cada 2 periodos (subarmónico)" in p.regla for p in tz.pasos)
    assert tr.ciclo is not None and tr.ciclo[1] == Decimal("0.0065")
    assert tr.lineal is not None and len(tr.lineal.e0) == 2
    t_a = mp.mpf(str(tr.trozos[tr.ciclo[0]].t_ini))
    ss = [mp.mpf(20), mp.mpc(60, 800), mp.mpf(300)]
    cambios, vt, V = _vdp_cerrado("5.3", ss)
    tol = mp.mpf(10) ** -40
    for z in ss:
        assert abs(_mpc(tr.en_s(_s(complex(z)))) - V[z]) < tol * abs(V[z]), z
    for t in ("0.001", "0.05", "0.3", "0.5", "0.9", "1.3", "2.1234", "4.9"):
        assert abs(mp.mpf(str(tr.evalua(Decimal(t)))) - vt(t)) < tol, t
    # los cambios de los diodos: antes de t_a uno a uno; los del ciclo, contra los del
    # oráculo 600 bloques después (los bordes de la cuadrada no son cambios)
    previos = [c for c in cambios if c < t_a]
    nuestros = [mp.mpf(str(x.t_ini)) for x in tr.trozos[:tr.ciclo[0]]]
    for c in previos:
        assert min(abs(c - m) for m in nuestros) < tol, c
    largo = mp.mpf("0.0065")
    en_ciclo = 0
    for x in tr.trozos[tr.ciclo[0]:]:
        t = mp.mpf(str(x.t_ini)) + 600 * largo
        cerca = [c for c in cambios if abs(c - t) < mp.mpf(10) ** -15]
        if cerca:
            assert abs(cerca[0] - t) < tol, x.t_ini
            en_ciclo += 1
    assert en_ciclo >= 2
    # verdadero: en el régimen (oráculo) v(t + T) ≠ v(t) y v(t + 2T) = v(t)
    T = mp.mpf("0.00325")
    t0 = mp.mpf("4.5")
    assert max(abs(vt(t0 + k * T / 7 + T) - vt(t0 + k * T / 7)) for k in range(7)) > 0.1
    assert max(abs(vt(t0 + k * T / 7 + 2 * T) - vt(t0 + k * T / 7)) for k in range(7)) < tol


# --------------------------------------------------------------------------- #
# Vigesimosexta tanda (2026-11-11): el ciclo límite con fuentes constantes, refinado
# --------------------------------------------------------------------------- #

def _vdp_libre():
    from tests.test_circuits_laplace_tramos import _vdp
    return _vdp()


VDP_MODELOS = {r: ModeloDiodo(r, "VGAMMA_RS", F(7, 10), F(5)) for r in ("D1", "D2")}


@pytest.mark.slow
def test_ciclo_limite_refinado_contra_la_exponencial_de_matriz():
    """El oscilador solo (ciclo límite, P ≈ 6,5 ms) con C1 = 0,1 V: `_Poincare` cierra
    a 10⁻²⁵ en la sección y `_refina_ciclo` halla (x*, T*) por Newton con la condición
    de fase y suma el resto lineal con la monodromía. Contra `_vdp_cerrado(forzado=
    False)` truncado en 2 s (e^{−120} con Re s ≥ 60): V(s), v(t) antes y hasta 1,9 s
    después del cierre y los instantes de cambio, a 10⁻⁴⁰. Medido (s = 60, 60 + 500j,
    200; hasta 1,9 s), con el arranque del ciclo corregido por la fase asintótica
    (vigesimoséptima): V(s) ≤ 1,3·10⁻⁴⁸ y v(t) ≤ 1,4·10⁻⁴⁶ (antes del arranque
    corregido, ≤ 5·10⁻⁴⁸ y 1,5·10⁻⁴⁵; sin refinar, 10⁻²⁴ y 10⁻²², creciente con t).
    ~3 min de motor y ~3 de oráculo."""
    from academic_core.domain.circuits.circuits.pasos import Traza
    tz = Traza()
    tr = LT.resolver_laplace_a_tramos(_vdp_libre(), "x", VDP_MODELOS,
                                      {"C1": F(1, 10), "L1": F(0)}, traza=tz)
    assert any(p.regla == "ciclo límite refinado" for p in tz.pasos)
    assert tr.lineal is not None and len(tr.lineal.e0) == 2
    i_a, per = tr.ciclo
    assert abs(per - Decimal("0.0065067811702720289407397")) < Decimal("1e-24")
    with __import__("decimal").localcontext() as ctx:
        ctx.prec = 60                   # (a las 28 por defecto la resta no llega)
        assert abs(tr.trozos[-1].t_fin - tr.trozos[i_a].t_ini - per) < Decimal("1e-48")
    ss = [mp.mpf(60), mp.mpc(60, 500), mp.mpf(200)]
    cambios, vt, V = _vdp_cerrado("2.0", ss, forzado=False)
    tol = mp.mpf(10) ** -40
    for z in ss:
        assert abs(_mpc(tr.en_s(_s(complex(z)))) - V[z]) < tol * abs(V[z]), z
    for t in ("0.01", "0.05", "0.1", "0.2", "0.5", "1.0", "1.9"):
        assert abs(mp.mpf(str(tr.evalua(Decimal(t)))) - vt(t)) < tol, t
    t_a = mp.mpf(str(tr.trozos[i_a].t_ini))
    nuestros = [mp.mpf(str(x.t_ini)) for x in tr.trozos[1:i_a]]
    for c in [c for c in cambios if c < t_a]:
        assert min(abs(c - m) for m in nuestros) < tol, c
    # (vigesimoséptima) el ciclo arranca en t_m − c, con c la fase asintótica: los
    # cambios reales tienden a los guardados con el multiplicador no trivial (~0,014
    # por vuelta; medido 1,3·10⁻²⁸ en la primera, 4·10⁻⁴⁷ en la 10.ª) y desde la 30.ª
    # quedan a ~10⁻⁵⁰, con la deriva del periodo a 50 cifras (~10⁻⁵¹ s por vuelta;
    # 2,6·10⁻⁴⁹ en la 290.ª). Antes, todos desplazados la misma φ = O(10⁻²⁵).
    assert any(p.regla == "ciclo límite refinado" and "fase asintótica" in p.despues
               for p in tz.pasos)
    P = mp.mpf(str(per))
    previo = None
    for k in (0, 1, 2, 5, 30, 100, 290):
        errs = []
        for x in tr.trozos[i_a + 1:]:
            t = mp.mpf(str(x.t_ini)) + k * P
            cerca = [c for c in cambios if abs(c - t) < mp.mpf(10) ** -15]
            assert len(cerca) == 1, (k, x.t_ini)
            errs.append(abs(cerca[0] - t))
        assert len(errs) >= 3
        peor = max(errs)
        assert peor < mp.mpf(10) ** -25, k
        if k <= 5 and previo is not None:
            assert peor < previo / 10, k       # converge (geométrico)
        if k >= 30:
            assert peor < tol, k
        previo = peor


@pytest.mark.perf
def test_ciclo_limite_deriva_del_periodo_hasta_10_s():
    """(vigesimoséptima tanda) Lenta (~3 min de motor y ~17 de oráculo). Lo que queda
    tras el arranque con la fase asintótica es la deriva del periodo guardado con 50
    cifras: contra `_vdp_cerrado(forzado=False)` hasta 10 s (~1500 vueltas), los
    cambios reales menos los guardados crecen lineales con k (medido 9,3·10⁻⁵² s por
    vuelta: 2,6·10⁻⁴⁹ en la 290.ª, 1,4·10⁻⁴⁸ en la 1500.ª) y v(t) queda ≤ 1,6·10⁻⁴⁵
    hasta 9,9 s. Más allá de 10 s no se ha medido."""
    tr = LT.resolver_laplace_a_tramos(_vdp_libre(), "x", VDP_MODELOS,
                                      {"C1": F(1, 10), "L1": F(0)})
    assert tr.lineal is not None
    i_a, per = tr.ciclo
    cambios, vt, _V = _vdp_cerrado("10.0", [mp.mpf(60)], forzado=False)
    for t in ("1.9", "3.0", "5.0", "7.5", "9.9"):
        assert abs(mp.mpf(str(tr.evalua(Decimal(t)))) - vt(t)) < mp.mpf(10) ** -43, t
    P = mp.mpf(str(per))
    ritmos = []
    for k in (290, 500, 1000, 1500):
        for x in tr.trozos[i_a + 1:]:
            t = mp.mpf(str(x.t_ini)) + k * P
            cerca = [c for c in cambios if abs(c - t) < mp.mpf(10) ** -15]
            assert len(cerca) == 1, (k, x.t_ini)
            err = cerca[0] - t
            assert abs(err) < mp.mpf(10) ** -40, k
            ritmos.append(err / k)
    medio = sum(ritmos) / len(ritmos)
    assert abs(medio) < mp.mpf(10) ** -50          # por vuelta: el cuanto de P
    assert max(abs(r - medio) for r in ritmos) < abs(medio) / 5   # lineal en k


@pytest.mark.slow
def test_ciclo_limite_sin_residuo_aceptable_no_se_refina(monkeypatch):
    """El refinado del ciclo límite falla cerrado: con la tolerancia imposible se queda
    el cierre a 10⁻²⁵ (lineal None, el periodo de la última vuelta) y se dice."""
    from academic_core.domain.circuits.circuits.pasos import Traza
    monkeypatch.setattr(LT, "_TOL_PUNTO_FIJO", Decimal(-1))
    tz = Traza()
    tr = LT.resolver_laplace_a_tramos(_vdp_libre(), "x", VDP_MODELOS,
                                      {"C1": F(1, 10), "L1": F(0)}, traza=tz)
    assert tr.lineal is None
    assert any(p.regla == "ciclo límite sin refinar" and "residuo" in p.despues
               for p in tz.pasos)
    assert tr.ciclo[1] == Decimal("0.006506781170272028940739705102086965249424653997613")


@pytest.mark.perf
@pytest.mark.slow  # ~37 min: decisión del usuario 2026-11-26 (sale de -m "not slow")
def test_sffm_lento_sobre_el_clamp_con_condensador():
    """Lenta (~78 min medidos de motor en la vigesimosexta tanda, 74 senoides de Bessel
    con la cola a 10⁻⁵⁵; con `suma_senos` por recurrencia, la prueba entera 2236 s). El SFFM de la media onda (fc = 50 Hz, fs = 10 Hz, mdi = 1, periodo
    100 ms) sobre el clamp con C, que antes no se esperó a terminar. Contra
    `_clamp_quad` hasta 0,35 s: V(s), cruces y v(t) antes y después del cierre (0,2 s)
    a 10⁻⁴⁰. Medido: V(1000) 1,5·10⁻⁵⁰, V(1200 + 2500j) 1,9·10⁻⁵⁰, V(300) 3,5·10⁻⁴⁶ (el
    truncado del oráculo, e^{−105}); v(t) ≤ 1,4·10⁻⁴⁸; cruces 1,5·10⁻⁵¹."""
    wave = {"type": "sffm", "vo": q("0 V"), "va": q("5 V"), "fc": Decimal(50),
            "mdi": Decimal(1), "fs": Decimal(10)}
    tr = LT.resolver_laplace_a_tramos(_clamp_rapido(wave), "n2", {"D1": VG})
    assert tr.ciclo is not None and tr.ciclo[1] == Decimal("0.1")
    assert tr.lineal is not None

    def vs(t):
        w = 2 * mp.pi
        return 5 * mp.sin(w * 50 * t + mp.sin(w * 10 * t))
    ss = [mp.mpf(1000), mp.mpc(1200, 2500), mp.mpf(300)]
    cruces, vt, V = _clamp_quad(vs, "0.35", ss, R1=100, R2=200)
    tol = mp.mpf(10) ** -40
    for z in ss:
        assert abs(_mpc(tr.en_s(_s(complex(z)))) - V[z]) < tol * abs(V[z]), z
    t_a = mp.mpf(str(tr.trozos[tr.ciclo[0]].t_ini))
    nuestros = [mp.mpf(str(x.t_ini)) for x in tr.trozos]
    previos = [c for c in cruces if c < t_a]
    assert len(previos) >= 8
    for c in previos:
        assert min(abs(c - m) for m in nuestros) < tol, c
    for t in ("0.0003", "0.0071", "0.0331", "0.0777", "0.1111", "0.2345", "0.3141"):
        assert abs(mp.mpf(str(tr.evalua(Decimal(t)))) - vt(t)) < tol, t
