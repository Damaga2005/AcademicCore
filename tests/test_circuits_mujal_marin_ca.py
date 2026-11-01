# SPDX-License-Identifier: MIT
"""Mujal y Marín, *Teoría de circuitos. Problemas* (UPC, 2016), capítulos 7–15 (alterna).

Misma fuente que ``test_circuits_mujal_marin_cc.py`` (SHA-256 ``3bf82bb9…``; no está
en el repositorio). El usuario aceptó estas soluciones publicadas como evidencia del
criterio (b) (2026-11-01).

Oráculos:

* Circuitos en RPS: ``solve_fasorial``. Su sello ya contrasta EXACT con
  HIGH_PRECISION y exige el balance de potencia compleja (Tellegen). Las
  impedancias dadas como «jX Ω» o «−jX Ω» se montan a ω = 1 rad/s
  (L = X, C = 1/X).
* Thévenin/Norton en alterna: ``analyze_ac_thevenin``, con vacío, prueba de
  impedancia y cortocircuito medidos por separado. Además, In·Zth = Vth se
  comprueba aquí.
* Aritmética de señales sin circuito (7.1–7.4, 7.6–7.9, 7.12, 7.14, 7.32): se
  calcula aquí con números complejos. **No ejercita el motor**; solo comprueba
  que el libro es coherente. Se cuenta aparte.

El libro mezcla convenios de potencia: en unos problemas usa valores eficaces
(P = Re(V·I*)) y en otros amplitudes de pico (P = ½·Re(V·I*)). Cada caso dice
cuál reproduce el valor impreso (``POT``). Las fases van en grados. El libro unas veces
redondea y otras trunca: se acepta cualquiera de las dos a las cifras impresas.
"""

from __future__ import annotations

import cmath
import math

import pytest

from academic_core.domain.circuits.ac.impedance import PortDefinition
from academic_core.domain.circuits.ac.phasors import to_polar
from academic_core.domain.circuits.ac.thevenin import analyze_ac_thevenin
from academic_core.domain.circuits.circuits.fasores import solve_fasorial
from academic_core.domain.circuits.units import parse_quantity
from tests.test_circuits_examenes_tc_resueltos import PI, red

# ---------------------------------------------------------------------------
# Utilidades
# ---------------------------------------------------------------------------


def _fhz(w) -> str:
    from decimal import Decimal
    return f"{Decimal(repr(float(w))) / (2 * PI)} Hz"


def _sol(net: str, w=1):
    r = solve_fasorial(red(net), _fhz(w))
    assert r.sello.veredicto == "verificado", r.sello
    V = {k: cmath.rect(float(m), float(p)) for k, (m, p) in r.tensiones.items()}
    V["0"] = 0j
    I = {k: cmath.rect(float(m), float(p)) for k, (m, p) in r.corrientes.items()}
    return V, I


def _c(z) -> complex:
    m, p = to_polar(z)
    return cmath.rect(float(m), float(p))


def _th(net: str, w, a: str, b: str):
    e = analyze_ac_thevenin(red(net), PortDefinition(a, b), parse_quantity(_fhz(w)))
    assert e.status.value == "solved", (e.status, e.diagnostics)
    vth, zth = _c(e.vth), _c(e.zth.value)
    inn = -_c(e.inorton)                     # de A a B por el cortocircuito
    assert abs(inn * zth - vth) <= 1e-9 * (1 + abs(vth)), (inn * zth, vth)
    return vth, zth, inn


def _dec(s: str) -> int:
    return len(s.split(".")[1]) if "." in s else 0


def _cifras(valor: float, of: float, d: int) -> bool:
    """Redondeo o truncado a las cifras impresas (el libro hace las dos cosas)."""
    u = 10 ** -d
    if abs(valor - of) <= 0.5 * u + 1e-9 * abs(of):
        return True
    return math.trunc(round(valor / u, 6)) * u == pytest.approx(of, abs=1e-12)


def _r(valor: float, oficial: str) -> None:
    assert _cifras(valor, float(oficial), _dec(oficial)), f"{valor} frente a oficial {oficial}"


