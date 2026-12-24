# SPDX-License-Identifier: MIT
# datos: local-only (§19.1, D17): transcripción de examen; no se distribuye
"""Transitorios resueltos de CCE (condensadores, bobinas y diodos) como oráculos.

Material aportado por el usuario el 2026-10-31 (no está en el repositorio; se
cita por SHA-256 y se transcriben los datos):

* ``Condensadores_y_Bobinas.pdf`` (32 p., 53cf75ca…c788defa): problemas 2/3
  de exámenes 02/03 P … 14-15 T con resolución manuscrita (la de 04/05 P con
  puntuación por apartado).
* Resoluciones escaneadas (RICOH MP 3053) de la colección de ejercicios:
  ``Problema_1_Diodos_y_Condensadores`` (ac43556a…3598524a),
  ``Problema_2_D_i_C`` (55e37ce3…effbd194), ``Problema_3_D_i_C``
  (7f46e96c…9aea7cb0), ``Problema_4_D_i_C`` (f435d5c5…bef12885),
  ``Problema_2_C_i_L`` (dacf6fca…ec0a03a5), ``Problema_3_C_i_L``
  (b1187864…30ab96eb), ``Problema_5_C_i_L`` (1caab413…15450726),
  ``Problema_7_C_i_L`` (62e300a8…72a0f68e) y ``Problema_4_Resuelto``
  (03e69299…6e4bcbcd).
* Enunciados: ``Ejercicios_Condensadores`` (3b306d5a…ad59218a) y
  ``Ejercicios_Diodes_y_Condensadores`` (e0c8d9a5…8336ffe0).

Oráculo: ``solve_transitorio`` / ``solve_con_diodos`` (tres constantes por
tramo con R_th, x(0+) y x(∞) del DC exacto de CI-1, y verificación interna
contra el transitorio numérico ``solve_transient``; los instantes de cambio de
estado de los diodos por despeje exacto). Ninguna comprobación usa las
fórmulas de la resolución: el valor oficial se compara con el redondeo que
escribe; cuando la resolución aproxima, trunca o se equivoca, el test lo
nombra y lo acota (``DISCREPANCIAS``).
"""

from __future__ import annotations

import math
from decimal import Decimal
from fractions import Fraction as F

import pytest

from academic_core.domain.circuits.circuits import spice as SP
from academic_core.domain.circuits.circuits.pasos import Traza
from academic_core.domain.circuits.circuits.tramos import ModeloDiodo
from academic_core.domain.circuits.circuits.transitorio import (
    EstadoInicial, Tramo, solve_con_diodos, solve_transitorio,
)

m = F(1, 1000)
u = F(1, 10 ** 6)


def red(cuerpo: str):
    c, _ = SP.parse_spice("cce\n" + cuerpo + ".model DF D\n.end\n")
    return c


def _redondeo(valor, oficial: str) -> None:
    d = len(oficial.split(".")[1]) if "." in oficial else 0
    assert abs(F(valor) - F(oficial)) <= F(1, 2 * 10 ** d), \
        f"motor {float(valor)} frente a oficial {oficial}"


def _trunca(valor, oficial: str) -> None:
    d = len(oficial.split(".")[1]) if "." in oficial else 0
    assert math.trunc(F(valor) * 10 ** d) / F(10 ** d) == F(oficial), \
        f"motor {float(valor)} truncado no da {oficial}"


def oficial(x):
    """Marca la expresión que **imprime la solución** (no es una cuenta de la prueba)."""
    return x


def enunciado(x):
    """Marca un dato que el enunciado da en forma literal (se evalúa, no se deduce)."""
    return x


def _x0(tr) -> F:
    return F(tr.x0)


def _salto(tr, cap) -> F:
    """i_C(t0+) o v_L(t0+) **del motor** (``transitorio.dual_de_tramo``). ``cap`` es el valor del
    almacenador del enunciado y solo sirve para saber si es un C (τ = R_th·C) o una L (τ = L/R_th)."""
    from academic_core.domain.circuits.circuits.transitorio import dual_de_tramo
    tipo = "C" if F(tr.tau) == F(cap) * F(tr.rth) else "L" if F(tr.tau) == F(cap) / F(tr.rth) else None
    assert tipo, "el valor no casa con la τ del tramo"
    return dual_de_tramo(tr, tipo)


