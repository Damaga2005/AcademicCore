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
from tests.test_circuits_examenes_tc_resueltos import PI

# ---------------------------------------------------------------------------
# Utilidades
# ---------------------------------------------------------------------------


def _fhz(w) -> str:
    from decimal import Decimal
    return f"{Decimal(repr(float(w))) / (2 * PI)} Hz"


def _red(net: str):
    from academic_core.domain.circuits.circuits import spice as SP
    c, inf = SP.parse_spice("ca\n" + net + ".end\n")
    assert not inf.ignoradas, inf.ignoradas          # nada se descarta en silencio
    return c


def _sol(net: str, w=1):
    r = solve_fasorial(_red(net), _fhz(w))
    assert r.sello.veredicto == "verificado", r.sello
    V = {k: cmath.rect(float(m), float(p)) for k, (m, p) in r.tensiones.items()}
    V["0"] = 0j
    I = {k: cmath.rect(float(m), float(p)) for k, (m, p) in r.corrientes.items()}
    return V, I


def _c(z) -> complex:
    m, p = to_polar(z)
    return cmath.rect(float(m), float(p))


def _th(net: str, w, a: str, b: str):
    e = analyze_ac_thevenin(_red(net), PortDefinition(a, b), parse_quantity(_fhz(w)))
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


_PCACHE: dict = {}


def P(m, deg) -> complex:
    """Fasor m∠deg: lo EVALUA EL MOTOR (Math Lab, evaluador complejo: m (cos a + j sen a)); el resto de la aritmetica de fasores de las pruebas sigue en python."""
    clave = (float(m), float(deg))
    if clave not in _PCACHE:
        from tests._ml_eval import ev
        _PCACHE[clave] = ev(f"({m!r})*(cos(({deg!r})*pi/180)+j*sin(({deg!r})*pi/180))")
    return _PCACHE[clave]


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


# ===========================================================================
# Capítulo 8. Representación gráfica (4 problemas)
# ===========================================================================

SIN_MOTOR |= {"8.2"}


def test_8_1_a_8_4():
    w = 100 * math.pi
    V, I = _sol(f"V1 a 0 AC 220 0\nR1 a 0 22\nL1 a 0 {0.2 / math.pi}\nC1 a 0 {1e-3 / math.pi}\n", w)
    _fasor(I["R1"], "10", "0")
    _fasor(I["L1"], "11", "-90")
    _fasor(I["C1"], "22", "90")
    _fasor(I["R1"] + I["L1"] + I["C1"], "14.87", "47.7")
    # 8.2: aritmética de amperímetros
    _fasor(P(3, 60) + P(3, -30), f"{3 * math.sqrt(2):.4f}", "15")
    _r(math.cos(math.radians(15)), "0.966")
    # 8.3: S = |V|²/Z*; el libro usa amplitudes de pico (½)
    r1, x1 = 4 * math.cos(math.pi / 6), 4 * math.sin(math.pi / 6)
    r2, x2 = 5 * math.cos(math.pi / 3), 5 * math.sin(math.pi / 3)
    V, I = _sol(f"V1 a 0 AC {20 * math.sqrt(2)} 60\nR1 a x {r1}\nL1 x 0 {x1}\nR2 a y {r2}\nL2 y 0 {x2}\n")
    s1 = V["a"] * I["R1"].conjugate() / 2
    s2 = V["a"] * I["R2"].conjugate() / 2
    _fasor(s1, "100", "30")
    _fasor(s2, "80", "60")
    _fasor(s1 + s2, "174", "43.3")
    _r(s1.real, "86.6")
    _r(s2.imag, "69.28")
    POT["8.3"] = "pico (½·Re VI*)"
    # 8.4: Q_T = 2500 var fija |V|
    vv = math.sqrt(2500 / (4 / 32 + 6 / 180))
    V, I = _sol(f"V1 a 0 AC {vv} 0\nR1 a x 4\nL1 x 0 4\nR2 a y 12\nL2 y 0 6\n")
    s = -V["a"] * I["V1"].conjugate()
    _r(s.imag, "2500")
    _r(s.real, "3026")
    _fasor(s, "3925", "39.56")
    p1, p2 = abs(I["R1"]) ** 2 * 4, abs(I["R2"]) ** 2 * 12
    _r(p1, "1974")
    _r(p2, "1053")
    _no(_r, p1, "1975")
    DISCREPANCIAS["8.4"] = ("redondea: P₁ = 1973,7 W (imprime 1975), P₂ = 1052,6 W (1050), "
                            "S = 3925,4∠39,56° VA (3924,36∠39,57°)")
    POT["8.4"] = "eficaz"


# ===========================================================================
# Capítulo 9. Filtros (10 problemas)
# ===========================================================================

FUERA["9.5"] = "el enunciado no da R₁ ni L₂ (solo su cociente se deduce de a); b) no se puede rehacer"


def test_9_filtros_simbolicos():
    from fractions import Fraction as F
    from tests.test_circuits_examenes_tc_resueltos import _h, _misma, red
    h = _h(red("V1 in 0 1\nR1 in out 5k\nC1 out 0 1u\n"), {"R1": "R", "C1": "C"})
    _misma(h, lambda R, C, s: 1 / (1 + s * R * C), ("R", "C"))                 # 9.1
    h = _h(red("V1 in 0 1\nC1 in a 1m\nL1 a 0 10\nR1 a out 0.001\nR2 out 0 1e15\n".replace(
        "R1 a out 0.001\nR2 out 0 1e15\n", "R1 out 0 100\n").replace("L1 a 0 10", "L1 out 0 10").replace(
        "C1 in a 1m", "C1 in out 1m")), {"C1": "C", "L1": "L", "R1": "R"})
    _misma(h, lambda C, L, R, s: s * s * L * C * R / (s * s * L * C * R + s * L + R), ("C", "L", "R"))   # 9.7
    h = _h(red("V1 in 0 1\nL1 in out 10\nC1 out 0 1m\nR1 out 0 100\n"), {"C1": "C", "L1": "L", "R1": "R"})
    _misma(h, lambda C, L, R, s: R / (R + s * L * (1 + s * R * C)), ("C", "L", "R"))  # 9.8
    h = _h(red("V1 in 0 1\nR1 in out 1k\nC1 in out 1u\nR2 out 0 2k\n"), {"R1": "R1", "C1": "C", "R2": "R2"})
    _misma(h, lambda R1, C, R2, s: R2 * (1 + s * R1 * C) / (R1 + R2 + s * R1 * R2 * C), ("R1", "C", "R2"))  # 9.9
    h = _h(red("V1 in 0 1\nR1 in a 1k\nR2 a 0 1k\nC1 in b 1u\nR3 b 0 2k\nE1 out 0 a b 1\n"),
           {"R1": "R1", "R2": "R1", "C1": "C", "R3": "R2"})
    _misma(h, lambda R1, C, R2, s: (1 - s * C * R2) / (2 * (1 + s * C * R2)), ("R1", "C", "R2"))  # 9.10
    # 9.7 y 9.8 con los valores: LCR = 1 → s²/(s² + 10s + 100) y 100/(s² + 10s + 100)
    for s in (F(1, 3), F(7), F(25, 2)):
        assert s * s * F(1, 100) * 100 / (s * s * F(1, 100) * 100 + 10 * s + 100) * 100 == 100 * s * s / (s * s + 10 * s + 100)


def test_9_filtros_numericos():
    # 9.2
    for net, of in (("V1 a 0 AC 1 0\nR1 a b 7k\nR2 b 0 3k\n", "0.3"),
                    ("V1 a 0 AC 1 0\nR1 a b 7k\nR2 b 0 3k\nR3 b 0 20k\n", "0.27")):
        V, I = _sol(net, 1)
        _r(abs(V["b"]), of)
    # 9.3: |Av| = 0,5 a 50 Hz → f_x = 50√3 Hz y L = R/(2π f_x) = 91,9 H; |Av| = 0,9 a 178,8 Hz
    fx = 50 * math.sqrt(3)
    L = 50e3 / (2 * math.pi * fx)
    _r(L, "91.9")
    for f, of in ((50, "0.5"), (fx / math.sqrt(1 / 0.81 - 1), "0.9")):
        V, I = _sol(f"V1 a 0 AC 1 0\nR1 a b 50k\nL1 b 0 {L}\n", 2 * math.pi * f)
        _r(abs(V["b"]), of)
    _r(fx / math.sqrt(1 / 0.81 - 1), "179")
    DISCREPANCIAS["9.3"] = "unidades: escribe f_x = 50√3 MHz, L = 91,9 µH y f = 179 MHz; son Hz, H y Hz"
    # 9.4: |Av| = 0,5 → ω = √3/(R₁C₂) = 8660 rad/s, f = 1378 Hz
    w = math.sqrt(3) / (100 * 2e-6)
    V, I = _sol("V1 a 0 AC 1 0\nR1 a b 100\nC1 b 0 2u\n", w)
    _r(abs(V["b"]), "0.5")
    _r(w, "8660")
    _r(w / (2 * math.pi), "1378")
    # 9.6: ω = 2,5·ω_x con ω_x = R/L
    w = 2.5 * 2000 / 0.05
    V, I = _sol("V1 a 0 AC 1 0\nR1 a b 2k\nL1 b 0 0.05\n", w)
    _fasor(V["b"], "0.928", "21.8")


# ===========================================================================
# Capítulo 10. Circuitos magnéticamente acoplados (20 problemas)
# ===========================================================================


def _mna_mutuas_flotante(elems, w):
    """MNA complejo mínimo e INDEPENDIENTE del motor (para acoplos múltiples, que el
    parser rechaza): R, L, C, V(fasor) y mutuas M entre bobinas (puntos en el primer nudo)."""
    nudos = sorted({n for e in elems if e[0] in "RLCV" for n in e[2:4]} - {"0"})
    ix = {n: i for i, n in enumerate(nudos)}
    ramas = [e[1] for e in elems if e[0] in "LV"]
    rx = {r: len(nudos) + i for i, r in enumerate(ramas)}
    n = len(nudos) + len(ramas)
    A = [[0j] * n for _ in range(n)]
    b = [0j] * n
    lval = {e[1]: e[4] for e in elems if e[0] == "L"}

    def kcl(nodo, col, val):
        if nodo != "0":
            A[ix[nodo]][col] += val
    for e in elems:
        tipo, ref, p, q = e[0], e[1], e[2] if len(e) > 2 else None, e[3] if len(e) > 3 else None
        if tipo in "RC":
            y = 1 / e[4] if tipo == "R" else 1j * w * e[4]
            for a_, b_, s in ((p, p, 1), (q, q, 1), (p, q, -1), (q, p, -1)):
                if a_ != "0" and b_ != "0":
                    A[ix[a_]][ix[b_]] += s * y
        elif tipo in "LV":
            k = rx[ref]
            kcl(p, k, 1)
            kcl(q, k, -1)
            if p != "0":
                A[k][ix[p]] += 1
            if q != "0":
                A[k][ix[q]] -= 1
            if tipo == "L":
                A[k][k] -= 1j * w * lval[ref]
            else:
                b[k] = e[4]
    for e in elems:
        if e[0] == "M":
            a_, b_, m = e[1], e[2], e[3]
            A[rx[a_]][rx[b_]] -= 1j * w * m
            A[rx[b_]][rx[a_]] -= 1j * w * m
    # Gauss con pivote
    for c in range(n):
        piv = max(range(c, n), key=lambda r: abs(A[r][c]))
        A[c], A[piv], b[c], b[piv] = A[piv], A[c], b[piv], b[c]
        for r in range(n):
            if r != c and A[r][c] != 0:
                f = A[r][c] / A[c][c]
                A[r] = [x - f * y for x, y in zip(A[r], A[c])]
                b[r] -= f * b[c]
    sol = [b[i] / A[i][i] for i in range(n)]
    V = {nd: sol[ix[nd]] for nd in nudos}
    V["0"] = 0j
    I = {r: sol[rx[r]] for r in ramas}
    return V, I


def _con_modulo(elems, w):
    """Los mismos `elems` por `acoplos.solve_rps_acoplada` (acoplos múltiples nativos)."""
    from decimal import Decimal as D
    from academic_core.domain.circuits.circuit import Circuit, Component
    from academic_core.domain.circuits.circuits.acoplos import solve_rps_acoplada

    def dec(x):
        return format(D(repr(float(x))), "f")
    c = Circuit("acoplado")
    mutuas = []
    unidad = {"R": "ohm", "L": "H", "C": "F"}
    for e in elems:
        t = e[0]
        if t == "M":
            mutuas.append((e[1], e[2], D(repr(float(e[3])))))
        elif t == "V":
            z = complex(e[4])
            deg = math.degrees(cmath.phase(z)) if z != 0 else 0.0
            if abs(deg - round(deg / 90) * 90) < 1e-9:                      # fase en un eje: exacta
                deg = round(deg / 90) * 90
            c.add(Component(e[1], "V", parse_quantity(f"{dec(abs(z))} V"), {"+": e[2], "-": e[3]},
                            {"phase": str(deg) if deg != round(deg) else str(int(round(deg)))}))
        else:
            c.add(Component(e[1], t, parse_quantity(f"{dec(e[4])} {unidad[t]}"), {"1": e[2], "2": e[3]}))
    inf = solve_rps_acoplada(c, D(repr(float(w))), mutuas)
    V = {k: complex(float(z.re), float(z.im)) for k, z in inf.tensiones.items()}
    I = {k: complex(float(z.re), float(z.im)) for k, z in inf.corrientes.items()}
    return V, I


def _mna_mutuas(elems, w):
    """Cada llamada corre el módulo y el oráculo flotante: tienen que coincidir (1e-9); se devuelve el del módulo."""
    V1, I1 = _mna_mutuas_flotante(elems, w)
    V, I = _con_modulo(elems, w)
    for k, z in V1.items():
        assert abs(V[k] - z) < 1e-9 * (1 + abs(z)), (k, V[k], z)
    for k, z in I1.items():
        assert abs(I[k] - z) < 1e-9 * (1 + abs(z)), (k, I[k], z)
    return V, I


def test_mna_mutuas_coincide_con_el_motor_con_un_solo_acoplo():
    """El oráculo propio frente al motor donde ambos aplican (10.7)."""
    V, I = _sol("V1 s 0 AC 10 0\nR1 s a 5\nL1 a m 5\nC1 m 0 0.1\nL2 b m 5\nK1 L1 L2 0.4\nR2 b r 5\n"
                "V2 r 0 AC 10 90\n")
    V2, I2 = _mna_mutuas([("V", "V1", "s", "0", 10 + 0j), ("R", "R1", "s", "a", 5), ("L", "L1", "a", "m", 5),
                          ("C", "C1", "m", "0", 0.1), ("L", "L2", "b", "m", 5), ("M", "L1", "L2", 2),
                          ("R", "R2", "b", "r", 5), ("V", "V2", "r", "0", 10j)], 1)
    for k in ("a", "m", "b"):
        assert abs(V[k] - V2[k]) < 1e-9


# 10.2, 10.5, 10.17, 10.19 y 10.20 (acoplos múltiples) ejercen `acoplos.solve_rps_acoplada` desde 2026-11-02;
# el oráculo flotante propio queda como segundo camino en `_mna_mutuas`.
LECTURAS = {
    "10.1": "sin puntos: el signo de M sale del sentido de los devanados; aditivo (el otro da 7,98∠28,6°)",
    "10.2": "sin puntos: M₁₂ y M₂₃ sustractivas, M₁₃ aditiva (la bobina central va al revés)",
    "10.4": "sin puntos: sustractivo (el aditivo da 4,47∠−26,7°)",
    "10.5": "sin puntos: como 10.2 (la de 100 mH va al revés)",
    "10.6": "sin puntos: aditivo (el otro da 2,53∠5,4° Ω)",
}


def test_10_1_a_10_6_sin_puntos():
    V, I = _sol("V1 s 0 AC 10 0\nR1 s a 5\nL1 a m 5\nV2 r 0 AC 10 90\nR2 r b 5\nL2 b m 5\nK1 L1 L2 0.4\n"
                "C1 m 0 0.1\n")
    _fasor(V["m"], "10.15", "23.96")
    _no(_r, abs(V["m"]), "10.16")
    DISCREPANCIAS["10.1"] = "V_C = 10,16∠24°: es 10,153∠23,96°"
    # 10.2 y 10.5: serie con tres mutuas (oráculo propio)
    els = [("V", "V1", "A", "0", 1 + 0j), ("L", "L1", "A", "x", 3), ("L", "L2", "y", "x", 5),
           ("L", "L3", "y", "0", 6), ("M", "L1", "L2", 2), ("M", "L2", "L3", 3), ("M", "L1", "L3", 4)]
    V, I = _mna_mutuas(els, 1)
    _fasor(1 / I["V1"] * -1, "12", "90")
    l1, l2, l3 = 0.2, 0.1, 0.05
    els = [("V", "V1", "A", "0", 1 + 0j), ("L", "L1", "A", "x", l1), ("L", "L3", "x", "y", l3),
           ("L", "L2", "0", "y", l2), ("M", "L1", "L2", 0.5 * math.sqrt(l1 * l2)),
           ("M", "L2", "L3", 0.5 * math.sqrt(l2 * l3)), ("M", "L1", "L3", 0.5 * math.sqrt(l1 * l3))]
    V, I = _mna_mutuas(els, 1)
    _r(abs(1 / I["V1"]) * 1000, "238")
    # 10.3: las ecuaciones de malla del libro las cumple la solución del motor
    V, I = _sol("V1 g 0 AC 7 20\nR3 g c 3\nL1 c a 2\nR1 a 0 5\nL2 c b 4\nR2 b 0 6\nK1 L1 L2 0.5\n")
    ia, ib = I["R1"], I["R2"]            # mallas: suben juntas por la fuente y R3, bajan por R1 y R2
    m = 0.5 * math.sqrt(8)
    for x, y, r, l in ((ia, ib, 5, 2), (ib, ia, 6, 4)):
        assert abs(r * x + 1j * l * x + 3 * (x + y) + 1j * m * y - P(7, 20)) < 1e-9
    # 10.4
    V, I = _sol("V1 s 0 AC 50 0\nL1 s a 5\nR1 a b 10\nL2 b c 3\nK1 L1 L2 -0.65\nC1 c 0 0.125\n")
    _r(0.65 * math.sqrt(15), "2.517")
    _fasor(-I["V1"], "4.46", "26.7")
    # 10.6
    V, I = _sol(f"V1 A 0 AC 1 0\nR1 A a 5\nL1 a 0 2\nR2 A b 5\nL2 b 0 3\nK1 L1 L2 {2 / math.sqrt(6)}\n")
    _r(abs(1 / I["V1"]), "3.38")
    _fasor(-I["V1"], "0.296", "-41.68")
    DISCREPANCIAS["10.6"] = "fase ±41,75°: es ±41,68°"


def test_10_7_a_10_13_con_puntos():
    V, I = _sol("V1 s 0 AC 10 0\nR1 s a 5\nL1 a m 5\nC1 m 0 0.1\nL2 b m 5\nK1 L1 L2 0.4\nR2 b r 5\n"
                "V2 r 0 AC 10 90\n")
    _fasor(I["C1"], "1.015", "113.96")
    _fasor(I["V2"], "1.715", "-73.04")
    DISCREPANCIAS["10.7"] = ("«I_a» = 1,015∠113,96° es la corriente del condensador (la de malla es "
                             "0,718∠−82,97°); I_b = 1,715∠−73,04° (imprime 1,718∠−73°)")
    V, I = _sol(f"V1 s 0 AC 50 45\nR1 s x 3\nL1 x m 4\nL2 m 0 5\nK1 L1 L2 {3 / math.sqrt(20)}\nC1 m 0 0.125\n")
    _fasor(-I["V1"], "1.37", "-40.28")
    _fasor(-I["C1"], "3.66", "-40.28")
    _fasor(V["m"], "29.26", "49.72")
    DISCREPANCIAS["10.8"] = "V_L = 29,27∠49,72°: es 29,258; I_b con el sentido dibujado es 3,66∠139,72°"
    vth, zth, inn = _th(f"V1 s 0 AC 10 0\nR1 s a 4\nL1 a m 10\nR2 m A 3\nL2 n m 5\nK1 L1 L2 {6 / math.sqrt(50)}\n"
                        "R3 n 0 4\n", 1, "A", "0")
    _fasor(vth, "4.82", "-34.6")
    _fasor(zth, "8.63", "48.8")
    _fasor(inn, "0.56", "-83.39")
    DISCREPANCIAS["10.9"] = "|Z_th| = 8,62 Ω: es 8,630"
    _, z, _ = _th(f"R1 A a 3\nL1 a m 4\nL2 m 0 5\nK1 L1 L2 {3 / math.sqrt(20)}\nC1 m 0 0.125\n", 1, "A", "0")
    _r(z.real, "3")
    _r(z.imag, "36.33")
    _fasor(z, "36.46", "85.28")
    _, z, _ = _th("R1 A a 2\nL1 a 0 5\nR2 A b 2\nL2 0 b 5\nK1 L1 L2 0.4\n", 1, "A", "0")
    _r(z.real, "1")
    _r(z.imag, "1.5")
    _, z, _ = _th(f"L1 A m 5\nL2 0 m 8\nK1 L1 L2 {4 / math.sqrt(40)}\nR1 m r 2\nC1 A r {1 / 3}\nR2 r 0 4\n",
                  1, "A", "0")
    _fasor(z, "7.78", "36.76")
    _r(z.real, "6.23")
    _r(z.imag, "4.65")
    DISCREPANCIAS["10.12"] = "forma binómica 6,22 + j4,67: es 6,231 + j4,654 (la polar sí cuadra)"
    vth, zth, _ = _th("V1 s 0 AC 10 0\nR1 s a 4\nL1 a A 8\nL2 b A 8\nK1 L1 L2 0.625\nR2 b r 4\n"
                      "V2 r 0 AC 10 90\n", 1, "A", "0")
    _fasor(vth, "7.07", "45")
    _fasor(zth, "6.8", "72.9")