def _ang(a: float, oficial: str) -> None:
    of = float(oficial)
    a = of + (a - of + 180) % 360 - 180
    assert _cifras(a, of, _dec(oficial)), f"{a}° frente a oficial {oficial}°"


def _fasor(z: complex, mag: str, deg: str | None) -> None:
    _r(abs(z), mag)
    if deg is not None and abs(z) > 1e-12:
        _ang(math.degrees(cmath.phase(z)), deg)


def _no(f, *args) -> None:
    """El valor impreso NO se reproduce (discrepancia)."""
    with pytest.raises(AssertionError):
        f(*args)


def P(m, deg) -> complex:
    return cmath.rect(m, math.radians(deg))


DISCREPANCIAS: dict[str, str] = {}
POT: dict[str, str] = {}
FUERA: dict[str, str] = {}
SIN_MOTOR: set[str] = set()


# ===========================================================================
# Capítulo 7. Circuitos eléctricos en alterna (40 problemas)
# ===========================================================================

SIN_MOTOR |= {"7.1", "7.2", "7.3", "7.4", "7.6", "7.7", "7.8", "7.9", "7.12", "7.14", "7.32"}


def test_7_1_a_7_4_senales():
    # 7.1: v = 12·cos(50t + 10°)
    _r(50 / (2 * math.pi), "7.958")
    _r(12 / math.sqrt(2), "8.485")
    _no(_r, 2 * math.pi / 50, "0.256")                     # T = 0,1257 s
    _r(2 * math.pi / 50, "0.1257")
    # 7.2: −10cos(ωt+50°) = 10cos(ωt+230°); 12 sin(ωt−10°) = 12cos(ωt+260°)
    v1 = P(-10, 50)
    v2 = P(12, -10 - 90)
    _ang(math.degrees(cmath.phase(v1)) % 360, "230")
    _ang(math.degrees(cmath.phase(v2)) % 360, "260")
    _ang((math.degrees(cmath.phase(v1)) - math.degrees(cmath.phase(v2))) % 360, "330")  # −30°
    # 7.3: v = 150·sin(500t − 30°)
    _r(150 * math.sin(500 * 2.09e-3 - math.pi / 6), "74.7")
    _r(150 * math.sin(500 * 0.5 - math.pi / 6), "-144.15")
    # 7.4: suma de fasores (referencia coseno; sin(x) = cos(x − 90°))
    s = P(147.3, 98.1) + P(294.6, -45) + P(88.4, 135 - 90)
    _fasor(s, "250", "0")                                   # 250·sin(ωt + 90°)


def test_7_5_corriente_en_el_condensador():
    V, I = _sol("V1 a 0 AC 150 -30\nR1 a 0 10\nC1 a 0 100u\n", 5000)
    _fasor(I["R1"], "15", "-30")
    _fasor(I["C1"], "75", "60")


def test_7_6_a_7_9_senales():
    for t, of in ((0.01, "18.15"), (0.1, "12.68"), (1, "12.44"), (2, "-11.48")):
        _r(20 * math.cos(5 * t + math.radians(22)), of)
    _r(20 * math.cos(2.5 + math.radians(22)), "-19.34")
    _no(_r, 20 * math.cos(2.5 + math.radians(22)), "-19.44")
    DISCREPANCIAS["7.6"] = "v(0,5 s) = −19,44 V: es −19,34 V"
    # 7.7: fasores eficaces
    v = (P(10 * math.sqrt(2), 0) + P(20, 45 - 90)) / math.sqrt(2)
    i = P(10, 45) / math.sqrt(2)
    _r(abs(v), "22.36")
    _ang(math.degrees(cmath.phase(v)), "-26.57")
    DISCREPANCIAS["7.7"] = "escribe −26,56° (−26,565° truncado)"
    _fasor(v / i, "3.162", "-71.56")
    _r((v / i).real, "1")
    _r((v / i).imag, "-3")
    # 7.8: 1.ª ley; i1 e i2 entran, i3 sale
    i2 = P(3.5, 60 - 90) - P(5, 30)
    _fasor(i2, "4.44", "-107")
    # 7.9: |v1| = 10, |v2| = 16, |v1 + v2| = 21
    v1, v2 = P(10, 47.27), P(16, -27.33)
    _fasor(v1 + v2, "21", "0")
    c = (21 ** 2 - 10 ** 2 - 16 ** 2) / (2 * 10 * 16)
    _ang(47.27 + 27.33, f"{math.degrees(math.acos(c)):.2f}")