def _cerca(a, b, rel=F(1, 10 ** 20)):
    assert abs(F(a) - F(b)) <= rel * max(abs(F(b)), F(1, 10 ** 30)), (float(a), float(b))


def _exp(x) -> F:
    """e^(−x) a 50 cifras."""
    from decimal import localcontext
    with localcontext() as ctx:
        ctx.prec = 50
        f = F(x)
        return F((-(Decimal(f.numerator) / Decimal(f.denominator))).exp())


# ---------------------------------------------------------------------------
# 02/03 P, problema 2: RL con v_i = 0 / 5 V (0–2 µs) / −3 V
# ---------------------------------------------------------------------------

def _p0203(vi):
    return red(f"I1 0 a 3m\nRA a p 1k\nVI p 0 DC {vi}\nRB a b 1k\nRC b m 1k\nL1 m 0 6m\n")


def test_0203_rl_pulso():
    s = solve_transitorio([Tramo(_p0203(5), F(0), 2 * u), Tramo(_p0203(-3), 2 * u, None)],
                          "L1", EstadoInicial("permanente", circuito_previo=_p0203(0)))
    a, b = s.tramos
    _redondeo(_x0(a) / m, "1")                               # i_L(0) = 1 mA
    _redondeo(F(a.xinf) / m, "2.67")
    assert a.tau == 2 * u and b.tau == 2 * u                 # 6 mH / 3 kΩ
    _redondeo(_salto(a, 6 * m), "5")                         # v_L(0+) = 5 V
    _redondeo(_x0(b) / m, "2.05")                            # i_L(2 µs)
    assert b.xinf == 0
    _redondeo(_salto(b, 6 * m), "-6.16")                     # oficial −6,15 (i_L redondeada)


def test_0203_rl_pulso_vo_parcial():
    """PARCIAL: v_o = v_L + 1 kΩ·i_L lo suma la prueba con lo que da el motor."""
    s = solve_transitorio([Tramo(_p0203(5), F(0), 2 * u), Tramo(_p0203(-3), 2 * u, None)],
                          "L1", EstadoInicial("permanente", circuito_previo=_p0203(0)))
    a, b = s.tramos
    _redondeo(1000 * _x0(a), "1")
    _redondeo(_salto(a, 6 * m) + 1000 * _x0(a), "6")         # 3,33 + 2,67
    _redondeo(1000 * F(a.xinf), "2.67")
    _redondeo(_salto(b, 6 * m) + 1000 * _x0(b), "-4.1")


def test_0203_cadena_de_la_resolucion_oraculo():
    """No es del motor: −3 kΩ·2,05 mA = −6,15 V (la i_L redondeada de la resolución)."""
    _redondeo(-3000 * F("2.05") * m, "-6.15")


# ---------------------------------------------------------------------------
# 04/05 P, problema 3 (= Ejercicios Condensadores, problema 2; C i L, P2)
# ---------------------------------------------------------------------------

def _p0405(vi=None):
    fuente = f"VI s 0 DC {vi}\n" if vi is not None else ""
    nodo = "s" if vi is not None else "0"
    return red(fuente + f"RA {nodo} n 2k\nC1 n 0 5u\nRB n 0 3k\nRC n m 1k\nD1 m p DF\nV2 p 0 DC 3\n")


def _sol0405():
    return solve_con_diodos([Tramo(_p0405(), F(0), None)], "C1",
                            {"D1": ModeloDiodo("D1", "VGAMMA", F(6, 10))},
                            EstadoInicial("permanente", circuito_previo=_p0405(10)), Traza())


def test_0405_rc_con_diodo():
    s = _sol0405()
    a, b = s.tramos
    assert a.estados == {"D1": "ON"} and b.estados == {"D1": "OFF"}
    _redondeo(_x0(a), "4.69")
    _redondeo(F(a.xinf), "1.96")
    _redondeo(F(a.tau) / m, "2.73")
    _redondeo(_salto(a, 5 * u) / m, "-5")
    _redondeo(_x0(b), "3.6")                                 # v_C(t1)
    assert b.xinf == 0
    _redondeo(F(b.tau) / m, "6")
    _redondeo(_salto(b, 5 * u) / m, "-3")
    # resolución de clase (C i L, P2): umbral 3,7 V (0,6 + 3 mal sumado) y t1 − t0 = 1,24 ms;
    # el motor da el umbral V_γ + V_2 = 3,6 V (como el examen) y t1 − t0 = 1,39 ms
    _redondeo(F(a.t_fin) / m, "1.39")


