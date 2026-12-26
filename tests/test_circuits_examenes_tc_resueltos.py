# SPDX-License-Identifier: MIT
# datos: local-only (§19.1, D17): transcripción de examen; no se distribuye
"""Exámenes resueltos de Teoria de Circuits / Anàlisi de Circuits (ETSETB) como oráculos.

Material aportado por el usuario el 2026-11-01 (no está en el repositorio; se cita
por SHA-256 —16 primeras cifras— y se transcriben los datos):

====================  ================  ===========================================
examen                SHA-256           qué trae
====================  ================  ===========================================
Final 12-13           af620d21d14d769d  enunciado + P1–P5 resueltos
Reavaluació 13        cd2fbbf4fcb20a4c  enunciado + P1–P5 resueltos
Final 13-14           b5e54bece834e3fe  enunciado + P1–P5 resueltos
Final 14-15           2154ce005974c4df  P3–P5 resueltos (P1–P2 sin resolución)
Final 16-17           49cd883019e9ce59  enunciado + P3–P5 resueltos (P1–P2 no)
Reavaluació 17        8b8209a53ad10a2e  P3–P4 resueltos
Final 17-18           de500fff62d80eda  P5–P6 resueltos
Reavaluació 18        7f8489eb17430c9f  P3–P5 resueltos
Final 18-19           41a87d0e185d1848  P4–P6 resueltos (EXTRA, máquina de estados: fuera)
Final 19-20           c74fb1ba655b397d  P3 sin resolución; P4–P6 resueltos
Reavaluació 19        e1b336cd7210e2e5  P5–P7 resueltos
Reavaluació 20        757e68e2eb7fc7f7  P4–P6 resueltos
Reavaluació 24 (AC)   9ddf3ed66c86118c  Anàlisi de Circuits 5/7/2024: P1–P5 (P2 c, d no)
====================  ================  ===========================================

Motor (regla 11 revisada el 2026-11-29: el motor resuelve, la prueba solo transcribe y compara;
lo que la prueba aún hace se nombra en ``PARCIALES``; las comprobaciones independientes que no son la
comparación oficial van en pruebas ``*_oraculo``; ``oficial(...)`` marca la expresión impresa y
``enunciado(...)`` un dato que el enunciado da en forma literal). Ninguno usa las fórmulas de la
resolución:

* ``H(s)`` con op-amp ideal o dependientes: el **MNA simbólico** (``transferencia_mna``,
  regla de Cramer sobre polinomios, con su segundo camino exacto en ``s`` real). La
  fórmula oficial se evalúa en racionales y tiene que dar **exactamente** lo mismo.
* ``V(s)`` con condiciones iniciales y ecuaciones de estado: el **Laplace exacto**
  (``tension_en_s``: la c.i. como fuente, Gauss sobre funciones racionales) —
  igualdad de razones normalizadas, no muestreo— y ``condiciones_previas`` para ``t<0``.
* RPS y potencias: ``solve_fasorial`` (MNA complejo con balance de Tellegen).
* Transitorios con diodo: ``solve_transitorio`` / ``solve_con_diodos``.
* Fourier: ``calc_fourier_filtro``; antitransformadas: ``laplace.fracciones_parciales``.
* Ecuaciones de estado: ``ecuaciones_estado.ecuaciones_de_estado`` (matrices A, B, C, D del
  circuito, contrastadas con Laplace) y ``transferencia``; régimen previo de varios almacenadores:
  ``transitorio_orden_n.permanente_de_todos``; Bode de una H dada en raíces:
  ``bode.forma_de_raices`` (el motor normaliza a la forma de Bode).

Cuando la resolución aproxima, trunca o se equivoca, el test lo nombra y lo acota
(``DISCREPANCIAS``). Lo que solo es cualitativo (formas generales, clasificaciones de
respuestas libres) o no tiene resolución queda en ``FUERA``, con el motivo.
"""

from __future__ import annotations

import math
import random
from decimal import Decimal
from fractions import Fraction as F

import pytest

from academic_core.domain.circuits.circuit import Component
from academic_core.domain.circuits.circuits import laplace as LP
from academic_core.domain.circuits.circuits import mna_simbolico as MS
from academic_core.domain.circuits.circuits import simbolico as SB
from academic_core.domain.circuits.circuits import spice as SP
from academic_core.domain.circuits.circuits.fasores import solve_fasorial
from academic_core.domain.circuits.circuits.laplace_circuito import (
    Racional, tension_en_s,
)
from academic_core.domain.circuits.circuits.pasos import Traza
from academic_core.domain.circuits.circuits.tramos import ModeloDiodo, solve_piecewise
from academic_core.domain.circuits.units import parse_quantity as q_
from academic_core.domain.circuits.circuits.transitorio import (
    EstadoInicial, Tramo, solve_con_diodos, solve_transitorio,
)

m = F(1, 1000)
k = 1000
PI = Decimal("3.1415926535897932384626433832795028841971693993751")

DISCREPANCIAS = {
    "F1213-P1": "aproxima 1/ωC≈5 Ω y ωL≈10 Ω: da 44,7 mV∠−26,6°; exacto 44,58 mV∠−26,93°",
    "R13-P1": "aproxima 1/ωC≈2,5 y ωL≈20: |I| = 1/18 A (exacto 1/18,31); V_L 1,1∠16° sí cuadra",
    "R13-P2": "V_C(s) escribe i_L(0)·C donde va i_L(0)/C (error dimensional)",
    "F1314-P2": "v_C(t1) = 5(1−e⁻¹) = 3,16 V: la resolución escribe 3,1 (trunca)",
    "F1314-P3": "V_O en los estados ON y zener omite el +V_A de la pila en serie con R3",
    "F1617-P3": "K = 4·10⁵·π = 1,2566·10⁶: la resolución escribe 1,25·10⁶ (trunca)",
    "F1617-P5": "el enunciado da R = 10 Ω y la resolución usa 100 Ω; ω0(1 pF) = 3,162·10⁷ "
                "y escribe 31,4·10⁶ (redondea f a 5 MHz); el 5.º armónico sale con +π/2 "
                "(H(j5ω0) ≈ −0,005j: es −π/2); 8,1·10⁻⁴ sale de |H| redondeados (exacto 8,06)",
    "R17-P4": "I, S y V_out con el I truncado a 0,033: S = 16,6 mW (exacto 16,68) y "
              "|V_out| = 3,32·10⁻⁴ (exacto 3,332·10⁻⁴)",
    "F1718-P5": "«si K ≫ 1 inestable»: el umbral exacto es K = 3 (iguales R y C); el caso "
                "R4/R3 ≪ 1 lo resuelve como «K ≪ 1» (polos (−3 ± √5)/2RC), pero K = 1 + R4/R3 "
                "→ 1: polo doble en −1/RC",
    "R18-P3": "los armónicos de la cuadrada salen corridos un índice (2/3π en ω0, 2/5π "
              "en 3ω0…: son 2/π, 2/3π, 2/5π); |H| leídos de la gráfica",
    "F1819-P4": "forma general con ceros (a2s²+a1s+a0): el circuito no tiene ceros finitos",
    "F1920-P4": "forma general (Ks+ω0²)/…: el Sallen-Key paso bajo tiene K = 0",
    "R19-P7": "X(s) con −(ms+b)x(0)/D y −m·ẋ(0)/D: los dos términos van con +",
    "R20-P5": "transcripción ambigua «1000s²»: solo K = 1000² = 10⁶ da los 0 dB de la gráfica",
    "R20-P6": "B = −(0, 1/m)ᵀ: el signo correcto es +",
    "R24-P1": "t1 = t0 + τ1·ln(5/1,3) = t0 + 26,94 ms; la resolución escribe 5,24 ms "
              "(= τ1·ln 1,3, truncado)",
}

