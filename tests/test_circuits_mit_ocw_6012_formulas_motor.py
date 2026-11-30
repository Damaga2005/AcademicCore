# SPDX-License-Identifier: MIT
# datos: local-only (§19.1, D17): transcripción de examen; no se distribuye
"""MIT OCW 6.012 (varios examenes): apartados que son FORMULAS IMPRESAS con los datos del enunciado, evaluadas/resueltas por el MOTOR (Math Lab: ``complejo``, ``resolver``,
``derivar``; ayudas en ``tests/_ml_eval.py``) y comparadas con las cifras impresas en las soluciones oficiales (regla 11; huellas en docs/labs/CIRCUITS_OCW_FUENTES_MANIFIESTO.md).

Revision 2026-11-29 (regla «el motor resuelve el examen, la prueba solo comprueba»): escribir la formula de la solucion para que el Math Lab
la evalue es hacer la solucion en la prueba: TODOS los apartados de este fichero son PARCIALES y no cuentan como resueltos por el motor.
Se retiraron los que el motor ya resuelve en su fichero (q2 primavera 2001 P1(b) y P5 -> ``..._q2_spr01_motor.py``; final otono 2005
P2(f)(g) -> ``..._final_fall05_motor2.py``) y q1 otono 2005 P1 (perfil inventado: NO SOPORTADO en ``..._q1_fall05_motor.py``); S08 e1 P3a y F09 e2 P1a
estan en ``..._pdf_motor.py``.
Alcance honesto: el motor NO tiene calculadora de dominio para estos apartados (ver CATALOGO); el Math Lab evalua/resuelve la formula impresa. Prueba que la cifra impresa
sale de la formula impresa con los datos dados; no valida una calculadora de dominio. Constantes de los examenes: ni = 1e10 cm^-3, 60 mV/decada o kT/q = 25 mV segun el apartado.
Tolerancias: la de la ultima cifra impresa. Fuentes: S08/F09 examenes 1 y 2, S06 examen 2, final primavera 2001, quiz 2 primavera 2001, quiz 1 otono 2005, diagnostico F09.
"""
from __future__ import annotations

import math

import pytest

from _ml_eval import derivada, ev, evr, resuelve

CATALOGO = {k: ("formula impresa", "PARCIAL: la prueba escribe la formula de la solucion; el Math Lab solo la evalua") for k in (
    "S08 e1 P1a tau_min", "S08 e1 P1c diseno", "S08 e1 P2c", "S08 e2 P2e", "F09 e1 P1b", "F09 e1 P1d", "F09 e1 gamma",
    "diag P3 (derivada)", "final_spr01 P1b", "final_spr01 P2", "final_spr01 P5d")}
PARCIALES = set(CATALOGO)
QE = "1.6e-19"


def test_s08_e1_p1a_parcial():
    assert evr("1e14/1e20") == pytest.approx(1e-6, rel=1e-12)                           # tau_min = n'/gL = 1 us
    assert evr("1e20/1e17") == pytest.approx(1e3)                                        # n0 = 1e3 cm^-3


def test_s08_e1_p1c_diseno_del_diodo_parcial():
    assert evr("0.06*log(1e17/1e10)/log(10)") == pytest.approx(0.42, abs=1e-9)          # regla de 60 mV por decada
    assert evr("0.06*log(1e16/1e10)/log(10)") == pytest.approx(0.36, abs=1e-9)
    je = evr(f"{QE}*(1e10)^2*40/(1e17*1e-4)*1e7")                                        # De = 40, wp = 1 um, exp(0,4/0,06) ~ 1e7 (impreso)
    assert je == pytest.approx(0.64e-3, abs=1e-6)
    wn = evr(f"{QE}*(1e10)^2*15/(1e16*(1e-3-{je!r}))*1e7")
    assert wn == pytest.approx(6.7e-4, abs=0.05e-4)                                      # 6,7 um impreso


def test_s08_e1_p2c_parcial():
    assert evr("0.06*log(5e14/(1e20/1e17))/log(10)") == pytest.approx(0.70, abs=0.01)   # V12 ~ 0,7 V
    assert evr("1/0.133") == pytest.approx(7.5, abs=0.05)                                # beta_F ~ 1/gamma_E