def test_7_10_a_7_14():
    # 7.10: con R = 20 Ω y C = 33,3 µF el motor reproduce i_tot
    V, I = _sol("V1 a 0 AC 353.5 -10\nR1 a b 20\nL1 b c 10m\nC1 c 0 {1/30000}\n", 3000)
    _fasor(I["R1"], "12.5", "-55")
    # 7.11: i_L = 5 sin(2000t − 45°) ⇒ fasor coseno 5∠−135°; V = jωL·I_L
    V, I = _sol("V1 a 0 AC 50 -45\nR1 a 0 10\nL1 a 0 5m\n", 2000)
    _fasor(I["L1"], "5", "-135")
    _fasor(I["R1"] + I["L1"], "7.07", "-90")                # 7,07·sin(2000t)
    # 7.12: con el desfase impreso (i retrasada 72,4°) el otro elemento no es una R
    y = P(16.5, -72.4) / P(150, 0) - 1j * 3000 * 35e-6
    assert abs(y.imag) > 0.1
    y2 = P(16.5, +72.4) / P(150, 0) - 1j * 3000 * 35e-6       # adelantada: R ≈ 30,07 Ω
    _r(1 / y2.real, "30.07")
    _no(_r, 1 / y2.real, "30.3")
    DISCREPANCIAS["7.12"] = ("R = 30,3 Ω: con i retrasada 72,4° (lo impreso) el elemento no es "
                             "resistivo; con i adelantada, R = 30,07 Ω")
    # 7.13: se adelanta 67,4°
    V, I = _sol("V1 a 0 AC 200 -90\nR1 a 0 300\nL1 a 0 0.5\nC1 a 0 10u\n", 1000)
    it = I["R1"] + I["L1"] + I["C1"]
    _ang(math.degrees(cmath.phase(it)) + 90, "67.4")
    # 7.14
    _fasor(P(4, 30) + P(5, -20 - 90), "3.22", "-57")


def test_7_15_impedancia_de_entrada():
    V, I = _sol("I1 0 x AC 1\nC1 x a 2m\nR1 a m 3\nL1 m 0 10m\nL2 a b 0.2\nR2 b 0 8\n", 50)
    z = V["x"]
    _r(z.real, "2.448")
    _r(z.imag, "-9.245")
    _no(_r, z.real, "3.22")
    DISCREPANCIAS["7.15"] = "Z_eq = 3,22 − j11,07 Ω; la figura (releída a 250 ppp) da 2,448 − j9,245 Ω"


def test_7_16_a_7_18():
    V, I = _sol("V1 g 0 AC 20 -15\nR1 g a 60\nC1 a 0 10m\nL1 a 0 5\n", 4)
    _fasor(V["a"], "17.15", "15.96")
    V, I = _sol("V1 g 0 AC 20 0\nR1 g a 10\nVs a a1 0\nC1 a1 0 0.1\nL1 a b 1\nF1 0 b Vs 2\nL2 b 0 0.5\n", 4)
    _fasor(I["C1"], "7.59", "108.4")
    V, I = _sol("I1 n T AC 5 0\nC1 T m 0.5\nL1 n m 10\nR1 n 0 8\nC2 m 0 0.5\nR2 T r 4\nV1 r 0 AC 20 90\n")
    _r(abs(I["V1"]), "6.12")
    _ang(math.degrees(cmath.phase(-I["V1"])), "144.78")
    _no(_ang, math.degrees(cmath.phase(-I["V1"])), "144.38")
    DISCREPANCIAS["7.18"] = "I₀ = 6,12∠144,38°: el módulo cuadra, la fase es 144,78°"


