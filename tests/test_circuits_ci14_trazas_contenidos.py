# SPDX-License-Identifier: MIT
"""CI-14 (§16.1), 2026-11-27: lo que las trazas de los solvers tenían que traer y no traían.

Cada prueba compara con un oráculo **escrito aparte** del solver: matrices y ecuaciones a mano,
Cramer con ``Fraction``, la fórmula de la línea con ``complex`` de Python. Además fija los cuatro
defectos hallados al hacerlo: la KCL de nodos sin operadores, la superposición que no era exacta,
el transitorio con ``/1/1000`` sin paréntesis y el BJT que en saturación daba la VCE de activa.
"""

from __future__ import annotations

import cmath
import math
from decimal import Decimal
from fractions import Fraction as F

import pytest

from academic_core.domain.circuits.circuits.metodo_comun import ecuacion_de_fila, paso_sistema
from academic_core.domain.circuits.circuits.pasos import Traza
from academic_core.domain.circuits.circuits.solver import resolver_dc
from academic_core.domain.circuits.circuits.spice import parse_spice

PUENTE = "br\nV1 A 0 12\nR1 A B 1k\nR2 B 0 2k\nR3 B C 3k\nR4 C 0 1k\nR5 A C 4k\n.end\n"


def _paso(inf, empieza):
    (p,) = [p for p in inf.traza.pasos if p.regla.startswith(empieza)]
    return p


# -- DC: matrices y ecuaciones -------------------------------------------------------------
def test_matriz_nodal_del_puente_a_mano():
    p = _paso(resolver_dc(parse_spice(PUENTE)[0], metodo="NODAL"), "matriz del sistema nodal")
    # B: 1/1k + 1/2k + 1/3k = 11/6000; C: 1/3k + 1/1k + 1/4k = 19/12000
    assert p.despues == ("[1] V(A) = 12; [2] −1/1000·V(A) + 11/6000·V(B) − 1/3000·V(C) = 0; "
                         "[3] −1/4000·V(A) − 1/3000·V(B) + 19/12000·V(C) = 0")


def test_kcl_de_nodos_con_operadores_y_igual_a_cero():
    """Defecto: los términos se unían con un espacio («(V(B)−V(A))/R1 (V(B)−0)/R2»)."""
    inf = resolver_dc(parse_spice(PUENTE)[0], metodo="NODAL")
    assert _paso(inf, "ecuación 2").antes == "KCL en B: (V(B)−V(A))/R1 + (V(B)−0)/R2 + (V(B)−V(C))/R3 = 0"
    fuentes = "i\nI1 0 B 2m\nR1 B 0 1k\nR2 B C 1k\nI2 C 0 1m\nR3 C 0 2k\n.end\n"
    inf = resolver_dc(parse_spice(fuentes)[0], metodo="NODAL")
    # I1 entra en B (2 mA): en «lo que sale» va con −; I2 sale de C
    assert _paso(inf, "ecuación 1").antes == "KCL en B: − 1/500 A (I1) + (V(B)−0)/R1 + (V(B)−V(C))/R2 = 0"
    assert _paso(inf, "ecuación 2").antes == "KCL en C: (V(C)−V(B))/R2 + 1/1000 A (I2) + (V(C)−0)/R3 = 0"
    assert _paso(inf, "matriz").despues == ("[1] 1/500·V(B) − 1/1000·V(C) = 1/500; "
                                            "[2] −1/1000·V(B) + 3/2000·V(C) = −1/1000")


def test_matriz_de_mallas_y_su_solucion_a_mano():
    inf = resolver_dc(parse_spice(PUENTE)[0], metodo="MALLAS")
    p = _paso(inf, "matriz del sistema de mallas")
    assert p.despues == ("[1] 3000·I1 − 2000·I2 = −12; [2] −2000·I1 + 6000·I2 + 1000·I3 = 0; "
                         "[3] 1000·I2 + 5000·I3 = −12")
    assert [x.regla for x in inf.traza.pasos if x.regla.startswith("ecuación KVL")] == [
        "ecuación KVL de la malla 1", "ecuación KVL de la malla 2", "ecuación KVL de la malla 3"]


