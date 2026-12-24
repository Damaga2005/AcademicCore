# SPDX-License-Identifier: MIT
"""CI-35: polarización y pequeña señal del BJT (CCE-21/26, AC-12/43, DEV-22/24/25).

Oráculos: aritmética de libro escrita aparte, scipy (raíces de la ecuación implícita del
punto Q con Ebers–Moll completo) y numpy (respuesta en frecuencia del circuito completo).
"""
import math
from decimal import Decimal

import numpy as np
import pytest
from scipy.optimize import brentq

from academic_core.domain.circuits.circuits import polarizacion_bjt as p
from academic_core.domain.circuits.circuits.contrato import VERIFICADO, EntradaInvalida

F = float


def v(r, k):
    x = r.valor[k]
    return F(x) if isinstance(x, Decimal) else x


# --- polarización -----------------------------------------------------------------------
def test_base_fija_libro():
    r = p.calc_bjt_polarizacion("12 V", "2 kohm", "100", rb="400 kohm")
    assert r.sello.veredicto == VERIFICADO
    ib = (12 - 0.7) / 400e3
    assert v(r, "IB") == pytest.approx(ib, rel=1e-12)
    assert v(r, "IC") == pytest.approx(100 * ib, rel=1e-12)
    assert v(r, "VCE") == pytest.approx(12 - 100 * ib * 2e3, rel=1e-12)
    assert r.valor["region"] == "activa"
    # sensibilidad a β de la base fija: S = 1 (IC ∝ β)
    assert v(r, "estabilidad_beta") == pytest.approx(1.0, rel=1e-6)


def test_realimentacion_colector_oraculo_implicito():
    r = p.calc_bjt_polarizacion("12 V", "2 kohm", "100", rb="200 kohm", topologia="realimentacion")
    assert r.sello.veredicto == VERIFICADO
    # ecuación implícita independiente: Vcc = (IC+IB)RC + IB·RF + VBE
    f = lambda ic: 12 - (ic + ic / 100) * 2e3 - (ic / 100) * 200e3 - 0.7
    assert v(r, "IC") == pytest.approx(brentq(f, 0, 6e-3), rel=1e-9)
    assert v(r, "estabilidad_beta") < 1.0                  # la realimentación estabiliza


def test_divisor_y_estabilidad():
    r = p.calc_bjt_polarizacion("12 V", "2 kohm", "100", rb="40 kohm", re="1 kohm", topologia="divisor",
                                r2="10 kohm")
    assert r.sello.veredicto == VERIFICADO
    vth, rth = 12 * 10 / 50, 40 * 10 / 50 * 1e3
    ib = (vth - 0.7) / (rth + 101 * 1e3)
    assert v(r, "IC") == pytest.approx(100 * ib, rel=1e-12)
    assert v(r, "estabilidad_beta") < 0.1


def test_saturacion_y_corte_y_dominio():
    s = p.calc_bjt_polarizacion("12 V", "5 kohm", "200", rb="100 kohm")
    assert s.valor["region"] == "saturación" and s.sello.veredicto != VERIFICADO
    assert v(s, "VCE") == pytest.approx(0.2)
    assert v(s, "IC") < 200 * (12 - 0.7) / 100e3           # IC < β·IB
    c = p.calc_bjt_polarizacion("0.5 V", "1 kohm", "100", rb="10 kohm")
    assert c.valor["region"] == "corte" and v(c, "IC") == 0
    for malo in (dict(rb=None), dict(topologia="otra", rb="1 kohm"), dict(topologia="divisor", rb="1 kohm")):
        with pytest.raises(EntradaInvalida):
            p.calc_bjt_polarizacion("12 V", "2 kohm", "100", **malo)


# --- diseño -------------------------------------------------------------------------------
def test_diseno_ida_y_vuelta_y_oraculo():
    r = p.calc_bjt_diseno("12 V", "2 mA", "5 V", "100")
    assert r.sello.veredicto == VERIFICADO
    ie = 2e-3 * 101 / 100
    assert v(r, "RE") == pytest.approx(1.2 / ie, rel=1e-12)
    assert v(r, "RC") == pytest.approx((12 - 5 - 1.2) / 2e-3, rel=1e-12)
    ib = 2e-5
    assert v(r, "R2") == pytest.approx(1.9 / (10 * ib), rel=1e-12)
    assert v(r, "R1") == pytest.approx((12 - 1.9) / (11 * ib), rel=1e-12)
    for malo in (("12 V", "2 mA", "12 V", "100"), ("12 V", "2 mA", "0.1 V", "100"), ("12 V", "2 mA", "5 V", "0")):
        with pytest.raises(EntradaInvalida):
            p.calc_bjt_diseno(*malo)