def test_7_19_caida_de_tension():
    for i0, v1, ang, dv in (((5.75, 0), "237.5", "6.95", "3.16"),
                            ((5.75, -80), "259.3", "-0.15", "11.3"),
                            ((5.75, 80), "202.96", "3", "-13.3")):
        V, I = _sol(f"I1 0 a AC {i0[0]} {i0[1]}\nR1 a x 1\nL1 x b 5\nV2 b 0 AC 230 0\n")
        _fasor(V["a"], v1, ang)
        _r(100 * (abs(V["a"]) - 230) / abs(V["a"]), dv)
    DISCREPANCIAS["7.19"] = "a) ΔV = 2,95 %: (237,5 − 230)/237,5 = 3,16 % (b y c sí cuadran)"


def test_7_20_a_7_24():
    # 7.20 (ω = 100, eficaces): i_a = 10∠−90°, i_b = 10∠0°
    V, I = _sol("I1 0 T1 AC 10 -90\nR1 T1 0 1\nL1 T1 T2 0.01\nC1 T2 0 0.01\nR2 T2 x 1\nL2 x 0 0.01\n"
                "I2 0 T2 AC 10 0\n", 100)
    _fasor(I["C1"], "7.071", "45")
    _no(_fasor, I["C1"], "10", "0")
    DISCREPANCIAS["7.20"] = "I_C = 10∠0°: con la figura sale 7,071∠45° (y su i_C(t) = √2·cos no es 10∠0° eficaz)"
    # 7.21 (ω = 10, pico)
    V, I = _sol("V1 p L AC 20 -45\nR1 p R 1\nV2 q L AC 14.142135623730951 0\nC1 q r 0.1\nL1 r R 0.1\n"
                "L2 r 0 0.1\nR2 L 0 1\nI1 0 R AC 14.142135623730951 -90\n", 10)
    _fasor(-I["V1"], "10", "-135")
    _fasor(-I["V2"], "14.142", "90")
    _fasor(V["R"], "31.623", "-26.56")
    # 7.22 (ω = 1): ninguna lectura del cruce da lo impreso
    V, I = _sol("V1 p 0 AC 10 45\nR1 p n 0.5\nC1 0 m 2\nV2 m 0 AC 4 -45\nL1 m n 1\nC2 n 0 1\n")
    _fasor(I["L1"], "8.944", "161.57")
    _no(_fasor, I["L1"], "6.71", "153.4")
    DISCREPANCIAS["7.22"] = ("I_L = 6,71∠153,4°: con la figura, 8,944∠161,57° (y 17,89∠161,57° si el "
                             "carril inferior no se une a v_b)")
    # 7.23
    V, I = _sol("I1 0 T1 AC 10 -90\nR1 T1 0 1\nL1 T1 T2 1\nC1 T2 0 1\nR2 T2 x 1\nL2 x T3 1\nV1 T3 0 AC 10 0\n")
    _fasor(I["C1"], "10", "0")
    # 7.24 (ω = 10)
    V, I = _sol("V1 a 0 AC 2.8284271247461903 0\nR1 a b 1\nL1 b c 0.1\nC1 c 0 0.1\nL2 c d 0.1\nR2 d 0 1\n", 10)
    _fasor(I["R1"], "1.4142", "0")
    V, I = _sol("V1 a 0 AC 0 0\nR1 a b 1\nL1 b c 0.1\nC1 c 0 0.1\nL2 c d 0.1\nR2 d 0 1\nI1 0 d AC 5 0\n", 10)
    _fasor(I["R1"], "2.5", "90")
    DISCREPANCIAS["7.24"] = ("i₀ = 5√2·cos(10t) − 2,5∠0°: por superposición i₀' = √2·cos(10t) e "
                             "i₀'' = 2,5∠90° A")


def test_7_25_reciprocidad():
    V, I = _sol("V1 s 0 AC 50 90\nR1 s a 2\nL1 a m 4\nR2 m 0 3\nR3 a q 2\nC1 q 0 0.5\n")
    _fasor(I["R3"], "10.1", "129.1")
    V, I = _sol("R1 0 a 2\nL1 a m 4\nR2 m 0 3\nV2 r a AC 50 90\nR3 r q 2\nC1 q 0 0.5\n")
    _fasor(I["R1"], "10.1", "129.1")                 # I_x hacia arriba (0 → a): lo mismo, reciprocidad