#: 2026-11-29 (regla 11 revisada): lo que la prueba aún hace por su cuenta (no cuenta como resuelto).
PARCIALES = {
    "F1415-P5": "½·V_out·I_out* lo calcula la prueba con las tensiones del motor",
    "F1617-P3": "K = 4·10⁵·π lo calcula la prueba (no hay calculadora de diseño de esa banda)",
    "F1617-P5": "ω0, la sintonía y los coeficientes de H del análisis de Fourier los calcula la prueba",
    "R17-P3": "polos (2 ∓ √3)/RC y −11,4 dB calculados de la expresión oficial",
    "R17-P4": "R_eq = |Z|·cos φ con la corriente del motor",
    "R18-P3": "K, ζ y el pico son fórmulas de la prueba; la H de Fourier sale de esa lectura",
    "R19-P7": "la analogía masa–muelle ↔ RLC la elige la prueba",
    "R20-P6": "la analogía y las matrices oficiales las escribe la prueba",
    "R24-P2": "circuito ya en pequeña señal (R_A, R_B a masa)",
}

FUERA = {
    "F1415-P1/P2": "sin resolución en el PDF (solo la figura de P2)",
    "F1617-P1/P2": "sin resolución en el PDF",
    "F1718-P6": "conceptual (los valores propios de A son los polos): sin números",
    "F1819-P4b, F1920-P4b, R20-P4b": "clasificación cualitativa de respuestas libres/forzadas",
    "F1819-EXTRA": "máquina de estados (Diseño Digital), marcada «NO»",
    "F1920-P3": "enunciado sin resolución en el PDF",
    "R20-P4a": "solo forma general; la figura no deja leer la topología sin ambigüedad",
    "R24-P2c/d": "la resolución remite a «examen final»: no hay valores oficiales",
}


# ---------------------------------------------------------------------------
# Utilidades
# ---------------------------------------------------------------------------

def red(cuerpo: str, opamps=()):
    """SPICE (+ op-amps ideales ``(ref, +, −, o)``, que SPICE no tiene)."""
    c, _ = SP.parse_spice("tc\n" + cuerpo + ".model DF D\n.end\n")
    for ref, p, n, o in opamps:
        c.add(Component(ref, "O", None, {"+": p, "-": n, "o": o}))
    return c


def _h(circuito, simbolos, entrada="in", salida="out"):
    r = MS.transferencia_mna(circuito, entrada, salida, "0", simbolos)
    assert r is not None and r.estado == "SOLVED", r and r.linea()
    assert "coincide" in r.comprobacion, r.comprobacion
    return r.expresion


def _misma_num(plantilla, opamps, oficial, n=4, semilla=11):
    """Más de 8 incógnitas (tope del MNA simbólico): MNA en ``s`` real a 50 cifras
    (``MnaS``, otra eliminación) con valores sembrados de decimal exacto."""
    from academic_core.domain.circuits.circuits.filtros_mna_s import MnaS
    from academic_core.domain.circuits.math.decimal_complex import DecimalComplex
    import re
    nombres = sorted(set(re.findall(r"\{(\w+)\}", plantilla)))
    rnd = random.Random(semilla)
    for _ in range(n):
        v = {x: F(rnd.randint(1, 40), rnd.choice((1, 2, 4, 5, 8, 10))) for x in nombres}
        mna = MnaS(red(plantilla.format(**{x: _dec(y) for x, y in v.items()}), opamps))
        for s in (F(1, 4), F(3), F(25, 2)):
            out = mna.resuelve(DecimalComplex(_dec(s), Decimal(0)),
                               {"V1": DecimalComplex(Decimal(1), Decimal(0))})["out"]
            assert abs(out.im) < Decimal("1e-40")
            _cerca(F(out.re), oficial(**v, s=s), rel=F(1, 10 ** 25))   # valores a 28 cifras


def _misma(expr, oficial, nombres, n=5, semilla=7):
    """Igualdad exacta en ``n`` puntos racionales sembrados (símbolos y ``s``)."""
    rnd = random.Random(semilla)
    for _ in range(n):
        v = {x: F(rnd.randint(1, 40), rnd.randint(1, 9)) for x in nombres}
        v["s"] = F(rnd.randint(1, 60), rnd.randint(1, 7))
        assert SB.evalua(expr, v) == oficial(**v), v


def _distinta(expr, oficial, nombres):
    with pytest.raises(AssertionError):
        _misma(expr, oficial, nombres)


def _rac(num, den) -> Racional:
    return Racional.de(num, den)


def _ev(p, x):
    r = F(0)
    for c in p:
        r = r * x + c
    return r


def _evr(rac: Racional, s) -> F:
    return _ev(rac.num, F(s)) / _ev(rac.den, F(s))


def _redondeo(valor, oficial: str) -> None:
    d = len(oficial.split(".")[1]) if "." in oficial else 0
    assert abs(F(valor) - F(oficial)) <= F(1, 2 * 10 ** d), \
        f"motor {float(valor)} frente a oficial {oficial}"


def _trunca(valor, oficial: str) -> None:
    d = len(oficial.split(".")[1]) if "." in oficial else 0
    assert math.trunc(F(valor) * 10 ** d) / F(10 ** d) == F(oficial), \
        f"motor {float(valor)} truncado no da {oficial}"


def _cerca(a, b, rel=F(1, 10 ** 20)):
    a, b = F(a), F(b)
    assert abs(a - b) <= rel * max(abs(b), F(1, 10 ** 30)), (float(a), float(b))


def _grados(rad) -> F:
    return F(Decimal(rad) * 180 / PI)


def _ss(A, B, C, D, s):
    """C·(sI − A)⁻¹·B + D para 2×2 en fracciones (y el vector de estado)."""
    a, b = s - A[0][0], -A[0][1]
    c, d = -A[1][0], s - A[1][1]
    det = a * d - b * c
    x1 = (d * B[0] - b * B[1]) / det
    x2 = (-c * B[0] + a * B[1]) / det
    return C[0] * x1 + C[1] * x2 + D, (x1, x2)


def _antitransforma(num, den, t) -> Decimal:
    assert len(num) < len(den)                                      # propia: sin δ
    terminos, _ = LP.fracciones_parciales(num, den)
    return sum((tm.evalua(F(t)) for tm in terminos), Decimal(0))


def _previo(cuerpo, nudo_c):
    """(v_C(0⁻), i_L(0⁻)) del régimen permanente: C abierto, L = fuente de 0 V ``V8``."""
    from academic_core.domain.circuits.circuits.solver import resolver_dc
    sol = resolver_dc(red(cuerpo)).solucion
    return F(sol.tensiones[nudo_c]), F(sol.corrientes["V8"])


def _dec(x) -> Decimal:
    x = F(x)
    return Decimal(x.numerator) / Decimal(x.denominator)


# ---------------------------------------------------------------------------
# Final 12-13
# ---------------------------------------------------------------------------

def test_f1213_p1_fasorial_con_y_sin_la_aproximacion():
    # I(t) = 10 mA·cos(2π·100 t) sobre 5 Ω ∥ 320 µF ∥ 16 mH.
    r = solve_fasorial(red("I1 0 a AC 10m\nR1 a 0 5\nC1 a 0 320u\nL1 a 0 16m\n"), "100 Hz")
    assert r.sello.veredicto == "verificado"
    v, fv = r.tensiones["a"]
    _redondeo(F(v) * 1000, "44.58")
    _redondeo(_grados(fv), "-26.93")
    ic, fic = r.corrientes["C1"]
    _redondeo(F(ic) * 1000, "8.96")
    with pytest.raises(AssertionError):
        _redondeo(F(v) * 1000, "44.7")                              # DISCREPANCIAS F1213-P1


def test_f1213_p2_vc_de_s_con_condiciones_iniciales():
    from academic_core.domain.circuits.circuits.transitorio_orden_n import permanente_de_todos
    Is, R1, R2, C, L = 3, 2, 1, F(1, 2), F(1, 4)
    previo = red(f"I1 0 a DC {Is}\nR1 a 0 {R1}\nC1 a 0 0.5\nR2 a m {R2}\nL1 m 0 0.25\n")
    ini = permanente_de_todos(previo, Traza())                       # el motor: C abierto, L en corto
    vc0, il0 = ini["C1"], ini["L1"]
    assert vc0 == oficial(F(Is * R1 * R2, R1 + R2)) and il0 == oficial(F(Is * R1, R1 + R2))
    despues = red(f"C1 a 0 0.5\nR2 a m {R2}\nL1 m 0 0.25\n")
    vs = tension_en_s(despues, "a", {"C1": vc0, "L1": il0})
    # Oficial: V_C(s) = ((C·R2 + C·L·s)·v_C(0) − L·i_L(0)) / (C·L·s² + R2·C·s + 1)
    assert vs == oficial(_rac([C * L * vc0, C * R2 * vc0 - L * il0], [C * L, R2 * C, 1]))


