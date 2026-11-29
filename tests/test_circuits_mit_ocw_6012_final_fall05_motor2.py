# SPDX-License-Identifier: MIT
# datos: local-only (§19.1, D17): transcripción de examen; no se distribuye
"""MIT OCW 6.012 final de otono 2005 (``final_soln.pdf``, solucion manuscrita escaneada; huella en docs/labs/CIRCUITS_OCW_FUENTES_MANIFIESTO.md): P2(d), P3 y P4 resueltos por el MOTOR
(``dispositivos_ext.calc_is_diodo``, ``calc_dispositivos.calc_mos_ps`` y Math Lab ``edo``/``resolver``) y comparados con lo impreso (regla 11).

Sustituye pruebas heredadas con aritmetica propia de ``test_circuits_mit_ocw_6012_final_fall05.py``. Datos de la solucion (no los del enunciado del zip, que no coincide en P2).
Regla (2026-11-29, AGENTS.md regla 11): la prueba solo transcribe datos y figura; lo que la prueba todavia calcula por su cuenta se cataloga
PARCIAL y no cuenta como resuelto por el motor. Supuestos declarados: P2(d): kT/q = 25 mV es dato de la solucion y se pasa como tal (``vt``);
el area de emisor se da como el producto de las cotas de la figura (xj * W) y la multiplica el motor; base corta con WB = 0,15 um (ancho neutro del dato), emisor n+ 1e20 cm^-3 (no influye: el termino de huecos del emisor es despreciable). Tolerancias: las de la cifra impresa
(2 cifras: 3 %; gm: 0,1 %).
"""
from __future__ import annotations

import pytest

import academic_core.domain.circuits.mathlab as ML
from academic_core.domain.circuits.circuits import calc_dispositivos as D
from academic_core.domain.circuits.circuits import dispositivos_ext as X
from academic_core.domain.circuits.circuits import transitorio as TR
from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.units import parse_quantity as q
from fractions import Fraction
from academic_core.domain.circuits.mathlab import mvexpr as mx

CATALOGO = {
    "P2(d) Ic": ("Ic = 1,4e-7 A", "motor: calc_is_diodo (base corta; AE = xj*W y kT/q = 25 mV como datos)"),
    "P3 VSG6, gm6": ("1,28 V; 707 uS", "motor: calc_mos_ps con muCox y W/L (el motor calcula K)"),
    "P3 VBIAS": ("1,22 V", "PARCIAL: VBIAS = VDD - VSG6 lo resta la prueba (el circuito del espejo no esta transcrito)"),
    "P3 gm8": ("40 uS (impreso)", "DISCREPANCIA: el motor da 400 uS = sqrt(2*8*100u*100u); la cifra impresa es 10 veces menor (xfail estricto)"),
    "P3(f) Rout del seguidor": ("1 kohm", "motor: calc_mos_ps (Rout_seguidor = 1/gm)"),
    "P4 DRAM escritura": ("t(80 %) = 0,87 ns", "PARCIAL: la prueba plantea la EDO Cs dVs/dt = K(VDD-Vs-VT)^2 y su constante; falta transcribir el circuito para que lo simule el motor"),
    "P4 DRAM lectura": ("Vb = 0,22 V (impreso)", "DISCREPANCIA: el motor (transitorio del reparto de carga Cs = 50 fF a 2,3 V con CB = 500 fF) da 0,209 V; 2 cifras: 5 % (xfail estricto)"),
    "P2(f) xd": ("xd = 0,037 um", "motor: calc_mos_vaciamiento con VGB = -0,6 V y VFB = -0,95 V (el motor resta)"),
    "P2(f) AE": ("AE = 2,1e-8 cm2", "PARCIAL: AE = W*(xj - xd) lo calcula la prueba (geometria propia del problema)"),
    "P2(f) Ic": ("Ic = 0,13 uA (impreso)", "PARCIAL: el AE de entrada lo calcula la prueba; ademas, con AE(2f)/AE(2d) = 2,13/2,5 el motor da 0,12 uA (xfail estricto)"),
    "P2(g) VGS max": ("VGS < 0,25 V", "motor: calc_vt_cuerpo con VBS = +0,6 V"),
    "P3 resto": ("circuito CMOS con espejos", "NO SOPORTADO: circuito de la figura no reconstruido"),
}

