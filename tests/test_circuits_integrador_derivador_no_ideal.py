# SPDX-License-Identifier: MIT
"""CI-AN-17: integrador y derivador con op-amp no ideal.

Oráculos independientes de `circuits/calc_integrador.py`:

- integrador (Vos, Ib, A0, con y sin Rp): el **motor transitorio del repo**
  con el op-amp montado como fuente controlada E de ganancia A0 (u ``O`` si
  A0 es infinita), Vos como fuente en la entrada no inversora e Ib como
  fuente de corriente que sale del nodo inversor; además la fórmula clásica
  de deriva por offset ``Vo = Vos·(1 + t/RC) + Ib·t/C`` con C descargado.
- derivador (GBW, Rs): el **motor AC del repo** con el op-amp como
  macromodelo de un polo (G de 1 S sobre Cp = 1/ωt y búfer E), que no
  comparte código con ``H(s)`` del dominio; y los límites conocidos
  (Q = √(ωt·R·C), ω0 = √(ωt/RC), ideal cuando GBW → ∞ y Rs → 0).

Alcance: op-amp lineal (ganancia constante o de un polo), entrada DC en el
integrador y senoide en régimen permanente en el derivador. No cubre
slew-rate, GBW en el integrador, recuperación del carril (dato de hoja del
dispositivo) ni el transitorio del derivador con GBW.
"""

from __future__ import annotations

from decimal import Decimal as D

import mpmath as mp
import pytest

from academic_core.domain.engineering.ac.solver import solve_ac
from academic_core.domain.engineering.circuit import Circuit, Component
from academic_core.domain.engineering.circuits.calc_integrador import (
    calc_derivador, calc_integrador,
)
from academic_core.domain.engineering.circuits.contrato import EntradaInvalida
from academic_core.domain.engineering.mna.transient import (
    TransientConfig, TransientStatus, solve_transient,
)
from academic_core.domain.engineering.units import parse_quantity as q

mp.mp.dps = 40


def _rel(a, b, tol) -> bool:
    a, b = mp.mpf(str(a)), mp.mpf(str(b))
    return abs(a - b) <= tol * max(abs(b), mp.mpf("1e-12"))


# -- integrador ----------------------------------------------------------------

def _motor_integrador(vi, vo0, tstop: D, vos="0 V", ib="0 A", a0=None, rp=None) -> D:
    ckt = Circuit("int-real")
    ckt.add(Component("V1", "V", q(vi), {"+": "in", "-": "0"}))
    ckt.add(Component("V2", "V", q(vos), {"+": "p", "-": "0"}))       # offset en V+
    ckt.add(Component("R1", "R", q("10 kohm"), {"1": "in", "2": "n"}))
    # Vc(0) = Vo(0) − V−(0), con V−(0) = Vos − Vo(0)/A0 (A0 infinita: Vos)
    vos_d, vo0_d = q(vos).to_base(), q(vo0).to_base()
    v_menos0 = vos_d - (vo0_d / D(a0) if a0 else 0)
    ckt.add(Component("C1", "C", q("10 nF"), {"1": "out", "2": "n"},
                      {"ic": q(f"{vo0_d - v_menos0} V")}))
    if rp is not None:
        ckt.add(Component("R2", "R", q(rp), {"1": "n", "2": "out"}))
    if q(ib).to_base() != 0:
        ckt.add(Component("I1", "I", q(ib), {"+": "0", "-": "n"}))  # sale de V−
    if a0 is None:
        ckt.add(Component("O1", "O", None, {"+": "p", "-": "n", "o": "out"}))
    else:
        ckt.add(Component("E1", "E", q(a0), {"+": "out", "-": "0"}, {"cp": "p", "cn": "n"}))
    h = tstop / 500
    res = solve_transient(ckt, TransientConfig("TR", tstop, h, h, h, D("1e-6"), D("1e-9"), False))
    assert res.status == TransientStatus.COMPLETED, res.diagnostics
    return res.node_trajectory("out")[-1]


@pytest.mark.parametrize("vi,vo0,kw,t", [
    ("0 V", "1 mV", {"vos": "1 mV"}, "0.001"),
    ("0 V", "0 V", {"ib": "10 nA"}, "0.001"),
    ("0 V", "-2 mV", {"vos": "-2 mV", "ib": "-30 nA"}, "0.0005"),
    ("1 V", "0 V", {"a0": "1000"}, "0.0005"),
    ("1 V", "0 V", {"a0": "100000", "vos": "5 mV"}, "0.0005"),
    ("0.05 V", "0 V", {"rp": "1 Mohm", "a0": "200", "vos": "1 mV", "ib": "5 nA"}, "0.02"),
    ("-0.3 V", "1 V", {"rp": "100 kohm", "a0": "50"}, "0.003"),
])
def test_integrador_no_ideal_contra_el_motor_con_el_op_amp_montado(vi, vo0, kw, t):
    r = calc_integrador("10 kohm", "10 nF", vi, "1000 V", vo0=vo0, t=f"{t} s", **kw)
    assert r.sello.ok
    motor = _motor_integrador(vi, vo0, D(t), **kw)
    assert _rel(r.valor["Vo_sin_recorte"], motor, mp.mpf("1e-6")), (r.valor["Vo_sin_recorte"], motor)