def test_f1213_p3_transferencia_y_k_oscilador():
    # La F se monta en el convenio canónico (inyecta β·I_B hacia «+» = V_x): al leer SPICE,
    # `F1 0 x V2 β` se guarda con la ganancia NEGADA y un símbolo puesto ahí valdría −β.
    c = red("V1 in 0 1\nR1 in p 1k\nC1 p q 1u\nV2 q x 0\nC2 x 0 1u\nR2 x 0 1k\n")
    c.add(Component("F1", "F", q_("2"), {"+": "x", "-": "0"}, {"control_ref": "V2"}))
    h = _h(c, {"R1": "R", "R2": "R", "C1": "C", "C2": "C", "F1": "K"}, salida="x")

    def oficial_h(R, C, K, s):
        a = R * C * s
        return (1 + K) * a / (a * a + (3 + K) * a + 1)
    _misma(h, oficial_h, ("R", "C", "K"))


def test_f1213_p4_bode_asintotico_20_db():
    from academic_core.domain.circuits.circuits.bode import forma_de_raices, magnitud_asintotica
    h = forma_de_raices(10 ** 4, ceros=(-10,), polos=(0, -1000))     # enunciado: 10⁴(s+10)/(s(s+10³))
    for w in (20, 100, 500):
        _redondeo(magnitud_asintotica(h, F(w)), "20")
    _redondeo(magnitud_asintotica(h, F(10000)), "0")                # −20 dB/dec tras 10³


def _red_estado(I="1", R1="1", L="1", R2="1", C="1"):
    return red(f"I1 0 a DC {I}\nR1 a 0 {R1}\nL1 a b {L}\nR2 b 0 {R2}\nC1 b 0 {C}\n")


@pytest.mark.parametrize("R1, L, R2, C", [(1, 1, 1, 1), (2, F(1, 2), 3, F(1, 5))])
def test_f1213_p5_y_f1819_p6_ecuaciones_de_estado(R1, L, R2, C):
    from academic_core.domain.circuits.circuits.ecuaciones_estado import ecuaciones_de_estado, transferencia
    R1, L, R2, C = map(F, (R1, L, R2, C))
    c = _con_i(red(f"R1 a 0 {_dec(R1)}\nL1 a b {_dec(L)}\nR2 b 0 {_dec(R2)}\nC1 b 0 {_dec(C)}\n"), "I1", "a")
    e = ecuaciones_de_estado(c, ["I1"], [("V", "a"), ("I", "L1")], estados=["L1", "C1"])  # (i_L, v_C)
    assert e.A == oficial(((-R1 / L, -1 / L), (1 / C, -1 / (R2 * C))))
    assert e.B == oficial(((R1 / L,), (F(0),)))
    assert e.C[0] == oficial((-R1, F(0))) and e.D[0] == oficial((R1,))   # F18-19: V_out = R1(I − i_L)
    if R1 == L == R2 == C == 1:
        num, den = transferencia(e, 0, 1)                            # I_L/I del motor
        assert (num, den) == oficial(((1, 1), (1, 2, 2)))            # oficial: (s+1)/(s²+2s+2)
        for t in (F(1, 2), F(2), F(5)):
            _cerca(_antitransforma(num, den, t),
                   oficial(F(Decimal(-float(t)).exp() * Decimal(math.cos(float(t))))), rel=F(1, 10 ** 14))


# ---------------------------------------------------------------------------
# Reavaluació 13
# ---------------------------------------------------------------------------

def test_r13_p1_fasorial():
    r = solve_fasorial(red("V1 a 0 AC 1\nR1 a b 5\nC1 b c 320u\nL1 c 0 16m\n"), "200 Hz")
    i, fi = r.corrientes["L1"]
    vl, fvl = r.tensiones["c"]
    _redondeo(F(i), "0.0546")
    _redondeo(_grados(fi), "-74.2")
    _redondeo(F(vl), "1.1")
    _redondeo(_grados(fvl), "16")
    assert F(i) != pytest.approx(F(1, 18), abs=float(F(1, 2000)))           # DISCREPANCIAS R13-P1: oficial 1/18


def test_r13_p2_vc_de_s_y_el_error_dimensional():
    from academic_core.domain.circuits.circuits.transitorio_orden_n import permanente_de_todos
    VF, R1, R2, L, C = 4, 1, 1, F(1, 2), F(1, 4)
    ini = permanente_de_todos(red(f"V1 f 0 DC {VF}\nR1 f t {R1}\nL1 t a 0.5\nR2 a 0 {R2}\nC1 a 0 0.25\n"), Traza())
    vc0, il0 = ini["C1"], ini["L1"]
    assert vc0 == oficial(F(R2 * VF, R1 + R2)) and il0 == oficial(F(VF, R1 + R2))
    vs = tension_en_s(red(f"L1 0 a 0.5\nC1 a 0 {_dec(C)}\nR2 a 0 {R2}\n"), "a",
                      {"C1": vc0, "L1": il0})
    den = oficial([1, 1 / (R2 * C), 1 / (L * C)])
    assert vs == oficial(_rac([vc0, il0 / C], den))                  # i_L(0)/C
    assert vs != oficial(_rac([vc0, il0 * C], den))                  # DISCREPANCIAS R13-P2


def test_r13_p3_transferencia_vb_if_y_k3():
    """Se pide V_B/I_F con la entrada en corriente: el motor resuelve con I_F = 1 (impulso) y da
    V_B(s); la oficial es R(a+1)/(a² + (3 − K)a + 1) con a = RCs."""
    for K in ("3", "1", "-2"):
        c = _con_i(red(f"C1 b 0 1u\nR1 b 0 1k\nE1 b x b 0 {K}\nC2 x y 1u\nR2 y 0 1k\n"), "I1", "b")
        R, C, Kf = F(1000), F(1, 10 ** 6), F(K)
        assert tension_en_s(c, "b", None, escalon=False) == \
            oficial(_rac([R * R * C, R], [R * R * C * C, (3 - Kf) * R * C, 1]))


def test_r13_p4_bode_asintotico_40_db():
    from academic_core.domain.circuits.circuits.bode import forma_de_raices, magnitud_asintotica
    h = forma_de_raices(10 ** 8, ceros=(0,), polos=(-10, -1000, -1000))   # enunciado: 10⁸s/((s+10)(s+10³)²)
    _redondeo(magnitud_asintotica(h, F(100)), "40")


def test_r13_p5_ecuaciones_de_estado_y_respuesta_impulsional():
    from academic_core.domain.circuits.circuits.ecuaciones_estado import ecuaciones_de_estado
    for R1, R2, L, C in ((1, 1, 1, 1), (2, 3, F(1, 2), F(1, 5))):
        R1, R2, L, C = map(F, (R1, R2, L, C))
        c = red(f"V1 i 0 DC 1\nR1 i a {_dec(R1)}\nL1 a 0 {_dec(L)}\nR2 a b {_dec(R2)}\n"
                f"C1 b 0 {_dec(C)}\n")
        e = ecuaciones_de_estado(c, ["V1"], [("V", "b")], estados=["C1", "L1"])          # (v_C, i_L)
        S = oficial(R1 + R2)
        assert e.A == oficial(((-1 / (C * S), -R1 / (S * C)), (R1 / (S * L), -R1 * R2 / (S * L))))
        assert e.B == oficial(((1 / (C * S),), (R2 / (S * L),)))
    # Unidades: V_C/V = (s/2)/(s² + s + ½) → h = ½e^(−t/2)(cos(t/2) − sin(t/2))
    c1 = red("V1 i 0 DC 1\nR1 i a 1\nL1 a 0 1\nR2 a b 1\nC1 b 0 1\n")
    vb = tension_en_s(c1, "b", None, escalon=False)
    assert vb == oficial(_rac([F(1, 2), 0], [1, 1, F(1, 2)]))
    for t in (F(1), F(3)):
        _cerca(_antitransforma(vb.num, vb.den, t),
               oficial(F(math.exp(-float(t) / 2) * (math.cos(float(t) / 2) - math.sin(float(t) / 2)) / 2)),
               rel=F(1, 10 ** 13))