def test_0405_cadena_de_la_resolucion_oraculo():
    """No es del motor: con el umbral mal sumado (3,7 V) la resolución da t1 − t0 = 1,24 ms."""
    _redondeo(F("2.73") * F(math.log(2.74 / (3.7 - 1.96))), "1.24")


# ---------------------------------------------------------------------------
# 08/09 P, problema 3: conmutador a → b (t = 0) → c (t = 3 ms)
# ---------------------------------------------------------------------------

def _p0809(pos):
    base = "C1 n 0 1u\nR4 n 0 4k\n"
    return red(base + {"a": "V1 s 0 DC 8\nR1 s n 4k\n", "b": "I2 0 n 5m\nR2 n 0 0.6k\n",
                       "c": "R3 n 0 4k\n"}[pos])


def test_0809_tres_posiciones():
    s = solve_transitorio([Tramo(_p0809("b"), F(0), 3 * m), Tramo(_p0809("c"), 3 * m, None)],
                          "C1", EstadoInicial("permanente", circuito_previo=_p0809("a")))
    a, b = s.tramos
    _redondeo(_x0(a), "4")
    _redondeo(F(a.xinf), "2.6")
    _redondeo(F(a.tau) / m, "0.52")
    _redondeo(_salto(a, u) / m, "-2.7")
    _redondeo(_x0(b), "2.6")                                 # «≈ 2,6 V (3 ms > 5τ)»
    assert b.tau == 2 * m and b.xinf == 0
    _redondeo(_salto(b, u) / m, "-1.3")


# ---------------------------------------------------------------------------
# 08/09 T, problema 3: RL, el interruptor se abre en t = 0
# ---------------------------------------------------------------------------

def test_0809t_rl_se_abre():
    from academic_core.domain.circuits.circuits.transitorio_orden_n import solucion_permanente
    antes = red("V1 s 0 DC 8\nR1 s n 1k\nL1 n x 4m\nRL x 0 2k\nRO n 0 2k\n")
    despues = red("L1 n x 4m\nRL x 0 2k\nRO n 0 2k\n")
    s = solve_transitorio([Tramo(despues, F(0), None)], "L1",
                          EstadoInicial("permanente", circuito_previo=antes))
    (a,) = s.tramos
    _redondeo(_x0(a) / m, "2")
    assert a.xinf == 0 and a.tau == u
    _redondeo(_salto(a, 4 * m), "-8")                        # v_L = −8·e^(−t/1µs)
    _redondeo(s.tension(despues, 0, "n"), "-4")              # v_o(0+) = −2 kΩ·i_L (en R_O)
    _redondeo(F(solucion_permanente(antes).tensiones["n"]), "4")   # v_o(0−) = 4 V (régimen previo)


# ---------------------------------------------------------------------------
# 10/11 P (dos problemas 2) y 11/12 P, 11/12 T, 12/13 P, 12-13 T, 13/14 T
# ---------------------------------------------------------------------------

def _uno(antes, despues, ref="C1"):
    s = solve_transitorio([Tramo(red(despues), F(0), None)], ref,
                          EstadoInicial("permanente", circuito_previo=red(antes)))
    return s.tramos[0]


