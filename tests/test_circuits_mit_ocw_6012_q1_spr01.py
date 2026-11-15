# SPDX-License-Identifier: MIT
"""MIT OCW 6.012 (otono 2005 en OCW): Quiz 1 de primavera 2001 (del Alamo), solucion manuscrita ``q1_spr01_soln.pdf``.

Fuente: https://ocw.mit.edu/courses/6-012-microelectronic-devices-and-circuits-fall-2005/ (CC BY-NC-SA 4.0). PDF no versionados:
huellas y descarga en docs/labs/CIRCUITS_OCW_FUENTES_MANIFIESTO.md (solucion ``..._q1_spr01_soln.pdf`` y enunciado ``..._q1_spr01.pdf``).
La solucion es un escaneo sin texto: se leyo como imagen a 62 dpi; solo se contrastan las cifras legibles con confianza.

Alcance y limites (AGENTS.md):
- Los 6 problemas tienen datos completos en el enunciado (texto). Oraculo = formulas de fisica de semiconductores propias
  (NO el motor: ``calc_dispositivos`` fija otras constantes de material, ver test_circuits_mit_ocw_6012.py).
- DISCREPANCIA HALLADA: el enunciado da kT/q = 0,025 V, pero la solucion calcula las tensiones de Fermi con la regla de 60 mV por
  decada (≈ 0,026 V). Con las constantes del enunciado la tension umbral del problema 5a es 0,51 V, no los 0,55 V impresos.
  Ambas lecturas se prueban y se documentan; el PDF no se corrige.
- No probado: los croquis (3a, 3b), la justificacion textual de P2 (tipo p) y las derivaciones.
"""

from __future__ import annotations

import math

import pytest

INVENTARIO = {
    "P1(a)-(d)": "probado", "P2": "probado (R y rho; la conclusion p/n es textual: no probada)", "P3(a)(b)": "probado (valores en puntos)",
    "P4(a)-(d)": "probado", "P5(a)-(e)": "probado (dos juegos de constantes)", "P6(a)(b)": "probado",
}
Q, ES, EOX, NI, VT = 1.60e-19, 1.05e-12, 3.45e-13, 1e10, 0.025


def test_p1_concentraciones_en_equilibrio_y_campo_para_deriva_saturada():
    """(1a) p = 1e17, n = 1e3; (1b) compensado: n = 1e17 (5e16 P + 5e16 Sb), p = 1e3; (1c) n = 9e16, p = 1,1e3; (1d) E = v/mu_p = 1e6/350 = 2,9e3 V/cm (impresos)."""
    nd_na = lambda nd, na: abs(nd - na)
    # (1a) p-type
    p = 1e17
    assert NI ** 2 / p == pytest.approx(1e3)
    # (1b) n-type con Nd = 1e17 en total
    n = 5e16 + 5e16
    assert n == 1e17 and NI ** 2 / n == pytest.approx(1e3)
    # (1c) compensacion: n = Nd - Na (cuadratica exacta)
    n = (nd_na(1e17, 1e16) + math.sqrt(nd_na(1e17, 1e16) ** 2 + 4 * NI ** 2)) / 2
    assert n == pytest.approx(9e16, rel=1e-12) and NI ** 2 / n == pytest.approx(1.11e3, rel=1e-2)
    # (1d) E = v / mu con mu_p = 350 cm^2/Vs (valor que usa la solucion para 1e17 cm^-3)
    assert 1e6 / 350 == pytest.approx(2.9e3, rel=0.02)


def test_p2_resistencia_y_resistividad_de_la_barra():
    """R = V/I = 40 ohm (tabla 1 V, 0,025 A; 2 V, 0,05 A); rho = R W t / L = 40 * 5e-4 * 1e-4 / 20e-4 = 1e-3 ohm cm (impreso)."""
    r = [v / i for v, i in ((1.0, 0.025), (2.0, 0.05))]
    assert r == [40.0, 40.0]                                   # lineal: hmico
    rho = r[0] * (5e-4 * 1e-4) / 20e-4
    assert rho == pytest.approx(1e-3)
    # con N = 1e20 y rho = 1/(q N mu): mu = 62,5 cm^2/Vs: coherente con huecos (~60-100), no con electrones (~100+ a esta dopaje no es mas bajo)
    assert 1 / (Q * 1e20 * rho) == pytest.approx(62.5, rel=0.01)


