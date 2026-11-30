# SPDX-License-Identifier: MIT
# datos: local-only (§19.1, D17): transcripción de examen; no se distribuye
"""MIT OCW 6.013 (primavera 2009), soluciones ``sol_pset02/05/09/11/12``: el MOTOR DE FISICA (``physics.calculadoras.calcular``) resuelve y se compara con lo impreso (regla 11).

Los PDF se leyeron el 2026-11-16 (``pdftotext``; en pset02 los problemas 1 y 5 tienen la tipografia del enunciado ilegible en texto y NO se leyeron).
Este material (ondas, guias, polarizacion) NO es de circuitos: se valida con las operaciones de ondas del laboratorio de fisica, usadas solo como
llamador (sin tocarlas).
Esperados impresos: pset02 3(b)(c)(d): lambda = 10 pi = 31,42 m, v = pi/2 1e8 = 1,571e8 m/s, eta = 197,4 ohm; pset05 5.1(c)(d): r = -1/3, Fr = 1/9, Brewster 63,43 deg;
pset09 9.1(a)-(d): fc10 = 12,5 MHz, fc01 = 21,4 MHz, fc11 = 24,8 MHz, lambda_g = 36,18 m, theta_i = 33,6 deg (la guia es a = 12 m, b = 7 m: se lee de la relacion de
dispersion impresa nx pi/7 + mx pi/12).
Limites: pset02 3: la frecuencia es dato (5 MHz = omega/2pi de la onda impresa) y el indice se obtiene de k = 0,2 rad/m; pset05 5.1(c): eps_t/eps_0 = 4 se lee de r = (1-2)/(1+2);
pset09 (d): la relacion tan(theta) = kz/ky es la impresa y kz sale del motor. El valor c = 3e8 m/s lo fija la solucion impresa.
2026-11-30: pset05 5.1(c)(d) y 5.2 los resuelve ``rf_lineas`` del laboratorio de circuitos (frontera dielectrica desde eps_r,
plasma y profundidad de penetracion); 5.1(c)(d) dejan de ser PARCIALES (la prueba ya no deduce n2 = 2).
"""
from __future__ import annotations

import math

import pytest

from academic_core.domain.circuits.circuits import rf_lineas as RF
from academic_core.domain.circuits.physics.calculadoras import calcular

CATALOGO = {
    "pset02 3(b)(c)(d)": ("lambda = 31,42 m; v = 1,571e8 m/s; eta = 197,4 ohm", "PARCIAL: f = w/2pi y n = c k/w los calcula la prueba"),
    "pset02 3(a)": ("f = 5 MHz", "NO SOPORTADO: la frecuencia es dato de entrada del motor"),
    "pset02 1, 2, 4, 5": ("fasores, intensidad en funcion de eta, inductancia coaxial", "NO SOPORTADO: 1 y 5 ilegibles en texto; 2 y 4 simbolicos"),
    "pset05 5.1(c)": ("r = -1/3, Fr = 1/9", "motor: rf_lineas.calc_frontera_dielectrica con eps = 4 eps0 del enunciado"),
    "pset05 5.1(d)": ("Brewster 63,43 deg", "motor: rf_lineas.calc_frontera_dielectrica"),
    "pset05 5.1(a)(b)": ("lamina de retardo electro-optica: V para QWP en funcion de d, F(V, d)", "NO SOPORTADO: respuesta simbolica en d y eps0"),
    "pset05 5.2(a)": ("delta = 5,32e-9 m (ne = 1e30, omega -> 0)", "motor: rf_lineas.calc_plasma"),
    "pset05 5.2(b) omega": ("omega = 5,65e15 rad/s (exacta; 5,6e15 de buen conductor)", "motor: rf_lineas.calc_frecuencia_profundidad con el delta de (a)"),
    "pset05 5.2(b) f": ("f = 8,99e14 Hz", "DISCREPANCIA: la solucion reusa delta redondeado a 5,32e-9; con el delta del motor f = 8,9996e14 (9,00e14)"),
    "pset09 9.1(a)(b)(c)": ("fc10 = 12,5 MHz, fc01 = 21,4 MHz, fc11 = 24,8 MHz, lambda_g = 36,18 m", "motor: calculadora_guia_ones_rectangular_i_slab"),
    "pset09 9.1(d)": ("theta_i = 33,6 deg", "PARCIAL: theta = atan(beta/ky) en la prueba"),
    "pset09 9.1(e), 9.2...": ("campos de TM11 y resto", "NO SOPORTADO: no leido el resto / campos vectoriales"),
    "pset11": ("antenas sobre un plano conductor, dipolos", "NO SOPORTADO: sin calculadora de imagenes de antenas"),
    "pset12": ("angulo critico, laser, cavidades, acustica", "NO SOPORTADO: faltan los enunciados (las soluciones son telegraficas)"),
}