def test_7_26_a_7_30_thevenin():
    vth, zth, inn = _th("V1 s 0 AC 58.8 -17.4\nR1 s a 5\nL1 a 0 5\nR2 a A 2\nR3 A B 6\nL2 0 B 3\n", 1, "A", "B")
    _fasor(zth, "3.6", "23.06")
    _fasor(vth, "21.05", "-0.05")
    _no(_fasor, vth, "20", "0")
    DISCREPANCIAS["7.26"] = "V_th = 20∠0° (de ahí I_N = 5,56): con 58,8∠−17,4° V es 21,05∠−0,05° (I_N = 5,85)"
    vth, zth, inn = _th("R1 T y 3\nC1 y 0 0.25\nV1 p T AC 10 45\nR2 p A 5\nV2 T z AC 20 0\nR3 z 0 10\n",
                        1, "A", "0")
    _r(abs(zth), "8.26")
    _fasor(vth, "13.30", "11.92")
    DISCREPANCIAS["7.27"] = ("V_th = 11,5∠−95,8°: es lo que sale con la fuente de 10∠45° al revés; la "
                             "figura pone el + hacia A (13,30∠11,92°); fase de Z_th −15,17°, no −15,8°")
    vth, zth, inn = _th("I1 0 T AC 5 30\nR1 T x 5\nL1 x 0 5\nR2 T A 10\nR3 A y 5\nL2 y 0 5\n", 1, "A", "0")
    _fasor(vth, "11.18", "93.43")
    _fasor(zth, "5", "36.87")
    _fasor(inn, "2.24", "56.56")
    w = 100 * math.pi
    vth, zth, inn = _th(f"V1 s 0 AC 240 0\nR1 s T 2\nR2 T A 2\nL1 A 0 {0.06 / math.pi}\n"
                        f"C1 T B {5e-3 / (2 * math.pi)}\nR3 B 0 6\n", w, "A", "B")
    _r(abs(vth), "47.17")
    _r(abs(zth), "4.32")
    _fasor(inn, "10.91", "0")
    _ang(math.degrees(cmath.phase(vth)), "-31.61")
    _r(abs(vth) ** 2 / (4 * zth.real), "151.05")
    DISCREPANCIAS["7.30"] = "fase de V_th y Z_th −31,17°: es −31,61°; P_máx = 151,05 W (imprime 151,16)"


def test_7_29_y_7_31_potencias_eficaces():
    V, I = _sol("V1 a 0 AC 20 0\nC1 a A 0.5\nV2 0 b AC 80 90\nL1 b A 4\nV3 c 0 AC 40 -90\nL2 c r 2\nR1 A r 2\n")
    _fasor(V["A"] - V["0"], "120", "180")
    _r(abs(I["R1"]) ** 2 * 2, "4000")
    POT["7.29"] = "eficaz"
    w = 100 * math.pi
    V, I = _sol(f"V1 s 0 AC 240 0\nL1 s x {0.06 / math.pi}\nR1 x A 2\nL2 A y {0.07 / math.pi}\nR2 y 0 6\n"
                f"R3 A z 2\nL3 z r {0.04 / math.pi}\nI1 0 r AC 10 90\n", w)
    _fasor(V["A"], "109.387", "-2.65")
    _fasor(I["L1"], "20.685", "-69.35")
    _fasor(I["L2"], "11.864", "-52.05")
    _fasor(V["s"] * I["L1"].conjugate(), "4964.561", "69.35")
    _fasor(V["r"] * (10j).conjugate(), "708.62", "-77.83")
    POT["7.31"] = "eficaz (referencia seno)"


def test_7_32_aritmetica_de_amperimetros():
    i2, i3, it = P(12.728, 45), P(18, 0), P(33.75, 0)
    i1 = it - i2 - i3
    _r(abs(i1), "11.25")
    _ang(math.degrees(cmath.phase(i1)), "-53.13")
    DISCREPANCIAS["7.32"] = "I₁ = 11,25∠−53,15°: es −53,13°"


