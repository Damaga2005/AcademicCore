# SPDX-License-Identifier: MIT
"""CI-34: dispositivos ampliados (DEV-02/04/07/08/10/12/19/21/30/32/33/35, AC-01/04/05).

Oráculos independientes: ejemplos canónicos de la especificación, mpmath, scipy y
fórmulas cerradas escritas aparte. Cada contraste dice qué prueba y qué no.
"""
import math
from decimal import Decimal

import mpmath
import pytest
from scipy.optimize import brentq

from academic_core.domain.circuits.circuits import dispositivos_ext as d
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida, VERIFICADO

mpmath.mp.dps = 40
F = float


def v(r, k):
    x = r.valor[k]
    return F(x) if isinstance(x, Decimal) else x


def verificado(r):
    assert r.sello.veredicto == VERIFICADO, r.sello.detalle


# --- unión PN: ejemplo canónico de la especificación (Vbi 0,774 V …) -----------------
@pytest.mark.parametrize("V,W,Em,Cj", [("0 V", 0.332e-6, 4.66e4, 3.12e-12),
                                       ("-5 V", 0.906e-6, 2 * 5.774 / 0.906e-6 / 100, 1.14e-12)])
def test_union_pn_ejemplo_spec(V, W, Em, Cj):
    r = d.calc_union_pn("1e17 cm-3", "1e16 cm-3", V, "1e-4 cm2", ni="1e10 cm-3")
    verificado(r)
    assert v(r, "Vbi") == pytest.approx(0.774, abs=5e-4)
    assert v(r, "W") == pytest.approx(W, rel=2e-3)
    assert v(r, "Emax_V_cm") == pytest.approx(Em, rel=3e-3)
    assert v(r, "Cj") == pytest.approx(Cj, rel=3e-3)
    assert v(r, "xn") == pytest.approx(F(r.valor["W"]) * 1e17 / 1.1e17, rel=1e-12)


def test_union_pn_oraculo_mpmath():
    r = d.calc_union_pn("3e16 cm-3", "2e15 cm-3", "-2 V", "2e-4 cm2", ni="1.5e10 cm-3")
    vt = mpmath.mpf("1.380649e-23") * 300 / mpmath.mpf("1.602176634e-19")
    vbi = vt * mpmath.log(mpmath.mpf("3e22") * mpmath.mpf("2e21") / mpmath.mpf("1.5e16") ** 2)
    eps = mpmath.mpf("11.7") * mpmath.mpf("8.8541878128e-12")
    w = mpmath.sqrt(2 * eps * (vbi + 2) * (1 / mpmath.mpf("3e22") + 1 / mpmath.mpf("2e21"))
                    / mpmath.mpf("1.602176634e-19"))
    assert v(r, "W") == pytest.approx(F(w), rel=1e-4)      # constantes de la biblioteca ≈ CODATA


def test_union_pn_dominio():
    for args in (("0", "1e16 cm-3"), ("1e17 cm-3", "-1e16 cm-3")):
        with pytest.raises(EntradaInvalida):
            d.calc_union_pn(*args)
    with pytest.raises(EntradaInvalida):                    # directa ≥ Vbi
        d.calc_union_pn("1e17 cm-3", "1e16 cm-3", "0.9 V", ni="1e10 cm-3")


def test_union_pn_unilateral():
    assert d.calc_union_pn("1e19 cm-3", "1e15 cm-3").valor["unilateral"] is True
    assert d.calc_union_pn("1e16 cm-3", "1e16 cm-3").valor["unilateral"] is False


# --- n_i(T) ----------------------------------------------------------------------
def test_ni_temperatura_oraculo_cerrado():
    r = d.calc_temperatura_intrinseca("300 K", "400 K")
    assert r.sello.ok  # CI-8 (§11 gate evidencia): segundo camino de CI-CALC-ni-temperatura
    verificado(r)
    k_ev = 8.617333262e-5
    esperado = (400 / 300) ** 1.5 * math.exp(-(1.12 / (2 * k_ev)) * (1 / 400 - 1 / 300))
    assert v(r, "razon") == pytest.approx(esperado, rel=1e-4)


def test_ni_temperatura_intrinseco_y_varshni():
    r = d.calc_temperatura_intrinseca("300 K", "300 K", nd="1e16 cm-3") if False else \
        d.calc_temperatura_intrinseca("300 K", "310 K", nd="1e16 cm-3")
    verificado(r)
    T = v(r, "T_intrinseco")
    ni = lambda t: 1.5e16 * (t / 300) ** 1.5 * math.exp(-(1.12 / (2 * 8.617333262e-5)) * (1 / t - 1 / 300))
    assert ni(T) == pytest.approx(1e22, rel=1e-3)
    assert T == pytest.approx(brentq(lambda t: ni(t) - 1e22, 300, 1500), rel=1e-4)
    # trampa Varshni: E_g baja con T ⇒ n_i mayor que con E_g constante
    assert v(d.calc_temperatura_intrinseca("300 K", "450 K", varshni=True), "razon") > \
        v(d.calc_temperatura_intrinseca("300 K", "450 K"), "razon")
    with pytest.raises(EntradaInvalida):
        d.calc_temperatura_intrinseca("300 K", "300 K")


