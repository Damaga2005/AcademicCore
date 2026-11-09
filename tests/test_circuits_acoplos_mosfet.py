# SPDX-License-Identifier: MIT
"""L4 (2026-11-09): un MOSFET con bobinas acopladas en DC y en alterna (pequeña señal).

Hasta ahora solo el BJT con acoplos tenía prueba; el MOSFET va por el mismo camino
(equivalente por modos + Newton de CI-9 + pequeña señal) y no se había probado.

Red: V1 = 12 V (vdd), L1 = 1 mH de vdd a d, NMOS (Kp = 2 mA/V², Vto = 1 V, λ = 0,
γ = 0) con la puerta a V2 = 3 V (+ 1 mV de alterna) y fuente y sustrato a masa;
secundario L2 = 10 mH de o a masa con R2 = 1 kΩ; M = 2 mH.

Oráculo **a mano** (no usa el motor):

* DC: L1 es un corto, v_d = 12 V ≥ V_ov = 2 V (saturación) e I_D = Kp/2·V_ov² = 4 mA;
* AC: g_m = Kp·V_ov = 4 mS e i_d = g_m·v_g entra por el drenador, así que
  i1 = g_m·v_g; el secundario: −R·i2 = jωL2·i2 + jωM·i1 → i2 = −jωM·i1/(R + jωL2),
  v_o = −R·i2 y v_d = −(jωL1·i1 + jωM·i2) (vdd es masa en alterna).

Desde el 2026-11-09 también:

* el **JFET** N (Idss = 4 mA, Vp = 2 V, λ = 0) con la puerta a −1 V en la misma red:
  I_D = Idss·(1 + V_GS/Vp)² = 1 mA y g_m = 2·Idss/Vp·(1 + V_GS/Vp) = 2 mS, mismas
  mallas a mano;
* el **transitorio del MOSFET con acoplos** (`solve_transient_acoplado`, numérico):
  con v_G = 3 + 0,5·sin(ωt) el NMOS sigue en saturación y, con λ = 0, i1(t) = i_D(t)
  = Kp/2·(2 + 0,5·sin ωt)² **exacta** (no depende de v_d); el secundario cumple
  L2·i2' + R·i2 = −M·i1' con i2(0) = 0, integrada con `mpmath.odefun` (Taylor, otro
  integrador), y v_o = −R·i2.

* el transitorio del JFET con acoplos, igual (i1 = Idss·(1 + v_GS/Vp)² exacta).

* desde la sexta tanda, **λ ≠ 0** en el transitorio del MOSFET y del JFET con
  acoplos: la corriente ya no es exacta (depende de v_d) y el oráculo es la EDO de
  las mallas integrada con Radau de scipy (otro integrador, float, rtol 10⁻¹¹).

No cubre: λ ≠ 0 fuera de saturación (tríodo) en el transitorio con acoplos.
"""

from __future__ import annotations

from decimal import Decimal as D
from fractions import Fraction as F

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import acoplos as A
from academic_core.domain.circuits.units import Quantity, Unit, parse_quantity as q

mp = pytest.importorskip("mpmath")

KP_DIM, LAM_DIM, DIMLESS = (-2, -4, 6, 3, 0, 0, 0), (-1, -2, 3, 1, 0, 0, 0), (0,) * 7
MUT = [("L1", "L2", F(2, 1000))]


def red(ac=None):
    c = Circuit("mk")
    c.add(Component("V1", "V", q("12 V"), {"+": "vdd", "-": "0"}))
    c.add(Component("V2", "V", q("3 V"), {"+": "g", "-": "0"}, ac or {}))
    c.add(Component("M1", "M", None, {"D": "d", "G": "g", "S": "0", "B": "0"}, {
        "polarity": "NMOS", "Kp": Quantity(D("0.002"), Unit("A/V2", "A", "", KP_DIM, D(1))),
        "Vto": q("1 V"), "Lambda": Quantity(D(0), Unit("1/V", "V", "", LAM_DIM, D(1))),
        "Phi": q("0.6 V"), "Gamma": Quantity(D(0), Unit("1", "1", "", DIMLESS, D(1)))}))
    c.add(Component("L1", "L", q("1 mH"), {"1": "vdd", "2": "d"}))
    c.add(Component("L2", "L", q("10 mH"), {"1": "o", "2": "0"}))
    c.add(Component("R2", "R", q("1 kohm"), {"1": "o", "2": "0"}))
    return c