def test_10_14_a_10_20():
    # 10.14: v_AB = 25∠0° (eficaz) en vacío; e_g se despeja por linealidad
    vth, zth, _ = _th(f"V1 s 0 AC 1 0\nR1 s a 1\nL1 a m 3\nR2 m p 4\nC1 p 0 0.25\nL2 m A 1.5\n"
                      f"K1 L1 L2 {1 / math.sqrt(4.5)}\n", 1, "A", "0")
    eg = 25 / vth
    _fasor(eg, "19.91", "40")
    _fasor(25 / zth, "3.6", "-52.9")
    _fasor(zth, "6.94", "52.88")
    _r(25 ** 2 / (4 * zth.real), "37.27")
    DISCREPANCIAS["10.14"] = "Z_th = 6,94∠−52,9°: es 6,946∠+52,88° (I_N = V_th/Z_th sí lleva −52,9°)"
    # 10.15 (ω = 100π, eficaces)
    w = 100 * math.pi
    vth, zth, inn = _th(f"V1 s 0 AC 240 30\nR1 s x 6\nC1 x y {1 / w}\nL1 y 0 8m\nL2 z 0 12m\n"
                        f"K1 L1 L2 {6 / math.sqrt(96)}\nR2 z q 3\nC2 q A {1 / w}\nR3 A r 8\nL3 r 0 {6 / w}\n"
                        f"R4 A t 6\nC3 t 0 {1 / (8 * w)}\n", w, "A", "0")
    _fasor(vth, "48.4", "88.94")
    _fasor(zth, "2.93", "19.57")
    _fasor(inn, "16.53", "69.4")
    _r(abs(vth) ** 2 / (4 * zth.real), "212.24")
    POT["10.15"] = "eficaz"
    # 10.16: con |I_g| y L₃ del libro, amperímetro 2 A y vatímetro 500 W
    w = 2 * math.pi * 50
    V, I = _sol(f"I1 BL TL AC 4.7434 153.43\nR1 TL BL 250\nL1 TL BL 1.19366\nL2 Z P 0.79577\n"
                f"K1 L1 L2 {0.79577 / math.sqrt(1.19366 * 0.79577)}\nVs P Q 0\nR2 Q Z 250\nC1 Q c 63.6616u\n"
                f"L3 c Z 0.9549\nRg BL 0 1e12\nRz Z 0 1e12\n", w)
    _r(abs(I["V9200"]), "2")
    _r(abs(I["R2"]) ** 2 * 250, "500")
    fase_ig = 153.43 - math.degrees(cmath.phase(V["TL"] - V["BL"]))
    _ang(fase_ig, "-40.6")
    DISCREPANCIAS["10.16"] = ("|I_g| = 4,7434 A y L₃ = 0,9549 H reproducen A = 2 A y W = 500 W, pero con "
                              "V_R1 en 0° la fase de I_g es −40,6°, no 153,43°")
    # 10.17 (oráculo propio: tres mutuas)
    for sg in ((1, 1, 1),):
        V, I = _mna_mutuas([("V", "V1", "TL", "0", 50 + 0j), ("C", "C1", "TL", "TR", 1 / 50),
                            ("L", "L1", "TL", "m", 40), ("L", "L2", "TR", "m", 60), ("L", "L3", "0", "m", 80),
                            ("R", "R1", "TR", "0", 100), ("M", "L1", "L2", 20), ("M", "L1", "L3", 10),
                            ("M", "L2", "L3", 30)], 1)
        i0 = (V["TL"] - V["TR"]) * 1j / 50
        _fasor(i0, "1.304", "62.98")
    DISCREPANCIAS["10.17"] = ("I₀ = 3,2∠−175,2°: con los puntos dibujados sale 1,304∠62,98°, y ninguna "
                              "de las 8 combinaciones de signo de las mutuas da 3,2")
    # 10.18 (pico 8 V → el libro da eficaz)
    V, I = _sol("V1 s 0 AC 8 0\nL1 0 s 10m\nL2 b2 t2 25m\nR1 t2 t3 2\nL3 t3 b2 5m\nRg b2 0 1e12\n"
                "L4 b4 t4 50m\nR2 t4 b4 10\nRg2 b4 0 1e12\nK1 L1 L2 0.9\nK2 L3 L4 1\n", 1000)
    _fasor((V["t4"] - V["b4"]) / math.sqrt(2), "4.33", "132.24")
    DISCREPANCIAS["10.18"] = "fase 132,23°: es 132,241° (y da el eficaz de una fuente de pico)"
    POT["10.18"] = "da el fasor eficaz de una fuente de pico (8·cos)"
    # 10.19 y 10.20 (oráculo propio)
    V, I = _mna_mutuas([("V", "V1", "TL", "0", 60 + 0j), ("V", "V2", "TR", "0", 20j), ("L", "L1", "TL", "x", 100),
                        ("R", "R1", "x", "TR", 80), ("L", "L2", "TL", "m", 50), ("R", "R2", "m", "y", 40),
                        ("C", "C1", "y", "TR", 1 / 20), ("L", "L3", "m", "0", 80), ("M", "L1", "L2", 15),
                        ("M", "L1", "L3", 10), ("M", "L2", "L3", 5)], 1)
    _fasor(I["L1"], "0.4143", "-77.4")
    _fasor(-I["V2"], "1.34", "127.19")
    _fasor(-I["V1"], "1.2703", "-66.28")
    V, I = _mna_mutuas([("V", "V1", "TL", "0", 40 + 0j), ("R", "R1", "TL", "T", 10), ("C", "C1", "T", "R", 0.1),
                        ("L", "L1", "T", "M", 15), ("L", "L2", "0", "M", 25), ("L", "L3", "M", "R", 20),
                        ("R", "R2", "R", "0", 20), ("M", "L1", "L3", 8), ("M", "L3", "L2", 4), ("M", "L1", "L2", 5)], 1)
    _fasor(-I["V1"], "1.28", "-8.69")
    _fasor((V["T"] - V["R"]) * 1j * 0.1, "1.518", "25.01")
    _fasor(V["R"] / 20, "1.308", "36.87")


def test_acoplos_multiples_por_spice_contra_la_inductancia_total_a_mano():
    """Antes se rechazaba (una bobina en dos K). Desde 2026-11-08 el lector hace el
    equivalente exacto por modos (L = Λ·D·Λᵀ). A mano: L1–L2–L3 en serie con I = 1 A a
    ω = 1, v(A) = j·(ΣL + 2·ΣM) con M = k·√(Li·Lj)."""
    from academic_core.domain.circuits.circuits import spice as SP
    _, inf = SP.parse_spice("x\nI1 0 A AC 1\nL1 A x 3\nL2 x y 5\nL3 y 0 6\nK1 L1 L2 0.5\n"
                            "K2 L2 L3 0.5\n.end\n")
    assert not inf.ignoradas
    V, _I = _sol("I1 0 A AC 1\nL1 A x 3\nL2 x y 5\nL3 y 0 6\nK1 L1 L2 0.5\nK2 L2 L3 0.5\n")
    ltot = 14 + 2 * (0.5 * math.sqrt(15) + 0.5 * math.sqrt(30))
    assert abs(V["A"] - 1j * ltot) < 1e-12 * ltot


def _a_spice(elems) -> str:
    """Los `elems` de `_mna_mutuas` como netlist con K (k = M/√(Li·Lj))."""
    ls = {e[1]: e[4] for e in elems if e[0] == "L"}
    out = []
    for e in elems:
        t = e[0]
        if t == "V":
            z = complex(e[4])
            out.append(f"{e[1]} {e[2]} {e[3]} AC {abs(z)!r} {math.degrees(cmath.phase(z))!r}")
        elif t in ("R", "L", "C"):
            out.append(f"{e[1]} {e[2]} {e[3]} {e[4]!r}")
        else:
            out.append(f"K{e[1][1:]}{e[2][1:]} {e[1]} {e[2]} {e[3] / math.sqrt(ls[e[1]] * ls[e[2]])!r}")
    return "\n".join(out) + "\n"


@pytest.mark.parametrize("caso", ["10.17", "10.19", "10.20"])
def test_tres_mutuas_por_spice_igual_que_el_oraculo_propio(caso):
    """Los problemas de tres mutuas que iban con oráculo propio, ahora también por
    `parse_spice` + `solve_fasorial` (equivalente por modos): mismos nudos y corrientes
    que `_mna_mutuas` (módulo `acoplos` y MNA flotante propio) a 10⁻⁹."""
    elems = {
        "10.17": [("V", "V1", "TL", "0", 50 + 0j), ("C", "C1", "TL", "TR", 1 / 50),
                  ("L", "L1", "TL", "m", 40), ("L", "L2", "TR", "m", 60), ("L", "L3", "0", "m", 80),
                  ("R", "R1", "TR", "0", 100), ("M", "L1", "L2", 20), ("M", "L1", "L3", 10),
                  ("M", "L2", "L3", 30)],
        "10.19": [("V", "V1", "TL", "0", 60 + 0j), ("V", "V2", "TR", "0", 20j), ("L", "L1", "TL", "x", 100),
                  ("R", "R1", "x", "TR", 80), ("L", "L2", "TL", "m", 50), ("R", "R2", "m", "y", 40),
                  ("C", "C1", "y", "TR", 1 / 20), ("L", "L3", "m", "0", 80), ("M", "L1", "L2", 15),
                  ("M", "L1", "L3", 10), ("M", "L2", "L3", 5)],
        "10.20": [("V", "V1", "TL", "0", 40 + 0j), ("R", "R1", "TL", "T", 10), ("C", "C1", "T", "R", 0.1),
                  ("L", "L1", "T", "M", 15), ("L", "L2", "0", "M", 25), ("L", "L3", "M", "R", 20),
                  ("R", "R2", "R", "0", 20), ("M", "L1", "L3", 8), ("M", "L3", "L2", 4), ("M", "L1", "L2", 5)],
    }[caso]
    V, I = _sol(_a_spice(elems), 1)
    V2, I2 = _mna_mutuas(elems, 1)
    for k, z in V2.items():
        assert abs(V[k] - z) < 1e-9 * (1 + abs(z)), (caso, k, V[k], z)
    for e in elems:
        if e[0] in ("L", "V"):
            # la corriente de una L del equivalente no existe: se mira la de las V
            if e[0] == "V":
                assert abs(I[e[1]] - I2[e[1]]) < 1e-9 * (1 + abs(I2[e[1]])), (caso, e[1])
    if caso == "10.20":
        _fasor(-I["V1"], "1.28", "-8.69")


# ===========================================================================
# Capítulo 11. Resonancia (10 problemas)
# ===========================================================================

FUERA["11.10"] = ("el enunciado no da ω₀ ni L; la solución (L = 19,5 mH, ω₀ = 1,6·10⁶ rad/s) es "
                  "incoherente con C = 20 µF (daría L = 19,5 nH)")


def _zin(net: str, w) -> complex:
    V, I = _sol("V1 x 0 AC 1 0\n" + net, w)
    return -1 / I["V1"]


def test_11_resonancia():
    # 11.1: el libro calcula con C = 0,4 µF (la figura dice 4 µF)
    for c, f0 in (("0.4u", "355.9"), ("4u", "112.54")):
        w0 = 1 / math.sqrt(0.5 * float(c[:-1]) * 1e-6)
        _r(w0 / (2 * math.pi), f0)
        z = _zin(f"R1 x a 100\nL1 a b 0.5\nC1 b 0 {c}\n", w0)
        _fasor(z, "100", "0")
    a, w0 = 100 / (2 * 0.5), 1 / math.sqrt(0.5 * 0.4e-6)
    for sg, of in ((-1, "340.3"), (1, "372.1")):
        w = math.sqrt(a * a + w0 * w0) + sg * a
        _r(w / (2 * math.pi), of)
        z = _zin("R1 x a 100\nL1 a b 0.5\nC1 b 0 0.4u\n", w)
        assert abs(abs(z) / 100 - math.sqrt(2)) < 1e-9            # media potencia
    DISCREPANCIAS["11.1"] = "f₀ = 355,9 Hz y 340,3/372,1 Hz salen con C = 0,4 µF; con los 4 µF de la figura f₀ = 112,54 Hz"
    # 11.2
    w0 = 1 / math.sqrt(1e-3 * 20e-6)
    _fasor(_zin("C1 x a 20u\nL1 a b 1m\nR1 b 0 7\n", w0), "7", "0")
    _r(w0, "7071")
    _no(_r, w0, "1000")
    DISCREPANCIAS["11.2"] = "ω₀ = 1000 rad/s (159,2 Hz): con 20 µF y 1 mH es 7071 rad/s (1125,4 Hz)"
    # 11.3: con R₁ = R₂ = √(L/C) = 5 Ω resuena a toda frecuencia
    for w in (100, 1000, 7000, 50000):
        _fasor(_zin("R1 x a 5\nL1 a 0 2m\nR2 x b 5\nC1 b 0 80u\n", w), "5", "0")
    # 11.4 / 11.5 / 11.6
    _r(_zin("R1 x a 10\nL1 a 0 10\nR2 x b 6\nC1 b 0 0.5\n", 1).imag, "0")
    y = 1 / complex(6, -2)
    _r(1 / y.real, "6.67")
    _r(-1 / y.imag, "-20")
    DISCREPANCIAS["11.4"] = "X_Cp = j20 Ω: es −j20 Ω (capacitiva)"
    r = math.sqrt(150)
    _r(r, "12.25")
    z = _zin(f"R1 x a {r}\nL1 a 0 10\nR2 x b 10\nC1 b 0 0.2\n", 1)
    _r(z.imag, "0")
    _r(z.real, "7.75")
    y1, y2 = 1 / complex(r, 10), 1 / complex(10, -5)
    _r(-1 / y1.imag, "25")
    _r(-1 / y2.imag, "-25")
    z = _zin("R1 x 0 7.7525512860841095\nL1 x 0 25\nC1 x 0 0.04\n", 1)       # 11.6: el paralelo de 11.5
    _r(z.imag, "0")
    _r(z.real, "7.75")
    # 11.7: máximo de |v_C|
    w0, q = 1 / math.sqrt(2e-3 * 10e-6), 1 / math.sqrt(2e-3 * 10e-6) * 2e-3
    wm = w0 * math.sqrt(1 - 1 / (2 * q * q))
    _r(wm, "7062")
    vs = [abs(_sol(f"V1 x 0 AC 6 0\nR1 x a 1\nL1 a b 2m\nC1 b 0 10u\n", w)[0]["b"]) for w in (wm - 30, wm, wm + 30)]
    assert vs[1] > vs[0] and vs[1] > vs[2]
    _r(vs[1], "84.91")
    DISCREPANCIAS["11.7"] = "|V₀|máx = 84,89 V: es 84,906 V"
    # 11.8
    w0 = 1 / math.sqrt(4e-3 * 25e-6)
    q = w0 * 4e-3 / 0.5
    wm = w0 * math.sqrt(1 - 1 / (2 * q * q))
    v = abs(_sol(f"V1 x 0 AC 12 0\nR1 x a 0.5\nL1 a b 4m\nC1 b 0 25u\n", wm)[0]["b"])
    _r(v, "303.64")
    _r(w0 / q, "125")
    DISCREPANCIAS["11.8"] = ("ω₀ = 3 162 000 rad/s: es 3162,3; |V₀|máx = 305,1 V: es 303,64 V; "
                             "BW = 25,98 rad/s: es ω₀/Q = R/L = 125 rad/s")
    # 11.9 (pico)
    V, I = _sol("I1 0 x AC 10 0\nR1 x 0 500\nL1 x 0 0.5m\nC1 x 0 20u\n", 1e4)
    _r(abs(V["x"]) ** 2 / 500 / 2, "25000")
    _r(1 / (500 * 20e-6), "100")
    V, I = _sol("I1 0 x AC 10 0\nR1 x 0 500\nL1 x 0 0.5m\nC1 x 0 20u\n", 1e4 + 50)
    _r(abs(V["x"]) ** 2 / 500 / 2 / 1000, "12.5")
    DISCREPANCIAS["11.9"] = "«P_LC(ω₀) = 12,5 kW»: el LC no disipa; 12,5 kW es la potencia a ω₀ ± BW/2"
    POT["11.9"] = "pico (½·Re VI*)"


# ===========================================================================
# Capítulo 12. Transitorios (50 problemas; el libro numera uno «2.15»: es el 12.15)
# ===========================================================================

from fractions import Fraction as _F  # noqa: E402

FUERA_MOTOR: dict[str, str] = {}
# Vacío desde 2026-11-02. 12.33, 12.35–12.39, 12.41, 12.43 y 12.44 se cubren con `transitorio_senoidal.py`;
# 12.42 (orden 2) con `laplace_circuito.resolver_laplace`; 12.40 y 12.45 solo piden estados de continua
# (valores en 0⁺ y en ∞), que resuelve el DC con L → fuente de corriente / cortocircuito y C → fuente de
# tensión / abierto. El transitorio de orden 3 de 12.40 no se pide, así que ese caso NO se ejerce.
FUERA["12.23"] = ("lectura dudosa: con la figura tal como se lee, antes de cerrar k no circula corriente "
                  "continua por la 4 kΩ (el libro da −1,034 mA); no se fuerza una lectura")
REDUCIDOS = {
    "12.20": "6 µF en serie con (6 µF ∥ 6 µF) = 4 µF",
    "12.21": "(3 mH ∥ 3 mH) + 3 mH = 4,5 mH",
    "12.22": "2 H ∥ 3 H = 1,2 H",
    "12.47": "(50 nF ∥ 50 nF) en serie con 1/30 µF = 25 nF; 3 kΩ ∥ 6 kΩ = 2 kΩ",
    "12.48": "1/54 mF ∥ 1/27 mF = 1/18 mF (i_C de la de 1/27 = 2/3 del total)",
}


def _tr(antes, despues, ref, x0=None):
    from academic_core.domain.circuits.circuits.transitorio import EstadoInicial, Tramo, solve_transitorio
    from tests.test_circuits_examenes_tc_resueltos import red
    ini = EstadoInicial("valor", _F(x0)) if x0 is not None else \
        EstadoInicial("permanente", circuito_previo=red(antes))
    t = solve_transitorio([Tramo(red(despues), _F(0), None)], ref, ini).tramos[0]
    return _F(t.x0), _F(t.xinf), _F(t.tau)


def _y(net, ref, x, f):
    """Salida y(t) en un instante: el almacén sustituido por una fuente de valor x."""
    from academic_core.domain.circuits.circuits import solver as S
    from tests.test_circuits_examenes_tc_resueltos import red
    ls = []
    for ln in net.strip().splitlines():
        t = ln.split()
        ls.append((f"VX {t[1]} {t[2]} {{{x}}}" if ref[0] == "C" else f"IX {t[1]} {t[2]} {{{x}}}")
                  if t[0] == ref else ln)
    s = S.resolver_dc(red("\n".join(ls) + "\n")).solucion
    return _F(f(s))


def _vn(s, a, b="0"):
    return (_F(0) if a == "0" else _F(s.tensiones[a])) - (_F(0) if b == "0" else _F(s.tensiones[b]))


CASOS_TR = {
    # id: (antes, después, almacén, salida o None, {"y0-","y0+","yinf","k"}: oficial)
    "12.1": ("V1 l 0 12\nR1 l a 6\nL1 a 0 2\nR2 a 0 6\n", "L1 a 0 2\nR2 a 0 6\n", "L1",
             lambda s: -_F(s.corrientes["R2"]), {"y0+": "2", "yinf": "0", "k": "3"}),
    "12.2": ("L1 t 0 2\nR1 t m 6\nR2 m 0 4\nI1 m 0 2\nR3 m 0 12\n", "L1 t 0 2\nR1 t m 6\nR2 m 0 4\nI1 n 0 2\nR3 n 0 12\n",
             "L1", lambda s: _F(s.corrientes["R1"]), {"y0-": "0.67", "y0+": "0.67", "yinf": "0", "k": "5"}),
    "12.3": ("R1 T 0 12k\nR2 T 0 12k\nV1 p T 12\nR3 p q 6k\nR4 q 0 6k\nC1 q 0 200u\n",
             "R1 T bl 12k\nR2 T bl 12k\nV1 p T 12\nR3 p q 6k\nR4 q 0 6k\nC1 q 0 200u\n", "C1", None,
             {"y0-": "4", "yinf": "0", "k": "0.83"}),
    "12.4": ("V1 a 0 12\nR1 a b 6k\nR2 a 0 6k\nR3 b 0 6k\nC1 a b 100u\n", "R1 a b 6k\nR2 a 0 6k\nR3 b 0 6k\nC1 a b 100u\n",
             "C1", lambda s: _vn(s, "b"), {"y0-": "6", "y0+": "-3", "yinf": "0", "k": "2.5"}),
    "12.5": ("V1 s 0 12\nR1 s a 2\nR2 a 0 6\nR3 a b 3\nL1 b 0 2\n", "R2 a 0 6\nR3 a b 3\nL1 b 0 2\n", "L1",
             lambda s: _F(s.corrientes["R2"]), {"y0-": "1"}),
    "12.6": ("R1 TL 0 2\nR2 TL a 4\nI1 0 a 4\nR3 a b 1\nR4 b 0 2\nC1 b 0 300u\n",
             "R1 TL 0 2\nR2 TL a 4\nI1 0 a 4\nR4 b 0 2\nC1 b 0 300u\n", "C1", lambda s: _vn(s, "b") / 2,
             {"y0-": "2.67", "y0+": "2.67", "yinf": "0", "k": "1666.67"}),
    "12.7": ("V1 s 0 12\nR1 0 c 5\nC1 c 0 200u\nR2 c d 2\nR3 d 0 4\n", "V1 s 0 12\nR1 s c 5\nC1 c 0 200u\nR2 c d 2\nR3 d 0 4\n",
             "C1", lambda s: _vn(s, "d"), {"y0-": "0", "yinf": "4.36", "k": "1833.33"}),
    "12.8": ("V1 s 0 12\nR1 s n 6\nL1 n 0 200u\nR2 r 0 4\nI1 r 0 2\n", "L1 n 0 200u\nR2 n 0 4\nI1 n 0 2\n", "L1", None,
             {"y0-": "2", "yinf": "-2", "k": "20000"}),
    "12.9": ("V1 s 0 12\nR1 s a 10\nR2 a 0 8\nR3 a c 6\nC1 c 0 100u\nR4 d b 6\nR5 b 0 8\nR6 b e 10\nV2 e 0 6\n",
             "V1 s 0 12\nR1 s a 10\nR2 a 0 8\nR3 a d 6\nC1 c 0 100u\nR4 c b 6\nR5 b 0 8\nR6 b e 10\nV2 e 0 6\n",
             "C1", None, {"y0-": "5.33", "yinf": "2.67", "k": "957.45"}),
    "12.10": ("I1 0 T 10m\nR1 T 0 5k\nR2 T a 2k\nC1 a b 100u\nR3 b 0 4k\nR4 b c 2k\nV1 0 c 6\n",
              "I1 0 T 10m\nR1 T 0 5k\nR2 T a 2k\nC1 a b 100u\nR3 b 0 4k\nR4 b c 2k\nV1 0 c 6\nVk a 0 0\n",
              "C1", None, {"y0-": "54", "yinf": "4", "k": "7.5"}),
    "12.11": ("V1 T 0 24\nR2 T 0 2\nR1 T m 4\nL1 m 0 0.25\nR3 m 0 6\nR4 m r 4\nR5 r 0 8\n",
              "R2 T 0 2\nR1 T m 4\nL1 m 0 0.25\nR3 m 0 6\nR4 m r 4\nR5 r 0 8\n", "L1", lambda s: _vn(s, "r"),
              {"y0-": "0", "y0+": "-9.6", "yinf": "0", "k": "9.6"}),
    "12.12": ("V1 p 0 9\nR1 p o 1k\nC1 o m 50u\nR2 m 0 3k\nR3 m o 3k\nR4 o 0 3k\n",
              "C1 o m 50u\nR2 m 0 3k\nR3 m o 3k\nR4 o 0 3k\n", "C1", lambda s: _vn(s, "o"),
              {"y0-": "6", "y0+": "1.5", "yinf": "0", "k": "10"}),
    "12.13": ("V1 N 0 12\nV2 N p 24\nR1 p 0 12k\nC1 N o 100u\nR2 N o 12k\nR3 o 0 12k\n",
              "V2 N p 24\nR1 p 0 12k\nC1 N o 100u\nR2 N o 12k\nR3 o 0 12k\n", "C1", lambda s: _vn(s, "o"),
              {"y0-": "6", "y0+": "9", "yinf": "8", "k": "1.25"}),
    "12.14": ("V1 TL 0 18\nR1 TL TR 9\nR2 TL m 9\nR3 m TR 9\nI1 m n 8\nR4 n 0 3\nL1 TR 0 5\n",
              "V1 TL 0 18\nR1 TL TR 9\nR2 TL m 9\nR3 m TR 9\nVk m n 0\nR4 n 0 3\nL1 TR 0 5\n", "L1", None,
              {"y0-": "-1", "yinf": "2.4", "k": "1"}),
    "12.15": ("I1 0 a 6m\nR1 a 0 2k\nC1 a 0 100u\nR2 a 0 6k\n", "I1 0 x 6m\nR1 x 0 2k\nC1 a 0 100u\nR2 a 0 6k\n", "C1",
              None, {"y0-": "9", "yinf": "0", "k": "1.67"}),
    "12.16": ("L1 TL 0 2\nR1 TL m 2\nV1 m 0 6\nR2 m r 4\nR3 r 0 2\n", "L1 TL 0 2\nR1 TL m 2\nR2 m r 4\nR3 r 0 2\n", "L1",
              lambda s: _vn(s, "r"), {"y0-": "2"}),
    "12.17": ("C1 TL a 50u\nR1 a 0 4k\nR2 TL M 2k\nV1 M p 24\nR3 p 0 4k\nR4 R q 2k\nV2 q 0 12\n",
              "C1 TL a 50u\nR1 a 0 4k\nR2 TL M 2k\nV1 M p 24\nR3 p 0 4k\nR4 M q 2k\nV2 q 0 12\n", "C1",
              lambda s: _vn(s, "a"), {"y0-": "0", "y0+": "-4.36", "yinf": "0", "k": "2.73"}),
    "12.18": ("R1 TL a 4k\nR2 a 0 8k\nR3 TL 0 4k\nV1 0 a 12\nC1 TL 0 50u\n", "R1 TL a 4k\nR2 a 0 8k\nR3 TL 0 4k\nC1 TL 0 50u\n",
              "C1", None, {"y0-": "-6", "yinf": "0", "k": "6.67"}),
    "12.20": ("V1 s 0 12\nR1 s M 6k\nR2 M R 2k\nR3 R 0 4k\nC1 M 0 4u\n", "R2 M R 2k\nR3 R 0 4k\nC1 M 0 4u\n", "C1",
              lambda s: _vn(s, "R"), {"y0-": "4", "y0+": "4", "yinf": "0", "k": "41.67"}),
    "12.21": ("V1 c 0 12\nR1 0 a 6k\nR2 a 0 6k\nL1 c a 4.5m\nR3 c 0 6k\n",
              "V1 c t 12\nR1 t a 6k\nR2 a 0 6k\nL1 c a 4.5m\nR3 c 0 6k\n", "L1", lambda s: _vn(s, "c"),
              {"y0-": "12", "y0+": "-4", "yinf": "0", "k": "888888.89"}),
    "12.22": ("V1 s 0 12\nR1 s a 4\nI1 0 a 3\nR2 a m 4\nL1 m 0 1.2\nR3 b m 6\nR4 b 0 12\n",
              "V1 s 0 12\nR1 s a 4\nI1 0 a 3\nR2 a m 4\nL1 m 0 1.2\nR3 b m 6\nR4 b 0 12\nVk a b 0\n", "L1",
              lambda s: _F(s.corrientes["R3"]), {"y0-": "0", "y0+": "1.2", "yinf": "1.33", "k": "4.5"}),
    "12.26": ("H1 T1 0 Vs 2\nR1 T1 a 5\nVs a a1 0\nR2 a1 0 10\nL1 a 0 50m\nI1 0 a 10\n",
              "H1 T1 0 Vs 2\nR1 T1 a 5\nVs a a1 0\nR2 a1 0 10\nL1 a 0 50m\n", "L1", None,
              {"y0-": "10", "yinf": "0", "k": "76.9"}),
    "12.30": ("V1 M 0 40\nR1 TL M 3\nL1 TL x 20m\nVs x M 0\nR2 M 0 15\nR3 TL BL 7\nH1 BL 0 Vs 6\n",
              "R1 TL M 3\nL1 TL x 20m\nVs x M 0\nR2 M 0 15\nR3 TL BL 7\nH1 BL 0 Vs 6\n", "L1",
              lambda s: _vn(s, "M"), {"y0-": "40", "y0+": "-216", "yinf": "0", "k": "96"}),
    "12.31": ("I1 0 N 2.6\nR1 N 0 2\nR2 N 0 11\nR3 N R 4\nG1 N R N 0 3\nC1 R 0 {1/13}\n",
              "I1 0 N 2.6\nR1 N 0 2\nR2 N 0 11\nR3 N R 4\nG1 N R N 0 3\nC1 R 0 {1/13}\nVk N 0 0\n", "C1",
              lambda s: -_vn(s, "R") / 4, {"y0+": "-14.3", "yinf": "0", "k": "3.25"}),
    "12.32": ("V1 s 0 10\nR1 s1 a 10\nR2 a a0 5\nVs a0 0 0\nH1 a b Vs 2\nR3 b c 3\nL1 c 0 4\n",
              "V1 s 0 10\nR1 s a 10\nR2 a a0 5\nVs a0 0 0\nH1 a b Vs 2\nR3 b c 3\nL1 c 0 4\n", "L1", None,
              {"y0-": "0", "yinf": "0.4", "k": "1.25"}),
    "12.46": ("V1 s 0 30\nR1 0 n 10\nR2 n 0 20\nC1 n 0 0.25\nV2 n 0 10\n".replace("V2 n 0 10\n", "R9 n m 1e-30\nV2 m 0 10\n"),
              "V1 s 0 30\nR1 s n 10\nR2 n 0 20\nC1 n 0 0.25\n", "C1", None,
              {"y0-": "10", "yinf": "20", "k": "0.6"}),
    "12.47": ("I1 0 a 6\nR1 a N 12k\nR2 N 0 5k\nC1 N Q 25n\nR3 Q R 3k\nR4 R 0 2k\n",
              "I1 0 a 6\nR1 a 0 12k\nR2 N 0 5k\nC1 N Q 25n\nR3 Q R 3k\nR4 R 0 2k\n", "C1",
              lambda s: _F(s.corrientes["R3"]), {"y0+": "-3", "yinf": "0", "k": "4000"}),
    "12.48": ("C1 T X {1/18000}\nV1 X Y 1.5\nR1 Y Z 16\nR2 Z T 24\nR3 T W 8\nRg W 0 1e12\nRx X 0 1e12\n",
              "C1 T X {1/18000}\nV1 X Y 1.5\nR1 Y Z 16\nR2 Z T 24\nR3 T X 8\nRx X 0 1e12\n", "C1",
              lambda s: None, {"k": "2700"}),
    "12.49": ("I1 0 T 10\nR1 T 0 4\nVk K T 0\nC1 K 0 {1/45000}\nR2 K 0 36\nV1 P 0 24\nR3 P Q 20\nR4 Q 0 18\n",
              "I1 0 T 10\nR1 T 0 4\nVk K Q 0\nC1 K 0 {1/45000}\nR2 K 0 36\nV1 P 0 24\nR3 P Q 20\nR4 Q 0 18\n", "C1",
              lambda s: _F(s.corrientes["R4"]), {"y0+": "2", "yinf": "0.5", "k": "6000"}),
    "12.50": ("I1 0 N 2\nR1 N 0 12\nR2 N 0 20\nR3 N M 6\nL1 M 0 0.5\nR4 N R 5\nV1 R 0 20\n",
              "I1 0 T 2\nR1 T 0 12\nR2 N 0 20\nR3 N M 6\nL1 M 0 0.5\nR4 N R 5\nV1 R 0 20\n", "L1",
              lambda s: _vn(s, "M"), {"y0+": "-4", "yinf": "0", "k": "20"}),
}
DISC_TR = {
    "12.10": ("yinf", "-4", "v_C(∞) = −4 V: con la fuente de 6 V dibujada (− arriba) es +4 V; −4 + 58·e⁻⁷·⁵ᵗ solo "
                            "cuadra en t = 0"),
    "12.12": ("y0+", "-1.5", "v₀(0⁺) = −1,5 V: con la figura es +1,5 V (V_o = −V_m al abrir)"),
    "12.48": ("k", "3000", "1/τ = 3000 s⁻¹: con C_eq = 1/18 mF y R = 8 ∥ 40 Ω es 2700 s⁻¹"),
}


