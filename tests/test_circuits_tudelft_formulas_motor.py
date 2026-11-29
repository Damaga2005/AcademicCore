# SPDX-License-Identifier: MIT
# datos: local-only (§19.1, D17): transcripción de examen; no se distribuye
"""TU Delft ET4252 (Q1 VCO, Q2(b) circuitos translineales, Q3 integradores DTL) y ET4119 (P1.3 condensador, THD) resueltos por el MOTOR (Math Lab ``complejo``/``resolver``) y comparados
con las cifras impresas en las soluciones de los examenes (regla 11; fuentes en docs/labs/CIRCUITS_OCW_FUENTES_MANIFIESTO.md, seccion TU Delft).

Revision 2026-11-29 (regla «el motor resuelve el examen, la prueba solo comprueba»): TODO el fichero es PARCIAL (y aqui, no en
``test_circuits_tudelft_et4252.py``, retirado por repetir Q1-Q3, constan los apartados de ET4252 de formula).
Alcance honesto: no hay calculadora de dominio de VCO, translineales ni DTL; el Math Lab evalua la cadena de formulas impresa o resuelve la ecuacion de lazo/transferencia (despeje de Iout)
y se compara con lo impreso. Las ecuaciones usan letras sueltas (el Math Lab lee ``CU`` como C·U). Tolerancias: 6 % en el VCO (cifras impresas a 2 cifras), la de la ultima cifra en el resto.
"""
from __future__ import annotations

import math

import pytest

from _ml_eval import calc, ev, evr, resuelve
from academic_core.domain.circuits.mathlab import mvexpr as mx

CATALOGO = {k: ("formulas impresas", "PARCIAL: la prueba escribe la cadena de formulas o la ecuacion de la solucion; el Math Lab solo la evalua o despeja") for k in (
    "ET4252 Q1 VCO x4", "ET4252 Q1 Q total y tolerancias", "ET4252 Q2(b) x4", "ET4252 Q3 DTL (2 despejes)", "ET4119 P1.3", "ET4119 THD")}
KT = "1.38e-23*300"
VT = 0.0259


def _vco(f0, pn_db, df, vs, q_tk, a, k_c):
    """Cadena impresa evaluada por el motor: GTK >= (1+A) kT/(Q^2 vs^2) (f0/df)^2/Lmax; L = 1/(2 w0 Q GTK); C = k_c/(w0^2 2L); Itail = pi GTK vs/2."""
    w0 = f"(2*pi*{f0!r})"
    gtk = evr(f"(1+{a!r})*{KT}/({q_tk!r}^2*{vs!r}^2)*({f0!r}/{df!r})^2/(10^({pn_db!r}/10))")
    ind = evr(f"1/(2*{w0}*{q_tk!r}*{gtk!r})")
    c = evr(f"{k_c!r}/({w0}^2*(2*{ind!r}))")
    return gtk, ind, c, evr(f"pi*{gtk!r}*{vs!r}/2")


EXAMENES = {
    "2007-08-30": ((5.7e9, -80, 1e6, 0.4, 19.2, 4, 4), (1.14e-6, 0.64e-6, 2.4e-15, 0.72e-6)),
    "2008-01-23": ((7.2e9, -100, 1e6, 0.4, 12.0, 5, 2), (5.6e-4, 1.6e-9, 0.30e-12, 0.35e-3)),
    "2008-08-28": ((7.2e9, -120, 10e6, 0.4, 10.0, 7, 2), (1.1e-3, 1.0e-9, 0.47e-12, 0.67e-3)),
    "2009-01-21": ((1.8e9, -120, 10e6, 0.4, 10.0, 5, 4), (5.0e-5, 88e-9, 0.18e-12, 31e-6)),
}


@pytest.mark.parametrize("examen", sorted(EXAMENES))
def test_q1_vco_cifras_impresas_parcial(examen):
    args, impresos = EXAMENES[examen]
    for calculado, impreso in zip(_vco(*args), impresos):
        assert abs(calculado - impreso) / impreso < 0.06, (examen, calculado, impreso)


@pytest.mark.parametrize("examen", sorted(EXAMENES))
def test_q1_vco_ganancia_de_lazo_y_amplitud_parcial(examen):
    args, _ = EXAMENES[examen]
    gtk, _, _, itail = _vco(*args)
    assert evr(f"2*{itail!r}/(pi*{gtk!r})") == pytest.approx(0.4, rel=1e-9)                # vs = 2 Itail/(pi GTK) = 0,4 V
    ganancia = evr(f"{itail!r}/(4*{VT}*{gtk!r})")
    assert ganancia >= 1 and abs(ganancia - 6.08) < 0.1                                     # = pi vs/(8 VT) = 6,07: impreso 6,1; 6,0; -; 6


def test_q1_vco_el_factor_de_ruido_es_1_mas_A_parcial():
    args, impresos = EXAMENES["2007-08-30"]
    f0, pn, df, vs, q_tk, a, k_c = args
    mal = _vco(f0, pn, df, vs, q_tk, a - 1, k_c)[0]                                         # usar A en vez de (1 + A)
    assert abs(mal - impresos[0]) / impresos[0] > 0.1


