# SPDX-License-Identifier: MIT
"""CI-PW-21: modelo de Thévenin R0 + R1‖C1 de la batería y ecuación de Nernst.

Oráculos independientes del módulo:

* **Nernst**: constantes CODATA/SI escritas aparte en ``mpmath`` (``R = N_A·k_B``, ``F = N_A·e``),
  la forma en base 10 y la metamórfica «×10 en Q ⇒ −RT·ln10/(nF)»; el valor de 59,16 mV/n a
  25 °C de los libros de texto como comprobación de orden de magnitud (no como solución oficial).
* **Thévenin**: (1) solución cerrada por tramos re-escrita en ``mpmath`` desde la EDO;
  (2) ``scipy.integrate.solve_ivp`` (Radau, rtol 1e-11) del sistema [SOC, V_RC] con V_oc no lineal
  (Nernst) — integra la EDO sin usar la exponencial cerrada; (3) el **motor transitorio MNA de
  producción** con V_oc lineal representada como condensador ``C_b = 3600·Q/(V_lleno − V_vacío)``
  cargado a ``(V_lleno − V_vacío)·SOC₀`` en serie con una fuente ``V_vacío``, encadenando los tramos
  con el estado final que da el propio motor.

Alcance: corriente constante a tramos, parámetros constantes, sin histéresis ni autodescarga ni
dependencia de T de R0/R1/C1. El mínimo de tensión dentro de un tramo se obtiene por muestreo
(64 puntos + extremos) y se declara como tal.
"""

from __future__ import annotations

from decimal import Decimal, localcontext

import mpmath as mp
import pytest
from scipy.integrate import solve_ivp

from academic_core.domain.circuits.circuits.contrato import VERIFICADO, EntradaInvalida
from academic_core.domain.circuits.circuits.tecnologia import calc_bateria_thevenin, calc_nernst

mp.mp.dps = 40
NA, KB, QE = mp.mpf("6.02214076e23"), mp.mpf("1.380649e-23"), mp.mpf("1.602176634e-19")
R_, F_ = NA * KB, NA * QE


def ok(r):
    assert r.sello.veredicto == VERIFICADO, r.sello.detalle


def m(x):
    return mp.mpf(str(x))


# --------------------------------------------------------------------------- Nernst
@pytest.mark.parametrize("e0,n,t,q", [("1.10", 2, "298.15", "0.01"), ("0.34", 2, "310", "25"),
                                      ("-0.76", 2, "273.15", "1"), ("1.229", 4, "353", "1e-6"),
                                      ("2.05", 2, "298.15", "1e12")])
def test_nernst_contra_mpmath(e0, n, t, q):
    r = calc_nernst(f"{e0} V", str(n), f"{t} K", q=q)
    ok(r)
    esperado = m(e0) - R_ * m(t) / (n * F_) * mp.log10(m(q)) * mp.log(10)
    assert abs(m(r.valor["E"]) - esperado) < mp.mpf("1e-35")


def test_nernst_pendiente_25C_y_metamorfica():
    r = calc_nernst("0 V", "1", "298.15 K", q="1")
    assert float(r.valor["pendiente_decada"]) == pytest.approx(0.05916, abs=5e-6)   # 59,16 mV a 25 °C
    a = calc_nernst("0.5 V", "3", "300 K", q="0.37")
    b = calc_nernst("0.5 V", "3", "300 K", q="3.7")
    assert abs(m(a.valor["E"]) - m(b.valor["E"]) - R_ * 300 * mp.log(10) / (3 * F_)) < mp.mpf("1e-35")
    assert r.valor["E"] == 0                                                  # Q = 1 ⇒ E = E°


def test_nernst_con_actividades():
    # Zn + Cu²⁺ → Zn²⁺ + Cu, Q = a(Zn²⁺)/a(Cu²⁺); y una con coeficientes 2: Q = a_p²/(a_r1·a_r2³)
    r = calc_nernst("1.10 V", "2", productos=[("0.1", "1")], reactivos=[("0.001", "1")])
    ok(r)
    assert abs(m(r.valor["Q"]) - 100) < mp.mpf("1e-40")
    r2 = calc_nernst("1.0 V", "6", "320 K", productos=[("0.2", "2")], reactivos=[("0.5", "1"), ("0.3", "3")])
    q2 = m("0.2") ** 2 / (m("0.5") * m("0.3") ** 3)
    assert abs(m(r2.valor["E"]) - (1 - R_ * 320 / (6 * F_) * mp.log(q2))) < mp.mpf("1e-35")


