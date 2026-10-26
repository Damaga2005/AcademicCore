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


# -- op-amp de un polo en el integrador, slew-rate y transitorio del derivador --

def _macro_op_amp(ckt, mas: str, menos: str, salida: str, gbw: str, a0: str | None):
    """A(s) = gm·Ro/(1 + s·Ro·Cp): G de 1 S sobre Cp ∥ Ro y búfer E (ωt = gm/Cp)."""
    cp = 1 / (2 * mp.pi * mp.mpf(gbw))
    ckt.add(Component("G9", "G", q("1 S"), {"+": "x", "-": "0"}, {"cp": mas, "cn": menos}))
    ckt.add(Component("C9", "C", q(f"{mp.nstr(cp, 35)} F"), {"1": "x", "2": "0"}, {"ic": q("0 V")}))
    if a0 is not None:
        ckt.add(Component("R9", "R", q(f"{a0} ohm"), {"1": "x", "2": "0"}))
    ckt.add(Component("E9", "E", q("1"), {"+": salida, "-": "0"}, {"cp": "x", "cn": "0"}))


@pytest.mark.parametrize("kw,t", [
    ({"gbw": "100000"}, "0.00002"), ({"gbw": "100000"}, "0.0005"),
    ({"gbw": "100000", "a0": "1000"}, "0.0003"),
    ({"gbw": "20000", "rp": "100 kohm", "vos": "2 mV", "ib": "10 nA"}, "0.0002"),
])
def test_integrador_con_gbw_contra_el_motor_con_macromodelo(kw, t):
    kw = dict(kw)
    gbw, a0 = kw.pop("gbw"), kw.get("a0")
    r = calc_integrador("10 kohm", "10 nF", "1 V", "12 V", t=f"{t} s", gbw=f"{gbw} Hz", **kw)
    assert r.sello.ok
    ckt = Circuit("int-gbw")
    ckt.add(Component("V1", "V", q("1 V"), {"+": "in", "-": "0"}))
    ckt.add(Component("V2", "V", q(kw.get("vos", "0 V")), {"+": "p", "-": "0"}))
    ckt.add(Component("R1", "R", q("10 kohm"), {"1": "in", "2": "n"}))
    # Vo(0) = 0 y V−(0) = Vos − 0/A0 ⇒ Vc(0) = −Vos
    ckt.add(Component("C1", "C", q("10 nF"), {"1": "out", "2": "n"},
                      {"ic": q(f"{-q(kw.get('vos', '0 V')).to_base()} V")}))
    if "rp" in kw:
        ckt.add(Component("R2", "R", q(kw["rp"]), {"1": "n", "2": "out"}))
    if "ib" in kw:
        ckt.add(Component("I1", "I", q(kw["ib"]), {"+": "0", "-": "n"}))
    _macro_op_amp(ckt, "p", "n", "out", gbw, a0)
    h = D(t) / 2000
    res = solve_transient(ckt, TransientConfig("TR", D(t), h, h, h, D("1e-6"), D("1e-9"), False))
    assert res.status == TransientStatus.COMPLETED, res.diagnostics
    motor = res.node_trajectory("out")[-1]
    assert _rel(r.valor["Vo_sin_recorte"], motor, mp.mpf("1e-5")), (r.valor["Vo_sin_recorte"], motor)


def test_retardo_por_gbw_del_integrador_es_el_de_la_aproximacion_de_libro():
    # pendiente reducida en 1/(1 + 1/(RC·ωt)) y retardo ≈ 1/ωt ⇒ Δt_sat ≈ t_sat/(RCωt) + 1/ωt
    r = calc_integrador("10 kohm", "10 nF", "1 V", "12 V", gbw="1 MHz")
    wt, rc = 2 * mp.pi * mp.mpf("1e6"), mp.mpf("1e-4")
    aprox = mp.mpf("0.0012") / (rc * wt) + 1 / wt
    assert _rel(r.valor["retardo_gbw"], aprox, mp.mpf("1e-3"))