# --- región -------------------------------------------------------------------------------
@pytest.mark.parametrize("vb,ve,vc,pol,esp", [
    ("0.7 V", "0 V", "5 V", "NPN", "activa directa"), ("0.7 V", "0 V", "0 V", "NPN", "saturación"),
    ("0 V", "0 V", "5 V", "NPN", "corte"), ("0.7 V", "0.7 V", "0 V", "NPN", "activa inversa"),
    ("4.3 V", "5 V", "0 V", "PNP", "activa directa"), ("4.3 V", "5 V", "5 V", "PNP", "saturación"),
    ("5 V", "5 V", "0 V", "PNP", "corte"),
])
def test_region(vb, ve, vc, pol, esp):
    r = p.clasifica_region_bjt(vb, ve, vc, pol)
    assert r["region"] == esp and r["invariante_espejo"]


def test_region_frontera_y_dominio():
    assert p.clasifica_region_bjt("0.6 V", "0 V", "5 V")["region"] == "activa directa"    # V_BE = Vγ
    assert p.clasifica_region_bjt("0.5999 V", "0 V", "5 V")["region"] == "corte"
    with pytest.raises(EntradaInvalida):
        p.clasifica_region_bjt("0 V", "0 V", "0 V", "JFET")


# --- EC / CC / BC -------------------------------------------------------------------------
def test_ec_libro_y_exacto():
    r = p.calc_bjt_configuraciones("ec", "0.04", "100", "3 kohm", "500 ohm", "1 kohm", "5 kohm", "20 kohm")
    assert r.sello.veredicto == VERIFICADO
    rpi = 2500.0
    rin = (rpi + 101 * 500) * 20e3 / (rpi + 101 * 500 + 20e3)
    assert v(r, "Rin") == pytest.approx(rin, rel=1e-12)
    av = -100 * (3e3 * 5e3 / 8e3) / (rpi + 101 * 500)
    assert v(r, "Av") == pytest.approx(av, rel=1e-12)
    assert v(r, "Avs") == pytest.approx(av * rin / (rin + 1e3), rel=1e-12)
    assert v(r, "Rout") == pytest.approx(3000.0)


def test_cc_y_bc_propiedades():
    cc = p.calc_bjt_configuraciones("cc", "0.04", "100", "inf", "2 kohm", "1 kohm", "1 kohm", "20 kohm")
    assert cc.sello.veredicto == VERIFICADO
    assert 0 < v(cc, "Av") < 1 and v(cc, "Rout") < 100        # seguidor
    rel = 2000.0 * 1000 / 3000                     # R_E ∥ R_L
    assert v(cc, "Av") == pytest.approx(101 * rel / (2500 + 101 * rel), rel=1e-12)
    bc = p.calc_bjt_configuraciones("bc", "0.04", "100", "3 kohm", "2 kohm", "100 ohm", "5 kohm")
    assert bc.sello.veredicto == VERIFICADO
    assert v(bc, "Av") == pytest.approx(0.04 * 3e3 * 5e3 / 8e3, rel=1e-12) and v(bc, "Av") > 0
    assert v(bc, "Rin") < 30                                   # ≈ r_e ∥ R_E
    # R_L → ∞ y R_s → 0 recuperan A_vo y R_in
    ec = p.calc_bjt_configuraciones("ec", "0.04", "100", "3 kohm", "0 ohm", "0 ohm", "inf")
    assert v(ec, "Av") == pytest.approx(-0.04 * 3e3) and v(ec, "Avs") == pytest.approx(v(ec, "Av"))


def test_configuraciones_dominio():
    for args in (("xx", "0.04", "100"), ("ec", "0", "100", "1 kohm"), ("ec", "0.04", "100", "inf"),
                 ("cc", "0.04", "100", "inf", "inf"), ("bc", "0.04", "100", "1 kohm", "inf")):
        with pytest.raises(EntradaInvalida):
            p.calc_bjt_configuraciones(*args)