BJT = ("20 cm2/s", "1 cm2/s", "10 um", "10 um", "1e17 cm^-3", "1e20 cm^-3")
BJT_KW = dict(ni="1e10 cm^-3", wp="0.15 um", wn="0.15 um", v="0.6 V", vt="25 mV")


def test_p2d_corriente_de_colector_del_bjt_lateral():
    # Dn = 20 cm2/s, Na = 1e17 cm^-3, WB = 0,15 um, emisor xj = 0,25 um por W = 10 um, VBE = 0,6 V, kT/q = 25 mV
    r = X.calc_is_diodo(*BJT, "0.25 um * 10 um", **BJT_KW)
    assert r.sello.veredicto == "verificado"
    assert float(r.valor["I"]) == pytest.approx(1.4e-7, rel=0.03)                       # impreso: 1,4e-7 A


def test_p3_vsg6_y_gm6():
    r = D.calc_mos_ps("100 uA", None, "1 V", mu_cox="50u", w_l="50")     # M6: W/L = 50, mu_p Cox = 50 uA/V2, |VTp| = 1 V
    assert r.sello.veredicto == "verificado"
    assert float(r.valor["Vgs"]) == pytest.approx(1.28, abs=0.005)                       # impreso: VSG6 = 1,28 V
    assert float(r.valor["gm"]) == pytest.approx(707e-6, rel=1e-3)                      # impreso: 707 uS


def test_p3_vbias_parcial():
    """PARCIAL: la resta VDD - VSG6 es de la prueba (ver CATALOGO)."""
    r = D.calc_mos_ps("100 uA", None, "1 V", mu_cox="50u", w_l="50")
    assert 2.5 - float(r.valor["Vgs"]) == pytest.approx(1.22, abs=0.005)                 # impreso: VBIAS = 1,22 V


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="DISCREPANCIA: la solucion imprime gm8 = 40 uS pero el motor da 400 uS")
def test_p3_gm8_impreso_frente_al_motor():
    r = D.calc_mos_ps("100 uA", None, "1 V", mu_cox="100u", w_l="8")    # M8: W/L = 8, mu_n Cox = 100 uA/V2
    assert float(r.valor["gm"]) == pytest.approx(40e-6, rel=0.05)


def test_p3f_resistencia_de_salida_del_seguidor_de_fuente():
    r = D.calc_mos_ps("200 uA", None, "1 V", mu_cox="100u", w_l="25")   # M12: W/L = 25, mu_n Cox = 100 uA/V2; Io = 200 uA
    assert float(r.valor["Rout_seguidor"]) == pytest.approx(1e3, rel=1e-3)              # impreso: Rout = 1/gm12 = 1 kohm


def _ode():
    r = ML.calcular(ML.Peticion("edo", {"calculo": "pvi", "ecuacion": "y'=a*(2.3-y)^2", "iniciales": ["0"]}))
    assert r.sello.verdict == "verificado"
    return mx.parse(r.exacto.split("=", 1)[1].split("(t")[0].strip().replace("·", "*"))


def test_p4_dram_escritura_parcial():
    """PARCIAL: la EDO y su constante las plantea la prueba (ver CATALOGO); el motor solo integra."""
    y = _ode()
    a = (4 / 2) * 50e-6 / 50e-15
    assert mx.valor_real(y, {"a": a, "t": 0.87e-9}) / 2.3 == pytest.approx(0.8, rel=0.01)      # impreso: t(80 %) = 0,87 ns