@pytest.mark.parametrize("kw", [dict(e0="1 V", n="0", q="1"), dict(e0="1 V", n="1.5", q="1"),
                                dict(e0="1 V", n="1", t="0 K", q="1"), dict(e0="1 V", n="1", q="0"),
                                dict(e0="1 V", n="1", q="-2"), dict(n="1", q="1"),
                                dict(e0="1 V", e0_catodo="1 V", e0_anodo="0 V", n="1"),
                                dict(e0_catodo="1 V", n="1"),
                                dict(e0="1 V", n="1", q="1", productos=[("1", "1")]),
                                dict(e0="1 V", n="1", productos=[("0", "1")]),
                                dict(e0="1 V", n="1", reactivos=[("1", "-1")])])
def test_nernst_entradas_invalidas(kw):
    with pytest.raises(EntradaInvalida):
        calc_nernst(**kw)


# --------------------------------------------------------------------------- Thévenin
def cerrada(q, r0, r1, c1, perfil, soc0, voc, vrc0=0):
    """Solución exacta re-escrita en mpmath: devuelve [(SOC, V_RC, V_inicio, V_fin)] por tramo."""
    tau, qc = m(r1) * m(c1), 3600 * m(q)
    soc, vrc, out = m(soc0), m(vrc0), []
    for i, dt in perfil:
        i, dt = m(i), m(dt)
        v_ini = voc(soc) - i * m(r0) - vrc
        soc = soc - i * dt / qc
        vrc = i * m(r1) + (vrc - i * m(r1)) * mp.e ** (-dt / tau)
        out.append((soc, vrc, v_ini, voc(soc) - i * m(r0) - vrc))
    return out


CASOS_LIN = [
    ("2.5", "0.05", "0.03", "2000", [(5, 600), (0, 600), (10, 300)], "0.9", "4.2", "3.0", "0"),
    ("100", "0.008", "0.004", "50000", [(50, 1800), (-20, 900), (100, 60)], "0.7", "12.8", "11.5", "0.1"),
    ("1", "0", "0.1", "10", [(0.5, 1), (0.5, 100), (0, 5)], "1", "4.1", "3.3", "0"),
    ("40", "0.02", "0.01", "1e5", [(-10, 3600)], "0.2", "13.0", "11.8", "-0.05"),
]


@pytest.mark.parametrize("q,r0,r1,c1,perfil,soc0,v1,v0,vrc0", CASOS_LIN)
def test_thevenin_lineal_contra_cerrada_mpmath(q, r0, r1, c1, perfil, soc0, v1, v0, vrc0):
    r = calc_bateria_thevenin(q, f"{r0} ohm", f"{r1} ohm", f"{c1} F", perfil, soc0,
                              voc_lleno=f"{v1} V", voc_vacio=f"{v0} V", v_rc0=f"{vrc0} V")
    ok(r)
    voc = lambda s: m(v0) + (m(v1) - m(v0)) * s
    for tramo, (soc, vrc, vi, vf) in zip(r.valor["tramos"], cerrada(q, r0, r1, c1, perfil, soc0, voc, vrc0)):
        for k, ref in (("SOC", soc), ("V_RC", vrc), ("V_inicio", vi), ("V_fin", vf)):
            assert abs(m(tramo[k]) - ref) < mp.mpf("1e-30"), k


def test_thevenin_nernst_contra_solve_ivp():
    q, r0, r1, c1 = 3.0, 0.04, 0.02, 3000.0
    perfil = [(6, 400), (0, 300), (-3, 500), (9, 200)]
    e0, n, t, nc = 3.7, 1, 298.15, 4
    kt = float(R_) * t / (n * float(F_))
    r = calc_bateria_thevenin(str(q), f"{r0} ohm", f"{r1} ohm", f"{c1} F", perfil, "0.6",
                              e0=f"{e0} V", n=str(n), t=f"{t} K", celdas=str(nc))
    ok(r)
    soc, vrc = 0.6, 0.0
    for (i, dt), tramo in zip(perfil, r.valor["tramos"]):
        sol = solve_ivp(lambda _t, x: [-i / (3600 * q), i / c1 - x[1] / (r1 * c1)], (0, dt), [soc, vrc],
                        method="Radau", rtol=1e-11, atol=1e-14)
        soc, vrc = sol.y[0, -1], sol.y[1, -1]
        v = nc * (e0 + kt * mp.log(soc / (1 - soc))) - i * r0 - vrc
        assert float(tramo["SOC"]) == pytest.approx(soc, rel=1e-10)
        assert float(tramo["V_RC"]) == pytest.approx(vrc, rel=1e-8, abs=1e-11)
        assert float(tramo["V_fin"]) == pytest.approx(float(v), rel=1e-9)


