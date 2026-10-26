# SPDX-License-Identifier: MIT
"""CI-AN-17: integrador y derivador inversores con op-amp ideal.

Oráculos independientes de `circuits/calc_integrador.py`:

- el **motor transitorio del repo** (`mna.transient.solve_transient`) con el
  circuito real montado (R, C, Rp, op-amp ideal ``O``), que no comparte código
  con la forma cerrada ni con el RK4 interno de la calculadora;
- `mpmath.odefun` y `mpmath.findroot` para ``t_sat`` con resistencia de deriva.

Alcance: op-amp ideal con carril simétrico; entrada DC desde t = 0 (integrador);
senoide y rampa (derivador). El motor transitorio no modela el carril, así que
la comparación es antes de saturar y la saturación se comprueba llevando el
motor justo hasta ``t_sat`` y viendo que ahí vale ``±Vsat``. El derivador se
contrasta con Euler implícito (tolerancia del error de primer orden de ese
método) y con la regla trapezoidal, que desde la sonda de arranque del motor
ya no arrastra el desplazamiento de ``i_C(0) = 0`` (regresión en
``test_f8l_transient_arranque_tr.py``).
No cubre op-amp real, offset ni recuperación del carril.
"""

from __future__ import annotations

from decimal import Decimal as D

import mpmath as mp
import pytest

from academic_core.domain.engineering.circuit import Circuit, Component
from academic_core.domain.engineering.circuits.calc_integrador import (
    calc_derivador,
    calc_integrador,
)
from academic_core.domain.engineering.circuits.contrato import EntradaInvalida
from academic_core.domain.engineering.mna.transient import TransientConfig, TransientStatus, solve_transient
from academic_core.domain.engineering.units import parse_quantity as q

mp.mp.dps = 40


def _motor_integrador(r, c, vi, vo0, rp, tstop: D) -> D:
    ckt = Circuit("int")
    ckt.add(Component("V1", "V", q(vi), {"+": "in", "-": "0"}))
    ckt.add(Component("R1", "R", q(r), {"1": "in", "2": "n"}))
    ckt.add(Component("C1", "C", q(c), {"1": "n", "2": "out"}, {"ic": q(f"{-D(vo0.split()[0])} V")}))
    if rp is not None:
        ckt.add(Component("R2", "R", q(rp), {"1": "n", "2": "out"}))
    ckt.add(Component("O1", "O", None, {"+": "0", "-": "n", "o": "out"}))
    h = tstop / 1000      # paso fijo, regla trapezoidal (2.º orden)
    cfg = TransientConfig("TR", tstop, h, h, h, D("1e-6"), D("1e-9"), False)
    res = solve_transient(ckt, cfg)
    assert res.status == TransientStatus.COMPLETED, res.diagnostics
    assert res.times[-1] == tstop
    return res.node_trajectory("out")[-1]


def _rel(a, b, tol) -> bool:
    return abs(mp.mpf(str(a)) - mp.mpf(str(b))) <= tol * max(abs(mp.mpf(str(b))), mp.mpf("1e-9"))


# -- integrador --------------------------------------------------------------

def test_ejemplo_del_spec_rc_100_us_y_t_sat():
    # R = 10 kΩ, C = 10 nF ⇒ RC = 100 µs (1/RC = 10⁴ s⁻¹); Vi = 1 V, Vsat = 12 V
    r = calc_integrador("10 kohm", "10 nF", "1 V", "12 V")
    assert r.sello.ok
    assert r.valor["tau"] == D("0.0001")
    assert _rel(r.valor["t_sat"], "0.0012", mp.mpf("1e-25"))
    assert r.valor["saturada"] is True and r.valor["Vo"] == D(-12)


@pytest.mark.parametrize("vi,vo0,rp,t", [
    ("1 V", "0 V", None, D("0.0005")),
    ("2 V", "3 V", None, D("0.0002")),
    ("-1.5 V", "-2 V", None, D("0.0004")),
    ("1 V", "0 V", "1 Mohm", D("0.001")),
    ("0.5 V", "-1 V", "200 kohm", D("0.002")),
    ("-0.2 V", "1 V", "100 kohm", D("0.003")),
    ("0 V", "2 V", "1 Mohm", D("0.01")),
    ("0 V", "2 V", None, D("0.01")),
])
def test_vo_de_t_coincide_con_el_motor_transitorio_del_repo(vi, vo0, rp, t):
    r = calc_integrador("10 kohm", "10 nF", vi, "1000 V", vo0=vo0, rp=rp, t=f"{t} s")
    assert r.sello.ok
    motor = _motor_integrador("10 kohm", "10 nF", vi, vo0, rp, t)
    assert _rel(r.valor["Vo_sin_recorte"], motor, mp.mpf("1e-5")), (vi, vo0, rp)


