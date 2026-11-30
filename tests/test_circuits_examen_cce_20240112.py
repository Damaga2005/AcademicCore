# SPDX-License-Identifier: MIT
# datos: local-only (§19.1, D17): transcripción de examen; no se distribuye
"""Examen real: CCE, Examen Final, 12-01-2024 (tres problemas).

Fuente: «Components i Circuits Electrònics — Examen Final — 12-01-2024», una
página, aportado por el usuario el 2026-10-31 (`Examen_Final_CCE_2023-24.pdf`,
SHA-256 a625a5dcfd16825b060ccc170908970ea168547b24d8e1748655b21d476325a3).
El PDF **no** está en el repositorio (material de la asignatura); aquí se
transcriben los datos de cada figura.

**El examen no trae solución** (2026-11-29, regla 11): no hay respuesta oficial con la que comparar, así que este fichero NO
es validación de la regla 11 ni cuenta en ningún catálogo; sus pruebas se llaman ``*_oraculo`` (motor frente a resolución propia,
regla 5). Los valores esperados son una resolución a
mano (escrita en cada prueba, en fracciones) y se contrastan con los motores
del laboratorio, que no comparten el método: MNA exacto (P1), enumeración de
estados a tramos (P2) y las calculadoras de polarización, potenciómetro y
margen dinámico (P3). Coincidir es evidencia de que el laboratorio resuelve
**estos** apartados como la resolución a mano; no es una solución oficial.

Convenciones que cambian el resultado (declaradas, no supuestas por el
enunciado):
* P1: `Vd = V(+) − V(−)` del amplificador, salida ideal `A·Vd` sin `Ro`.
* P2: el zener con `Rs = Rz = 0` es exactamente un diodo de Vγ = 1 V en
  directa con otro de 9 V en antiparalelo (el modelo a tramos no tiene zener).
* P3: modelo de pequeña señal híbrido-π con `(β+1)·x·R_E` en el emisor; el
  margen dinámico con `R_ac = R_C‖R_L + x·R_E` (aproximación `I_E ≈ I_C`).
"""

from __future__ import annotations

from decimal import Decimal
from fractions import Fraction as F

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import spice as SP
from academic_core.domain.circuits.circuits.solver import resolver_dc
from academic_core.domain.circuits.units import parse_quantity as q


def _d(f: F) -> Decimal:
    return Decimal(f.numerator) / Decimal(f.denominator)


# ------------------------------------------------------------ PROBLEMA 1 ----
# Vg — 2 kΩ — a; 2 kΩ de a a masa; a → (+) del AO. (−) en b: 1 kΩ a masa y
# 9 kΩ a la salida o; 50 kΩ de o a masa. Vs = V(o).
#
# A mano: Va = Vg/2 (entrada sin corriente); Vb = Vs/10 (divisor 9k/1k);
# Vs = A·(Vg/2 − Vs/10)  →  G = Vs/Vg = 5A/(10 + A).  Con A → ∞, G = 5:
# Vs = 10 V para Vg = 2 V e I_AO = Vs/50k + Vs/(9k + 1k) = 0,2 + 1 = 1,2 mA.

def _p1(amplificador: Component) -> Circuit:
    c = Circuit("cce-2024-01-p1")
    c.add(Component("V1", "V", q("2 V"), {"+": "g", "-": "0"}))
    c.add(Component("R1", "R", q("2 kohm"), {"1": "g", "2": "a"}))
    c.add(Component("R2", "R", q("2 kohm"), {"1": "a", "2": "0"}))
    c.add(Component("R3", "R", q("1 kohm"), {"1": "b", "2": "0"}))
    c.add(Component("R4", "R", q("9 kohm"), {"1": "b", "2": "o"}))
    c.add(Component("R5", "R", q("50 kohm"), {"1": "o", "2": "0"}))
    c.add(amplificador)
    return c


@pytest.mark.parametrize("a", [1, 3, 10, 100, 10 ** 5])
def test_p1a_ganancia_en_funcion_de_a_oraculo(a):
    amp = Component("E1", "E", q(str(a)), {"+": "o", "-": "0"}, {"cp": "a", "cn": "b"})
    vs = resolver_dc(_p1(amp)).solucion.tensiones["o"]
    assert abs(_d(F(vs) / 2) - _d(F(5 * a, 10 + a))) < Decimal("1e-25")


def test_p1b_amplificador_ideal_oraculo():
    amp = Component("O1", "O", None, {"+": "a", "-": "b", "o": "o"})
    sol = resolver_dc(_p1(amp)).solucion
    assert F(sol.tensiones["o"]) == 10
    # la corriente que sale del AO hacia o: 1,2 mA (el motor la da entrando: −1,2 mA)
    assert F(sol.corrientes["O1"]) == F(-12, 10000)


# ------------------------------------------------------------ PROBLEMA 2 ----
# Vg — 2 kΩ — a; de a a masa, 1 kΩ en serie con 3 mA (que entran en a);
# zener D con el cátodo en a y el ánodo en c; fuente de 4 V con + en c y − en
# o; 3 kΩ de o a masa. Vs = V(o). Vγ = 1 V, |Vz| = 9 V, Rs = Rz = 0.
#
# A mano (V_D = Vc − Va, ánodo − cátodo; Vc = Vs + 4):
# · cortado (I = 0): Vs = 0, Va = Vg + 6, V_D = −Vg − 2 ∈ (−9, 1) ⇔ −3 < Vg < 7.
# · directa (V_D = 1): I = −(3 + Vg)/5k > 0 ⇔ Vg < −3;  Vs = 0,6·Vg + 1,8.
# · zener   (V_D = −9): I = (Vg − 7)/5k > 0 ⇔ Vg > 7;    Vs = 0,6·Vg − 4,2.