# --- barra ------------------------------------------------------------------------
def test_barra_limites_y_dos_vias():
    r = d.calc_resistencia_barra("1e16 cm-3", "n", "100 um", "10 um", "1 um")
    verificado(r)
    assert v(r, "R") == pytest.approx(v(r, "R_cuadrado") * 10, rel=1e-12)
    assert 1100 < v(r, "mu_n_cm2") < 1300                  # Si 1e16: ≈ 1250 cm²/Vs (empírico)
    assert v(r, "n") * v(r, "p") == pytest.approx(F(d.NI_SI_300) ** 2, rel=1e-6)
    # más dopaje ⇒ menos movilidad y menos resistividad
    r2 = d.calc_resistencia_barra("1e18 cm-3", "n", "100 um", "10 um", "1 um")
    assert v(r2, "mu_n_cm2") < v(r, "mu_n_cm2") and v(r2, "rho") < v(r, "rho")
    with pytest.raises(EntradaInvalida):
        d.calc_resistencia_barra("1e16 cm-3", "x", "1 um", "1 um", "1 um")


# --- I_S ---------------------------------------------------------------------------
def test_is_diodo_largo_y_corto():
    args = ("25 cm2/s", "10 cm2/s", "50 um", "30 um", "1e17 cm-3", "1e16 cm-3", "1e-4 cm2")
    largo = d.calc_is_diodo(*args, ni="1e10 cm-3")
    verificado(largo)
    q, A, ni2 = 1.602176634e-19, 1e-8, 1e32 * 1e-12     # m²; ni² en m⁻⁶
    esp = q * A * ni2 * (25e-4 / (50e-6 * 1e23) + 10e-4 / (30e-6 * 1e22))
    assert v(largo, "IS") == pytest.approx(esp, rel=1e-6)
    corto = d.calc_is_diodo(*args, ni="1e10 cm-3", wp="5 um", wn="3 um")
    assert "corto" in corto.valor["regimen_p"] and v(corto, "IS") > v(largo, "IS")


def test_is_diodo_en_inversa_profunda_no_divide_por_cero():
    # I(−10 V) ≈ −I_S: antes rd = V_T/(I + I_S) se cancelaba a 0/0
    r = d.calc_is_diodo("6 cm2/s", "15 cm2/s", "5.5e-5 m", "2.7e-5 m",
                        "1e18 cm-3", "1e14 cm-3", "0.5 cm2",
                        ni="1.5e10 cm-3", v="-10 V", vt="25 mV")
    assert v(r, "I") == pytest.approx(-v(r, "IS"), rel=1e-12)
    assert v(r, "rd") > 1e100


# --- C_d ---------------------------------------------------------------------------
def test_cd_identidades():
    r = d.calc_capacidad_difusion("10 ns", "1 mA")
    verificado(r)
    assert v(r, "Cd") == pytest.approx(1e-8 * 1e-3 / 0.025852, rel=2e-3)
    assert v(r, "Q") == pytest.approx(1e-11, rel=1e-12)
    assert v(d.calc_capacidad_difusion("10 ns", "2 mA"), "Cd") == pytest.approx(2 * v(r, "Cd"), rel=1e-12)


# --- zener -------------------------------------------------------------------------
def test_zener_peor_caso():
    r = d.calc_zener_peor_caso("5.1 V", "10 ohm", "5 mA", "1 W", "8 V", "12 V", "200 ohm", "1 kohm")
    verificado(r)
    assert v(r, "Rs_min") < v(r, "Rs") < v(r, "Rs_max")
    assert all(e["regula"] and e["potencia_ok"] for e in r.valor["esquinas"])
    # esquina crítica sobre el límite superior: Iz = IZmin exactamente
    lim = d.calc_zener_peor_caso("5.1 V", "0 ohm", "5 mA", "1 W", "8 V", "12 V", "200 ohm", "1 kohm",
                                 rs=str(r.valor["Rs_max"]) + " ohm")
    e = next(x for x in lim.valor["esquinas"] if x["esquina"] == "Vin mín, RL mín")
    assert F(e["Iz"]) == pytest.approx(5e-3, rel=1e-9)
    # inviable: entrada apenas por encima de Vz con carga pesada y potencia pequeña
    inv = d.calc_zener_peor_caso("5.1 V", "10 ohm", "50 mA", "0.1 W", "5.2 V", "30 V", "50 ohm", "10 kohm")
    assert inv.sello.veredicto != VERIFICADO and not inv.valor["viable"]


