# SPDX-License-Identifier: MIT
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
def test_ps5_1_potencia_maxima_con_disipador_compartido(n_disp, pdev, ptotal):
    """Tj - TA = 110 K; el motor resuelve la red termica (RjC + RCS = 1,4, RSA = 0,8: conjunto coherente con 36,67 W y 50 W impresos)."""
    p = 110.0 / _kelvin_por_watio(1.4, n_disp)
    assert abs(p - pdev) < 0.005 and abs(p * n_disp - ptotal) < 0.01


def test_ps5_2_a_resistencia_termica_vertical_del_fr4_y_de_una_via():
    """Dato impreso 69,6 y 134,83 K/W: la resistencia equivalente de cada capa la da el motor (resistencia de una barra rho*L/A como un resistor)."""
    area_via = math.pi * ((152.4e-4) ** 2 - (152.4e-4 - 35e-4) ** 2)               # cm2 (6 mil = 152,4 um, Cu 35 um)
    for nombre, rho_l_a, impreso, tol in (("fr4", 435 * 0.16 / 1.0, 69.6, 0.05), ("via", 0.25 * 0.16 / area_via, 134.83, 0.2)):
        c = Circuit(nombre)
        c.add(Component("I1", "I", q("1 A"), {"+": "a", "-": "0"}))
        c.add(Component("R1", "R", q(f"{rho_l_a:.12g} ohm"), {"1": "a", "2": "0"}))
        inf = resolver_dc(c)
        assert inf.sello.ok and abs(float(inf.solucion.tensiones["a"]) - impreso) < tol


def test_ps5_2_a_numero_de_vias_para_25_k_por_w():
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


def test_ps5_3_pulso_1_ms_con_zjc_025_corriente_pico_14_89_a():
    ipk = math.sqrt(100 / (0.25 * 1.8))                                           # Ipk^2 Ron = (Tj - Tc)/Zjc
    assert abs(ipk - 14.89) < 0.03


def test_ps5_3_discrepancia_rsa_impreso_5_84_no_cuadra_con_11_25_w():
    """Hecho: RSA = (150-50)/11,25 - (2,5 + 0,75) = 5,64; la solucion imprime 5,84 (equivale a 11,0 W)."""
    assert abs((150 - 50) / 11.25 - 3.25 - 5.64) < 0.005
    assert abs((150 - 50) / (5.84 + 3.25) - 11.0) < 0.01


# ---------------- PS6: PWM, armonicos y energia ----------------
@pytest.mark.parametrize("k", [0.3, 0.6, 1.0])
def test_ps6_2_thd_del_pwm_con_d_igual_k_abs_sen(k):
    """Impreso: THD = sqrt(4/(pi k) - 1). Oraculo: simulacion PWM con portadora rapida (200 por ciclo de red)."""
    n_per, n_s = 200, 100
    t = (np.arange(n_per * n_s * 4) + 0.5) / (n_per * n_s)                        # 4 ciclos de red
    ph = (t * n_per) % 1.0
    d = k * np.abs(np.sin(2 * math.pi * t))
    v = (ph < d).astype(float) * np.sign(np.sin(2 * math.pi * t))
    vrms2 = float(np.mean(v ** 2))
    fund = 2 * float(np.mean(v * np.sin(2 * math.pi * t)))                        # amplitud de la fundamental
    thd = math.sqrt(vrms2 / (fund ** 2 / 2) - 1)
    assert abs(fund - k) < 5e-3
    assert abs(vrms2 - 2 * k / math.pi) < 5e-3
    assert abs(thd - math.sqrt(4 / (math.pi * k) - 1)) < 0.02


def test_ps6_3_armonicos_eliminados_por_la_forma_de_onda_de_8_22():
    """[cos(n pi/15)+cos(4 n pi/15)-cos(11 n pi/15)-cos(14 n pi/15)] = 4 sin(n pi/2) sin(n pi/3) cos(n pi/10) (impreso)."""
    def corchete(n):
        a = n * math.pi / 15
        return math.cos(a) + math.cos(4 * a) - math.cos(11 * a) - math.cos(14 * a)
    for n in range(1, 60):
        fact = 4 * math.sin(n * math.pi / 2) * math.sin(n * math.pi / 3) * math.cos(n * math.pi / 10)
        assert abs(corchete(n) - fact) < 1e-12
    assert all(abs(corchete(n)) < 1e-12 for n in range(2, 40, 2))                     # pares
    assert all(abs(corchete(n)) < 1e-12 for n in range(3, 40, 3))                     # multiplos de 3
    assert all(abs(corchete(n)) < 1e-12 for n in range(5, 40, 10))                    # impares multiplos de 5
    no_nulos = [n for n in range(2, 40) if abs(corchete(n)) > 1e-9]
    assert no_nulos[:4] == [7, 11, 13, 17]                                            # impreso: 7.o, 11.o, 13.o, 17.o
    assert abs(corchete(1)) > 1e-9


@pytest.mark.parametrize("p,f", [(100.0, 50.0), (250.0, 60.0)])
def test_ps6_4_energia_de_desacoplo_ec_pp_igual_p_sobre_omega(p, f):
    w = 2 * math.pi * f
    t = np.linspace(-math.pi / (4 * w), math.pi / (4 * w), 200001)                # [-T/8, T/8]
    y = p * np.cos(2 * w * t)
    e = float(np.sum((y[1:] + y[:-1]) / 2 * np.diff(t)))
    assert e / (p / w) == pytest.approx(1.0, abs=1e-8)


