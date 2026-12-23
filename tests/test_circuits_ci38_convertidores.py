# SPDX-License-Identifier: MIT
"""CI-38: convertidores de potencia (CI-PW-05/06/07/08/09/10/11/12/14).

Oráculos independientes de la producción: ``scipy.linalg.expm`` (régimen periódico por exponencial de
matriz en float), integración temporal directa con ``scipy.integrate.solve_ivp`` (con diodo ideal que
se corta), ``scipy.signal.ss2tf`` y los ejemplos numéricos del spec (§12.4).
"""
import math
from decimal import Decimal

import numpy as np
import pytest
from scipy import integrate, linalg, signal

from academic_core.domain.circuits.circuits import convertidores as cv
from academic_core.domain.circuits.circuits.contrato import VERIFICADO, EntradaInvalida

F = float


def v(r, k):
    x = r.valor[k]
    return F(x) if isinstance(x, Decimal) else x


def ok(r):
    assert r.sello.veredicto == VERIFICADO, r.sello.detalle


def mats(top, Vg, L, C, R, D, T, RL=0.0, Ron=0.0, VF=0.0):
    g = -1 / (R * C)
    if top == "buck":
        on = (np.array([[-(RL + Ron) / L, -1 / L], [1 / C, g]]), np.array([Vg / L, 0]))
        off = (np.array([[-RL / L, -1 / L], [1 / C, g]]), np.array([-VF / L, 0]))
    elif top == "boost":
        on = (np.array([[-(RL + Ron) / L, 0], [0, g]]), np.array([Vg / L, 0]))
        off = (np.array([[-RL / L, -1 / L], [1 / C, g]]), np.array([(Vg - VF) / L, 0]))
    else:
        on = (np.array([[-(RL + Ron) / L, 0], [0, g]]), np.array([Vg / L, 0]))
        off = (np.array([[-RL / L, -1 / L], [1 / C, g]]), np.array([-VF / L, 0]))
    return [(on[0], on[1], D * T), (off[0], off[1], (1 - D) * T)]


def paso(A, b, t):
    n = len(b)
    big = np.zeros((n + 1, n + 1)); big[:n, :n] = A; big[:n, n] = b
    E = linalg.expm(big * t)
    return E[:n, :n], E[:n, n]


def scipy_ccm(top, Vg, L, C, R, D, T, **kw):
    P, q = np.eye(2), np.zeros(2)
    for A, b, t in mats(top, Vg, L, C, R, D, T, **kw):
        Phi, gam = paso(A, b, t)
        P, q = Phi @ P, Phi @ q + gam
    x0 = np.linalg.solve(np.eye(2) - P, q)
    return x0


# --- Ejemplos del spec ---------------------------------------------------------------------
def test_buck_ejemplo_del_spec():
    r = cv.calc_dcdc("buck", "12 V", "100 kHz", "47 uH", "100 uF", "6 ohm", d="0.5")
    ok(r)
    assert v(r, "Vo") == pytest.approx(6.0) and v(r, "dIL") == pytest.approx(0.638, abs=1e-3)
    assert v(r, "IL") == pytest.approx(1.0)
    assert v(r, "IL") - v(r, "dIL") / 2 == pytest.approx(0.681, abs=1e-3)          # I_min
    assert v(r, "K") == pytest.approx(1.567, abs=1e-3) and v(r, "Kcrit") == pytest.approx(0.5)
    assert r.valor["modo"] == "CCM" and r.valor["modo_sim"] == "CCM"
    assert v(r, "dVC") == pytest.approx(v(r, "dIL") * 1e-5 / (8 * 100e-6), rel=1e-12)


def test_boost_ejemplo_del_spec():
    r = cv.calc_dcdc("boost", "5 V", "100 kHz", "47 uH", "100 uF", "12 ohm", vo="12 V")
    ok(r)
    assert v(r, "D") == pytest.approx(1 - 5 / 12, rel=1e-12) and v(r, "IL") == pytest.approx(2.4, rel=1e-12)
    assert v(r, "Kcrit") == pytest.approx(0.101, abs=1e-3)