@pytest.mark.parametrize("pid", list(CASOS_TR))
def test_12_transitorios_de_primer_orden(pid):
    antes, despues, ref, f, of = CASOS_TR[pid]
    x0, xinf, tau = _tr(antes, despues, ref)
    got = {"k": 1 / tau}
    if f is None:
        got.update({"y0-": x0, "y0+": x0, "yinf": xinf})
    else:
        try:
            got.update({"y0+": _y(despues, ref, x0, f), "yinf": _y(despues, ref, xinf, f), "y0-": _y(antes, ref, x0, f)})
        except TypeError:
            pass
    disc = DISC_TR.get(pid)
    for k, v in of.items():
        if disc and disc[0] == k and disc[1] == v:
            _no(_r, float(got[k]), v)
        else:
            _r(float(got[k]), v)
    if disc:
        DISCREPANCIAS[pid] = disc[2]


def test_12_19_el_interruptor_no_cambia_nada():
    antes = "V1 s 0 24\nR1 s b 2\nR2 b 0 6\nV2 b 0 12\nR3 b c 3\nR4 c d 1\nL1 d 0 5\nR5 c 0 3\n"
    despues = "V1 s 0 24\nR1 s a 2\nR2 a 0 6\nV2 b 0 12\nR3 b c 3\nR4 c d 1\nL1 d 0 5\nR5 c 0 3\n"
    x0, xinf, tau = _tr(antes, despues, "L1")
    assert x0 == xinf                                         # no hay transitorio
    _r(float(_y(despues, "L1", x0, lambda s: _vn(s, "b", "c"))), "9.6")
    DISCREPANCIAS["12.19"] = ("v₀ = 9,6·e^(−0,5t): la fuente de 12 V fija V_b, así que abrir k no cambia nada; "
                              "la expresión del libro supone esa fuente anulada")


def test_12_24_dos_conmutaciones():
    from academic_core.domain.circuits.circuits.transitorio import EstadoInicial, Tramo, solve_transitorio
    from tests.test_circuits_examenes_tc_resueltos import red
    s = solve_transitorio([Tramo(red("V1 s 0 40\nR1 s N 4\nR2 N y 6\nL1 y 0 5\n"), _F(0), _F(4)),
                           Tramo(red("V1 s 0 40\nR1 s N 4\nR2 N y 6\nL1 y 0 5\nR3 N z 2\nV2 z 0 10\n"), _F(4), None)],
                          "L1", EstadoInicial("valor", _F(0)))
    a, b = s.tramos
    _r(float(a.xinf), "4")
    _r(float(1 / a.tau), "2")
    _r(float(b.xinf), "2.73")
    _r(float(1 / b.tau), "1.47")
    _r(float(_F(b.x0) - b.xinf), "1.27")
    _r(float(s.evalua(_F(2))), "3.93")
    _r(float(s.evalua(_F(5))), "3.02")
    _no(_r, float(s.evalua(_F(5))), "2.73")
    DISCREPANCIAS["12.24"] = "i_L(5 s) = 2,73 A: evalúa e^(−1,47·5) sin desplazar a t − 4; es 3,02 A"


def test_12_25_l_y_c_desacoplados_tras_conmutar():
    from academic_core.domain.circuits.circuits.transitorio import EstadoInicial, Tramo, solve_transitorio
    from tests.test_circuits_examenes_tc_resueltos import red
    # antes: i_L = 20 A y v_C = 20 V (con la polaridad de la fuente dependiente que da los 20 A del libro)
    from academic_core.domain.circuits.circuits import solver as S
    s0 = S.resolver_dc(red("V1 b 0 20\nR1 b a 0.5\nR2 a TL 1\nVs TL BL 0\nH1 BL 0 Vs -0.5\n")).solucion
    _r(float(s0.corrientes["R2"]), "20")
    sc = solve_transitorio([Tramo(red("R1 0 b 0.5\nC1 b 0 10m\n"), _F(0), None)], "C1", EstadoInicial("valor", _F(20)))
    _r(float(1 / sc.tramos[0].tau), "200")
    sl = solve_transitorio([Tramo(red("R1 0 TL 1\nL1 TL y 5m\nVs y BL 0\nH1 BL 0 Vs -0.5\n"), _F(0), None)],
                           "L1", EstadoInicial("valor", _F(20)))
    _r(float(1 / sl.tramos[0].tau), "100")
    DISCREPANCIAS["12.25"] = "i_L = 20·e^(−200t): con la dependiente que da i_L(0⁻) = 20 A, la bobina decae con e^(−100t)"


def test_12_27_a_12_29_con_valor_inicial():
    x0, xinf, tau = _tr(None, "H1 T 0 Vs 3\nR1 T x 2\nL1 x y1 10m\nVs y1 y 0\nR2 y 0 4\n", "L1", x0=2)
    _r(float(1 / tau), "300")
    x0, xinf, tau = _tr(None, "G1 T 0 T 0 4\nR1 T 0 1\nC1 T 0 1m\n", "C1", x0=10)
    _r(float(1 / tau), "5000")
    net = "G1 Q 0 Q 0 5\nR1 P Q 3\nR2 P 0 4\nR3 Q R 5\nR4 0 R 2\nC1 Q 0 4m\n"
    x0, xinf, tau = _tr(None, net, "C1", x0=3)
    _r(float(1 / tau), "1321.4")
    _r(float(_y(net, "C1", x0, lambda s: _F(s.corrientes["R3"]))), "0.4285")


def test_12_34_tres_tramos():
    from academic_core.domain.circuits.circuits.transitorio import EstadoInicial, Tramo, solve_transitorio
    from tests.test_circuits_examenes_tc_resueltos import red
    base = "R1 S T 8\nR2 T 0 8\nC1 T U 1\nR3 T U 2\nR4 U 0 2\n"
    s = solve_transitorio([Tramo(red("V2 S 0 10\n" + base), _F(0), _F(3, 2)),
                           Tramo(red(base + "Vk T 0 0\n"), _F(3, 2), None)],
                          "C1", EstadoInicial("permanente", circuito_previo=red("V1 S 0 20\n" + base)))
    a, b = s.tramos
    _r(float(a.x0), "2.5")
    _r(float(a.xinf), "1.25")
    _r(float(1 / a.tau), "0.667")
    _r(float(b.x0), "1.71")
    _r(float(1 / b.tau), "1")
    _r(float(s.evalua(_F(5, 2))), "0.629")
    DISCREPANCIAS["12.34"] = "v_C es V_izq − V_der: la polaridad dibujada (− a la izquierda) daría los signos al revés"


# --- 12.33, 12.35–12.39, 12.41, 12.43, 12.44: transitorio con fuente senoidal ------------------
# Oráculo: los resultados impresos del libro (Mujal y Marín, 2016; se leyeron de las figuras de la
# edición PDF, SHA-256 3bf82bb9…). Motor: `solve_transitorio_senoidal` (un almacenador, una frecuencia)
# y `solve_transitorio` (tramos de continua). El estado previo en RPS sale de `solve_fasorial` (flotantes
# de 53 bits: basta para las 3–4 cifras impresas). Las figuras con dos almacenadores desacoplados tras
# conmutar se reducen al lazo de cada uno (se dice en cada caso).
# Límite de la evidencia: la lectura de cada figura es mía; que se reproduzcan los valores impresos de
# cada apartado es lo que la respalda, pero la orientación de una fuente de corriente (12.36, 12.38) se
# fijó comparando con el libro: no es independiente de él.

def _hz(w) -> "D":
    from decimal import Decimal as D
    from academic_core.domain.circuits.circuits.contrato import con_precision
    from academic_core.domain.circuits.math.trig import decimal_pi, make_context
    with con_precision():
        return D(repr(float(w))) / (2 * decimal_pi(make_context()))


def _con_seno(net: str, ref: str, amp: float, w: float, fase_deg: float):
    """La fuente `ref` pasa a `amp·cos(ωt + φ)` (φ en grados) como `sin(ω(t − td))`: ω·td ≡ −(φ + 90°)."""
    from decimal import Decimal as D
    from academic_core.domain.circuits.circuit import Circuit, Component
    from academic_core.domain.circuits.circuits.contrato import con_precision
    from academic_core.domain.circuits.math.trig import decimal_pi, make_context
    from tests.test_circuits_examenes_tc_resueltos import red
    c = red(net)
    out = Circuit(c.name)
    for k in c.components:
        if k.ref.upper() == ref:
            u = "V" if k.type.upper() == "V" else "A"
            with con_precision():
                ang = (-(D(repr(float(fase_deg))) + 90)) % 360
                ang = ang + 360 if ang < 0 else ang                      # Decimal % conserva el signo
                td = (ang * decimal_pi(make_context()) / 180) / D(repr(float(w)))
            out.add(Component(k.ref, k.type, parse_quantity(f"0 {u}"), dict(k.pins),
                              {"wave": {"type": "sine", "vo": parse_quantity(f"0 {u}"),
                                        "va": parse_quantity(f"{amp!r} {u}"), "freq": _hz(w), "td": td}}))
        else:
            out.add(k)
    return out


def _sen(net, ref, amp, w, fase_deg, x0, elem):
    from academic_core.domain.circuits.circuits.transitorio import EstadoInicial
    from academic_core.domain.circuits.circuits.transitorio_senoidal import solve_transitorio_senoidal
    return solve_transitorio_senoidal(_con_seno(net, ref, amp, w, fase_deg), elem,
                                      EstadoInicial("valor", _F(x0)))


def _modulo_fase_libre(s):
    """(|P|, fase°, x(0+) − x_ss(0), x_ss(0)) de una `SolucionSenoidal`."""
    z = complex(float(s.fasor_re), float(s.fasor_im))
    return abs(z), math.degrees(cmath.phase(z)), float(s.x0) - float(s.x_ss0), float(s.x_ss0)


def _ev(s, t: float) -> float:
    from decimal import Decimal as D
    return float(s.evalua(D(repr(float(t)))))


def _tramo_dc(net: str, ref: str, x0: float):
    from academic_core.domain.circuits.circuits.transitorio import EstadoInicial, Tramo, solve_transitorio
    from tests.test_circuits_examenes_tc_resueltos import red
    return solve_transitorio([Tramo(red(net), _F(0), None)], ref, EstadoInicial("valor", _F(x0)))


def test_12_33_bobina_en_lazo_con_r2_desde_el_maximo_de_corriente():
    w = 100 * math.pi
    ell = 1 / (10 * math.pi)
    V, I = _sol(f"I1 0 a AC {1.5 * math.sqrt(2)!r} 45\nR1 a 0 4\nC1 a b {5e-3 / (3 * math.pi)!r}\n"
                f"L1 b 0 {ell!r}\n", w)
    x0 = abs(I["L1"])
    _r(x0, "1.5")                                                       # c)
    r2 = ell * math.log(x0) / 0.004                                     # a) a mano: iL(4 ms) = 1 A
    _r(r2, "3.23")
    # tras k2 la bobina solo ve R2 (el condensador y la fuente quedan en otro lazo): tramo de continua
    s = _tramo_dc(f"R2 t 0 {r2!r}\nL1 t 0 {ell!r}\n", "L1", x0)
    _r(float(s.evalua(_F(4, 1000))), "1.0")                             # a), por el motor
    _r(x0 * r2, "4.84")                                                 # d), e): vL = −R2·iL
    _no(_r, float(1 / s.tramos[0].tau), "101.35")                       # b) el motor da 101,37
    assert abs(float(1 / s.tramos[0].tau) - 101.35) < 0.03
    DISCREPANCIAS["12.33"] = (f"b) e^(−101,35 t'): con R2 = {r2:.4f} Ω sale 1/τ = {r2 / ell:.2f} s⁻¹ "
                              f"(0,02 % de diferencia: redondeo del libro)")


def test_12_35_dos_lazos_independientes_tras_k2():
    w = 100 * math.pi
    V, I = _sol(f"V1 e 0 AC {30 * math.sqrt(2)!r} 0\nR1 e n 7.5\nL1 n 0 {50e-3 / math.pi!r}\n"
                f"C1 n 0 {10e-3 / (3 * math.pi)!r}\n", w)
    _r(abs(V["n"]), "30.0")                                             # a), b): vC(0+) = vL(0+) = 30 V
    wt0 = -cmath.phase(V["n"])                                          # vL máxima
    il0 = abs(I["L1"]) * math.cos(cmath.phase(I["L1"]) + wt0)
    assert abs(il0) < 1e-12                                             # iL = 0 en ese instante
    s = _sen(f"V1 e 0 0\nR1 e n 7.5\nL1 n 0 {50e-3 / math.pi!r}\n", "V1", 30 * math.sqrt(2), w,
             math.degrees(wt0), il0, "L1")                              # c): iR1 = iL
    m, f, libre, _ = _modulo_fase_libre(s)
    _r(m / math.sqrt(2), "3.33")
    _ang(f, "11.3")
    _r(libre, "-4.62")
    _r(float(1 / s.tau), str(150 * math.pi))                            # e^(−150π t)
    # d): C ∥ R2 sin fuente, desde 30 V: iR2 = vC/R2 = e^(−10π t)
    d = _tramo_dc("R2 t 0 30\nC1 t 0 " + repr(10e-3 / (3 * math.pi)) + "\n", "C1", 30.0)
    for t in (0.0, 0.01, 0.05):
        assert abs(float(d.evalua(_F(repr(t)))) / 30 - math.exp(-10 * math.pi * t)) < 1e-12


def test_12_36_dos_conmutaciones_con_corriente_senoidal():
    a = _tramo_dc("V1 s 0 1\nR3 s 0 2\nR2 s b 10\nL1 b 0 2\n", "L1", 0.0)       # a) 0,1·(1 − e^(−5t))
    _r(float(a.tramos[0].xinf), "0.1")
    _r(float(1 / a.tramos[0].tau), "5")
    t0 = 0.6                                                             # iL1(t0) = 0,095 A ⇒ t0 = 0,599 s: el libro usa 0,6
    x0 = 0.1 * (1 - math.exp(-5 * t0))
    _r(x0, "0.095")
    # tras k2: L1 con 10 + 2 = 12 Ω, y la fuente de corriente (con L2 y 2 Ω en serie: no cambian a L1) saca corriente del nudo
    s = _sen("I1 b 0 0\nR2 b a 10\nR3 a 0 2\nL1 b 0 2\n", "I1", 2.0, 10.0, math.degrees(10 * t0), x0, "L1")
    m, f, libre, _ = _modulo_fase_libre(s)
    _r(m / math.sqrt(2), "0.7276")
    _r(float(1 / s.tau), "6")
    _no(_ang, f, "-75.24")                                               # sale −75,26° con t0 = 0,6 s
    assert abs(f - -75.24) < 0.03
    _r(libre, "-0.167")
    # con t0 exacto (0,5991 s) la fase es −75,75°: el libro redondeó t0 a 0,6 s
    s2 = _sen("I1 b 0 0\nR2 b a 10\nR3 a 0 2\nL1 b 0 2\n", "I1", 2.0, 10.0,
              math.degrees(10 * math.log(20) / 5), 0.095, "L1")
    assert abs(_modulo_fase_libre(s2)[1] - -75.75) < 0.01
    DISCREPANCIAS["12.36"] = (f"b) fase −75,24°: con t0 = 0,6 s sale {f:.2f}° y con t0 = ln 20/5 = 0,599 s sale −75,75°; "
                              "el libro redondea el instante")


def test_12_37_condensador_con_fuente_senoidal_tras_cargarse_con_corriente():
    # a) la fuente de 0,1 A (con 1 H en serie: no cambia nada) carga C por 1 Ω + 1 Ω; τ = 2 ms
    a = _tramo_dc("I1 0 A 0.1\nR1 A 0 1\nC1 A c 1m\nR2 c 0 1\n", "C1", 0.0)
    _r(float(a.tramos[0].xinf), "0.1")
    _r(float(1 / a.tramos[0].tau), "500")
    x0 = 0.1 * (1 - math.exp(-1))                                       # t = τ = 2 ms
    _r(x0 * 1000, "63.212")                                             # mV
    # b) k1 se abre, k2 conecta eg = cos(1000 t) (t = 0,002 s desde que se cerró k1) a C con 1 Ω
    s = _sen("V1 t 0 0\nC1 t c 1m\nR2 c 0 1\n", "V1", 1.0, 1000.0, math.degrees(1000 * 0.002), x0, "C1")
    m, f, libre, _ = _modulo_fase_libre(s)
    _r(m, "0.7071")                                                     # 0,5·√2
    _ang(f, "69.6")
    _r(float(1 / s.tau), "1000")
    _no(_r, libre, "-0.1832")                                           # sale −0,18336
    assert abs(libre - -0.1832) < 3e-4
    DISCREPANCIAS["12.37"] = (f"b) término libre −0,1832: con vC(0+) = 63,212 mV y fase 69,59° sale {libre:.5f} "
                              "(el libro redondea la fase a 69,6°)")


def test_12_38_bobina_con_fuente_de_corriente_tras_el_cambio():
    w = 100 * math.pi
    l1 = 0.1732 / math.pi
    V, I = _sol(f"V1 e 0 AC {220 * math.sqrt(2)!r} 0\nR1 e p 8.446\nR2 p 0 54.64\nL1 p q {l1!r}\nR3 q 0 10\n"
                f"R4 p 0 54.64\n", w)
    x0 = abs(I["L1"])
    _r(x0 / math.sqrt(2), "7.035")                                      # a)
    wt0 = -cmath.phase(I["L1"])
    assert math.isclose(math.degrees(wt0) % 360, 46.47, abs_tol=0.01)    # fase de ig en t' = 0
    # b) k1 abierto y ig inyectada en el nudo de L1; la figura no fija el sentido de ig: se toma el que da el libro.
    #    El enunciado dice ig = 20√2·cos(100πt): con esa amplitud salen 16,33√2 y −9,75; la solución impresa
    #    (1,6329√2; 7,98) corresponde a 2√2.
    s20 = _sen(f"I1 p 0 0\nL1 p q {l1!r}\nR3 q 0 10\nR4 p 0 54.64\n", "I1", 20 * math.sqrt(2), w,
               math.degrees(wt0), x0, "L1")
    s2 = _sen(f"I1 p 0 0\nL1 p q {l1!r}\nR3 q 0 10\nR4 p 0 54.64\n", "I1", 2 * math.sqrt(2), w,
              math.degrees(wt0), x0, "L1")
    m, f, libre, _ = _modulo_fase_libre(s2)
    _r(m / math.sqrt(2), "1.6329")
    _ang(f, "31.47")
    _r(libre, "7.98")
    _r(float(1 / s2.tau), "1172.5")
    m20, _, libre20, _ = _modulo_fase_libre(s20)
    assert abs(m20 / math.sqrt(2) - 16.33) < 0.01 and abs(libre20 - -9.75) < 0.01
    DISCREPANCIAS["12.38"] = ("b) con ig = 20√2 (enunciado) salen 16,33√2·cos(…) y −9,75·e^(−1172,5 t'); lo impreso "
                              "(1,6329√2 y 7,98) corresponde a ig = 2√2. Además, «la fuente entrega energía positiva» "
                              "no distingue iL = +Imáx de −Imáx: e·i vale lo mismo en los dos instantes")