def test_p3_corriente_de_difusion_de_huecos_y_campo_electrico():
    """po = 1e3 (1 - 9e3 x): Dp = (kT/q) mu_p = 5 cm^2/s, dp/dx = -9e6 cm^-4, J_diff = -q Dp dp/dx = 7,2e-12 A/cm^2 (constante);
    E = -J_diff/(q mu_p po) = -(7,2e-12)/(q 200 po(x)) (impreso 'E = -2,3e... /(1 - 9e3 x)')."""
    dp = VT * 200
    assert dp == pytest.approx(5.0)
    dpdx = 1e3 * (-9e3)
    j_dif = -Q * dp * dpdx
    assert j_dif == pytest.approx(7.2e-12, rel=1e-9)
    # equilibrio: deriva + difusion = 0 -> E(x) = -j_dif/(q mu_p po(x))
    e = lambda x: -j_dif / (Q * 200 * 1e3 * (1 - 9e3 * x))
    assert e(0) == pytest.approx(-225.0, rel=1e-9)                                     # impreso: E = -2,3e2/(1 - 9e3 x) V/cm
    assert abs(e(0) + 2.3e2) / 2.3e2 < 0.03
    assert abs(e(1e-4)) > abs(e(0))                                                     # crece con x porque po disminuye
    # comprobacion de la ecuacion de equilibrio en un punto: J_deriva + J_dif = 0
    x = 5e-5
    assert Q * 200 * 1e3 * (1 - 9e3 * x) * e(x) + j_dif == pytest.approx(0, abs=1e-24)


@pytest.mark.parametrize("juego,phn,php", [("regla_60mV", 0.36, -0.42),
                                           ("kT/q=0,025", 0.025 * math.log(1e16 / 1e10), -0.025 * math.log(1e17 / 1e10))])
def test_p4_union_pn_abrupta_na_1e17_nd_1e16(juego, phn, php):
    """(4a) phi(0) = phi_n - phi_B Na/(Na+Nd) = -0,35 V; (4b) n(0) = ni e^{phi/Vt} ≈ 8,3e3, p(0) = ni^2/n ≈ 1,2e16;
    (4c) x_i = x_no - sqrt(2 eps phi_n/(q Nd)) = 0,088 um; (4d) Qp(-5 V) = -sqrt(2 eps q (phi_B+5) Na Nd/(Na+Nd)) ≈ -1,3e-7 C/cm^2 (impresos)."""
    na, nd = 1e17, 1e16
    phb = phn - php
    xno = math.sqrt(2 * ES * phb * na / (Q * (na + nd) * nd))
    phi0 = phn - phb * na / (na + nd)
    n0 = NI * math.exp(phi0 / VT)
    p0 = NI ** 2 / n0
    xi = xno - math.sqrt(2 * ES * phn / (Q * nd))
    qp = -math.sqrt(2 * ES * Q * (phb + 5) * na * nd / (na + nd))
    # verificacion cruzada: carga neutra y continuidad del potencial en x = 0 (otra via: lado p)
    xpo = xno * nd / na
    assert Q * na * xpo == pytest.approx(Q * nd * xno, rel=1e-12)
    assert php + Q * na * xpo ** 2 / (2 * ES) == pytest.approx(phi0, rel=1e-9)
    assert phi0 == pytest.approx(-0.35, abs=0.02)
    if juego == "regla_60mV":
        assert n0 == pytest.approx(8.3e3, rel=0.05) and p0 == pytest.approx(1.2e16, rel=0.05)
    else:
        # n(0) es exponencialmente sensible a phi(0): con kT/q = 0,025 V sale ≈ 1,5e4, un 80 % por encima del impreso
        assert n0 == pytest.approx(1.52e4, rel=0.01) and abs(n0 - 8.3e3) / 8.3e3 > 0.5
    assert xi * 1e4 == pytest.approx(0.088, abs=0.003)
    assert qp == pytest.approx(-1.3e-7, rel=0.03)