def test_1011p_a_r2_se_conecta():
    despues = "VG s 0 DC 6\nR1 s n 6k\nC1 n 0 100u\nR2 n 0 3k\n"
    t = _uno("VG s 0 DC 6\nR1 s n 6k\nC1 n 0 100u\n", despues)
    _redondeo(_x0(t), "6")
    _redondeo(F(t.xinf), "2")
    _redondeo(F(t.tau), "0.2")
    _redondeo(_salto(t, 100 * u) / m, "-2")
    # oficial: i1 = 2/3 − 2/3·e ; i2 = 2/3 + 4/3·e (mA): en t = 0⁺ y en régimen
    s = solve_transitorio([Tramo(red(despues), F(0), None)], "C1",
                          EstadoInicial("permanente", circuito_previo=red("VG s 0 DC 6\nR1 s n 6k\nC1 n 0 100u\n")))
    r1, r2 = "R1", "R2"                                       # R1 de V_G al nodo, R2 a masa
    for en, i1, i2 in (("inicio", oficial(F(2, 3) - F(2, 3)), oficial(F(2, 3) + F(4, 3))),
                       ("inf", oficial(F(2, 3)), oficial(F(2, 3)))):
        assert s.corriente(red(despues), 0, r1, en) / m == i1
        assert s.corriente(red(despues), 0, r2, en) / m == i2


def test_1011p_b_fuente_de_corriente():
    t = _uno("VG s 0 DC 3\nR1 s n 3k\nC1 n 0 2m\nR2 n 0 6k\n",
             "VG s 0 DC 3\nR1 s n 3k\nC1 n 0 2m\nR2 n 0 6k\nIG 0 n 6m\n")
    _redondeo(_x0(t), "2")
    _redondeo(F(t.xinf), "14")
    _redondeo(F(t.tau), "4")
    _redondeo(_salto(t, 2 * m) / m, "6")


def test_1112p_enunciado_4_ma_resolucion_5_ma():
    antes = "VG s 0 DC 2\nR1 s n 1k\nC1 n 0 150u\n"
    t = _uno(antes, antes + "R2 n 0 2k\nIG n 0 4m\n")
    _redondeo(_x0(t), "2")
    _redondeo(F(t.tau), "0.1")
    # enunciado (I_G = 4 mA): v_C(∞) = −4/3 V, i_C(0+) = −5 mA, E_C(∞) = 133 µJ
    assert t.xinf == F(-4, 3)
    _redondeo(_salto(t, 150 * u) / m, "-5")
    # la resolución usa 5 mA: −2 V y −6 mA (reproducido con 5 mA)
    t5 = _uno(antes, antes + "R2 n 0 2k\nIG n 0 5m\n")
    assert t5.xinf == -2
    _redondeo(_salto(t5, 150 * u) / m, "-6")


def test_1112p_energia_parcial():
    """PARCIAL: E_C(∞) = ½·C·v_C(∞)² lo calcula la prueba (133 µJ con 4 mA; 300 µJ con los 5 mA de la resolución)."""
    antes = "VG s 0 DC 2\nR1 s n 1k\nC1 n 0 150u\n"
    t = _uno(antes, antes + "R2 n 0 2k\nIG n 0 4m\n")
    _redondeo(F(1, 2) * 150 * u * F(t.xinf) ** 2 / u, "133")
    _redondeo(F(1, 2) * 150 * u * 4 / u, "300")


def test_1112t():
    t = _uno("IG n 0 1m\nR1 n 0 3k\nC1 n 0 1m\n", "IG n 0 1m\nR1 n 0 3k\nC1 n 0 1m\nR2 n s 6k\nVG s 0 DC 15\n")
    _redondeo(_x0(t), "-3")
    _redondeo(F(t.xinf), "3")
    _redondeo(F(t.tau), "2")
    _redondeo(_salto(t, m) / m, "3")


def test_1213p_v_c_inicial_mal_multiplicada():
    t = _uno("IS 0 n 5m\nRS n 0 2k\nR n 0 3k\nC1 n 0 1u\n", "R n 0 3k\nC1 n 0 1u\nRG n s 6k\nVG s 0 DC 3\n")
    # t < 0: 2 kΩ ∥ 3 kΩ · 5 mA = 1,2 kΩ · 5 mA = 6 V (la resolución escribe 3 V)
    assert _x0(t) == 6
    _redondeo(F(t.xinf), "1")
    _redondeo(F(t.tau) / m, "2")
    _redondeo(_salto(t, u) / m, "-2.5")                      # oficial −1 mA (con 3 V)
    assert F("1.2") * 5 == 6


def test_1213t():
    t = _uno("V1 s 0 DC 3\nR1 s n 3k\nC1 n 0 1.5m\n",
             "V1 s 0 DC 3\nR1 s n 3k\nC1 n 0 1.5m\nR2 n 0 6k\nIG n 0 2m\n")
    _redondeo(_x0(t), "3")
    _redondeo(F(t.xinf), "-2")
    _redondeo(F(t.tau), "3")
    _redondeo(_salto(t, F(15, 10000)) / m, "-2.5")


