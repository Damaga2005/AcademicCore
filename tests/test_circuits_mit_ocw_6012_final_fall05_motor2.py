# SPDX-License-Identifier: MIT
# datos: local-only (§19.1, D17): transcripción de examen; no se distribuye
"""MIT OCW 6.012 final de otono 2005 (``final_soln.pdf``, solucion manuscrita escaneada; huella en docs/labs/CIRCUITS_OCW_FUENTES_MANIFIESTO.md): P2(d), P3 y P4 resueltos por el MOTOR
(``dispositivos_ext.calc_is_diodo``, ``calc_dispositivos.calc_mos_ps`` y Math Lab ``edo``/``resolver``) y comparados con lo impreso (regla 11).

Sustituye pruebas heredadas con aritmetica propia de ``test_circuits_mit_ocw_6012_final_fall05.py``. Datos de la solucion (no los del enunciado del zip, que no coincide en P2).
Supuestos declarados: P2(d): el motor fija kT/q a la temperatura; la solucion usa kT/q = 25 mV, que corresponde a T = 290,1 K (se pasa esa T, deducida del dato, no del resultado);
base corta con WB = 0,15 um (ancho neutro del dato), emisor n+ 1e20 cm^-3 (no influye: el termino de huecos del emisor es despreciable). Tolerancias: las de la cifra impresa
(2 cifras: 3 %; gm: 0,1 %).
"""
from __future__ import annotations

import pytest

import academic_core.domain.circuits.mathlab as ML
from academic_core.domain.circuits.circuits import calc_dispositivos as D
from academic_core.domain.circuits.circuits import dispositivos_ext as X
from academic_core.domain.circuits.mathlab import mvexpr as mx

CATALOGO = {
    "P2(d) Ic": ("Ic = 1,4e-7 A", "motor: calc_is_diodo (base corta)"),
    "P3 VSG6, VBIAS, gm6": ("1,28 V; 1,22 V; 707 uS", "motor: calc_mos_ps"),
    "P3 gm8": ("40 uS (impreso)", "DISCREPANCIA: calc_mos_ps da 400 uS = sqrt(2*8*100u*100u); la cifra impresa es 10 veces menor (xfail estricto)"),
    "P3(f) Rout del seguidor": ("1 kohm", "motor: calc_mos_ps"),
    "P4 DRAM escritura": ("t(80 %) = 0,87 ns", "motor: mathlab edo"),
    "P4 DRAM lectura": ("Vb = 0,22 V (0,209 V con 115 fC)", "motor: mathlab resolver"),
    "P2(f) xd, AE": ("xd = 0,037 um; AE = 2,1e-8 cm2", "motor: calc_mos_vaciamiento (2026-11-28)"),
    "P2(f) Ic": ("Ic = 0,13 uA (impreso)", "DISCREPANCIA: con AE(2f)/AE(2d) = 2,13/2,5 el motor da 0,12 uA; la solucion divide por 2,3e-8 en vez de su propio AE(2d) = 2,5e-8 (xfail estricto)"),
    "P2(g) VGS max": ("VGS < 0,25 V", "motor: calc_vt_cuerpo con VBS = +0,6 V (2026-11-28; antes NO SOPORTADO: calc_umbral_mos rechazaba VSB < 0)"),
    "P3 resto": ("circuito CMOS con espejos", "NO SOPORTADO: circuito de la figura no reconstruido"),
}


def test_p2d_corriente_de_colector_del_bjt_lateral():
    # Dn = 20 cm2/s, Na = 1e17 cm^-3, WB = 0,15 um, AE = xj W = 0,25 um * 10 um = 2,5e-8 cm2, VBE = 0,6 V
    r = X.calc_is_diodo("20 cm2/s", "1 cm2/s", "10 um", "10 um", "1e17 cm^-3", "1e20 cm^-3", "2.5e-8 cm2", ni="1e10 cm^-3",
                        wp="0.15 um", wn="0.15 um", v="0.6 V", t="290.1 K")
    assert r.sello.veredicto == "verificado"
    assert float(r.valor["I"]) == pytest.approx(1.4e-7, rel=0.03)                       # impreso: 1,4e-7 A


def test_p3_polarizacion_del_espejo_y_gm6():
    r = D.calc_mos_ps("100 uA", "1.25m", "1 V")               # M6: W/L = 50, mu_p Cox = 50 uA/V2 -> K = 1/2 * 50 * 50u = 1,25 mA/V2, |VTp| = 1 V
    assert r.sello.veredicto == "verificado"
    vsg6 = float(r.valor["Vov"]) + 1.0
    assert vsg6 == pytest.approx(1.283, abs=0.002) and 2.5 - vsg6 == pytest.approx(1.22, abs=0.005)    # impreso: VBIAS = 1,22 V
    assert float(r.valor["gm"]) == pytest.approx(707e-6, rel=1e-3)                      # impreso: 707 uS


@pytest.mark.xfail(strict=True, reason="DISCREPANCIA: la solucion imprime gm8 = 40 uS pero sqrt(2*8*100u*100u) = 400 uS; el motor da 400 uS")
def test_p3_gm8_impreso_frente_al_motor():
    r = D.calc_mos_ps("100 uA", "0.4m", "1 V")                # M8: W/L = 8, mu_n Cox = 100 uA/V2 -> K = 1/2 * 8 * 100u = 0,4 mA/V2
    assert float(r.valor["gm"]) == pytest.approx(40e-6, rel=0.05)