# ---------------------------------------------------------------------------
# Final 13-14
# ---------------------------------------------------------------------------

def test_f1314_p1_respuesta_al_escalon():
    """Enunciado literal: Y(s) = A/s·1/(s + 1/τ); se toman A = 3 y τ = 2 (la oficial es literal)."""
    A, tau = F(3), F(2)
    for t in (F(1, 2), F(3), F(9)):
        _cerca(_antitransforma([A], [1, F(1, 2), 0], t),
               oficial(A * tau * (1 - F(math.exp(-float(t / tau))))), rel=F(1, 10 ** 14))


def _f1314(t1_cerrado):
    """t0 < t < t1: V_A–R–A, 2R∥2R en A (A y B unidos), R hasta C. t > t1: + R hasta V_B."""
    cuerpo = "VA va 0 DC 10\nR1 va a 1k\nR2 a 0 2k\nR3 a 0 2k\nR4 a c 1k\nC1 c 0 1u\n"
    return red(cuerpo + ("R5 c vb 1k\nVB vb 0 DC 15\n" if t1_cerrado else ""))


def test_f1314_p2_dos_interruptores():
    R, C = 1000, F(1, 10 ** 6)
    antes = red("R4 b c 1k\nR3 b 0 2k\nC1 c 0 1u\n")
    t1 = enunciado(3 * R * C / 2)
    s = solve_transitorio([Tramo(_f1314(False), F(0), t1), Tramo(_f1314(True), t1, None)], "C1",
                          EstadoInicial("permanente", circuito_previo=antes))
    a, b = s.tramos
    assert F(a.x0) == 0 and a.xinf == 5 and a.tau == oficial(F(3, 2) * R * C)   # V_A/2, 3RC/2
    _cerca(F(b.x0), oficial(5 * (1 - F(Decimal(-1).exp()))))
    _trunca(F(b.x0), "3.1")                                        # DISCREPANCIAS F1314-P2
    _redondeo(F(b.x0), "3.16")
    assert b.xinf == 11 and b.tau == oficial(F(3, 5) * R * C)       # (V_A + 3V_B)/5, 3RC/5


def _zener(vin, beta=50, vg=F(7, 10), vz=5, va=2):
    c = red(f"VI in 0 DC {_dec(vin)}\nRA in x 1k\nRB x 0 1k\nVS x x2 0\nRC x2 y 500\n"
            f"F1 0 y VS {beta}\nR2 y 0 1k\nD1 y o DF\nD2 o y DF\nR3 o p 250\nVA p 0 DC {va}\n")
    s = solve_piecewise(c, {"D1": ModeloDiodo("D1", "VGAMMA", F(vg)),
                            "D2": ModeloDiodo("D2", "VGAMMA", F(vz))})
    est = {("ON", "OFF"): "directo", ("OFF", "ON"): "zener", ("OFF", "OFF"): "corte"}[
        (s.estados["D1"], s.estados["D2"])]
    return est, F(s.solucion.tensiones["o"])


@pytest.mark.parametrize("vin", ["-12", "-6", "0", "3", "5.5", "10", "20"])
def test_f1314_p3_zener_con_beta(vin):
    beta, vg, vz, va = 50, F(7, 10), 5, 2
    vin = F(vin)
    # la respuesta oficial, a trozos (con el +V_A que la resolución omite: DISCREPANCIAS F1314-P3)
    vth, g = oficial(F(1 + beta, 2 + beta) * vin / 2), oficial(F(2 + beta, 6 + beta))
    lo, hi = oficial(2 * F(2 + beta, 1 + beta) * (va - vz)), oficial(2 * F(2 + beta, 1 + beta) * (vg + va))
    est, vo = _zener(vin, beta, vg, vz, va)
    if vin > hi:
        assert est == "directo"
        _cerca(vo, oficial(va + g * (vth - vg - va)))
        assert vo != oficial(g * (vth - vg - va))                    # sin el +V_A de la resolución
    elif vin < lo:
        assert est == "zener"
        _cerca(vo, oficial(va + g * (vth + vz - va)))
    else:
        assert est == "corte"
        _cerca(vo, va)


def test_f1314_p3_thevenin_del_lado_de_entrada():
    from academic_core.domain.circuits.circuits.solver import resolver_dc
    beta = 50
    c = red(f"VI in 0 DC 6\nRA in x 1k\nRB x 0 1k\nVS x x2 0\nRC x2 y 500\nF1 0 y VS {beta}\n"
            "R2 y 0 1k\n")
    eq = {k.lower(): F(v) for k, v in resolver_dc(c, "THEVENIN", ("y", "0")).equivalente.items()}
    _cerca(eq["vth"], oficial(F(1 + beta, 2 + beta) * 6 / 2))
    _cerca(eq["rth"], oficial(F(1000, 2 + beta)))                   # R_th = R/(2+β)


def test_f1314_p4_etapas_y_carga():
    fig_a = red("V1 in 0 1\nR1 in n 1k\nR2 n o1 1k\nC1 n o1 1u\nR3 o1 out 1k\nR4 out 0 1k\n",
                [("O1", "0", "n", "o1")])
    h1 = _h(fig_a, {"R1": "R1", "R2": "R2", "C1": "C1", "R3": "R3", "R4": "R3"})
    _misma(h1, lambda R1, R2, C1, R3, s: -R2 / (2 * R1) / (R2 * C1 * s + 1), ("R1", "R2", "C1", "R3"))
    fig_b = red("V1 in 0 1\nC2 in n 1u\nR4 n out 1k\n", [("O1", "0", "n", "out")])
    h2 = _h(fig_b, {"C2": "C2", "R4": "R4"})
    _misma(h2, lambda C2, R4, s: -R4 * C2 * s, ("C2", "R4"))
    noms = ("R1", "R2", "C1", "R3", "C2", "R4")

    def oficial(R1, R2, C1, R3, C2, R4, s):
        return R2 * R4 * C2 * s / 2 / (R1 * (R2 * C1 * s + 1) * (R3 * C2 * s / 2 + 1))
    plantilla = ("V1 in 0 1\nR1 in n {R1}\nR2 n o1 {R2}\nC1 n o1 {C1}\nR3 o1 v1 {R3}\n"
                 "R5 v1 0 {R3}\nC2 v1 m {C2}\nR4 m out {R4}\n")
    dos = [("O1", "0", "n", "o1"), ("O2", "0", "m", "out")]
    _misma_num(plantilla, dos, oficial)
    # d) H ≠ H1·H2: la etapa B carga a la A
    with pytest.raises(AssertionError):
        _misma_num(plantilla, dos, lambda R1, R2, C1, R3, C2, R4, s:
                   (-R2 / (2 * R1) / (R2 * C1 * s + 1)) * (-R4 * C2 * s))


def test_f1314_p5_potencia():
    f = enunciado(Decimal(1) / (2 * PI))                            # ω = 1 rad/s
    r = solve_fasorial(red("V1 a 0 AC 1\nC1 a b 1\nR1 b c 2\nL1 c 0 4\n"), f"{f} Hz")
    p, q = r.potencias["R1"]
    _cerca(F(p), F(1, 13), rel=F(1, 10 ** 18))                     # A²/13 con A = 1
    pv, qv = r.potencias["V1"]
    # S = A²/2 / (2 + j(1/ω − 4ω)) = (2 + 3j)/26 entregada por la fuente
    _cerca(-F(pv), F(2, 26), rel=F(1, 10 ** 18))
    _cerca(-F(qv), F(3, 26), rel=F(1, 10 ** 18))


# ---------------------------------------------------------------------------
# Final 14-15
# ---------------------------------------------------------------------------

def _sk_lp():
    return red("V1 in 0 1\nR1 in a 1k\nR2 a b 1k\nC1 a out 1u\nC2 b 0 1u\n",
               [("O1", "b", "out", "out")])