def test_buckboost_cuk_sepic_relaciones():
    bb = cv.calc_dcdc("buckboost", "12 V", "100 kHz", "100 uH", "100 uF", "10 ohm", d="0.4")
    ok(bb)
    assert v(bb, "M") == pytest.approx(0.4 / 0.6, rel=1e-12)                       # |M| = D/(1−D)
    for top, vc1 in (("cuk", 12 + 8.0), ("sepic", 12.0)):
        r = cv.calc_dcdc(top, "12 V", "100 kHz", "200 uH", "220 uF", "10 ohm", d="0.4", l2="100 uH", c1="10 uF")
        ok(r)
        assert v(r, "M") == pytest.approx(0.4 / 0.6, rel=1e-12) and v(r, "Vo") == pytest.approx(8.0, rel=1e-12)
        assert v(r, "IL2") == pytest.approx(0.8, rel=1e-12) and v(r, "VC1") == pytest.approx(vc1, rel=1e-12)
        assert v(r, "IL") == pytest.approx(0.8 * 0.4 / 0.6, rel=1e-12)


# --- Contra scipy (expm en float) ------------------------------------------------------------
@pytest.mark.parametrize("top,Vg,L,C,R,D", [("buck", 12, 47e-6, 100e-6, 6, 0.5), ("boost", 5, 47e-6, 100e-6, 12, 0.5833),
                                            ("buckboost", 12, 100e-6, 100e-6, 10, 0.4)])
def test_ccm_contra_expm_de_scipy(top, Vg, L, C, R, D):
    r = cv.calc_dcdc(top, f"{Vg} V", "100 kHz", f"{L} H", f"{C} F", f"{R} ohm", d=str(D))
    ok(r)
    x0 = scipy_ccm(top, Vg, L, C, R, D, 1e-5)
    # tensión media: promedio de la trayectoria muestreada (independiente del método de producción)
    xs, x = [], x0.copy()
    for A, b, t in mats(top, Vg, L, C, R, D, 1e-5):
        Phi, gam = paso(A, b, t / 400)
        for _ in range(400):
            x = Phi @ x + gam; xs.append(x.copy())
    vc = np.array([p[1] for p in xs])
    assert v(r, "M_sim") * Vg == pytest.approx(vc.mean(), rel=2e-4)               # media discreta de 800 puntos
    assert v(r, "dVC_sim") == pytest.approx(vc.max() - vc.min(), rel=2e-2)


@pytest.mark.parametrize("top,Vg,L,C,R,D", [("buck", 12, 10e-6, 100e-6, 20, 0.5), ("boost", 5, 5e-6, 100e-6, 50, 0.5),
                                            ("buckboost", 12, 5e-6, 100e-6, 50, 0.4)])
def test_dcm_formulas_y_clasificacion(top, Vg, L, C, R, D):
    r = cv.calc_dcdc(top, f"{Vg} V", "100 kHz", f"{L} H", f"{C} F", f"{R} ohm", d=str(D))
    ok(r)
    assert r.valor["modo"] == "DCM" and r.valor["modo_sim"] == "DCM"
    K = 2 * L / (R * 1e-5)
    M = {"buck": 2 / (1 + math.sqrt(1 + 4 * K / D ** 2)), "boost": (1 + math.sqrt(1 + 4 * D ** 2 / K)) / 2,
         "buckboost": D / math.sqrt(K)}[top]
    assert v(r, "M") == pytest.approx(M, rel=1e-12)
    assert v(r, "M_sim") == pytest.approx(M, rel=2e-2)           # el rizado de v_C separa las dos; se acota
    assert v(r, "K") == pytest.approx(K, rel=1e-12) and v(r, "K") < v(r, "Kcrit")