def test_deriva_por_offset_es_la_formula_clasica_con_c_descargado():
    # Vi = 0, C descargado ⇒ Vo(0) = Vos; Vo(t) = Vos·(1 + t/RC) + Ib·t/C
    vos, ib, R, C = mp.mpf("0.002"), mp.mpf("2e-8"), mp.mpf(1e4), mp.mpf("1e-8")
    for t in ("0", "0.0001", "0.001"):
        r = calc_integrador("10 kohm", "10 nF", "0 V", "15 V", vo0="2 mV",
                            vos="2 mV", ib="20 nA", t=f"{t} s")
        tt = mp.mpf(t)
        assert _rel(r.valor["Vo"], vos * (1 + tt / (R * C)) + ib * tt / C, mp.mpf("1e-30")), t
    r = calc_integrador("10 kohm", "10 nF", "0 V", "15 V", vo0="2 mV", vos="2 mV", ib="20 nA")
    assert _rel(r.valor["deriva_offset"], vos / (R * C) + ib / C, mp.mpf("1e-30"))   # 22 V/s
    # satura en el carril positivo aunque Vi = 0
    assert r.valor["saturada"] and r.valor["Vo"] == D(15)
    assert _rel(r.valor["t_sat"], (15 - vos) / (vos / (R * C) + ib / C), mp.mpf("1e-30"))


def test_ganancia_finita_limita_la_salida_a_menos_a0_por_vi():
    r = calc_integrador("10 kohm", "10 nF", "1 mV", "100 V", a0="10000")
    assert r.valor["V_inf"] == D(-10)                    # −A0·Vi
    assert _rel(r.valor["tau"], mp.mpf("1e-4") * 10001, mp.mpf("1e-30"))   # (A0 + 1)·RC
    assert r.valor["t_sat"] is None
    # y con Vi mayor sí satura: V∞ = −100 V rebasa −12 V
    s = calc_integrador("10 kohm", "10 nF", "10 mV", "12 V", a0="10000")
    tau = mp.mpf("1e-4") * 10001
    assert _rel(s.valor["t_sat"], -tau * mp.log((-12 + 100) / mp.mpf(100)), mp.mpf("1e-25"))


@pytest.mark.parametrize("a0", ["1e6", "1e9", "1e12"])
def test_con_a0_grande_tiende_al_integrador_ideal(a0):
    ideal = calc_integrador("10 kohm", "10 nF", "1 V", "12 V")
    real = calc_integrador("10 kohm", "10 nF", "1 V", "12 V", a0=a0)
    # t_sat ideal = 1,2 ms; la ganancia finita lo alarga en O(t_sat/(A0·RC))
    err = abs(mp.mpf(str(real.valor["t_sat"])) / mp.mpf(str(ideal.valor["t_sat"])) - 1)
    assert err < 20 / mp.mpf(a0)


def test_valores_por_defecto_reproducen_el_ideal_exactamente():
    for args, kw in ((("10 kohm", "10 nF", "1 V", "12 V"), {}),
                     (("10 kohm", "10 nF", "1 V", "12 V"), {"rp": "1 Mohm"}),
                     (("10 kohm", "10 nF", "0.05 V", "12 V"), {"rp": "1 Mohm", "t": "0.01 s"})):
        a = calc_integrador(*args, **kw)
        b = calc_integrador(*args, vos="0 V", ib="0 A", **kw)
        assert a.valor == b.valor and a.sello.ok and b.sello.ok


@pytest.mark.parametrize("kw", [{"a0": "0"}, {"a0": "-5"}, {"vos": "abc"}, {"ib": "1 V"}])
def test_entradas_malas_del_op_amp_se_rechazan(kw):
    with pytest.raises(EntradaInvalida):
        calc_integrador("10 kohm", "10 nF", "1 V", "12 V", **kw)


# -- derivador -----------------------------------------------------------------

def _ac_derivador(f_hz, gbw_hz=None, rs=None):
    c = Circuit("der-real")
    c.add(Component("V1", "V", q("1 V"), {"+": "in", "-": "0"}))
    if rs is None:
        c.add(Component("C1", "C", q("10 nF"), {"1": "in", "2": "n"}))
    else:
        c.add(Component("R2", "R", q(rs), {"1": "in", "2": "m"}))
        c.add(Component("C1", "C", q("10 nF"), {"1": "m", "2": "n"}))
    c.add(Component("R1", "R", q("10 kohm"), {"1": "n", "2": "out"}))
    if gbw_hz is None:
        c.add(Component("O1", "O", None, {"+": "0", "-": "n", "o": "out"}))
    else:
        cp = 1 / (2 * mp.pi * mp.mpf(gbw_hz))           # A(s) = gm/(s·Cp) = ωt/s
        c.add(Component("G1", "G", q("1 S"), {"+": "x", "-": "0"}, {"cp": "0", "cn": "n"}))
        c.add(Component("C9", "C", q(f"{mp.nstr(cp, 35)} F"), {"1": "x", "2": "0"}))
        c.add(Component("E1", "E", q("1"), {"+": "out", "-": "0"}, {"cp": "x", "cn": "0"}))
    sol = solve_ac(c, f"{f_hz} Hz")
    assert sol.status.value == "solved", sol.status
    v = sol.voltage_of("out")
    z = mp.mpc(str(v.re), str(v.im))
    return abs(z), mp.degrees(mp.arg(z))


