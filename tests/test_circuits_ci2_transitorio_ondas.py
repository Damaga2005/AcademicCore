# SPDX-License-Identifier: MIT
"""CI-2, límites L6/L10: ondas `step`/`pulse`, conmutación con alterna y Zener.

`transitorio_ondas` parte cada tramo en los quiebres de sus ondas `step`/`pulse`
(en cada trozo la fuente es `V₀ + k·(t − t₀)`, escalón más rampa en `s`) y
encadena los trozos con el estado de todos los C y L; varios `Tramo` con
senoides son la conmutación con alterna; el Zener añade el estado de ruptura
(BRK) al transitorio con diodos.

Oráculos, independientes del motor:

* **formas cerradas** escritas a mano (RC con escalón, rampa, tren de pulsos
  cuadrados; C en paralelo con Zener);
* la **EDO** integrada por `mpmath.odefun` (Taylor, 25 cifras) con la fuente
  escrita a mano y partida en sus quiebres por la prueba, no por el motor;
* un **RK4** en coma flotante con la característica del Zener escrita a mano
  (sin estados: la corriente es una función de la tensión).

Desde el 2026-11-08 también: la onda `am`, el cierre periódico con diodos y
pulsos, la guarda de Zeno (con un `_segmento` falso) y el origen de las rampas
en un segmento que empieza a mitad de un trozo.

No cubre: un castañeteo real, cambios de estado que entran y salen entre dos
muestras del barrido (se declaran), la UI.
"""

from __future__ import annotations

import math
from decimal import Decimal
from fractions import Fraction

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import laplace_circuito as LC
from academic_core.domain.circuits.circuits import transitorio as T
from academic_core.domain.circuits.circuits import transitorio_ondas as O
from academic_core.domain.circuits.circuits import transitorio_periodico as P
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.invariantes import InvarianteRota
from academic_core.domain.circuits.circuits.pasos import Traza
from academic_core.domain.circuits.circuits.tramos import ModeloDiodo
from academic_core.domain.circuits.circuits.transitorio_senoidal import (
    solve_transitorio_senoidal,
)
from academic_core.domain.circuits.mna.errors import UnsupportedElementError
from academic_core.domain.circuits.units import parse_quantity as q

F = Fraction
D = Decimal
mp = pytest.importorskip("mpmath")


@pytest.fixture(autouse=True)
def _dps():
    # 2026-11-10: restaura la precisión al acabar (antes se quedaba en 25 o en la que
    # pusiera la prueba, y otro fichero de la misma sesión heredaba esa precisión)
    previa = mp.mp.dps
    mp.mp.dps = 25
    yield
    mp.mp.dps = previa


def comp(ref, tipo, valor, pines, par=None):
    return Component(ref, tipo, q(valor) if valor else None, pines, par or {})


def step(v1, v2, t0):
    return {"wave": {"type": "step", "v1": q(f"{v1} V"), "v2": q(f"{v2} V"), "t0": D(t0)}}


def pulse(v1, v2, td, tr, tf, w, per, unidad="V"):
    return {"wave": {"type": "pulse", "v1": q(f"{v1} {unidad}"), "v2": q(f"{v2} {unidad}"),
                     "td": D(td), "tr": D(tr), "tf": D(tf), "width": D(w),
                     "period": D(per)}}


def seno(va, f, vo=0, unidad="V"):
    return {"wave": {"type": "sine", "vo": q(f"{vo} {unidad}"), "va": q(f"{va} {unidad}"),
                     "freq": D(f), "td": D(0)}}


def rc(onda, r="1 kohm", c="1 uF"):
    k = Circuit("rc")
    k.add(comp("V1", "V", "0 V", {"+": "a", "-": "0"}, onda))
    k.add(comp("R1", "R", r, {"1": "a", "2": "b"}))
    k.add(comp("C1", "C", c, {"1": "b", "2": "0"}))
    return k


def cerca(x, y, rel="1e-12"):
    return abs(mp.mpf(str(x)) - y) <= mp.mpf(rel) * max(1, abs(y))


def edo(f, t0, y0, puntos):
    """`mpmath.odefun` desde `t0` con `y0`; devuelve y en cada punto."""
    sol = mp.odefun(f, mp.mpf(t0), [mp.mpf(v) for v in y0])
    return [sol(mp.mpf(t)) for t in puntos]


# --------------------------------------------------------------------------- #
# step y pulse
# --------------------------------------------------------------------------- #

def test_escalon_retrasado_en_rc_es_la_forma_cerrada():
    s = T.solve_transitorio([T.Tramo(rc(step(0, 10, "0.001")), F(0), None)], "C1",
                            T.EstadoInicial("valor", F(0)), Traza())
    assert len(s.tramos) == 2 and s.tramos[0].t_fin == D("0.001")
    for t in ("0.0004", "0.001", "0.0013", "0.004", "0.02"):
        tt = mp.mpf(t)
        ref = 0 if tt <= mp.mpf("0.001") else 10 * (1 - mp.e ** (-(tt - mp.mpf("0.001")) / mp.mpf("0.001")))
        assert cerca(s.evalua(D(t)), ref), t


def test_rampa_del_pulse_en_rc_es_la_forma_cerrada():
    # subida de 0 a 6 V en tr = 2 ms y luego 6 V: v = k(t − τ + τe^{−t/τ})
    s = T.solve_transitorio(
        [T.Tramo(rc(pulse(0, 6, 0, "0.002", 0, 1, 0)), F(0), F(1, 100))], "C1",
        T.EstadoInicial("valor", F(0)), Traza())
    k, tau, tr = mp.mpf(3000), mp.mpf("0.001"), mp.mpf("0.002")
    vtr = k * (tr - tau + tau * mp.e ** (-tr / tau))
    for t in ("0.0005", "0.0015", "0.002", "0.0031", "0.008"):
        tt = mp.mpf(t)
        ref = (k * (tt - tau + tau * mp.e ** (-tt / tau)) if tt <= tr
               else 6 + (vtr - 6) * mp.e ** (-(tt - tr) / tau))
        assert cerca(s.evalua(D(t)), ref), t


def test_tren_de_pulsos_cuadrados_sigue_la_recurrencia_a_mano():
    # 0/10 V, T = 2 ms, ancho 1 ms, flancos ideales; τ = 0,5 ms; 5 periodos
    s = T.solve_transitorio(
        [T.Tramo(rc(pulse(0, 10, 0, 0, 0, "0.001", "0.002"), r="500 ohm"), F(0), F(1, 100))],
        "C1", T.EstadoInicial("valor", F(0)), Traza())
    # 5 periodos ≥ PERIODOS_MIN: un solo tramo, por el mapa de un periodo
    assert len(s.tramos) == 1 and isinstance(s.tramos[0].terminos[0], P._TerminoPeriodico)
    tau, v, t0 = mp.mpf("0.0005"), mp.mpf(0), mp.mpf(0)
    for n in range(10):
        objetivo = 10 if n % 2 == 0 else 0
        medio = t0 + mp.mpf("0.0004")
        ref = objetivo + (v - objetivo) * mp.e ** (-(medio - t0) / tau)
        assert cerca(s.evalua(D(str(medio))), ref), n
        v = objetivo + (v - objetivo) * mp.e ** (-mp.mpf("0.001") / tau)
        t0 += mp.mpf("0.001")
        assert cerca(s.evalua(D(str(t0))), v), n


def test_pulse_trapezoidal_en_rlc_contra_la_edo():
    # R = 10 Ω, L = 1 mH, C = 10 µF, ic distintas de cero; pulso 0→5 V con flancos
    k = Circuit("rlc")
    k.add(comp("V1", "V", "0 V", {"+": "a", "-": "0"},
               pulse(0, 5, "0.0002", "0.0001", "0.0003", "0.0004", 0)))
    k.add(comp("R1", "R", "10 ohm", {"1": "a", "2": "b"}))
    k.add(comp("L1", "L", "1 mH", {"1": "b", "2": "c"}))
    k.add(comp("C1", "C", "10 uF", {"1": "c", "2": "0"}))
    est = T.EstadoInicial("valores", valores={"C1": F(1), "L1": F(-1, 10)})
    s = T.solve_transitorio([T.Tramo(k, F(0), F(3, 1000))], "C1", est, Traza())
    assert s.almacenadores == 2 and len(s.tramos) == 5
    R, L, C = mp.mpf(10), mp.mpf("0.001"), mp.mpf("0.00001")

    def vs(t):  # la onda a mano
        td, tr, w, tf = (mp.mpf(x) for x in ("0.0002", "0.0001", "0.0004", "0.0003"))
        if t < td:
            return mp.mpf(0)
        if t < td + tr:
            return 5 * (t - td) / tr
        if t < td + tr + w:
            return mp.mpf(5)
        if t < td + tr + w + tf:
            return 5 - 5 * (t - td - tr - w) / tf
        return mp.mpf(0)

    def f(t, y):
        vc, il = y
        return [il / C, (vs(t) - R * il - vc) / L]

    bordes = [mp.mpf(x) for x in ("0", "0.0002", "0.0003", "0.0007", "0.001", "0.003")]
    y = [mp.mpf(1), mp.mpf("-0.1")]
    for a, b in zip(bordes, bordes[1:]):
        pts = [a + (b - a) * x for x in (mp.mpf("0.3"), mp.mpf("0.8"), mp.mpf(1))]
        res = edo(f, a, y, pts)
        for t, r in zip(pts, res):
            assert cerca(s.evalua(D(str(t))), r[0], "1e-15"), float(t)
        y = res[-1]


