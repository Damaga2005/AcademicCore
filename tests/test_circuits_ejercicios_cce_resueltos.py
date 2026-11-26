# SPDX-License-Identifier: MIT
# datos: local-only (§19.1, D17): transcripción de examen; no se distribuye
"""Problemas resueltos de CCE (BJT, MOS, diodos) como oráculos con procedencia.

Material aportado por el usuario el 2026-10-31 (no está en el repositorio; se
cita por SHA-256 y se transcriben los datos):

* ``Transistores_Resueltos.pdf`` (35 p., e0a3da6e…f09156c): problemas 4/5 de
  exámenes 02/03 P … 14-15 T con resolución manuscrita **y puntuación por
  apartado** (resolución de corrección; autoría no declarada en el PDF).
* ``Transistor_MOS_Resuelto.pdf`` (8 p., 1d2c7fa1…ea047b3a): problemas MOS 1-4
  resueltos a mano (los 3 y 2 son los de 12/13 T y 13/14 T).
* ``Ejercicios_Transistor_BJT.pdf`` (5 p., ac769e33…12de41): soluciones
  impresas («Sol: …») de los problemas 4 y 5; el 3 es el de 04/05 P.
* ``Ejercicios_Transistor_MOS.pdf`` (3 p., 33059188…a31de): enunciados (sin
  solución).
* ``Ejercicios_Diodes.pdf`` (3 p., 230318f6…548) y ``Ejercicios_Diodes_v2.pdf``
  (1 p., 5b1cbe00…414d07): enunciados y una resolución manuscrita del
  problema 2.
* ``Etapa_Amplificadora_en_Base_Comu.pdf`` (4 p., e87113ac…58cb) y
  ``Amplificador_BJT_Emissor_Comu_n.pdf`` (6 p., 3703ff47…5a14): deducciones
  simbólicas (base común; emisor común con ``R_e1`` sin desacoplar).

Cómo se contrasta (ninguna comprobación usa las fórmulas de la resolución):

* punto de trabajo BJT: red completa con el modelo de la asignatura
  (``V_BE,on`` + ``β·I_B``) en el MNA exacto **y** la calculadora
  ``calc_bjt_polarizacion`` cuando la topología es suya;
* pequeña señal: la red híbrido-π completa en el MNA (``g_m``, ``r_π`` desde
  el Q del motor);
* márgenes dinámicos: la red en gran señal con los condensadores como pilas
  (ver ``tests/_cce_red.py``), sin la recta de carga dinámica;
* MOS: ``calc_mos_q_rs`` (cuadrática) contra un Newton de producción
  (``solve_nonlinear_dc`` con el MOS de nivel 1) montado aquí;
* diodos: el motor a tramos ``solve_piecewise``.

Criterio con el valor oficial (redondeado a mano): ``redondeo`` exige
``|motor − oficial| ≤ ½`` unidad de su última cifra. Cuando la resolución
**trunca**, usa una aproximación de la asignatura (``I_E ≈ I_C``, ``β ≫ 1``,
``V_CE,sat ≈ 0``) o se equivoca, el test lo dice con nombre, reproduce el
valor oficial con esa misma aproximación y acota la diferencia con el motor.
Las discrepancias están en ``DISCREPANCIAS`` y en el gate (§3.1).
"""

from __future__ import annotations

import math
import sys
from decimal import Decimal
from fractions import Fraction as F
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from _cce_red import dec, margenes, resuelve  # noqa: E402

k = 1000
m = F(1, 1000)
u = F(1, 10 ** 6)
VT = F(25, 1000)


def _redondeo(valor, oficial: str) -> None:
    """``valor`` (en la unidad del oficial) redondea al texto oficial."""
    d = len(oficial.split(".")[1]) if "." in oficial else 0
    tol = F(1, 2 * 10 ** d)
    assert abs(F(valor) - F(oficial)) <= tol, f"motor {float(valor)} frente a oficial {oficial}"


def _trunca(valor, oficial: str) -> None:
    d = len(oficial.split(".")[1]) if "." in oficial else 0
    t = math.trunc(F(valor) * 10 ** d) / F(10 ** d)
    assert t == F(oficial), f"motor {float(valor)} truncado no da {oficial}"


def _ps_bjt(el, sq, q_="Q1"):
    ic = sq.ic(q_)
    beta = next(e[5] for e in el if e[1] == q_)
    return {q_: (F(beta) * VT / ic, ic / VT)}


# ---------------------------------------------------------------------------
# 02/03 P, problema 4: seguidor de emisor; diseño R, R_E para (5 mA, 4 V), β ≫ 1
# ---------------------------------------------------------------------------

def _p0203(r=64 * k, re=F(1200), beta=200):
    return [("V", "VCC", "vcc", "0", 15), ("R", "Rarr", "vcc", "b", r), ("R", "Rab", "b", "0", r),
            ("R", "RC", "vcc", "c", k), ("Q", "Q1", "b", "c", "e", beta, F(7, 10)),
            ("R", "RE", "e", "0", re), ("C", "C2", "e", "o"), ("R", "RL", "o", "0", 1800),
            ("S", "vi", "s", "0"), ("C", "C1", "s", "b")]


