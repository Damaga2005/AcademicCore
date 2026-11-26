# SPDX-License-Identifier: MIT
# datos: local-only (§19.1, D17): transcripción de examen; no se distribuye
"""MIT OCW 6.012 (varios examenes): apartados que son FORMULAS IMPRESAS con los datos del enunciado, evaluadas/resueltas por el MOTOR (Math Lab: ``complejo``, ``resolver``,
``derivar``; ayudas en ``tests/_ml_eval.py``) y comparadas con las cifras impresas en las soluciones oficiales (regla 11; huellas en docs/labs/CIRCUITS_OCW_FUENTES_MANIFIESTO.md).

Alcance honesto: el motor NO tiene calculadora de dominio para estos apartados (ver CATALOGO); el Math Lab evalua/resuelve la formula impresa. Prueba que la cifra impresa
sale de la formula impresa con los datos dados; no valida una calculadora de dominio. Constantes de los examenes: ni = 1e10 cm^-3, 60 mV/decada o kT/q = 25 mV segun el apartado.
Tolerancias: la de la ultima cifra impresa. Fuentes: S08/F09 examenes 1 y 2, S06 examen 2, final primavera 2001, quiz 2 primavera 2001, quiz 1 otono 2005, diagnostico F09.
"""
from __future__ import annotations

import math

import pytest

from _ml_eval import derivada, ev, evr, resuelve

CATALOGO = {k: ("formula impresa", "motor: Math Lab evalua/resuelve la formula impresa") for k in (
    "S08 e1 P1a tau_min", "S08 e1 P1c diseno", "S08 e1 P2c", "S08 e1 P3a", "S08 e2 P2e", "F09 e1 P1b", "F09 e1 P1d", "F09 e1 gamma", "F09 e2 P1a",
    "diag P3 (derivada)", "final_spr01 P1b", "final_spr01 P2", "final_spr01 P5d", "q2_spr01 P1b (ecuacion de tp)", "q1_fall05 P1 (barra, derivar)", "q2_spr01 P5", "final_fall05 P2(f)(g)")}
QE = "1.6e-19"


class _Q2SPR01:                                   # datos del enunciado de q2_spr01: tox = 10 nm, VDD = 5 V, VTn = 0,5 V, VTp = -1 V, mu_n = 400, mu_p = 200 cm2/Vs
    VDD, VTN, VTP, MUN, MUP, COX = 5.0, 0.5, -1.0, 400.0, 200.0, 3.45e-13 / 10e-7


def test_s08_e1_p1a():
    assert evr("1e14/1e20") == pytest.approx(1e-6, rel=1e-12)                           # tau_min = n'/gL = 1 us
    assert evr("1e20/1e17") == pytest.approx(1e3)                                        # n0 = 1e3 cm^-3


def test_s08_e1_p1c_diseno_del_diodo():
    assert evr("0.06*log(1e17/1e10)/log(10)") == pytest.approx(0.42, abs=1e-9)          # regla de 60 mV por decada
    assert evr("0.06*log(1e16/1e10)/log(10)") == pytest.approx(0.36, abs=1e-9)
    je = evr(f"{QE}*(1e10)^2*40/(1e17*1e-4)*1e7")                                        # De = 40, wp = 1 um, exp(0,4/0,06) ~ 1e7 (impreso)
    assert je == pytest.approx(0.64e-3, abs=1e-6)
    wn = evr(f"{QE}*(1e10)^2*15/(1e16*(1e-3-{je!r}))*1e7")
    assert wn == pytest.approx(6.7e-4, abs=0.05e-4)                                      # 6,7 um impreso


def test_s08_e1_p2c_y_p3a():
    assert evr("0.06*log(5e14/(1e20/1e17))/log(10)") == pytest.approx(0.70, abs=0.01)   # V12 ~ 0,7 V
    assert evr("1/0.133") == pytest.approx(7.5, abs=0.05)                                # beta_F ~ 1/gamma_E
    assert evr("0.55+0.42") == pytest.approx(0.97)                                       # potencial total 0,97 V


def test_s08_e2_p2e_carga_con_velocidad_saturada():
    assert evr("10e-3/(5e-3*1e7)") == pytest.approx(2e-7, rel=1e-12)