# ---------------- PS8: modelos promediados ----------------
@pytest.mark.parametrize("d", [0.25, 0.4, 0.5, 0.7])
def test_ps8_1_a_buckboost_vc_sobre_v1_igual_d_sobre_uno_menos_d(d):
    r = CV.calc_dcdc("buckboost", "12 V", "100 kHz", "1 mH", "1000 uF", "20 ohm", f"{d}")
    assert r.valor["modo"] == "CCM"
    assert abs(abs(float(r.valor["M"])) - d / (1 - d)) < 1e-9
    assert abs(abs(float(r.valor["M_sim"])) - d / (1 - d)) / (d / (1 - d)) < 0.02          # simulacion del motor


@pytest.mark.parametrize("vin,d", [(10.0, 0.3), (12.0, 0.25)])
def test_ps8_2_boost_dcm_corriente_media_del_diodo(vin, d):
    """Io = Vin^2 D^2 T / (2 L (Vo - Vin)) (impreso), con el Vo del motor; debe coincidir con Io = Vo/R."""
    L, f, R = 20e-6, 100e3, 50.0
    r = CV.calc_dcdc("boost", f"{vin} V", "100 kHz", "20 uH", "100 uF", f"{R} ohm", f"{d}")
    assert r.valor["modo"] == "DCM"
    vo = float(r.valor["Vo"])
    io = vin ** 2 * d ** 2 * (1 / f) / (2 * L * (vo - vin))
    assert abs(io - vo / R) / (vo / R) < 1e-6
    assert abs(float(r.valor["Io"]) - vo / R) < 1e-6


def test_ps8_3_buck_promediado_conversion_ideal_y_rizado():
    r = CV.calc_dcdc("buck", "24 V", "200 kHz", "47 uH", "100 uF", "5 ohm", "0.5")
    assert r.valor["modo"] == "CCM" and abs(float(r.valor["Vo"]) - 12) < 1e-9
    assert abs(float(r.valor["dIL"]) - 24 * 0.5 * 0.5 / (47e-6 * 200e3)) < 1e-9       # (Vin - Vo) D T / L


# ---------------- PS10: filtro de entrada y condensador con parasitos ----------------
def test_ps10_1_rango_de_d_corriente_y_armonico_fundamental_del_buck():
    assert [10 / 25, 10 / 20] == [0.4, 0.5]
    assert [50 / 10, 100 / 10] == [5, 10]
    assert abs(2 * 10 * math.sin(math.pi * 0.5) / math.pi - 6.36) < 0.01              # Ix,1 = 2 IL sin(pi D)/pi
    assert abs(2 * math.pi * 500e3 - 3.14e6) < 0.02e6
    ds = np.linspace(0.01, 0.99, 981)
    assert abs(ds[np.argmax(np.sin(math.pi * ds))] - 0.5) < 1e-9                       # maximo en D = 0,5


def _red_ps10(lc, rc, cf, lf):
    c = Circuit("ps10")
    c.add(Component("I1", "I", q("1 A"), {"+": "0", "-": "x"}))
    c.add(Component("L1", "L", q(lf), {"1": "x", "2": "0"}))          # Lf hacia la salida (cortocircuito)
    c.add(Component("C1", "C", q(cf), {"1": "x", "2": "m"}))
    c.add(Component("R2", "R", q(rc), {"1": "m", "2": "k"}))
    c.add(Component("L2", "L", q(lc), {"1": "k", "2": "0"}))
    return c


@pytest.mark.parametrize("freq,esperado", [("100 Hz", 1.0), ("100 MHz", 1e-3)])
def test_ps10_3_a_b_asintotas_del_cociente_iy_ix(freq, esperado):
    """Lf = 10 uH, Lc = 10 nH, Cf = 10 uF, Rc = 10 mohm: ganancia 1 a baja y Lc/(Lc+Lf) = 1e-3 (-60 dB) a alta frecuencia."""
    inf = solve_fasorial(_red_ps10("10 nH", "10 mohm", "10 uF", "10 uH"), freq)
    g = float(inf.corrientes["L1"][0]) / float(inf.corrientes["I1"][0])
    assert abs(g - esperado) / esperado < 2e-3
    assert abs(20 * math.log10(1e-3) + 60) < 1e-12


def test_ps10_3_a_pendiente_de_menos_40_db_por_decada_entre_la_resonancia_y_1_sobre_rc_cf():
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


def test_ps10_3_c_sin_resistencia_la_transicion_es_directa_en_1_sobre_raiz_lc_cf():
    cf, lc = 10e-6, 10e-9
    w_c = 1 / math.sqrt(lc * cf)

    def zb(w):
        return 1 / (1j * w * cf) + 1j * w * lc                                         # Rc = 0
    assert abs(zb(w_c)) < 1e-9                                                          # resonancia serie Lc-Cf: impedancia nula
    assert zb(10 * w_c).imag > 0 and zb(w_c / 10).imag < 0                              # inductivo por encima, capacitivo por debajo