# --- LED ---------------------------------------------------------------------------
def test_led_serie():
    r = d.calc_led_serie("5 V", "2 V", "10 mA")
    assert r.sello.ok  # CI-8 (§11 gate evidencia): segundo camino de CI-CALC-led-serie
    verificado(r)
    assert v(r, "R") == pytest.approx(300.0) and v(r, "R_normalizada") == pytest.approx(300.0)
    r2 = d.calc_led_serie("5 V", "2 V", "9 mA")
    assert v(r2, "R") == pytest.approx(333.333, rel=1e-5) and v(r2, "R_normalizada") == pytest.approx(360.0)
    assert v(r2, "IF_lineal") < 9e-3
    for malo in (("2 V", "5 V", "10 mA"), ("5 V", "2 V", "0 A")):
        with pytest.raises(EntradaInvalida):
            d.calc_led_serie(*malo)
    with pytest.raises(EntradaInvalida):
        d.calc_led_serie("5 V", "2 V", "10 mA", serie="E96")


# --- umbral ------------------------------------------------------------------------
def test_umbral_mos_oraculo():
    r = d.calc_umbral_mos("1e17 cm-3", "10 nm", "1 V", ni="1e10 cm-3")
    verificado(r)
    q, e0 = 1.602176634e-19, 8.8541878128e-12
    phi = 0.025852 * math.log(1e23 / 1e16)
    cox = 3.9 * e0 / 10e-9
    gamma = math.sqrt(2 * q * 11.7 * e0 * 1e23) / cox
    vfb = -(0.56 + phi)
    assert v(r, "phiF") == pytest.approx(phi, rel=2e-3)
    assert v(r, "gamma") == pytest.approx(gamma, rel=1e-6)
    assert v(r, "Vt") == pytest.approx(vfb + 2 * phi + gamma * math.sqrt(2 * phi + 1) , rel=2e-3)
    assert v(r, "dVt") > 0
    with pytest.raises(EntradaInvalida):
        d.calc_umbral_mos("1e17 cm-3", "10 nm", "-1 V")


# --- MOS con R_S -------------------------------------------------------------------
def test_mos_q_rs_raiz_espuria():
    r = d.calc_mos_q_rs("5 V", "1 Mohm", "1 Mohm", "2 kohm", "1 kohm", "0.5m", "1 V")
    verificado(r)
    i = v(r, "ID")
    assert i == pytest.approx(0.5e-3, rel=1e-9)             # V_GS = 2 V, K(1)² = 0.5 mA
    assert r.valor["region"] == "saturación"
    # oráculo escalar independiente: brentq sobre K(VG − ID·RS − Vt)² = ID en V_GS > Vt
    f = lambda x: 0.5e-3 * (2.5 - x * 1e3 - 1) ** 2 - x
    assert brentq(f, 0, 1.5e-3) == pytest.approx(i, rel=1e-9)
    assert len(r.valor["descartada"]) in (0, 1)


def test_mos_q_rs_espuria_descartada_caso_canonico():
    # VG alto y RS grande ⇒ la raíz mayor tiene VGS < Vt: debe descartarse
    r = d.calc_mos_q_rs("10 V", "1 Mohm", "1 Mohm", "1 kohm", "5 kohm", "1m", "2 V")
    assert len(r.valor["descartada"]) == 1
    assert r.valor["descartada"][0]["VGS"] <= Decimal(2)
    assert v(r, "VGS") > 2


def _rel(a, b) -> Decimal:
    return abs(a / b - 1)


def test_mos_q_rs_corte_y_triodo():
    with pytest.raises(EntradaInvalida):
        d.calc_mos_q_rs("5 V", "9 Mohm", "1 Mohm", "1 kohm", "1 kohm", "1m", "2 V")
    t = d.calc_mos_q_rs("10 V", "1 Mohm", "1 Mohm", "20 kohm", "100 ohm", "10m", "1 V")
    # en tríodo se resuelve con su ecuación; las dos leyes y las rectas, comprobadas a mano
    v = t.valor
    assert v["region"] == "tríodo" and t.sello.veredicto == VERIFICADO
    over = 5 - v["ID"] * 100 - 1
    assert _rel(v["ID"], Decimal("0.01") * (2 * over * v["VDS"] - v["VDS"] ** 2)) < Decimal("1e-20")
    assert _rel(v["VDS"], 10 - v["ID"] * 20100) < Decimal("1e-20") and 0 < v["VDS"] < over


