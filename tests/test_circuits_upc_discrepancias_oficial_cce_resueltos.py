# SPDX-License-Identifier: MIT
# datos: local-only (§19.1, D17): transcripción de examen; no se distribuye
"""Discrepancias motor-vs-oficial de ``test_circuits_ejercicios_cce_resueltos.py`` como ``xfail`` estricto (regla 11).

El motor resuelve cada ejercicio y se compara con la cifra IMPRESA en la resolucion; falla por la aproximacion, truncamiento o
error de la resolucion (``DISCREPANCIAS`` del original). ``xfail(strict=True)``: si el motor pasara a coincidir, falla.
Tolerancia: media unidad de la ultima cifra impresa. «04/05 P: |Di_o| de corte 1,64 mA» no se incluye: el motor da 1,645 mA y
cae justo en el borde del redondeo (no es una discrepancia medible a esa tolerancia).
"""
from __future__ import annotations

from fractions import Fraction as F

import pytest

from tests import test_circuits_ejercicios_cce_resueltos as R

k, m, u = R.k, R.m, R.u
resuelve, margenes, _redondeo = R.resuelve, R.margenes, R._redondeo
CATALOGO = []


def disc(clave, oficial, motor):
    def deco(fn):
        CATALOGO.append((clave, oficial, motor))
        # raises=AssertionError (2026-11-29): un error de otro tipo (un nombre que ya no existe, una
        # entrada rechazada) NO cuenta como «la discrepancia sigue»: falla la prueba
        return pytest.mark.xfail(strict=True, raises=AssertionError,
                                 reason=f"DISCREPANCIA {clave}: oficial {oficial}; {motor}")(fn)
    return deco


def _md0405():
    return margenes(R._p0405(), "Q1", "o", F(1, 10), "R5")


@disc("04/05 P |dv_o| corte", "3,28 V", "motor 3,29 V (i_e = (1+1/beta) i_c)")
def test_0405_dvo_corte():
    _redondeo(_md0405()["corte"]["dvo"], "3.28")


@disc("04/05 P |di_o| saturacion", "4,15 mA", "motor 4,16 mA")
def test_0405_dio_sat():
    _redondeo(_md0405()["sat"]["dio"] / m, "4.15")


@disc("08/09 P MD saturacion", "6 V (hasta V_CE = 0)", "motor 5,8 V con V_CE,sat = 0,2 V")
def test_0809p_sat():
    _redondeo(margenes(R._p0809p(), "Q1", "o", F(2, 10))["sat"]["dvo"], "6.0")


@disc("08/09 T V_CEQ", "7,38 V", "motor 7,363 V")
def test_0809t_vceq():
    _redondeo(resuelve(R._p0809t()).vce("Q1"), "7.38")


@disc("08/09 T saturacion", "7,18 V", "motor 7,16 V")
def test_0809t_sat():
    _redondeo(margenes(R._p0809t(), "Q1", "c", F(2, 10))["sat"]["dvo"], "7.18")


@disc("10/11 T MD saturacion", "4,52 V", "motor 4,34 V con V_CE,sat = 0,2 V")
def test_1011t_sat():
    _redondeo(margenes(R._p1011t(), "Q1", "o", F(2, 10))["sat"]["dvo"], "4.52")


def _mos3():
    from academic_core.domain.circuits.circuits.dispositivos_ext import calc_mos_q_rs
    return calc_mos_q_rs("12 V", "8 kohm", "4 kohm", "300 ohm", "100 ohm", "0.025", "2 V")


@disc("12/13 T (MOS P3) I_D", "12,25 mA", "motor 12,84 mA")
def test_mos3_id():
    _redondeo(F(_mos3().valor["ID"]) / m, "12.25")


@disc("12/13 T (MOS P3) V_DS", "7,1 V", "motor 6,87 V")
def test_mos3_vds():
    _redondeo(F(_mos3().valor["VDS"]), "7.1")


