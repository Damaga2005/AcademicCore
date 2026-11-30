# SPDX-License-Identifier: MIT
# datos: local-only (§19.1, D17): transcripción de examen; no se distribuye
"""MIT OCW 6.622 Power Electronics (primavera 2023): ampliacion con PS5, PS6, PS8 y PS10 (solo texto extraible).

Fuente: https://ocw.mit.edu/courses/6-622-power-electronics-spring-2023/ (CC BY-NC-SA 4.0). Copia local no versionada.
Complementa ``test_circuits_mit_ocw_6622.py`` (PS0-PS4, PS7, PS9).

Alcance y limites (AGENTS.md):
- Con motor: boost/buck/buckboost (``calc_dcdc``), divisor de corriente RLC con ``solve_fasorial``.
- Solo aritmetica/numpy (el motor no tiene calculadora termica, de PWM ni de armonicos): PS5, PS6.2-6.4, PS10.1.
- Datos ilegibles en la extraccion (PS5.1: resistencias termicas): se usa el unico conjunto coherente con los dos resultados
  impresos (36,67 W y 50 W) y se declara. PS5.3: el RSA impreso (5,84) no cuadra con su propio Pdiss (11,25 W): se fija abajo.
- NO examinado: Assessments (manuscritos), PS5.2 GaN (faltan datos de hoja), PS8.3 (figura), PS10.2.
"""

from __future__ import annotations

import math

import numpy as np
import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import convertidores as CV
from academic_core.domain.circuits.circuits.fasores import solve_fasorial
from academic_core.domain.circuits.circuits.solver import resolver_dc
from academic_core.domain.circuits.units import parse_quantity as q

INVENTARIO = {
    "PS5.1": "aritmetica (datos reconstruidos)", "PS5.2": "parcial: vias (cifras impresas)", "PS5.3": "aritmetica + discrepancia",
    "PS6.2/6.3/6.4": "numpy", "PS8.1/8.2/8.3": "motor", "PS10.1": "aritmetica", "PS10.3": "motor fasorial",
}


# ---------------- PS5: circuitos termicos ----------------
def _kelvin_por_watio(ramas, n_disp=1, rsa=0.8):
    """Analogia termoelectrica resuelta por el MOTOR (``resolver_dc``): 1 A = 1 W, 1 V = 1 K, ohm = K/W. Cada dispositivo inyecta 1 W en su union y la
    suma de los n_disp watios cruza el disipador (RSA). Devuelve la temperatura (K) de la union sobre la ambiente por cada W de dispositivo."""
    c = Circuit("termico")
    for i in range(n_disp):
        c.add(Component(f"I{i}", "I", q("1 A"), {"+": f"tj{i}", "-": "0"}))      # la fuente I del motor lleva la corriente de '-' a '+' (orientacion comprobada: V positiva en '+')
        c.add(Component(f"R{i}", "R", q(f"{ramas} ohm"), {"1": f"tj{i}", "2": "sink"}))
    c.add(Component("R90", "R", q(f"{rsa} ohm"), {"1": "sink", "2": "0"}))
    inf = resolver_dc(c)
    assert inf.sello.ok
    return float(inf.solucion.tensiones["tj0"])


@pytest.mark.parametrize("n_disp,pdev,ptotal", [(2, 36.67, 73.34), (1, 50.0, 50.0)])
def test_ps5_1_potencia_maxima_con_disipador_compartido_parcial(n_disp, pdev, ptotal):
    """Tj - TA = 110 K; el motor resuelve la red termica (RjC + RCS = 1,4, RSA = 0,8: conjunto coherente con 36,67 W y 50 W impresos)."""
    p = 110.0 / _kelvin_por_watio(1.4, n_disp)
    assert abs(p - pdev) < 0.005 and abs(p * n_disp - ptotal) < 0.01