def test_la_rampa_en_s_es_k_entre_s_cuadrado():
    k = Circuit("r")
    k.add(Component("V1", "V", q("2 V"), {"+": "a", "-": "0"}, {"rampa": (F(3), F(0))}))
    k.add(comp("R1", "R", "1 ohm", {"1": "a", "2": "b"}))
    k.add(comp("C1", "C", "1 F", {"1": "b", "2": "0"}))
    _n, _f, m, z, idx, _r = LC._mna_en_s(k, {}, True)
    vb = LC._resuelve_nudo(m, z, idx["b"])
    for s in (F(2), F(5, 3)):
        assert vb.evalua(s) == (F(2) / s + F(3) / s ** 2) / (1 + s)
    with pytest.raises(EntradaInvalida, match="rampa"):
        LC._mna_en_s(k, {}, False)


def test_quiebres_y_trozos_y_el_contraste_con_el_evaluador_de_ondas(monkeypatch):
    c = comp("V1", "V", "0 V", {"+": "a", "-": "0"}, pulse(1, 3, "0.5", "0.25", "0.25", 1, 3))
    spec = O._spec(c)
    assert O.quiebres(spec, D(0), D(7), "V1") == [
        D("0.5"), D("0.75"), D("1.75"), D("2"), D("3.5"), D("3.75"), D("4.75"), D("5"),
        D("6.5"), D("6.75")]
    assert O._trozo(spec, D("3.5"), D("3.75")) == (D(1), D(8), ())
    assert O._trozo(spec, D("4.75"), D("5")) == (D(3), D(-8), ())
    # la partición se contrasta con `_wave_value`: una pendiente mala no pasa
    monkeypatch.setattr(O, "_trozo", lambda sp, a, b: (D(1), D(7), ()))
    with pytest.raises(InvarianteRota, match="partición"):
        O.trocea(rc(pulse(1, 3, "0.5", "0.25", "0.25", 1, 3)), D("3.5"), D("3.75"))


def test_lo_que_sigue_fuera_se_rechaza():
    # (una exp junto a un pulso periódico sin final se rehusaba aquí hasta el
    # 2026-11-10; ahora va por superposición:
    # `tests/test_circuits_transitorio_superposicion.py`)
    # un tipo que no existe (am ya no es el ejemplo: se admite desde 2026-11-08)
    raro = rc({"wave": {"type": "noise", "va": q("1 V")}})
    with pytest.raises((UnsupportedElementError, EntradaInvalida)):
        T.solve_transitorio([T.Tramo(raro, F(0), F(1))], "C1",
                            T.EstadoInicial("valor", F(0)), Traza())
    malo = rc({"wave": {"type": "pwl", "points": ((D(1), q("0 V")), (D(1), q("1 V")))}})
    with pytest.raises(EntradaInvalida, match="increase"):
        T.solve_transitorio([T.Tramo(malo, F(0), F(2))], "C1",
                            T.EstadoInicial("valor", F(0)), Traza())


# --------------------------------------------------------------------------- #
# Conmutar con fuente alterna
# --------------------------------------------------------------------------- #

def test_senoide_con_dos_tramos_contra_la_edo():
    # 10 sin(2π·200 t); R pasa de 1 kΩ a 250 Ω en t = 3 ms
    a, b = rc(seno(10, 200)), rc(seno(10, 200), r="250 ohm")
    s = T.solve_transitorio([T.Tramo(a, F(0), F(3, 1000)), T.Tramo(b, F(3, 1000), None)],
                            "C1", T.EstadoInicial("valor", F(1)), Traza())
    assert len(s.tramos) == 2
    w, C = 2 * mp.pi * 200, mp.mpf("1e-6")

    def f(R):
        return lambda t, y: [(10 * mp.sin(w * t) - y[0]) / (R * C)]

    pts1 = [mp.mpf(x) for x in ("0.0007", "0.002", "0.003")]
    r1 = edo(f(1000), 0, [1], pts1)
    for t, r in zip(pts1, r1):
        assert cerca(s.evalua(D(str(t))), r[0], "1e-15"), float(t)
    pts2 = [mp.mpf(x) for x in ("0.0031", "0.0045", "0.009")]
    for t, r in zip(pts2, edo(f(250), "0.003", r1[-1], pts2)):
        assert cerca(s.evalua(D(str(t))), r[0], "1e-15"), float(t)


def test_senoide_mas_escalon_de_corriente_por_el_senoidal():
    k = rc(seno(5, 500))
    # el motor inyecta la corriente de una I en su pin «+»
    k.add(Component("I1", "I", q("0 A"), {"+": "b", "-": "0"},
                    {"wave": {"type": "step", "v1": q("0 A"), "v2": q("2 mA"),
                              "t0": D("0.001")}}))
    s = solve_transitorio_senoidal(k, "C1", T.EstadoInicial("valor", F(0)))
    w, R, C = 2 * mp.pi * 500, mp.mpf(1000), mp.mpf("1e-6")

    def f(i):
        return lambda t, y: [((5 * mp.sin(w * t) - y[0]) / R + i) / C]

    pts1 = [mp.mpf("0.0004"), mp.mpf("0.001")]
    r1 = edo(f(0), 0, [0], pts1)
    pts2 = [mp.mpf("0.0016"), mp.mpf("0.005")]
    r2 = edo(f(mp.mpf("0.002")), "0.001", r1[-1], pts2)
    for t, r in zip(pts1 + pts2, r1 + r2):
        assert cerca(s.evalua(D(str(t))), r[0], "1e-15"), float(t)


def test_senoide_por_solve_transitorio_igual_que_las_tres_constantes():
    # antes la onda se tomaba como su valor DC y el contraste la rechazaba
    k = rc(seno(3, 1000, vo=1))
    a = T.solve_transitorio([T.Tramo(k, F(0), None)], "C1", T.EstadoInicial("valor", F(0)),
                            Traza())
    b = solve_transitorio_senoidal(k, "C1", T.EstadoInicial("valor", F(0)))
    for t in ("0.0001", "0.0013", "0.004"):
        assert abs(a.evalua(D(t)) - b.evalua(D(t))) < D("1e-25")


def test_un_c_desconectado_conserva_su_tension():
    def red(con_c2):
        k = rc(seno(10, 100))
        if con_c2:
            k.add(comp("R2", "R", "1 kohm", {"1": "b", "2": "m"}))
            k.add(comp("C2", "C", "1 uF", {"1": "m", "2": "0"}))
        return k
    s = T.solve_transitorio(
        [T.Tramo(red(True), F(0), F(2, 1000)), T.Tramo(red(False), F(2, 1000), F(4, 1000)),
         T.Tramo(red(True), F(4, 1000), F(6, 1000))],
        "C1", T.EstadoInicial("valores", valores={"C1": F(0), "C2": F(3)}), Traza())
    assert "C2" not in s.tramos[1].iniciales
    # al reconectar, C2 tiene la tensión que tenía al soltarse (2 ms), calculada aparte
    sola = T.solve_transitorio([T.Tramo(red(True), F(0), F(2, 1000))], "C2",
                               T.EstadoInicial("valores", valores={"C1": F(0), "C2": F(3)}),
                               Traza())
    vuelta = s.tramos[2].iniciales["C2"]
    assert abs(vuelta - F(sola.evalua(D("0.002")))) < F(1, 10 ** 40)
    assert vuelta != F(3)


# --------------------------------------------------------------------------- #
# Zener
# --------------------------------------------------------------------------- #

R1, R2, CZ, VZ, VG = 100.0, 50.0, 1e-4, 5.0, 0.7


def regulador(onda):
    c = Circuit("zr")
    c.add(comp("V1", "V", "0 V", {"+": "s", "-": "0"}, onda))
    c.add(comp("R1", "R", "100 ohm", {"1": "s", "2": "a"}))
    c.add(comp("C1", "C", "100 uF", {"1": "a", "2": "0"}))
    c.add(comp("R2", "R", "50 ohm", {"1": "a", "2": "b"}))
    c.add(Component("D1", "D", None, {"A": "0", "K": "b"}))
    return c