def test_12_39_dos_conmutaciones_con_bobina():
    w = 100 * math.pi
    ell = 604.45 / w
    # el libro escribe «25,905 Ω» con coma decimal: 25,905 Ω (con 25 905 Ω no sale e^(−13,435 t))
    net = f"L1 e n {ell!r}\nR1 n 0 12182.5\nR2 n 0 25.905\n"
    V, I = _sol(f"V1 e 0 AC {220 * math.sqrt(2)!r} -45\n" + net, w)
    x0 = abs(I["L1"])
    _r(x0 / math.sqrt(2), "0.3636")                                     # a)
    wt0 = -cmath.phase(I["L1"])
    tr = _tramo_dc(net.replace("L1 e n", "L1 0 n"), "L1", x0)           # k2: el extremo izquierdo de L va a tierra
    _r(x0, "0.5142")
    _r(float(1 / tr.tramos[0].tau), "13.435")                           # b)
    tt = 0.06759
    x1 = float(tr.evalua(_F(repr(tt))))
    fase = math.degrees(-math.radians(45) + wt0 + w * tt)               # fase de eg en t'' = 0
    s = _sen("V1 e 0 0\n" + net, "V1", 220 * math.sqrt(2), w, fase, x1, "L1")      # c)
    m, f, libre, _ = _modulo_fase_libre(s)
    _r(m / math.sqrt(2), "0.3636")
    _r(float(1 / s.tau), "13.435")
    _no(_ang, f, "136.56")                                              # sale 136,62°
    assert abs(f - 136.56) < 0.1
    _no(_r, libre, "0.5803")                                            # sale 0,5812
    assert abs(libre - 0.5803) < 0.002
    DISCREPANCIAS["12.39"] = (f"c) fase 136,56° y 0,5803: salen {f:.2f}° y {libre:.4f} (el libro redondea "
                              "t' = 67,59 ms y los ángulos intermedios; diferencia relativa < 0,2 %)")


def test_12_41_condensador_y_fuente_dependiente():
    net = "V1 in 0 0\nC1 in x 0.1\nR1 x 0 1\nE1 y x x 0 2\nR2 y 0 3\n"      # vC(0) = 0: k abierto, C sin carga
    s = _sen(net, "V1", 1.0, 10.0, 0.0, 0.0, "C1")
    _r(float(1 / s.tau), "20")                                          # Rth = 1/2 Ω
    for t, tol in ((0.0, 3e-4), (0.05, 3e-4), (0.2, 3e-4), (0.5, 3e-4)):
        v0 = 3 * (math.cos(10 * t) - _ev(s, t))                          # v0 = 3·V_X = 3·(eg − vC)
        libro = 0.9486 * math.sqrt(2) * math.cos(10 * t + math.radians(63.43)) + 2.4 * math.exp(-20 * t)
        assert abs(v0 - libro) < tol, (t, v0, libro)


def test_12_43_cuatro_apartados_con_condensador():
    a = _tramo_dc("I1 0 A 0.1\nR1 A 0 2\nC1 A c 500u\nR2 c 0 2\n", "C1", 0.0)
    _r(float(a.tramos[0].xinf), "0.2")
    _r(float(1 / a.tramos[0].tau), "500")
    x0 = 0.063212
    t0 = -0.002 * math.log(1 - x0 / 0.2)
    _ang(math.degrees(1000 * t0), "43.53")                              # b) fase de eg en t' = 0
    s = _sen("V1 t 0 0\nC1 t c 500u\nR3 c 0 2\n", "V1", 1.0, 1000.0, math.degrees(1000 * t0), x0, "C1")
    m, f, libre, _ = _modulo_fase_libre(s)
    _r(m, "0.707")                                                      # c)
    _ang(f, "-1.47")
    _r(libre, "-0.64")
    _r(float(1 / s.tau), "1000")
    _r(_ev(s, 0.02), "0.305")                                           # d)
    # e) iR3 = C·dvC/dt = (eg − vC)/R3: el libro imprime iR3(0+) ≈ 0, pero KVL en t' = 0+ da (eg(0) − vC(0))/R3
    i0 = (math.cos(1000 * t0) - x0) / 2
    _r(i0, "0.3309")
    libro_0 = 0.35 * math.cos(math.radians(88.53)) - 9.07e-3
    assert abs(libro_0) < 1e-3 and abs(i0) > 0.3
    DISCREPANCIAS["12.43"] = (f"e) iR3(0+) = {i0:.4f} A por KVL (eg(0) − vC(0))/R3; lo impreso vale ≈ 0: el libro trata "
                              "iR3 como continua en t' = 0, pero solo lo son vC e iL; la parte permanente (0,35 A, 88,53°) sí coincide")


def test_12_44_lazos_separados_tras_k2():
    w = 100.0
    V, I = _sol("V1 e 0 AC 24 0\nR1 e a 2\nL1 a 0 5m\nR2 a b 5\nC1 b 0 5m\n", w)
    wt0 = -cmath.phase(V["a"]) + math.pi / 2                            # vL = 0 con vC > 0
    vc0 = abs(V["b"]) * math.cos(wt0 + cmath.phase(V["b"]))
    assert vc0 > 0
    _r(vc0, "2.023")                                                    # a)
    il0 = abs(I["L1"]) * math.cos(wt0 + cmath.phase(I["L1"]))
    assert il0 > 0
    _r(5 * il0, "58.7")                                                 # d): vL(0+) = −R·iL = −58,7 V (R = 5 Ω)
    # tras k2: C con 2 + 5 Ω y la fuente; L con la 5 Ω de la derecha (sin fuente)
    s = _sen("V1 e 0 0\nR1 e a 2\nR2 a b 5\nC1 b 0 5m\n", "V1", 24.0, w, math.degrees(wt0), vc0, "C1")
    _r(float(s.tau), "0.035")                                           # b)
    m, f, libre, _ = _modulo_fase_libre(s)
    _r(m / math.sqrt(2), "4.66")                                        # c)
    _ang(f, "-54.85")
    _r(libre, "-1.77")
    l = _tramo_dc("R3 t 0 5\nL1 t 0 5m\n", "L1", il0)
    _r(5 * float(l.evalua(_F(0))), "58.7")
    _r(float(1 / l.tramos[0].tau), "1000")


def _dc(net: str):
    from academic_core.domain.circuits.circuits import solver as S
    from tests.test_circuits_examenes_tc_resueltos import red
    return S.resolver_dc(red(net)).solucion


def _vn2(s, a: str, b: str):
    return (_F(0) if a == "0" else _F(s.tensiones[a])) - (_F(0) if b == "0" else _F(s.tensiones[b]))


def test_12_40_estados_de_continua_antes_y_despues():
    # Las fuentes de 0 V miden las corrientes de las bobinas; el parser las renombra V9200, V9201… por orden.
    # Fuente de 60 V con el «+» a la izquierda (lado de L2), como se lee en la figura.
    pre = _dc("V1 0 g 32\nR1 0 a 4\nVs g h 0\nR2 a h 12\nVu a h 0\nV2 a rt 60\nR3 rt rb 20\nR4 rb h 40\n")
    _r(float(pre.corrientes["V9201"]), "9")                              # iL2(0+) = 9 A (hacia abajo)
    _r(abs(float(_vn2(pre, "rt", "rb"))), "20")                          # |vC(0+)| = 20 V
    post = _dc("V1 0 g 32\nR1 0 a 4\nVs g h 0\nR2 a h 12\nVu q h 0\nV2 q rt 60\nR3 rt rb 20\nR4 rb h 40\n")
    _r(abs(float(post.corrientes["V9200"])), "2")                        # |iL1(∞)| = 2 A (lazo 32 V, 4 Ω, 12 Ω)
    # Signos: con la polaridad dibujada, vC(0+) = V(arriba) − V(abajo) = −20 V y iL1 (flecha →) = −2 A
    assert _vn2(pre, "rt", "rb") == -20 and post.corrientes["V9200"] == -2
    DISCREPANCIAS["12.40"] = ("a) vC(0⁺) = +20 V y b) iL1(∞) = +2 A: con las polaridades y flechas dibujadas salen −20 V y "
                              "−2 A (coinciden en módulo); iL2(0⁺) = 9 A sí coincide en signo. Solo se pide el valor "
                              "en 0⁺ y en ∞: el transitorio de orden 3 no se ejerce")


def test_12_42_orden_2_por_laplace_exacto():
    from academic_core.domain.circuits.circuits import laplace_circuito as LC
    from tests.test_circuits_examenes_tc_resueltos import red
    # antes (k abierto): lazo único 40 V, 10 Ω, 20 Ω, L (corto), 10 Ω; C abierto
    pre = _dc("V1 s 0 40\nR1 s x 10\nR3 x w 20\nVs w y 0\nR2 y 0 10\n")
    il0 = abs(pre.corrientes["V9200"])
    vc0 = _F(pre.tensiones["x"])
    assert (il0, vc0) == (1, 30)
    # tras cerrar k: x = Z = K_b; C ve 10 Ω ∥ 10 Ω y el lazo L–20 Ω queda con el interruptor en paralelo
    c = red("V1 s 0 40\nR1 s x 10\nC1 x 0 2u\nR2 x 0 10\nR3 x w 20\nL1 w x 2m\n")
    rx = LC.resolver_laplace(c, "x", condiciones={"C1": vc0, "L1": il0})
    rw = LC.resolver_laplace(c, "w", condiciones={"C1": vc0, "L1": il0})
    assert rx.estado == rw.estado == "SOLVED"
    for t in (0.0, 1e-6, 1e-5, 5e-5, 2e-4):
        vx = _eval_xt(rx.xt_texto, t)
        vw = _eval_xt(rw.xt_texto, t)
        i0 = vx / 10 - (vx - vw) / 20                                    # corriente por el interruptor
        _r(i0, "2") if t == 0.0 else None
        libro = 2 + math.exp(-1e5 * t) - math.exp(-1e4 * t)
        assert abs(i0 - libro) < 1e-9, (t, i0, libro)


def _eval_xt(texto: str, t: float) -> float:
    """Evalúa «20+10·e^(-100000·t)−20·e^(-10000·t)» (solo sumas de constantes y exponenciales)."""
    import re
    expr = texto.replace("·", "*").replace("−", "-").replace("^", "**")
    expr = re.sub(r"e\*\*\(([^)]*)\)", r"math.exp(\1)", expr)
    return float(eval(expr, {"math": math, "t": t}))                      # noqa: S307 (texto del propio motor)


def test_12_45_dos_bobinas_en_serie_y_cierre_de_k():
    pre = _dc("V1 0 B 170\nR1 0 m 3\nVs m A 0\nR2 A t 2\nVu t B 0\n")
    il = float(pre.corrientes["V9201"])
    _r(il, "34")
    _r(0.5 * 18e-3 * il ** 2, "10.4")                                    # a) energía de L2
    # 0+: las dos bobinas conservan 34 A (fuentes de corriente); k cerrado
    z = _dc("V1 0 B 170\nR1 0 m 3\nI1 m A 34\nR2 A t 2\nI2 t B 34\nR3 A r 5\nR4 r B 4\nI3 r B 17\n")
    vl2 = _vn2(z, "t", "B")
    assert vl2 == -136 and _vn2(z, "A", "B") == -68
    _no(_r, float(vl2), "-68")                                           # b) el libro imprime −68
    # ∞: bobinas en corto
    f = _dc("V1 0 B 170\nR1 0 m 3\nVs m A 0\nR2 A t 2\nVu t B 0\nR3 A r 5\nR4 r B 4\nI3 r B 17\n")
    _r(float(_vn2(f, "A", "B")), "52")                                   # c)
    DISCREPANCIAS["12.45"] = ("b) vL2(0⁺) = −68 V: es V_A (−68 V); la bobina está en serie con la 2 Ω, que cae 34·2 = 68 V, "
                              "así que vL2(0⁺) = −136 V. Con k cerrado iL1 = iL2 = 34 A ⇒ i(5 Ω) = 0 ⇒ V_A = V(4 Ω ∥ 17 A) = −68 V")


def test_defecto_permanente_previo_en_otros_nudos():
    """Defecto hallado con 12.49 (2026-11-01): si el circuito previo tenía el almacenador en
    otros nudos, el permanente previo se medía en los nudos del tramo 0 y la condición inicial
    salía falsa sin aviso (11,37 V en vez de 36 V). Ahora falla cerrado."""
    from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
    with pytest.raises(EntradaInvalida, match="mismos nudos"):
        _tr("I1 0 T 10\nR1 T 0 4\nC1 T 0 {1/45000}\nR2 T 0 36\nV1 P 0 24\nR3 P Q 20\nR4 Q 0 18\n",
            "I1 0 T 10\nR1 T 0 4\nC1 Q 0 {1/45000}\nR2 Q 0 36\nV1 P 0 24\nR3 P Q 20\nR4 Q 0 18\n", "C1")


# ===========================================================================
# Capítulo 13. Potencias en monofásica (51 problemas; 13.1–13.27 aquí)
# ===========================================================================

PENDIENTES = {f"13.{i}": "problema inverso de lecturas de aparatos (vatímetros, amperímetros, voltímetros): "
                         "no incorporado en esta pasada" for i in range(28, 52)}
SIN_MOTOR |= {"13.1", "13.2", "13.3", "13.4", "13.13", "13.14", "13.17", "13.18", "13.19", "13.20", "13.23",
              "13.24", "13.25"}


def test_13_1_a_13_4_y_13_13_a_13_25_aritmetica():
    # pico: P = ½·Re(V·I*)
    v, i = P(120, 45), P(10, -10)
    _r((v * i.conjugate()).real / 2, "344.15")
    DISCREPANCIAS["13.1"] = "P = 344,2 W: 600·cos 55° = 344,15 W"
    _r(abs(v) * abs(i) / 2, "600")
    v, i = P(80, 20), P(15, 60 - 90)
    _r((v * i.conjugate()).real / 2, "385.7")
    z = complex(30, -70)
    _r(abs(120 / z) ** 2 * z.real / 2, "37.24")
    _r(100 * 20 * math.cos(math.radians(22)) / 2, "927.2")
    POT.update({"13.1": "pico", "13.2": "pico", "13.3": "pico", "13.4": "pico", "13.13": "pico", "13.14": "pico",
                "13.17": "pico", "13.18": "pico"})
    # 13.13
    z = P(120, -20) / P(4, 10)
    _r(z.real, "25.98")
    _r(z.imag, "-15")
    _r(math.cos(math.radians(30)), "0.866")
    _r(120 * 4 / 2, "240")
    # 13.14
    zc = complex(60, 40)
    _r(math.cos(cmath.phase(zc)), "0.832")
    _r(150 ** 2 / abs(zc) / 2, "156")
    # 13.17
    s = P(60, -10) * P(1.5, 50).conjugate() / 2
    _r(s.real, "22.5")
    _r(s.imag, "-38.97")
    _r(abs(s), "45")
    _fasor(P(60, -10) / P(1.5, 50), "40", "-60")
    # 13.18: S = V·I* (el libro aquí no divide por 2)
    s = P(100, 85) * P(0.4, 15).conjugate()
    _fasor(s, "40", "70")
    _no(_r, abs(s), "44")
    _r(s.real, "13.68")
    z = P(100, 85) / P(0.4, 15)
    _r(z.real, "85.5")
    _r(math.cos(math.radians(70)), "0.342")
    DISCREPANCIAS["13.18"] = ("S = 44∠70° VA, P = 15,05 W, Q = 41,35 var, Z = 94,06 + j258,4: con 100∠85° V y "
                              "0,4∠15° A es S = 40∠70° (P = 13,68, Q = 37,59) y Z = 250∠70° = 85,5 + j234,9 Ω")
    # 13.19 (eficaz)
    s = 12000 * P(1, math.degrees(math.acos(0.856)))
    _r(s.real, "10272")
    _r(s.imag, "6204")
    _r(12000 / 120 * math.sqrt(2), "141.4")
    _fasor(120 ** 2 / s.conjugate(), "1.2", "31.13")
    # 13.20
    _r(math.cos(math.radians(75)), "0.259")
    _r(math.sqrt(10000 * 250) * math.sqrt(2) / 1000, "2.236")
    _no(_r, math.sqrt(10000 * 250) * math.sqrt(2) / 1000, "2.275")
    DISCREPANCIAS["13.20"] = "V_máx = 2,275 kV: √(S·|Z|)·√2 = 2,236 kV"
    # 13.23
    s1 = 2000 * complex(1, -math.tan(math.acos(0.75)))
    s2 = 4000 * complex(1, math.tan(math.acos(0.95)))
    st = s1 + s2
    _r(st.real / 1000, "6")
    _r(st.imag / 1000, "-0.449")
    _r(math.cos(cmath.phase(st)), "0.997")
    # 13.24: falta P en el enunciado; de Q_comp sale P = 4 kW
    w = 2 * math.pi * 50
    p = 1685.6 / (math.tan(math.acos(0.8)) - math.tan(math.acos(0.95)))
    _r(p, "4000")
    _r(1685.6 / (w * 120 ** 2) * 1e6, "373")
    DISCREPANCIAS["13.24"] = "el enunciado no da P; el Q_comp de la solución corresponde a P = 4 kW"
    # 13.25
    _r(140e3 / (2 * math.pi * 60 * 110 ** 2) * 1e3, "30.69")


def test_13_5_a_13_12_circuitos():
    V, I = _sol("V1 a 0 AC 5 30\nR1 a b 4\nC1 b 0 0.5\n")
    _r((-V["a"] * I["V1"].conjugate()).real / 2, "2.5")
    V, I = _sol("V1 a 0 AC 8 45\nR1 a b 3\nL1 b 0 1\n")
    _r((-V["a"] * I["V1"].conjugate()).real / 2, "9.6")
    V, I = _sol("I1 0 T AC 4 0\nR1 T a 20\nL1 a 0 10\nC1 a b 0.2\nV1 b 0 AC 60 30\n")
    _r((-V["b"] * I["V1"].conjugate()).real / 2, "-207.8")
    _r((V["T"] * (4 + 0j).conjugate()).real / 2, "367.8")
    _r(abs(I["R1"]) ** 2 * 20 / 2, "160")
    V, I = _sol("V1 a 0 AC 40 0\nR1 a b 8\nC1 b 0 0.5\nL1 b c 4\nV2 c 0 AC 20 90\n")
    _r(abs(I["R1"]) ** 2 * 8 / 2, "100")
    _r((-V["a"] * I["V1"].conjugate()).real / 2, "60")
    _r((-V["c"] * I["V2"].conjugate()).real / 2, "40")
    V2, I2 = _sol("V1 a 0 AC 40 0\nR1 a b 8\nC1 b 0 0.5\nL1 b c 4\nV2 0 c AC 20 90\n")
    _r((-V2["a"] * I2["V1"].conjugate()).real / 2, "100")
    DISCREPANCIAS["13.8"] = ("P_Vg1 = 100 W y P_Vg2 = 0 W: con V_g2 como se dibuja (+ arriba) son 60 W y 40 W "
                             "(P_R = 100 W sí cuadra); lo del libro sale con V_g2 invertida")
    POT.update({k: "pico" for k in ("13.5", "13.6", "13.7", "13.8", "13.9", "13.10")})
    for net, zc, pm in (("V1 s 0 AC 10 0\nR1 s a 4\nR2 a m 8\nC1 m 0 {1/6}\nL1 a A 5\n", (2.93, -4.47), "2.37"),
                        ("R1 T 0 8\nC1 T a 0.25\nI1 0 a AC 2 0\nL1 a A 10\nR2 A 0 5\n", (3.415, -0.731), "1.43")):
        vth, zth, _ = _th(net, 1, "A", "0")
        _r(zth.conjugate().real, f"{zc[0]}")
        _r(zth.conjugate().imag, f"{zc[1]}")
        _r(abs(vth) ** 2 / (8 * zth.real), pm)
    _r(abs(_th("V1 s 0 AC 10 0\nR1 s a 4\nR2 a m 8\nC1 m 0 {1/6}\nL1 a A 5\n", 1, "A", "0")[0]), "7.45")
    # 13.11 / 13.12: R_C = |Z_th|
    for net, rc, pm in (("V1 s 0 AC 150 30\nR1 s x 40\nC1 x A {1/30}\nL1 A 0 20\n", "24.25", "39.31"),
                        ("V1 s 0 AC 120 60\nR1 s x 80\nL1 x A 60\nR2 A 0 90\nC1 A 0 {1/30}\n", "30", "6.862")):
        vth, zth, _ = _th(net, 1, "A", "0")
        _r(abs(zth), rc)
        r = abs(zth)
        _r(abs(vth) ** 2 * r / abs(zth + r) ** 2 / 2, pm)
    POT.update({"13.11": "pico", "13.12": "pico"})
    DISCREPANCIAS["13.11"] = "P_máx = 39,29 W: es 39,314 W"
    DISCREPANCIAS["13.12"] = "P_máx = 9,88 W: con R_C = |Z_th| = 30 Ω es 6,862 W (pico) o 13,72 W (eficaz)"


def test_13_15_a_13_27():
    V, I = _sol("V1 a 0 AC 30 0\nR1 a b 6\nC1 b 0 0.5\nR2 b 0 4\n")
    s = -V["a"] * I["V1"].conjugate()
    _r(math.cos(cmath.phase(s)), "0.973")
    assert s.imag < 0                                      # capacitivo
    _r(s.real, "125")
    POT["13.15"] = "eficaz"
    V, I = _sol("V1 a 0 AC 40 0\nR1 a b 10\nL1 b 0 4\nR2 b c 8\nC1 c 0 {1/6}\n")
    s = -V["a"] * I["V1"].conjugate()
    _r(math.cos(cmath.phase(s)), "0.936")
    assert s.imag > 0
    _r(s.real, "118")
    POT["13.16"] = "eficaz"
    # 13.21 / 13.22 (eficaz)
    V, I = _sol("V1 a 0 AC 220 0\nR1 a b 4\nL1 b c 2\nR2 c d 15\nC1 d 0 0.1\n")
    s = V["c"] * I["R2"].conjugate()
    _fasor(s, "2053", "-33.7")
    _r(s.real, "1708")
    _r(s.imag, "-1139")
    V, I = _sol(f"V1 a 0 AC 120 10\nR1 a x {60 * math.cos(math.radians(30))}\nC1 x 0 {1 / (60 * math.sin(math.radians(30)))}\n"
                f"R2 a y {40 * math.cos(math.radians(45))}\nL1 y 0 {40 * math.sin(math.radians(45))}\n")
    s = -V["a"] * I["V1"].conjugate()
    _fasor(s, "481.6", "16.22")
    DISCREPANCIAS["13.22"] = "fase de S_V 16,23°: es 16,225°"
    DISCREPANCIAS["13.10"] = "R de Z_C 3,42 Ω: es 3,4146 Ω"
    _r(math.cos(cmath.phase(s)), "0.96")
    POT.update({"13.21": "eficaz", "13.22": "eficaz", "13.26": "eficaz", "13.27": "eficaz"})
    # 13.26 / 13.27: vatímetros
    V, I = _sol("V1 a 0 AC 150 0\nR1 a b 12\nL1 b w 10\nR2 w c 8\nC1 c 0 {1/16}\n")
    w = (V["w"] * I["R2"].conjugate()).real
    _r(w, "412.8")
    _no(_r, w, "432.7")
    DISCREPANCIAS["13.26"] = "W = 432,7 W: la carga 8 − j16 Ω con I = 150/(20 − j6) absorbe 412,8 W (eficaz)"
    V, I = _sol("V1 a 0 AC 120 0\nR1 a b 4\nC1 b c 0.5\nL1 c 0 9\nR2 c 0 12\n")
    _r((V["a"] * I["R1"].conjugate()).real, "1437")


# ===========================================================================
# Inventario de los capítulos 7–15 (238 problemas): qué está y con qué evidencia
# ===========================================================================

PENDIENTES.update({f"14.{i}": "trifásica: no incorporado en esta pasada" for i in range(1, 34)})
PENDIENTES.update({f"15.{i}": "sistemas de distribución: no incorporado en esta pasada" for i in range(1, 22)})
_N = {7: 40, 8: 4, 9: 10, 10: 20, 11: 10, 12: 50, 13: 51, 14: 33, 15: 21}


def test_inventario_ca():
    todos = {f"{c}.{i}" for c, n in _N.items() for i in range(1, n + 1)}
    assert len(todos) == 239
    fuera = set(FUERA) | set(FUERA_MOTOR)
    pend = set(PENDIENTES)
    assert not (fuera & pend)
    con_prueba = todos - fuera - pend
    # recuento por clase (lo que el informe y el gate citan)
    motor = con_prueba - SIN_MOTOR
    assert len(con_prueba) == 239 - len(fuera) - len(pend)
    assert (len(motor), len(con_prueba & SIN_MOTOR), len(fuera), len(pend)) == (209, 25, 5, 0), \
        (len(motor), len(con_prueba & SIN_MOTOR), len(fuera), len(pend))


# ===========================================================================
# Capítulo 14. Trifásica (33 problemas; 14.1–14.5 aquí)
# ===========================================================================

for _k in range(1, 34):
    PENDIENTES.pop(f"14.{_k}")
FUERA["14.27"] = ("«U_RT = 229∠120° V» no es coherente con una tensión de línea de 400 V en las cargas (parece una "
                  "tensión de fase); no se fuerza una interpretación")


def _z(n: int, a: str, b: str, z: complex) -> str:
    """Impedancia z entre a y b a ω = 1: R en serie con L o C (índice n para nombres numéricos)."""
    s = f"R{n} {a} m{n} {z.real}\n" if z.real else f"R{n} {a} m{n} 1e-30\n"
    if z.imag > 0:
        s += f"L{n} m{n} {b} {z.imag}\n"
    elif z.imag < 0:
        s += f"C{n} m{n} {b} {1 / -z.imag}\n"
    else:
        s += f"R{n + 500} m{n} {b} 1e-30\n"
    return s