def _reparto_de_carga():
    """Cs = 50 fF cargado a 2,3 V se conecta a la linea de bit CB = 500 fF descargada a traves del
    transistor de acceso, que conduce (como resistencia: su valor no cambia el valor final)."""
    c = Circuit("dram-lectura")
    c.add(Component("C1", "C", q("50 fF"), {"1": "s", "2": "0"}))
    c.add(Component("C2", "C", q("500 fF"), {"1": "b", "2": "0"}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "s", "2": "b"}))
    sol = TR.solve_transitorio([TR.Tramo(c, Fraction(0), None)], "C2",
                               TR.EstadoInicial("valores", valores={"C1": Fraction(23, 10), "C2": Fraction(0)}))
    assert sol.exacto
    return float(sol.tramos[-1].xinf)


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="DISCREPANCIA: el motor da Vb = 0,209 V; la solucion imprime 0,22 V (5 %)")
def test_p4_dram_lectura_de_un_1():
    assert _reparto_de_carga() == pytest.approx(0.22, rel=0.03)                        # impreso: 0,22 V


def test_p4_dram_lectura_valor_del_motor():
    """No es la comparacion oficial (esa es la xfail de arriba): fija lo que da el motor."""
    assert _reparto_de_carga() == pytest.approx(23 / 110, rel=1e-12)


def test_catalogo_cuenta_honestamente():
    ok = [k for k, v in CATALOGO.items() if v[1].startswith("motor")]
    pa = [k for k, v in CATALOGO.items() if v[1].startswith("PARCIAL")]
    di = [k for k, v in CATALOGO.items() if v[1].startswith("DISCREPANCIA")]
    ns = [k for k, v in CATALOGO.items() if v[1].startswith("NO SOPORTADO")]
    assert len(ok) + len(pa) + len(di) + len(ns) == len(CATALOGO) == 12
    assert (len(ok), len(pa), len(di), len(ns)) == (5, 4, 2, 1)        # 2026-11-29: regla «la prueba no calcula»


# -- P2(f)(g) ------------------------------------------------------------------------------------
# Datos de la SOLUCION (no del enunciado del zip, que da otros): Cox = 2,3e-7 F/cm2, gamma = 0,79 V^1/2,
# eps_s = 1,05e-12 F/cm (eps_r = 11,9), VT0 = 0,6 V, 2*phi_p = 0,8 V; VFB = -0,95 V es la respuesta oficial de
# (2c), arrastrada como dato. Con VXW = 0 V y VBE = 0,6 V la puerta queda 0,6 V por debajo del cuerpo: VGB = -0,6 V.

def _xd_2f():
    r = X.calc_mos_vaciamiento("2.3e-7 F/cm2", "0.79", "-0.6 V", eps_s="11.9", vfb="-0.95 V")
    assert r.sello.veredicto == "verificado"
    return float(r.valor["xd"])                          # m


def test_p2f_vaciamiento_bajo_la_puerta():
    assert _xd_2f() * 1e6 == pytest.approx(0.037, rel=0.02)                              # impreso: 0,037 um


def test_p2f_area_de_emisor_parcial():
    """PARCIAL: W*(xj - xd) lo calcula la prueba (ver CATALOGO)."""
    ae = 10e-4 * (0.25e-4 - _xd_2f() * 1e2)
    assert ae == pytest.approx(2.1e-8, rel=0.03)                                         # impreso: 2,1e-8 cm2


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="PARCIAL y DISCREPANCIA: con AE(2f) el motor da 0,12 uA, no 0,13 uA")
def test_p2f_corriente_de_colector_con_el_emisor_recortado_parcial():
    ae = 10e-4 * (0.25e-4 - _xd_2f() * 1e2)
    r = X.calc_is_diodo(*BJT, f"{ae} cm2", **BJT_KW)
    assert float(r.valor["I"]) == pytest.approx(0.13e-6, rel=0.03)                     # impreso: 0,13 uA


def test_p2g_tension_de_puerta_maxima_con_el_bjt_en_directa():
    r = X.calc_vt_cuerpo("0.6 V", "0.79", "0.8 V", "0.6 V")
    assert r.sello.veredicto == "verificado"
    assert float(r.valor["Vt"]) == pytest.approx(0.25, abs=0.005)                       # impreso: 0,25 V