ZENER = {"D1": ModeloDiodo("D1", "ZENER", F(7, 10), vz=F(5))}


def _iz(va):
    """Corriente por R2 con el Zener a mano: clava v_b en Vz o en −Vγ."""
    if va > VZ:
        return (va - VZ) / R2
    if va < -VG:
        return (va + VG) / R2
    return 0.0


def _rk4(vs, t0, t1, v, h=1e-7):
    f = lambda t, x: ((vs(t) - x) / R1 - _iz(x)) / CZ  # noqa: E731
    n = int(round((t1 - t0) / h))
    h = (t1 - t0) / n
    out, t = [], t0
    for j in range(n):
        k1 = f(t, v)
        k2 = f(t + h / 2, v + h / 2 * k1)
        k3 = f(t + h / 2, v + h / 2 * k2)
        k4 = f(t + h, v + h * k3)
        v += h / 6 * (k1 + 2 * k2 + 2 * k3 + k4)
        t = t0 + (j + 1) * h
        out.append((min(t, t1), v))
    return out


def test_zener_con_senoide_pasa_por_ruptura_y_conduccion_como_el_rk4():
    s = T.solve_con_diodos([T.Tramo(regulador(seno(12, 50)), F(0), F(1, 25))], "C1", ZENER,
                           T.EstadoInicial("valor", F(0)), Traza())
    estados = [tr.estados["D1"] for tr in s.tramos]
    assert {"OFF", "ON", "BRK"} <= set(estados)
    ref = _rk4(lambda t: 12 * math.sin(2 * math.pi * 50 * t), 0.0, 0.04, 0.0)
    peor = max(abs(float(s.evalua(D(repr(t)))) - v) for t, v in ref[999::1000])
    assert peor < 1e-7


def test_zener_con_escalon_como_el_rk4():
    s = T.solve_con_diodos([T.Tramo(regulador(step(0, 12, "0.001")), F(0), F(1, 25))], "C1",
                           ZENER, T.EstadoInicial("valor", F(0)), Traza())
    assert [tr.estados["D1"] for tr in s.tramos] == ["OFF", "OFF", "BRK"]
    ref = _rk4(lambda t: 12.0, 0.001, 0.04, 0.0)
    peor = max(abs(float(s.evalua(D(repr(t)))) - v) for t, v in ref[999::1000])
    assert peor < 1e-7


def test_zener_en_paralelo_con_c_se_clava_en_vz():
    # V = 15 V, R = 100 Ω, C = 1 µF ∥ Zener (Vz = 5): t* = τ·ln(15/10), luego 5 V
    c = Circuit("zc")
    c.add(comp("V2", "V", "15 V", {"+": "a", "-": "0"}))
    c.add(comp("R1", "R", "100 ohm", {"1": "a", "2": "o"}))
    c.add(Component("D1", "D", None, {"A": "0", "K": "o"}))
    c.add(comp("C1", "C", "1 uF", {"1": "o", "2": "0"}))
    s = T.solve_con_diodos([T.Tramo(c, F(0), None)], "C1",
                           {"D1": ModeloDiodo("D1", "ZENER", F(7, 10), vz=F(5))},
                           T.EstadoInicial("valor", F(0)), Traza())
    tau = mp.mpf("1e-4")
    assert [tr.estados["D1"] for tr in s.tramos] == ["OFF", "BRK"]
    assert cerca(s.tramos[0].t_fin, tau * mp.log(mp.mpf("1.5")), "1e-30")
    assert cerca(s.evalua(D("0.00003")), 15 * (1 - mp.e ** mp.mpf("-0.3")))
    for t in ("0.0001", "0.01", "1"):
        assert cerca(s.evalua(D(t)), 5, "1e-30")


# --------------------------------------------------------------------------- #
# pwl, exp y sffm (2026-11-07, segunda ronda)
# --------------------------------------------------------------------------- #

def _rc_edo(vs, puntos, tau="0.001"):
    """RC con la fuente `vs(t)` a mano, por `odefun` desde 0 en cada trozo de la prueba."""
    tau = mp.mpf(tau)
    return lambda t, y: [(vs(t) - y[0]) / tau]


def test_pwl_en_rc_contra_la_edo():
    w = {"wave": {"type": "pwl", "points": ((D(0), q("0 V")), (D("0.001"), q("5 V")),
                                             (D("0.003"), q("5 V")), (D("0.004"), q("-2 V")))}}
    s = T.solve_transitorio([T.Tramo(rc(w), F(0), None)], "C1", T.EstadoInicial("valor", F(0)),
                            Traza())
    assert len(s.tramos) == 4

    def vs(t):
        if t < mp.mpf("0.001"):
            return 5000 * t
        if t < mp.mpf("0.003"):
            return mp.mpf(5)
        if t < mp.mpf("0.004"):
            return 5 - 7000 * (t - mp.mpf("0.003"))
        return mp.mpf(-2)

    f = _rc_edo(vs, None)
    bordes = [mp.mpf(x) for x in ("0", "0.001", "0.003", "0.004", "0.009")]
    y = [mp.mpf(0)]
    for a, b in zip(bordes, bordes[1:]):
        pts = [a + (b - a) * x for x in (mp.mpf("0.4"), mp.mpf(1))]
        res = edo(f, a, y, pts)
        for t, r in zip(pts, res):
            assert cerca(s.evalua(D(str(t))), r[0], "1e-15"), float(t)
        y = res[-1]


def test_exp_en_rlc_contra_la_edo():
    k = Circuit("rlc")
    k.add(comp("V1", "V", "0 V", {"+": "a", "-": "0"},
               {"wave": {"type": "exp", "v1": q("1 V"), "v2": q("6 V"), "td1": D("0.0002"),
                         "tau1": D("0.0001"), "td2": D("0.0008"), "tau2": D("0.0003")}}))
    k.add(comp("R1", "R", "10 ohm", {"1": "a", "2": "b"}))
    k.add(comp("L1", "L", "1 mH", {"1": "b", "2": "c"}))
    k.add(comp("C1", "C", "10 uF", {"1": "c", "2": "0"}))
    est = T.EstadoInicial("valores", valores={"C1": F(1), "L1": F(0)})
    s = T.solve_transitorio([T.Tramo(k, F(0), F(3, 1000))], "C1", est, Traza())
    assert len(s.tramos) == 3
    R, L, C = mp.mpf(10), mp.mpf("0.001"), mp.mpf("0.00001")
    td1, t1, td2, t2 = (mp.mpf(x) for x in ("0.0002", "0.0001", "0.0008", "0.0003"))

    def vs(t):  # SPICE EXP escrita a mano
        if t < td1:
            return mp.mpf(1)
        v = 1 + 5 * (1 - mp.e ** (-(t - td1) / t1))
        if t >= td2:
            v += -5 * (1 - mp.e ** (-(t - td2) / t2))
        return v

    def f(t, y):
        return [y[1] / C, (vs(t) - R * y[1] - y[0]) / L]

    bordes = [mp.mpf(0), td1, td2, mp.mpf("0.003")]
    y = [mp.mpf(1), mp.mpf(0)]
    for a, b in zip(bordes, bordes[1:]):
        pts = [a + (b - a) * x for x in (mp.mpf("0.5"), mp.mpf(1))]
        res = edo(f, a, y, pts)
        for t, r in zip(pts, res):
            assert cerca(s.evalua(D(str(t))), r[0], "1e-15"), float(t)
        y = res[-1]


def test_la_exponencial_en_s_es_a_entre_s_mas_alfa():
    k = Circuit("e")
    k.add(Component("V1", "V", q("0 V"), {"+": "a", "-": "0"},
                    {"exps": (((F(3), F(2)),), F(0))}))
    k.add(comp("R1", "R", "1 ohm", {"1": "a", "2": "b"}))
    k.add(comp("C1", "C", "1 F", {"1": "b", "2": "0"}))
    _n, _f, m, z, idx, _r = LC._mna_en_s(k, {}, True)
    vb = LC._resuelve_nudo(m, z, idx["b"])
    for s in (F(1), F(7, 2)):
        assert vb.evalua(s) == F(3) / (s + 2) / (1 + s)