def test_q1_q_total_de_la_tanque_y_tolerancias_parcial():
    assert evr("1/(1/30+3/(4*40))") == pytest.approx(19.2, rel=1e-12)                       # 2007
    q09 = evr("1/(1/15+7/(8*30))")
    assert q09 == pytest.approx(240 / 23, rel=1e-12) and abs(q09 - 10.43) < 0.01 and abs(q09 - 10) / 10 < 0.05
    assert evr("1/(1/20+1/30)") == pytest.approx(12.0) and evr("1/(1/15+1/30)") == pytest.approx(10.0)
    # tolerancias del 10 %: 1/2 = s*s*(s - d)/(2 s - d) se resuelve en d con s = 1,1 y 0,9 (impresos +33 % y -55 %)
    for s, impreso in (("11/10", 0.33), ("9/10", -0.55)):
        assert resuelve(f"1/2=({s})*({s})*(({s})-d)/(2*({s})-d)", "d")[0] == pytest.approx(impreso, abs=0.01)
    assert abs(evr("1/1.21-1") + 0.174) < 1e-3 and abs(evr("1/0.81-1") - 0.2346) < 1e-3
    assert abs(abs(evr("1/1.21-1")) - 0.20) < 0.03 and abs(abs(evr("1/0.81-1")) - 0.20) < 0.04   # «aprox. 20 %»


def test_q2b_translineales_parcial():
    assert evr("sqrt(5^2-3^2)") == 4.0                                                      # 2007: Io = sqrt(I1^2 - I2^2) con (5, 3)
    iout = evr("sqrt(4*2^2+3^2)")                                                           # 2008-01: Iout = sqrt(4 Io^2 + Iin^2)
    assert iout == 5.0 and evr("(5-3)/2") == 1.0 and evr(f"{VT}/((1+4)*1e-3)") == pytest.approx(5.18, abs=0.01)   # I1 = 1, I2 = 4 mA, RL = 5,18
    io2 = evr("sqrt(1^2+1^2)")                                                              # 2008-08: Iout = sqrt(Ix^2 + Iy^2)
    assert evr(f"{VT}/({io2!r}*1e-3)") == pytest.approx(18.3, abs=0.1)
    assert evr(f"{VT}/(3e-3)") == pytest.approx(8.63, abs=0.05) and abs(evr(f"{VT}/(3e-3)") - 8.6) < 0.05   # 2009: RL = VT/I2, I2 = (Io + Iin)/2 = 3 mA


@pytest.mark.parametrize("zz,pp,cc", [(3, 1, 2), (5, 2, 7)])
def test_q3_despejes_de_iout_parcial(zz, pp, cc):
    # (1) (Iin + (Ip/Iz) Iout) Iz = Ip Iout + C UT s Iout -> Iout/Iin = Iz/(s C UT)   (letras: I = Iin, O = Iout, Z = Iz, P = Ip, C = C·UT, s)
    r = calc("resolver", {"ecuacion": f"(I+({pp}/{zz})*O)*{zz}={pp}*O+s*{cc}*O", "var": "O"}, ("verificado",)).exacto[0]
    e = mx.parse(r.split("=", 1)[1].replace("·", "*"))
    for s in (0.5, 2.0, 7.0):
        assert mx.valor_real(e, {"I": 1.0, "s": s}) == pytest.approx(zz / (s * cc), rel=1e-9)         # integrador ideal
    # (2) Iin = Iout + s C UT/Io Iout -> H = 1/(1 + s C UT/Io)
    r = calc("resolver", {"ecuacion": f"I=O+s*{cc}/{zz}*O", "var": "O"}, ("verificado",)).exacto[0]
    e = mx.parse(r.split("=", 1)[1].replace("·", "*"))
    for s in (0.5, 2.0, 7.0):
        assert mx.valor_real(e, {"I": 1.0, "s": s}) == pytest.approx(1 / (1 + s * cc / zz), rel=1e-9)


def test_et4119_p1_3_condensador_por_balance_de_carga_parcial():
    L, io, d1, vin, vo, ts = "78.75e-6", "4", "0.307", "200", "500", "1/20e3"
    t1 = evr(f"{d1}*{ts}")
    assert t1 * 1e6 == pytest.approx(15.37, abs=0.05)                                        # impreso t1 = 15,37 us
    ipk = evr(f"{vin}*{t1!r}/{L}")
    t2 = evr(f"{t1!r}+({ipk!r}-{io})*{L}/({vo}-{vin})")
    assert t2 * 1e6 == pytest.approx(24.567, abs=0.05)                                       # impreso t2 = 24,567 us
    q = evr(f"0.5*({ipk!r}-{io})*({t2!r}-{t1!r})")
    assert q == pytest.approx(1.611e-4, abs=0.01e-4) and q > 0                               # impreso Q = 1,611e-4 C
    assert evr(f"{q!r}/(0.02*{vo})") * 1e6 == pytest.approx(16.111, abs=0.1)                 # impreso: 16,111 uF


def test_et4119_resultados_aritmeticos_parcial():
    assert evr("(120/300+1)/2") == pytest.approx(0.7, rel=1e-12)                             # puente completo D = (Vo/Vd + 1)/2
    assert evr("sqrt(2/3-6/pi^2)*pi/sqrt(6)") == pytest.approx(0.311, abs=5e-4)   # THD del rectificador trifasico


def test_catalogo_cuenta_honestamente():
    assert len(CATALOGO) == 6 and all(v[1].startswith("PARCIAL") for v in CATALOGO.values())