def test_0203_diseno_reproduce_el_punto_pedido():
    # oficial: R_E = 1,2 kΩ y R = 64 kΩ con I_E ≈ I_C (β ≫ 1) e I_BQ = I_CQ/β = 25 µA.
    # Con β = 200 el motor (I_E = (β+1)·I_B) queda a menos del 0,5 % de (5 mA, 4 V).
    s = resuelve(_p0203())
    assert abs(s.ic("Q1") / (5 * m) - 1) < F(5, 1000) and abs(s.vce("Q1") / 4 - 1) < F(5, 1000)


def test_0203_pequena_senal_y_resistencias():
    el = _p0203()
    ps = {"Q1": (F(1000), F(2, 10))}                       # oficial: r_π = 1 kΩ, g_m = 0,2 A/V
    p = resuelve(el, "ps", ps=ps)
    _redondeo(p.v["o"], "0.993")                           # G_V = Δv_o/Δv_i
    rin = -1 / p.i("vi")
    _redondeo(rin / k, "26")                               # 32 kΩ ∥ 145 kΩ
    ro = -1 / resuelve(el, "ps", ps=ps, quitar=("RL",), prueba="o").i("prueba")
    _redondeo(ro, "4.95")                                  # R_E ∥ r_π/(1+β)


def test_0203_margen_dinamico():
    md = margenes(_p0203(), "Q1", "o", F(2, 10))
    assert md["limita"] == "sat"
    _redondeo(md["MD"], "1.6")                             # oficial 1,59 V ≈ 1,6 V
    _redondeo(md["sat"]["dic"] / m, "2.2")                 # Δi_c,sat = 7,21 − 5 mA
    # A_max = MD/G_V = 1,6 V
    gv = resuelve(_p0203(), "ps", ps={"Q1": (F(1000), F(2, 10))}).v["o"]
    _redondeo(md["MD"] / gv, "1.6")


# ---------------------------------------------------------------------------
# 04/05 P, problema 4 (= Ejercicios BJT, problema 3): seguidor, β = 300
# ---------------------------------------------------------------------------

def _p0405(r2=40 * k, r3=40 * k, r4=2 * k, r1=100):
    el = [("V", "VCC", "vcc", "0", 15), ("R", "R2", "vcc", "b", r2), ("R", "R3", "b", "0", r3),
          ("Q", "Q1", "b", "vcc", "e", 300, F(7, 10)), ("R", "R4", "e", "0", r4),
          ("C", "C2", "e", "o"), ("R", "R5", "o", "0", 2 * k), ("C", "C1", "x", "b")]
    if r1:
        return el + [("S", "vs", "s", "0"), ("R", "R1", "s", "x", r1)]
    return el + [("S", "vs", "x", "0")]


def test_0405_punto_de_trabajo():
    s = resuelve(_p0405())
    _redondeo(s.ib("Q1") / u, "10.9")
    _redondeo(s.ic("Q1") / m, "3.3")
    _redondeo(s.vce("Q1"), "8.4")
    assert s.v["o"] == 0                                    # V_oQ = 0 (C2 bloquea)


def test_0405_pequena_senal():
    el = _p0405(r1=0)
    sq = resuelve(el)
    ps = _ps_bjt(el, sq)
    _redondeo(ps["Q1"][0] / k, "2.3")                      # r_π
    _redondeo(ps["Q1"][1] / m, "131")                      # g_m en mA/V
    _redondeo(resuelve(el, "ps", ps=ps).v["o"], "0.99")    # G_v con R1 = 0


def test_0405_margenes_dinamicos():
    md = margenes(_p0405(), "Q1", "o", F(1, 10), "R5")
    _redondeo(md["corte"]["dic"] / m, "3.28")
    _redondeo(md["sat"]["dic"] / m, "8.3")
    _redondeo(md["sat"]["dvo"], "8.3")
    _redondeo(md["sat"]["dio"] / m, "4.16")                 # oficial 4,15 = Δi_c·(R4∥R5)/R5
    _redondeo(md["sat"]["dic"] * k / (2 * k) / m, "4.15")
    # |Δv_o| y |Δi_o| de corte: el motor da 3,29 V y 1,645 mA (Δv_o = Δi_e·R4∥R5 con
    # i_e = (1+1/β)·i_c); la resolución escribe 3,28 V y 1,64 mA, es decir, i_e ≈ i_c.
    _redondeo(md["corte"]["dvo"], "3.29")
    _redondeo(md["corte"]["dio"] / m, "1.645")
    _redondeo(md["corte"]["dic"] * k, "3.28")
    _redondeo(md["corte"]["dic"] * k / (2 * k) / m, "1.64")


def test_0405_f_rediseno_cumple_el_punto_pedido():
    # oficial: con R2 = 100 kΩ, R3 = 294,4 kΩ y R4 = 4983 Ω → (V_CEQ, I_CQ) = (5 V, 2 mA)
    s = resuelve(_p0405(r2=100 * k, r3=F("294.4") * k, r4=4983))
    assert abs(s.vce("Q1") - 5) < F(1, 100) and abs(s.ic("Q1") / (2 * m) - 1) < F(2, 1000)


# ---------------------------------------------------------------------------
# 08/09 P, problema 5: base fija sin R_E
# ---------------------------------------------------------------------------

def _p0809p(rb=113 * k):
    return [("V", "VCC", "vcc", "0", 12), ("R", "RB", "vcc", "b", rb), ("R", "RC", "vcc", "c", 600),
            ("Q", "Q1", "b", "c", "0", 100, F(7, 10)), ("C", "CL", "c", "o"),
            ("R", "RL", "o", "0", 600), ("S", "vs", "s", "0"), ("C", "CB", "s", "b")]