def _trifasica(vf, ang0, zl=0j, zy=None, zd=None, zn=None):
    """Fuente en estrella (secuencia directa, R a ang0), línea zl, carga zy en estrella (neutro N2,
    unido a 0 por zn si se da) y/o zd en triángulo. Nudos de carga: Rp, Sp, Tp."""
    net = ""
    for k, (ph, d) in enumerate((("R", 0), ("S", -120), ("T", 120))):
        net += f"V{k + 1} {ph} 0 AC {vf} {ang0 + d}\n"
        net += _z(10 + k, ph, f"{ph}p", zl) if zl else f"R{10 + k} {ph} {ph}p 1e-30\n"
        if zy is not None:
            net += _z(20 + k, f"{ph}p", "N2", zy)
    if zy is not None:
        net += _z(40, "N2", "0", zn) if zn is not None else "R40 N2 0 1e12\n"
    if zd is not None:
        for k, (a, b) in enumerate((("Rp", "Sp"), ("Sp", "Tp"), ("Tp", "Rp"))):
            net += _z(30 + k, a, b, zd)
    return _sol(net)


def test_14_1_a_14_5_equilibrados():
    vf = 220 / math.sqrt(3)
    V, I = _trifasica(vf, 100, zd=P(12.7, -80))
    _fasor(-I["V2"], "30", "60")
    _fasor(-I["V3"], "30", "300")
    _fasor(I["R30"], "17.32", "210")
    _fasor(I["R31"], "17.32", "90")
    _fasor(I["R32"], "17.32", "-30")
    _fasor(V["R"] - V["S"], "220", "130")
    _fasor(V["S"] - V["T"], "220", "10")
    _r(12.7 / 3, "4.23")
    DISCREPANCIAS["14.1"] = ("el texto da U_ST = 210∠0° V; la figura y la solución usan 220∠10° V; "
                             "Z_λ = 12,7/3 = 4,233 Ω (imprime 4,24)")
    # 14.2
    V, I = _trifasica(210 / math.sqrt(3), 0, zl=complex(1, 1), zy=complex(12, 5), zd=complex(24, -30))
    _fasor(I["R10"], "13.7", "6.7")
    _fasor(I["R20"], "8.5", "-30.5")
    _fasor(I["R30"], "5", "73.4")
    _fasor(V["Rp"] - V["Sp"], "191.1", "22.1")
    _fasor(V["Rp"] - V["N2"], "110.34", "-7.91")
    DISCREPANCIAS["14.2"] = "g) V_R'N = 127∠100° (copiado de 14.1): es 110,34∠−7,91° V"
    # 14.3: I_R = 10∠−45° con |U| = 380 V en la carga ⇒ Z_carga = 21,94∠45°; Z_L = Z_N = 1 + j2
    zc = (380 / math.sqrt(3)) / P(10, -45)
    V, I = _trifasica(1, 0, zl=complex(1, 2), zy=zc, zn=complex(1, 2))
    vc = V["Rp"] - V["N2"]
    k = (380 / math.sqrt(3)) / abs(vc) * P(1, -math.degrees(cmath.phase(vc)))   # 380 V y V_R'N' en 0°
    _fasor(I["R10"] * k, "10", "-45")
    vrn = (380 / math.sqrt(3)) + P(10, -45) * complex(1, 2)
    _fasor(vrn, "240.7", "1.7")
    _fasor(vrn * math.sqrt(3) * P(1, 30), "416.9", "31.7")
    _r(abs(I["R40"] * k), "0")
    # 14.4
    V, I = _trifasica(380 / math.sqrt(3), 0, zl=complex(1, 1), zy=complex(10, 10), zn=0j)
    _fasor(I["R10"], "14.1", "-45")
    _fasor(I["R11"], "14.1", "195")
    _fasor(V["Rp"] - V["Sp"], "345.5", "30")
    DISCREPANCIAS["14.4"] = "U_R'S' = 346,1∠30° V: con I = 14,1 A redondeada; exacto 345,5∠30° V"
    # 14.5 a) 380 V en la carga; b) 380 V en el origen
    zd = 38 * math.sqrt(3) * P(1, 30)
    V, I = _trifasica(1, 0, zl=complex(1, 2), zd=zd)
    vc = V["Rp"] - V["Sp"]
    ka = 380 / abs(vc)
    rot = P(1, -math.degrees(cmath.phase(vc)) + 30)          # V_R'N' en 0°
    _fasor(I["R10"] * ka * rot, "10", "-30")
    _fasor((V["R"] - V["S"]) * ka * rot, "412.87", "32.96")
    V, I = _trifasica(380 / math.sqrt(3), 0, zl=complex(1, 2), zd=zd)
    _fasor(I["R10"], "9.2", "-32.96")
    _fasor(V["Rp"] - V["Sp"], "349.74", "27.04")
    DISCREPANCIAS["14.5"] = "b) |U_R'S'| = 349,75 V: es 349,745 V"


def _trifasica_n(vf, ang0, etapas):
    """Fuente en estrella y etapas en cascada: cada etapa = (z_línea, z_estrella|None, z_triángulo|None,
    caps_estrella|None). Nudos de la etapa k: Rk, Sk, Tk (k = 1, 2…); neutros Nk unidos a 0 por 1e12."""
    net, n = "", 100
    prev = {"R": "R", "S": "S", "T": "T"}
    for k, (ph, d) in enumerate((("R", 0), ("S", -120), ("T", 120))):
        net += f"V{k + 1} {ph} 0 AC {vf} {ang0 + d}\n"
    for e, (zl, zy, zd, cy) in enumerate(etapas, start=1):
        for ph in "RST":
            net += _z(n, prev[ph], f"{ph}{e}", zl)
            n += 1
            if zy is not None:
                net += _z(n, f"{ph}{e}", f"N{e}", zy)
                n += 1
            if cy is not None:
                net += _z(n, f"{ph}{e}", f"M{e}", cy)
                n += 1
        if zy is not None:
            net += f"R{n} N{e} 0 1e12\n"
            n += 1
        if cy is not None:
            net += f"R{n} M{e} 0 1e12\n"
            n += 1
        if zd is not None:
            for a, b in (("R", "S"), ("S", "T"), ("T", "R")):
                net += _z(n, f"{a}{e}", f"{b}{e}", zd)
                n += 1
        prev = {ph: f"{ph}{e}" for ph in "RST"}
    return _sol(net)


def test_14_6_a_14_8_cascada():
    # 14.6: 380 V en la carga en estrella (ref V_R'N = 0°)
    V, I = _trifasica_n(1, 0, [(complex(1, 1), P(10, 60), None, None), (complex(1, 2), None, P(15, 30), None)])
    vrn = V["R1"] - V["N1"]
    k = (380 / math.sqrt(3)) / abs(vrn) * P(1, -math.degrees(cmath.phase(vrn)))
    _fasor((V["R2"] - V["S2"]) * k, "272.37", "19.83")
    _fasor((V["R"] - V["S"]) * k, "508.73", "29.16")
    DISCREPANCIAS["14.6"] = "módulos 272,19 y 508,65 V: son 272,37 y 508,73 V (las fases cuadran)"
    # 14.7: 380 V al inicio
    vf = 380 / math.sqrt(3)
    V, I = _trifasica_n(vf, 0, [(complex(0.1, 0.3), 25 + 0j, None, None), (complex(0.1, 0.5), None, P(6, 36.87), None)])
    _r(abs(V["R2"] - V["S2"]), "281.3")
    DISCREPANCIAS["14.7"] = "a) |U_LC2| = 280,7 V: es 281,27 V"
    V, I = _trifasica_n(vf, 0, [(complex(0.1, 0.3), 25 + 0j, None, None)])
    _r(abs(V["R1"] - V["S1"]), "378.5")
    # 14.8: 380 V en las cargas (ref V_R'N = 0°)
    z1, z2 = 19 * math.sqrt(3) * P(1, 60), 38 / math.sqrt(3) * P(1, 60)
    V, I = _trifasica_n(1, 0, [(complex(1, 2), z2, z1, None)])
    vrn = V["R1"] - V["N1"]
    k = (380 / math.sqrt(3)) / abs(vrn) * P(1, -math.degrees(cmath.phase(vrn)))
    ir = -I["V1"] * k
    _fasor(ir, "30", "-60")
    _r(math.cos(math.radians(60)), "0.5")
    _r(abs(V["R"] - V["S"]) * abs(k), "496.02")
    c = (380 / math.sqrt(3) * 30 * math.sin(math.radians(60))) / (2 * math.pi * 50 * (380 / math.sqrt(3)) ** 2)
    _r(c * 1e6, "377")
    # d) con los condensadores en estrella (X = 1/(ωC)) el factor de potencia de la carga es 1
    xc = 1 / (2 * math.pi * 50 * c)
    V, I = _trifasica_n(1, 0, [(complex(1, 2), z2, z1, complex(0, -xc))])
    vrn = V["R1"] - V["N1"]
    k = (380 / math.sqrt(3)) / abs(vrn)
    _r(abs(V["R"] - V["S"]) * k, "409.29")
    _r(abs(I["V1"]) * k, "15")
    # e) los mismos condensadores en triángulo (X por rama): equivalen a estrella de X/3
    V, I = _trifasica_n(1, 0, [(complex(1, 2), z2, z1, complex(0, -xc / 3))])
    k = (380 / math.sqrt(3)) / abs(V["R1"] - V["N1"])
    e = abs(V["R"] - V["S"]) * k
    _no(_r, e, "266.84")
    DISCREPANCIAS["14.8"] = (f"e) |U_L| = 266,84 V: con los mismos C en triángulo (equivalen a estrella de "
                             f"X/3) y 380 V en la carga sale {e:.2f} V")


def test_14_9_lamparas_y_motor_con_aron():
    vf = 380 / math.sqrt(3)
    i1 = 6000 / (3 * vf)
    i2 = 20 * 736 / 0.85 / (math.sqrt(3) * 380 * 0.8)
    _r(i1, "9.12")
    _r(i2, "32.89")
    V, I = _trifasica_n(1, 0, [(complex(0.1, 0.2), vf / i1 + 0j, None, None),
                               (1e-30, vf / i2 * P(1, 36.87), None, None)])
    vrn = V["R1"] - V["N1"]
    k = vf / abs(vrn) * P(1, -math.degrees(cmath.phase(vrn)))
    ir, is_ = -I["V1"] * k, -I["V2"] * k
    _fasor(ir, "40.55", "-29.11")
    _r(abs(V["R"] - V["S"]) * abs(k), "393.07")
    _r(((V["R"] - V["T"]) * k * ir.conjugate()).real, "15939")     # Aron: W1 = Re(U_RT·I_R*)
    w2 = ((V["S"] - V["T"]) * k * is_.conjugate()).real
    _r(w2, "7871")
    DISCREPANCIAS["14.9"] = "W₂ = 7872 W: es 7871,3 W"


def _cerca_rel(valor, oficial, rel=2e-3) -> None:
    """Problemas inversos: el dato impreso de la solución viene redondeado (3–4 cifras), así que la
    comprobación hacia delante se compara en relativo."""
    assert abs(valor / float(oficial) - 1) <= rel, f"{valor} frente a {oficial} (±{rel:.1%})"


def _tri_ramas(vf, ramas, lineas=None):
    """Fuente en estrella R/S/T (sec. directa, V_RN a 0°) → (línea opcional por fase) → Rp/Sp/Tp; `ramas`
    = [(a, b, z)] libres. Devuelve (W1, W2, V, I) con Aron: W1 = Re(U_RT·I_R*), W2 = Re(U_ST·I_S*)."""
    net = "".join(f"V{k + 1} {ph} 0 AC {vf} {d}\n" for k, (ph, d) in enumerate((("R", 0), ("S", -120), ("T", 120))))
    for k, ph in enumerate("RST"):
        z = (lineas or {}).get(ph)
        net += _z(60 + k, ph, f"{ph}p", z) if z else f"R{60 + k} {ph} {ph}p 1e-30\n"
    for n, (a, b, z) in enumerate(ramas, start=100):
        net += _z(n, a, b, z)
    V, I = _sol(net)
    ir, is_ = I["R60"], I["R61"]
    return ((V["R"] - V["T"]) * ir.conjugate()).real, ((V["S"] - V["T"]) * is_.conjugate()).real, V, I


def _estrella(nodos, z, n):
    return [(f"{p}", n, z) for p in nodos] + [(n, "0", 1e12 + 0j)]


def _triangulo(a, b, c, z):
    return [(a, b, z), (b, c, z), (c, a, z)]


def test_14_10_a_14_12_aron():
    vf = 220 / math.sqrt(3)
    d = _triangulo("Rp", "Sp", "Tp", complex(3, 4))
    y = _estrella(("Rp", "Sp", "Tp"), complex(0, -4), "Ny")
    for ramas, w1, w2 in ((d, "15418", "2005"), (d + y, "11925", "5498"), (d[:2], "9610", "2005"),
                          ([("Rp", "Sp", complex(3, 4)), ("Sp", "Tb", complex(3, 4)), ("Tb", "Rp", complex(3, 4)),
                            ("Tb", "0", 1e12 + 0j)], "14416", "-5704")):
        a, b, _, _ = _tri_ramas(vf, ramas)
        _r(a, w1)
        _r(b, w2)
    DISCREPANCIAS["14.10"] = "b) W₂ = 5499 W: es 5498,47 W"
    # 14.11: Z_L = j1; con Z_C1 = 10,34∠36,85° salen las lecturas del enunciado
    vf = 380 / math.sqrt(3)
    lin = {ph: complex(0, 1) for ph in "RST"}
    y1 = _estrella(("Rp", "Sp", "Tp"), P(10.34, 36.85), "N1")
    w1, w2, _, _ = _tri_ramas(vf, y1, lin)
    _cerca_rel(w1, "7457")
    _cerca_rel(w2, "2470")
    d2 = _triangulo("Rp", "Sp", "Tp", P(90, 30))
    w1, w2, V, I = _tri_ramas(vf, y1 + d2, lin)
    _cerca_rel(abs(V["Rp"] - V["Sp"]), "351.67")
    p, q = w1 + w2, math.sqrt(3) * (w1 - w2)
    _cerca_rel((q - p * math.tan(math.acos(0.9))) / 1000, "4.966")
    # 14.12: Z_L1 = Z_L2 = j1
    def red12(k1, k2, k3, r=0.85):
        ramas = []
        if k1:
            ramas += _estrella(("Rp", "Sp", "Tp"), r + 0j, "N1")
        for ph in "RST":
            ramas.append((f"{ph}p", f"{ph}1", complex(0, 1)))
            ramas.append((f"{ph}1", f"{ph}2", complex(0, 1)))
        if k2:
            ramas += _estrella(("R1", "S1", "T1"), complex(2, 4), "N2")
        if k3:
            ramas += _triangulo("R2", "S2", "T2", complex(6, 15))
        return _tri_ramas(380 / math.sqrt(3), ramas)
    w1, w2, _, _ = red12(False, True, True)
    _r(w1, "17054")
    _r(w2, "-5314")
    _, _, V, _ = red12(False, False, True)
    _r(abs(V["R2"] - V["S2"]), "281")
    w1, w2, _, _ = red12(True, True, True)
    _r(w1, "101995")
    _r(w2, "79627")
    for r in (0.5, 0.85, 1.3):                       # una R pura suma lo mismo a W1 y a W2
        a, b, _, _ = red12(True, True, True, r)
        _r(a - b, "22367")
    DISCREPANCIAS["14.12"] = ("c) con R_C1 resistiva, W₁ − W₂ = 22 367,4 W sea cual sea R (lo fijan las otras "
                              "cargas, como en a); las lecturas W₁ = 87 616 y W₂ = 84 408 W (diferencia 3208) "
                              "son incompatibles; R = 0,85 Ω da 101 995 y 79 627 W")


def _zy(p_in, fp, vf, capacitivo=False):
    """Estrella equivalente por fase de una carga trifásica de potencia activa p_in y factor fp."""
    s = p_in * complex(1, (-1 if capacitivo else 1) * math.tan(math.acos(fp))) / 3
    return vf * vf / s.conjugate()


def _aron(V, I, k=1, carga=False):
    """Lecturas de Aron (W1: I_R y U_RT; W2: I_S y U_ST), en el origen o en la carga (nudos Xp)."""
    r, s, t = ("Rp", "Sp", "Tp") if carga else ("R", "S", "T")
    ir, is_ = I["R60"] * k, I["R61"] * k
    return (((V[r] - V[t]) * k * ir.conjugate()).real, ((V[s] - V[t]) * k * is_.conjugate()).real)


def test_14_13_y_14_14_motores():
    vf = 380 / math.sqrt(3)
    lin = {ph: complex(0.1, 0.3) for ph in "RST"}
    base = _triangulo("Rp", "Sp", "Tp", P(25, 45)) + _estrella(("Rp", "Sp", "Tp"), 15 + 0j, "N2")
    m3 = _estrella(("Rp", "Sp", "Tp"), P(10, 60), "N3")
    _, _, V, I = _tri_ramas(1, base + m3, lin)
    k = vf / abs(V["Rp"] - V["N2"])                       # 380 V en las cargas
    w1, w2 = _aron(V, I, k, carga=True)                   # los vatímetros están tras Z_L
    _cerca_rel(w1, "21700")
    _cerca_rel(w2, "7405")
    _cerca_rel(abs(I["R60"]) * k, "58.03")
    _r((w1 + w2) / math.sqrt((w1 + w2) ** 2 + 3 * (w1 - w2) ** 2), "0.762")
    _r(vf / 10, "21.94")
    DISCREPANCIAS["14.13"] = "b) |I_R'N| = 28,9 A: con Z_M3 = 10∠60° en estrella la corriente de fase es 21,94 A"
    cap = _estrella(("Rp", "Sp", "Tp"), complex(0, -vf * vf / 10000), "N4")      # 30 kvar
    _, _, V, I = _tri_ramas(1, base + m3 + cap, lin)
    k = vf / abs(V["Rp"] - V["N2"])
    _cerca_rel(abs(I["R60"]) * k, "44.94")
    _cerca_rel(abs(V["R"] - V["S"]) * k, "384.27")
    # 14.14 (sin línea): cargas por su potencia
    y = (_estrella(("Rp", "Sp", "Tp"), _zy(10e3 / 0.86, math.sqrt(3) / 2, vf), "N1")
         + _estrella(("Rp", "Sp", "Tp"), _zy(5e3, 1, vf), "N2")
         + _estrella(("Rp", "Sp", "Tp"), _zy(7e3 / 0.8, 1 / math.sqrt(2), vf), "N3"))
    w1, w2, V, I = _tri_ramas(vf, y)
    _cerca_rel(abs(I["R60"]), "45.17")
    _ang(math.degrees(cmath.phase(I["R60"])), "-31.35")
    _r(math.cos(cmath.phase(I["R60"])), "0.854")
    _cerca_rel(w1, "17160")
    _cerca_rel(w2, "8230")
    q = math.sqrt(3) * (w1 - w2)
    _cerca_rel(q, "15467")
    _cerca_rel(q / 3 / (2 * math.pi * 50 * 380 ** 2) * 1e6, "113.65")
    w1c, w2c, _, _ = _tri_ramas(vf, y + _triangulo("Rp", "Sp", "Tp", complex(0, -3 * 380 ** 2 / q)))
    _cerca_rel(w1c, "12696")
    _cerca_rel(w2c, "12696")


def test_14_15_tres_motores_y_compensacion():
    vf = 380 / math.sqrt(3)
    lin = {ph: complex(0.1, 0.2) for ph in "RST"}
    z = [_zy(10e3 / 0.82, 0.707, vf), _zy(15e3 / 0.85, 0.8, vf), _zy(5e3 / 0.8, 0.6, vf)]
    y = sum((_estrella(("Rp", "Sp", "Tp"), zi, f"N{i}") for i, zi in enumerate(z, 1)), [])
    _, _, V, I = _tri_ramas(1, y, lin)
    vr = V["Rp"] - V["N1"]
    k = vf / abs(vr) * P(1, -math.degrees(cmath.phase(vr)))
    ir = I["R60"] * k
    _fasor(ir, "75", "-43")
    _r(math.cos(cmath.phase(ir)), "0.73")
    _fasor((V["R"] - V["S"]) * k, "407.4", "31.42")
    s = 3 * vf * ir.conjugate()
    qc = s.imag - s.real * math.tan(math.acos(0.9))
    _cerca_rel(qc, "16182", 8e-3)
    _cerca_rel(qc / 3 / (2 * math.pi * 50 * vf ** 2) * 1e6, "357", 8e-3)
    _cerca_rel(qc / 3 / (2 * math.pi * 50 * 380 ** 2) * 1e6, "119", 8e-3)
    DISCREPANCIAS["14.15"] = ("Q_comp = 16 182 var, C_λ = 357 µF, C_Δ = 119 µF: con cos φ₁ = 0,707 exacto son "
                              f"{qc:.0f} var, 359 µF y 119,7 µF (diferencia < 0,8 %)")
    # d) solo M3 y los condensadores, 380 V en la carga
    caps = _estrella(("Rp", "Sp", "Tp"), complex(0, -vf * vf / (16182.1 / 3)), "N9")   # el Q_comp del libro
    _, _, V, I = _tri_ramas(1, _estrella(("Rp", "Sp", "Tp"), z[2], "N3") + caps, lin)
    vr = V["Rp"] - V["N3"]
    k = vf / abs(vr) * P(1, -math.degrees(cmath.phase(vr)))
    _cerca_rel(abs(I["R60"] * k), "15.25", 8e-3)
    _ang(math.degrees(cmath.phase(I["R60"] * k)), "51.5")
    urs = abs(V["R"] - V["S"]) * abs(k)
    _r(urs, "377.6")
    DISCREPANCIAS["14.15"] += ("; d) U_RS = 382,5 V: con 15,25∠51,5° A por Z_L = 0,1 + j0,2 Ω y 380 V en la carga "
                               "es 377,6 V")


def test_14_16_y_14_17():
    # 14.16: 380 V en la primera carga; ángulos referidos a V_RN del origen
    vf = 380 / math.sqrt(3)
    ramas = _triangulo("Rp", "Sp", "Tp", 19 * math.sqrt(3) + 0j)
    for ph in "RST":
        ramas.append((f"{ph}p", f"{ph}2", complex(0, math.sqrt(3))))
    ramas += _estrella(("R2", "S2", "T2"), complex(0, 35 / math.sqrt(3)), "N2")
    lin = {ph: complex(0, 1) for ph in "RST"}
    _, _, V, I = _tri_ramas(1, ramas, lin)
    k = (380 / abs(V["Rp"] - V["Sp"]))                      # V_RN del origen ya está en 0°
    vrp = V["Rp"] - (V["Rp"] + V["Sp"] + V["Tp"]) / 3          # V_R'N de la primera carga
    _r(abs(I["R60"]) * k, "22.36")
    _ang(math.degrees(cmath.phase(I["R60"] / vrp)), "-26.56")
    _ang(math.degrees(cmath.phase(I["R60"])), "-31.55")
    DISCREPANCIAS["14.16"] = ("I_R = 22,36∠−26,56°: ese ángulo es respecto a V_R'N de la primera carga; respecto a "
                              "V_RN del origen (lo que dice el enunciado) es −31,55°; W₂ = 4250 W: es 4248,8 W")
    _r(abs(V["R2"] - V["S2"]) * k, "350")
    _r(abs(V["R"] - V["S"]) * k, "398.82")
    w1, w2 = _aron(V, I, k)
    _cerca_rel(w1, "8914", 1e-3)
    _cerca_rel(w2, "4250", 1e-3)
    _r((w1 + w2) / math.sqrt((w1 + w2) ** 2 + 3 * (w1 - w2) ** 2), "0.852")
    # 14.17: con Z_M1 = 4 + j3 y V₂ = 350,5 V salen las lecturas; luego sin M1 y V₁ fija
    lin = {ph: complex(0.1, 0.2) for ph in "RST"}
    y = _estrella(("Rp", "Sp", "Tp"), complex(4, 3), "N1") + _estrella(("Rp", "Sp", "Tp"), complex(3, 4), "N2")
    _, _, V, I = _tri_ramas(1, y, lin)
    k = 350.5 / abs(V["Rp"] - V["Sp"])
    w1, w2 = _aron(V, I, k, carga=True)
    _cerca_rel(w1, "27135", 1e-3)
    _cerca_rel(w2, "7271", 1e-3)
    _cerca_rel(abs(I["R60"]) * k, "80.15", 1e-3)
    v1 = abs(V["R"] - V["S"]) * k
    _cerca_rel(v1, "380", 1e-3)
    _, _, V, I = _tri_ramas(v1 / math.sqrt(3), _estrella(("Rp", "Sp", "Tp"), complex(3, 4), "N2"), lin)
    _cerca_rel(abs(V["Rp"] - V["Sp"]), "364", 1e-3)