def test_dcm_contra_integracion_temporal_directa():
    """Buck en DCM: solve_ivp con el diodo ideal (i_L no baja de 0) hasta el régimen permanente."""
    Vg, L, C, R, D, T = 12.0, 10e-6, 10e-6, 20.0, 0.5, 1e-5

    def f(t, y):
        iL, vC = y
        on = (t % T) < D * T
        if on:
            di = (Vg - vC) / L
        elif iL > 0:
            di = -vC / L
        else:
            di = 0.0
            iL = 0.0
        return [di, (iL - vC / R) / C]
    y = [0.0, 0.0]
    t0, vcs = 0.0, []
    for ciclo in range(160):
        sol = integrate.solve_ivp(f, (ciclo * T, (ciclo + 1) * T), y, method="RK45", rtol=1e-9, atol=1e-12,
                                  max_step=T / 400)
        y = [max(sol.y[0, -1], 0.0), sol.y[1, -1]]
        if ciclo >= 150:
            vcs.extend(sol.y[1])
    vo_ode = np.mean(vcs)
    r = cv.calc_dcdc("buck", "12 V", "100 kHz", "10 uH", "10 uF", "20 ohm", d="0.5")
    ok(r)
    assert v(r, "M_sim") * 12 == pytest.approx(vo_ode, rel=5e-3)
    assert r.valor["modo_sim"] == "DCM"


def test_boost_con_perdidas_contra_scipy():
    r = cv.calc_dcdc("boost", "5 V", "100 kHz", "47 uH", "100 uF", "12 ohm", d="0.583", rl="0.1 ohm",
                     ron="0.05 ohm", vf="0.4 V")
    ok(r)
    x0 = scipy_ccm("boost", 5, 47e-6, 100e-6, 12, 0.583, 1e-5, RL=0.1, Ron=0.05, VF=0.4)
    assert v(r, "M_sim") * 5 == pytest.approx(x0[1], rel=3e-3)                    # v_C inicial ≈ media (rizado)
    assert v(r, "M_sim") < v(r, "M")                                               # las pérdidas bajan M
    assert 0.5 < v(r, "eta_sim") < 1 and v(r, "eta_formula") == pytest.approx(v(r, "eta_sim"), rel=0.03)


def test_seleccion_de_componentes_y_dominio():
    r = cv.calc_dcdc("buck", "12 V", "100 kHz", "47 uH", "100 uF", "6 ohm", d="0.5", delta_il="0.4 A", delta_vc="5 mV")
    assert F(r.valor["seleccion"]["L_min"]) == pytest.approx((12 - 6) * 0.5 * 1e-5 / 0.4, rel=1e-12)
    assert F(r.valor["seleccion"]["C_min"]) == pytest.approx(F(r.valor["dIL"]) * 1e-5 / (8 * 5e-3), rel=1e-12)
    assert F(r.valor["seleccion"]["IC_rms_triangular"]) == pytest.approx(F(r.valor["dIL"]) / (2 * math.sqrt(3)), rel=1e-12)
    for malo in (dict(topologia="otro", d="0.5"), dict(topologia="buck"), dict(topologia="buck", d="0.5", vo="3 V"),
                 dict(topologia="buck", d="1.2"), dict(topologia="boost", vo="3 V"), dict(topologia="cuk", d="0.5"),
                 dict(topologia="buck", d="0.5", rl="-1 ohm"), dict(topologia="cuk", d="0.5", l2="1 uH", c1="1 uF", rl="1 ohm")):
        with pytest.raises(EntradaInvalida):
            cv.calc_dcdc(**{"vg": "12 V", "f": "100 kHz", "l": "47 uH", "c": "100 uF", "r": "6 ohm", **malo})