def test_0809p_polarizacion_pequena_senal_y_margen():
    el = _p0809p()
    s = resuelve(el)
    assert s.ib("Q1") == F(1, 10 ** 4)                      # R_B = 113 kΩ da I_BQ = 0,1 mA exacta
    _redondeo(s.ic("Q1") / m, "10")
    _redondeo(s.vce("Q1"), "6")
    ps = _ps_bjt(el, s)
    _redondeo(ps["Q1"][0], "250")
    _redondeo(ps["Q1"][1], "0.4")
    _redondeo(resuelve(el, "ps", ps=ps).v["o"], "-120")
    md = margenes(el, "Q1", "o", F(2, 10))
    _redondeo(md["corte"]["dvo"], "3")
    _redondeo(md["MD"], "3")
    # saturación: la resolución da 6 V (hasta V_CE = 0); con V_CE,sat = 0,2 V son 5,8 V.
    assert md["sat"]["dvo"] == F(58, 10)


# ---------------------------------------------------------------------------
# 08/09 T, problema 5: divisor, R_E desacoplada, salida en colector sin carga
# ---------------------------------------------------------------------------

def _p0809t():
    return [("V", "VCC", "vcc", "0", 15), ("R", "R1", "vcc", "b", 400 * k), ("R", "R2", "b", "0", 100 * k),
            ("R", "Rc", "vcc", "c", 5 * k), ("Q", "Q1", "b", "c", "e", 100, F(7, 10)),
            ("R", "Re", "e", "0", k), ("C", "C2", "e", "0"), ("S", "vi", "s", "0"), ("C", "C1", "s", "b")]


def test_0809t_completo():
    el = _p0809t()
    s = resuelve(el)
    _redondeo(s.ib("Q1") / u, "12.7")
    _redondeo(s.ic("Q1") / m, "1.27")
    # V_CEQ: el motor da 7,36 V; la resolución, 7,38 V = 15 − 6 kΩ·I_C (I_E ≈ I_C)
    _redondeo(s.vce("Q1"), "7.363")
    _redondeo(15 - 6 * k * s.ic("Q1"), "7.38")
    ps = _ps_bjt(el, s)
    _redondeo(ps["Q1"][0] / k, "1.97")
    p = resuelve(el, "ps", ps=ps)
    _redondeo(p.v["c"], "-254")                            # oficial −253,8 ≈ −250 (r_π redondeada)
    _redondeo(-1 / p.i("vi") / k, "1.92")                  # R_i = R1∥R2∥r_π
    _redondeo(-1 / resuelve(el, "ps", ps=ps, prueba="c").i("prueba") / k, "5")  # R_o = R_c
    md = margenes(el, "Q1", "c", F(2, 10))
    _redondeo(md["corte"]["dvo"], "6.35")
    assert md["limita"] == "corte"
    # saturación: 7,18 V oficial = V_CEQ(7,38) − 0,2; con el V_CEQ exacto del motor, 7,16 V
    _redondeo(md["sat"]["dvo"], "7.16")


# ---------------------------------------------------------------------------
# 09/10 P, problema 4: divisor 200k/200k sin R_E
# ---------------------------------------------------------------------------

def _p0910(beta=100):
    return [("V", "VCC", "vcc", "0", 15), ("R", "Ra", "vcc", "b", 200 * k), ("R", "Rb", "b", "0", 200 * k),
            ("R", "RC", "vcc", "c", k), ("Q", "Q1", "b", "c", "0", beta, F(7, 10)),
            ("C", "Co", "c", "o"), ("R", "RL", "o", "0", k),
            ("S", "vs", "s", "0"), ("R", "RS", "s", "x", 50), ("C", "Ci", "x", "b")]


def test_0910_completo():
    el = _p0910()
    s = resuelve(el)
    _redondeo(s.ib("Q1") / u, "68")
    _redondeo(s.ic("Q1") / m, "6.8")
    _redondeo(s.vce("Q1"), "8.2")
    # β_max = 217: con 217 sigue en activa (V_CE ≥ 0,2 V), con 218 ya no
    assert resuelve(_p0910(217)).vce("Q1") >= F(2, 10) > resuelve(_p0910(218)).vce("Q1")
    ps = _ps_bjt(el, s)
    _redondeo(ps["Q1"][0], "368")
    p = resuelve(el, "ps", ps=ps)
    _redondeo(p.v["o"] / p.v["b"], "-136")                 # G'_V = Δv_o/Δv_i
    _redondeo(p.v["o"], "-120")                            # G_V = Δv_o/Δv_s


# ---------------------------------------------------------------------------
# 10/11 T, problema 4: divisor, R_E = 150 Ω sin desacoplar
# ---------------------------------------------------------------------------

def _p1011t():
    return [("V", "VCC", "vcc", "0", 15), ("R", "R1", "vcc", "b", 600 * k), ("R", "R2", "b", "0", 300 * k),
            ("R", "RC", "vcc", "c", 5 * k), ("Q", "Q1", "b", "c", "e", 100, F(7, 10)),
            ("R", "RE", "e", "0", 150), ("C", "CL", "c", "o"), ("R", "RL", "o", "0", 20 * k),
            ("S", "vg", "s", "0"), ("C", "CB", "s", "b")]