def test_14_18_a_14_20():
    vf = 380 / math.sqrt(3)
    lin = {ph: complex(0, 0.5) for ph in "RST"}
    d1 = _triangulo("Rp", "Sp", "Tp", complex(9, 12))
    w1, w2, _, _ = _tri_ramas(vf, d1, lin)
    _cerca_rel(w1, "13813.6", 1e-3)
    _cerca_rel(w2, "992.1", 1e-3)
    DISCREPANCIAS["14.18"] = "a) con Z_C1 = 9 + j12 Ω: W₁ = 13 818 W y W₂ = 992,1 W (imprime 13 813,6 y 978,8)"
    y2 = _estrella(("Rp", "Sp", "Tp"), 2 + 0j, "N2")
    w1, w2, V, _ = _tri_ramas(vf, y2, lin)
    _r(abs(V["Rp"] - V["Sp"]), "368.65")
    _cerca_rel(w1, "38881", 1e-4)
    _cerca_rel(w2, "29070", 1e-4)
    xc = 1 / (2 * math.pi * 50 * 274e-6)
    _, _, V, _ = _tri_ramas(vf, d1 + y2 + _triangulo("Rp", "Sp", "Tp", complex(0, -xc)), lin)
    _cerca_rel(abs(V["Rp"] - V["Sp"]), "380", 1e-3)
    # 14.19 c): carga desconectada de T aguas abajo de las tomas de los vatímetros
    v2 = 220 / math.sqrt(3)
    w1, w2, _, _ = _tri_ramas(v2, [("Rp", "Sp", P(11, 30)), ("Rp", "Tq", P(11, -30)), ("Tq", "Sp", P(11, 0)),
                                    ("Tq", "0", 1e12 + 0j)])
    _r(w1, "4400")
    _r(w2, "1610")
    DISCREPANCIAS["14.19"] = "c) W₁ = 4399 W: es 4400 W; a) y b) sin solución impresa (a: 7621/4400 W)"
    # 14.20
    m1 = _estrella(("Rp", "Sp", "Tp"), P(5, 30), "N1")
    w1, w2, _, _ = _tri_ramas(vf, m1)
    _r(w1, "16674")
    _r(w2, "8337")
    r = m1 + [(f"{p}p", f"{p}2", 1j) for p in "RST"] + _triangulo("R2", "S2", "T2", P(12, 90))
    _, _, V, _ = _tri_ramas(vf, r)
    _r(abs(V["R2"] - V["S2"]), "304")
    net = "".join(f"V{k + 1} {ph} 0 AC {vf} {d}\n" for k, (ph, d) in enumerate((("R", 0), ("S", -120), ("T", 120))))
    net += "R60 R Rp 1e-30\nR61 S Sp 1e-30\n"                  # T cortada en A: aguas abajo flota
    for n, (a, b, z) in enumerate([("Rp", "N1", P(5, 30)), ("Sp", "N1", P(5, 30)), ("Tq", "N1", P(5, 30)),
                                   ("N1", "0", 1e12 + 0j), ("Rp", "R2", 1j), ("Sp", "S2", 1j), ("Tq", "T2", 1j),
                                   ("R2", "S2", P(12, 90)), ("S2", "T2", P(12, 90)), ("T2", "R2", P(12, 90))], 100):
        net += _z(n, a, b, z)
    V, I = _sol(net)
    _r(((V["R"] - V["T"]) * I["R60"].conjugate()).real, "25011")
    _r(((V["S"] - V["T"]) * I["R61"].conjugate()).real, "-12505")
    _fasor(V["N1"], "109.7", "-60")
    DISCREPANCIAS["14.20"] = "c) W₁ = 25 010 W y V_N'N = 109,72 V: son 25 010,8 W y 109,70 V"


def _casi(z: complex, mag: str, deg: str | None, rel=3e-3, dgr=0.7) -> None:
    """Fasor con el redondeo grueso del libro en trifásica desequilibrada (módulo relativo, fase en grados)."""
    _cerca_rel(abs(z), mag, rel)
    if deg is not None:
        d = (math.degrees(cmath.phase(z)) - float(deg) + 180) % 360 - 180
        assert abs(d) <= dgr, (math.degrees(cmath.phase(z)), deg)


def _red3(vf, ramas, lin=None):
    net = "".join(f"V{k + 1} {ph} 0 AC {vf} {d}\n" for k, (ph, d) in enumerate((("R", 0), ("S", -120), ("T", 120))))
    for k, ph in enumerate("RST"):
        z = (lin or {}).get(ph)
        net += _z(60 + k, ph, f"{ph}p", z) if z else f"R{60 + k} {ph} {ph}p 1e-30\n"
    for n, (a, b, z) in enumerate(ramas, 100):
        net += _z(n, a, b, z)
    return _sol(net)


def test_14_21_a_14_26_desequilibrados():
    vf, v2 = 380 / math.sqrt(3), 220 / math.sqrt(3)
    # 14.21: Z_L = 1 Ω, Z_N = 2 Ω; estrella 10/20/15 Ω; k une el centro al neutro
    y = [("Rp", "Np", 10 + 0j), ("Sp", "Np", 20 + 0j), ("Tp", "Np", 15 + 0j)]
    V, I = _red3(vf, y + [("Np", "0", 2 + 0j)], {p: 1 + 0j for p in "RST"})
    _casi(V["Rp"] - V["Np"], "189.3", "-1.11")
    _casi(V["Np"], "11.9", "19.76")
    _casi(I["R60"], "18.93", "-1.11")
    _casi(I["R62"], "13.87", "123.03")
    V, I = _red3(vf, y + [("Np", "0", 1e12 + 0j)], {p: 1 + 0j for p in "RST"})
    _casi(V["Rp"] - V["Np"], "164.45", "-4.45")
    _casi(V["Np"], "41.49", "19.76")
    _casi(I["R62"], "14.40", "130.2")
    # 14.22 / 14.23: triángulos desequilibrados
    V, I = _red3(v2, [("Rp", "Sp", 10 + 0j), ("Sp", "Tp", 10j), ("Tp", "Rp", -10j)])
    _fasor(I["R100"], "22", "30")
    _fasor(I["R101"], "22", "180")
    _fasor(I["R102"], "22", "240")
    _fasor(I["R60"], "42.5", "45")
    _fasor(I["R61"], "42.5", "-165")
    _fasor(I["R62"], "22", "-60")
    V, I = _red3(vf, [("Rp", "Sp", 20 + 0j), ("Sp", "Tp", 20j), ("Tp", "Rp", -20j)], {p: 2j for p in "RST"})
    _casi(I["R60"], "39.51", "36.8")
    _casi(I["R61"], "34.81", "-172.2")
    _casi(I["R62"], "19.49", "-81.38")
    _casi(V["Rp"] - V["Sp"], "389.45", "8.54")
    _casi(V["Sp"] - V["Tp"], "306.64", "-84.42")
    DISCREPANCIAS["14.23"] = "redondeos: I_S = 34,79∠−172,78° (imprime 34,81∠−172,2°), I_R = 39,48∠36,76°"
    # 14.24: cargas monofásicas j10 / 10 / −j10 al neutro N'
    cargas = [("Rp", "Np", 10j), ("Sp", "Np", 10 + 0j), ("Tp", "Np", -10j)]
    V, I = _red3(v2, cargas + [("Np", "0", 1e-30 + 0j)])
    _fasor(I["R60"], "12.7", "-90")
    _fasor(I["R61"], "12.7", "-120")
    _fasor(I["R62"], "12.7", "210")
    _fasor(I["R60"] + I["R61"] + I["R62"], "34.7", "-120")
    V, I = _red3(v2, cargas + [("Np", "0", 1e12 + 0j)])
    _fasor(V["Rp"] - V["Np"], "425", "45")
    _fasor(V["Sp"] - V["Np"], "220", "60")
    _fasor(V["Np"], "347", "-120")
    _fasor(I["R60"], "42.5", "-45")
    _fasor(I["R62"], "42.5", "165")
    # 14.25: lámparas 80/60/40 Ω, R_L = 2 Ω, R_N = 4 Ω
    V, I = _red3(vf, [("Rp", "Np", 80 + 0j), ("Sp", "Np", 60 + 0j), ("Tp", "Np", 40 + 0j), ("Np", "0", 4 + 0j)],
                 {p: 2 + 0j for p in "RST"})
    _casi(V["Np"], "7.44", "139.4")
    _fasor(I["R60"], "2.745", "-1.23")
    _fasor(I["R62"], "5.057", "119.3")
    _casi(V["Rp"] - V["Sp"], "369.28", "29.86")
    # 14.26: motor en Δ (200 kVA, 0,866 i), C de 50 kvar entre R y S, lámpara de 20 kW entre T y N
    zd = 3 * vf * vf / (200e3 / 3 * P(1, 30)).conjugate()
    V, I = _red3(vf, _triangulo("Rp", "Sp", "Tp", zd) + [("Rp", "Sp", complex(0, -380 ** 2 / 50e3)),
                                                        ("Tp", "0", vf * vf / 20e3 + 0j)])
    _casi(I["R60"], "201", "-10.9")
    _casi(I["R61"], "331.14", "-126.6")
    _casi(I["R62"], "385.5", "96.8")
    _fasor(V["Tp"] / (vf * vf / 20e3), "91.16", "120")
    w1, w2 = _aron(V, I)
    _cerca_rel(w1, "72175", 3e-4)
    _cerca_rel(w2, "101021", 3e-4)
    assert abs((w1 + w2) - 3 * 200e3 * 0.866 / 3 - 20e3) > 1e3     # c) Aron no da P_total con neutro


def test_14_28_a_14_33():
    v2 = 220 / math.sqrt(3)
    lin = {p: complex(1, 1) for p in "RST"}
    y = _estrella(("Rp", "Sp", "Tp"), complex(10, 10), "N1")
    V, I = _red3(v2, y, lin)
    _r(abs(V["Rp"] - V["Sp"]), "200")
    w1, w2 = _aron(V, I, carga=True)                       # vatímetros tras Z_L
    _r(w1, "1577.4")
    _r(w2, "422.6")
    V, I = _red3(v2, y + [("Rp", "Sp", complex(2, 2))], lin)
    _casi(I["R60"], "40.93", "-20.7")
    _casi(I["R62"], "8.16", "75")
    w1, w2 = _aron(V, I, carga=True)
    _cerca_rel(w1, "6843", 1e-3)
    _cerca_rel(w2, "-2829", 1e-3)
    # 14.29: monofásicas entre fases
    vf = 380 / math.sqrt(3)

    def zm(p, fp, cap=False):
        return 380 ** 2 / (p * complex(1, (-1 if cap else 1) * math.tan(math.acos(fp)))).conjugate()
    V, I = _red3(vf, [("Rp", "Sp", zm(950, 0.5)), ("Sp", "Tp", zm(1140, 1)), ("Tp", "Rp", zm(760, 0.5, True))])
    _fasor(I["R60"], "7.81", "-3.67")
    _fasor(I["R61"], "4.359", "-173.4")
    _fasor(I["R62"], "3.61", "163.9")
    w1, w2 = _aron(V, I)
    _r(w1, "2660")
    _r(w2, "190")
    # 14.30
    d = [(f"{p}p", f"{p}1", 1j) for p in "RST"] + _triangulo("R1", "S1", "T1", complex(12, 9))
    V, I = _red3(vf, d)
    _r(abs(V["R1"] - V["S1"]), "335.9")
    w1, w2 = _aron(*_red3(vf, d + [("Rp", "Sp", P(20, 60))]))
    _cerca_rel(w1, "21453", 2e-4)
    _cerca_rel(w2, "205", 5e-3)
    V, I = _red3(vf, [("Rp", "N3", 10 + 0j), ("Sp", "N3", 10j), ("Tp", "N3", -10j), ("N3", "0", 1e12 + 0j)])
    _fasor(V["N3"], "160.6", "180")
    _fasor(I["R60"], "38", "0")
    _fasor(I["R61"], "19.67", "-165")
    w1, w2 = _aron(V, I)
    _r(w1, "12505")
    _r(w2, "1935")
    DISCREPANCIAS["14.30"] = ("c) la solución sale con 10 Ω en R, j10 en S y −j10 en T (la figura las dibuja en otro "
                              "orden); con ellas W₂ = 1935 W (imprime 1681,5); a) V₂ = 290 V no se reproduce con "
                              "ninguna lectura clara del voltímetro")
    # 14.31: Δ de 36 + j27 tras bobinas de j7
    k1 = [(f"{p}p", f"{p}1", 7j) for p in "RST"] + _triangulo("R1", "S1", "T1", complex(36, 27))
    V, I = _red3(vf, k1)
    _r(abs(V["R1"] - V["S1"]), "285")
    V, I = _red3(vf, k1 + _triangulo("Rp", "Sp", "Tp", complex(0, -3 * 380 ** 2 / 5000)))
    s = sum(V[p] * I[f"R6{i}"].conjugate() for i, p in enumerate("RST"))
    _r(abs(I["R60"]), "6.69")
    _r(s.real / abs(s), "0.984")
    w1, w2 = _aron(*_red3(vf, k1 + [("Rp", "Sp", P(50, 36.87))]))
    _r(w1, "6489")
    _r(w2, "153.2")
    V, I = _red3(vf, [("Rp", "Sp", 10j), ("Sp", "Tp", 10j), ("Tp", "Rp", -5j)])
    _fasor(I["R60"], f"{38 * math.sqrt(3):.2f}", "30")                     # en fase con U_RS
    assert abs(sum(abs(V[a] - V[b]) ** 2 / x for a, b, x in (("Rp", "Sp", 10), ("Sp", "Tp", 10), ("Tp", "Rp", -5)))) < 1e-6
    DISCREPANCIAS["14.31"] = "c) W₁ = 6490 y W₂ = 146,7 W: son 6489,2 y 153,2 W; a) V₂ = 240,49 V no se reproduce"
    # 14.32: R_L = 0,5 Ω (la solución imprime 10,5, que es la R total con la carga de 10 Ω)
    lin = {p: complex(0.5, 0.9) for p in "RST"}
    V, I = _red3(420 / math.sqrt(3), _estrella(("Rp", "Sp", "Tp"), 10 + 0j, "N1"), lin)
    _r(abs(I["R60"]), "23.01")
    _r(abs(V["Rp"] - V["Sp"]), "398.54")
    V, I = _red3(420 / math.sqrt(3), _estrella(("Rp", "Sp", "Tp"), complex(1.5, 2.6), "N2")
                 + _estrella(("Rp", "Sp", "Tp"), complex(2.121, 2.121), "N3"), lin)
    _cerca_rel(abs(I["R60"]), "95.62", 2e-4)
    _cerca_rel(abs(I["R100"]), f"{27.84 * math.sqrt(3):.3f}", 2e-3)
    _r(abs(V["Rp"] - V["Sp"]), "250.6")
    DISCREPANCIAS["14.32"] = "a) R_L = 10,5 Ω: es 0,5 Ω (10,5 es R_L + 10 Ω de la carga); W₁ y la parte c) no se rehacen"
    # 14.33: con Z_C1 = 4 − j4 (X_C1 capacitiva) y 400,6 V en las cargas cuadran A₁…A₄
    lin = {p: complex(0.01, 0.04) for p in "RST"}
    V, I = _red3(1, _estrella(("Rp", "Sp", "Tp"), complex(4, -4), "N1") + _triangulo("Rp", "Sp", "Tp", P(10, 53.13)),
                 lin)
    k = 400.6 / abs(V["Rp"] - V["Sp"])
    _cerca_rel(abs(I["R60"]) * k, "75.39", 1e-3)
    _cerca_rel(abs(I["R100"]) * k, "40.88", 1e-3)
    _cerca_rel(abs(I["R104"]) * k * math.sqrt(3), "69.38", 1e-3)
    _cerca_rel(abs(I["R104"]) * k, "40.058", 1e-3)
    v1 = abs(V["R"] - V["S"]) * k
    _r(v1, "403.7")
    DISCREPANCIAS["14.33"] = ("con R_L = 0,01, X_L = 0,04, Z_C1 = 4 − j4 (X_C1 capacitiva; imprime 4 + j4) y "
                              "Z_C2 = 10∠53,13°, las corrientes cuadran con V₂ = 400,6 V en la carga, pero entonces "
                              "V₁ = 403,7 V, no 400 V")


# --- 13.28–13.51: problemas inversos. Se comprueban HACIA DELANTE: con las incógnitas de la
# solución se monta el circuito y el motor debe dar las lecturas del enunciado (y las pedidas).
for _k in range(28, 52):
    PENDIENTES.pop(f"13.{_k}", None)


def test_13_28_a_13_33_inversos():
    # 13.28: R₂ = W₂/A₂², X₂ = V₂/A₂, X₃ = V₃/A₃; carga con 225 V de referencia
    r2, x2 = 6300 / 100 ** 2, 216 / 100
    V, I = _sol(f"V1 L 0 AC 225 0\nR1 L a {r2}\nC1 a 0 {1 / x2}\nL1 L 0 3\n")
    _r(abs(I["R1"]), "100")
    _r(abs(I["L1"]), "75")
    _r(abs(I["R1"]) * x2, "216")
    it = I["R1"] + I["L1"]
    _r(abs(it), "35")
    zl = 300 / 35 * P(1, 53.13)
    vg = 225 + it * zl
    _r(abs(vg), "375")
    _cerca_rel((vg * it.conjugate()).real, "12600", 1e-3)
    # 13.29: Z₁ = 6 + j8 en serie y su equivalente en paralelo (R₂ = 100/6, X₂ = 12,5)
    V, I = _sol("V1 g 0 AC 250 0\nL1 g a 8\nR1 a b 6\nR2 b 0 {100/6}\nL2 b 0 12.5\n")
    _r(abs(V["g"] - V["a"]), "100")
    _r(abs(I["R2"]), "7.5")
    _r((-V["g"] * I["V1"].conjugate()).real, "1875")
    # 13.30: la solución usa V_g = 100√2 V (el enunciado dice 110√2)
    vg = 100 * math.sqrt(2)
    V, I = _sol(f"V1 g 0 AC {vg} 0\nL1 g a 7.5\nR1 a b 10\nL2 b 0 2.5\n")
    _r(abs(I["R1"]), "10")
    _r((-V["g"] * I["V1"].conjugate()).real, "1000")
    _r(abs(V["b"]), "25")
    _r(abs(V["g"] - V["b"]), "125")
    V, I = _sol(f"V1 g 0 AC {vg} 0\nL1 g a 7.5\nR1 a b 10\nR2 b c 10\nC1 c 0 {1 / 27.5}\n")
    _r(abs(I["R1"]), "5")
    s = -V["g"] * I["V1"].conjugate()
    _r(s.real, "500")
    assert s.imag < 0
    V, I = _sol(f"V1 g 0 AC {110 * math.sqrt(2)} 0\nL1 g a 7.5\nR1 a b 10\nL2 b 0 2.5\n")
    _no(_r, abs(I["R1"]), "10")
    DISCREPANCIAS["13.30"] = "la solución sale con |V_g| = 100√2 V; el enunciado dice 110√2 V (con 110√2, A = 11 A)"
    # 13.31
    V, I = _sol("V1 g 0 AC 100 0\nC1 g a {1/8}\nR1 a b 6\nR2 b c 64\nL1 c 0 48\nL2 b 0 16\n")
    _r(abs(I["R1"]), "10")
    _r(abs(V["g"] - V["b"]), "100")
    s = -V["g"] * I["V1"].conjugate()
    _r(s.real, "800")
    assert s.imag > 0
    # 13.32
    V, I = _sol("V1 L 0 AC 100 0\nC1 L 0 {3/25}\nL1 L x 6\nR1 x 0 8\n")
    _r(abs(I["C1"]), "12")
    _r(abs(I["R1"]), "10")
    _r(abs(I["R1"]) ** 2 * 8, "800")
    it = I["C1"] + I["R1"]
    _r(abs(it), "10")
    r1 = (-1600 + math.sqrt(1600 ** 2 + 4 * 100 * 4400)) / 200
    _r(abs(100 + it * r1), "120")
    _r(r1, "2.4")
    # 13.33: R₂ = 6, X₂ = 8, X₃ = 8, Z₁ = 10∠−53,13°
    V, I = _sol("V1 L 0 AC 200 0\nR1 L a 6\nC1 a 0 {1/8}\nL1 L 0 8\n")
    _r(abs(I["R1"]), "20")
    _r(abs(V["a"]), "160")
    _r(abs(I["L1"]), "25")
    it = I["R1"] + I["L1"]
    _r(abs(it), "15")
    _r(abs(I["R1"]) ** 2 * 6, "2400")
    vg = 200 + it * P(10, -53.13)
    _r(abs(vg), "250")
    _r(math.cos(cmath.phase(vg) - cmath.phase(it)), "1")
    _r((vg * it.conjugate()).real, "3750")


def test_13_34_a_13_38_inversos():
    # 13.34: carga 16 + j12 ∥ j42,86 con 300 V; retorno 8 − j12 Ω
    x3 = 300 / 7
    V, I = _sol(f"V1 g 0 AC 340 0\nR1 0 r 8\nC1 r m {1 / 12}\nR2 g x 16\nL2 x m 12\nL3 g m {x3}\n")
    _r(abs(I["R2"]), "15")
    _r(abs(I["L3"]), "7")
    _r(abs(I["V1"]), "20")
    _r(abs(V["g"] - V["m"]), "300")
    _r(abs(I["R2"]) ** 2 * 16, "3600")
    s = -V["g"] * I["V1"].conjugate()
    _r(s.imag, "0")
    # 13.35: Z₁ = 20 + j15, X₁ = 30, R₃ = 11,25, X₃ = 15, Z₂ = −j15
    V, I = _sol("V1 g 0 AC 120 0\nR1 g x 20\nL1 x b 15\nC2 b 0 {1/15}\nR3 b z 11.25\nL3 z 0 15\n")  # «solo k₂ abierto»: k₁ cerrado
    _r(abs(I["R1"]), "3")
    _r(abs(I["R3"]), "4")
    _r(abs(V["z"]), "60")
    _r((-V["g"] * I["V1"].conjugate()).real, "360")
    _r(abs(I["C2"]), "5")
    V, I = _sol("V1 g 0 AC 120 0\nR1 g x 20\nL1 x y 15\nC1 y 0 {1/30}\n")                    # solo k₂: carga en corto
    _r(abs(I["R1"]), "4.8")
    # 13.36: R₁ = 33,33 ∥ jX₁ = j25; R₃ − jX₃ = 12 − j9; X₂ = 3,5
    V, I = _sol("V1 g 0 AC 250 0\nR1 g b {100/3}\nL1 g b 25\nR3 b c 12\nC3 c 0 {1/9}\n")
    _r(abs(I["V1"]), "10")
    _r((-V["g"] * I["V1"].conjugate()).real, "2400")
    _r(abs(V["g"] - V["b"]), "200")
    _r(abs(V["b"]), "150")
    V, I = _sol("V1 g 0 AC 250 0\nR1 g b {100/3}\nL1 g b 25\nL2 b 0 3.5\nR3 b c 12\nC3 c 0 {1/9}\n")
    _r(abs(I["L2"]), "12")
    V, I = _sol("V1 g 0 AC 250 0\nR1 g 0 {100/3}\nL1 g 0 25\n")
    _r(abs(I["V1"]), "12.5")
    _r((-V["g"] * I["V1"].conjugate()).real, "1875")
    # 13.37: sale con X₂ = j160 (imprime j16)
    base = "V1 A 0 AC 200 0\nR1 A x 72\nC1 x B {1/24}\nC2 A B {1/120}\nR2 B y 120\nL2 y 0 160\n"
    V, I = _sol(base)
    _r(abs(I["V1"]), "1")
    _r(abs(V["B"]), "200")
    s = -V["A"] * I["V1"].conjugate()
    _r(s.real, "160")
    assert s.imag > 0
    V, I = _sol(base + "R3 A z 120\nC3 z 0 {1/160}\n")
    _r(abs(I["V1"]), "1.414")
    s = -V["A"] * I["V1"].conjugate()
    _r(s.real, "280")
    assert s.imag < 0
    DISCREPANCIAS["13.37"] = "X₂ = j16 Ω: con j16 no salen A = 1 A ni V₁ = 200 V; con j160 Ω cuadra todo (errata)"
    # 13.38: R₂ = 6, X₁ = 8, X₂ = 8, R₁ = 6; retorno −j8
    V, I = _sol("V1 g 0 AC 100 0\nR1 g a 6\nR2 a b 6\nC1 b q 0.125\nL2 a q 8\nC9 q 0 0.125\n")
    _r(abs(I["R2"]), "8")
    _r(abs(I["R2"]) / 0.125, "64")
    _r(abs(I["L2"]) * 8, "80")
    _r(abs(I["R2"]) ** 2 * 6, "384")
    _r(abs(I["R1"]), "6")
    _r(abs(I["L2"]), "10")
    _r((-V["g"] * I["V1"].conjugate()).real, "600")
    _r((-V["g"] * I["V1"].conjugate()).imag, "0")
    DISCREPANCIAS["13.38"] = "«A₂ = 10 A» en la solución es la lectura de A₃ (A₂ es el dato de 8 A)"