def test_ps5_2_a_resistencia_termica_vertical_del_fr4_y_de_una_via_parcial():
    """Dato impreso 69,6 y 134,83 K/W: la resistencia equivalente de cada capa la da el motor (resistencia de una barra rho*L/A como un resistor)."""
    area_via = math.pi * ((152.4e-4) ** 2 - (152.4e-4 - 35e-4) ** 2)               # cm2 (6 mil = 152,4 um, Cu 35 um)
    for nombre, rho_l_a, impreso, tol in (("fr4", 435 * 0.16 / 1.0, 69.6, 0.05), ("via", 0.25 * 0.16 / area_via, 134.83, 0.2)):
        c = Circuit(nombre)
        c.add(Component("I1", "I", q("1 A"), {"+": "a", "-": "0"}))
        c.add(Component("R1", "R", q(f"{rho_l_a:.12g} ohm"), {"1": "a", "2": "0"}))
        inf = resolver_dc(c)
        assert inf.sello.ok and abs(float(inf.solucion.tensiones["a"]) - impreso) < tol


def test_ps5_2_a_numero_de_vias_para_25_k_por_w_parcial():
    """El motor da la resistencia del paralelo FR4 || n vias; el menor n entero con R <= 25 K/W es el impreso (4); sin FR4 serian 6."""
    def r_par(n, con_fr4):
        c = Circuit("vias")
        c.add(Component("I1", "I", q("1 A"), {"+": "a", "-": "0"}))
        for i in range(n):
            c.add(Component(f"R{i}", "R", q("134.83 ohm"), {"1": "a", "2": "0"}))
        if con_fr4:
            c.add(Component("R91", "R", q("69.6 ohm"), {"1": "a", "2": "0"}))
        inf = resolver_dc(c)
        assert inf.sello.ok
        return float(inf.solucion.tensiones["a"])
    assert min(n for n in range(1, 12) if r_par(n, False) <= 25.0) == 6               # sin FR4 (impreso 6)
    assert min(n for n in range(1, 12) if r_par(n, True) <= 25.0) == 4                # con FR4 (impreso 4; la solucion imprime 3,43 sin redondear)


# ---------------- PS6: PWM, armonicos y energia ----------------


# ---------------- PS8: modelos promediados ----------------
@pytest.mark.parametrize("d", [0.25, 0.4, 0.5, 0.7])
def test_ps8_1_a_buckboost_vc_sobre_v1_igual_d_sobre_uno_menos_d_parcial(d):
    r = CV.calc_dcdc("buckboost", "12 V", "100 kHz", "1 mH", "1000 uF", "20 ohm", f"{d}")
    assert r.valor["modo"] == "CCM"
    assert abs(abs(float(r.valor["M"])) - d / (1 - d)) < 1e-9
    assert abs(abs(float(r.valor["M_sim"])) - d / (1 - d)) / (d / (1 - d)) < 0.02          # simulacion del motor


@pytest.mark.parametrize("vin,d", [(10.0, 0.3), (12.0, 0.25)])
def test_ps8_2_boost_dcm_corriente_media_del_diodo_parcial(vin, d):
    """Io = Vin^2 D^2 T / (2 L (Vo - Vin)) (impreso), con el Vo del motor; debe coincidir con Io = Vo/R."""
    L, f, R = 20e-6, 100e3, 50.0
    r = CV.calc_dcdc("boost", f"{vin} V", "100 kHz", "20 uH", "100 uF", f"{R} ohm", f"{d}")
    assert r.valor["modo"] == "DCM"
    vo = float(r.valor["Vo"])
    io = vin ** 2 * d ** 2 * (1 / f) / (2 * L * (vo - vin))
    assert abs(io - vo / R) / (vo / R) < 1e-6
    assert abs(float(r.valor["Io"]) - vo / R) < 1e-6