def test_1011t_completo():
    el = _p1011t()
    s = resuelve(el)
    _redondeo(s.ib("Q1") / u, "20")
    _redondeo(s.ic("Q1") / m, "2")
    _redondeo(s.i("RE") / m, "2.02")
    _redondeo(s.vce("Q1"), "4.7")
    ps = _ps_bjt(el, s)
    _redondeo(ps["Q1"][0] / k, "1.25")
    _redondeo(ps["Q1"][1], "0.08")
    _redondeo(resuelve(el, "ps", ps=ps).v["o"], "-24.4")
    md = margenes(el, "Q1", "o", F(2, 10))
    _redondeo(md["corte"]["dvo"], "8")
    # saturación: la resolución da 4,52 V llevando v_CE hasta 0 (i_c,sat = 3,13 mA); con
    # V_CE,sat = 0,2 V el motor da 4,34 V. El MD oficial (4,52 V) sobrestima un 4 %.
    _redondeo(md["sat"]["dvo"], "4.34")
    assert md["MD"] == md["sat"]["dvo"]


# ---------------------------------------------------------------------------
# 10-11 P, problema 4 (= Ejercicios BJT, problema 5 con C_E): base fija + R_E
# ---------------------------------------------------------------------------

def _p1011p(con_ce=False, rb=464 * k):
    el = [("V", "VCC", "vcc", "0", 12), ("R", "RB", "vcc", "b", rb), ("R", "RC", "vcc", "c", 2 * k),
          ("Q", "Q1", "b", "c", "e", 100, F(7, 10)), ("R", "RE", "e", "0", k),
          ("C", "CL", "c", "o"), ("R", "RL", "o", "0", 2 * k),
          ("S", "vs", "s", "0"), ("C", "CB", "s", "b")]
    return el + [("C", "CE", "e", "0")] if con_ce else el


def test_1011p_y_hoja_bjt_p5():
    el = _p1011p()
    s = resuelve(el)
    assert s.ib("Q1") == F(2, 10 ** 5)                      # R_B = 464 kΩ da I_B = 20 µA exacta
    _redondeo(s.vce("Q1"), "5.98")                          # «5,98 V ≈ 6 V»
    ps = _ps_bjt(el, s)
    _redondeo(ps["Q1"][0] / k, "1.25")
    _redondeo(resuelve(el, "ps", ps=ps).v["o"], "-0.98")   # sin C_E
    md = margenes(el, "Q1", "o", F(2, 10))
    _redondeo(md["MD"], "2")
    assert md["limita"] == "corte"
    # hoja de ejercicios BJT, problema 5 (con C_E): Sol R_B = 464 kΩ, 6 V, −80, MD = 2 V
    el = _p1011p(con_ce=True)
    s = resuelve(el)
    _redondeo(s.vce("Q1"), "6")
    _redondeo(resuelve(el, "ps", ps=_ps_bjt(el, s)).v["o"], "-80")
    _redondeo(margenes(el, "Q1", "o", F(2, 10))["MD"], "2")


# ---------------------------------------------------------------------------
# 11/12 T, problema 4 (= Ejercicios BJT, problema 4, «Sol» impresas)
# ---------------------------------------------------------------------------

def _p1112t():
    return [("V", "VCC", "vcc", "0", 10), ("R", "R1", "vcc", "b", 400 * k), ("R", "R2", "b", "0", 400 * k),
            ("R", "RC", "vcc", "c", 3 * k), ("Q", "Q1", "b", "c", "e", 100, F(7, 10)),
            ("R", "RE", "e", "0", 2300), ("C", "CE", "e", "0"), ("C", "CL", "c", "o"),
            ("R", "RL", "o", "0", 6 * k), ("S", "vs", "s", "0"), ("R", "RS", "s", "x", k),
            ("C", "CB", "x", "b")]


def test_1112t_y_hoja_bjt_p4():
    el = _p1112t()
    s = resuelve(el)
    _redondeo(s.ib("Q1") / u, "10")
    _redondeo(s.ic("Q1") / m, "1")
    _redondeo(s.vce("Q1"), "4.7")
    ps = _ps_bjt(el, s)
    _redondeo(ps["Q1"][0] / k, "2.5")
    _redondeo(ps["Q1"][1], "0.04")
    p = resuelve(el, "ps", ps=ps)
    _redondeo(p.v["o"] / p.v["b"], "-80")
    _redondeo(p.v["o"], "-57")
    _redondeo(p.v["x"] / (p.i("RS")) / k, "2.48")          # R_i: oficial 2,47 kΩ con r_π = 2,5 kΩ
    from academic_core.domain.circuits.circuits.polarizacion_bjt import calc_bjt_polarizacion
    r = calc_bjt_polarizacion("10 V", "3 kohm", "100", rb="400 kohm", re="2.3 kohm",
                              topologia="divisor", r2="400 kohm", vbe="0.7 V")
    assert abs(r.valor["IC"] - dec(s.ic("Q1"))) < Decimal("1e-25")
    assert abs(r.valor["VCE"] - dec(s.vce("Q1"))) < Decimal("1e-25")


# ---------------------------------------------------------------------------
# 12/13 P, problema 4: divisor, R_E = 450 Ω sin desacoplar, β = 200
# ---------------------------------------------------------------------------

def _p1213p():
    return [("V", "VCC", "vcc", "0", 8), ("R", "R1", "vcc", "b", 80 * k), ("R", "R2", "b", "0", 48 * k),
            ("R", "RC", "vcc", "c", 1200), ("Q", "Q1", "b", "c", "e", 200, F(6, 10)),
            ("R", "RE", "e", "0", 450), ("C", "CC", "c", "o"), ("R", "RL", "o", "0", 6 * k),
            ("S", "vg", "s", "0"), ("C", "CB", "s", "b")]