def test_13_39_a_13_43_inversos():
    w = 100 * math.pi
    # 13.39: L₁ = L₂ = 9,55 mH, C = 530 µF, R = 5,2 Ω; i_g = 10∠0° A eficaz
    V, I = _sol("I1 0 g AC 10 0\nL1 g a 9.55m\nC1 a 0 530u\nL2 a b 9.55m\nR1 b 0 5.2\n", w)
    _cerca_rel(abs(V["a"]), "60", 1e-3)
    _cerca_rel(abs(I["C1"]), "10", 1e-3)
    _cerca_rel(abs(I["R1"]), "10", 1e-3)
    _cerca_rel(abs(V["g"]), "51.96", 1e-3)
    assert abs(math.degrees(cmath.phase(V["g"]))) < 0.1            # Z_g real: cos φ = 1
    _cerca_rel((V["g"] * 10).real, "520", 1e-3)
    # 13.40: V_AB de referencia (∠0°) fijada por A₁ y la rama 6 + R₁ + jX₁
    x1 = w * 28.6e-3
    vab = 12.281 * abs(complex(12, x1))
    V, I = _sol(f"V1 A 0 AC {vab} 0\nR1 A x 6\nR2 x y 6\nL1 y 0 28.6m\nL2 A u {2.5 / w}\nR3 u v 12.5\n"
                f"C2 v 0 212u\nL4 A 0 47.8m\n", w)
    _cerca_rel(abs(V["x"]), "132.853", 3e-3)
    _cerca_rel(abs(I["R3"]), "10.422", 3e-3)
    _cerca_rel(abs(V["u"]), "203.447", 3e-3)
    _cerca_rel(abs(I["L4"]), "12.282", 3e-3)
    _cerca_rel(abs(I["R3"]) ** 2 * 12.5, "1357.726", 4e-3)
    ig = -I["V1"]
    _casi(ig, "21.13", "-35.51")
    vg = vab + ig * 2
    _casi(vg, "220", "-6.41")
    DISCREPANCIAS["13.40"] = "V_g = 220∠+6,41° V: con I_g atrasada respecto a V_AB = ∠0° es 220∠−6,41° V"
    # 13.41: |Z_L| = 1 Ω inductiva; su ángulo sale de la prueba con k₁ (|Z_L + 24| = 240/9,65)
    c = ((240 / 9.65) ** 2 - 577) / 48
    zl = P(1, math.degrees(math.acos(c)))
    _r(9.65 ** 2 * 24, "2234.9")
    _r(8.069 ** 2 * 16, "1041.7")
    ramas = (f"R1 a 0 24\nR2 a b 16\nL2 b 0 76m\nR3 a d 12\nL3 d 0 70.3m\n")
    V, I = _sol(f"V1 g 0 AC 240 0\nR9 g m {zl.real}\nL9 m a {zl.imag / w}\n" + ramas, w)
    it = -I["V1"]
    _cerca_rel(abs(it), "22.309", 3e-3)
    _cerca_rel(abs(I["R1"]) ** 2 * 24 + abs(I["R2"]) ** 2 * 16 + abs(I["R3"]) ** 2 * 12, "3798.88", 3e-3)
    _cerca_rel(abs(I["R1"]), "9.08", 3e-3)
    _cerca_rel(abs(I["R3"]), "8.668", 3e-3)
    # 13.42: Z_L = 0,2 + j0,3; Z₁ = 12 − j1; Z₂ = 9 + j6; |V_g| = 240
    V, I = _sol(f"V1 g 0 AC 240 0\nR9 g m 0.2\nL9 m a 0.3\nR1 a b 12\nC1 b 0 1\nR2 a c 9\nL2 c 0 6\n")
    it = -I["V1"]
    _cerca_rel(abs(it), "38.03", 2e-3)
    _cerca_rel(abs(I["R2"]), "21.23", 2e-3)
    _cerca_rel(abs(I["R1"]), "19.05", 2e-3)
    p = abs(I["R1"]) ** 2 * 12 + abs(I["R2"]) ** 2 * 9
    _cerca_rel(p, "8406.8", 2e-3)
    _r(math.cos(cmath.phase(V["g"]) - cmath.phase(it)), "0.953")
    _ang(math.degrees(cmath.phase(V["g"]) - cmath.phase(it)), "17.67")
    DISCREPANCIAS["13.42"] = "V_g = 240∠17,73° V: con Z₂ = 9 + j6 Ω es 240∠17,67° V"
    # 13.43: Z₁ = 5∠52,95°, Z₂ = 5∠−36,87°, |V_g| = 48
    V, I = _sol(f"V1 g 0 AC 48 0\nR1 g b {5 * math.cos(math.radians(52.95))}\nL1 b 0 {5 * math.sin(math.radians(52.95))}\n"
                f"R2 g c 4\nC2 c 0 {1 / 3}\n")
    _r(abs(I["R1"]), "9.6")
    _r(abs(I["R2"]), "9.6")
    it = -I["V1"]
    _cerca_rel(abs(it), "13.57", 3e-3)
    _cerca_rel((48 * it.conjugate()).real, "645.12", 3e-3)
    d = -math.degrees(cmath.phase(it))
    assert abs(d - 7.95) < 0.15, d
    DISCREPANCIAS["13.43"] = ("a) escribe «Z₂» dos veces: la primera es Z₁ = 5∠52,95° Ω; con esos ángulos "
                              f"redondeados V_g sale a {d:.2f}° de I_g (imprime 7,95°)")


def test_13_44_a_13_47_inversos():
    w = 100 * math.pi
    # 13.44: C₁ = 127,3 µF ∥ (j15 + R₂ = 10); V_g = I₂·|10 + j15| con I₂ = V₁/R₂ = 10 A
    vg = 10 * abs(complex(10, 15))
    V, I = _sol(f"V1 g 0 AC {vg} 0\nC1 g 0 127.3u\nL1 g a {15 / w}\nR2 a 0 10\n", w)
    ig = -I["V1"]
    _cerca_rel(abs(ig), "5.659", 1e-3)
    _cerca_rel(abs(V["a"]), "100", 1e-6)
    _cerca_rel((vg * ig.conjugate()).real, "1000", 1e-6)
    zg = vg / ig
    _cerca_rel(zg.real, "31.25", 1e-3)
    _cerca_rel(zg.imag, "6.23", 5e-3)
    assert zg.imag > 0                                               # inductivo
    a1 = abs(I["C1"])
    _no(_cerca_rel, a1, "7.194", 1e-3)
    _cerca_rel(a1, "7.212", 1e-3)
    DISCREPANCIAS["13.44"] = (f"c) A₁ = 7,194 A: con V_g = 10·|10 + j15| = 180,3 V y C₁ = 127,3 µF "
                              f"(X = 25,0 Ω) es {a1:.3f} A")
    # 13.45: Z₁ = 4 + j4 ∥ Z₂ = 4 − j3 detrás de jX₁; W = |I|²·Re(Z₁∥Z₂) fija |I|, y |V_g| = 24 fija X₁
    zp = (4 + 4j) * (4 - 3j) / (8 + 1j)
    i = math.sqrt(156.82 / zp.real)
    x1 = math.sqrt((24 / i) ** 2 - zp.real ** 2) - zp.imag             # raíz inductiva
    V, I = _sol(f"V1 g 0 AC 24 0\nL9 g a {x1}\nR1 a b 4\nL1 b 0 4\nR2 a c 4\nC2 c 0 {1 / 3}\n")
    ig = -I["V1"]
    _r(abs(ig), "6.69")
    _cerca_rel((24 * ig.conjugate()).real, "156.82", 1e-6)
    # 13.46: Z₁ = 2 + j1, Z₂ = 1 − j2 en paralelo con la fuente de 48 V
    V, I = _sol("V1 g 0 AC 48 0\nR1 g b 2\nL1 b 0 1\nR2 g c 1\nC2 c 0 0.5\n")
    ig = -I["V1"]
    _r(abs(I["R1"]), "21.466")
    _no(_r, abs(I["R2"]), "21.446")
    _r(abs(I["R2"]), "21.466")
    _r(abs(ig), "30.358")
    _r((48 * ig.conjugate()).real, "1382.4")
    assert cmath.phase(ig) > 0                                       # capacitivo
    _fasor(complex(2, 1), "2.236", "26.565")
    _fasor(complex(1, -2), "2.236", "-63.435")
    DISCREPANCIAS["13.46"] = "A₂ = 21,446 A: con |Z₂| = |Z₁| = √5 Ω las dos ramas llevan 48/√5 = 21,466 A"
    # 13.47: serie jX₁ (arriba) + R₁ (retorno) y luego −jX₂ ∥ (R₃ + jX₃)
    V, I = _sol("V1 g 0 AC 375 0\nL1 g a 6\nC2 a b 0.12\nL3 a c 6\nR3 c b 8\nR1 b 0 4.5\n")
    ig = -I["V1"]
    v3 = V["a"] - V["b"]
    _r(abs(v3), "300")
    _r(abs(I["R3"]), "30")
    _cerca_rel(abs(I["C2"]), "36", 1e-3)
    _r(abs(I["R3"]) ** 2 * 8, "7200")
    _r(abs(ig), "30")
    _r(abs(V["g"] - V["a"]), "180")                                  # V₁ del apartado b)
    _fasor(V["b"] / v3 * abs(v3), "135", "36.87")                   # V₂ = V_R₁ con V₃ de referencia
    _r((375 * ig.conjugate()).real, "11250")
    DISCREPANCIAS["13.47"] = "b) pide «V_R₂» pero el voltímetro V₂ está sobre R₁ (no hay R₂ en la figura)"


def test_13_48_a_13_51_inversos():
    w = 100 * math.pi
    # 13.48: i_g ∥ 25 Ω ∥ Z₁ = 4 + j3 (∥ Z₂ = R₂ − jX₂ con k₁) (∥ C₃ con k₂); V_g de referencia en a)
    ig = "AC 12 -30.96"
    z1 = f"R1 g a 4\nL1 a 0 9.55m\n"
    V, I = _sol(f"I1 0 g {ig}\nR0 g 0 25\n" + z1, w)
    _cerca_rel(abs(V["g"]), "51.45", 1e-3)
    _cerca_rel(abs(I["R1"]), "10.29", 1e-3)
    _cerca_rel(abs(I["R1"]) ** 2 * 4, "423.53", 2e-3)
    assert abs(math.degrees(cmath.phase(V["g"]))) < 0.05
    # b) A₂ = 6,7 con V_g = 29,9625 da |Z₂| = √20 → R₂ = 4, X₂ = 2 Ω → C₂ = 1/(200π) = 1,5915 mF
    c2 = 1 / (2 * w)
    V, I = _sol(f"I1 0 g {ig}\nR0 g 0 25\n" + z1 + f"R2 g b 4\nC2 b 0 {c2}\n", w)
    _cerca_rel(abs(V["g"]), "29.9625", 1e-3)
    _cerca_rel(abs(I["R2"]), "6.7", 1e-3)
    _cerca_rel(abs(I["R1"]), "6", 2e-3)
    _cerca_rel(abs(I["R1"]) ** 2 * 4 + abs(I["R2"]) ** 2 * 4, "323.56", 2e-3)
    _r(c2 * 1e3, "1.591")
    _no(_r, c2 * 1e3, "1.519")
    # c) con C₃ = 63,66 µF (X = 50 Ω) el conjunto queda resistivo: V_g en fase con I_g
    V, I = _sol(f"I1 0 g {ig}\nR0 g 0 25\n" + z1 + f"R2 g b 4\nC2 b 0 {c2}\nC3 g 0 63.66u\n", w)
    _casi(V["g"], "30", "-30.96", 1e-3, 0.05)
    w_carga = abs(I["R1"]) ** 2 * 4 + abs(I["R2"]) ** 2 * 4
    _cerca_rel(w_carga, "324", 1e-3)
    _cerca_rel(w_carga + abs(V["g"]) ** 2 / 25, "360", 1e-3)
    DISCREPANCIAS["13.48"] = ("b) C₂ = 1,519 mF: con R₂ = 4 Ω y X₂ = 2 Ω es 1,5915 mF (y con 1,519 mF no se "
                              "reproducen V_g ni A₂); c) W = 360 W incluye la resistencia de 25 Ω, que en a) "
                              "(W = 423,53 W = A₁²·R₁) queda fuera del vatímetro: con el mismo criterio W = 324 W")
    # 13.49: R₀ = 2, L₀ = 3,183 mH, R₁ = 10 (de W₁ − W₂), R₂ = 5, L₂ = 31,83 mH (X_L/R₂ = 2)
    V, I = _sol("V1 g 0 AC 220 -0.849\nR0 g m 2\nL0 m a 3.183m\nR1 a 0 10\nR2 a b 5\nL2 b 0 31.83m\n", w)
    it = -I["V1"]
    _cerca_rel(abs(V["a"]), "161.747", 1e-3)
    _cerca_rel(abs(I["R1"]) ** 2 * 10 + abs(I["R2"]) ** 2 * 5, "3662.703", 2e-3)
    _cerca_rel(abs(I["R2"]) ** 2 * 5, "1046.486", 2e-3)
    fp = math.cos(cmath.phase(V["g"]) - cmath.phase(it))
    _cerca_rel(fp, "0.8754", 1e-3)
    ref = cmath.phase(V["a"])                                        # V₁ de referencia
    _casi(it * cmath.exp(-1j * ref), "26.08", "-29.75", 1e-3, 0.05)
    _casi(V["g"] * cmath.exp(-1j * ref), "220", "-0.849", 1e-3, 0.05)
    _casi(I["R2"] * cmath.exp(-1j * ref), "14.47", "-63.44", 1e-3, 0.05)
    # 13.50: hacia atrás desde la carga 2 (Z_C2 = 20 − j10 = V₂/A₂ con P₂ = A₂²·R) y Z_L2 = 3∠30°;
    # Z_C1 sale de A₁ y P₁, y R_L1 de la potencia sobrante del vatímetro (X_L1 = 0,839·R_L1)
    zl2, zc2 = P(3, 30), 20 - 10j
    i2 = 153.53 / zc2
    va = 153.53 + i2 * zl2
    r1 = 574.24 / 6.167 ** 2
    x1 = math.sqrt((abs(va) / 6.167) ** 2 - r1 ** 2)
    it = va / complex(r1, x1) + i2
    rl = (1687.85 - 574.24 - 942.87 - abs(i2) ** 2 * zl2.real) / abs(it) ** 2
    vg = abs(va + it * complex(rl, 0.839 * rl))
    V, I = _sol(f"V1 g 0 AC {vg} 0\nR1 g m {rl}\nL1 m a {0.839 * rl}\nR3 a c {r1}\nL3 c 0 {x1}\n"
                f"R2 a n {zl2.real}\nL2 n b {zl2.imag}\nR4 b d 20\nC4 d 0 0.1\n")
    it = -I["V1"]
    _cerca_rel(abs(I["R3"]), "6.167", 1e-6)
    _cerca_rel(abs(I["R4"]), "6.866", 1e-3)
    _cerca_rel(abs(V["b"]), "153.53", 1e-6)
    _cerca_rel(abs(I["R3"]) ** 2 * r1, "574.24", 1e-6)
    _cerca_rel(abs(I["R4"]) ** 2 * 20, "942.87", 1e-3)
    s = vg * it.conjugate()
    _cerca_rel(s.real, "1687.85", 2e-5)
    _cerca_rel(vg, "171.38", 1e-3)
    _cerca_rel(s.imag, "485.6", 1e-3)
    _r(math.cos(cmath.phase(s)), "0.961")
    _cerca_rel(rl, "0.46", 2e-3)
    _cerca_rel(0.839 * rl, "0.39", 2e-2)
    _cerca_rel(r1, "15", 1e-2)
    _cerca_rel(x1, "22.2", 2e-3)
    _cerca_rel(abs(it), "10.248", 1e-3)
    _no(_cerca_rel, abs(it), "10.428", 1e-3)
    DISCREPANCIAS["13.50"] = (f"a) A_g = 10,428 A: con sus propios datos es {abs(it):.3f} A (cifras transpuestas; "
                              "V_g = 171,38 V, S = 1687,8 + j485,6 VA y cos φ = 0,961 sí cuadran)")
    # 13.51: i_g = 6∠−15° A; Z_L = 15,6 + j6,4, X₁ = j42,2 ∥ (R₂ = 6,235 + Z₂ = 14,84 − j5,6); k abierto
    net = (f"I1 0 g AC 6 -15\nR9 g m 15.6\nL9 m a {6.4 / w}\nL1 a 0 {42.2 / w}\nR2 a A 6.235\n"
           f"R3 A x 14.84\nC3 x 0 {1 / (5.6 * w)}\n")
    V, I = _sol(net, w)
    _cerca_rel(abs(V["a"]), "130.91", 2e-3)
    _cerca_rel(abs(I["L1"]), "3.106", 3e-3)
    _cerca_rel(abs(I["R2"]), "6", 2e-3)
    w_lect = (V["g"] * P(6, -15).conjugate()).real
    _cerca_rel(w_lect, "1319.9", 2e-3)
    _cerca_rel(math.cos(cmath.phase(V["g"]) - math.radians(-15)), "0.95", 1e-3)
    _cerca_rel(abs(V["g"]), "231.6", 2e-3)
    _casi(V["A"], "95.252", str(-5.836), 2e-3, 0.3)
    # d) k cerrado: Z_C = Z_th* entre A y B (la fuente de corriente abre la rama de Z_L)
    vth, zth, _ = _th(net, w, "A", "0")
    _cerca_rel(zth.real, "16.05", 3e-3)
    assert abs(zth.imag - 0.209) < 0.05, zth
    _cerca_rel(abs(vth) ** 2 / (4 * zth.real), "141.35", 3e-3)


# ===========================================================================
# Capítulo 15. Sistemas de distribución (21 problemas)
#
# Lo comprobable sin tablas del REBT: secciones por caída de tensión (momentos eléctricos), reparto de
# intensidades en anillo, intensidad de servicio, I_cc = S_cc/(√3·U), sección por cortocircuito
# S = I_cc·√t/k e I_arranque = 1,15·I. Los momentos y los repartos los calcula el MOTOR: la línea se
# modela como red resistiva (R = longitud, o longitud/sección) con fuentes de corriente = cargas, de
# modo que la caída en cada nudo es Σ carga·distancia y la corriente de cada tramo de anillo sale de
# las leyes de Kirchhoff (no de la fórmula de momentos del libro).
# Supuestos: γ_Cu = 56, γ_Al = 35 m/(Ω·mm²) (los del enunciado); k de cortocircuito (UNE-HD 60364-5-54):
# Al-XLPE 94, Cu-PVC 115, Cu-XLPE/EPR 143; serie normalizada de secciones IEC 60228.
# FUERA de la prueba (tablas ITC-BT-06/07/19 y catálogos): factores de corrección f_t, I admisibles de
# tabla, secciones por criterio térmico, calibres de interruptor, I magnética, poder de corte y tubos.
# ===========================================================================

for _k in range(1, 22):
    PENDIENTES.pop(f"15.{_k}")
TABLAS_ITC = {f"15.{i}": "criterio térmico (f_t, I de tabla, sección térmica) y sección adoptada" for i in range(1, 22)}
for _p in ("15.2", "15.3", "15.5", "15.18", "15.20"):
    TABLAS_ITC[_p] += "; tubos, calibre del interruptor, I magnética y poder de corte"
FUERA["15.4"] = ("enunciado y solución incoherentes: el enunciado dice cobre y la solución adopta "
                 "«3×95 Al/54,6 Alm»; con ningún γ del enunciado se reproduce S_AD = 63,13 mm² ni I = 180,72 A")
TABLAS_ITC.pop("15.4")

_SQ3 = math.sqrt(3)
_K_CC = {"Al-XLPE": 94, "Cu-PVC": 115, "Cu-EPR": 143}
_IEC = (1.5, 2.5, 4, 6, 10, 16, 25, 35, 50, 70, 95, 120, 150, 185, 240, 300, 400)


def _lineas(tramos, cargas, raiz="A"):
    """Red resistiva: tramos (a, b, R) y cargas {nudo: corriente/potencia}. Devuelve (momento en cada
    nudo = caída respecto a la raíz, corriente de cada tramo a→b)."""
    e = 10 ** 9
    net = f"V1 {raiz} 0 AC {e} 0\n"
    net += "".join(f"R{i} {a} {b} {r}\n" for i, (a, b, r) in enumerate(tramos, 1))
    net += "".join(f"I{i} {n} 0 AC {v} 0\n" for i, (n, v) in enumerate(cargas.items(), 1))
    V, I = _sol(net)
    m = {n: e - v.real for n, v in V.items() if n != "0"}
    it = {(a, b): I[f"R{i}"].real for i, (a, b, _) in enumerate(tramos, 1)}
    assert all(abs(v.imag) < 1e-6 * e for v in V.values())
    return m, it


def _icc(s_mva):
    return s_mva * 1e6 / (_SQ3 * 400)


def _scc(icc, t, mat):
    return icc * math.sqrt(t) / _K_CC[mat]


def _normalizada(s):
    return min(x for x in _IEC if x >= s - 1e-9)


def test_15_1_a_15_6_en_antena():
    u = 400
    # 15.1: Al (γ = 35), cos φ = 0,85; AB al 3 %, BD al 1,5 %
    m, _ = _lineas([("A", "a1", 50), ("a1", "B", 30), ("B", "b1", 40), ("b1", "D", 50), ("B", "C", 60)],
                   {"a1": 10e3, "B": 12e3, "b1": 8e3, "D": 16e3, "C": 20e3})
    _r(m["B"] / (35 * 0.03 * u * u), "29.64")
    _r((m["D"] - m["B"]) / (35 * 0.015 * u * u), "20.95")
    _r(66e3 / (_SQ3 * u * 0.85), "112")
    _r(24e3 / (_SQ3 * u * 0.85), "40.75")
    _r(_icc(3), "4330.1")
    _r(_scc(_icc(3), 0.3, "Al-XLPE"), "25.23")
    _r(_icc(2), "2886.7")
    _r(_scc(_icc(2), 0.1, "Al-XLPE"), "9.71")
    # 15.2: Cu (γ = 56), PVC, cos φ = 0,9; AB 1,5 %, BC 1 %, BD 1,5 %
    m, _ = _lineas([("A", "a1", 40), ("a1", "B", 20), ("B", "C", 40), ("B", "b1", 40), ("b1", "D", 30)],
                   {"a1": 18e3, "C": 18e3, "b1": 18e3, "D": 8e3})
    _r(m["B"] / (56 * 0.015 * u * u), "25")
    _r((m["C"] - m["B"]) / (56 * 0.01 * u * u), "8.04")
    _r((m["D"] - m["B"]) / (56 * 0.015 * u * u), "9.52")
    ir = [p / (_SQ3 * u * 0.9) for p in (62e3, 18e3, 26e3)]
    for i, of, arr in zip(ir, ("99.4", "28.9", "41.7"), ("114.3", "33.2", "47.9")):
        _r(i, of)
        _r(round(i, 1) * 1.15, arr)
    _no(_r, _icc(3), "44330")
    _r(_icc(3), "4330")
    _r(_icc(1), "1443")
    _r(_icc(2), "2887")
    _r(_scc(_icc(3), 0.3, "Cu-PVC"), "20.62")
    _r(_scc(_icc(1), 0.1, "Cu-PVC"), "3.96")
    _r(_scc(_icc(2), 0.2, "Cu-PVC"), "11.22")
    for s, of in ((0.8, "1155"), (0.2, "288"), (0.5, "721")):
        _r(_icc(s), of)
    DISCREPANCIAS["15.2"] = "I_cc,máx AB = 44 330 A: es 4330 A (3 MVA a 400 V), la que usa luego para S = 20,62 mm²"
    # 15.3: Cu, EPR, cos φ = 0,8 (G: 1); AD 0,5 %, DH 1 %, DF 1 %, DG 2 %
    m, _ = _lineas([("A", "B", 25), ("B", "C", 10), ("C", "D", 20), ("D", "H", 15), ("D", "G", 100),
                    ("D", "E", 30), ("E", "F", 15)],
                   {"B": 2e3, "C": 10e3, "H": 5e3, "G": 25e3, "E": 10e3, "F": 5.5e3})
    _r(m["D"] / (56 * 0.005 * u * u), "64.8")
    _r((m["H"] - m["D"]) / (56 * 0.01 * u * u), "0.84")
    sdf = (m["F"] - m["D"]) / (56 * 0.01 * u * u)
    _no(_r, sdf, "6.12")
    _r(sdf, "6.11")
    _r((m["G"] - m["D"]) / (56 * 0.02 * u * u), "13.9")
    i_ad = (32.5e3 / 0.8 + 25e3) / (_SQ3 * u)
    for i, of in ((i_ad, "94.7"), (5e3 / 0.8 / (_SQ3 * u), "9.02"), (15.5e3 / 0.8 / (_SQ3 * u), "28"),
                  (25e3 / (_SQ3 * u), "36.1")):
        _r(i, of)
    for s, t, ic, sc in ((5, 0.5, "7217", "35.7"), (0.5, 0.2, "722", "2.26"), (1.5, 0.1, "2165", "4.79"),
                         (3, 0.3, "4330", "16.59")):
        _r(_icc(s), ic)
        _r(_scc(_icc(s), t, "Cu-EPR"), sc)
    _no(_r, _icc(0.4), "578")
    DISCREPANCIAS["15.3"] = (f"S_DF = 6,12 mm²: Σ P·L = 547,5 kW·m da {sdf:.4f} mm²; I_cc,mín DF = 578 A: "
                             f"0,4 MVA a 400 V son {_icc(0.4):.1f} A")
    # 15.5: Al (γ = 35), 4 %; carga repartida 0,25 A/m en 200 m = 50 A en su punto medio
    p_i = lambda i, fp: _SQ3 * u * i * fp                          # noqa: E731
    m, _ = _lineas([("S", "A", 100), ("A", "B", 125), ("B", "C", 100), ("C", "D", 100), ("D", "d", 100)],
                   {"A": 40e3, "B": p_i(40, 0.7), "C": 25e3, "d": p_i(50, 0.9)}, raiz="S")
    _cerca_rel(m["d"] / (35 * 0.04 * u * u), "146.67", 2e-4)
    i_t = 40e3 / (_SQ3 * u * 0.85) + 40 + 25e3 / (_SQ3 * u * 0.95) + 50
    _r(i_t, "195.9")
    _r(_icc(8), "11547")
    _cerca_rel(_scc(_icc(8), 0.2, "Al-XLPE"), "54.935", 1e-4)
    _r(196 * 1.15, "225.4")
    _no(_r, _icc(1), "1444")
    DISCREPANCIAS["15.5"] = ("S_AD impreso «146,667,64» (ilegible): es 146,69 mm²; "
                             f"I_cc,mín = 1444 A: 1 MVA a 400 V son {_icc(1):.1f} A")
    # 15.6: Al, cos φ = 0,9; AB 3 %, BC 1,5 %, BD 2 %
    m, _ = _lineas([("A", "a1", 70), ("a1", "B", 40), ("B", "C", 120), ("B", "D", 50), ("D", "d", 100)],
                   {"a1": 15e3, "B": 20e3, "C": 30e3, "D": 12e3, "d": 24e3})
    _r(m["B"] / (35 * 0.03 * u * u), "62.56")
    _r((m["C"] - m["B"]) / (35 * 0.015 * u * u), "42.85")
    _r((m["D"] - m["B"]) / (35 * 0.02 * u * u), "16.07")             # tramo B–D hasta el nudo D
    for p, of in ((101e3, "162"), (30e3, "48.11"), (36e3, "57.74")):
        _r(p / (_SQ3 * u * 0.9), of)
    for s, t, ic, sc in ((5, 0.3, "7216.9", "42.05"), (3, 0.2, "4330.13", "20.60"), (2, 0.1, "2886.75", "9.71")):
        _r(_icc(s), ic)
        _r(_scc(_icc(s), t, "Al-XLPE"), sc)