def test_ecuaciones_mna_resueltas_aparte_dan_la_solucion():
    inf = resolver_dc(parse_spice(PUENTE)[0], metodo="MNA")
    p = _paso(inf, "ecuaciones del sistema MNA")
    assert p.antes == "incógnitas (4): V(A), V(B), V(C), I(V1)"
    assert p.despues == ("[1] 1/800·V(A) − 1/1000·V(B) − 1/4000·V(C) + I(V1) = 0; "
                         "[2] −1/1000·V(A) + 11/6000·V(B) − 1/3000·V(C) = 0; "
                         "[3] −1/4000·V(A) − 1/3000·V(B) + 19/12000·V(C) = 0; [4] V(A) = 12")
    # el sistema escrito, resuelto con sustitución a mano: V(A)=12 y el 2×2 en V(B), V(C)
    a, b, c, d = F(11, 6000), F(-1, 3000), F(-1, 3000), F(19, 12000)
    r1, r2 = F(12, 1000), F(12, 4000)
    det = a * d - b * c
    vb, vc = (r1 * d - b * r2) / det, (a * r2 - c * r1) / det
    assert (vb, vc) == (F(480, 67), F(228, 67))
    assert inf.solucion.tensiones["B"] == vb and inf.solucion.tensiones["C"] == vc


@pytest.mark.parametrize("fila, rhs, esperado", [
    ([F(1), F(0), F(-1)], F(0), "x − z = 0"),
    ([F(0), F(-2), F(1, 3)], F(-5), "−2·y + 1/3·z = −5"),
    ({2: F(-1)}, F(7, 2), "−z = 7/2"),
    ([F(0), F(0), F(0)], F(0), "0 = 0"),
])
def test_ecuacion_de_fila(fila, rhs, esperado):
    assert ecuacion_de_fila(fila, ["x", "y", "z"], rhs) == esperado


def test_un_sistema_grande_se_resume():
    t = Traza()
    n = 13
    a = [{i: F(2), (i + 1) % n: F(-1)} for i in range(n)]
    paso_sistema(t, "NODAL", "matriz", [f"v{i}" for i in range(n)], a, [F(0)] * n, "x")
    assert t.pasos[0].despues == "matriz 13×13 con 26 coeficientes no nulos (se escribe fila a fila hasta 12 incógnitas)"


# -- superposición --------------------------------------------------------------------------
def test_superposicion_exacta_y_que_se_anula():
    """Defecto: la suma salía del Decimal de 28 cifras (V(C) = 6818…819/10²⁷, no 75/11)."""
    multi = "s\nV1 A 0 10\nV2 B 0 5\nR1 A C 1k\nR2 B C 2k\nR3 C 0 3k\n.end\n"
    inf = resolver_dc(parse_spice(multi)[0], "APORTES")
    g = F(1, 1000) + F(1, 2000) + F(1, 3000)                       # Millman a mano
    assert inf.solucion.tensiones["C"] == (F(10, 1000) + F(5, 2000)) / g == F(75, 11)
    p1 = _paso(inf, "subcircuito solo con V1")
    assert "V2 se anula: 0 V es un cortocircuito" in p1.antes and "60/11" in p1.despues
    con_i = "x\nV1 A 0 10\nI1 0 C 1m\nR1 A C 1k\nR2 C 0 1k\nE1 D 0 C 0 2\nR3 D 0 1k\n.end\n"
    from academic_core.domain.circuits.circuits.metodo_superposicion import que_se_anula
    txt = que_se_anula(parse_spice(con_i)[0], "V1")
    assert "I1 se anula: 0 A es un circuito abierto" in txt and "E1 siguen activas" in txt
    inf = resolver_dc(parse_spice(con_i)[0], "APORTES")
    assert inf.solucion.tensiones["C"] == F(10 + 1, 2)            # (10/1k + 1m)/(2/1k)