def _motor_tramo(q, r0, r1, c1, v1, v0, i, dt, vcb, vrc):
    """Un tramo de corriente constante en el motor transitorio MNA; devuelve (V_Cb, V_RC, V_borne)."""
    from academic_core.domain.circuits.circuit import Circuit, Component
    from academic_core.domain.circuits.mna.transient import TransientConfig, TransientStatus, solve_transient
    from academic_core.domain.circuits.units import Quantity, parse_unit
    P = lambda x, u: Quantity(Decimal(str(x)), parse_unit(u))
    ci = Circuit("bateria-thevenin")
    cb = Decimal(3600) * Decimal(q) / (Decimal(v1) - Decimal(v0))
    ci.add(Component("V1", "V", P(v0, "V"), {"+": "a", "-": "0"}))
    ci.add(Component("C1", "C", Quantity(cb, parse_unit("F")), {"1": "b", "2": "a"}, {"ic": P(vcb, "V")}))
    if Decimal(r0) > 0:
        ci.add(Component("R1", "R", P(r0, "ohm"), {"1": "b", "2": "c"}))
    else:
        ci.add(Component("V2", "V", P(0, "V"), {"+": "b", "-": "c"}))
    ci.add(Component("R2", "R", P(r1, "ohm"), {"1": "c", "2": "d"}))
    ci.add(Component("C2", "C", P(c1, "F"), {"1": "c", "2": "d"}, {"ic": P(vrc, "V")}))
    ci.add(Component("I1", "I", P(i, "A"), {"+": "0", "-": "d"}))
    h = Decimal(str(dt)) / 400
    res = solve_transient(ci, TransientConfig(method="TR", tstop=Decimal(str(dt)), h_init=h, h_min=h, h_max=h,
                                              reltol=Decimal("1e-9"), abstol=Decimal("1e-12"), adaptive=False))
    assert res.status == TransientStatus.COMPLETED
    va, vb, vc, vd = (res.node_trajectory(x)[-1] for x in "abcd")
    return vb - va, vc - vd, vd


@pytest.mark.parametrize("caso", [CASOS_LIN[0], CASOS_LIN[1], CASOS_LIN[3]])
def test_thevenin_lineal_contra_motor_transitorio(caso):
    q, r0, r1, c1, perfil, soc0, v1, v0, vrc0 = caso
    r = calc_bateria_thevenin(q, f"{r0} ohm", f"{r1} ohm", f"{c1} F", perfil, soc0,
                              voc_lleno=f"{v1} V", voc_vacio=f"{v0} V", v_rc0=f"{vrc0} V")
    vcb = (Decimal(v1) - Decimal(v0)) * Decimal(soc0)
    vrc = Decimal(vrc0)
    for (i, dt), tramo in zip(perfil, r.valor["tramos"]):
        vcb, vrc, vd = _motor_tramo(q, r0, r1, c1, v1, v0, i, dt, vcb, vrc)
        # regla trapezoidal con 400 pasos por tramo: error O(h²) en V_RC; tolerancia 1e-5 relativa a I·R1
        esc = max(abs(Decimal(str(i))) * Decimal(r1), Decimal("1e-3"))
        assert abs(vrc - tramo["V_RC"]) <= Decimal("1e-5") * esc + Decimal("1e-9")
        assert abs(vd - tramo["V_fin"]) <= Decimal("1e-5") * esc + Decimal("1e-9")
        soc_motor = vcb / (Decimal(v1) - Decimal(v0))
        assert abs(soc_motor - tramo["SOC"]) <= Decimal("1e-12")


def test_thevenin_limites_e_invariantes():
    # τ pequeño (Δt = 5000 τ): V_RC alcanza I·R1 ⇒ V = V_oc − I(R0 + R1)
    r = calc_bateria_thevenin("10", "0.01 ohm", "0.02 ohm", "0.1 F", [(5, 10)], "0.5",
                              voc_lleno="4 V", voc_vacio="3 V")
    ok(r)
    with localcontext() as ctx:
        ctx.prec = 60
        soc = Decimal("0.5") - Decimal(50) / 36000
        assert abs(r.valor["Vterminal_final"] - (3 + soc - 5 * Decimal("0.03"))) < Decimal("1e-30")
    # corriente nula: solo relaja V_RC desde su valor inicial, SOC no cambia
    r = calc_bateria_thevenin("10", "0.01 ohm", "0.02 ohm", "100 F", [(0, 2)], "0.5",
                              voc_lleno="4 V", voc_vacio="3 V", v_rc0="0.2 V")
    assert r.valor["SOC_final"] == Decimal("0.5")
    assert abs(m(r.valor["V_RC_final"]) - m("0.2") * mp.e ** -1) < mp.mpf("1e-35")
    # caída instantánea en el escalón = I·R0
    t0 = r.valor["tramos"][0]
    r2 = calc_bateria_thevenin("10", "0.01 ohm", "0.02 ohm", "100 F", [(0, 2), (7, 1)], "0.5",
                               voc_lleno="4 V", voc_vacio="3 V", v_rc0="0.2 V")
    assert abs(t0["V_fin"] - r2.valor["tramos"][1]["V_inicio"] - 7 * Decimal("0.01")) < Decimal("1e-30")
    # el mínimo no puede superar a ninguno de los extremos
    assert r2.valor["Vterminal_min"] <= min(min(x["V_inicio"], x["V_fin"]) for x in r2.valor["tramos"])