def test_1314t():
    antes = "IG 0 n 2m\nR1 n 0 1k\nC1 n 0 1u\nR2 n 0 2k\nR3 n v 2k\nV1 v 0 DC 1\n"
    s = solve_transitorio([Tramo(red("C1 n 0 1u\nR2 n 0 2k\nR3 n v 2k\nV1 v 0 DC 1\n"), F(0), None)],
                          "C1", EstadoInicial("permanente", circuito_previo=red(antes)))
    (t,) = s.tramos
    _redondeo(_x0(t), "1.25")
    _redondeo(F(t.xinf), "0.5")
    assert t.tau == m
    tabla = {0: "1.25", 1: "0.78", 2: "0.6", 5: "0.5"}       # oficial: 1,25 / 0,77 / 0,6 / 0,5
    for n, v in tabla.items():
        _redondeo(F(s.evalua(n * m)), v)
    _trunca(F(s.evalua(m)), "0.77")                          # la tabla trunca 0,776


# ---------------------------------------------------------------------------
# 14-15 T, problema 3 (= C i L, P3): píxel CCD, diodo con V_γ = 0,7 V y R_s = 10 Ω
# ---------------------------------------------------------------------------

def test_1415t_pixel_carga_y_descarga():
    carga = red("I1 0 o 1m\nR1 o 0 10k\nC1 o 0 1n\nD1 o k DF\nV1 k 0 DC 5.6\n")
    descarga = red("C1 o 0 1n\nD1 o 0 DF\n")
    md = {"D1": ModeloDiodo("D1", "VGAMMA_RS", F(7, 10), F(10))}
    s = solve_con_diodos([Tramo(carga, F(0), F(1)), Tramo(descarga, F(1), None)], "C1", md,
                         EstadoInicial("valor", F(0)), Traza())
    off, on, desc, *resto = s.tramos
    assert off.estados == {"D1": "OFF"} and on.estados == {"D1": "ON"}
    assert off.xinf == 10 and off.tau == 10 * u
    _redondeo(F(off.t_fin) / u, "9.94")                      # −10 µs·ln(3,7/10)
    _redondeo(F(on.xinf), "6.304")                           # 10 − 3,7·10k/10010 = 6,3037
    _redondeo(F(on.tau) * 10 ** 9, "9.99")                   # (10 Ω ∥ 10 kΩ)·1 nF ≈ 10 ns
    # amplitud del 2.º transitorio: 6,3037 − 6,3 = 3,7 mV; la resolución escribe 3·10⁻³ (trunca)
    _trunca(s.amplitud(1) * 1000, "3")
    # descarga por el diodo: tiende a V_γ = 0,7 V con τ = R_s·C = 10 ns y ahí se queda
    assert desc.estados == {"D1": "ON"} and desc.xinf == F(7, 10) and desc.tau == F(1, 10 ** 8)
    assert F(s.evalua(F(2))) == F(7, 10)


# ---------------------------------------------------------------------------
# Diodos + condensadores, problemas 1–4
# ---------------------------------------------------------------------------

def test_dc_p1():
    def c(pos):
        f = {1: "V1 s 0 DC 10\nR1 s a 1k\n", 2: "V2 s 0 DC 5\nR2 s a 2k\n"}[pos]
        return red(f + "D1 a o DF\nC1 o 0 1n\nR3 o 0 3k\n")
    md = {"D1": ModeloDiodo("D1", "VGAMMA", F(7, 10))}
    s = solve_con_diodos([Tramo(c(2), F(0), None)], "C1", md,
                         EstadoInicial("permanente", circuito_previo=c(1)), Traza())
    off, on = s.tramos
    assert _x0(off) == F("6.975") and off.estados == {"D1": "OFF"} and off.tau == 3 * u
    _redondeo(F(off.t_fin) / u, "1.45")
    assert on.estados == {"D1": "ON"} and on.xinf == F("2.58")
    _redondeo(F(on.tau) / u, "1.2")
    _redondeo(-s.amplitud(1), "1.72")