@pytest.mark.parametrize("f,gbw,rs", [
    ("1000", "1e6", None), ("10000", "1e6", None), ("39894", "1e6", None),
    ("100000", "1e6", None), ("1000", "1e6", "100 ohm"), ("40000", "1e6", "1 kohm"),
    ("1000", None, "1 kohm"), ("50000", None, "1 kohm"), ("500", "1e5", "330 ohm"),
])
def test_derivador_no_ideal_contra_el_motor_ac_con_macromodelo(f, gbw, rs):
    r = calc_derivador("10 kohm", "10 nF", "seno", "1 V", "1000 V", f=f"{f} Hz",
                       gbw=None if gbw is None else f"{gbw} Hz", rs=rs)
    assert r.sello.ok
    mod, fase = _ac_derivador(f, gbw, rs)
    assert _rel(r.valor["ganancia"], mod, mp.mpf("1e-9")), (r.valor["ganancia"], mod)
    assert abs(mp.mpf(str(r.valor["fase"])) - fase) < mp.mpf("1e-7"), (r.valor["fase"], fase)


def test_q_y_f0_del_derivador_sin_rs_son_los_del_libro():
    r = calc_derivador("10 kohm", "10 nF", "seno", "1 V", "12 V", f="1 kHz", gbw="1 MHz")
    wt, rc = 2 * mp.pi * mp.mpf("1e6"), mp.mpf("1e-4")
    assert _rel(r.valor["Q"], mp.sqrt(wt * rc), mp.mpf("1e-30"))
    assert _rel(r.valor["f0"], mp.sqrt(wt / rc) / (2 * mp.pi), mp.mpf("1e-30"))
    # en f0 la ganancia es Q veces la ideal ω0·RC… aproximadamente: |H(jω0)| = ω0·RC·Q
    p = calc_derivador("10 kohm", "10 nF", "seno", "1 V", "1e6 V", f=f"{r.valor['f0']} Hz", gbw="1 MHz")
    w0 = 2 * mp.pi * mp.mpf(str(r.valor["f0"]))
    assert _rel(p.valor["ganancia"], w0 * rc * mp.sqrt(wt * rc), mp.mpf("1e-25"))
    assert abs(mp.mpf(str(p.valor["fase"])) + 180) < mp.mpf("1e-25")


def test_rs_baja_el_q_del_derivador():
    qs = [calc_derivador("10 kohm", "10 nF", "seno", "1 V", "12 V", f="1 kHz", gbw="1 MHz",
                         rs=rs).valor["Q"] for rs in (None, "10 ohm", "100 ohm", "1 kohm")]
    assert all(a > b for a, b in zip(qs, qs[1:])), qs
    assert qs[-1] < D("0.5")                         # sobreamortiguado con 1 kΩ


@pytest.mark.parametrize("f", ["10 Hz", "100 Hz", "1 kHz"])
def test_con_gbw_enorme_y_sin_rs_tiende_al_ideal(f):
    ideal = calc_derivador("10 kohm", "10 nF", "seno", "1 V", "12 V", f=f)
    real = calc_derivador("10 kohm", "10 nF", "seno", "1 V", "12 V", f=f, gbw="1e15 Hz")
    assert _rel(real.valor["ganancia"], ideal.valor["ganancia"], mp.mpf("1e-9"))
    assert abs(mp.mpf(str(real.valor["fase"])) + 90) < mp.mpf("1e-6")


def test_rampa_con_gbw_da_el_regimen_permanente_y_los_polos():
    r = calc_derivador("10 kohm", "10 nF", "rampa", "1 V", "12 V", t_rampa="1 ms", gbw="1 MHz")
    assert r.sello.ok and r.valor["Vo_pico"] == D("0.1") and "Q" in r.valor


@pytest.mark.parametrize("kw", [{"gbw": "0 Hz"}, {"gbw": "-1 MHz"}, {"rs": "0 ohm"}, {"rs": "-1 ohm"}])
def test_entradas_malas_del_derivador_no_ideal_se_rechazan(kw):
    with pytest.raises(EntradaInvalida):
        calc_derivador("10 kohm", "10 nF", "seno", "1 V", "12 V", f="1 kHz", **kw)