# --- frecuencias --------------------------------------------------------------------------
def _respuesta_numpy(w, gm=0.04, rpi=2500.0, rs=1e3, rb=10e3, rc=3e3, re=1e3, rl=5e3, c1=10e-6, c2=10e-6,
                     ce=100e-6, cpi=10e-12, cmu=2e-12):
    """Respuesta v_o/v_s con numpy (complejo float) — oráculo independiente del Fraction de producción."""
    jw = 1j * w
    Y = np.zeros((5, 5), dtype=complex)

    def st(i, j, y):
        Y[i, i] += y
        if j is not None:
            Y[j, j] += y
            Y[i, j] -= y
            Y[j, i] -= y
    ns, b, e, c, o = range(5)
    st(ns, None, 1 / rs); st(ns, b, jw * c1); st(b, None, 1 / rb); st(b, e, 1 / rpi + jw * cpi)
    st(b, c, jw * cmu); st(e, None, 1 / re + jw * ce); st(c, None, 1 / rc); st(c, o, jw * c2)
    st(o, None, 1 / rl)
    Y[c, b] += gm; Y[c, e] -= gm; Y[e, b] -= gm; Y[e, e] += gm
    rhs = np.zeros(5, dtype=complex); rhs[ns] = 1 / rs
    return abs(np.linalg.solve(Y, rhs)[o])


def test_frecuencias_contra_numpy():
    r = p.calc_frecuencias_bjt("0.04", "100", "1 kohm", "10 kohm", "3 kohm", "1 kohm", "5 kohm",
                               "10 uF", "10 uF", "100 uF", "10 pF", "2 pF")
    assert r.sello.veredicto == VERIFICADO
    w = np.logspace(0, 9, 4000)
    h = np.array([_respuesta_numpy(x) for x in w])
    mid = h.max()
    idx = np.where(h >= mid / np.sqrt(2))[0]
    fl_np, fh_np = w[idx[0]] / (2 * math.pi), w[idx[-1]] / (2 * math.pi)
    assert v(r, "fL_exacta") == pytest.approx(fl_np, rel=5e-3)        # rejilla log de 4000 puntos
    assert v(r, "fH_exacta") == pytest.approx(fh_np, rel=5e-3)
    assert abs(v(r, "fL") - fl_np) / fl_np < 0.15 and abs(v(r, "fH") - fh_np) / fh_np < 0.05
    assert v(r, "Cin") > 10e-12 + 2e-12                                # Miller multiplica C_μ


def test_frecuencias_dominio_y_sin_polo_dominante():
    with pytest.raises(EntradaInvalida):
        p.calc_frecuencias_bjt("0.04", "100", "1 kohm", "10 kohm", "3 kohm", "1 kohm", "5 kohm",
                               "0 F", "10 uF", "100 uF", "10 pF", "2 pF")
    # bandas solapadas (C enormes → f_L ≈ ; C_π gigantes → f_H bajísima): no se certifica
    r = p.calc_frecuencias_bjt("0.04", "100", "1 kohm", "10 kohm", "3 kohm", "1 kohm", "5 kohm",
                               "1 nF", "1 nF", "1 nF", "10 nF", "10 nF")
    assert r.sello.veredicto != VERIFICADO


def test_emisor_comun_sin_re_es_con_el_emisor_a_masa():
    """Sin R_E ni R_s (sus valores por defecto) daba ZeroDivisionError."""
    sin, cero = p.calc_bjt_configuraciones("ec", "40 mS", "100", "3k"), p.calc_bjt_configuraciones("ec", "0.04", "100", "3k", "0 ohm")
    assert sin.sello.ok and sin.valor == cero.valor
    assert sin.valor["Av"] == Decimal("-120") and sin.valor["Rin"] == 2500 and sin.valor["Rout"] == 3000


def test_gm_admite_su_unidad_en_todas_las_etapas():
    args = ("100", "1k", "8.2k", "3k", "1k", "10k", "1 uF", "1 uF", "100 uF", "20 pF", "2 pF")
    assert p.calc_frecuencias_bjt("40 mS", *args).valor == p.calc_frecuencias_bjt("0.04", *args).valor