def _dc_p2(modelo):
    despues = red("C1 o k 1u\nVK k 0 DC 10\nRO o 0 2k\nD1 o d DF\nR1 d e 2k\nV1 e 0 DC 4\n")
    return solve_con_diodos([Tramo(despues, F(0), None)], "C1", {"D1": modelo},
                            EstadoInicial("valor", F(0)), Traza())


_MOD_P2 = {"VGAMMA": {"D1": ModeloDiodo("D1", "VGAMMA", F(7, 10))}, "IDEAL": {"D1": ModeloDiodo("D1", "IDEAL", F(0))}}
_DESPUES_P2 = "C1 o k 1u\nVK k 0 DC 10\nRO o 0 2k\nD1 o d DF\nR1 d e 2k\nV1 e 0 DC 4\n"


def test_dc_p2_resolucion_con_vgamma():
    s = _dc_p2(ModeloDiodo("D1", "VGAMMA", F(7, 10)))
    on, off = s.tramos
    assert on.estados == {"D1": "ON"} and off.estados == {"D1": "OFF"}
    assert on.tau == m and s.tension(red(_DESPUES_P2), 0, "o", "inf", _MOD_P2["VGAMMA"]) == F("2.35")   # v_o del motor
    _redondeo(-s.amplitud(0), "7.65")
    _redondeo(F(on.t_fin) / m, "1.2")                        # 1,18 ms
    assert off.tau == 2 * m and s.tension(red(_DESPUES_P2), 1, "o", "inf", _MOD_P2["VGAMMA"]) == 0
    _redondeo(s.tension(red(_DESPUES_P2), 1, "o", modelos=_MOD_P2["VGAMMA"]), "4.7")


def test_dc_p2_el_enunciado_dice_diodo_ideal():
    # «el diodo se supone ideal»: v_o = 2 + 8·e^(−t/1ms), t1 = ln 4 ms = 1,39 ms, luego 4·e
    s = _dc_p2(ModeloDiodo("D1", "IDEAL", F(0)))
    on, off = s.tramos
    md = _MOD_P2["IDEAL"]
    assert s.tension(red(_DESPUES_P2), 0, "o", "inf", md) == 2 and s.tension(red(_DESPUES_P2), 0, "o", modelos=md) == 10
    _redondeo(F(on.t_fin) / m, "1.386")
    _redondeo(s.tension(red(_DESPUES_P2), 1, "o", modelos=md), "4")


def test_dc_p3():
    c = red("V1 s 0 DC 10\nR1 s a 2k\nD1 a n DF\nC1 n 0 1u\nR2 n 0 2k\nD2 n b DF\nR3 b w 1k\nV2 w 0 DC 2\n")
    md = {d: ModeloDiodo(d, "VGAMMA", F(7, 10)) for d in ("D1", "D2")}
    a, b = solve_con_diodos([Tramo(c, F(0), None)], "C1", md, EstadoInicial("valor", F(0)), Traza()).tramos
    assert a.estados == {"D1": "ON", "D2": "OFF"} and b.estados == {"D1": "ON", "D2": "ON"}
    assert a.xinf == F("4.65") and a.tau == m
    _redondeo(F(a.t_fin) / m, "0.87")
    assert _x0(b) == pytest.approx(F("2.7"), abs=float(F(1, 10 ** 30)))
    assert b.xinf == F("3.675") and b.tau == F(1, 2000)


def test_dc_p4_norton_mal_paralelo():
    c = red("V1 s 0 DC 20\nR1 s a 1k\nD1 a n DF\nR2 n 0 2k\nC1 n 0 1u\nR3 n 0 2k\n"
            "D2 q n DF\nD3 n q DF\nR4 q 0 1k\n")
    md = {"D1": ModeloDiodo("D1", "VGAMMA", F(7, 10)), "D2": ModeloDiodo("D2", "VGAMMA", F(7, 10)),
          "D3": ModeloDiodo("D3", "VGAMMA", F(56, 10))}
    a, b = solve_con_diodos([Tramo(c, F(0), None)], "C1", md, EstadoInicial("valor", F(0)), Traza()).tramos
    assert a.estados["D3"] == "OFF" and b.estados["D3"] == "ON"
    assert a.xinf == F("9.65") and a.tau == F(1, 2000)
    _redondeo(F(a.t_fin) / m, "0.43")
    # zener en conducción: R_th = 0,5 kΩ ∥ 1 kΩ = 1/3 kΩ (la resolución pone 0,4 kΩ)
    assert b.xinf == F("8.3") and b.tau == F(1, 3000)