# -- transitorio ----------------------------------------------------------------------------
def test_transitorio_formula_con_parentesis_y_partes():
    from academic_core.domain.circuits.circuits.transitorio import EstadoInicial, Tramo, solve_transitorio
    c = parse_spice("rc\nV1 A 0 10\nR1 A B 1k\nC1 B 0 1u\n.end\n")[0]
    t = Traza()
    sol = solve_transitorio([Tramo(c, F(0), None)], "C1", EstadoInicial("valor", F(2)), t)
    (paso,) = [p for p in t.pasos if p.regla.startswith("tramo 0: τ")]
    assert paso.despues == "x(t) = 10 + (2 − 10)·e^(−(t−0)/(1/1000))"
    assert "valor final x(∞) = 10" in paso.regla and "particular" in paso.antes and "homogénea" in paso.antes
    assert any(p.regla == "estado inicial: x(0+) = 2 (dato)" for p in t.pasos)
    # x(τ) = 10 − 8/e, contra la fórmula cerrada escrita aquí
    assert abs(float(sol.evalua(F(1, 1000))) - (10 - 8 / math.e)) < 1e-12
    from academic_core.domain.circuits.tutor.explicable import NUMERICO, desde_transitorio
    e = desde_transitorio(sol, t)
    assert e.sello.veredicto == NUMERICO
    assert [r.nombre for r in e.resultados] == ["x(0+)", "x(∞)", "τ", "x(t)"]
    assert e.resultados[-1].valor == "10 + (2 − 10)·e^(−(t−0)/(1/1000))"


# -- BJT: hipótesis, comprobación y re-hipótesis --------------------------------------------
def _cramer(rth, re, rc, vth, vbe, vcc, vcesat):
    a11, a12, a21, a22 = rth + re, re, re, rc + re
    b1, b2 = vth - vbe, vcc - vcesat
    det = a11 * a22 - a12 * a21
    return (b1 * a22 - a12 * b2) / det, (a11 * b2 - a21 * b1) / det


def test_bjt_saturado_se_recalcula_con_vce_sat():
    """Defecto: decía «saturación» con la VCE de activa (−16,55 V) y su sello DIFIERE."""
    from academic_core.domain.circuits.circuits.calc_dispositivos import calc_bjt_q
    r = calc_bjt_q("12 V", "10 kohm", "10 kohm", "4.7 kohm", "1 kohm")
    ib, ic = _cramer(F(5000), F(1000), F(4700), F(6), F(7, 10), F(12), F(1, 5))
    assert r.valor["region"] == "saturación" and r.valor["VCE"] == Decimal("0.2")
    assert abs(r.valor["IC"] - Decimal(ic.numerator) / Decimal(ic.denominator)) < Decimal("1e-30")
    assert 100 * ib >= ic                                          # β forzada < β
    assert r.sello.ok and "saturación" in r.sello.detalle
    etiquetas = [p.etiqueta for p in r.traza.pasos]
    assert etiquetas == ["hipótesis de región: activa", "Thevenin en base → IC → VCE",
                         "comprobación de la hipótesis", "re-hipótesis: saturación",
                         "comprobación de la re-hipótesis"]
    assert "no se cumple" in r.traza.pasos[2].despues and "se cumple, saturación" in r.traza.pasos[4].despues


def test_bjt_activo_y_en_corte_sin_cambios_de_valor():
    from academic_core.domain.circuits.circuits.calc_dispositivos import calc_bjt_q
    r = calc_bjt_q("12 V", "47k", "10k", "2.2k", "1k")
    assert r.valor["region"] == "activa" and "se cumple, activa" in r.traza.pasos[2].despues
    assert abs(float(r.valor["VCE"]) - 7.87) < 0.05                 # el de test_circuits_ci8_ola3
    c = calc_bjt_q("5 V", "10k", "1k", "2.2k", "1k")
    assert c.valor["region"] == "corte" and "la unión BE no conduce" in c.traza.pasos[1].despues