def test_mosfet_con_acoplo_en_dc_a_mano():
    dc = A.solve_dc_acoplada(red(), MUT)
    assert dc.tension("d") == 12 and dc.tension("o") == 0
    i1 = dc.corriente("L1")
    assert abs(D(str(i1)) - D("0.004")) < D("1e-14"), i1      # Newton de CI-9: ~10⁻¹⁶ relativo


@pytest.mark.parametrize("w", [F(1000), F(100000), F(3, 7)])
def test_mosfet_con_acoplo_en_alterna_a_mano(w):
    with mp.workdps(40):
        om, j = mp.mpf(w.numerator) / w.denominator, mp.mpc(0, 1)
        l1, l2, m, r = mp.mpf("1e-3"), mp.mpf("1e-2"), mp.mpf("2e-3"), mp.mpf(1000)
        vg = mp.mpf("0.001")
        i1 = mp.mpf("0.004") * vg
        i2 = -j * om * m * i1 / (r + j * om * l2)
        esperado = {"o": -r * i2, "d": -(j * om * l1 * i1 + j * om * m * i2), "g": vg}
        o = A.solve_rps_acoplada(red({"ac_mag": q("1 mV")}), w, MUT)
        for nudo, ref in esperado.items():
            z = o.tensiones[nudo]
            got = mp.mpc(str(z.re), str(z.im))
            assert abs(got - ref) < mp.mpf("1e-14") * max(abs(ref), mp.mpf("1e-30")), (nudo, got, ref)
        z = o.corrientes["L2"]
        assert abs(mp.mpc(str(z.re), str(z.im)) - i2) < mp.mpf("1e-14") * abs(i2)
        assert not o.exacto


def red_jfet(ac=None):
    c = red(ac)
    c2 = Circuit("jk")
    for comp in c.components:
        if comp.ref == "M1":
            comp = Component("J1", "J", None, {"D": "d", "G": "g", "S": "0"}, {
                "polarity": "NCHAN", "Idss": q("4 mA"), "Vp": q("2 V"),
                "Lambda": Quantity(D(0), Unit("1/V", "V", "", LAM_DIM, D(1)))})
        elif comp.ref == "V2":
            comp = Component("V2", "V", q("-1 V"), {"+": "g", "-": "0"}, ac or {})
        c2.add(comp)
    return c2


def test_jfet_con_acoplo_en_dc_a_mano():
    dc = A.solve_dc_acoplada(red_jfet(), MUT)
    assert dc.tension("d") == 12 and dc.tension("o") == 0
    assert abs(D(str(dc.corriente("L1"))) - D("0.001")) < D("1e-14")


@pytest.mark.parametrize("w", [F(1000), F(100000)])
def test_jfet_con_acoplo_en_alterna_a_mano(w):
    with mp.workdps(40):
        om, j = mp.mpf(w.numerator) / w.denominator, mp.mpc(0, 1)
        l1, l2, m, r = mp.mpf("1e-3"), mp.mpf("1e-2"), mp.mpf("2e-3"), mp.mpf(1000)
        i1 = mp.mpf("0.002") * mp.mpf("0.001")
        i2 = -j * om * m * i1 / (r + j * om * l2)
        esperado = {"o": -r * i2, "d": -(j * om * l1 * i1 + j * om * m * i2)}
        o = A.solve_rps_acoplada(red_jfet({"ac_mag": q("1 mV")}), w, MUT)
        for nudo, ref in esperado.items():
            z = o.tensiones[nudo]
            got = mp.mpc(str(z.re), str(z.im))
            assert abs(got - ref) < mp.mpf("1e-14") * abs(ref), (nudo, got, ref)