def test_f09_e1_p1b_corriente_de_huecos():
    ih = evr(f"1e-4*{QE}*(640*0.025)*(5e14/2e-4)")
    assert ih == pytest.approx(6.4e-4, abs=1e-6)                                         # impreso 6,4e-4 A
    asa = evr(f"(5e14*2e-4/2*1e-4)/1e-4*{QE}")
    assert asa == pytest.approx(8e-9, abs=1e-12) and asa / ih < 1e-4                    # recombinacion 8 nA: despreciable


def test_f09_e1_p1d_y_gamma():
    assert evr("0.6/0.06") == pytest.approx(10.0)
    assert evr("exp(0.6/0.025)/1e10") == pytest.approx(2.65, abs=0.02)                  # nota 1: e^24 = 2,65e10
    inv_beta = evr("(5e17/1e17)*(40/15)")
    assert inv_beta == pytest.approx(13.3, abs=0.05) and evr("100/(5e17/1e17*40/15)") == pytest.approx(7.5, abs=0.05)
    assert evr("5e17*7.5") == pytest.approx(3.75e18, rel=1e-9)


def test_f09_e2_p1a_carga_de_la_capa_de_inversion():
    assert evr("5e-4*2e-5*1e-8*1") == pytest.approx(1e-16, rel=1e-12)


def test_diag_p3_resistencia_por_derivada():
    # iD = B (v + C v^3), B = 1e-3, v = 2 V: R = 1/(diD/dv) con C = 4 (enunciado) y C = 2 (el que imprime la solucion)
    r_enunciado = 1 / derivada("0.001*(v+4*v^3)", "v", {"v": 2.0})
    r_impreso = 1 / derivada("0.001*(v+2*v^3)", "v", {"v": 2.0})
    assert r_enunciado == pytest.approx(20.408, abs=0.01)                                # lo que da el enunciado
    assert r_impreso == pytest.approx(40.0, rel=1e-9)                                    # lo que imprime la solucion (= C = 2 V^-2): discrepancia de la fuente


def test_final_spr01_p1b_mu_cox():
    mu_cox = resuelve("x*(46.5/1.5)*0.25=0.0007")[0]                                     # gm = (W/L) mu Cox VDS
    assert mu_cox == pytest.approx(9.03e-5, rel=0.001) and abs(mu_cox - 9e-5) / 9e-5 < 0.01   # impreso 9e-5


def test_final_spr01_p2_bicmos():
    assert evr("(5-(-5))*(1e-3+5e-3)") == pytest.approx(60e-3)                           # (2a) 60 mW
    assert evr("2/1e-3*(5+1-3)") == pytest.approx(6e3)                                   # (2b) RD < 6 kohm
    vb = evr("5-5e3*1e-3/2")
    vc_min = vb - 0.7 + 0.2
    assert vb == pytest.approx(2.5) and vc_min == pytest.approx(2.0)                     # VO2min = 2,0 V
    ic1_max = evr(f"(5-{vc_min!r})/1e3")
    assert ic1_max == pytest.approx(3e-3)
    vo2_max = evr(f"5-(5e-3-{ic1_max!r})*1e3")
    assert vo2_max == pytest.approx(3.0) and vo2_max - vc_min == pytest.approx(1.0)      # excursion 1 V


def test_final_spr01_p5d_excursion():
    dvin = evr("1/(1+1.2)")
    assert dvin == pytest.approx(0.4545, abs=1e-3) and abs(dvin - 0.46) < 0.01
    assert evr("1.2*1/(1+1.2)") == pytest.approx(0.545, abs=2e-3)                       # bajada impresa 0,55 V
    assert evr("2*1.2*1/(1+1.2)") == pytest.approx(1.09, abs=0.01) and abs(evr("2*1.2*1/(1+1.2)") - 1.1) < 0.02   # excursion 1,1 V


def test_q2_spr01_p1b_anchos_para_tp_1_ns():
    # tp = (CL VDD Ln/(2 Cox Wp)) [ (Wp/Wn)/(mun (VDD-VTn)^2) + 1/(mup (VDD+VTp)^2) ] = 1 ns: se resuelve Wp con el motor
    Q = _Q2SPR01
    wr = 3.6
    cl, tp, ln = 1e-12, 1e-9, 1e-4
    corchete = evr(f"{wr}/({Q.MUN!r}*({Q.VDD!r}-{Q.VTN!r})^2)+1/({Q.MUP!r}*({Q.VDD!r}+{Q.VTP!r})^2)")
    wp = resuelve(f"{cl!r}*{Q.VDD!r}*{ln!r}/(2*{Q.COX!r}*w)*{corchete!r}={tp!r}", "w")[0]
    assert wp * 1e4 == pytest.approx(5.4, abs=0.15)                                      # Wp = 5,4 um impreso
    assert wp / wr * 1e4 == pytest.approx(1.5, abs=0.05)                                 # Wn = 1,5 um impreso