def test_thevenin_rigido_regresion_falla_cerrado():
    """Regresión: con Δt = 5·10⁵ τ el RK4 de 400 pasos fijos divergía (V_RC ≈ −2,6e4401) y el sello
    decía DIFIERE; ahora el segundo camino se declara no concluyente y el sello no es VERIFICADO,
    mientras que el valor de la fórmula cerrada sigue siendo el exacto."""
    r = calc_bateria_thevenin("10", "0.01 ohm", "0.02 ohm", "1e-3 F", [(5, 10)], "0.5",
                              voc_lleno="4 V", voc_vacio="3 V")
    assert r.sello.veredicto != VERIFICADO and "SIN VERIFICAR" in r.sello.detalle
    with localcontext() as ctx:
        ctx.prec = 60
        soc = Decimal("0.5") - Decimal(50) / 36000
        assert abs(r.valor["Vterminal_final"] - (3 + soc - 5 * Decimal("0.03"))) < Decimal("1e-30")


def test_thevenin_fuera_de_rango_falla_cerrado():
    r = calc_bateria_thevenin("1", "0.01 ohm", "0.01 ohm", "100 F", [(10, 720)], "1",
                              voc_lleno="4 V", voc_vacio="3 V")
    assert r.sello.veredicto != VERIFICADO and "FUERA DE RANGO" in r.sello.detalle
    with pytest.raises(EntradaInvalida):                   # Nernst diverge en SOC = 0 o 1
        calc_bateria_thevenin("1", "0.01 ohm", "0.01 ohm", "100 F", [(1, 3600)], "1", e0="3.7 V")
    with pytest.raises(EntradaInvalida):
        calc_bateria_thevenin("1", "0.01 ohm", "0.01 ohm", "100 F", [(1, 3600)], "0.5", e0="3.7 V")


@pytest.mark.parametrize("kw", [
    dict(q="0", r0="0 ohm", r1="1 ohm", c1="1 F", perfil=[(1, 1)], voc_lleno="4 V", voc_vacio="3 V"),
    dict(q="1", r0="-1 ohm", r1="1 ohm", c1="1 F", perfil=[(1, 1)], voc_lleno="4 V", voc_vacio="3 V"),
    dict(q="1", r0="0 ohm", r1="0 ohm", c1="1 F", perfil=[(1, 1)], voc_lleno="4 V", voc_vacio="3 V"),
    dict(q="1", r0="0 ohm", r1="1 ohm", c1="0 F", perfil=[(1, 1)], voc_lleno="4 V", voc_vacio="3 V"),
    dict(q="1", r0="0 ohm", r1="1 ohm", c1="1 F", perfil=[], voc_lleno="4 V", voc_vacio="3 V"),
    dict(q="1", r0="0 ohm", r1="1 ohm", c1="1 F", perfil=[(1, 0)], voc_lleno="4 V", voc_vacio="3 V"),
    dict(q="1", r0="0 ohm", r1="1 ohm", c1="1 F", perfil=[(1, 1)], voc_lleno="3 V", voc_vacio="4 V"),
    dict(q="1", r0="0 ohm", r1="1 ohm", c1="1 F", perfil=[(1, 1)]),
    dict(q="1", r0="0 ohm", r1="1 ohm", c1="1 F", perfil=[(1, 1)], voc_lleno="4 V", voc_vacio="3 V", e0="3 V"),
    dict(q="1", r0="0 ohm", r1="1 ohm", c1="1 F", perfil=[(1, 1)], soc0="1.2", voc_lleno="4 V", voc_vacio="3 V"),
    dict(q="1", r0="0 ohm", r1="1 ohm", c1="1 F", perfil=[(1, 1)], soc0="0.5", e0="3 V", celdas="1.5"),
])
def test_thevenin_entradas_invalidas(kw):
    with pytest.raises(EntradaInvalida):
        calc_bateria_thevenin(**kw)