def test_1213p_completo():
    el = _p1213p()
    s = resuelve(el)
    _redondeo(s.ib("Q1") / u, "20")
    _redondeo(s.ic("Q1") / m, "4")
    _redondeo(s.vce("Q1"), "1.4")
    ps = _ps_bjt(el, s)
    _redondeo(ps["Q1"][0] / k, "1.25")
    _redondeo(ps["Q1"][1], "0.16")
    _redondeo(resuelve(el, "ps", ps=ps).v["o"], "-2.18")


# ---------------------------------------------------------------------------
# 14-15 T, problema 4: base fija + R_E desacoplada
# ---------------------------------------------------------------------------

def _p1415t(rb=829 * k):
    return [("V", "VCC", "vcc", "0", 10), ("R", "RB", "vcc", "b", rb), ("R", "RC", "vcc", "c", 3 * k),
            ("Q", "Q1", "b", "c", "e", 100, F(7, 10)), ("R", "RE", "e", "0", k), ("C", "CE", "e", "0"),
            ("C", "CL", "c", "o"), ("R", "RL", "o", "0", 6 * k),
            ("S", "vs", "s", "0"), ("R", "RS", "s", "x", k), ("C", "CB", "x", "b")]


def test_1415t_completo():
    el = _p1415t()
    s = resuelve(el)
    assert s.ib("Q1") == F(1, 10 ** 5)                      # R_B = 829 kΩ da I_B = 10 µA exacta
    _redondeo(s.i("RE") / m, "1.01")
    _redondeo(s.vce("Q1"), "5.99")
    ps = _ps_bjt(el, s)
    _redondeo(ps["Q1"][0] / k, "2.5")
    p = resuelve(el, "ps", ps=ps)
    _redondeo(p.v["o"] / p.v["b"], "-80")
    md = margenes(el, "Q1", "o", F(2, 10))
    _redondeo(md["corte"]["dvo"], "2")
    _redondeo(md["sat"]["dvo"], "5.8")
    _redondeo(md["MD"], "2")


# ---------------------------------------------------------------------------
# MOS (I_D = (k/2)(V_GS − V_T)²; la calculadora usa K = k/2)
# ---------------------------------------------------------------------------

def _mos_newton(vdd, rg1, rg2, rd, rs, K, vt):
    """Newton de producción con el MOS de nivel 1 (independiente de la cuadrática)."""
    from academic_core.domain.circuits.circuit import Circuit, Component
    from academic_core.domain.circuits.mna.nonlinear import NonlinearStatus, solve_nonlinear_dc
    from academic_core.domain.circuits.units import Quantity, Unit, parse_unit
    kp_dim, lam_dim, adim = (-2, -4, 6, 3, 0, 0, 0), (-1, -2, 3, 1, 0, 0, 0), (0,) * 7
    V = lambda x: Quantity(dec(x), parse_unit("V"))
    R = lambda x: Quantity(dec(x), parse_unit("ohm"))
    c = Circuit("mos")
    c.add(Component("V1", "V", V(vdd), {"+": "vdd", "-": "0"}))
    c.add(Component("R1", "R", R(rg1), {"1": "vdd", "2": "g"}))
    c.add(Component("R2", "R", R(rg2), {"1": "g", "2": "0"}))
    c.add(Component("R3", "R", R(rd), {"1": "vdd", "2": "d"}))
    s = "0"
    if rs:
        s = "s"
        c.add(Component("R4", "R", R(rs), {"1": "s", "2": "0"}))
    c.add(Component("M1", "M", None, {"D": "d", "G": "g", "S": s, "B": "0"}, parameters={
        "polarity": "NMOS", "Kp": Quantity(dec(2 * F(K)), Unit("A/V2", "A", "", kp_dim, Decimal(1))),
        "Vto": V(vt), "Lambda": Quantity(Decimal(0), Unit("1/V", "V", "", lam_dim, Decimal(1))),
        "Phi": V(F(6, 10)), "Gamma": Quantity(Decimal(0), Unit("1", "1", "", adim, Decimal(1)))}))
    r = solve_nonlinear_dc(c)
    assert r.status == NonlinearStatus.CONVERGED
    v = {n.node: F(n.voltage.value) for n in r.node_voltages}
    v.setdefault("0", F(0))
    v.setdefault("s", F(0))
    return {"ID": (vdd - v["d"]) / F(rd), "VGS": v["g"] - v[s], "VDS": v["d"] - v[s]}


def _ig(a, b) -> None:
    """Igualdad salvo las 28 cifras con que se guardan los valores de los componentes."""
    assert abs(F(a) - F(b)) <= abs(F(b)) / 10 ** 20, (float(a), float(b))


def _cerca(a, b, rel=F(1, 10 ** 6)):
    assert abs(F(a) - F(b)) <= rel * abs(F(b)), (float(a), float(b))