def _slew_float(vi, sr, rp, t_fin, k=1e6, dt=1e-8, vos=0.0, ib=0.0):
    """Op-amp de ganancia K con salida limitada a ±SR, Euler explícito en float:
    otro modelo y otro método que la forma cerrada del dominio. Vo(0) = 0."""
    R, C = 1e4, 1e-8
    vc, vo = -vos, 0.0
    for _ in range(int(round(t_fin / dt))):
        vn = vo - vc
        dvo = max(-sr, min(sr, k * (vos - vn)))
        i_c = -(vi - vn) / R + ib - (vc / rp if rp else 0.0)
        vc += dt * i_c / C
        vo += dt * dvo
    return vo


@pytest.mark.parametrize("sr,rp,t", [("5000", None, "0.001"), ("5000", "100 kohm", "0.0008"),
                                     ("5000", "100 kohm", "0.003"), ("9000", "100 kohm", "0.002")])
def test_slew_del_integrador_contra_un_op_amp_de_alta_ganancia_con_limitador(sr, rp, t):
    r = calc_integrador("10 kohm", "10 nF", "1 V", "12 V", rp=rp, t=f"{t} s", sr=f"{sr} V/s")
    assert r.sello.ok and r.valor["slew_inicial"]
    # el error del oráculo va como 1/K: extrapolación de Richardson entre K = 1e6 y 1e7
    rp_f = None if rp is None else float(q(rp).to_base())
    a = _slew_float(1.0, float(sr), rp_f, float(t), k=1e6, dt=1e-8)
    b = _slew_float(1.0, float(sr), rp_f, float(t), k=1e7, dt=1e-9)
    ref = b + (b - a) / 9
    assert abs(float(r.valor["Vo"]) - ref) < 1e-4, (r.valor["Vo"], ref)


def test_slew_sin_rp_se_desliza_hasta_el_carril_y_v_menos_va_al_valor_de_libro():
    r = calc_integrador("10 kohm", "10 nF", "1 V", "12 V", sr="5000 V/s")
    assert r.valor["t_sat"] == D("0.0024") and r.valor.get("t_fin_slew") is None
    assert r.valor["Vo"] == D(-12)
    assert any("V− tiende a 0.5" in p.linea() for p in r.traza.pasos)   # Vi − SR·RC


def test_slew_holgado_no_cambia_nada():
    a = calc_integrador("10 kohm", "10 nF", "1 V", "12 V", rp="100 kohm")
    b = calc_integrador("10 kohm", "10 nF", "1 V", "12 V", rp="100 kohm", sr="1e9 V/s")
    assert not b.valor["slew_inicial"] and a.valor["Vo"] == b.valor["Vo"]


@pytest.mark.parametrize("kw", [{"sr": "0 V/s"}, {"gbw": "0 Hz"}])
def test_slew_o_gbw_no_positivos_se_rechazan(kw):
    with pytest.raises(EntradaInvalida):
        calc_integrador("10 kohm", "10 nF", "1 V", "12 V", **kw)


@pytest.mark.parametrize("kw", [{"sr": "5000 V/s", "a0": "1000"}, {"sr": "5000 V/s", "gbw": "1 MHz"}])
def test_slew_con_ganancia_finita_o_gbw_usa_el_modelo_por_tramos(kw):
    # antes se rechazaba; desde el modelo por tramos se calcula (contrastado en
    # test_circuits_integrador_derivador_por_tramos.py)
    r = calc_integrador("10 kohm", "10 nF", "1 V", "12 V", t="1 ms", **kw)
    assert r.sello.ok and any(m.startswith("slew") for m, _, _ in r.valor["tramos"])