@pytest.mark.parametrize("vi,vo0,rp", [
    ("1 V", "0 V", None), ("-1 V", "0 V", None), ("2 V", "-5 V", None),
    ("1 V", "0 V", "1 Mohm"), ("-1 V", "4 V", "500 kohm"),
])
def test_en_t_sat_el_motor_da_el_carril(vi, vo0, rp):
    r = calc_integrador("10 kohm", "10 nF", vi, "12 V", vo0=vo0, rp=rp)
    assert r.sello.ok and r.valor["t_sat"] is not None
    motor = _motor_integrador("10 kohm", "10 nF", vi, vo0, rp, r.valor["t_sat"])
    carril = D(-12) if D(vi.split()[0]) > 0 else D(12)
    assert abs(motor - carril) <= D("1e-5") * 12
    assert r.valor["Vo"] == carril


def test_t_sat_con_deriva_contra_ecuacion_diferencial_de_mpmath():
    R, C, Rp, Vi, Vs = mp.mpf("1e4"), mp.mpf("1e-8"), mp.mpf("1e6"), mp.mpf(1), mp.mpf(12)
    sol = mp.odefun(lambda t, y: -Vi / (R * C) - y / (Rp * C), 0, mp.mpf(0))
    esperado = mp.findroot(lambda t: sol(t) + Vs, mp.mpf("0.0012783"))
    r = calc_integrador("10 kohm", "10 nF", "1 V", "12 V", rp="1 Mohm")
    assert _rel(r.valor["t_sat"], esperado, mp.mpf("1e-10"))


def test_con_deriva_que_no_rebasa_el_carril_no_satura_y_tiende_a_v_inf():
    r = calc_integrador("10 kohm", "10 nF", "0.05 V", "12 V", rp="1 Mohm")   # V∞ = −5 V
    assert r.valor["t_sat"] is None and r.valor["V_inf"] == D(-5)
    # exacto: ecuación diferencial de mpmath a 20 τ
    y = mp.odefun(lambda t, v: -mp.mpf("0.05") / (mp.mpf("1e4") * mp.mpf("1e-8"))
                  - v / (mp.mpf("1e6") * mp.mpf("1e-8")), 0, mp.mpf(0))
    assert abs(y(mp.mpf("0.2")) + 5 * (1 - mp.exp(-20))) < mp.mpf("1e-30")
    # motor transitorio (TR, h = τ/50): antes quedaba a ~3·10⁻⁴ relativo porque
    # Newton aceptaba el predictor sin iterar; ahora coincide con la solución
    # exacta −5·(1 − e⁻²⁰) (medido: ~7·10⁻¹² V)
    motor = _motor_integrador("10 kohm", "10 nF", "0.05 V", "0 V", "1 Mohm", D("0.2"))
    assert abs(mp.mpf(str(motor)) + 5 * (1 - mp.exp(-20))) < mp.mpf("1e-9")


def test_rp_max_es_el_borde_exacto_de_saturar():
    r0 = calc_integrador("10 kohm", "10 nF", "1 V", "12 V")
    rp_max = r0.valor["Rp_max"]                       # R·Vsat/|Vi| = 120 kΩ
    assert rp_max == D(120000)
    en_borde = calc_integrador("10 kohm", "10 nF", "1 V", "12 V", rp=f"{rp_max} ohm")
    assert en_borde.valor["t_sat"] is None            # V∞ = −Vsat: asintótico, nunca lo toca
    justo_mas = calc_integrador("10 kohm", "10 nF", "1 V", "12 V", rp=f"{rp_max * D('1.01')} ohm")
    assert justo_mas.valor["t_sat"] is not None
    justo_menos = calc_integrador("10 kohm", "10 nF", "1 V", "12 V", rp=f"{rp_max * D('0.99')} ohm")
    assert justo_menos.valor["t_sat"] is None


def test_entrada_cero_sin_deriva_no_satura_y_mantiene_vo0():
    r = calc_integrador("10 kohm", "10 nF", "0 V", "12 V", vo0="3 V", t="1 s")
    assert r.valor["t_sat"] is None and r.valor["Vo"] == D(3) and r.sello.ok