def test_bessel_y_la_serie_del_sffm():
    from academic_core.domain.circuits.circuits import transitorio_general as G
    mp.mp.dps = 40
    for n, m in ((0, "3"), (7, "3"), (-5, "2.5"), (-4, "2.5"), (15, "20"), (45, "20")):
        assert abs(mp.mpf(str(G.bessel_j(n, D(m)))) - mp.besselj(n, mp.mpf(m))) < mp.mpf("1e-38")
    spec = {"type": "sffm", "vo": D(0), "va": D(2), "fc": D(1000), "mdi": D(3), "fs": D(250),
            "phc": D("0.3"), "phs": D("-1.1")}
    dc, comps, N, cota = G.componentes_sffm(spec)
    assert cota <= G.COLA_SFFM and all(f > 0 for _a, f, _p in comps)
    assert dc != 0   # fc/fs = 4: la componente n = −4 tiene frecuencia 0
    w = 2 * mp.pi
    for t in (mp.mpf("0.00013"), mp.mpf("0.0021"), mp.mpf("0.0137")):
        directo = 2 * mp.sin(w * 1000 * t + mp.mpf("0.3") + 3 * mp.sin(w * 250 * t - mp.mpf("1.1")))
        serie = mp.mpf(str(dc)) + sum(mp.mpf(str(a)) * mp.sin(w * mp.mpf(str(f)) * t + mp.mpf(str(p)))
                                      for a, f, p in comps)
        assert abs(directo - serie) < mp.mpf("1e-29")


def test_sffm_en_rc_contra_la_edo():
    w = {"wave": {"type": "sffm", "vo": q("1 V"), "va": q("2 V"), "fc": D(1000), "mdi": D(3),
                  "fs": D(100), "phc": D("0.2")}}
    s = solve_transitorio_senoidal(rc(w), "C1", T.EstadoInicial("valor", F(1, 2)))
    tw = 2 * mp.pi

    def vs(t):
        return 1 + 2 * mp.sin(tw * 1000 * t + mp.mpf("0.2") + 3 * mp.sin(tw * 100 * t))

    pts = [mp.mpf(x) for x in ("0.0003", "0.0017", "0.004", "0.0091")]
    for t, r in zip(pts, edo(_rc_edo(vs, None), 0, [mp.mpf("0.5")], pts)):
        assert cerca(s.evalua(D(str(t))), r[0], "1e-14"), float(t)


def test_el_evaluador_de_solve_transient_y_su_validacion():
    mp.mp.dps = 60   # t grande: la reducción de fase se come cifras
    from academic_core.domain.circuits.math.trig import make_context
    from academic_core.domain.circuits.mna.errors import InvalidCircuitError
    from academic_core.domain.circuits.mna.transient import _validate_wave, _wave_value

    def spec(w):
        return _validate_wave(comp("V1", "V", "0 V", {"+": "a", "-": "0"}, {"wave": w}))

    ctx = make_context()
    p = spec({"type": "pwl", "points": ((D(1), q("2 V")), (D(3), q("-2 V")))})
    assert [_wave_value(p, D(0), D(t), ctx) for t in ("0", "1", "2", "3", "9")] == [
        D(2), D(2), D(0), D(-2), D(-2)]
    e = spec({"type": "exp", "v1": q("1 V"), "v2": q("3 V"), "td1": D(1), "tau1": D(2),
              "td2": D(4), "tau2": D(1)})
    for t in ("0.5", "2", "6"):
        tt = mp.mpf(t)
        ref = (1 if tt < 1 else 1 + 2 * (1 - mp.e ** (-(tt - 1) / 2))
               - (2 * (1 - mp.e ** (-(tt - 4))) if tt >= 4 else 0))
        assert cerca(_wave_value(e, D(0), D(t), ctx), ref, "1e-40")
    malos = [
        {"type": "pwl", "points": ()},
        {"type": "pwl", "points": ((D(2), q("1 V")), (D(1), q("0 V")))},
        {"type": "pwl", "points": ((D(0), q("1 A")),)},
        {"type": "exp", "v1": q("1 V"), "v2": q("3 V"), "td1": D(1), "tau1": D(0),
         "td2": D(4), "tau2": D(1)},
        {"type": "exp", "v1": q("1 V"), "v2": q("3 V"), "td1": D(5), "tau1": D(1),
         "td2": D(4), "tau2": D(1)},
        {"type": "sffm", "vo": q("0 V"), "va": q("1 V"), "fc": D(0), "mdi": D(1), "fs": D(1)},
        {"type": "sffm", "vo": q("0 V"), "va": q("1 V"), "fc": D(1), "mdi": D(-1), "fs": D(1)},
        {"type": "sffm", "vo": q("0 V"), "va": q("1 V"), "fc": D(1), "mdi": D(1), "fs": D(1),
         "otra": D(0)},
    ]
    for w in malos:
        with pytest.raises(InvalidCircuitError):
            spec(w)


# --------------------------------------------------------------------------- #
# Fuentes periódicas en un tramo sin final, sin tope de trozos
# --------------------------------------------------------------------------- #

def _cuadrada(td="0"):
    return pulse(0, 10, td, 0, 0, "0.001", "0.002")


def _permanente_cuadrada(t):
    """RC con 0/10 V al 50 %, T = 2 ms: el permanente periódico a mano."""
    tau = mp.mpf("0.0005")   # aquí, no como valor por defecto: con la precisión vigente
    r = mp.e ** (-mp.mpf("0.001") / tau)
    v_bajo = 10 * (1 - r) * r / (1 - r * r)          # al empezar la parte alta
    fase = t - mp.floor(t / mp.mpf("0.002")) * mp.mpf("0.002")
    if fase < mp.mpf("0.001"):
        return 10 + (v_bajo - 10) * mp.e ** (-fase / tau)
    v_alto = 10 + (v_bajo - 10) * r
    return v_alto * mp.e ** (-(fase - mp.mpf("0.001")) / tau)


def test_tren_de_pulsos_sin_final_da_el_permanente_periodico():
    mp.mp.dps = 60   # t grande: la reducción de fase se come cifras
    s = T.solve_transitorio([T.Tramo(rc(_cuadrada(), r="500 ohm"), F(0), None)], "C1",
                            T.EstadoInicial("valor", F(0)), Traza())
    assert len(s.tramos) == 1 and s.tramos[0].t_fin is None
    for t in ("123456.0004", "123456.0013", "99999999.0019"):
        assert cerca(s.evalua(D(t)), _permanente_cuadrada(mp.mpf(t)), "1e-20"), t


def test_pulsos_con_senoide_superpuesta_sin_final():
    mp.mp.dps = 60   # t grande: la reducción de fase se come cifras
    k = rc(_cuadrada(), r="500 ohm")
    k.add(Component("I1", "I", q("0 A"), {"+": "b", "-": "0"}, seno(2, 1000, unidad="mA")))
    s = T.solve_transitorio([T.Tramo(k, F(0), None)], "C1", T.EstadoInicial("valor", F(0)),
                            Traza())
    tau, w = mp.mpf("0.0005"), 2 * mp.pi * 1000
    # la senoide de 2 mA en R ∥ C: R·I/(1 + jωτ), en permanente
    z = mp.mpf(500) / (1 + 1j * w * tau)
    for t in ("5000.00031", "5000.00177"):
        tt = mp.mpf(t)
        seno_p = mp.im(z * mp.mpf("0.002") * mp.e ** (1j * w * tt))
        assert cerca(s.evalua(D(t)), _permanente_cuadrada(tt) + seno_p, "1e-20"), t

    def vs(t):
        fase = t - mp.floor(t / mp.mpf("0.002")) * mp.mpf("0.002")
        return mp.mpf(10) if fase < mp.mpf("0.001") else mp.mpf(0)

    def f(t, y):
        return [(vs(t) - y[0]) / tau + mp.mpf(500) * mp.mpf("0.002") * mp.sin(w * t) / tau]

    y = [mp.mpf(0)]
    for n in range(4):
        a, b = mp.mpf(n) * mp.mpf("0.001"), mp.mpf(n + 1) * mp.mpf("0.001")
        pts = [a + mp.mpf("0.0004"), b]
        res = edo(f, a, y, pts)
        for t, r in zip(pts, res):
            assert cerca(s.evalua(D(str(t))), r[0], "1e-15"), float(t)
        y = res[-1]


def test_un_millon_de_periodos_en_un_tramo_finito_y_continuidad_despues():
    mp.mp.dps = 60   # t grande: la reducción de fase se come cifras
    w = pulse(0, 10, 0, 0, 0, "0.0000005", "0.000001")
    k = rc(w, r="1 ohm")   # τ = 1 µs
    s = T.solve_transitorio([T.Tramo(k, F(0), F(1)), T.Tramo(rc({}, r="1 ohm"), F(1), None)],
                            "C1", T.EstadoInicial("valor", F(0)), Traza())
    tau = mp.mpf("0.000001")
    r = mp.e ** (-mp.mpf("0.0000005") / tau)
    v_bajo = 10 * (1 - r) * r / (1 - r * r)
    # t = 1 s es un final de periodo: el valor es el de empezar la parte alta
    assert cerca(s.evalua(D(1)), v_bajo, "1e-20")
    # después, sin fuente (V1 = 0): descarga desde v_bajo
    assert cerca(s.evalua(D("1.000002")), v_bajo * mp.e ** -2, "1e-20")