def _motor_rampa(gbw, rs, h, tstop, t_rampa="0.001"):
    ckt = Circuit("der-rampa-gbw")
    ckt.add(Component("V1", "V", q("0 V"), {"+": "in", "-": "0"},
                      {"wave": {"type": "pulse", "v1": q("0 V"), "v2": q("1 V"), "td": D(0),
                                "tr": D(t_rampa), "tf": D(t_rampa), "width": D(1), "period": D(0)}}))
    if rs is None:
        ckt.add(Component("C1", "C", q("10 nF"), {"1": "in", "2": "n"}, {"ic": q("0 V")}))
    else:
        ckt.add(Component("R2", "R", q(rs), {"1": "in", "2": "m"}))
        ckt.add(Component("C1", "C", q("10 nF"), {"1": "m", "2": "n"}, {"ic": q("0 V")}))
    ckt.add(Component("R1", "R", q("10 kohm"), {"1": "n", "2": "out"}))
    _macro_op_amp(ckt, "0", "n", "out", gbw, None)
    res = solve_transient(ckt, TransientConfig("TR", tstop, h, h, h, D("1e-6"), D("1e-9"), False))
    assert res.status == TransientStatus.COMPLETED, res.diagnostics
    return res


@pytest.mark.parametrize("gbw,rs", [("100000", None), ("100000", "100 ohm")])
def test_transitorio_de_rampa_con_gbw_contra_el_motor(gbw, rs):
    r = calc_derivador("10 kohm", "10 nF", "rampa", "1 V", "12 V", t_rampa="1 ms",
                       gbw=f"{gbw} Hz", rs=rs)
    assert r.sello.ok and r.valor["sobreoscilacion"] > 0
    h = D("2e-8")
    res = _motor_rampa(gbw, rs, h, D("0.0001"))
    vo = [-mp.mpf(str(v)) / mp.mpf("0.1") for v in res.node_trajectory("out")]   # s(t)
    k = max(range(len(vo)), key=lambda i: vo[i])
    assert abs(vo[k] - 1 - mp.mpf(str(r.valor["sobreoscilacion"]))) < mp.mpf("2e-3"), (vo[k], r.valor["sobreoscilacion"])
    assert abs(mp.mpf(str(res.times[k])) - mp.mpf(str(r.valor["t_pico"]))) < 3 * mp.mpf(str(h))


def test_establecimiento_con_rs_sobreamortiguado_contra_el_motor():
    r = calc_derivador("10 kohm", "10 nF", "rampa", "1 V", "12 V", t_rampa="1 ms",
                       gbw="100000 Hz", rs="5 kohm")
    assert r.sello.ok and r.valor["Q"] < D("0.5") and r.valor["sobreoscilacion"] == 0
    h = D("5e-8")
    res = _motor_rampa("100000", "5 kohm", h, D("0.0005"))
    vo = [-mp.mpf(str(v)) / mp.mpf("0.1") for v in res.node_trajectory("out")]
    k = next(i for i, v in enumerate(vo) if v >= mp.mpf("0.98"))
    assert abs(mp.mpf(str(res.times[k])) - mp.mpf(str(r.valor["t_establecimiento"]))) < 2 * mp.mpf(str(h))


def test_sobreoscilacion_y_t_pico_son_los_del_segundo_orden_de_libro():
    r = calc_derivador("10 kohm", "10 nF", "rampa", "1 V", "12 V", t_rampa="1 ms", gbw="1 MHz")
    zeta = 1 / (2 * mp.mpf(str(r.valor["Q"])))
    w0 = 2 * mp.pi * mp.mpf(str(r.valor["f0"]))
    assert _rel(r.valor["sobreoscilacion"], mp.exp(-mp.pi * zeta / mp.sqrt(1 - zeta ** 2)), mp.mpf("1e-30"))
    assert _rel(r.valor["t_pico"], mp.pi / (w0 * mp.sqrt(1 - zeta ** 2)), mp.mpf("1e-30"))
    assert _rel(r.valor["Vo_max_transitorio"], mp.mpf("0.1") * (1 + mp.exp(-mp.pi * zeta / mp.sqrt(1 - zeta ** 2))), mp.mpf("1e-30"))