def test_f1415_p3_sallen_key_doble_polo():
    h = _h(_sk_lp(), {"R1": "R", "R2": "R", "C1": "C", "C2": "C"})
    _misma(h, lambda R, C, s: 1 / (R * C * s + 1) ** 2, ("R", "C"))
    # −6 dB en ω = 1/RC: |H(j/RC)| del motor frente a 10^(−6/20)
    hj = SB.evalua(h, {"R": 1, "C": 1, "s": 1j}, convierte=lambda x: x)
    assert abs(hj) == pytest.approx(oficial(10 ** (-6 / 20)), rel=0.01)


def test_f1415_p4_ecuaciones_de_estado():
    from academic_core.domain.circuits.circuits.ecuaciones_estado import ecuaciones_de_estado
    c = red("V1 in 0 1\nR1 in a 1\nR2 a b 1\nC1 a out 1\nC2 b 0 1\n", [("O1", "b", "out", "out")])
    e = ecuaciones_de_estado(c, ["V1"], [("V", "out")], estados=["C1", "C2"])   # x1 = v_C1, x2 = v_C2
    assert e.A == oficial(((-2, -1), (1, 0))) and e.B == oficial(((1,), (0,)))  # RC = 1
    assert e.C == oficial(((0, 1),)) and e.D == oficial(((0,),))


def _potencia_opamp(R, C, w, amplitud):
    """S = ½·V_out·I_out* del op-amp, con las tensiones del MNA en s = jω."""
    from academic_core.domain.circuits.circuits.filtros_mna_s import MnaS
    from academic_core.domain.circuits.math.decimal_complex import DecimalComplex
    c = red(f"V1 in 0 1\nR1 in n {R}\nR2 n out {R}\nC1 n out {C}\n", [("O1", "0", "n", "out")])
    s = DecimalComplex(Decimal(0), Decimal(w))
    v = MnaS(c).resuelve(s, {"V1": DecimalComplex(Decimal(amplitud), Decimal(0))})
    yf = DecimalComplex(1 / Decimal(R), Decimal(w) * Decimal(C))
    i_out = (v["out"] - v["n"]) * yf
    return v["out"] * i_out.conjugate() * DecimalComplex(Decimal("0.5"), Decimal(0))




# ---------------------------------------------------------------------------
# Final 16-17
# ---------------------------------------------------------------------------



def test_f1617_p5_resonante_y_armonicos_parcial():
    """PARCIAL: ω0, la sintonía y los coeficientes de H para Fourier los calcula la prueba (ver PARCIALES)."""
    from academic_core.domain.circuits.circuits.respuesta_general import calc_fourier_filtro
    L, R = F(1, 1000), 100
    vs = tension_en_s(red("V1 in 0 DC 1\nC1 in a 2.81p\nL1 a b 1m\nR1 b 0 100\n"), "b", None,
                      escalon=False)
    cv = F("2.81e-12")
    assert vs == _rac([F(R) / L, 0], [1, F(R) / L, 1 / (L * cv)])
    # b) ω0 = 1/√(LC)
    _redondeo(F(1 / (Decimal("1e-3") * Decimal("1e-12")).sqrt()) / 10 ** 6, "31.62")
    w30 = 1 / (Decimal("1e-3") * Decimal("30e-12")).sqrt()
    _redondeo(F(w30) / 10 ** 6, "5.77")                             # oficial 5,78
    _redondeo(F(w30 / (2 * PI)) / 1000, "919")                       # oficial ≈ 920 kHz
    # c) 3·f0 = 3 MHz → C = 1/((2π·3 MHz)²·L)
    _redondeo(F(1 / ((2 * PI * 3 * 10 ** 6) ** 2 * Decimal("1e-3"))) * 10 ** 12, "2.81")
    # triangular 0…1 V, f0 = 1 MHz: armónicos de salida con R = 100 Ω (la de la resolución)
    # la resolución toma sintonía exacta (H(j3ω0) = 1): 1/(LC) = (2π·3 MHz)²
    w3 = round((2 * PI * 3 * 10 ** 6) ** 2)                         # entero: desintonía ~1e-8 rad/s
    out = {}
    for r_ in (100, 10):
        res = calc_fourier_filtro("triangular", "1", "1e-6", [str(F(r_) / L), "0"],
                                  ["1", str(F(r_) / L), str(w3)])
        out[r_] = {a["n"]: a for a in res.valor["armonicos"]}
    _redondeo(F(out[100][3]["H_mod"]), "1")
    # con C = 2,81 pF (redondeada) el armónico 3 ya no está en resonancia (Q ≈ 188): 0,043
    res = calc_fourier_filtro("triangular", "1", "1e-6", ["100000", "0"],
                              ["1", "100000", str(1 / (L * cv))])
    _redondeo(F(res.valor["armonicos"][1]["c_out"]), "0.043")
    a = out[100]
    # la resolución multiplica por |H| redondeados (0,002 y 0,005): 8,1; exacto 8,06
    _redondeo(F(a[1]["c_out"]) * 10 ** 4, "8.06")
    _redondeo(F(a[3]["c_out"]), "0.045")
    _redondeo(F(a[5]["c_out"]) * 10 ** 5, "8.06")
    _redondeo(F("0.405") * F("0.002") * 10 ** 4, "8.1")
    _redondeo(F(a[1]["fase_out"]), "1.57")                           # +π/2
    _redondeo(F(a[5]["fase_out"]), "-1.57")                          # −π/2: DISCREPANCIAS F1617-P5
    # con la R del enunciado (10 Ω) el fundamental cae un orden más
    _redondeo(F(out[10][1]["c_out"]) * 10 ** 5, "8.06")


# ---------------------------------------------------------------------------
# Reavaluació 17
# ---------------------------------------------------------------------------

def _twin_t():
    return red("V1 in 0 1\nR1 in a 1k\nR2 a out 1k\nC3 a 0 2u\nC1 in b 1u\nC2 b out 1u\nR3 b 0 500\n")


def test_r17_p3_y_r19_p5_twin_t():
    h = _h(_twin_t(), {"R1": "R", "R2": "R", "C1": "C", "C2": "C", "C3": "C2x", "R3": "Rm"})

    def oficial_h(R, C, C2x, Rm, s):
        a = R * C * s
        return (a * a + 1) / (a * a + 4 * a + 1)
    rnd = random.Random(3)
    for _punto in "abcde":
        R, C, s = F(rnd.randint(1, 30), 7), F(rnd.randint(1, 30), 11), F(rnd.randint(1, 50), 3)
        v = {"R": R, "C": C, "C2x": enunciado(2 * C), "Rm": enunciado(R / 2), "s": s}
        assert SB.evalua(h, v) == oficial_h(**v)


def test_r17_p4_fasorial_y_potencia():
    r = solve_fasorial(red("V1 i 0 AC 1\nR1 i a 20\nL1 a 0 2\nR2 a o 10\nC1 o 0 1\n"),
                       f"{enunciado(Decimal(100) / (2 * PI))} Hz")
    p, q = r.potencias["V1"]
    _redondeo(-F(p) * 1000, "16.68")
    _trunca(-F(p) * 1000, "16.6")                                   # DISCREPANCIAS R17-P4
    _redondeo(-F(q) * 1000, "0.272")
    vo, fo = r.tensiones["o"]
    _redondeo(F(vo) * 10 ** 4, "3.33")
    _redondeo(_grados(fo), "-88")


# ---------------------------------------------------------------------------
# Final 17-18
# ---------------------------------------------------------------------------

def _sk_hp():
    return red("V1 in 0 1\nC1 in x 1u\nC2 x p 1u\nR1 p 0 1k\nR2 x out 1k\nE1 out 0 p 0 2\n")


def test_f1718_p5_sallen_key_paso_alto_con_ganancia():
    h = _h(_sk_hp(), {"C1": "C1", "C2": "C2", "R1": "R1", "R2": "R2", "E1": "K"})
    noms = ("C1", "C2", "R1", "R2", "K")

    def oficial_h(C1, C2, R1, R2, K, s):
        a1 = 1 / (R1 * C2) + (1 - K) / (R2 * C1) + 1 / (R1 * C1)
        return K * s * s / (s * s + a1 * s + 1 / (R1 * R2 * C1 * C2))
    _misma(h, oficial_h, noms)
    # resolución) s² + 3s + 1 → (−3 ± √5)/2RC