@pytest.mark.parametrize("rd,rs", [("2 kohm", "2 kohm"), ("1 kohm", "3 kohm"), ("0 ohm", "1 kohm"), ("50 kohm", "1 ohm")])
def test_mos_q_rs_en_cualquier_region_lo_confirma_el_newton(rd, rs):
    r = d.calc_mos_q_rs("6 V", "100 kohm", "1 Mohm", rd, rs, "5m", "1 V")
    assert r.sello.veredicto == VERIFICADO, r.sello


def test_ni_por_defecto_sigue_a_la_temperatura():
    """Sin n_i dada valía la de 300 K a cualquier temperatura: a 77 K, V_bi salía 0,19 V en vez de casi 1,1 V."""
    frio = d.calc_union_pn("1e17 cm-3", "1e16 cm-3", t="77 K").valor["Vbi"]
    assert Decimal("1.0") < frio < Decimal("1.12")
    ref = d.calc_temperatura_intrinseca("300 K", "400 K").valor["ni2"]
    dada = d.calc_union_pn("1e17 cm-3", "1e16 cm-3", t="400 K", ni=f"{ref} m-3").valor["Vbi"]
    assert _rel(d.calc_union_pn("1e17 cm-3", "1e16 cm-3", t="400 K").valor["Vbi"], dada) < Decimal("1e-20")


def test_linealizacion_mos_con_k_da_siemens():
    sin, con = d.calc_linealizacion("mos", vov="1 V"), d.calc_linealizacion("mos", vov="1 V", k="0.5m")
    assert sin.valor["g"] == 2 and con.valor["g"] == Decimal("0.001") and con.sello.veredicto == VERIFICADO
    assert sin.valor["margen_pos"] == con.valor["margen_pos"]


# --- R_on / gmb --------------------------------------------------------------------
def test_mos_ron_y_gmb():
    r = d.calc_mos_ron("2m", "3 V", "1 V")
    assert r.sello.ok  # CI-8 (§11 gate evidencia): segundo camino de CI-CALC-mos-ron
    verificado(r)
    assert v(r, "Ron") == pytest.approx(250.0)
    with pytest.raises(EntradaInvalida):
        d.calc_mos_ron("2m", "1 V", "1 V")
    g = d.calc_mos_gmb("2m", "2 V", "1 V", "0.7 V", "0.4")
    assert g.sello.ok  # CI-8 (§11 gate evidencia): segundo camino de CI-CALC-mos-gmb
    verificado(g)
    vt = 0.7 + 0.4 * (math.sqrt(1.6) - math.sqrt(0.6))
    gm = 2e-3 * (2 - vt)
    assert v(g, "gm") == pytest.approx(gm, rel=1e-9)
    assert v(g, "gmb") == pytest.approx(gm * 0.4 / (2 * math.sqrt(1.6)), rel=1e-9)
    sin = d.calc_mos_gmb("2m", "2 V", "0 V", "0.7 V", "0.0")
    assert v(sin, "gmb") == 0


# --- diseño y linealización ---------------------------------------------------------
def test_mos_diseno_ida_y_vuelta():
    r = d.calc_mos_diseno("0.5 mA", "5 V", "2 kohm", "1 kohm", "1m", "1 V")
    verificado(r)
    assert v(r, "VGSQ") == pytest.approx(1 + math.sqrt(0.5), rel=1e-12)
    assert v(r, "RG1") + v(r, "RG2") == pytest.approx(1e6, rel=1e-12)
    with pytest.raises(EntradaInvalida):
        d.calc_mos_diseno("5 mA", "5 V", "100 ohm", "1 kohm", "1m", "1 V")   # V_G > V_DD


def test_linealizacion_margenes():
    r = d.calc_linealizacion("diodo", "1 mA", tol="0.05")
    assert r.sello.ok  # CI-8 (§11 gate evidencia): segundo camino de CI-CALC-linealizacion
    verificado(r)
    nvt = 0.02585
    assert v(r, "g") == pytest.approx(1e-3 / nvt, rel=1e-12)
    x = v(r, "margen_pos") / nvt
    assert abs(math.expm1(x) - x) / abs(math.expm1(x)) == pytest.approx(0.05, rel=1e-9)
    assert abs(v(r, "margen_neg")) < v(r, "margen_pos") * 1.2 and v(r, "margen_neg") < 0
    assert 2 * 0.05 * nvt * 0.8 < v(r, "margen_pos") < 2 * 0.05 * nvt * 1.2     # primer orden
    m = d.calc_linealizacion("mos", vov="0.5 V", tol="0.1")
    verificado(m)
    assert v(m, "margen_pos") == pytest.approx(2 * 0.1 * 0.5 / 0.9, rel=1e-12)
    for malo in (("triodo",), ("diodo",)):
        with pytest.raises(EntradaInvalida):
            d.calc_linealizacion(*malo)