def test_p3f_resistencia_de_salida_del_seguidor_de_fuente():
    r = D.calc_mos_ps("200 uA", "1.25m", "1 V")               # M12: W/L = 25, mu_n Cox = 100 uA/V2 -> K = 1/2 * 25 * 100u; Io = 200 uA
    assert 1 / float(r.valor["gm"]) == pytest.approx(1e3, rel=1e-3)                    # impreso: Rout = 1/gm12 = 1 kohm


def _ode():
    r = ML.calcular(ML.Peticion("edo", {"calculo": "pvi", "ecuacion": "y'=a*(2.3-y)^2", "iniciales": ["0"]}))
    assert r.sello.verdict == "verificado"
    return mx.parse(r.exacto.split("=", 1)[1].split("(t")[0].strip().replace("·", "*"))


def test_p4_dram_escritura_de_un_1():
    # Cs dVs/dt = K (VDD - Vs - VT)^2 con VDD - VT = 2,3 V; a = K/Cs = (4/2)*50u/50f = 2e9 (datos); y(0) = 0
    y = _ode()
    a = (4 / 2) * 50e-6 / 50e-15
    assert mx.valor_real(y, {"a": a, "t": 0.87e-9}) / 2.3 == pytest.approx(0.8, rel=0.01)      # impreso: t(80 %) = 0,87 ns
    v100 = mx.valor_real(y, {"a": a, "t": 100e-9})
    assert 2.0 < v100 < 2.3                                                            # no alcanza 2,3 V en tiempo finito (limite asintotico)


def test_p4_dram_lectura_de_un_1():
    vb = float(mx.valor_real(mx.parse(ML.calcular(ML.Peticion("resolver", "x*(50+500)=50*2.3")).exacto[0]), {}))   # Vb (Cs + CB) = Cs Vs, en fF y V
    assert vb == pytest.approx(0.209, abs=1e-3) and abs(vb - 0.22) < 0.015            # impreso 0,22 V (con 115 fC exactos 0,209 V)


def test_catalogo_cuenta_honestamente():
    ok = [k for k, v in CATALOGO.items() if v[1].startswith("motor")]
    di = [k for k, v in CATALOGO.items() if v[1].startswith("DISCREPANCIA")]
    ns = [k for k, v in CATALOGO.items() if v[1].startswith("NO SOPORTADO")]
    assert (len(ok), len(di), len(ns)) == (7, 2, 1)        # 2026-11-28: P2(f)(g) pasan al motor


# -- P2(f)(g) (2026-11-28) ------------------------------------------------------------------------
# Datos de la SOLUCION (no del enunciado del zip, que da otros): Cox = 2,3e-7 F/cm2, gamma = 0,79 V^1/2,
# eps_s = 1,05e-12 F/cm (eps_r = 11,9), VT0 = 0,6 V, 2*phi_p = 0,8 V; VFB = -0,95 V es la respuesta oficial de
# (2c), arrastrada como dato (el motor daria otro phi para el poli n+: la solucion usa el «0,55 V habitual»).
# Con VXW = 0 V y VBE = 0,6 V: VGB = VX - VZ = -0,6 V, asi que V_GB - V_FB = 0,35 V.

def _xd_2f():
    r = X.calc_mos_vaciamiento("2.3e-7 F/cm2", "0.79", "0.35 V", eps_s="11.9")
    assert r.sello.veredicto == "verificado"
    return float(r.valor["xd"])                          # m


def test_p2f_vaciamiento_bajo_la_puerta_y_area_de_emisor():
    xd = _xd_2f()
    assert xd * 1e6 == pytest.approx(0.037, rel=0.02)                                    # impreso: 0,037 um
    ae = 10e-4 * (0.25e-4 - xd * 1e2)                     # cm2: W*(xj - xd)
    assert ae == pytest.approx(2.1e-8, rel=0.03)                                         # impreso: 2,1e-8 cm2


@pytest.mark.xfail(strict=True, reason="DISCREPANCIA: la solucion escala 0,14 uA por 2,1e-8/2,3e-8; su AE(2d) es 2,5e-8, "
                                       "y con ella el motor da 0,12 uA, no 0,13 uA")
def test_p2f_corriente_de_colector_con_el_emisor_recortado():
    ae = 10e-4 * (0.25e-4 - _xd_2f() * 1e2)
    r = X.calc_is_diodo("20 cm2/s", "1 cm2/s", "10 um", "10 um", "1e17 cm^-3", "1e20 cm^-3", f"{ae} cm2",
                        ni="1e10 cm^-3", wp="0.15 um", wn="0.15 um", v="0.6 V", t="290.1 K")
    assert float(r.valor["I"]) == pytest.approx(0.13e-6, rel=0.03)                     # impreso: 0,13 uA


def test_p2g_tension_de_puerta_maxima_con_el_bjt_en_directa():
    r = X.calc_vt_cuerpo("0.6 V", "0.79", "0.8 V", "0.6 V")
    assert r.sello.veredicto == "verificado"
    assert float(r.valor["Vt"]) == pytest.approx(0.25, abs=0.005)                       # impreso: 0,25 V