def test_pequena_senal_en_cuatro_pasos():
    from academic_core.domain.circuits.circuits.calc_dispositivos import calc_bjt_ps
    r = calc_bjt_ps("1 mA")
    assert [p.etiqueta for p in r.traza.pasos] == [
        "circuito de pequeña señal", "modelo elegido: híbrido-π (rπ, gm·vπ, ro)",
        "parámetros del modelo", "ganancia y resistencias"]
    assert "cortocircuito" in r.traza.pasos[0].despues and "tierra AC" in r.traza.pasos[0].despues


# -- AC: filtro de primer orden ---------------------------------------------------------------
def test_filtro_rc_trae_h_y_asintotas():
    from academic_core.domain.circuits.circuits.calc_analogico import calc_filtro_rc
    r = calc_filtro_rc("pb-rc", "1 kohm", "1 uF", f="1 kHz")
    reglas = [p.regla for p in r.traza.pasos]
    assert reglas == ["impedancias", "H(jω)", "filtro", "asíntotas", "respuesta"]
    fc = 1 / (2 * math.pi * 1e3 * 1e-6)
    h = 1 / (1 + 1j * 1e3 / fc)                                    # H(jω) con complex de Python
    assert abs(float(r.valor["Hmag"]) - abs(h)) < 1e-12
    assert abs(float(r.valor["Hfase_deg"]) - math.degrees(cmath.phase(h))) < 1e-9
    assert "−20 dB/década" in r.traza.pasos[3].despues
    pa = calc_filtro_rc("pa-rl", "1 kohm", l="1 mH")
    assert "+20 dB/década" in pa.traza.pasos[3].despues and "jωL/(R + jωL)" in pa.traza.pasos[1].despues


# -- línea: normalización, elección y giro ------------------------------------------------------
def _vals(t, titulo):
    (e,) = [e for e in t.events if e.title == titulo]
    return {k: v for k, v in e.values}


def test_reflexion_stub_contra_la_formula_de_la_linea():
    from academic_core.domain.execution.engineering_deep import explain_reflection
    t = explain_reflection("75+25j", "50")
    elec = _vals(t, "Elección de la red: stub en paralelo")
    giro = _vals(t, "Giro en la carta hacia el generador")
    d = float(giro["d_lambda"].number)
    assert abs(float(giro["giro_deg"].number) - 720 * d) < 1e-12
    zl, z0, bd = 75 + 25j, 50, 2 * math.pi * d
    zin = z0 * (zl + 1j * z0 * math.tan(bd)) / (z0 + 1j * zl * math.tan(bd))
    y = z0 / zin
    assert abs(y.real - 1) < 1e-12                                  # Re(y(d)) = 1
    l = float(elec["l_stub_lambda"].number)
    b_stub = -1 / math.tan(2 * math.pi * l)                         # stub en corto: −cot(βl)
    assert elec["stub"].text == "short" and abs(y.imag + b_stub) < 1e-12
    assert _vals(t, "Normalización")["z"].text.startswith("1.5")


def test_reflexion_lambda_cuarto_y_ya_adaptada():
    from academic_core.domain.execution.engineering_deep import explain_reflection
    t = explain_reflection("100", "50")
    assert abs(float(_vals(t, "Elección de la red: λ/4")["Z1"].number) - math.sqrt(5000)) < 1e-12
    assert float(_vals(t, "Giro en la carta")["giro_deg"].number) == 180
    m = explain_reflection("50", "50")
    assert "ya está adaptada" in _vals(m, "Elección de la red")["eleccion"].text


def test_el_tutor_ve_la_etiqueta_de_cada_paso_de_calculadora():
    """Defecto: ``desde_resultado`` tomaba solo la regla («bjt-q») como título."""
    from academic_core.domain.circuits.circuits.calc_dispositivos import calc_bjt_q
    from academic_core.domain.circuits.tutor.explicable import desde_resultado
    e = desde_resultado(calc_bjt_q("12 V", "47k", "10k", "2.2k", "1k"))
    assert e.pasos[0].regla == "bjt-q: hipótesis de región: activa"