def test_t_cero_devuelve_la_condicion_inicial():
    r = calc_integrador("10 kohm", "10 nF", "1 V", "12 V", vo0="-2 V", t="0 s")
    assert r.valor["Vo"] == D(-2) and r.sello.ok


def test_pasado_t_sat_la_salida_se_queda_en_el_carril_y_la_ideal_sigue():
    r = calc_integrador("10 kohm", "10 nF", "1 V", "12 V", t="5 ms")
    assert r.valor["Vo"] == D(-12)
    assert r.valor["Vo_sin_recorte"] == D(-50)           # la fórmula sin recorte


@pytest.mark.parametrize("args,kw", [
    (("0 ohm", "10 nF", "1 V", "12 V"), {}), (("-1 kohm", "10 nF", "1 V", "12 V"), {}),
    (("10 kohm", "0 F", "1 V", "12 V"), {}), (("10 kohm", "10 nF", "1 V", "0 V"), {}),
    (("10 kohm", "10 nF", "1 V", "-5 V"), {}), (("10 kohm", "10 nF", "1 V", "12 V"), {"vo0": "13 V"}),
    (("10 kohm", "10 nF", "1 V", "12 V"), {"vo0": "-13 V"}),
    (("10 kohm", "10 nF", "1 V", "12 V"), {"rp": "0 ohm"}),
    (("10 kohm", "10 nF", "1 V", "12 V"), {"rp": "-1 ohm"}),
    (("10 kohm", "10 nF", "1 V", "12 V"), {"t": "-1 s"}),
    (("10 kohm", "10 nF", "1 A", "12 V"), {}), (("10 kohm", "10 nF", "abc", "12 V"), {}),
    (("10 V", "10 nF", "1 V", "12 V"), {}),
])
def test_entradas_malas_del_integrador_se_rechazan_con_motivo(args, kw):
    with pytest.raises(EntradaInvalida):
        calc_integrador(*args, **kw)


# -- derivador ---------------------------------------------------------------

def _motor_derivador_seno(r, c, va, f, tstop: D, h: D, metodo: str = "BE"):
    ckt = Circuit("der")
    ckt.add(Component("V1", "V", q("0 V"), {"+": "in", "-": "0"},
                      {"wave": {"type": "sine", "vo": q("0 V"), "va": q(va), "freq": D(f), "td": D(0)}}))
    ckt.add(Component("C1", "C", q(c), {"1": "in", "2": "n"}, {"ic": q("0 V")}))
    ckt.add(Component("R1", "R", q(r), {"1": "n", "2": "out"}))
    ckt.add(Component("O1", "O", None, {"+": "0", "-": "n", "o": "out"}))
    cfg = TransientConfig(metodo, tstop, h, h, h, D("1e-3"), D("1e-6"), False)
    res = solve_transient(ckt, cfg)
    assert res.status == TransientStatus.COMPLETED, res.diagnostics
    return res


def test_derivador_senoidal_contra_el_motor_con_regla_trapezoidal():
    # TR de 2.º orden: el error en un lazo C–fuente es ~(ωh)²/6 (1,6·10⁻⁶ con
    # ωh = π·10⁻³), en todas las muestras, también las del arranque
    r = calc_derivador("10 kohm", "10 nF", "seno", "1 V", "12 V", f="1 kHz")
    pico = mp.mpf(str(r.valor["Vo_pico"]))
    res = _motor_derivador_seno("10 kohm", "10 nF", "1 V", "1000", D("0.001"), D("5e-7"), "TR")
    traj = res.node_trajectory("out")
    for k in range(1, len(traj)):
        esperado = -pico * mp.cos(2 * mp.pi * 1000 * mp.mpf(str(res.times[k])))
        assert abs(mp.mpf(str(traj[k])) - esperado) <= mp.mpf("3e-6") * pico, k


def test_derivador_senoidal_pico_ganancia_y_fase_contra_el_motor():
    # R = 10 kΩ, C = 10 nF, Va = 1 V, f = 1 kHz ⇒ |H| = 2π·f·R·C = 0,6283
    r = calc_derivador("10 kohm", "10 nF", "seno", "1 V", "12 V", f="1 kHz")
    assert r.sello.ok
    assert _rel(r.valor["Vo_pico"], 2 * mp.pi * 1000 * mp.mpf("1e-4"), mp.mpf("1e-25"))
    assert r.valor["fase"] == D(-90) and r.valor["saturada"] is False
    h = D("5e-7")
    res = _motor_derivador_seno("10 kohm", "10 nF", "1 V", "1000", D("0.001"), h)
    pico = float(r.valor["Vo_pico"])
    traj = res.node_trajectory("out")
    for k in (200, 500, 700, 1000, 1500, 1800):          # fuera del arranque
        t = float(res.times[k])
        esperado = -pico * float(mp.cos(2 * mp.pi * 1000 * mp.mpf(t)))
        assert abs(float(traj[k]) - esperado) <= 4e-3 * pico, (k, float(traj[k]), esperado)