def test_p5_estructura_mos_na_6e17_tox_5nm():
    """phi_p = -Vt ln(Na/ni); VFB = -0,55 + phi_p; VT = VFB - 2 phi_p + gamma sqrt(-2 phi_p), gamma = 0,65 V^1/2; (5b) VGB = VT - Qn/Cox = 2,0 V;
    (5c) |Eox| = |QG|/eps_ox = 5,8e5 V/cm; (5d) Es = sqrt(2 q Na (2|phi_p|)/eps_s) = 4,2e5 V/cm; (5e) C = 1/(tox/eps_ox + xd/eps_s) = 2,9e-7 F/cm^2 (impresos)."""
    na, tox, gamma = 6e17, 5e-7, 0.65
    cox = EOX / tox
    assert cox == pytest.approx(6.9e-7, rel=0.005)
    assert gamma == pytest.approx(math.sqrt(2 * ES * Q * na) / cox, rel=0.01)           # el gamma dado es coherente con las constantes
    # lectura de la solucion (phi_p con 0,026 V) y lectura literal del enunciado (0,025 V)
    umbral = lambda php: -0.55 + php - 2 * php + gamma * math.sqrt(-2 * php)
    assert umbral(-0.47) == pytest.approx(0.55, abs=0.005)                           # la solucion redondea phi_p a -0,47 V
    php26 = -0.026 * math.log(na / NI)
    assert php26 == pytest.approx(-0.47, abs=0.005) and umbral(php26) == pytest.approx(0.543, abs=0.002)
    php25 = -0.025 * math.log(na / NI)                                               # lectura literal del enunciado
    assert umbral(php25) == pytest.approx(0.513, abs=0.003) and abs(umbral(php25) - 0.55) > 0.03
    vt26 = 0.55                                                                      # el resto de apartados usa el 0,55 V impreso
    # (5b) VGB para Qn = -1e-6 C/cm^2
    assert vt26 + 1e-6 / cox == pytest.approx(2.0, abs=0.01)
    # (5c) campo en el oxido
    assert 2e-7 / EOX == pytest.approx(5.8e5, rel=0.005)
    # (5d) campo en el semiconductor al umbral
    es_umbral = math.sqrt(2 * Q * na * 2 * abs(php26) / ES)
    assert es_umbral == pytest.approx(4.2e5, rel=0.03)
    # (5e) capacidad con |Qs| = 2e-7 < Qmax (en vaciamiento): xd = |Qs|/(q Na) = 2,1e-6 cm
    qmax = ES * es_umbral
    assert qmax == pytest.approx(4.4e-7, rel=0.03) and 2e-7 < qmax
    xd = 2e-7 / (Q * na)
    assert xd == pytest.approx(2.1e-6, rel=0.01)
    assert 1 / (tox / EOX + xd / ES) == pytest.approx(2.9e-7, rel=0.02)


def test_p6_mosfet_lineal_carga_y_velocidad_en_el_extremo_de_la_fuente():
    """VDS = 0,1 V, VGS = 1 V, VT = 0,55 V (5a), W/L = 10, mu = 200: |Qn(0)| = Cox (VGS - VT) = 3,1e-7 C/cm^2; ID = 55 uA; v(0) = ID/(W |Qn|) = 1,8e5 cm/s (impresos)."""
    cox, vt, vgs, vds, w, l, mu = 6.9e-7, 0.55, 1.0, 0.1, 10e-4, 1e-4, 200.0
    qn0 = cox * (vgs - vt)
    assert qn0 == pytest.approx(3.1e-7, rel=0.01)
    idd = (w / l) * mu * cox * (vgs - vds / 2 - vt) * vds
    assert idd == pytest.approx(55e-6, rel=0.01)
    assert idd / (w * qn0) == pytest.approx(1.8e5, rel=0.03)
    # coherencia fisica: v = mu E con E = VDS/L media; en el extremo de la fuente v < mu VDS/L = 2e5 cm/s (modelo de carga gradual)
    assert idd / (w * qn0) < mu * vds / l
    # contraejemplo: con VT = 0,5 V (valor de reserva del enunciado) la corriente seria mayor (≈ 62 uA)
    assert (w / l) * mu * cox * (vgs - vds / 2 - 0.5) * vds > idd