def test_mosfet_con_acoplo_en_transitorio_contra_odefun():
    from academic_core.domain.circuits.mna.transient import TransientConfig
    onda = {"type": "sine", "vo": q("3 V"), "va": q("0.5 V"), "freq": D(1000), "td": D(0)}
    # 0,2 ms (un quinto de periodo, la subida de v_G entera): ~45 s en esta máquina
    cfg = TransientConfig(method="TR", tstop=D("0.0002"), h_init=D("1e-8"), h_min=D("1e-14"),
                          h_max=D("2e-6"), reltol=D("1e-6"), abstol=D("1e-10"))
    s = A.solve_transient_acoplado(red({"wave": onda}), MUT, cfg)
    ts = [mp.mpf(str(t)) for t in s.tiempos]
    vo, i1s = s.tension("o"), s.corriente("L1")
    with mp.workdps(20):
        om = 2 * mp.pi * 1000
        l2, m, r = mp.mpf("1e-2"), mp.mpf("2e-3"), mp.mpf(1000)

        def i_d(t):
            return mp.mpf("0.001") * (2 + mp.mpf("0.5") * mp.sin(om * t)) ** 2

        def i_d_p(t):
            return mp.mpf("0.001") * om * mp.cos(om * t) * (2 + mp.mpf("0.5") * mp.sin(om * t))
        i2 = mp.odefun(lambda t, y: (-r * y - m * i_d_p(t)) / l2, 0, mp.mpf(0))
        pico_v = r * m * mp.mpf("0.001") * om * mp.mpf("2.5") / r      # ~ M·max|i1'|
        for k in range(10, len(ts), max(1, len(ts) // 40)):
            t = ts[k]
            # i1 = i_D(v_G(t)) sale del Newton de cada paso: medido ~10⁻¹⁸ A
            assert abs(mp.mpf(str(i1s[k])) - i_d(t)) < mp.mpf("1e-12"), (t, i1s[k], i_d(t))
            ref = -r * i2(t)
            # TR con reltol 10⁻⁶: medido 9,5·10⁻⁹ V (3·10⁻⁷ del pico)
            assert abs(mp.mpf(str(vo[k])) - ref) < mp.mpf("1e-5") * pico_v, (t, vo[k], ref)
    # el NMOS no sale de saturación: v_d ≥ V_ov = 2,5 V en todo el recorrido
    assert min(s.tension("d")) > D("2.5")


def test_jfet_con_acoplo_en_transitorio_contra_odefun():
    """JFET N con v_G = −1 + 0,25·sin(ωt): saturación (v_d ≫ v_GS + Vp) e
    i1 = Idss·(1 + v_GS/Vp)² exacta con λ = 0; secundario por `mpmath.odefun`."""
    from academic_core.domain.circuits.mna.transient import TransientConfig
    onda = {"type": "sine", "vo": q("-1 V"), "va": q("0.25 V"), "freq": D(1000), "td": D(0)}
    cfg = TransientConfig(method="TR", tstop=D("0.0001"), h_init=D("1e-8"), h_min=D("1e-14"),
                          h_max=D("2e-6"), reltol=D("1e-6"), abstol=D("1e-10"))
    s = A.solve_transient_acoplado(red_jfet({"wave": onda}), MUT, cfg)
    ts = [mp.mpf(str(t)) for t in s.tiempos]
    vo, i1s = s.tension("o"), s.corriente("L1")
    with mp.workdps(20):
        om = 2 * mp.pi * 1000
        l2, m, r = mp.mpf("1e-2"), mp.mpf("2e-3"), mp.mpf(1000)

        def vgs(t):
            return -1 + mp.mpf("0.25") * mp.sin(om * t)

        def i_d(t):
            return mp.mpf("0.004") * (1 + vgs(t) / 2) ** 2

        def i_d_p(t):
            return mp.mpf("0.004") * (1 + vgs(t) / 2) * mp.mpf("0.25") * om * mp.cos(om * t)
        i2 = mp.odefun(lambda t, y: (-r * y - m * i_d_p(t)) / l2, 0, mp.mpf(0))
        pico_v = m * mp.mpf("0.004") * mp.mpf("0.625") * mp.mpf("0.25") * om
        for k in range(10, len(ts), max(1, len(ts) // 30)):
            t = ts[k]
            assert abs(mp.mpf(str(i1s[k])) - i_d(t)) < mp.mpf("1e-12"), (t, i1s[k], i_d(t))
            assert abs(mp.mpf(str(vo[k])) + r * i2(t)) < mp.mpf("1e-5") * pico_v, (t, vo[k])
    assert min(s.tension("d")) > D("1.25")


# --- sexta tanda (2026-11-09): λ ≠ 0 en el transitorio con acoplos ------------
# Con λ > 0 en saturación i1 = k(t)·(1 + λ·v_DS), así que v_DS = (i1/k(t) − 1)/λ y
# las dos mallas (vdd es fija) dan una EDO en (i1, i2):
#   L1·i1' + M·i2' = V_DD − v_DS(i1, t),   M·i1' + L2·i2' = −R·i2,
# resuelta por `scipy.integrate.solve_ivp` (Radau, implícito de orden 5, rtol 10⁻¹¹:
# la EDO es rígida, τ ≈ 5·10⁻⁸ s), otro integrador que el TR del motor. Estado
# inicial: el punto de trabajo (L1 en corto, v_DS = 12 V, i2 = 0).

def _con_lambda(c, lam):
    for comp in c.components:
        if comp.type.upper() in ("M", "J"):
            comp.parameters["Lambda"] = Quantity(D(lam), Unit("1/V", "V", "", LAM_DIM, D(1)))
    return c


@pytest.mark.parametrize("dispositivo", ["M", "J"])
def test_transitorio_con_acoplo_y_lambda_contra_radau(dispositivo):
    np = pytest.importorskip("numpy")
    integ = pytest.importorskip("scipy.integrate")
    from academic_core.domain.circuits.mna.transient import TransientConfig
    lam = 0.02
    if dispositivo == "M":
        onda = {"type": "sine", "vo": q("3 V"), "va": q("0.5 V"), "freq": D(1000), "td": D(0)}
        c = _con_lambda(red({"wave": onda}), "0.02")

        def k(t):                                   # Kp/2·v_ov², v_ov = 2 + 0,5·sin ωt
            return 1e-3 * (2 + 0.5 * np.sin(2 * np.pi * 1000 * t)) ** 2
    else:
        onda = {"type": "sine", "vo": q("-1 V"), "va": q("0.25 V"), "freq": D(1000), "td": D(0)}
        c = _con_lambda(red_jfet({"wave": onda}), "0.02")

        def k(t):                                   # Idss·(1 + v_GS/Vp)²
            return 4e-3 * (1 + (-1 + 0.25 * np.sin(2 * np.pi * 1000 * t)) / 2) ** 2
    cfg = TransientConfig(method="TR", tstop=D("0.0001"), h_init=D("1e-8"), h_min=D("1e-14"),
                          h_max=D("2e-6"), reltol=D("1e-6"), abstol=D("1e-10"))
    s = A.solve_transient_acoplado(c, MUT, cfg)
    l1, l2, m, r, vdd = 1e-3, 1e-2, 2e-3, 1e3, 12.0
    det = l1 * l2 - m * m

    def f(t, y):
        i1, i2 = y
        e = vdd - (i1 / k(t) - 1) / lam
        return [(l2 * e + m * r * i2) / det, (-l1 * r * i2 - m * e) / det]
    ts = np.array([float(t) for t in s.tiempos])
    ref = integ.solve_ivp(f, (0.0, ts[-1]), [k(0.0) * (1 + 12 * lam), 0.0], method="Radau",
                          rtol=1e-11, atol=1e-15, t_eval=ts)
    assert ref.success
    i1 = np.array([float(x) for x in s.corriente("L1")])
    vo = np.array([float(x) for x in s.tension("o")])
    vd = np.array([float(x) for x in s.tension("d")])
    pico = np.max(np.abs(vo))
    # medido (MOSFET): i1 4,8·10⁻¹¹ A, v_o 3·10⁻⁷ del pico, v_d 6·10⁻⁷ V
    assert np.max(np.abs(i1 - ref.y[0])) < 1e-9
    assert np.max(np.abs(vo + r * ref.y[1])) < 3e-6 * pico
    assert np.max(np.abs(vd - (ref.y[0] / k(ts) - 1) / lam)) < 1e-5
    # λ cuenta: i1 se aparta de k(t) (el valor con λ = 0) en ≈ 12·λ·k
    assert np.min(np.abs(i1 - k(ts)) / k(ts)) > 0.2
    # sigue en saturación
    assert vd.min() > 2.5


# λ ≠ 0 en **tríodo** con acoplos: RD = 5 kΩ (MOSFET) o 15 kΩ (JFET) entre L1 y el
# drenador baja v_DS por debajo de v_ov (MOSFET, ≈ 0,7 V < 1,5 V) o de v_GS + Vp
# (JFET, ≈ 0,5 V < 0,875 V). i_D(v_DS) es creciente en tríodo, así que v_DS sale de
# i1 por `brentq` en cada evaluación de la EDO
#   L1·i1' + M·i2' = V_DD − RD·i1 − v_DS(i1, t),   M·i1' + L2·i2' = −R·i2,
# integrada con Radau; estado inicial: el punto de trabajo con L1 en corto.

def _con_rd(c, rd):
    c2 = Circuit(c.name + "_rd")
    for comp in c.components:
        if comp.ref == "L1":
            comp = Component("L1", "L", comp.value, {"1": "vdd", "2": "x"})
            c2.add(comp)
            c2.add(Component("R9", "R", q(f"{rd} ohm"), {"1": "x", "2": "d"}))
            continue
        c2.add(comp)
    return c2


@pytest.mark.parametrize("dispositivo", ["M", "J"])
def test_transitorio_con_acoplo_y_lambda_en_triodo_contra_radau(dispositivo):
    np = pytest.importorskip("numpy")
    integ = pytest.importorskip("scipy.integrate")
    opt = pytest.importorskip("scipy.optimize")
    from academic_core.domain.circuits.mna.transient import TransientConfig
    lam, om = 0.02, 2 * np.pi * 1000
    if dispositivo == "M":
        onda = {"type": "sine", "vo": q("3 V"), "va": q("0.5 V"), "freq": D(1000), "td": D(0)}
        rd = 5000.0
        c = _con_rd(_con_lambda(red({"wave": onda}), "0.02"), 5000)

        def borde(t):                                       # v_ov
            return 2 + 0.5 * np.sin(om * t)

        def i_d(vds, t):
            v = borde(t)
            return 2e-3 * (v * vds - vds * vds / 2) * (1 + lam * vds)
    else:
        onda = {"type": "sine", "vo": q("-1 V"), "va": q("0.25 V"), "freq": D(1000), "td": D(0)}
        rd = 15000.0
        c = _con_rd(_con_lambda(red_jfet({"wave": onda}), "0.02"), 15000)

        def borde(t):                                       # v_GS + Vp
            return 1 + 0.25 * np.sin(om * t)

        def i_d(vds, t):
            a, b = borde(t) / 2, vds / 2
            return 4e-3 * (2 * a * b - b * b) * (1 + lam * vds)
    cfg = TransientConfig(method="TR", tstop=D("0.0001"), h_init=D("1e-8"), h_min=D("1e-14"),
                          h_max=D("2e-6"), reltol=D("1e-6"), abstol=D("1e-10"))
    s = A.solve_transient_acoplado(c, MUT, cfg)
    l1, l2, m, r, vdd = 1e-3, 1e-2, 2e-3, 1e3, 12.0
    det = l1 * l2 - m * m

    def vds_de(i1, t):
        return opt.brentq(lambda v: i_d(v, t) - i1, 0.0, borde(t), xtol=1e-15, rtol=1e-14)

    def f(t, y):
        i1, i2 = y
        e = vdd - rd * i1 - vds_de(i1, t)
        return [(l2 * e + m * r * i2) / det, (-l1 * r * i2 - m * e) / det]
    v0 = opt.brentq(lambda v: i_d(v, 0.0) - (vdd - v) / rd, 0.0, borde(0.0), xtol=1e-15)
    ts = np.array([float(t) for t in s.tiempos])
    ref = integ.solve_ivp(f, (0.0, ts[-1]), [(vdd - v0) / rd, 0.0], method="Radau",
                          rtol=1e-11, atol=1e-15, t_eval=ts)
    assert ref.success
    i1 = np.array([float(x) for x in s.corriente("L1")])
    vo = np.array([float(x) for x in s.tension("o")])
    vd = np.array([float(x) for x in s.tension("d")])
    vd_ref = np.array([vds_de(a, t) for a, t in zip(ref.y[0], ts)])
    pico = np.max(np.abs(vo))
    assert np.max(np.abs(i1 - ref.y[0])) < 1e-9
    # en tríodo v_o es pequeña (pico 1,6·10⁻⁴–4,9·10⁻⁴ V): la cota es absoluta, la del
    # TR con reltol 10⁻⁶ en saturación (≈ 10⁻⁸ V); medido 6,8·10⁻⁹ (M) y 6,3·10⁻⁹ V (J)
    assert np.max(np.abs(vo + r * ref.y[1])) < 3e-8 and pico > 1e-4
    assert np.max(np.abs(vd - vd_ref)) < 1e-5
    assert np.all(vd < np.array([borde(t) for t in ts]))       # en tríodo todo el rato
    # λ cuenta: con λ = 0 el v_DS del mismo i1 sería otro (≈ λ·v_DS relativo en i_D)
    sin_l = np.array([opt.brentq(lambda v: i_d(v, t) / (1 + lam * v) - a, 0.0, borde(t))
                      for a, t in zip(ref.y[0], ts)])
    assert np.min(np.abs(sin_l - vd_ref)) > 1e-4