# ---------------------------------------------------------------------------
# Reavaluació 18
# ---------------------------------------------------------------------------





def test_r18_p5_de_h_de_t_a_h_de_s():
    # h = 2e^(−t) + 10e^(−10t)  ⇔  H = (12s + 30)/((s+1)(s+10))
    terminos, _ = LP.fracciones_parciales([12, 30], [1, 11, 10])
    pares = sorted((tm.params for tm in terminos), key=lambda p: p[1])
    assert pares == [(F(2), F(1)), (F(10), F(10))]


# ---------------------------------------------------------------------------
# Final 18-19
# ---------------------------------------------------------------------------

def _es_polinomio(fn, grado):
    """``fn`` es un polinomio de grado ``grado`` en s: Lagrange por grado+1 puntos y prueba en 3."""
    xs = [F(i + 1) for i in range(grado + 1)]
    ys = [fn(x) for x in xs]

    def lag(x):
        tot = F(0)
        for i, xi in enumerate(xs):
            p = ys[i]
            for j, xj in enumerate(xs):
                if j != i:
                    p *= (x - xj) / (xi - xj)
            tot += p
        return tot
    return all(lag(x) == fn(x) for x in (F(17, 3), F(23, 2), F(41)))


def test_f1819_p4_paso_bajo_sin_ceros():
    c = red("V1 in 0 DC 1\nR1 in a 2\nC1 a 0 0.142857142857142857142857142857142857\nR2 a n 3\nR3 n b 5\n"
            "C3 b 0 0.25\nC2 n out 0.666666666666666666666666666666666667\n", [("O1", "b", "out", "out")])
    h = tension_en_s(c, "out", None, escalon=False)
    assert len(h.num) == 1 and len(h.den) == 4                       # sin ceros finitos, tercer orden
    assert _evr(h, 0) == 1                                           # H(0) = 1


def test_f1819_p5_y_r19_p6_dos_etapas_paso_bajo():
    _misma_num("V1 in 0 1\nR1 in n {R1}\nR2 n o1 {R2}\nC1 n o1 {C1}\nR3 o1 m {R3}\nR4 m out {R4}\n"
               "C2 m out {C2}\n", [("O1", "0", "n", "o1"), ("O2", "0", "m", "out")],
               lambda R1, R2, C1, R3, R4, C2, s:
               R2 * R4 / (R1 * R3) / ((R2 * C1 * s + 1) * (R4 * C2 * s + 1)))
    # con R iguales, R2·C1 = 1 y R4·C2 = 10⁻³ da 1000/((s+1)(s+1000)) (0 dB en continua);
    # con R2·C1 = R4·C2 = 10⁻² da 10⁴/(s+100)² (R19-P6)
    _misma_num("V1 in 0 1\nR1 in n 1\nR2 n o1 1\nC1 n o1 1\nR3 o1 m 1\nR4 m out 1\nC2 m out 0.001\n",
               [("O1", "0", "n", "o1"), ("O2", "0", "m", "out")],
               lambda s: F(1000) / ((s + 1) * (s + 1000)), n=1)
    _misma_num("V1 in 0 1\nR1 in n 1\nR2 n o1 1\nC1 n o1 0.01\nR3 o1 m 1\nR4 m out 1\nC2 m out 0.01\n",
               [("O1", "0", "n", "o1"), ("O2", "0", "m", "out")],
               lambda s: F(10 ** 4) / (s + 100) ** 2, n=1)


# ---------------------------------------------------------------------------
# Final 19-20
# ---------------------------------------------------------------------------

def test_f1920_p4_sallen_key_sin_cero():
    c = red("V1 in 0 1\nR1 in a 1k\nR2 a2 b 1k\nC2 b 0 1u\nC1 a out 1u\n",
            [("O1", "a", "a2", "a2"), ("O2", "b", "out", "out")])
    h = _h(c, {"R1": "R1", "R2": "R2", "C1": "C1", "C2": "C2"})
    _misma(h, lambda R1, R2, C1, C2, s: 1 / (R1 * R2 * C1 * C2 * s * s + R2 * C2 * s + 1),
           ("R1", "R2", "C1", "C2"))                                # sin cero: K = 0


def test_f1920_p5_menos_3_db_y_circuito():
    from academic_core.domain.circuits.circuits.bode import forma_de_raices, magnitud_real
    h = forma_de_raices(100, ceros=(0,), polos=(F(-1, 10), -100))   # enunciado: 100s/((s+0,1)(s+100))
    _redondeo(magnitud_real(h, F(1, 10))[0], "-3")
    _redondeo(magnitud_real(h, enunciado(Decimal(10).sqrt()))[0], "0")    # |H(j√10)| = 1
    _misma_num("V1 in 0 1\nC1 in n {C1}\nR2 n o1 {R2}\nC2 n o1 {C2}\nR1 o1 m {R1}\nR3 m out {R3}\n"
               "C3 m out {C3}\n", [("O1", "0", "n", "o1"), ("O2", "0", "m", "out")],
               lambda C1, R2, C2, R1, R3, C3, s:
               R2 * C1 * s / (R2 * C2 * s + 1) * R3 / R1 / (R3 * C3 * s + 1))


def test_f1920_p6_rlc_en_rps():
    h = _h(red("V1 in 0 1\nC1 in a 1u\nL1 a out 1m\nR1 out 0 1k\n"), {"C1": "C", "L1": "L", "R1": "R"})
    # oficial con jω → s: sRC/(LCs² + sRC + 1)
    _misma(h, lambda C, L, R, s: s * R * C / (L * C * s * s + s * R * C + 1), ("C", "L", "R"))


# ---------------------------------------------------------------------------
# Reavaluació 19 y 20
# ---------------------------------------------------------------------------

def test_r19_p5_opcion_b_no_es_notch():
    c = red("V1 in 0 DC 1\nR1 in x 2\nR2 x 0 3\nC1 x n 0.125\nR3 n out 5\nC2 x out 0.5\n",
            [("O1", "0", "n", "out")])
    h = tension_en_s(c, "out", None, escalon=False)
    assert len(h.num) == 2 and h.num[1] == 0 and len(h.den) == 3    # H = Ks/(s² + as + b): paso banda
    assert _evr(h, 0) == 0


def _masa_muelle(mm, b, kk, x0, v0, f0):
    """Analogía: L = m, R = b, C = 1/k; x ≡ q = C·v_C, ẋ ≡ i. f(t) = f0·δ(t)."""
    c = red(f"V1 a 0 DC {f0}\nL1 a p {mm}\nR1 p q {b}\nC1 q 0 {_dec(F(1, kk))}\n")
    vc = tension_en_s(c, "q", {"C1": F(x0) * kk, "L1": v0}, escalon=False)
    return vc






def test_r20_p5_ganancia_y_etapas():
    from academic_core.domain.circuits.circuits.bode import forma_de_raices, magnitud_real
    for K, db in ((10 ** 6, "0"), (1000, "-60")):
        h = forma_de_raices(K, ceros=(0, 0), polos=(-1, -1, -1000, -1000))   # K·s²/((s+1)²(s+10³)²)
        _redondeo(round(magnitud_real(h, enunciado(Decimal(1000).sqrt()))[0]), db)
    c = red("V1 in 0 1\nR1 in p 1k\nC1 p n 1u\nR2 n out 1k\nC2 n out 1u\n", [("O1", "0", "n", "out")])
    h = _h(c, {"R1": "R", "R2": "R", "C1": "C", "C2": "C"})
    _misma(h, lambda R, C, s: -R * C * s / (R * C * s + 1) ** 2, ("R", "C"))


# ---------------------------------------------------------------------------
# Reavaluació 24 (Anàlisi de Circuits, 5-7-2024)
# ---------------------------------------------------------------------------