@pytest.mark.parametrize("xv", [0.05, 0.3, 0.5, 0.8, 0.95])
def test_q1_fall05_p1_barra_con_dopaje_monotono(xv):
    # Na(x) = ni 10^(6 (x/L - 1/2)) (L = 1); p = (Na + sqrt(Na^2 + 4 ni^2))/2; phi = -Vt ln(p/ni); se normaliza ni = 1, Vt = 0,025
    na = "10^(6*(x-0.5))"
    p = f"({na}+sqrt(({na})^2+4))/2"
    n = f"1/({p})"
    en = {"x": xv}
    assert derivada(p, "x", en) > 0 and derivada(n, "x", en) < 0                         # (1a)(1b) p crece hacia x = L, n decrece
    e = -derivada(f"-0.025*log({p})", "x", en)                                           # E = -dphi/dx
    assert e > 0                                                                         # (1g) campo hacia +x
    # equilibrio: J_p = q mu p E - q D dp/dx = 0 con D = mu Vt, es decir p E = Vt dp/dx
    from academic_core.domain.circuits.mathlab import mvexpr as mx
    pv = mx.valor_real(mx.parse(p), en)
    assert pv * e == pytest.approx(0.025 * derivada(p, "x", en), rel=1e-6)


def test_final_fall05_p2fg_vaciamiento_y_umbral_con_efecto_cuerpo():
    # (2f) xd = (eps/Cox)[sqrt(1 + 4 (phi_0 + VBS)/gamma^2) - 1]: Cox = 2,3e-7 F/cm2, gamma = 0,79, eps = 1,05e-12 F/cm; phi_0 + VBS = 0,95 - 0,61 (datos de la solucion)
    xd = evr("1.05e-12/2.3e-7*(sqrt(1+4*(0.95-0.61)/0.79^2)-1)")
    assert xd == pytest.approx(3.7e-6, rel=0.05)                                    # impreso 0,037 um (calculo propio 0,036 um)
    ae2 = evr(f"10e-4*(0.25e-4-{xd!r})")
    assert ae2 == pytest.approx(2.1e-8, rel=0.03)
    assert evr(f"1.4e-7*{ae2!r}/(10e-4*0.25e-4)") == pytest.approx(0.13e-6, rel=0.10)   # Ic ~ 0,13 uA
    # (2g) VT' = VT + gamma [sqrt(-2 phi_p - VBS) - sqrt(-2 phi_p)] con VBS = 0,6 V (polarizacion directa del cuerpo: calc_umbral_mos la rechaza)
    assert evr("0.6+0.79*(sqrt(0.8-0.6)-sqrt(0.8))") == pytest.approx(0.25, abs=0.005)


def test_q2_spr01_p5_diodo_de_base_corta_a_100_ua():
    # Ip = q A Dp p(xn)/(wn - xn): A = 1e-7 cm2, Dp = 10 cm2/s, w = 1e-4 cm
    p = resuelve(f"x*{QE}*1e-7*10/1e-4=1e-4", "x")[0]                                    # Ip = q A Dp p/w -> p(xn)
    assert p == pytest.approx(6.25e16, rel=1e-9) and abs(p - 6.3e16) / 6.3e16 < 0.01   # impreso 6,3e16 cm^-3
    assert evr(f"1e-4/({QE}*1e-7*{p!r})") == pytest.approx(1e5, rel=1e-9)                # v = Dp/w = 1e5 cm/s
    assert evr(f"1e-4/({QE}*1e-7)") == pytest.approx(6.25e21, rel=1e-9)                  # flujo en la superficie
    tau = evr("(1e-4)^2/(2*10)")
    assert tau == pytest.approx(5e-10) and evr(f"{tau!r}*1e-4") == pytest.approx(5e-14)  # tau y Qp
    assert evr("5e-14/0.025852") == pytest.approx(2e-12, rel=0.05)                       # Cdif = Qp/(kT/q) impreso 2e-12 F