def test_dc_p4_cadena_de_la_resolucion_oraculo():
    """No es del motor: la resolución calcula el Norton con 0,4 kΩ y da 9,96 V."""
    _redondeo((F("9.65") / 500 + F("5.6") / 1000) * 400, "9.96")


# ---------------------------------------------------------------------------
# C i L, problema 7: RL con dos fuentes que cambian
# ---------------------------------------------------------------------------

def _p7(v1):
    return red(f"V1 a 0 DC {v1}\nR1 a b 1k\nL1 b c 1m\nR2 c d 1k\nV2 d 0 DC 2\n")


def test_cil_p7():
    s = solve_transitorio([Tramo(_p7(0), F(0), u / 2), Tramo(_p7(3), u / 2, u), Tramo(_p7(0), u, None)],
                          "L1", EstadoInicial("valor", F(0)))
    a, b, c = s.tramos
    assert all(t.tau == u / 2 for t in s.tramos)
    assert a.xinf == -m and _salto(a, m) == -2
    _redondeo(_x0(b) / m, "-0.63")
    _redondeo(-s.amplitud(1) / m, "-1.13")
    _redondeo(_salto(b, m), "2.26")
    _redondeo(_x0(c) / m, "0.08")
    _redondeo(_salto(c, m), "-2.17")                         # oficial −2,16 con i_L(1 µs) = 0,08


def test_cil_p7_cadena_de_la_resolucion_oraculo():
    """No es del motor: −2 − 0,08·2 = −2,16 V (la i_L redondeada de la resolución)."""
    _redondeo(-2 - F("0.08") * 2, "-2.16")


# ---------------------------------------------------------------------------
# Simbólicos: Ejercicios Condensadores, problemas 4 y 5 (con valores que cumplen sus datos)
# ---------------------------------------------------------------------------

def test_condensadores_p4_simbolico():
    R1, R2, R3, R4, C, V1, I2 = 3000, 1200, 3000, 6000, u, 10, 2 * m
    par = lambda a, b: F(a * b, a + b)
    assert par(R1, R4) == par(R3, R4) == 2 * par(R2, R4) and I2 * par(R2, R4) < F(V1 * R4, R1 + R4)
    t0, t1 = enunciado(10 * C * par(R2, R4)), enunciado(10 * C * par(R2, R4) + C * par(R3, R4))   # instantes del enunciado
    pos = {"a": f"V1 s 0 DC {V1}\nR1 s n {R1}\n", "b": f"I2 0 n {dec(I2)}\nR2 n 0 {R2}\n",
           "c": f"R3 n 0 {R3}\n"}
    c = lambda p: red(pos[p] + f"C1 n 0 1u\nR4 n 0 {R4}\n")
    s = solve_transitorio([Tramo(c("b"), F(0), t0), Tramo(c("c"), t0, t1), Tramo(c("a"), t1, None)],
                          "C1", EstadoInicial("permanente", circuito_previo=c("a")))
    vi, vb = oficial(F(V1 * R4, R1 + R4)), oficial(I2 * par(R2, R4))
    impresas = oficial([
        (t0 / 3, (vi - vb) * _exp(F(1, 3) * 10) + vb),
        (t0 + (t1 - t0) / 2, vb * _exp(F(1, 2))),
        (t1 + 2 * m, (vb * _exp(1) - vi) * _exp(F(2, 2)) + vi),
    ])
    for t, v in impresas:
        # la resolución toma e^(−10) ≈ 0 en t0: el error relativo queda bajo e^(−10)
        assert F(s.evalua(t)) == pytest.approx(v, abs=float(abs(vi) * F(5, 10 ** 5))), (float(t), float(s.evalua(t)), float(v))
    # i_C en t1+: V1/R1 − (I2/2)·e^(−1) (resultado simplificado de la resolución)
    _cerca(_salto(s.tramos[2], C), oficial(F(V1, R1) - I2 / 2 * _exp(1)), F(5, 10 ** 5))