def _r24(cerrado=True):
    """Tras t0 el interruptor une la rama I1∥R1–R2–V2 (+ a la izquierda) al nudo del condensador."""
    comun = "R4 c 0 4k\nC1 c 0 10u\nD1 c d DF\nR5 d 0 1k\nI3 0 d DC 3m\n"
    rama = "I1 0 a DC 6m\nR1 a 0 2k\nR2 a b 2k\nV2 b c DC 2\n"
    return red((rama if cerrado else "") + comun)


def test_r24_p1_transitorio_con_diodo():
    s = solve_con_diodos([Tramo(_r24(True), F(0), None)], "C1",
                         {"D1": ModeloDiodo("D1", "VGAMMA", F(7, 10))},
                         EstadoInicial("permanente", circuito_previo=_r24(False)), Traza())
    a, b = s.tramos
    assert a.estados == {"D1": "OFF"} and b.estados == {"D1": "ON"}
    assert F(a.x0) == 0 and a.xinf == 5 and a.tau == F(2, 100)      # 5 V, (R1+R2)∥R4·C = 20 ms
    _redondeo(F(b.t_ini) * 1000, "26.94")                           # τ1·ln(5/1,3)
    with pytest.raises(AssertionError):
        _redondeo(F(b.t_ini) * 1000, "5.24")                        # DISCREPANCIAS R24-P1
    _cerca(F(b.x0), F(37, 10), rel=F(1, 10 ** 15))
    _redondeo(F(b.xinf), "4.13")
    assert b.xinf == oficial(F(31, 15) * 2) and b.tau == oficial(F(2, 3) * F(1, 100))  # 2k∥1k·10 µF




def test_r24_p3_bode_y_circuito():
    from academic_core.domain.circuits.circuits.bode import forma_de_raices, magnitud_real
    h = forma_de_raices(1, ceros=(-10,), polos=(0, -1000))           # enunciado: (s+10)/(s(s+10³))
    _redondeo(magnitud_real(h, F(100))[0], "-60")
    _misma_num("V1 in 0 1\nR2 in n {R2}\nR1 n o1 {R1}\nC1 n o1 {C}\nR3 o1 m {R2p}\nR4 m x {R1p}\n"
               "C2 x out {C}\n", [("O1", "0", "n", "o1"), ("O2", "0", "m", "out")],
               lambda R2, R1, C, R2p, R1p, s:
               (R1 / R2) / (R1 * C * s + 1) * (R1p * C * s + 1) / (R2p * C * s))


def test_r24_p4_sallen_key_paso_alto():
    c = red("V1 in 0 1\nC1 in x 1u\nC2 x p 1u\nR1 p 0 1k\nR2 x out 1k\n", [("O1", "p", "out", "out")])
    h = _h(c, {"C1": "C", "C2": "C", "R1": "R1", "R2": "R2"})
    _misma(h, lambda C, R1, R2, s: s * s / (s * s + 2 / (R1 * C) * s + 1 / (R1 * R2 * C * C)),
           ("C", "R1", "R2"))


def test_r24_p5_respuesta_impulsional():
    a0, a1 = F(2), F(5)
    for t in (F(1, 10), F(1), F(3)):
        _cerca(_antitransforma([1], enunciado([1, a0 + a1, a0 * a1]), t),     # 1/((s+a0)(s+a1)) desarrollado
               oficial(F((math.exp(-2 * float(t)) - math.exp(-5 * float(t))) / float(a1 - a0))), rel=F(1, 10 ** 13))


def test_inventario_de_discrepancias_y_fuera():
    assert len(DISCREPANCIAS) == 16 and len(FUERA) == 8 and len(PARCIALES) == 9


def oficial(x):
    """Marca la expresión que **imprime la solución** (no es una cuenta de la prueba)."""
    return x


def enunciado(x):
    """Marca un dato que el enunciado da en forma literal («t1 = 3RC/2»): se evalúa, no se deduce."""
    return x


def _con_i(c, ref, hacia, valor="1 A"):
    """Añade la fuente de corriente ``ref`` que inyecta ``valor`` en el nodo ``hacia`` (convenio del
    motor: entra por «+»), sin pasar por SPICE (que guarda ``I 0 a`` con el valor negado)."""
    c.add(Component(ref, "I", q_(valor), {"+": hacia, "-": "0"}))
    return c


def test_f1213_p1_aproximacion_de_la_resolucion_oraculo():
    """No es la comparación oficial: con las impedancias que redondea la resolución (1/ωC = 5 Ω,
    ωL = 10 Ω) el motor reproduce sus 44,7 mV∠−26,6° y 8,94 mA∠63,4°."""
    w = 2 * PI * 100
    ca, la = _dec(1) / (5 * w), _dec(10) / w
    r2 = solve_fasorial(red(f"I1 0 a AC 10m\nR1 a 0 5\nC1 a 0 {ca}\nL1 a 0 {la}\n"), "100 Hz")
    v2, f2 = r2.tensiones["a"]
    _redondeo(F(v2) * 1000, "44.7")
    _redondeo(_grados(f2), "-26.6")
    i2, fi2 = r2.corrientes["C1"]
    _redondeo(F(i2) * 1000, "8.94")
    _redondeo(_grados(fi2), "63.4")


def test_f1213_p3_con_k_oficial_el_motor_oscila():
    """Oficial: K = −3. El motor, con esa K, da el término en s del denominador nulo: polos en ±j/RC."""
    c = red("V1 in 0 DC 1\nR1 in p 1k\nC1 p q 1u\nV2 q x 0\nC2 x 0 1u\nR2 x 0 1k\n")
    c.add(Component("F1", "F", q_("-3"), {"+": "x", "-": "0"}, {"control_ref": "V2"}))
    h = tension_en_s(c, "x", None, escalon=False)
    assert h.den == (1, 0, 10 ** 6)                                  # s² + 1/(RC)², RC = 1 ms


def test_f1415_p5_f1617_p4_r18_p4_potencia_del_opamp_parcial():
    """PARCIAL: la potencia del op-amp (½·V_out·I_out*) la calcula la prueba con las tensiones del motor."""
    R, C, w = 1000, Decimal("1e-6"), 2000
    S = _potencia_opamp(R, C, w, 1)
    of = complex(0.5) / complex(R, float(w * R * R * C))
    assert abs(float(S.re) - of.real) < 1e-15 and abs(float(S.im) - of.imag) < 1e-15


def test_f1617_p3_circuito():
    _misma_num("V1 in 0 1\nR1 in p {R1}\nC1 p n {C1}\nR2 n o1 {R2}\nR3 o1 m {R3}\nR4 m out {R4}\n"
               "C2 m out {C2}\n", [("O1", "0", "n", "o1"), ("O2", "0", "m", "out")],
               lambda R1, C1, R2, R3, R4, C2, s:
               R4 / R3 * R2 * C1 * s / ((R1 * C1 * s + 1) * (R4 * C2 * s + 1)))


def test_f1617_p3_k_parcial():
    """PARCIAL: K = 4·10⁵·π (ganancia 10 entre 20 Hz y 20 kHz) lo calcula la prueba."""
    K = 4 * 10 ** 5 * PI
    _trunca(F(K) / 10 ** 6, "1.25")                                 # DISCREPANCIAS F1617-P3
    _redondeo(F(K) / 10 ** 6, "1.257")


def test_f1617_p5_transferencia():
    L, R = F(1, 1000), 100
    vs = tension_en_s(red("V1 in 0 DC 1\nC1 in a 2.81p\nL1 a b 1m\nR1 b 0 100\n"), "b", None,
                      escalon=False)
    assert vs == oficial(_rac([F(R) / L, 0], [1, F(R) / L, 1 / (L * F("2.81e-12"))]))


def test_r17_p3_polos_y_asintota_parcial():
    """PARCIAL: los polos (2 ∓ √3)/RC y la asíntota −11,4 dB los calcula la prueba de la expresión oficial."""
    p1, p2 = 2 - math.sqrt(3), 2 + math.sqrt(3)
    assert abs(p1 * p2 - 1) < 1e-12 and abs(p1 + p2 - 4) < 1e-12
    _redondeo(F(20 * math.log10(p1)), "-11.4")