def test_el_periodo_empieza_cuando_acaba_el_escalon():
    k = rc(_cuadrada(td="0.0005"), r="500 ohm")
    k.add(Component("I1", "I", q("0 A"), {"+": "b", "-": "0"},
                    {"wave": {"type": "step", "v1": q("0 A"), "v2": q("4 mA"),
                              "t0": D("0.0031")}}))
    tz = Traza()
    s = T.solve_transitorio([T.Tramo(k, F(0), None)], "C1", T.EstadoInicial("valor", F(1)), tz)
    assert any("periódico desde t = 0.0031" in p.regla for p in tz.pasos)
    tau = mp.mpf("0.0005")

    def vs(t):
        if t < mp.mpf("0.0005"):
            return mp.mpf(0)
        fase = t - mp.mpf("0.0005") - mp.floor((t - mp.mpf("0.0005")) / mp.mpf("0.002")) * mp.mpf("0.002")
        return mp.mpf(10) if fase < mp.mpf("0.001") else mp.mpf(0)

    def f(t, y):
        i = mp.mpf("0.004") if t >= mp.mpf("0.0031") else 0
        return [(vs(t) - y[0]) / tau + 500 * i / tau]

    bordes = [mp.mpf(x) for x in ("0", "0.0005", "0.0015", "0.0025", "0.0031", "0.0035",
                                   "0.0045", "0.0055", "0.0065")]
    y = [mp.mpf(1)]
    for a, b in zip(bordes, bordes[1:]):
        pts = [a + (b - a) / 2, b]
        res = edo(f, a, y, pts)
        for t, r in zip(pts, res):
            assert cerca(s.evalua(D(str(t))), r[0], "1e-15"), float(t)
        y = res[-1]


def test_rectificador_con_senoide_sin_final_se_repite_como_el_rk4():
    c = Circuit("rect")
    c.add(comp("V1", "V", "0 V", {"+": "s", "-": "0"}, seno(10, 50)))
    c.add(Component("D1", "D", None, {"A": "s", "K": "a"}))
    c.add(comp("R1", "R", "100 ohm", {"1": "a", "2": "o"}))
    c.add(comp("C1", "C", "10 uF", {"1": "o", "2": "0"}))
    c.add(comp("R2", "R", "1 kohm", {"1": "o", "2": "0"}))
    tz = Traza()
    s = T.solve_con_diodos([T.Tramo(c, F(0), None)], "C1",
                           {"D1": ModeloDiodo("D1", "VGAMMA", F(7, 10))},
                           T.EstadoInicial("valor", F(0)), tz)
    assert s.tramos[-1].t_fin is None and any("se repite" in p.regla for p in tz.pasos)

    def deriv(t, v):
        vs = 10 * math.sin(2 * math.pi * 50 * t)
        i = max(0.0, (vs - 0.7 - v) / 100)
        return (i - v / 1000) / 1e-5

    v, h, t = 0.0, 2e-7, 0.0
    ref = {}
    for j in range(1, 1_500_001):     # 0,3 s
        k1 = deriv(t, v)
        k2 = deriv(t + h / 2, v + h / 2 * k1)
        k3 = deriv(t + h / 2, v + h / 2 * k2)
        k4 = deriv(t + h, v + h * k3)
        v += h / 6 * (k1 + 2 * k2 + 2 * k3 + k4)
        t = j * h
        if j % 25000 == 0 and t > 0.2:
            ref[round(t - 0.28, 7)] = v
    for dt, vr in ref.items():
        # la misma fase en un periodo lejano (100 s es múltiplo de 20 ms)
        assert abs(float(s.evalua(D(repr(round(100.28 + dt, 7))))) - vr) < 1e-6, dt


# --------------------------------------------------------------------------- #
# Cierre periódico con diodos y pulsos; guarda de Zeno
# --------------------------------------------------------------------------- #

def _rect_pulsos(tr="0", tf="0"):
    """Tren 0/10 V (T = 2 ms, ancho 1 ms) → D1 → R1 = 100 Ω → C1 = 10 µF ∥ R2 = 100 Ω."""
    c = Circuit("rp")
    c.add(comp("V1", "V", "0 V", {"+": "s", "-": "0"},
               pulse(0, 10, 0, tr, tf, "0.001", "0.002")))
    c.add(Component("D1", "D", None, {"A": "s", "K": "a"}))
    c.add(comp("R1", "R", "100 ohm", {"1": "a", "2": "o"}))
    c.add(comp("C1", "C", "10 uF", {"1": "o", "2": "0"}))
    c.add(comp("R2", "R", "100 ohm", {"1": "o", "2": "0"}))
    return c


def _resuelve_rect(c, tz):
    return T.solve_con_diodos([T.Tramo(c, F(0), None)], "C1",
                              {"D1": ModeloDiodo("D1", "VGAMMA", F(7, 10))},
                              T.EstadoInicial("valor", F(0)), tz)


def test_diodo_con_tren_de_pulsos_sin_final_contra_el_permanente_a_mano():
    """Flancos rectos: ON en el pulso (τ₁ = (R1∥R2)·C, hacia 9,3/2), OFF fuera
    (τ₂ = R2·C). El permanente periódico se despeja a mano:
    a = V∞(1 − e₁)/(1 − e₁e₂) al acabar el pulso y b = a·e₂ al acabar el periodo."""
    tz = Traza()
    s = _resuelve_rect(_rect_pulsos(), tz)
    assert s.tramos[-1].t_fin is None
    assert any("se repite" in p.regla for p in tz.pasos)
    mp.mp.dps = 40
    vi = mp.mpf("9.3") / 2
    t1, t2, w, per = mp.mpf("0.0005"), mp.mpf("0.001"), mp.mpf("0.001"), mp.mpf("0.002")
    e1, e2 = mp.exp(-w / t1), mp.exp(-(per - w) / t2)
    a = vi * (1 - e1) / (1 - e1 * e2)
    b = a * e2
    for t in ("1000.0005", "1000.001", "1000.0015", "1000.002", "98765.0013"):
        tt = mp.fmod(mp.mpf(t), per)
        ref = (vi + (b - vi) * mp.exp(-tt / t1) if tt <= w
               else a * mp.exp(-(tt - w) / t2))
        assert abs(mp.mpf(str(s.evalua(D(t)))) - ref) < mp.mpf("1e-20"), t


def test_diodo_con_pulsos_con_flancos_cierra_y_coincide_con_rk4():
    """tr = tf = 0,2 ms: el diodo entra a mitad de la subida (cambio localizado
    por bisección dentro de un trozo); contra un RK4 con i_D = max(0, ·)."""
    tz = Traza()
    s = _resuelve_rect(_rect_pulsos("0.0002", "0.0002"), tz)
    assert any("se repite" in p.regla for p in tz.pasos)

    def vs(t):
        u = t % 0.002
        if u < 0.0002:
            return 10 * u / 0.0002
        if u < 0.0012:
            return 10.0
        if u < 0.0014:
            return 10 * (0.0014 - u) / 0.0002
        return 0.0

    def deriv(t, v):
        i = max(0.0, (vs(t) - 0.7 - v) / 100)
        return (i - v / 100) / 1e-5

    v, h, t = 0.0, 1e-7, 0.0
    ref = {}
    for j in range(1, 600_001):           # 0,06 s = 30 periodos
        k1 = deriv(t, v)
        k2 = deriv(t + h / 2, v + h / 2 * k1)
        k3 = deriv(t + h / 2, v + h / 2 * k2)
        k4 = deriv(t + h, v + h * k3)
        v += h / 6 * (k1 + 2 * k2 + 2 * k3 + k4)
        t = j * h
        if j % 1000 == 0 and j > 580_000:
            ref[round(t - 0.058, 7)] = v
    for dt, vr in ref.items():
        # la misma fase lejos (1000 s es múltiplo de 2 ms)
        assert abs(float(s.evalua(D(repr(round(1000 + dt, 7))))) - vr) < 1e-6, dt