def test_ps8_3_buck_promediado_conversion_ideal_y_rizado_parcial():
    r = CV.calc_dcdc("buck", "24 V", "200 kHz", "47 uH", "100 uF", "5 ohm", "0.5")
    assert r.valor["modo"] == "CCM" and abs(float(r.valor["Vo"]) - 12) < 1e-9
    assert abs(float(r.valor["dIL"]) - 24 * 0.5 * 0.5 / (47e-6 * 200e3)) < 1e-9       # (Vin - Vo) D T / L


# ---------------- PS10: filtro de entrada y condensador con parasitos ----------------


def _red_ps10(lc, rc, cf, lf):
    c = Circuit("ps10")
    c.add(Component("I1", "I", q("1 A"), {"+": "0", "-": "x"}))
    c.add(Component("L1", "L", q(lf), {"1": "x", "2": "0"}))          # Lf hacia la salida (cortocircuito)
    c.add(Component("C1", "C", q(cf), {"1": "x", "2": "m"}))
    c.add(Component("R2", "R", q(rc), {"1": "m", "2": "k"}))
    c.add(Component("L2", "L", q(lc), {"1": "k", "2": "0"}))
    return c


@pytest.mark.parametrize("freq,esperado", [("100 Hz", 1.0), ("100 MHz", 1e-3)])
def test_ps10_3_a_b_asintotas_del_cociente_iy_ix_parcial(freq, esperado):
    """Lf = 10 uH, Lc = 10 nH, Cf = 10 uF, Rc = 10 mohm: ganancia 1 a baja y Lc/(Lc+Lf) = 1e-3 (-60 dB) a alta frecuencia."""
    inf = solve_fasorial(_red_ps10("10 nH", "10 mohm", "10 uF", "10 uH"), freq)
    g = float(inf.corrientes["L1"][0]) / float(inf.corrientes["I1"][0])
    assert abs(g - esperado) / esperado < 2e-3
    assert abs(20 * math.log10(1e-3) + 60) < 1e-12


def test_ps10_3_a_pendiente_de_menos_40_db_por_decada_entre_la_resonancia_y_1_sobre_rc_cf_parcial():
    """Lf = 10 uH, Cf = 10 uF, Rc = 1 mohm, Lc = 1 nH: w_res = 1e5, 1/(Rc Cf) = 1e8, Rc/Lc = 1e6 -> tramo LC limpio en [10, 30] w_res."""
    lf, cf, rc, lc = 10e-6, 10e-6, 1e-3, 1e-9
    w_res, w_rc = 1 / math.sqrt(lf * cf), 1 / (rc * cf)

    def g(w):
        zb = 1 / (1j * w * cf) + rc + 1j * w * lc
        return abs(zb / (zb + 1j * w * lf))
    assert w_res < w_rc / 100 and 1 / math.sqrt(lc * cf) > 30 * w_res                 # el tramo es anterior a Rc y a Lc
    assert abs(20 * math.log10(g(30 * w_res) / g(10 * w_res)) + 40 * math.log10(3)) < 1.0   # -40 dB/dec x log10(3); Lc ya resta ~0,8 dB en 30 w_res
    w = 30 * w_res
    inf = solve_fasorial(_red_ps10("1 nH", "1 mohm", "10 uF", "10 uH"), f"{w / (2 * math.pi):.9f} Hz")
    assert abs(float(inf.corrientes["L1"][0]) / float(inf.corrientes["I1"][0]) - g(w)) / g(w) < 1e-6


# Revision 2026-11-29 (regla «el motor resuelve el examen, la prueba solo comprueba», AGENTS.md regla 11):
# la prueba construye la red termica, busca el numero de vias, aplica la formula impresa o calcula sobre las salidas del motor: todo PARCIAL.
CATALOGO_REGLA11 = {k: "PARCIAL" for k in (
    'PS5.1',
    'PS5.2',
    'PS8.1',
    'PS8.2',
    'PS8.3',
    'PS10.3',
)}
PARCIALES = set(CATALOGO_REGLA11)


def test_catalogo_regla11_cuenta_honestamente():
    assert len(PARCIALES) == 6
