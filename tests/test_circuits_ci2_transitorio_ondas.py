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

No cubre: `PWL`/`EXP`/`SFFM`, cambios de estado que entran y salen entre dos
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
    mp.mp.dps = 25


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
    assert len(s.tramos) == 10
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
    assert O._trozo(spec, D("3.5"), D("3.75")) == (D(1), D(8))
    assert O._trozo(spec, D("4.75"), D("5")) == (D(3), D(-8))
    # la partición se contrasta con `_wave_value`: una pendiente mala no pasa
    monkeypatch.setattr(O, "_trozo", lambda sp, a, b: (D(1), D(7)))
    with pytest.raises(InvarianteRota, match="partición"):
        O.trocea(rc(pulse(1, 3, "0.5", "0.25", "0.25", 1, 3)), D("3.5"), D("3.75"))


def test_lo_que_sigue_fuera_se_rechaza():
    with pytest.raises(EntradaInvalida, match="periódico"):
        T.solve_transitorio([T.Tramo(rc(pulse(0, 1, 0, 0, 0, "0.001", "0.002")), F(0), None)],
                            "C1", T.EstadoInicial("valor", F(0)), Traza())
    pwl = rc({"wave": {"type": "pwl", "puntos": ()}})
    with pytest.raises((UnsupportedElementError, EntradaInvalida)):
        T.solve_transitorio([T.Tramo(pwl, F(0), F(1))], "C1",
                            T.EstadoInicial("valor", F(0)), Traza())
    with pytest.raises(EntradaInvalida, match="trozos"):
        T.solve_transitorio(
            [T.Tramo(rc(pulse(0, 1, 0, 0, 0, "0.000001", "0.000002")), F(0), F(1))],
            "C1", T.EstadoInicial("valor", F(0)), Traza())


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