def _periodos_falsos(monkeypatch, siguiente):
    """`con_diodos_orden_n` falso para el cierre periódico: el estado de C1 al
    acabar cada periodo es `siguiente(x)`, con la misma secuencia de estados."""
    from academic_core.domain.circuits.circuits import transitorio_general as G
    llamadas = {"n": 0}

    class _Sol:
        def __init__(self, x):
            self.tramos = [T.TramoResuelto(D(0), D(1), None, None, D(float(x)), None, "falso",
                                           {"D1": "ON"})]
            self.estado_final = {"C1": x}
            self.almacenadores, self.tipo, self.unidad_x = 1, "C", "V"

        def evalua(self, t):
            return D(float(self.estado_final["C1"]))

    def falso(trozos, ref, modelos, estado, traza):
        llamadas["n"] += 1
        from decimal import localcontext
        x0 = estado.valor if estado.kind == "valor" else estado.valores["C1"]
        with localcontext() as ctx:      # a 60 cifras: en Fraction los denominadores crecen
            ctx.prec = 60
            x1 = siguiente(D(F(x0).numerator) / D(F(x0).denominator))
        return _Sol(F(x1))

    monkeypatch.setattr(G, "con_diodos_orden_n", falso)
    return llamadas


def test_cierre_periodico_lento_pasa_de_los_5000_periodos_de_antes(monkeypatch):
    """x ← 1 + 0,99·(x − 1): el cambio baja un 1 % por periodo y llega a 10⁻²⁵ tras
    ~5700 periodos. Antes (tope 5000) se rehusaba; ahora se cierra."""
    llamadas = _periodos_falsos(monkeypatch, lambda x: 1 + D("0.99") * (x - 1))
    tz = Traza()
    s = _resuelve_rect(_rect_pulsos(), tz)
    assert llamadas["n"] > 5000
    assert any("se repite" in p.regla for p in tz.pasos)
    assert abs(float(s.tramos[-1].iniciales["C1"]) - 1) < 1e-20


def test_subarmonico_de_orden_2_se_cierra_cada_dos_periodos(monkeypatch):
    """x ← 1 − x: alterna entre x₀ y 1 − x₀ (subarmónico de orden 2). Antes se
    rehusaba («no converge»); desde el 2026-11-08 se cierra con un bloque de 2 periodos
    y la solución alterna después (forma cerrada: x₀ = 0, luego 1, 0, 1, …)."""
    llamadas = _periodos_falsos(monkeypatch, lambda x: 1 - x)
    tz = Traza()
    s = _resuelve_rect(_rect_pulsos(), tz)
    assert any("subarmónico" in p.regla for p in tz.pasos)
    assert llamadas["n"] <= 2 * P.VENTANA + 2
    fin = s.tramos[-1]
    assert fin.t_fin is None
    T_ = D("0.002")
    # los trozos falsos dicen [0, 1] s: se evalúa el bloque que se repite directamente
    vals = [float(fin.terminos[0].evalua(T_ * j + D("0.0005"))) for j in range(6)]
    assert vals[0::2] == [vals[0]] * 3 and vals[1::2] == [vals[1]] * 3
    assert {vals[0], vals[1]} == {0.0, 1.0}


def _frac(x):
    return x - math.floor(x)


def _bajo(s, t):
    """El tramo bajo demanda directamente (los trozos falsos dicen [0, 1] s)."""
    fin = s.tramos[-1]
    return float(fin.terminos[0].evalua(t - fin.t_ini))


def test_cierre_periodico_que_no_se_repite_de_ningun_orden_sigue_bajo_demanda(monkeypatch):
    """x ← (x + √2 − 1) mod 1: una rotación irracional no se repite nunca, de ningún
    orden q (el cambio en q periodos es la distancia de q·α al entero, constante).
    Antes se rehusaba tras 100 periodos; desde la séptima ronda el resto se calcula
    bajo demanda: x al acabar el periodo k es frac((k + 1)·α) (forma cerrada)."""
    alfa = D(2).sqrt() - 1
    llamadas = _periodos_falsos(monkeypatch, lambda x: (x + alfa) % 1)
    tz = Traza()
    s = _resuelve_rect(_rect_pulsos(), tz)
    assert llamadas["n"] == 2 * P.VENTANA
    assert any("bajo demanda" in p.regla for p in tz.pasos)
    assert s.tramos[-1].t_fin is None
    for k in (100, 150, 237):
        v = _bajo(s, D("0.002") * k + D("0.0005"))
        assert abs(v - _frac((k + 1) * (math.sqrt(2) - 1))) < 1e-12, k
    assert llamadas["n"] == 238          # solo los periodos pedidos


def test_cierre_periodico_demasiado_lento_sigue_bajo_demanda(monkeypatch):
    """x ← 1 + 0,9999·(x − 1): converge, pero el cambio baja solo 0,995 cada 50
    periodos (> `CONTRAE` = 0,9). En la sexta ronda se rehusaba; desde la séptima
    el resto va bajo demanda: x_k = 1 − 0,9999^(k+1) (forma cerrada)."""
    llamadas = _periodos_falsos(monkeypatch, lambda x: 1 + D("0.9999") * (x - 1))
    tz = Traza()
    s = _resuelve_rect(_rect_pulsos(), tz)
    assert llamadas["n"] <= 3 * P.VENTANA + 2
    assert any("bajo demanda" in p.regla for p in tz.pasos)
    v = _bajo(s, D("0.002") * 400 + D("0.001"))
    assert abs(v - (1 - 0.9999 ** 401)) < 1e-12


def test_los_ordenes_q_se_buscan_una_sola_vez_y_bajo_demanda_se_cierra(monkeypatch):
    """x ← (x + 1/30) mod 1 se repite cada 30 periodos, pero 30 > n/4 = 25 cuando se
    buscan los órdenes (n = 100): la búsqueda de una vez no lo ve y pasa a bajo
    demanda (sexta ronda: se rehusaba). Bajo demanda se sigue buscando todo q ≤ n/4:
    con n = 120 se cierra con q = 30 y ya no se resuelven más periodos."""
    llamadas = _periodos_falsos(monkeypatch, lambda x: (x + D(1) / 30) % 1)
    tz = Traza()
    s = _resuelve_rect(_rect_pulsos(), tz)
    assert llamadas["n"] == 2 * P.VENTANA
    v = _bajo(s, D("0.002") * 1000 + D("0.0005"))
    assert any("cada 30 periodos" in p.regla for p in tz.pasos)
    assert llamadas["n"] == 120
    assert abs(v - _frac(1001 / 30)) < 1e-12


def test_subarmonico_ya_repetido_con_ruido_de_redondeo_se_cierra(monkeypatch):
    """x ← (x + 1/3 + 10⁻⁴⁰) mod 1: cada 3 periodos vuelve con una deriva constante
    de 3·10⁻⁴⁰ (como un redondeo), que no baja de una ventana a otra.
    Antes `_converge` lo descartaba (no baja) y se rehusaba; desde la sexta ronda un
    cambio ≤ 10⁻²⁵ cuenta como convergido y se cierra con q = 3."""
    _periodos_falsos(monkeypatch, lambda x: (x + D(1) / 3 + D('1e-40')) % 1)
    tz = Traza()
    _resuelve_rect(_rect_pulsos(), tz)
    assert any("cada 3 periodos" in p.regla for p in tz.pasos)


def _castaneteo(monkeypatch, cortos):
    """`_segmento` que, `cortos` veces, cambia D1 tras 10⁻⁴⁰ s (no avanza)."""
    from academic_core.domain.circuits.circuits import transitorio_general as G
    real = G._segmento
    llamadas = {"n": 0}

    def falso(circ, modelos, estados, t, fin, x, ref, traza, tag, eq):
        seg = dict(real(circ, modelos, estados, t, fin, x, ref, traza, tag, eq))
        if llamadas["n"] < cortos:
            llamadas["n"] += 1
            seg["t_fin"] = t + D("1e-40")
            seg["flip"] = [("D1", "OFF" if estados["D1"] in ("ON", "BRK") else "ON")]
        return seg

    monkeypatch.setattr(G, "_segmento", falso)
    monkeypatch.setattr(G, "contrasta_numerico", lambda *a, **k: True)
    c = Circuit("clamp")
    c.add(comp("V1", "V", "5 V", {"+": "a", "-": "0"}))
    c.add(comp("R1", "R", "1 kohm", {"1": "a", "2": "b"}))
    c.add(comp("C1", "C", "1 uF", {"1": "b", "2": "0"}))
    c.add(Component("D1", "D", None, {"A": "b", "K": "0"}))
    # un segundo almacenador: el camino de N almacenadores (el que tiene la guarda)
    c.add(comp("R2", "R", "1 kohm", {"1": "b", "2": "d"}))
    c.add(comp("C2", "C", "1 uF", {"1": "d", "2": "0"}))
    return T.solve_con_diodos([T.Tramo(c, F(0), F(1, 100))], "C1",
                              {"D1": ModeloDiodo("D1", "VGAMMA", F(7, 10))},
                              T.EstadoInicial("valores", valores={"C1": F(0), "C2": F(0)}),
                              Traza())