def test_rampa_corta_avisa_de_que_no_llega_al_regimen():
    r = calc_derivador("10 kohm", "10 nF", "rampa", "1 V", "12 V", t_rampa="100 us", gbw="1 MHz")
    assert r.valor["regimen_alcanzado"] is False      # t_2% ≈ 0,78 ms > 0,1 ms


def test_slew_del_derivador_senoidal_f_max_es_donde_la_pendiente_iguala_sr():
    r = calc_derivador("10 kohm", "10 nF", "seno", "1 V", "12 V", f="1 kHz", sr="1000 V/s")
    fmax = mp.mpf(str(r.valor["f_max_slew"]))
    w = 2 * mp.pi * fmax
    assert _rel(mp.mpf("1e-4") * w * w, 1000, mp.mpf("1e-30"))        # RC·Va·ω² = SR
    assert r.valor["slew_limitado"]                                   # 1 kHz > f_max ≈ 503 Hz
    assert not calc_derivador("10 kohm", "10 nF", "seno", "1 V", "12 V", f="400 Hz",
                              sr="1000 V/s").valor["slew_limitado"]
    # rampa ideal: el salto de la salida siempre pide pendiente infinita
    rr = calc_derivador("10 kohm", "10 nF", "rampa", "1 V", "12 V", t_rampa="1 ms", sr="1e5 V/s")
    assert rr.valor["slew_limitado"] and rr.valor["t_slew"] == D("0.000001")


def test_slew_con_offset_y_polarizacion_contra_el_op_amp_de_alta_ganancia():
    r = calc_integrador("10 kohm", "10 nF", "1 V", "12 V", rp="100 kohm", t="0.002 s",
                        sr="5000 V/s", vos="20 mV", ib="200 nA")
    assert r.sello.ok and r.valor["slew_inicial"] and r.valor.get("t_fin_slew")
    a = _slew_float(1.0, 5000.0, 1e5, 0.002, k=1e6, dt=1e-8, vos=0.02, ib=2e-7)
    b = _slew_float(1.0, 5000.0, 1e5, 0.002, k=1e7, dt=1e-9, vos=0.02, ib=2e-7)
    assert abs(float(r.valor["Vo"]) - (b + (b - a) / 9)) < 1e-4


@pytest.mark.parametrize("gbw,rs", [("1 MHz", None), ("1 MHz", "200 ohm"), ("100 kHz", None)])
def test_establecimiento_subamortiguado_con_la_respuesta_de_libro(gbw, rs):
    r = calc_derivador("10 kohm", "10 nF", "rampa", "1 V", "12 V", t_rampa="10 ms", gbw=gbw, rs=rs)
    zeta = 1 / (2 * mp.mpf(str(r.valor["Q"])))
    w0 = 2 * mp.pi * mp.mpf(str(r.valor["f0"]))
    raiz = mp.sqrt(1 - zeta ** 2)

    def s(t):
        return 1 - mp.exp(-zeta * w0 * t) * (mp.cos(w0 * raiz * t) + zeta / raiz * mp.sin(w0 * raiz * t))
    te = mp.mpf(str(r.valor["t_establecimiento"]))
    assert abs(abs(s(te) - 1) - mp.mpf("0.02")) < mp.mpf("1e-25")
    # después de te, nunca vuelve a salir de la banda (hasta donde la envolvente lo impide)
    t_env = mp.log(1 / (mp.mpf("0.02") * raiz)) / (zeta * w0)
    for i in range(1, 2001):
        t = te + (t_env - te) * i / 2000
        assert abs(s(t) - 1) <= mp.mpf("0.02") + mp.mpf("1e-30"), t
    # y justo antes sí estaba fuera
    assert abs(s(te * (1 - mp.mpf("1e-6"))) - 1) > mp.mpf("0.02") or \
        abs(s(te * (1 + mp.mpf("1e-6"))) - 1) < mp.mpf("0.02")