# --- PW-10 ---------------------------------------------------------------------------------
def test_regulador_lineal_spec():
    r = cv.calc_regulador_lineal("12 V", "5 V", "0.5 A")
    ok(r)
    assert v(r, "Pd") == pytest.approx(3.5) and v(r, "eta") == pytest.approx(5 / 12, rel=1e-12)       # 41,7 %
    t = cv.calc_regulador_lineal("12 V", "5 V", "0.5 A", "5 mA", "1 V", "50", "25", "125")
    ok(t)
    assert v(t, "Tj") == pytest.approx(25 + 50 * (3.5 + 0.06), rel=1e-12)
    assert v(t, "Io_max_termica") == pytest.approx(((125 - 25) / 50 - 12 * 5e-3) / 7, rel=1e-12)
    bajo = cv.calc_regulador_lineal("5.5 V", "5 V", "0.1 A", vdo="1 V")
    assert bajo.sello.veredicto != VERIFICADO and not bajo.valor["dropout_ok"]
    for malo in (("5 V", "5 V", "1 A"), ("3 V", "5 V", "1 A"), ("12 V", "5 V", "0 A"), ("12 V", "5 V", "1 A", "-1 A")):
        with pytest.raises(EntradaInvalida):
            cv.calc_regulador_lineal(*malo)


# --- PW-11 / PW-12 --------------------------------------------------------------------------
def test_flyback_ccm_y_dcm():
    a = 2.0
    ccm = cv.calc_aislado("flyback", "24 V", "1", "0.5", "0.5", "100 kHz", "100 uF", "10 ohm", lm="500 uH")
    ok(ccm)
    assert ccm.valor["modo"] == "CCM" and v(ccm, "Vo") == pytest.approx(24 * 0.5 * 0.5 / 0.5, rel=1e-12)
    assert v(ccm, "Vds_max") == pytest.approx(24 + v(ccm, "Vo") * a, rel=1e-12)
    dcm = cv.calc_aislado("flyback", "24 V", "1", "0.5", "0.4", "100 kHz", "100 uF", "10 ohm", lm="20 uH")
    ok(dcm)
    Vo = 24 * 0.4 * math.sqrt(10 * 1e-5 / (2 * 20e-6))
    assert dcm.valor["modo"] == "DCM" and v(dcm, "Vo") == pytest.approx(Vo, rel=1e-12)
    # balance de energía independiente: ½ L_m I_pk² f = V_o²/R
    assert 0.5 * 20e-6 * v(dcm, "Ipk") ** 2 * 1e5 == pytest.approx(v(dcm, "Vo") ** 2 / 10, rel=1e-12)
    # y contra scipy (flyback = buck-boost referido, con diodo ideal): v_C de la solución periódica
    assert v(dcm, "Vo_sim") == pytest.approx(Vo, rel=1e-2)


def test_forward_pushpull_y_puentes():
    fw = cv.calc_aislado("forward", "48 V", "4", "1", "0.4", "100 kHz", "100 uF", "1 ohm", l="22 uH", n3="4")
    ok(fw)
    assert v(fw, "Vo") == pytest.approx(48 / 4 * 0.4, rel=1e-9) and v(fw, "Dmax") == pytest.approx(0.5)
    with pytest.raises(EntradaInvalida):
        cv.calc_aislado("forward", "48 V", "4", "1", "0.6", "100 kHz", "100 uF", "1 ohm", l="22 uH", n3="4")
    pp = cv.calc_aislado("pushpull", "48 V", "4", "1", "0.4", "100 kHz", "100 uF", "1 ohm", l="22 uH", ae="100 mm2")
    ok(pp)
    assert v(pp, "Vo") == pytest.approx(2 * 0.4 * 48 / 4, rel=1e-9) and v(pp, "Vds_max") == pytest.approx(96)
    assert pp.valor["desequilibrio_flujo"] and v(pp, "dB") > 0
    hb = cv.calc_aislado("medio_puente", "48 V", "4", "1", "0.4", "100 kHz", "100 uF", "1 ohm", l="22 uH")
    assert v(hb, "Vo") == pytest.approx(0.4 * 48 / 4, rel=1e-9)
    assert v(cv.calc_aislado("puente", "48 V", "4", "1", "0.4", "100 kHz", "100 uF", "1 ohm", l="22 uH"), "Vo") == \
        pytest.approx(v(pp, "Vo"), rel=1e-9)