def test_7_33_a_7_36():
    vth, zth, _ = _th("V1 T 0 AC 20 0\nR1 T A 21\nR2 A x 12\nL1 x 0 24\nR3 T B 50\nR4 B y 30\nL2 y 0 60\n",
                      1, "A", "B")
    _fasor(zth, "47.35", "26.81")
    _fasor(vth, "0.329", "170.5")
    DISCREPANCIAS["7.33"] = "V_th = 0,326∠169,4°: es 0,3288∠170,54°"
    V, I = _sol("V1 T 0 AC 10 0\nR1 T x 2\nC1 x m 0.5\nV2 m r AC 50 30\nL1 m n 5\nR2 0 n 5\nR3 n y 2\n"
                "C2 y r 0.5\nR4 0 r 10\n")
    _fasor(V["0"] - V["r"], "21.14", "40.59")
    DISCREPANCIAS["7.34"] = ("V₀ = 4,35∠−194,15° no sale con ninguna polaridad de las fuentes; la "
                             "figura (250 ppp) da 21,14∠40,59° V")
    V, I = _sol("I1 0 T AC 10 -90\nV1 Q T AC 1000 0\nC1 T Q 100u\nR1 Q y 100\nL1 y 0 1\nC2 T n 100u\n"
                "I2 n 0 AC 10 0\n", 100)
    _fasor(-I["V1"], "10", "180")
    s = -V["n"] * (10 + 0j).conjugate()
    _r(abs(s), "14142.1")
    _r(s.real, "10000")
    _r(s.imag, "10000")
    POT["7.35"] = "eficaz"
    V, I = _sol("F1 0 T Vs 2\nR0 T 0 2\nL1 U u1 2\nVs u1 T 0\nC1 U 0 {1/3}\nV1 U 0 AC 12 0\n")
    _r(abs(V["T"]) ** 2 / 2, "64.8")
    _no(_r, abs(V["T"]) ** 2 / 2 / 2, "32.49")
    DISCREPANCIAS["7.36"] = "P_R0 = 32,49 W: es 64,8 W en eficaz y 32,4 W en pico"


def test_7_37_a_7_40_potencias_de_pico():
    V, I = _sol("V1 s 0 AC 24 0\nR1 s a 1\nC1 a 0 1\nE1 b a c 0 4\nL1 b 0 1\nR2 b c 1\nR3 c 0 1\n")
    _fasor(V["c"], "5.82", "104.04")
    absorbida = (abs(I["R1"]) ** 2 + abs(I["R2"]) ** 2 + abs(I["R3"]) ** 2) / 2
    _r(absorbida, "321.9")
    DISCREPANCIAS["7.37"] = "V₀ = 5,83∠104°: es 5,821∠104,04°; P = 321,88 W (imprime 321,8)"
    POT["7.37"] = POT["7.38"] = POT["7.39"] = POT["7.40"] = "pico (½·Re VI*)"
    for pid, net, pmax, zc in (
            ("7.38", "R1 TL 0 1\nV1 a TL AC 12 0\nVs a a1 0\nR2 a1 0 2\nH1 b a Vs 2\nC1 b 0 1\nL1 b c 2\n",
             "24", (0.48, -1.36)),
            ("7.39", "G1 T 0 m 0 2\nR1 T 0 2\nV1 T m AC 12 0\nC1 m 0 1\nR2 m c 1\n", "0.46", (1.34, 0.14)),
            ("7.40", "E1 T 0 b 0 2\nR1 T a 1\nL1 a 0 1\nV1 b a AC 12 0\nR2 b 0 1\nR3 b c 1\n", "36", (1, -1))):
        vth, zth, _ = _th(net, 1, "c", "0")
        _r(abs(vth) ** 2 / (8 * zth.real), pmax)
        _r(zth.conjugate().real, f"{zc[0]}")
        _r(zth.conjugate().imag, f"{zc[1]}")


def test_defecto_fase_ac_del_netlist():
    """Defecto hallado al montar este capítulo (2026-11-01): el parser SPICE guardaba la
    fase de «AC 10 30» solo en ``ac_phase`` y el RPS lee ``phase``: los 30° se perdían en
    silencio. 10∠30° − 10∠−90° = 17,32∠60°."""
    V, I = _sol("V1 a 0 AC 10 30\nR1 a 0 1\n")
    _fasor(V["a"], "10", "30")
    V, I = _sol("V1 a 0 AC 10 30\nV2 b 0 AC 10 -90\nR1 a b 1\n")
    _fasor(I["R1"], "17.3205", "60")