def test_condensadores_p5_simbolico():
    R1, R2, R3, C, V1, I1, I2 = 2000, 1000, 1000, u, 5, m, 2 * m
    assert V1 + I1 * R1 > R2 * (I1 + I2) > I1 * R3
    t0, t1 = enunciado(7 * C * R2), enunciado(7 * C * R2 + 2 * C * R1)            # instantes del enunciado
    base = f"C1 n 0 1u\nI1 0 n {dec(I1)}\n"
    pos = {"A": f"R3 n 0 {R3}\n", "B": f"I2 0 n {dec(I2)}\nR2 n 0 {R2}\n", "C": f"V1 s 0 DC {V1}\nR1 s n {R1}\n"}
    c = lambda p: red(base + pos[p])
    s = solve_transitorio([Tramo(c("B"), F(0), t0), Tramo(c("C"), t0, t1), Tramo(c("A"), t1, None)],
                          "C1", EstadoInicial("permanente", circuito_previo=c("A")))
    a, b, d = s.tramos
    assert _x0(a) == oficial(I1 * R3) and a.xinf == oficial((I1 + I2) * R2) and a.tau == oficial(R2 * C)
    assert b.xinf == oficial(V1 + I1 * R1) and b.tau == oficial(R1 * C)
    _cerca(_x0(b), oficial((I1 + I2) * R2), F(1, 1000))      # «e^(−7) ≈ 0»
    _cerca(_x0(d), oficial(((I1 + I2) * R2 - (V1 + I1 * R1)) * _exp(2) + V1 + I1 * R1), F(1, 1000))
    assert d.xinf == oficial(R3 * I1) and d.tau == oficial(R3 * C)
    assert _salto(a, C) > 0 and _salto(b, C) > 0 and _salto(d, C) < 0   # signos de la gráfica


def dec(x) -> str:
    return str(Decimal(F(x).numerator) / Decimal(F(x).denominator))


#: 2026-11-29 (regla 11 revisada): lo que la prueba aún hace por su cuenta.
PARCIALES = {
    "0203 vo": "02/03 P: v_o = v_L + 1 kΩ·i_L lo suma la prueba con lo que da el motor",
    "11/12 P E_C": "E_C(∞) = ½·C·v_C(∞)² lo calcula la prueba",
}

DISCREPANCIAS = {
    "02/03 P": "v_L(2 µs+) −6,15 V oficial con i_L redondeada a 2,05 mA; motor −6,16 V",
    "C i L P2 (= 04/05 P)": "umbral del diodo 3,7 V (0,6 + 3 mal sumado) y t1 − t0 = 1,24 ms; "
                            "motor y examen: 3,6 V y 1,39 ms",
    "11/12 P": "el enunciado da I_G = 4 mA y la resolución usa 5 mA: v_C(∞) −2 → −4/3 V, "
               "i_C(0+) −6 → −5 mA, E_C(∞) 300 → 133 µJ",
    "12/13 P": "v_C(0) = 1,2 kΩ·5 mA escrito como 3 V (son 6 V): v_C = 1 + 2e → 1 + 5e, "
               "i_C −1 → −2,5 mA",
    "13/14 T": "v_C(τ) 0,77 V en la tabla (trunca 0,776)",
    "14-15 T (C i L P3)": "amplitud del 2.º transitorio 3·10⁻³ V (trunca 3,7 mV)",
    "D+C P2": "el enunciado supone diodo ideal y la resolución usa V_γ = 0,7 V "
              "(ideal: 2 + 8e, t1 = 1,39 ms, después 4e)",
    "D+C P4": "con el zener en conducción la resolución toma 0,5 kΩ ∥ 1 kΩ = 0,4 kΩ (es 1/3 kΩ): "
              "v_C(∞) 9,96 → 8,3 V y τ 0,4 → 0,333 ms",
    "C i L P7": "v_L(1 µs+) −2,16 V con i_L redondeada a 0,08 mA; motor −2,17 V",
}


def test_las_discrepancias_estan_declaradas():
    assert len(DISCREPANCIAS) == 9 and all(DISCREPANCIAS.values())