def test_pset02_p3_onda_plana_parcial():
    omega, k = 1e7 * math.pi, 0.2                                   # de H = x sin(1e7 pi t - 0,2 z) + ...: dato impreso
    c = 3e8
    res = calcular({"operacion": "ona_plana_1d_harmonico_medi",
                    "entrada": {"frecuencia": omega / (2 * math.pi), "n": c * k / omega, "H0": 1.0, "c": c, "direccion": "+z", "dir_H": [1.0, 1.0, 0.0]}})
    v = res.valores
    assert v["longitud_onda_m"] == pytest.approx(31.42, abs=0.005)                # oficial: 10 pi = 31,42 m
    assert v["velocidad_fase_m_s"] == pytest.approx(1.571e8, rel=1e-3)           # oficial: pi/2 1e8
    assert v["impedancia_intrinseca_ohm"] == pytest.approx(197.4, abs=0.05)      # oficial: 197,4 ohm


def test_pset05_51c_reflexion_normal():
    r = RF.calc_frontera_dielectrica("1", "4")                                      # enunciado (c): eps = 4 eps0 (aire delante)
    assert r.sello.veredicto == "verificado"
    assert float(r.valor["r"]) == pytest.approx(-1 / 3, abs=1e-6)                  # oficial: r = -1/3
    assert float(r.valor["R"]) == pytest.approx(1 / 9, abs=1e-6)                   # oficial: Fr = 1/9


def test_pset05_51d_brewster():
    r = RF.calc_frontera_dielectrica("1", "4")
    assert float(r.valor["brewster_grados"]) == pytest.approx(63.43, abs=0.005)    # oficial: 63,43 grados


def _guia(f):
    return calcular({"operacion": "calculadora_guia_ones_rectangular_i_slab",
                     "entrada": {"tipo_guia": "rectangular_metalica", "a_m": 12.0, "b_m": 7.0, "frecuencia_hz": f, "c": 3e8, "epsilon_r": 1.0, "mu_r": 1.0, "modo_operacion": "TE10", "potencia_W": 0.001}}).valores


def test_pset09_corte_y_longitud_de_onda_guiada():
    v = _guia(15e6)
    tabla = {m["modo"]: m["fc_hz"] for m in v["tabla_modos_corte"]}
    assert tabla["TE10"] / 1e6 == pytest.approx(12.5, abs=0.05)                    # oficial: 12,5 MHz
    assert tabla["TE01"] / 1e6 == pytest.approx(21.4, abs=0.05)                    # oficial: 21,4 MHz
    assert tabla["TE11"] / 1e6 == pytest.approx(24.8, abs=0.05) and tabla["TM11"] == tabla["TE11"]   # oficial: 24,8 MHz (TE11 y TM11)
    assert v["modos_propagantes"] == ["TE10"]                                      # oficial: a 15 MHz solo TE10
    assert v["lambda_g_m"] == pytest.approx(36.18, abs=0.005)                      # oficial: 36,18 m


def test_pset09_angulo_de_incidencia_parcial():
    v = _guia(15e6)
    ky = math.pi / 12                                                              # TE10 en a = 12 m (impreso: ky = pi/12)
    theta = math.degrees(math.atan(v["beta_rad_m"] / ky))                          # impreso: tan(theta_i) = kz/ky
    assert theta == pytest.approx(33.6, abs=0.05)                                  # oficial: 33,6 grados


# pset05 5.2: ne = 1e30 m^-3, mu = mu0, eps = eps0, omega -> 0; (b) sigma = 1e7 S/m. Constantes del Apendice A.4 de las notas,
# como las usa la solucion: me = 9,1e-31 kg, e = 1,6e-19 C, eps0 = 8,85e-12 F/m, mu0 = 4 pi 1e-7.
def _plasma():
    return RF.calc_plasma("1e30", "0 Hz", me="9.1e-31", q="1.6e-19", eps0="8.85e-12")


def test_pset05_52a_penetracion_en_plasma():
    r = _plasma()
    assert r.sello.veredicto == "verificado"
    assert float(r.valor["delta"]) == pytest.approx(5.32e-9, abs=0.005e-9)          # oficial: 5,32e-9 m


def test_pset05_52b_frecuencia_con_la_misma_profundidad():
    r = RF.calc_frecuencia_profundidad("1e7", str(_plasma().valor["delta"]), eps0="8.85e-12")
    assert r.sello.veredicto == "verificado"
    assert float(r.valor["w"]) == pytest.approx(5.65e15, abs=0.005e15)              # oficial: 5,65e15 rad/s (exacta)
    assert float(r.valor["w_buen_conductor"]) == pytest.approx(5.6e15, abs=0.05e15)  # oficial: 5,6e15 (aproximacion)


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="DISCREPANCIA: la solucion reusa delta = 5,32e-9 redondeado; con el delta del motor f = 9,00e14")
def test_pset05_52b_frecuencia_en_hz():
    r = RF.calc_frecuencia_profundidad("1e7", str(_plasma().valor["delta"]), eps0="8.85e-12")
    assert float(r.valor["f"]) == pytest.approx(8.99e14, abs=0.005e14)              # oficial: 8,99e14 Hz


def test_catalogo_cuenta_honestamente():
    ok = [k for k, x in CATALOGO.items() if x[1].startswith("motor")]
    par = [k for k, x in CATALOGO.items() if x[1].startswith("PARCIAL")]
    ns = [k for k, x in CATALOGO.items() if x[1].startswith("NO SOPORTADO")]
    dis = [k for k, x in CATALOGO.items() if x[1].startswith("DISCREPANCIA")]
    assert (len(ok), len(par), len(ns), len(dis)) == (5, 2, 6, 1) and len(CATALOGO) == 14