def _mos_ps(rgs, rd, rl, gm, rsig=None, rs_sin=None):
    """Fuente común: G_v = v_o/v_i y G'_v = v_o/v_s en el MNA."""
    el = [("R", "RG", "g", "0", rgs), ("M", "M1", "g", "d", "s"), ("R", "RD", "d", "0", rd)]
    el += [("R", "RS1", "s", "0", rs_sin)] if rs_sin else [("V", "corto", "s", "0", 0)]
    if rl:
        el.append(("R", "RL", "d", "0", rl))
    el += [("S", "vs", "x", "0"), ("R", "Rsig", "x", "g", rsig)] if rsig else [("S", "vs", "g", "0")]
    p = resuelve(el, "ps", ps={"M1": gm})
    return p.v["d"] / p.v["g"], p.v["d"] / p.v["x" if rsig else "g"]


def test_mos_p1():
    from academic_core.domain.circuits.circuits.dispositivos_ext import calc_mos_q_rs
    r = calc_mos_q_rs("24 V", "500 kohm", "100 kohm", "1.2 kohm", "220 ohm", "0.01", "1 V")
    assert r.sello.veredicto == "verificado" and r.valor["region"] == "saturación"
    n = _mos_newton(24, 500 * k, 100 * k, 1200, 220, F(1, 100), 1)
    _cerca(r.valor["ID"], n["ID"])
    _redondeo(F(r.valor["VGS"]), "1.96")
    _trunca(F(r.valor["ID"]) / m, "9.2")                   # 9,258 mA: la resolución trunca
    # V_DS: oficial 10,9 V sale de la I_D truncada (24 − 1,42 kΩ·9,2 mA = 10,94 V); motor 10,85 V
    _redondeo(F(r.valor["VDS"]), "10.85")
    _redondeo(24 - 1420 * F("9.2") * m, "10.9")
    gm = F(r.valor["gm"])
    _redondeo(gm / m, "19.2")
    g, g2 = _mos_ps(F(500 * k * 100 * k, 600 * k), 1200, 500, gm, rsig=10 * k)
    _redondeo(g, "-6.8")
    _redondeo(g2, "-6.1")


def test_mos_p2_1314t():
    # K = k/2 = 0,2 mA/V²; I_DQ = 1 mA (V_DQ = 10 V con R_D = 10 kΩ)
    from academic_core.domain.circuits.circuits.dispositivos_ext import calc_mos_diseno
    d = calc_mos_diseno("1 mA", "20 V", "10 kohm", "2.7639320225 kohm", "0.0002", "1 V")
    vgs = F(d.valor["VGSQ"])
    _trunca(vgs, "3.23")                                    # 1 + √5 = 3,236: la resolución trunca
    rs = (6 - vgs) / m                                      # Thévenin: 6 V, 420 kΩ
    _redondeo(rs / k, "2.76")                               # oficial 2,77 kΩ (con V_GS = 3,23)
    _redondeo((6 - F("3.23")) / m / k, "2.77")
    n = _mos_newton(20, F("1.4") * 10 ** 6, F("0.6") * 10 ** 6, 10 * k, rs, F(2, 10 ** 4), 1)
    _cerca(n["ID"], m, F(1, 10 ** 5))
    # V_DSQ: oficial 6,77 V = 20 − 1 mA·13,23 kΩ, que suma V_GS (3,23) en vez de R_S (2,77 kΩ).
    # Con R_S = 2,76 kΩ el motor da 7,24 V; la conclusión (saturación) no cambia.
    _redondeo(n["VDS"], "7.24")
    assert n["VDS"] > n["VGS"] - 1
    gm = 2 * F(2, 10 ** 4) * (vgs - 1)
    _redondeo(gm / m, "0.9")
    # |G_v| = 5 → R_S1: oficial 888 Ω con g_m = 0,9 mA/V; con g_m exacta, 882 Ω
    rs1 = (10 * k * gm - 5) / (5 * gm)
    _redondeo(rs1, "882")
    g, _ = _mos_ps(420 * k, 10 * k, None, gm, rs_sin=rs1)
    assert abs(g + 5) < F(1, 10 ** 20)
    _redondeo((9 - 5) / (5 * F(9, 10 ** 4)), "888.9")


def test_mos_p3_1213t():
    from academic_core.domain.circuits.circuits.dispositivos_ext import calc_mos_q_rs
    r = calc_mos_q_rs("12 V", "8 kohm", "4 kohm", "300 ohm", "100 ohm", "0.025", "2 V")
    assert r.sello.veredicto == "verificado"
    n = _mos_newton(12, 8 * k, 4 * k, 300, 100, F(25, 1000), 2)
    _cerca(r.valor["ID"], n["ID"])
    _redondeo(F(r.valor["VGS"]), "2.7")
    # I_D: la resolución eleva al cuadrado V_GS ya redondeada (2,7 V) → 12,25 mA;
    # con V_GS = 2,7166 V el motor da 12,84 mA (+4,8 %). Arrastra V_DS, g_m y las ganancias.
    assert F(25, 1000) * F(7, 10) ** 2 == F("12.25") * m
    _redondeo(F(r.valor["ID"]) / m, "12.83")
    _redondeo(F(r.valor["VDS"]), "6.87")                    # oficial 7,1 V
    gm = F(r.valor["gm"])
    _redondeo(gm / m, "35.8")                               # oficial 35 mA/V
    g, _ = _mos_ps(F(8 * k * 4 * k, 12 * k), 300, 600, gm)
    _redondeo(g, "-7.2")                                    # oficial −7
    a, _ = _mos_ps(F(8 * k * 4 * k, 12 * k), 300, None, gm)
    _redondeo(a, "-10.7")                                   # oficial −10,5 (con g_m = 35 mA/V)
    _redondeo(-300 * F(600, 900) * F(35, 1000), "-7")       # la cadena oficial, reproducida
    _redondeo(-300 * F(35, 1000), "-10.5")