@disc("12/13 T (MOS P3) g_m", "35 mA/V", "motor 35,8 mA/V")
def test_mos3_gm():
    _redondeo(F(_mos3().valor["gm"]) / m, "35")


@disc("12/13 T (MOS P3) G", "-7", "motor -7,2")
def test_mos3_g():
    gm = F(_mos3().valor["gm"])
    g, _ = R._ganancias_mos(R._amp_mos(12, 8 * k, 4 * k, 300, rs=100, rl=600), gm, "o")
    _redondeo(g, "-7.0")


@disc("12/13 T (MOS P3) A", "-10,5", "motor -10,7")
def test_mos3_a():
    gm = F(_mos3().valor["gm"])
    a, _ = R._ganancias_mos(R._amp_mos(12, 8 * k, 4 * k, 300, rs=100), gm)
    _redondeo(a, "-10.5")


def _mos2():
    from academic_core.domain.circuits.circuits.dispositivos_ext import calc_mos_diseno
    d = calc_mos_diseno("1 mA", "20 V", "10 kohm", "2.7639320225 kohm", "0.0002", "1 V")
    vgs = F(d.valor["VGSQ"])
    rs = (6 - vgs) / m
    return vgs, rs, R._mos_newton(20, F("1.4") * 10 ** 6, F("0.6") * 10 ** 6, 10 * k, rs, F(2, 10 ** 4), 1)


@disc("13/14 T (MOS P2) V_DSQ", "6,77 V", "motor 7,24 V")
def test_mos2_vds_parcial():
    """PARCIAL: la R_S de entrada la despeja la prueba (``_mos2``)."""
    _redondeo(_mos2()[2]["VDS"], "6.77")


@disc("13/14 T (MOS P2) R_S1", "888 ohm", "motor 882 ohm con g_m exacta")
def test_mos2_rs1_parcial():
    """PARCIAL: R_S1 para |G_v| = 5 la despeja la prueba."""
    vgs = _mos2()[0]
    gm = 2 * F(2, 10 ** 4) * (vgs - 1)
    _redondeo((10 * k * gm - 5) / (5 * gm), "888")


@disc("11/12 P (MOS) d) G_v", "-3,15 (g_m = 0,63 mA/V)", "motor -5 con g_m = 1 mA/V del enunciado")
def test_mos1112_gv():
    g, _ = R._ganancias_mos(R._amp_mos(20, 2 * 10 ** 6, F(169, 100) * 10 ** 6, 10 * k, rs=5 * k, rl=10 * k), m, "o")
    _redondeo(g, "-3.15")


def _mos1():
    from academic_core.domain.circuits.circuits.dispositivos_ext import calc_mos_q_rs
    return calc_mos_q_rs("24 V", "500 kohm", "100 kohm", "1.2 kohm", "220 ohm", "0.01", "1 V")


@disc("MOS P1 I_D", "9,2 mA", "motor 9,258 mA")
def test_mos1_id():
    _redondeo(F(_mos1().valor["ID"]) / m, "9.2")


@disc("MOS P1 V_DS", "10,9 V", "motor 10,85 V")
def test_mos1_vds():
    _redondeo(F(_mos1().valor["VDS"]), "10.9")


@pytest.mark.parametrize("ig", ["-5", "8"])
@disc("Diodos P2 (v2)", "V_o = 2,5 I_g - 3 (directa) / 2,5 I_g + 7,5 (zener), sin R_s ni R_z", "motor con R_s = 2, R_z = 5 del enunciado")
def test_diodos_p2_oficial_omite_rs_rz(ig):
    ig = F(ig)
    impresa = R.oficial(F(5, 2) * ig - 3 if ig < F(-6, 5) else F(5, 2) * ig + F(15, 2))
    _, vo = R._diodo_p2(ig, 2, 5)
    assert vo == pytest.approx(impresa, abs=float(F(1, 20))), (float(vo), float(impresa))


def test_catalogo_cuenta():
    assert len(CATALOGO) == 17          # 10 discrepancias declaradas -> 17 pruebas (los puntos de diodos P2 se parametrizan)