@pytest.mark.parametrize("f", ["100 Hz", "1 kHz", "10 kHz", "100 kHz"])
def test_la_ganancia_del_derivador_es_proporcional_a_la_frecuencia(f):
    r = calc_derivador("10 kohm", "10 nF", "seno", "0.1 V", "12 V", f=f)
    w = 2 * mp.pi * mp.mpf(f.split()[0]) * {"Hz": 1, "kHz": 1000}[f.split()[1]]
    assert _rel(r.valor["ganancia"], w * mp.mpf("1e-4"), mp.mpf("1e-25"))
    assert r.sello.ok


def test_el_derivador_satura_cuando_el_pico_pasa_el_carril():
    sin_sat = calc_derivador("10 kohm", "10 nF", "seno", "1 V", "12 V", f="1 kHz")
    con_sat = calc_derivador("10 kohm", "10 nF", "seno", "1 V", "0.5 V", f="1 kHz")
    assert not sin_sat.valor["saturada"] and sin_sat.valor["Vo_pico_real"] == sin_sat.valor["Vo_pico"]
    assert con_sat.valor["saturada"] and con_sat.valor["Vo_pico_real"] == D("0.5")
    # justo a cada lado del pico (0,6283 V)
    assert calc_derivador("10 kohm", "10 nF", "seno", "1 V", "0.62 V", f="1 kHz").valor["saturada"]
    assert not calc_derivador("10 kohm", "10 nF", "seno", "1 V", "0.63 V", f="1 kHz").valor["saturada"]


def test_derivador_con_rampa_da_una_constante_menos_rc_por_la_pendiente():
    r = calc_derivador("10 kohm", "10 nF", "rampa", "1 V", "12 V", t_rampa="1 ms")
    assert r.sello.ok and r.valor["Vo_pico"] == D("0.1")        # RC·(1 V/1 ms) = 1e-4·1e3
    ckt = Circuit("der-rampa")
    ckt.add(Component("V1", "V", q("0 V"), {"+": "in", "-": "0"},
                      {"wave": {"type": "pulse", "v1": q("0 V"), "v2": q("1 V"), "td": D(0),
                                "tr": D("0.001"), "tf": D("0.001"), "width": D("0.005"),
                                "period": D("0.02")}}))
    ckt.add(Component("C1", "C", q("10 nF"), {"1": "in", "2": "n"}, {"ic": q("0 V")}))
    ckt.add(Component("R1", "R", q("10 kohm"), {"1": "n", "2": "out"}))
    ckt.add(Component("O1", "O", None, {"+": "0", "-": "n", "o": "out"}))
    h = D("1e-5")
    res = solve_transient(ckt, TransientConfig("BE", D("0.0009"), h, h, h, D("1e-3"), D("1e-6"), False))
    assert res.status == TransientStatus.COMPLETED
    traj = res.node_trajectory("out")
    for k in (10, 30, 50, 80):
        assert abs(traj[k] - D("-0.1")) <= D("1e-4"), (k, traj[k])


@pytest.mark.parametrize("args,kw", [
    (("10 kohm", "10 nF", "triangular", "1 V", "12 V"), {"f": "1 kHz"}),
    (("10 kohm", "10 nF", "seno", "1 V", "12 V"), {}),
    (("10 kohm", "10 nF", "rampa", "1 V", "12 V"), {}),
    (("10 kohm", "10 nF", "seno", "0 V", "12 V"), {"f": "1 kHz"}),
    (("10 kohm", "10 nF", "seno", "1 V", "0 V"), {"f": "1 kHz"}),
    (("10 kohm", "10 nF", "seno", "1 V", "12 V"), {"f": "0 Hz"}),
    (("0 ohm", "10 nF", "seno", "1 V", "12 V"), {"f": "1 kHz"}),
    (("10 kohm", "10 nF", "rampa", "1 V", "12 V"), {"t_rampa": "0 s"}),
])
def test_entradas_malas_del_derivador_se_rechazan(args, kw):
    with pytest.raises(EntradaInvalida):
        calc_derivador(*args, **kw)