def test_15_7_a_15_9_naves_en_corriente():
    k = lambda fp: _SQ3 * fp / 56                                    # noqa: E731  ΔU = √3·cos φ·Σ I·L/(γ·S)
    # 15.7: cos φ = 0,8; AB 1 %, AC 1,5 %, AD 2 %
    t = [("A", "p1", 30), ("p1", "q1", 10), ("q1", "q2", 10), ("p1", "p2", 20), ("p2", "B", 15), ("B", "X", 30),
         ("X", "R", 15), ("R", "r1", 5), ("r1", "r2", 5), ("r2", "r3", 5), ("R", "C", 10), ("C", "c1", 15),
         ("c1", "c2", 20), ("B", "b1", 25), ("b1", "b2", 15), ("b2", "d1", 10), ("d1", "D", 10), ("b2", "b3", 25)]
    c = {"q1": 15, "q2": 10, "p2": 10, "B": 15, "X": 15, "r1": 5, "r2": 5, "r3": 15, "C": 15, "c1": 15, "c2": 15,
         "b1": 10, "d1": 5, "D": 15, "b3": 20}
    m, it = _lineas(t, c)
    _r(m["B"] * k(0.8) / 4, "68.04")
    _r(m["C"] * k(0.8) / 6, "62.06")
    _r(m["D"] * k(0.8) / 8, "40.83")
    _r(it[("A", "p1")], "185")
    DISCREPANCIAS["15.7"] = "S_AD impreso «40,,083»: es 40,83 mm²"
    # 15.8: cos φ = 0,85; AB 1,5 %, AC 2,5 %, AD 4,5 % (B en lo alto del montante)
    t = [("A", "p1", 30), ("p1", "q1", 10), ("q1", "q2", 10), ("p1", "p2", 20), ("p2", "X0", 15), ("X0", "X", 30),
         ("X", "R", 15), ("R", "r1", 5), ("r1", "r2", 5), ("r2", "B", 5), ("R", "t1", 10), ("t1", "t2", 15),
         ("t2", "t3", 20), ("X0", "n1", 20), ("n1", "c1", 15), ("c1", "C", 15), ("n1", "n2", 25), ("n2", "n3", 15),
         ("n3", "d1", 10), ("d1", "d2", 10), ("d2", "n4", 80), ("n3", "e", 25), ("n4", "m1", 10), ("m1", "m2", 30),
         ("m2", "D", 20), ("n4", "f", 70)]
    c = {"q1": 15, "q2": 10, "p2": 10, "X0": 15, "X": 15, "r1": 5, "r2": 5, "B": 15, "t1": 15, "t2": 15, "t3": 15,
         "c1": 20, "C": 30, "n2": 10, "d1": 5, "d2": 15, "e": 20, "m1": 20, "m2": 20, "D": 20, "f": 20}
    m, it = _lineas(t, c)
    _r(m["B"] * k(0.85) / 6, "102")
    _r(m["C"] * k(0.85) / 10, "63.75")
    _r(m["D"] * k(0.85) / 18, "56.45")
    _r(it[("A", "p1")], "315")
    # 15.9: cos φ = 0,85; AB 1,5 %, BC 2,5 %, BD 3 %
    t = [("A", "p1", 20), ("p1", "q1", 10), ("q1", "q2", 10), ("p1", "p2", 50), ("p2", "B", 30), ("B", "X", 200),
         ("X", "R", 55), ("R", "r1", 5), ("r1", "C", 5), ("C", "r3", 5), ("R", "t1", 10), ("t1", "t2", 15),
         ("t2", "t3", 20), ("B", "n1", 80), ("n1", "c1", 15), ("c1", "c2", 15), ("n1", "n2", 25), ("n2", "n3", 75),
         ("n3", "d1", 10), ("d1", "d2", 10), ("d2", "n4", 80), ("n3", "e", 25), ("n4", "m1", 10), ("m1", "m2", 30),
         ("m2", "D", 20), ("n4", "f", 70)]
    c = {"q1": 15, "q2": 10, "p2": 10, "B": 15, "X": 15, "r1": 5, "C": 5, "r3": 15, "t1": 15, "t2": 15, "t3": 15,
         "c1": 20, "c2": 30, "n2": 10, "d1": 5, "d2": 15, "e": 20, "m1": 20, "m2": 20, "D": 20, "f": 20}
    m, it = _lineas(t, c)
    _r(m["B"] * k(0.85) / 6, "127.94")
    _r((m["C"] - m["B"]) * k(0.85) / 10, "55.41")
    _r((m["D"] - m["B"]) * k(0.85) / 12, "81.5")
    _r(it[("A", "p1")], "315")
    _r(it[("B", "X")], "85")
    _r(it[("B", "n1")], "180")


def test_15_10_y_15_11_aluminio_en_haz():
    # 15.10: 380 V, secciones por tramo; R = L/S y u % = Σ P·L/S /(γ·U²)
    t = [("A", "a1", 50 / 95), ("a1", "B", 100 / 95), ("B", "b1", 300 / 95), ("b1", "C", 100 / 95),
         ("C", "D", 300 / 35), ("B", "e1", 120 / 50), ("e1", "E", 300 / 50)]
    m, _ = _lineas(t, {n: 9.9e3 for n in ("a1", "b1", "C", "D", "e1", "E")})
    pct = {n: v / (35 * 380 ** 2) * 100 for n, v in m.items()}
    _r(pct["B"], "1.65")
    _r(pct["C"] - pct["B"], "2.27")
    _r(pct["D"] - pct["C"], "1.68")
    _r(pct["E"] - pct["B"], "2.12")
    _r(pct["D"], "5.6")
    # 15.11: 400 V, cos φ = 1; sección = la normalizada inmediatamente superior a la de caída de tensión
    t = [("A", "a1", 100), ("a1", "B", 20), ("B", "b1", 100), ("b1", "D", 60), ("D", "E", 300), ("D", "f1", 100),
         ("f1", "F", 100), ("B", "c1", 100), ("c1", "C", 250)]
    m, _ = _lineas(t, {"a1": 10.35e3, "b1": 20.7e3, "E": 10.35e3, "f1": 10.35e3, "F": 10.35e3, "c1": 10.35e3,
                       "C": 10.35e3})
    s = lambda a, b, pc: (m[b] - m.get(a, 0)) / (35 * pc / 100 * 400 ** 2)   # noqa: E731
    for (a, b, pc), of in (((None, "B", 2), 95), (("B", "D", 1.5), 95), (("B", "C", 2), 50),
                           (("D", "E", 1.5), 50), (("D", "F", 1.5), 50)):
        assert _normalizada(s(a, b, pc)) == of, (a, b, s(a, b, pc))


def _anillo(tramos, cargas, raiz="A"):
    """Anillo: reparto por Kirchhoff en la red resistiva (R ∝ longitud) y nudo de mínima tensión."""
    m, it = _lineas(tramos, cargas, raiz)
    nudo = max(m, key=lambda n: m[n])
    return m, it, nudo


def test_15_12_a_15_16_anillos():
    i_p = lambda p, fp: p / (_SQ3 * 400 * fp)                        # noqa: E731
    # 15.12: Cu, cos φ = 0,9, 3,5 % (14 V)
    c = {"B": i_p(15e3, .9), "C": i_p(10e3, .9), "D": i_p(25e3, .9), "E": i_p(20e3, .9)}
    m, it, nudo = _anillo([("A", "B", 100), ("B", "C", 125), ("C", "D", 75), ("D", "E", 150), ("E", "A", 100)], c)
    _r(it[("A", "B")], "53.22")
    _r(-it[("E", "A")], "59")
    _cerca_rel(sum(c.values()), "112.27", 2e-4)            # imprime 112,26 en el criterio térmico
    assert nudo == "D"
    s = m["D"] * _SQ3 * 0.9 / (56 * 14)
    _r(s, "19.78")
    _cerca_rel(s, "19.76", 2e-3)                                     # el mismo momento por el otro lado
    # 15.13: Al, cos φ = 0,8, 1 % (4 V) → normalizada 25 mm²
    c = {"B": 20, "C": 20, "D": 30, "E": i_p(6e3, .8)}
    m, it, nudo = _anillo([("A", "B", 20), ("B", "C", 40), ("C", "D", 20), ("D", "E", 30), ("E", "A", 50)], c)
    assert nudo == "D"
    assert _normalizada(m["D"] * _SQ3 * 0.8 / (35 * 4)) == 25
    # 15.14: Al, cos φ = 1, 1,5 % (6 V) → 25 mm²
    c = {"B": 20, "C": 30, "D": 20, "E": 25}
    m, it, nudo = _anillo([("A", "B", 10), ("B", "C", 40), ("C", "D", 10), ("D", "E", 20), ("E", "A", 50)], c)
    assert nudo == "D"
    assert _normalizada(m["D"] * _SQ3 / (35 * 6)) == 25
    # 15.15: Cu, cos φ = 0,8, 3 % (12 V)
    c = {"B": i_p(21e3, .8), "C": i_p(12e3, .8), "D": i_p(12e3, .8), "E": i_p(26e3, .8)}
    m, it, nudo = _anillo([("A", "B", 100), ("B", "C", 80), ("C", "D", 46), ("D", "E", 60), ("E", "A", 126)], c)
    assert nudo == "D"
    tot = sum(c.values())
    _no(_cerca_rel, tot, "126.3", 2e-3)
    s = m["D"] * _SQ3 * 0.8 / (56 * 12)
    DISCREPANCIAS["15.15"] = (f"71 kW a 400 V con cos φ = 0,8 son I_TOT = {tot:.2f} A (imprime 126,3), "
                              f"I_X = {it[('A', 'B')]:.2f} A (64,32), I_Y = {-it[('E', 'A')]:.2f} A (61,98) y "
                              f"S_AD = {s:.2f} mm² (18,06); el nudo de igual caída sí es D")
    # 15.16: Cu, cos φ = 0,85; anillo 3,5 % (14 V); E–E₀ con el 5 % total y el anillo de 240 mm²
    ee0 = [i_p(p, .85) for p in (10e3, 15e3, 10e3)]
    c = {"B": i_p(40e3, .85), "C": i_p(30e3, .85), "D": i_p(20e3, .85), "E": sum(ee0), "F": i_p(15e3, .85)}
    anillo = [("A", "B", 200), ("B", "C", 250), ("C", "D", 150), ("D", "E", 150), ("E", "F", 100), ("F", "A", 100)]
    m, it, nudo = _anillo(anillo, c)
    _r(it[("A", "B")], "108.14")
    _cerca_rel(-it[("F", "A")], "129.58", 1e-4)
    _r(sum(c.values()), "237.73")
    assert nudo == "C"
    _r(m["C"] * _SQ3 * 0.85 / (56 * 14), "59.49")
    du = 20 - m["E"] * _SQ3 * 0.85 / (56 * 240)
    _r(du, "17.44")
    mr, _ = _lineas([("E", "e1", 100), ("e1", "e2", 70), ("e2", "E0", 70)], dict(zip(("e1", "e2", "E0"), ee0)), "E")
    _r(mr["E0"] * _SQ3 * 0.85 / (56 * du), "15.23")
    _r(sum(ee0), "59.43")


def _caida_cos(tramos, cargas, cosenos, raiz="A"):
    """Momento Σ I·cos φ·L por un lado del anillo abierto (cargas con su propio cos φ)."""
    m, _ = _lineas(tramos, {n: i * cosenos[n] for n, i in cargas.items()}, raiz)
    return m


def test_15_17_a_15_21_anillos_con_cargas_mixtas():
    i_p = lambda p, fp: p / (_SQ3 * 400 * fp)                        # noqa: E731
    # 15.17: hexágono de 50 m desde O; 5 % (20 V); O–F alumbrado al 4,5 % (18 V)
    pa, pb = 50 * 736 / 0.9, 25 * 736 / 0.8
    car = {"A": (pa, .8), "B": (pb, .8), "C": (7.5e3, .8), "D": (25e3, .8), "E": (21.25e3, .85)}
    c = {n: i_p(p, f) for n, (p, f) in car.items()}
    hexa = [("O", "A", 50), ("A", "B", 50), ("B", "C", 50), ("C", "D", 50), ("D", "E", 50), ("E", "O", 50)]
    m, it, nudo = _anillo(hexa, c, "O")
    _r(it[("O", "A")], "117")
    _r(-it[("E", "O")], "93")
    _r(sum(c.values()), "210")
    assert nudo == "C"
    ix_c = it[("B", "C")]                                            # parte de C servida por el lado X
    cos = {n: f for n, (_, f) in car.items()}
    mx = _caida_cos([("O", "A", 50), ("A", "B", 50), ("B", "C", 50)], {"A": c["A"], "B": c["B"], "C": ix_c}, cos, "O")
    my = _caida_cos([("O", "E", 50), ("E", "D", 50), ("D", "C", 50)], {"E": c["E"], "D": c["D"], "C": c["C"] - ix_c},
                    cos, "O")
    sx, sy = mx["C"] * _SQ3 / (56 * 20), my["C"] * _SQ3 / (56 * 20)
    _cerca_rel(sy, "10.1", 1e-2)
    _no(_cerca_rel, sx, "10.1", 5e-3)
    f = i_p(20e3, .9)
    _r(f, "32.1")
    _r(f * 50 * _SQ3 * 0.9 / (56 * 18), "2.48")
    pt = sum(p for p, _ in car.values()) + 20e3
    qt = sum(p * math.tan(math.acos(fp)) for p, fp in list(car.values()) + [(20e3, .9)])
    _r(pt, "137639")
    _cerca_rel(qt, "95148", 1e-4)
    _fasor(complex(pt, qt), "167325", "34.6")
    DISCREPANCIAS["15.17"] = (f"a) S_OC = 10,1 mm² por ambos lados: con el cos φ de cada carga es {sx:.2f} (lado X) y "
                              f"{sy:.2f} mm² (lado Y); c) el enunciado pide simultaneidad 0,8 pero S = 167 325 VA es "
                              f"la suma sin aplicarla (con 0,8 serían {0.8 * abs(complex(pt, qt)):.0f} VA)")
    # 15.18: anillo de 1600 m desde O; 3,5 % (14 V); E alimenta F y G (E–G 20 + 20 m)
    car = {"A": (34 * 736 / 0.82, .8), "B": (54.4 * 736 / 0.902, .8), "C": (27.7e3, .8), "D": (16.7e3, .83)}
    c = {n: i_p(p, f) for n, (p, f) in car.items()}
    ief, ieg = i_p(21.25e3, .85), i_p(30e3, .85)
    c["E"] = ief + ieg
    anillo = [("O", "A", 300), ("A", "B", 300), ("B", "C", 200), ("C", "D", 200), ("D", "E", 300), ("E", "O", 300)]
    m, it, nudo = _anillo(anillo, c, "O")
    _r(c["E"], "87.02")
    _r(it[("O", "A")], "146.9")
    _r(-it[("E", "O")], "154.2")
    _r(sum(c.values()), "301.1")
    assert nudo == "C"
    cos = {**{n: f for n, (_, f) in car.items()}, "E": .85}
    ix_c = it[("B", "C")]
    mx = _caida_cos(anillo[:3], {"A": c["A"], "B": c["B"], "C": ix_c}, cos, "O")
    my = _caida_cos([("O", "E", 300), ("E", "D", 300), ("D", "C", 200)],
                    {"E": c["E"], "D": c["D"], "C": c["C"] - ix_c}, cos, "O")
    _cerca_rel(mx["C"] * _SQ3 / (56 * 14), "130.76", 1e-3)
    _cerca_rel(my["C"] * _SQ3 / (56 * 14), "134.88", 1e-3)
    _r(_icc(10), "14434")
    _r(_scc(_icc(10), 0.5, "Cu-PVC"), "89")
    _r(301 * 1.15, "346")
    _r(_icc(2), "2887")
    s_eg = _scc(_icc(2), 0.3, "Cu-PVC")
    _no(_cerca_rel, s_eg, "43.47", 1e-2)
    _no(_r, _icc(0.1), "1444")
    DISCREPANCIAS["15.18"] = (f"S_cc,EG = 43,47 mm²: 2887 A·√0,3 s/115 = {s_eg:.2f} mm²; I_cc,máx OM = 1444 A: "
                              f"0,1 MVA a 400 V son {_icc(0.1):.1f} A (1444 A corresponde a 1 MVA); el enunciado "
                              "omite los dos consumos de E (son F y G: 87,02 A)")
    # 15.19: corrientes dadas, cos φ = 0,85; anillo 3,5 %; E–E₀ con el 5 % y anillo de 300 mm²
    c = {"B": 60, "C": 50, "D": 70, "E": 30, "F": 20, "G": 15}
    anillo = [("A", "B", 150), ("B", "C", 150), ("C", "D", 150), ("D", "E", 150), ("E", "F", 150), ("F", "G", 150),
              ("G", "A", 150)]
    m, it, nudo = _anillo(anillo, c)
    _r(it[("A", "B")], "147.86")
    _r(-it[("G", "A")], "97.14")
    assert nudo == "D"
    _r(m["D"] * _SQ3 * 0.85 / (56 * 14), "77.06")
    du = 20 - m["E"] * _SQ3 * 0.85 / (56 * 300)
    _r(du, "16.826")
    mr, _ = _lineas([("E", "e1", 70), ("e1", "e2", 150), ("e2", "e3", 30), ("e3", "E0", 30)],
                    {"e1": 10, "e2": 5, "e3": 5, "E0": 10}, "E")
    _r(mr["E0"] * _SQ3 * 0.85 / (56 * du), "9.14")
    # 15.20: corrientes con cos φ propio; anillo 3 % (12 V); F–F₀ con el 5 %
    car = {"B": (25, .8), "C": (15, .7), "D": (30, .6), "E": (30, .8), "G": (25, .6), "H": (20, .7)}
    ff0 = {"f1": (20, .6), "f2": (10, .9), "F0": (15, .8)}
    c = {n: i for n, (i, _) in car.items()}
    c["F"] = sum(i for i, _ in ff0.values())
    anillo = [("A", "B", 100), ("B", "C", 50), ("C", "D", 100), ("D", "E", 100), ("E", "F", 100), ("F", "G", 50),
              ("G", "H", 50), ("H", "A", 100)]
    m, it, nudo = _anillo(anillo, c)
    _r(it[("A", "B")], "87.7")
    _r(-it[("H", "A")], "102.3")
    assert nudo == "E"
    ix_e = it[("D", "E")]
    cos = {n: f for n, (_, f) in car.items()}
    cos["F"] = sum(i * f for i, f in ff0.values()) / c["F"]
    mx = _caida_cos(anillo[:4], {"B": c["B"], "C": c["C"], "D": c["D"], "E": ix_e}, cos)
    ylado = [("A", "H", 100), ("H", "G", 50), ("G", "F", 50), ("F", "E", 100)]
    my = _caida_cos(ylado, {"H": c["H"], "G": c["G"], "F": c["F"], "E": c["E"] - ix_e}, cos)
    _r(mx["E"] * _SQ3 / (56 * 12), "33.58")
    _cerca_rel(my["E"] * _SQ3 / (56 * 12), "34.02", 5e-4)
    du = 20 - my["F"] * _SQ3 / (56 * 400)
    _r(du, "19.05")
    mr = _caida_cos([("F", "f1", 50), ("f1", "f2", 25), ("f2", "F0", 100)], {n: i for n, (i, _) in ff0.items()},
                    {n: f for n, (_, f) in ff0.items()}, "F")
    _r(mr["F0"] * _SQ3 / (56 * du), "5.47")
    _r(_icc(5), "7217")
    _r(_scc(_icc(5), 0.4, "Cu-EPR"), "32")
    _r(_icc(1), "1443")
    s_ff = _scc(_icc(1), 0.1, "Cu-EPR")
    _no(_r, s_ff, "4.51")
    for s, of in ((0.8, "1154"), (0.2, "289")):
        _r(_icc(s), of)
    _r(190 * 1.15, "218.5")
    _r(45 * 1.15, "51.75")
    DISCREPANCIAS["15.20"] = (f"S_cc,FF₀ = 4,51 mm²: con t = 0,1 s es {s_ff:.2f} mm² (4,51 corresponde a t = 0,2 s)")
    # 15.21: anillo de 340 m, Cu-EPR, cos φ = 0,7, 2 % (8 V); I_cc = 6000 A, k = 143
    c = {"B": i_p(16e3, .7), "C": 51.55, "D": i_p(10e3, .7), "E": i_p(35e3, .7)}
    anillo = [("A", "B", 50), ("B", "C", 125), ("C", "D", 35), ("D", "E", 60), ("E", "A", 70)]
    m, it, nudo = _anillo(anillo, c)
    assert nudo == "C"
    s = m["C"] * _SQ3 * 0.7 / (56 * 8)
    _no(_cerca_rel, s, "33", 2e-2)
    assert _normalizada(s) == 25
    _r((143 * 35 / 6000) ** 2, "0.7")
    assert sum(r for _, _, r in anillo) == 340
    _r(340 * 170, "57800")
    _r(340 * 4 * 50, "68000")
    DISCREPANCIAS["15.21"] = (f"a) «33 mm²»: con γ = 56 y U = 400 V el anillo da {s:.2f} mm² (normalizada 25); b) y c) "
                              "usan 35 mm² (t = (143·35/6000)² = 0,70 s) y comparan el tripolar de 35 con el "
                              "unipolar de 25 mm²")


def test_15_partes_fuera_registradas():
    """Cada problema del cap. 15 con prueba declara las partes que dependen de tablas y quedan sin probar."""
    assert set(TABLAS_ITC) == {f"15.{i}" for i in range(1, 22)} - {"15.4"}
    assert "15.4" in FUERA