def test_r17_p4_resistencia_equivalente_parcial():
    """PARCIAL: R_eq = |Z|·cos φ = 30 Ω lo calcula la prueba con la corriente del motor."""
    r = solve_fasorial(red("V1 i 0 AC 1\nR1 i a 20\nL1 a 0 2\nR2 a o 10\nC1 o 0 1\n"),
                       f"{enunciado(Decimal(100) / (2 * PI))} Hz")
    i, fi = r.corrientes["V1"]
    _redondeo(abs(1 / F(i) * F(Decimal(math.cos(float(fi))))), "30")


def test_r17_p4_balance_de_potencias_oraculo():
    """No es la comparación oficial: ΣP de las resistencias = P entregada (Tellegen)."""
    r = solve_fasorial(red("V1 i 0 AC 1\nR1 i a 20\nL1 a 0 2\nR2 a o 10\nC1 o 0 1\n"),
                       f"{enunciado(Decimal(100) / (2 * PI))} Hz")
    psum = sum(F(r.potencias[x][0]) for x in ("R1", "R2"))
    _cerca(psum, -F(r.potencias["V1"][0]), rel=F(1, 10 ** 18))


@pytest.mark.parametrize("K, signo", [("2.9", 1), ("3", 0), ("3.1", -1)])
def test_f1718_p5_umbral_de_estabilidad_k3(K, signo):
    """Oficial (corregido): con R y C iguales el umbral es K = 3. El motor, con esa K, da el
    coeficiente en s del denominador nulo; por debajo, positivo; por encima, negativo (inestable)."""
    c = red(f"V1 in 0 DC 1\nC1 in x 1u\nC2 x p 1u\nR1 p 0 1k\nR2 x out 1k\nE1 out 0 p 0 {K}\n")
    h = tension_en_s(c, "out", None, escalon=False)
    assert (h.den[1] > 0) - (h.den[1] < 0) == signo


def test_f1718_p5_k_tiende_a_1_polo_doble():
    """R4/R3 ≪ 1 → K → 1: el motor da (s + 1/RC)² (DISCREPANCIAS F1718-P5: la resolución usa K → 0)."""
    c = red("V1 in 0 DC 1\nC1 in x 1u\nC2 x p 1u\nR1 p 0 1k\nR2 x out 1k\nE1 out 0 p 0 1\n")
    assert tension_en_s(c, "out", None, escalon=False).den == oficial((1, 2000, 10 ** 6))


def test_r18_p3_pasabanda_leido_del_bode_parcial():
    """PARCIAL: la lectura del Bode (K, ζ, pico) son fórmulas escritas por la prueba y evaluadas por el motor."""
    from tests._ml_eval import evq, evr
    w0 = evr("2*pi*1000")
    _redondeo(F(evr("10^(-15/20)")), "0.178")
    K = evr("0.177*2*pi*1000")
    _redondeo(F(K), "1112")
    zeta = evr(f"{K!r}/(20*{w0!r})")
    _redondeo(F(zeta), "0.009")
    _redondeo(F(evr(f"{K!r}/(2*{zeta!r}*{w0!r})")), "10")
    _redondeo(F(evr(f"0.009*{w0!r}")), "56.5")


def test_r18_p3_armonicos_de_la_cuadrada_parcial():
    """PARCIAL: la H(s) sale de la lectura del Bode de arriba (PARCIAL)."""
    from academic_core.domain.circuits.circuits.respuesta_general import calc_fourier_filtro
    res = calc_fourier_filtro("cuadrada", "1/2", "1/500", ["1112", "0"], ["1", "113", "39478418"])
    a = {x["n"]: x for x in res.valor["armonicos"]}
    for n in (1, 3, 5):
        _cerca(F(a[n]["c_in"]), F(2 / (n * PI)), rel=F(1, 10 ** 25))
    for n, mal in {1: 3, 3: 5, 5: 7}.items():
        assert abs(F(a[n]["c_in"]) - F(2 / (mal * PI))) > F(1, 100)    # DISCREPANCIAS R18-P3
    _redondeo(F(a[1]["H_mod"]), "0.12")
    _redondeo(F(a[3]["H_mod"]), "0.21")


def test_r19_p7_laplace_de_la_edo_parcial():
    """PARCIAL: la analogía mecánica (L = m, R = b, C = 1/k) la elige la prueba y divide por k."""
    mm, b, kk, x0, v0, f0 = 2, 3, 5, 7, 11, 13
    vc = _masa_muelle(mm, b, kk, x0, v0, f0)
    for s in (F(1, 3), F(2), F(9)):
        d = mm * s * s + b * s + kk
        x = _evr(vc, s) / kk
        assert x == F(f0) / d + (mm * s + b) * x0 / d + F(mm * v0) / d
        assert x != F(f0) / d - (mm * s + b) * x0 / d - F(mm * v0) / d   # DISCREPANCIAS R19-P7


def test_r20_p6_estado_masa_muelle_parcial():
    """PARCIAL: la analogía mecánica la elige la prueba y escribe las matrices oficiales."""
    mm, b, kk = F(2), F(3), F(5)
    vc = _masa_muelle(2, 3, 5, 0, 0, 1)
    A, C, D = [[F(0), F(1)], [-kk / mm, -b / mm]], [F(0), F(1)], F(0)
    for s in (F(1, 3), F(2), F(9)):
        v_motor = s * _evr(vc, s) / kk
        bien, _ = _ss(A, [F(0), 1 / mm], C, D, s)
        mal, _ = _ss(A, [F(0), -1 / mm], C, D, s)
        assert bien == v_motor and mal == -v_motor                  # DISCREPANCIAS R20-P6


def test_r24_p1_error_de_la_resolucion_oraculo():
    """No es del motor: la resolución escribe τ1·ln 1,3 truncado (5,24 ms)."""
    _trunca(F(Decimal("0.02") * Decimal("1.3").ln()) * 1000, "5.24")


def test_r24_p2_punto_de_trabajo():
    from academic_core.domain.circuits.circuits.dispositivos_ext import calc_mos_q_rs
    r = calc_mos_q_rs("20 V", "1.4 Mohm", "600 kohm", "10 kohm", "3 kohm", "0.0002", "1 V")
    assert r.sello.veredicto == "verificado" and r.valor["region"] == "saturación"
    _redondeo(F(r.valor["VGS"]), "3.17")
    _redondeo(F(r.valor["ID"]) * 1000, "0.94")
    _redondeo(F(r.valor["VDS"]), "7.74")


def test_r24_p2_ganancia_parcial():
    """PARCIAL: circuito ya en pequeña señal (R_A y R_B a masa); el motor monta gm·vgs y resuelve."""
    from academic_core.domain.circuits.circuits.dispositivos_ext import calc_mos_q_rs
    from academic_core.domain.circuits.circuits.pequena_senal_literal import modelo_pequena_senal
    from academic_core.domain.circuits.circuit import Circuit
    gm = F(calc_mos_q_rs("20 V", "1.4 Mohm", "600 kohm", "10 kohm", "3 kohm", "0.0002", "1 V").valor["gm"])
    for rl in ("2.5 kohm", None):
        c = Circuit("r24")
        for ref, t, v, p in [("R1", "R", "1.4 Mohm", {"1": "g", "2": "0"}), ("R2", "R", "600 kohm", {"1": "g", "2": "0"}),
                             ("M1", "M", None, {"D": "d", "G": "g", "S": "s", "B": "0"}),
                             ("R3", "R", "10 kohm", {"1": "d", "2": "0"}), ("R4", "R", "1 kohm", {"1": "s", "2": "0"}),
                             ("V1", "V", "1 V", {"+": "g", "-": "0"})] + ([("R5", "R", rl, {"1": "d", "2": "0"})] if rl else []):
            c.add(Component(ref, t, q_(v) if v else None, p))
        ps = modelo_pequena_senal(c, "V1", {"M1": {"gm": gm}})
        g = SB.evalua(MS.transferencia_mna(ps.circuito, "g", "d", "0", ps.simbolos).expresion, {})
        rd = F(10 * k) if rl is None else F(10 * k) * 2500 / (10 * k + 2500)
        _cerca(g, -gm * rd / (1 + 1000 * gm), rel=F(1, 10 ** 20))