def test_guarda_de_zeno_elige_el_estado_cuando_uno_se_repite_sin_avanzar(monkeypatch):
    """D1 OFF → ON → OFF sin que avance t: el estado se repite. Antes se rehusaba
    («Zeno»); desde la séptima ronda se prueban todos los estados en ese t y se sigue
    con el que vale (OFF: v_C = 0 < Vγ), y luego la solución real clava C1 en 0,7 V."""
    s = _castaneteo(monkeypatch, 2)
    assert abs(float(s.evalua(D("0.01"))) - 0.7) < 1e-12


def test_guarda_de_zeno_deja_pasar_un_cambio_y_luego_avanza(monkeypatch):
    s = _castaneteo(monkeypatch, 1)
    # tras el cambio falso sigue la solución real: el C se clava en 0,7 V
    assert abs(float(s.evalua(D("0.01"))) - 0.7) < 1e-12


def test_cascada_de_63_cambios_sin_avanzar_y_sin_repetir_pasa(monkeypatch):
    """Seis diodos recorren los 64 estados en código Gray sin que avance t: más de los
    50 de la guarda antigua, sin repetir ninguno. No es castañeteo: pasa, y luego la
    solución real clava cada C en 0,7 V (forma cerrada: el diodo en directo)."""
    from academic_core.domain.circuits.circuits import transitorio_general as G
    real = G._segmento
    llamadas = {"n": 0}
    gray = [i ^ (i >> 1) for i in range(64)]

    def falso(circ, modelos, estados, t, fin, x, ref, traza, tag, eq):
        seg = dict(real(circ, modelos, estados, t, fin, x, ref, traza, tag, eq))
        n = llamadas["n"]
        if n < 63:
            llamadas["n"] += 1
            bit = (gray[n] ^ gray[n + 1]).bit_length()
            d = f"D{bit}"
            seg["t_fin"] = t + D("1e-40")
            seg["flip"] = [(d, "OFF" if estados[d] == "ON" else "ON")]
        return seg

    monkeypatch.setattr(G, "_segmento", falso)
    monkeypatch.setattr(G, "contrasta_numerico", lambda *a, **k: True)
    c = Circuit("seis")
    c.add(comp("V1", "V", "5 V", {"+": "a", "-": "0"}))
    for j in range(1, 7):
        c.add(comp(f"R{j}", "R", "1 kohm", {"1": "a", "2": f"b{j}"}))
        c.add(comp(f"C{j}", "C", "1 uF", {"1": f"b{j}", "2": "0"}))
        c.add(Component(f"D{j}", "D", None, {"A": f"b{j}", "K": "0"}))
    s = T.solve_con_diodos([T.Tramo(c, F(0), F(1, 100))], "C1",
                           {f"D{j}": ModeloDiodo(f"D{j}", "VGAMMA", F(7, 10)) for j in range(1, 7)},
                           T.EstadoInicial("valores", valores={f"C{j}": F(0) for j in range(1, 7)}),
                           Traza())
    assert llamadas["n"] == 63
    assert abs(float(s.evalua(D("0.01"))) - 0.7) < 1e-12


def test_rebasa_fuentes_conserva_la_onda_y_no_toca_lo_que_ya_empieza_ahi():
    """Defecto del 2026-11-08: un segmento que empieza a mitad de un trozo con
    rampa la arrancaba de cero. La fuente reescrita en t₀ = 1,5 debe valer lo
    mismo que la original en todo t ≥ t₀ (comparación en el tiempo, a 10⁻²⁵)."""
    from academic_core.domain.circuits.circuits import transitorio_general as G
    k = Circuit("r")
    k.add(comp("V1", "V", "1 V", {"+": "a", "-": "0"},
               {"rampa": (F(2), F(1)), "exps": (((F(3), F(5)),), F(1))}))
    k.add(comp("R1", "R", "1 kohm", {"1": "a", "2": "0"}))
    assert G.rebasa_fuentes(k, D(1)) is k
    r = G.rebasa_fuentes(k, D("1.5"))
    v1 = next(c for c in r.components if c.ref == "V1")
    assert v1.parameters["rampa"] == (F(2), F(3, 2))
    for t in ("1.5", "1.7", "2", "4"):
        orig = 1 + G._extra_instante(k.components[0].parameters, D(t))
        nuevo = D(v1.value.to_base()) + G._extra_instante(v1.parameters, D(t))
        assert abs(orig - nuevo) < D("1e-25"), t


def test_diodo_que_entra_a_mitad_de_una_exp_contra_rk4():
    """exp 0 → 10 V (τ = 1 ms) → D1 → R1 = 100 Ω → C1 = 10 µF ∥ R2 = 100 Ω: el
    diodo entra cuando la fuente pasa de 0,7 V, a mitad del trozo; el segmento
    que empieza ahí lleva A·e^{−a(t − t_r)} con su origen (y una sola vez)."""
    c = Circuit("re")
    c.add(comp("V1", "V", "0 V", {"+": "s", "-": "0"},
               {"wave": {"type": "exp", "v1": q("0 V"), "v2": q("10 V"), "td1": D(0),
                         "tau1": D("0.001"), "td2": D(1), "tau2": D("0.001")}}))
    c.add(Component("D1", "D", None, {"A": "s", "K": "a"}))
    c.add(comp("R1", "R", "100 ohm", {"1": "a", "2": "o"}))
    c.add(comp("C1", "C", "10 uF", {"1": "o", "2": "0"}))
    c.add(comp("R2", "R", "100 ohm", {"1": "o", "2": "0"}))
    s = T.solve_con_diodos([T.Tramo(c, F(0), F(1, 100))], "C1",
                           {"D1": ModeloDiodo("D1", "VGAMMA", F(7, 10))},
                           T.EstadoInicial("valor", F(0)), Traza())

    def deriv(t, v):
        i = max(0.0, (10 * (1 - math.exp(-t / 0.001)) - 0.7 - v) / 100)
        return (i - v / 100) / 1e-5

    v, h, t = 0.0, 1e-7, 0.0
    for j in range(1, 100_001):
        k1 = deriv(t, v)
        k2 = deriv(t + h / 2, v + h / 2 * k1)
        k3 = deriv(t + h / 2, v + h / 2 * k2)
        k4 = deriv(t + h, v + h * k3)
        v += h / 6 * (k1 + 2 * k2 + 2 * k3 + k4)
        t = j * h
        if j % 5000 == 0:
            assert abs(float(s.evalua(D(repr(round(t, 7))))) - v) < 1e-6, t


# --------------------------------------------------------------------------- #
# AM (2026-11-08)
# --------------------------------------------------------------------------- #

def am(va, oc, fm, fc, td="0", unidad="V"):
    return {"wave": {"type": "am", "va": q(f"{va} {unidad}"), "oc": D(oc), "fm": D(fm),
                     "fc": D(fc), "td": D(td)}}


def _am_mano(va, oc, fm, fc, td):
    tw = 2 * mp.pi
    return lambda t: va * (oc + mp.sin(tw * fm * (t - td))) * mp.sin(tw * fc * (t - td))


def test_am_evaluador_componentes_y_validacion():
    """`_wave_value` y las tres senoides de `componentes_am` contra el producto
    escrito a mano (a 10⁻³⁰); `fc = fm` da la continua `va/2`; mal formadas fuera."""
    mp.mp.dps = 60
    from academic_core.domain.circuits.circuits import transitorio_general as G
    from academic_core.domain.circuits.math.trig import make_context
    from academic_core.domain.circuits.mna.errors import InvalidCircuitError
    from academic_core.domain.circuits.mna.transient import _validate_wave, _wave_value

    def spec(w):
        return _validate_wave(comp("V1", "V", "0 V", {"+": "a", "-": "0"}, {"wave": w}))

    ctx = make_context()
    for args in ((3, "0.5", 100, 1000, "0.0003"), (2, "1.2", 700, 300, "0"),
                 (1, "-0.4", 250, 250, "0.001"), (5, "0", 30, 90, "0")):
        va, oc, fm, fc, td = args
        sp = spec(am(*args)["wave"])
        mano = _am_mano(mp.mpf(va), mp.mpf(oc), mp.mpf(fm), mp.mpf(fc), mp.mpf(td))
        dc, comps = G.componentes_am(sp)
        if fc == fm:
            assert dc == D(va) / 2
        for t in ("0", "0.00041", "0.0123", "1.7"):
            tt = mp.mpf(t)
            assert abs(mp.mpf(str(_wave_value(sp, D(0), D(t), ctx))) - mano(tt)) < mp.mpf("1e-25")
            serie = mp.mpf(str(dc)) + sum(mp.mpf(str(A)) * mp.sin(2 * mp.pi * mp.mpf(str(f)) * tt
                                                                    + mp.mpf(str(fi)))
                                          for A, f, fi in comps)
            assert abs(serie - mano(tt)) < mp.mpf("1e-30"), (args, t)
    base = {"type": "am", "va": q("1 V"), "oc": D(1), "fm": D(10), "fc": D(100), "td": D(0)}
    for malo in ({**base, "fm": D(0)}, {**base, "fc": D(-1)}, {**base, "oc": 1},
                 {**base, "td": D(-1)}, {k: v for k, v in base.items() if k != "oc"},
                 {**base, "va": q("1 A")}):
        with pytest.raises(InvalidCircuitError):
            spec(malo)