def _p2_mano(vg: F) -> tuple[str, F]:
    if vg < -3:
        return "directa", F(3, 5) * vg + F(9, 5)
    if vg > 7:
        return "zener", F(3, 5) * vg - F(21, 5)
    return "cortado", F(0)


def _p2_motor(vg: F) -> tuple[str, F]:
    from academic_core.domain.circuits.circuits.tramos import ModeloDiodo, solve_piecewise
    net = (f"cce-2024-01-p2\nVG g 0 DC {_d(vg)}\nR1 g a 2k\nR2 a m 1k\nI1 0 m DC 3m\n"
           "D1 c a DF\nD2 a c DZ\nV2 c o DC 4\nR3 o 0 3k\n.model DF D\n.model DZ D\n.end\n")
    c, _inf = SP.parse_spice(net)
    s = solve_piecewise(c, {"D1": ModeloDiodo("D1", "VGAMMA", F(1)),
                            "D2": ModeloDiodo("D2", "VGAMMA", F(9))})
    estado = {("ON", "OFF"): "directa", ("OFF", "ON"): "zener",
              ("OFF", "OFF"): "cortado"}[(s.estados["D1"], s.estados["D2"])]
    return estado, F(s.solucion.tensiones["o"])


@pytest.mark.parametrize("vg", ["-20", "-10", "-3.5", "-3.001", "-2.999", "0", "4",
                                "6.999", "7.001", "7.5", "12", "20"])
def test_p2_caracteristica_vs_vg_en_los_tres_estados_oraculo(vg):
    vg = F(vg)
    assert _p2_motor(vg) == _p2_mano(vg)


def test_p2_puntos_de_ruptura_continuos_oraculo():
    for vg in (F(-3), F(7)):          # en la ruptura las dos ramas dan Vs = 0
        assert _p2_motor(vg)[1] == 0 == _p2_mano(vg)[1]


# ------------------------------------------------------------ PROBLEMA 3 ----
# +15 V; divisor 60 kΩ / 40 kΩ a la base; RC = 1 kΩ; emisor: x·RE y (1−x)·RE
# (esta, desacoplada por CE); RL = 1 kΩ por CL. RE = 600 Ω. β = 100,
# VBE,on = 0,6 V, VCE,sat = 0,1 V, VT = 25 mV.
#
# A mano: VBB = 6 V, RB = 24 kΩ; IB = 5,4/(24k + 101·600) = 5,4/84 600 A;
# IC = 100·IB = 540/84 600 A = 6,3830 mA; VCE = 15 − IC·1k − 101·IB·600 = 4,7489 V.
# b) rπ = β·VT/IC; Av = −β·(RC‖RL)/(rπ + 101·x·RE) = −6,5  →  x = 0,12047.
#    Margen: hacia corte ΔIC = −ICQ → Vs = +ICQ·500 = 3,1915 V (limita);
#    hacia saturación ΔIC = (VCEQ − 0,1)/(500 + x·RE).

IB = F(54, 10) / F(84600)
IC = 100 * IB
VCE = 15 - IC * 1000 - 101 * IB * 600


def test_p3a_corriente_de_colector_oraculo():
    from academic_core.domain.circuits.circuits.polarizacion_bjt import calc_bjt_polarizacion
    r = calc_bjt_polarizacion("15 V", "1 kohm", "100", rb="60 kohm", re="600 ohm",
                              topologia="divisor", r2="40 kohm", vbe="0.6 V")
    assert r.valor["region"] == "activa"
    assert abs(r.valor["IC"] - _d(IC)) < Decimal("1e-25")
    assert abs(r.valor["VCE"] - _d(VCE)) < Decimal("1e-25")
    assert r.sello.veredicto == "verificado"


def _x_mano() -> F:
    rpi = F(100) * F(25, 1000) / IC
    return (F(100) * 500 / F(65, 10) - rpi) / (101 * 600)


def test_p3b_parametro_x_oraculo():
    from academic_core.domain.circuits.circuits.etapas import calc_potenciometro_emisor
    r = calc_potenciometro_emisor("100", f"{_d(IC)} A", "1 kohm", "1 kohm", "600 ohm",
                                  "-6.5", vt="25 mV")
    assert abs(r.valor["x"] - _d(_x_mano())) < Decimal("1e-20")
    assert abs(r.valor["x"] - Decimal("0.12047")) < Decimal("1e-5")
    assert r.valor["alcanzable"] is True


def test_p3b_margen_dinamico_oraculo():
    from academic_core.domain.circuits.circuits.etapas import calc_margen_dinamico_bjt
    x_re = _x_mano() * 600
    r = calc_margen_dinamico_bjt(f"{_d(IC)} A", f"{_d(VCE)} V", "1 kohm", "1 kohm",
                                 f"{_d(x_re)} ohm", "0.1 V")
    assert r.valor["limita"] == "corte"
    assert abs(r.valor["Vo_pico"] - _d(IC * 500)) < Decimal("1e-20")       # 3,1915 V
    di_sat = (VCE - F(1, 10)) / (500 + x_re)
    assert abs(r.valor["dic_sat"] - _d(di_sat)) < Decimal("1e-20")          # → −4,06 V
    assert abs(_d(-500 * di_sat) - Decimal("-4.0617")) < Decimal("1e-4")