def test_s08_e2_p2e_carga_con_velocidad_saturada_parcial():
    assert evr("10e-3/(5e-3*1e7)") == pytest.approx(2e-7, rel=1e-12)


def test_f09_e1_p1b_corriente_de_huecos_parcial():
    ih = evr(f"1e-4*{QE}*(640*0.025)*(5e14/2e-4)")
    assert ih == pytest.approx(6.4e-4, abs=1e-6)                                         # impreso 6,4e-4 A
    asa = evr(f"(5e14*2e-4/2*1e-4)/1e-4*{QE}")
    assert asa == pytest.approx(8e-9, abs=1e-12) and asa / ih < 1e-4                    # recombinacion 8 nA: despreciable


def test_f09_e1_p1d_y_gamma_parcial():
    assert evr("0.6/0.06") == pytest.approx(10.0)
    assert evr("exp(0.6/0.025)/1e10") == pytest.approx(2.65, abs=0.02)                  # nota 1: e^24 = 2,65e10
    inv_beta = evr("(5e17/1e17)*(40/15)")
    assert inv_beta == pytest.approx(13.3, abs=0.05) and evr("100/(5e17/1e17*40/15)") == pytest.approx(7.5, abs=0.05)
    assert evr("5e17*7.5") == pytest.approx(3.75e18, rel=1e-9)


def test_diag_p3_resistencia_por_derivada_parcial():
    # iD = B (v + C v^3), B = 1e-3, v = 2 V: R = 1/(diD/dv) con C = 4 (enunciado) y C = 2 (el que imprime la solucion)
    r_enunciado = 1 / derivada("0.001*(v+4*v^3)", "v", {"v": 2.0})
    r_impreso = 1 / derivada("0.001*(v+2*v^3)", "v", {"v": 2.0})
    assert r_enunciado == pytest.approx(20.408, abs=0.01)                                # lo que da el enunciado
    assert r_impreso == pytest.approx(40.0, rel=1e-9)                                    # lo que imprime la solucion (= C = 2 V^-2): discrepancia de la fuente


def test_final_spr01_p1b_mu_cox_parcial():
    mu_cox = resuelve("x*(46.5/1.5)*0.25=0.0007")[0]                                     # gm = (W/L) mu Cox VDS
    assert mu_cox == pytest.approx(9.03e-5, rel=0.001) and abs(mu_cox - 9e-5) / 9e-5 < 0.01   # impreso 9e-5


def test_final_spr01_p2_bicmos_parcial():
    assert evr("(5-(-5))*(1e-3+5e-3)") == pytest.approx(60e-3)                           # (2a) 60 mW
    assert evr("2/1e-3*(5+1-3)") == pytest.approx(6e3)                                   # (2b) RD < 6 kohm
    vb = evr("5-5e3*1e-3/2")
    vc_min = vb - 0.7 + 0.2
    assert vb == pytest.approx(2.5) and vc_min == pytest.approx(2.0)                     # VO2min = 2,0 V
    ic1_max = evr(f"(5-{vc_min!r})/1e3")
    assert ic1_max == pytest.approx(3e-3)
    vo2_max = evr(f"5-(5e-3-{ic1_max!r})*1e3")
    assert vo2_max == pytest.approx(3.0) and vo2_max - vc_min == pytest.approx(1.0)      # excursion 1 V


def test_final_spr01_p5d_excursion_parcial():
    dvin = evr("1/(1+1.2)")
    assert dvin == pytest.approx(0.4545, abs=1e-3) and abs(dvin - 0.46) < 0.01
    assert evr("1.2*1/(1+1.2)") == pytest.approx(0.545, abs=2e-3)                       # bajada impresa 0,55 V
    assert evr("2*1.2*1/(1+1.2)") == pytest.approx(1.09, abs=0.01) and abs(evr("2*1.2*1/(1+1.2)") - 1.1) < 0.02   # excursion 1,1 V


def test_catalogo_cuenta_honestamente():
    assert len(PARCIALES) == len(CATALOGO) == 11