def test_aislado_dominio():
    base = ("48 V", "4", "1", "0.4", "100 kHz", "100 uF", "1 ohm")
    for top, kw in (("otro", {}), ("flyback", {}), ("forward", {"l": "1 uH"}), ("pushpull", {}),
                    ("pushpull", {"l": "22 uH"}), ("puente", {"l": "22 uH"})):
        args = list(base)
        if top in ("pushpull", "puente"):
            args[3] = "0.6" if kw else args[3]
        with pytest.raises(EntradaInvalida):
            cv.calc_aislado(top, *args, **kw)


# --- PW-14 ---------------------------------------------------------------------------------
def _ss(top, Vg, L, C, R, D):
    g = -1 / (R * C)
    A1 = np.array([[0, -1 / L], [1 / C, g]]) if top == "buck" else np.array([[0, 0], [0, g]])
    A2 = np.array([[0, -1 / L], [1 / C, g]])
    b1, b2 = np.array([Vg / L, 0]), (np.array([0, 0]) if top != "boost" else np.array([Vg / L, 0]))
    A, B = D * A1 + (1 - D) * A2, D * b1 + (1 - D) * b2
    X = -np.linalg.solve(A, B)
    Bd = (A1 - A2) @ X + (b1 - b2)
    return A, Bd, X


@pytest.mark.parametrize("top,Vg,D,L,C,R", [("buck", 12, 0.5, 47e-6, 100e-6, 6), ("boost", 5, 0.583, 47e-6, 100e-6, 12),
                                            ("buckboost", 12, 0.4, 100e-6, 100e-6, 10)])
def test_gvd_contra_scipy_ss2tf(top, Vg, D, L, C, R):
    r = cv.calc_gvd(top, f"{Vg} V", str(D), f"{L} H", f"{C} F", f"{R} ohm")
    assert r.sello.ok  # CI-8 (§11 gate evidencia): segundo camino de CI-CALC-gvd
    ok(r)
    A, Bd, X = _ss(top, Vg, L, C, R, D)
    num, den = signal.ss2tf(A, Bd.reshape(2, 1), np.array([[0, 1]]), np.zeros((1, 1)))
    num, den = num[0], den
    # scipy da potencias descendentes: s² + a1 s + a0; la producción normaliza a 1 + a1 s + a2 s²
    gdc = num[-1] / den[-1]
    assert v(r, "gananciaDC") == pytest.approx(gdc, rel=1e-9)
    assert v(r, "w0") == pytest.approx(math.sqrt(den[-1]), rel=1e-9)
    assert v(r, "Q") == pytest.approx(math.sqrt(den[-1]) / den[1], rel=1e-9)
    assert F(r.valor["Vo"]) == pytest.approx(X[1], rel=1e-9)
    if top == "buck":
        assert v(r, "gananciaDC") == pytest.approx(Vg) and v(r, "w0") == pytest.approx(1 / math.sqrt(L * C), rel=1e-12)
        assert v(r, "Q") == pytest.approx(R * math.sqrt(C / L), rel=1e-12)                   # spec
        assert r.valor["cero_RHP"] is None
    else:
        k = 1 - D
        wz = k ** 2 * R / L if top == "boost" else k ** 2 * R / (D * L)
        assert v(r, "cero_RHP") == pytest.approx(wz, rel=1e-9) and wz > 0                    # cero en el semiplano derecho
        assert v(r, "gananciaDC") == pytest.approx(Vg / k ** 2, rel=1e-9)


def test_gvd_dominio():
    for malo in (("otro", "12 V", "0.5", "1 uH", "1 uF", "1 ohm"), ("buck", "12 V", "1.5", "1 uH", "1 uF", "1 ohm"),
                 ("buck", "12 V", "0.5", "0 H", "1 uF", "1 ohm")):
        with pytest.raises(EntradaInvalida):
            cv.calc_gvd(*malo)