@pytest.mark.parametrize("args", [(2, "0.5", 100, 1000, "0.0003"), (1, "0.8", 300, 300, "0")])
def test_am_en_rc_contra_la_edo(args):
    va, oc, fm, fc, td = args
    s = solve_transitorio_senoidal(rc(am(*args)), "C1", T.EstadoInicial("valor", F(1, 2)))
    vs = _am_mano(mp.mpf(va), mp.mpf(oc), mp.mpf(fm), mp.mpf(fc), mp.mpf(td))
    pts = [mp.mpf(x) for x in ("0.0003", "0.0017", "0.004", "0.0091")]
    for t, r in zip(pts, edo(_rc_edo(vs, None), 0, [mp.mpf("0.5")], pts)):
        assert cerca(s.evalua(D(str(t))), r[0], "1e-14"), float(t)


def test_am_con_diodo_contra_rk4():
    """AM 10·(0,5 + sin 2π·50t)·sin 2π·500t → D1 → R1 = 100 Ω → C1 = 10 µF ∥ R2 = 1 kΩ."""
    c = Circuit("ram")
    c.add(comp("V1", "V", "0 V", {"+": "s", "-": "0"}, am(10, "0.5", 50, 500)))
    c.add(Component("D1", "D", None, {"A": "s", "K": "a"}))
    c.add(comp("R1", "R", "100 ohm", {"1": "a", "2": "o"}))
    c.add(comp("C1", "C", "10 uF", {"1": "o", "2": "0"}))
    c.add(comp("R2", "R", "1 kohm", {"1": "o", "2": "0"}))
    tz = Traza()
    s = T.solve_con_diodos([T.Tramo(c, F(0), F(3, 100))], "C1",
                           {"D1": ModeloDiodo("D1", "VGAMMA", F(7, 10))},
                           T.EstadoInicial("valor", F(0)), tz)
    # el gemelo numérico de los segmentos que empiezan tarde ya corre (td reducido)
    assert not any("sin contraste numérico" in p.regla for p in tz.pasos)

    def deriv(t, v):
        vs = 10 * (0.5 + math.sin(2 * math.pi * 50 * t)) * math.sin(2 * math.pi * 500 * t)
        i = max(0.0, (vs - 0.7 - v) / 100)
        return (i - v / 1000) / 1e-5

    v, h, t = 0.0, 1e-7, 0.0
    for j in range(1, 300_001):
        k1 = deriv(t, v)
        k2 = deriv(t + h / 2, v + h / 2 * k1)
        k3 = deriv(t + h / 2, v + h / 2 * k2)
        k4 = deriv(t + h, v + h * k3)
        v += h / 6 * (k1 + 2 * k2 + 2 * k3 + k4)
        t = j * h
        if j % 10000 == 0:
            assert abs(float(s.evalua(D(repr(round(t, 7))))) - v) < 1e-6, t


def test_muestreo_adaptativo_en_una_red_rigida_sin_tope_de_muestras():
    """5 V → R1 = 1 MΩ → C1 = 1 µF (τ = 1 s) con D1 a masa (Vγ = 0,7) y, aparte,
    R2 = 1 kΩ → C2 = 1 pF (τ = 1 ns). Antes, 20000 muestras como mucho por
    segmento (con 16·|p| por segundo harían falta ~10¹¹); ahora el polo rápido
    deja de marcar el paso cuando ha decaído e^{−80}. t* = −τ·ln(1 − 0,7/5)."""
    c = Circuit("rigida")
    c.add(comp("V1", "V", "5 V", {"+": "a", "-": "0"}, step(0, 5, 0)))
    c.add(comp("R1", "R", "1 Mohm", {"1": "a", "2": "b"}))
    c.add(comp("C1", "C", "1 uF", {"1": "b", "2": "0"}))
    c.add(Component("D1", "D", None, {"A": "b", "K": "0"}))
    c.add(comp("R2", "R", "1 kohm", {"1": "a", "2": "d"}))
    c.add(comp("C2", "C", "1 pF", {"1": "d", "2": "0"}))
    tz = Traza()
    s = T.solve_con_diodos([T.Tramo(c, F(0), None)], "C1",
                           {"D1": ModeloDiodo("D1", "VGAMMA", F(7, 10))},
                           T.EstadoInicial("valores", valores={"C1": F(0), "C2": F(0)}), tz)
    assert any("muestreo adaptativo" in p.regla for p in tz.pasos)
    mp.mp.dps = 40
    t_on = -mp.log(1 - mp.mpf("0.7") / 5)
    cambios = [p for p in tz.pasos if p.fase == "ASSUME" and "D1→ON" in p.regla]
    assert cambios
    t_motor = mp.mpf(cambios[0].regla.split("t* = ")[1].split(" s")[0])
    assert abs(t_motor - t_on) < mp.mpf("1e-30")
    assert abs(float(s.evalua(D(2))) - 0.7) < 1e-12


def test_plan_periodico_sin_tope_de_razon_entre_periodos():
    """Dos trenes de 1 ms y 1,00001 ms: periodo común = mcm = 100,001 s, 10⁵ veces
    el menor (antes, por encima de 10⁴, se rehusaba). Solo el plan: resolverlo
    entero son ~10⁵ trozos por periodo (coste no medido)."""
    k = rc(pulse(0, 1, 0, 0, 0, "0.0005", "0.001"))
    k.add(Component("I1", "I", q("0 A"), {"+": "b", "-": "0"},
                    pulse(0, "0.001", 0, 0, 0, "0.0005", "0.00100001", unidad="A")))
    plan = P.plan_periodico(k, D(0), None)
    assert plan is not None
    t_p, periodo, _ = plan
    assert F(periodo) == F(100001, 1000)


def test_suma_senos_por_recurrencia_contra_mpmath():
    """(2026-11-11, vigesimoséptima) `transitorio_general.suma_senos`: con frecuencias
    en progresión (el SFFM, 2N + 1 senoides) usa e^{jω₀t}·(e^{jΔt})^k·(1 + j·d·t); lo
    demás va seno a seno. Contra la suma directa en mpmath a 90 cifras: progresión
    (también con frecuencias negativas y repetidas), irregular, mixta, tres senoides
    (camino directo) y una frecuencia desviada 10⁻²⁰ de la progresión (con t = 1, d·t
    > 10⁻³⁰: va seno a seno). Todo a 10⁻⁴⁸ (redondeo final a 50 cifras de sumas ~10)."""
    import random
    from decimal import localcontext
    import mpmath as mp
    from academic_core.domain.circuits.circuits import transitorio_general as TG
    from academic_core.domain.circuits.math.trig import decimal_pi
    rnd = random.Random(7)
    with localcontext() as c:
        c.prec = 50
        dos_pi = 2 * decimal_pi()

        def aleat():
            return Decimal(rnd.uniform(-1, 1))
        prog = [(dos_pi * (50 + k * Decimal(10)), aleat(), aleat()) for k in range(-37, 38)]
        casos = {
            "progresion": prog,
            "positivas": prog[33:],
            "repetidas": prog[40:46] + prog[40:46],
            "irregular": [(Decimal(rnd.uniform(1, 1e4)), aleat(), aleat()) for _ in range(9)],
            "mixta": prog[40:50] + [(Decimal("12345.678"), Decimal(2), Decimal(3))],
            "tres": prog[40:43],
            "desviada": [(Decimal(k), aleat(), aleat()) for k in (1, 2, 3)]
            + [(Decimal(4) + Decimal("1e-20"), Decimal(1), Decimal(1))],
        }
    with mp.workdps(90):
        for nombre, senos in casos.items():
            for t in ("0", "0.00071", "0.35", "1", "3.9", "123.456"):
                got = mp.mpf(str(TG.suma_senos(senos, Decimal(t))))
                tt = mp.mpf(t)
                want = sum(mp.mpf(str(pr)) * mp.cos(mp.mpf(str(w)) * tt)
                           - mp.mpf(str(pi)) * mp.sin(mp.mpf(str(w)) * tt)
                           for w, pr, pi in senos)
                assert abs(got - want) < mp.mpf(10) ** -48, (nombre, t)