def test_mos_p4():
    # R_G2 = 100 kΩ para V_GSQ = 4 V; I_DQ = 40 mA; R_D = 250 Ω; g_m = 40 mA/V; −8 y −4
    n = _mos_newton(24, 500 * k, 100 * k, 250, None, F(1, 100), 2)
    assert abs(n["VGS"] - 4) < F(1, 10 ** 9)
    _cerca(n["ID"], 40 * m)
    _cerca(n["VDS"], 14)
    gm = 2 * F(1, 100) * (n["VGS"] - 2)
    _cerca(gm, 40 * m)
    g, g2 = _mos_ps(F(500 * k * 100 * k, 600 * k), 250, k, gm, rsig=83 * k)
    _redondeo(g, "-8")
    _redondeo(g2, "-4")


def test_mos_1112p():
    from academic_core.domain.circuits.circuits.dispositivos_ext import calc_mos_diseno
    d = calc_mos_diseno("1 mA", "20 V", "10 kohm", "5 kohm", "0.0001", "1 V", rg_total="3.6907 Mohm")
    _redondeo(F(d.valor["VGSQ"]), "4.16")
    rg2 = 2 * 10 ** 6 * F(d.valor["VG"]) / (20 - F(d.valor["VG"]))   # R_G1 = 2 MΩ fija
    _redondeo(rg2 / 10 ** 6, "1.69")
    n = _mos_newton(20, 2 * 10 ** 6, rg2, 10 * k, 5 * k, F(1, 10 ** 4), 1)
    _cerca(n["ID"], m, F(1, 10 ** 5))
    _redondeo(n["VDS"], "5")
    gm = 2 * F(1, 10 ** 4) * (F(d.valor["VGSQ"]) - 1)
    _redondeo(gm / m, "0.63")
    # d) el enunciado manda suponer g_m = 1 mA/V → G_v = −5. La resolución usa 0,63 mA/V (−3,15).
    g, _ = _mos_ps(F(1, 1), 10 * k, 10 * k, m)
    assert g == -5
    _redondeo(-5 * k * F(63, 10 ** 5), "-3.15")


# ---------------------------------------------------------------------------
# Diodos, problema 2 (resolución manuscrita de Ejercicios_Diodes_v2.pdf)
# ---------------------------------------------------------------------------

def _diodo_p2(ig, rs, rz):
    from academic_core.domain.circuits.circuits import spice as SP
    from academic_core.domain.circuits.circuits.tramos import ModeloDiodo, solve_piecewise
    net = (f"diodos-p2\nI1 0 n DC {dec(ig)}\nR1 n 0 5\nR2 n o 5\nD1 a o DF\nD2 o a DZ\n"
           "V1 p a DC 5\nR3 p 0 10\n.model DF D\n.model DZ D\n.end\n")
    c, _ = SP.parse_spice(net)
    md = {"D1": ModeloDiodo("D1", "VGAMMA_RS" if rs else "VGAMMA", F(1), F(rs)),
          "D2": ModeloDiodo("D2", "VGAMMA_RS" if rz else "VGAMMA", F(20), F(rz))}
    s = solve_piecewise(c, md)
    estado = {("ON", "OFF"): "directa", ("OFF", "ON"): "zener", ("OFF", "OFF"): "corte"}[
        (s.estados["D1"], s.estados["D2"])]
    return estado, F(s.solucion.tensiones["o"])


@pytest.mark.parametrize("ig", ["-5", "-2", "-1.3", "-1.1", "0", "2", "2.9", "3.1", "4", "8"])
def test_diodos_p2_resolucion_manuscrita_con_rs_rz_nulas(ig):
    # La resolución da V_o = 2,5·I_g − 3 (I_g < −6/5), 5·I_g (corte), 2,5·I_g + 7,5 (I_g > 3):
    # coincide con el motor SOLO si R_s = R_z = 0.
    ig = F(ig)
    esperado = (("directa", F(5, 2) * ig - 3) if ig < F(-6, 5) else
                ("zener", F(5, 2) * ig + F(15, 2)) if ig > 3 else ("corte", 5 * ig))
    assert _diodo_p2(ig, 0, 0) == esperado


@pytest.mark.parametrize("ig", ["-5", "-1.3", "0", "3.1", "8"])
def test_diodos_p2_con_las_resistencias_del_enunciado(ig):
    # El enunciado da R_s = 2 Ω y R_z = 5 Ω: V_o = (30/11)(I_g − 1) en directa y 3·I_g + 6
    # en zener; los puntos de cambio (−6/5 A y 3 A) no se mueven. La resolución las omite.
    ig = F(ig)
    esperado = (("directa", F(30, 11) * (ig - 1)) if ig < F(-6, 5) else
                ("zener", 3 * ig + 6) if ig > 3 else ("corte", 5 * ig))
    assert _diodo_p2(ig, 2, 5) == esperado


# ---------------------------------------------------------------------------
# Deducciones simbólicas: base común y emisor común con R_e1
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("beta, rpi, rc, re, rs", [(100, 2500, 3000, 1000, 50), (37, 813, 4700, 220, 600)])
def test_base_comun_formulas_de_la_deduccion(beta, rpi, rc, re, rs):
    gm = F(beta) / rpi
    el = [("R", "RE", "in", "0", re), ("Q", "Q1", "0", "c", "in", beta, 0), ("R", "RC", "c", "0", rc),
          ("S", "vi", "in", "0")]
    p = resuelve(el, "ps", ps={"Q1": (rpi, gm)})
    _ig(p.v["c"], F(beta) * rc / rpi)                                   # G_v = β·R_C/r_π
    rin = 1 / (1 / F(re) + F(beta + 1) / rpi)
    _ig(-1 / p.i("vi"), rin)                                            # R_E ∥ r_π/(1+β)
    _ig(-1 / resuelve(el, "ps", ps={"Q1": (rpi, gm)}, prueba="c").i("prueba"), rc)   # r_out = R_C
    # ganancia completa con R_s y R_L: ΔV_L = β·R_C∥R_L/(r_π + (1+β)R') · Δv'·…
    rl = 2 * rc
    el2 = [("S", "vs", "x", "0"), ("R", "Rs", "x", "in", rs)] + el[:-1] + [("R", "RL", "c", "0", rl)]
    p2 = resuelve(el2, "ps", ps={"Q1": (rpi, gm)})
    rp = F(rs * re, rs + re)
    vth = F(re, rs + re)
    _ig(p2.v["c"], F(beta) * F(rc * rl, rc + rl) / (rpi + (beta + 1) * rp) * vth)


def test_emisor_comun_formulas_del_documento():
    # Amplificador_BJT_Emissor_Comú: I_BQ, V_CEQ, G_U y la recta dinámica con R_e1 sin desacoplar
    VCC, RA, RB, RC, RL, RS, RE1, RE2, beta, vbe = 12, 47 * k, 10 * k, 2200, 4700, 600, 270, 1000, 150, F(7, 10)
    el = [("V", "VCC", "vcc", "0", VCC), ("R", "RA", "vcc", "b", RA), ("R", "RB", "b", "0", RB),
          ("R", "RC", "vcc", "c", RC), ("Q", "Q1", "b", "c", "e", beta, vbe), ("R", "Re1", "e", "e2", RE1),
          ("R", "Re2", "e2", "0", RE2), ("C", "Ce", "e2", "0"), ("C", "CL", "c", "o"),
          ("R", "RL", "o", "0", RL), ("S", "vi", "s", "0"), ("R", "Rs", "s", "x", RS), ("C", "CB", "x", "b")]
    s = resuelve(el)
    rab = F(RA * RB, RA + RB)
    ib = (F(VCC * RB, RA + RB) - vbe) / (rab + (RE1 + RE2) * (1 + beta))
    _ig(s.ib("Q1"), ib)
    _ig(s.vce("Q1"), VCC - RC * beta * ib - (beta + 1) * ib * (RE1 + RE2))
    rpi = beta * VT / s.ic("Q1")
    p = resuelve(el, "ps", ps=_ps_bjt(el, s))
    rcl = F(RC * RL, RC + RL)
    gu = -rcl * beta * (rab / (RS + rab)) / (F(RS) * rab / (RS + rab) + rpi + RE1 * (1 + beta))
    _ig(p.v["o"], gu)
    md = margenes(el, "Q1", "o", F(2, 10))
    rac = rcl + (1 + F(1, beta)) * RE1
    _ig(md["corte"]["dvo"], s.ic("Q1") * rcl)
    _ig(md["sat"]["dvo"], (s.vce("Q1") - F(2, 10)) / rac * rcl)


DISCREPANCIAS = {
    "02/03 P": "ninguna fuera de redondeo (diseño con β ≫ 1, declarado por el enunciado)",
    "04/05 P": "|Δv_o| y |Δi_o| de corte 3,28 V y 1,64 mA oficiales (i_e ≈ i_c); motor 3,29 V y 1,645 mA; "
               "|Δi_o| de saturación 4,15 mA oficial, motor 4,16 mA",
    "08/09 P": "MD de saturación 6 V oficial (hasta V_CE = 0); con V_CE,sat = 0,2 V, 5,8 V",
    "08/09 T": "V_CEQ 7,38 V oficial (I_E ≈ I_C); motor 7,363 V; saturación 7,18 → 7,16 V",
    "10/11 T": "MD 4,52 V oficial (v_CE hasta 0); con V_CE,sat = 0,2 V, 4,34 V (−4 %)",
    "12/13 T (MOS P3)": "I_D 12,25 mA oficial (V_GS redondeada antes de elevar); motor 12,84 mA; "
                        "arrastra V_DS (7,1 → 6,87 V), g_m (35 → 35,8 mA/V), G (−7 → −7,2), A (−10,5 → −10,7)",
    "13/14 T (MOS P2)": "V_DSQ 6,77 V oficial (suma V_GS en lugar de R_S); motor 7,24 V. "
                        "R_S1 888 Ω con g_m redondeada; 882 Ω exacta",
    "11/12 P (MOS)": "d) el enunciado fija g_m = 1 mA/V (G_v = −5); la resolución usa 0,63 mA/V (−3,15)",
    "MOS P1": "I_D 9,2 mA oficial truncada (9,258 mA) y V_DS 10,9 V calculada con ella (motor 10,85 V)",
    "Diodos P2 (v2)": "la resolución manuscrita omite R_s = 2 Ω y R_z = 5 Ω del enunciado",
}


def test_las_discrepancias_estan_declaradas():
    assert len(DISCREPANCIAS) == 10 and all(DISCREPANCIAS.values())
