# SPDX-License-Identifier: MIT
"""DL-8 (secuencial): el motor contra soluciones oficiales (AGENTS.md, regla 11).

Fuentes (MIT OCW 6.004, CC BY-NC-SA, no se versionan; detalle y SHA-256 en
``docs/labs/DIGITAL_VALIDACION_OFICIAL.md`` §1):

- 2009, Tutorial 7 «Finite State Machines» (solución): casos ``T07-*``.
- 2017, *Finite State Machines Worksheet* (L06) con respuestas manuscritas: ``W17FSM-*``.
- 2017, *Sequential Logic Worksheet* (L05) con respuestas manuscritas: ``W17SEQ-*``.
- 2009, Quiz 2 (solución): casos ``Q09B-*`` (cerradura P3b y P1.D).
- T. R. Kuphaldt, hojas *Counters*, *Shift Registers*, *Flip-Flop Circuits*, *Latch
  Circuits* y *Memory Devices* de All About Circuits (CC BY 1.0, leídas el 2026-12-03):
  casos ``KUPH-*``. Muchas figuras son imágenes; solo entran las preguntas cuyo circuito y
  respuesta se pueden fijar con el texto. Los extractos usados están archivados en
  ``docs/labs/fuentes/kuphaldt/`` (ver ``test_kuphaldt_citas_en_el_archivo``).

- Georgia Tech, ECE 2020/2030, soluciones de exámenes publicadas en
  https://ece2020.ece.gatech.edu/exams/ (sin licencia abierta: no se versionan; SHA-256 en el
  catálogo): casos ``GT-*`` de memorias (chip DRAM cuadrado y sistemas con bancos) y una
  práctica de temporización (``12st_03_soln.pdf``).

- D. M. Harris y S. L. Harris, *Digital Design and Computer Architecture*, 2.ª ed. (2012),
  soluciones oficiales de los ejercicios impares publicadas por los autores en
  https://pages.hmc.edu/harris/ddca/ddca2e/ddca2e_solutions_odd.pdf (© Elsevier: no se
  versionan; SHA-256 en el catálogo): casos ``HH2E-*`` de temporización, desfase de reloj y
  MTBF. El enunciado no está en ese PDF: los datos de entrada son los que la propia
  solución escribe (tiempos de los biestables y de las puertas, número de XOR por camino).

- Washington University in St. Louis, CSE 260M (otoño de 2013; autor en los metadatos del
  PDF: «Roger»), transparencias «Timing» con ejercicios y soluciones del profesor, en
  https://www.cse.wustl.edu/~roger/260M.f13/CSE260M-Timing (sin licencia abierta: no se
  versionan; SHA-256 en el catálogo): casos ``WUSTL-*`` de periodo con desfase de reloj,
  hold, requisito de una entrada, cambio de una salida y MTBF de un sincronizador.

Las entradas (diagramas y circuitos) son nuestra transcripción de las figuras; los valores
esperados son los impresos o escritos en la solución. Ninguno se calcula con el motor.
"""

from __future__ import annotations

from decimal import Decimal as D
from fractions import Fraction
from itertools import pairwise, product
from pathlib import Path

import pytest

from academic_core.domain.digital.boolean.expr import evaluate, variables
from academic_core.domain.digital.boolean.parse import parse_expr
from academic_core.domain.digital.seq import asincrono as A
from academic_core.domain.digital.seq import biestables as BI
from academic_core.domain.digital.seq import bloques as BL
from academic_core.domain.digital.seq import circuito as C
from academic_core.domain.digital.seq import fsm as F
from academic_core.domain.digital.seq import memorias as MEM
from academic_core.domain.digital.seq import metaestabilidad as MT
from academic_core.domain.digital.seq import plantillas as PL
from academic_core.domain.digital.seq import registros as RG
from academic_core.domain.digital.seq import sintesis as S
from academic_core.domain.digital.seq import temporizacion as T

# --- diagramas transcritos ----------------------------------------------------------


def _t07_p8():
    """Tut. 7 P8 (2009): S5 vuelve a S4 con 1."""
    return F.desde_tabla("moore", ["I"], ["P"], ["S1", "S2", "S3", "S4", "S5"], "S1",
                         {"S1": ["S2", "S4"], "S2": ["S1", "S3"], "S3": ["S2", "S4"],
                          "S4": ["S5", "S3"], "S5": ["S5", "S4"]},
                         {"S1": "0", "S2": "1", "S3": "0", "S4": "1", "S5": "1"})


def _w17_p4():
    """Hoja 2017 P4: el mismo dibujo salvo que S5 va a S1 con 1."""
    return F.desde_tabla("moore", ["I"], ["P"], ["S1", "S2", "S3", "S4", "S5"], "S1",
                         {"S1": ["S2", "S4"], "S2": ["S1", "S3"], "S3": ["S2", "S4"],
                          "S4": ["S5", "S3"], "S5": ["S5", "S1"]},
                         {"S1": "0", "S2": "1", "S3": "0", "S4": "1", "S5": "1"})


def _div3():
    """Tut. 7 P2.A (solución): estados = N mod 3; N' = 2N + b; luz en N ≡ 0."""
    return F.desde_tabla("moore", ["b"], ["L"], ["N0", "N1", "N2"], "N0",
                         {"N0": ["N0", "N1"], "N1": ["N2", "N0"], "N2": ["N1", "N2"]},
                         {"N0": "1", "N1": "0", "N2": "0"})


def _ser_y_reg(nreg=4):
    return BL.desplazamiento(nreg, "I")


# --- casos: id → función que devuelve (oficial, motor) -----------------------------

def c_t07_p2b():
    s = S.sintetizar(_div3(), "binario", "D", nombres_bits=["S1", "S0"])
    motor = sorted((f.codigo + str(f.comb), f.siguiente + f.salida) for f in s.filas)
    oficial = [("000", "001"), ("001", "011"), ("010", "100"), ("011", "000"),
               ("100", "010"), ("101", "100")]
    return oficial, motor


def c_t07_p2c():
    s = S.sintetizar(_div3(), "binario", "D", nombres_bits=["S1", "S0"])
    oficial = {"L": "S1'*S0'", "D_S1": "S1'*S0*b' + S1*S0'*b", "D_S0": "S1'*S0'*b + S1*S0'*b'"}
    nombres = ("S1", "S0", "b")
    malas = []
    for f, txt in oficial.items():
        e_of = parse_expr(txt)
        for fila in range(8):
            env = {n: (fila >> (2 - k)) & 1 for k, n in enumerate(nombres)}
            if (fila >> 1) == 3:      # código 11 no usado: la solución no lo especifica
                continue
            if evaluate(e_of, env) != evaluate(s.ecuaciones[f], env):
                malas.append((f, fila))
    return [], malas


def c_t07_p3a():
    return 5, F.bits_estado(F.cota_estados([3, 9]))


def c_t07_p3b():
    malas = [(n, m) for n in range(1, 6) for m in range(1, 5) if F.cota_estados([n] * m) != n ** m]
    return [], malas


def c_t07_p5b():
    # especificación: U = 1 si y solo si las 4 últimas pulsaciones son 0,1,1,0. Máquina
    # ingenua que recuerda las 4 últimas (16 estados) → minimizar.
    est = [format(k, "04b") for k in range(16)]
    sig = {e: [e[1:] + "0", e[1:] + "1"] for e in est}
    sal = {e: "1" if e == "0110" else "0" for e in est}
    m = F.desde_tabla("moore", ["B"], ["U"], est, "1111", sig, sal)
    return 5, len(F.minimizar(m).clases)


def c_t07_p6a():
    return 256, F.tamano_rom(3, 3, 1)[2]


def c_t07_p6b():
    regs = [T.registro(f"F{k}", 2, 4, 3, 3) for k in range(3)]
    red = T.crear_red(regs + [T.combinacional("ROM", 3, 11)], ["B"], ["U"],
                      [("B", "ROM")] + [(f"F{k}", "ROM") for k in range(3)]
                      + [("ROM", f"F{k}") for k in range(3)] + [("ROM", "U")])
    return D(14), T.analizar(red).setup_entrada


def _p7_red(tcd, tpd, ts, th, desfase_f1=0):
    regs = [T.registro(f"F{k}", tcd, tpd, ts, th, desfase_f1 if k == 1 else 0) for k in range(4)]
    return T.crear_red(regs, ["IN"], ["OUT"],
                       [("IN", "F0"), ("F0", "F1"), ("F1", "F2"), ("F2", "F3"), ("F3", "OUT")])


def c_t07_p7a():
    malas = []
    for tcd, th in product(range(5), range(5)):
        ok = T.analizar(_p7_red(tcd, 5, 2, th)).hold_ok
        if ok != (th <= tcd):
            malas.append((tcd, th))
    return [], malas


def c_t07_p7b():
    malas = [(tpd, ts) for tpd, ts in product(range(1, 6), range(4))
             if T.analizar(_p7_red(0, tpd, ts, 0)).periodo_minimo != tpd + ts]
    return [], malas


def c_t07_p7c():
    base = T.analizar(_p7_red(2, 5, 2, 0)).periodo_minimo
    con = T.analizar(_p7_red(2, 5, 2, 0, desfase_f1=-1)).periodo_minimo
    return D(1), con - base


def c_t07_p7d():
    c = _ser_y_reg(4)
    malas = []
    for seq in product((0, 1), repeat=7):
        pasos = C.simular(c, list(seq))
        for k in range(4, 7):     # OUT tras el flanco k = IN del ciclo k − 3 (4 flancos antes)
            if pasos[k][3] & 1 != seq[k - 3]:
                malas.append(seq)
    return [], malas


def c_t07_p7e():
    return 16, len(F.minimizar(C.analizar(_ser_y_reg(4))).clases)


def c_t07_p8a():
    oficial = {("S1", "S2"), ("S2", "S3"), ("S1", "S4"), ("S1", "S5"), ("S3", "S4"), ("S3", "S5")}
    return oficial, set(F.tabla_implicacion(_t07_p8()).x_inicial)


def _cond_set(tab):
    return {p: frozenset(frozenset(par) for par in cs) for p, cs in tab.condiciones.items()}


def c_t07_p8b():
    fs = frozenset
    oficial = {("S1", "S3"): fs({fs({"S2"}), fs({"S4"})}),
               ("S2", "S4"): fs({fs({"S1", "S5"}), fs({"S3"})}),
               ("S2", "S5"): fs({fs({"S1", "S5"}), fs({"S3", "S4"})}),
               ("S4", "S5"): fs({fs({"S5"}), fs({"S3", "S4"})})}
    return oficial, _cond_set(F.tabla_implicacion(_t07_p8()))


def c_t07_p8c():
    return (("S1", "S3"),), F.tabla_implicacion(_t07_p8()).equivalentes


def c_t07_p8d():
    red = F.minimizar(_t07_p8()).reducida
    return ("S1", "S2", "S4", "S5"), red.estados


def _w17_p1(cual):
    if cual == "A":   # estados a (inicial, 1), b (0), c (1, abajo izq.), d (1, abajo der.)
        arcos = [F.Arco("a", "1", "a"), F.Arco("a", "0", "b"), F.Arco("b", "1", "a"),
                 F.Arco("b", "0", "d"), F.Arco("c", "1", "c"), F.Arco("c", "0", "a"),
                 F.Arco("c", "1", "b"), F.Arco("d", "0", "d"), F.Arco("d", "1", "c")]
        return F.diagnosticar("moore", ["I"], ["O"], "abcd", "a", arcos,
                              {"a": "1", "b": "0", "c": "1", "d": "1"})
    if cual == "B":   # Mealy: i (inicial), t (arriba), r (abajo der.)
        arcos = [F.Arco("i", "1", "t", "1"), F.Arco("i", "0", "r", "0"),
                 F.Arco("t", "0", "t", "1"), F.Arco("t", "1", "r", "1"),
                 F.Arco("r", "0", "r", "1"), F.Arco("r", "1", "t", "0")]
        return F.diagnosticar("mealy", ["I"], ["O"], "itr", "i", arcos)
    # C: la orientación de los dos arcos entre t y l no se lee con seguridad: se prueban las
    # cuatro; el veredicto no puede depender de ella (3 arcos para 2 estados).
    out = []
    for o1, o2 in product((("l", "t"), ("t", "l")), repeat=2):
        arcos = [F.Arco(o1[0], "1", o1[1]), F.Arco(o2[0], "0", o2[1]), F.Arco("t", "1", "r"),
                 F.Arco("r", "0", "r"), F.Arco("r", "1", "l")]
        out.append(F.diagnosticar("moore", ["I"], ["O"], "tlr", "l", arcos,
                                  {"t": "0", "l": "1", "r": "0"}).bien_formada)
    return out


def c_w17fsm_p1a_a():
    return False, _w17_p1("A").bien_formada


def c_w17fsm_p1a_b():
    return True, _w17_p1("B").bien_formada


def c_w17fsm_p1a_c():
    return [False] * 4, _w17_p1("C")


def c_w17fsm_p1c():
    return (8, 3), F.tamano_rom(2, 1, 1)[:2]


def c_w17fsm_p2():
    c = C.crear(["I"], [("S0", "D", {"D": "I"}), ("S1", "D", {"D": "S0"})], {"O": "S0*S1"})
    m = C.analizar(c)
    motor = [(e + str(x), m.siguiente[(e, x)] + m.sal(e, x)) for e in m.estados for x in (0, 1)]
    oficial = [("000", "000"), ("001", "100"), ("010", "000"), ("011", "100"),
               ("100", "010"), ("101", "110"), ("110", "011"), ("111", "111")]
    return oficial, motor


def c_w17fsm_p3():
    return 64, F.cota_estados([4, 4, 4])


def c_w17fsm_p4a():
    return ("S2",), F.estados_previos(_w17_p4(), ["0", "0", "0"], "0")


def c_w17fsm_p4b():
    cod = {"S1": "001", "S2": "010", "S3": "011", "S4": "100", "S5": "101"}
    s = S.sintetizar(_w17_p4(), cod, "D", nombres_bits=["A", "B", "C"])
    filas = {(f.codigo, f.comb): (f.siguiente, f.salida) for f in s.filas}
    motor = [filas[("011", 0)], filas[("011", 1)], filas[("100", 0)], filas[("100", 1)]]
    return [("010", "0"), ("100", "0"), ("101", "1"), ("011", "1")], motor


def c_w17fsm_p4c():
    return (("S1", "S3"), ("S4", "S5")), tuple(c for c in F.minimizar(_w17_p4()).clases if len(c) > 1)


def c_w17fsm_p5a():
    # entrada: la tabla completada de la solución (apartado B); se pide A
    m = F.desde_tabla("moore", ["B"], ["U"], ["00", "01", "10", "11"], "00",
                      {"00": ["11", "00"], "01": ["11", "10"], "10": ["01", "00"],
                       "11": ["11", "10"]},
                      {"00": "0", "01": "1", "10": "0", "11": "0"})
    return ["0 1 0"], F.secuencias_desde_cualquier_estado(m, 3, "1")


def _w17_p6():
    return F.desde_tabla("moore", ["B"], ["L"], ["W", "N", "E", "S"], "W",
                         {"W": ["S", "W"], "N": ["W", "W"], "E": ["E", "N"], "S": ["E", "N"]},
                         {"W": "0", "N": "0", "E": "1", "S": "1"})


def c_w17fsm_p6a():
    tab = F.tabla_implicacion(_w17_p6())
    return (("E", "S"),), tab.equivalentes


def c_w17fsm_p6b():
    cod = {"E": "00", "S": "01", "N": "10", "W": "11"}     # asignación de la solución
    s = S.sintetizar(_w17_p6(), cod, "D", nombres_bits=["S1", "S0"])
    motor = sorted((f.codigo + str(f.comb), f.siguiente + f.salida) for f in s.filas)
    oficial = [("000", "001"), ("001", "101"), ("010", "001"), ("011", "101"),
               ("100", "110"), ("101", "110"), ("110", "010"), ("111", "110")]
    return oficial, motor


def _w17seq_p1(xcd="0.15", xpd="2.1"):
    return T.crear_red([T.registro("R1", "0.1", "1.6", "0.4", "0.2"),
                        T.registro("R2", "0.1", "1.6", "0.4", "0.2"),
                        T.combinacional("X1", xcd, xpd), T.combinacional("X2", xcd, xpd)],
                       ["IN"], ["Y"],
                       [("IN", "X1"), ("R2", "X1"), ("X1", "R1"), ("X1", "X2"), ("R1", "X2"),
                        ("X2", "R2"), ("R2", "Y")])


def c_w17seq_p1a():
    return D("6.2"), T.analizar(_w17seq_p1()).periodo_minimo


def c_w17seq_p1b():
    i = T.analizar(_w17seq_p1())
    return (D("4.6"), D("0.05")), (i.setup_entrada, i.hold_entrada)


def c_w17seq_p1c():
    return None, T.analizar(_w17seq_p1("0.05", "0.7")).periodo_minimo


def _w17seq_p2(tcd_cl2):
    return T.crear_red([T.registro("R1", 0, 2, 2, 1), T.registro("R2", 0, 2, 2, 1),
                        T.registro("R3", 0, 2, 2, 2), T.combinacional("CL1", 1, 3),
                        T.combinacional("CL2", tcd_cl2, 4), T.combinacional("CL3", 1, 5)],
                       ["IN"], ["OUT"],
                       [("IN", "CL3"), ("R3", "CL3"), ("CL3", "R1"), ("CL3", "CL1"),
                        ("R1", "CL1"), ("CL1", "R2"), ("R2", "CL2"), ("CL2", "R3"),
                        ("R3", "OUT")])


def c_w17seq_p2a():
    return D(2), T.tcd_minimo(_w17seq_p2(0), "CL2")


def c_w17seq_p2b():
    return D(12), T.analizar(_w17seq_p2(2)).periodo_minimo


def c_w17seq_p2c():
    i = T.analizar(_w17seq_p2(2))
    return (D(10), D(0)), (i.setup_entrada, i.hold_entrada)


def c_w17seq_p2d():
    i = T.analizar(_w17seq_p2(2))
    return (D(2), D(0)), (i.tpd_salida["OUT"], i.tcd_salida["OUT"])


def _w17seq_p4(tcd_r1=2, dos=False):
    """tcd de R1 viene como «??» en el enunciado: 2 (≥ el mínimo de C) en A, B y D."""
    comps, cons = [], []
    for k in (1, 2) if dos else (1,):
        comps += [T.registro(f"R1_{k}", tcd_r1, 3, 4, 1), T.registro(f"R2_{k}", 3, 8, 4, 3),
                  T.combinacional(f"N_{k}", D("1.5"), 4)]
        cons += [(f"R1_{k}", f"N_{k}"), (f"N_{k}", f"R2_{k}"), (f"R2_{k}", f"R1_{k}")]
    cons += [("IN", "N_1")]
    if dos:
        cons += [("R2_1", "N_2"), ("R2_2", "OUT")]
    else:
        cons += [("R2_1", "OUT")]
    return T.crear_red(comps, ["IN"], ["OUT"], cons)


def c_w17seq_p4a():
    i = T.analizar(_w17seq_p4())
    return (D(8), D("1.5")), (i.setup_entrada, i.hold_entrada)


def c_w17seq_p4b():
    return D(12), T.analizar(_w17seq_p4()).periodo_minimo


def c_w17seq_p4c():
    return D("1.5"), T.tcd_minimo(_w17seq_p4(0), "R1_1")


def c_w17seq_p4d():
    return D(16), T.analizar(_w17seq_p4(dos=True)).periodo_minimo


def _tflop_red():
    return T.crear_red([T.registro("R", 100, 300, 80, 40), T.combinacional("X", 40, 400)],
                       ["T"], ["Q"], [("T", "X"), ("R", "X"), ("X", "R"), ("R", "Q")])


def c_w17seq_p5a():
    i = T.analizar(_tflop_red())
    return (D(100), D(300), D(480), D(0)), (i.tcd_salida["Q"], i.tpd_salida["Q"],
                                            i.setup_entrada, i.hold_entrada)


def c_w17seq_p5b():
    return D(780), T.analizar(_tflop_red()).periodo_minimo


def c_w17seq_p5c():
    c = BL.contador_t(4)
    t3 = c.registros[0].pines["T"]          # Q3: T = Q0·Q1·Q2
    out = []
    for k in (1, 2, 5):
        n = 8 * k
        pasos = C.simular(c, [0] * n)
        veces = sum(evaluate(t3, {f"Q{j}": (cod >> j) & 1 for j in range(4)}) for cod, _, _, _ in pasos)
        out.append(veces * 8 == n)
    return [True] * 3, out


def c_w17seq_p5d():
    comps = [T.registro(f"R{k}", 100, 300, 80, 40) for k in range(4)]
    comps += [T.combinacional(f"X{k}", 40, 400) for k in range(4)]
    comps += [T.combinacional("A2", 40, 200), T.combinacional("A3", 40, 200)]
    cons = [(f"X{k}", f"R{k}") for k in range(4)] + [(f"R{k}", f"X{k}") for k in range(4)]
    cons += [("VDD", "X0"), ("R0", "X1"), ("R0", "A2"), ("R1", "A2"), ("A2", "X2"),
             ("A2", "A3"), ("R2", "A3"), ("A3", "X3")]
    red = T.crear_red(comps, ["VDD"], [], cons)
    return D(1180), T.analizar(red).periodo_minimo


# --- 2009 Quiz 2 (solución) ---------------------------------------------------------


def _q09b_cerradura():
    """Quiz 2 P3 (2009): tabla S1 S0 B → S1' S0' U completada en la solución (en rojo)."""
    return F.desde_tabla("moore", ["B"], ["U"], ["00", "01", "10", "11"], "00",
                         {"00": ["11", "00"], "01": ["11", "10"], "10": ["01", "00"],
                          "11": ["11", "10"]},
                         {"00": "0", "01": "1", "10": "0", "11": "0"})


def _q09b_red(tcd_rom="0"):
    """Figura de P3: registro de 2 bits (tcd 0.5, tpd 3.5, ts 1.0, th 0.6) y ROM tpd 7.5 con
    tcd «?». Para E y F el enunciado da por cumplida la disciplina (hold incluido), así que
    se pone el tcd de la ROM en 0.1 (respuesta oficial de D; el periodo y el setup de B no
    dependen de él); con tcd 0 el hold falla y el motor no da periodo (prueba aparte)."""
    regs = [T.registro(f"S{k}", "0.5", "3.5", "1.0", "0.6") for k in range(2)]
    return T.crear_red(regs + [T.combinacional("ROM", tcd_rom, "7.5")], ["B"], ["U"],
                       [("B", "ROM"), ("S0", "ROM"), ("S1", "ROM"), ("ROM", "S0"),
                        ("ROM", "S1"), ("ROM", "U")])


def c_q09b_p1d():
    return 64, F.cota_estados([4, 4, 4])


def c_q09b_p3a():
    return ["0 1 0"], F.secuencias_desde_cualquier_estado(_q09b_cerradura(), 3, "1")


def c_q09b_p3b():
    # Especificación: U = 1 si y solo si las 3 últimas pulsaciones son 010 (con solapamiento).
    # El motor genera la máquina con la plantilla; se compara con la tabla oficial.
    return None, F.distinguir(PL.detector_secuencia("010", True, "moore"), _q09b_cerradura())


def c_q09b_p3c():
    m = _q09b_cerradura()
    return 24, F.tamano_rom(F.bits_estado(len(m.estados)), len(m.entradas), len(m.salidas))[2]


def c_q09b_p3d():
    return D("0.1"), T.tcd_minimo(_q09b_red(), "ROM")


def c_q09b_p3e():
    return D(12), T.analizar(_q09b_red("0.1")).periodo_minimo


def c_q09b_p3f():
    return D("8.5"), T.analizar(_q09b_red("0.1")).setup_entrada



# --- Kuphaldt (All About Circuits, CC BY 1.0) -------------------------------------------


def _periodo_lista(xs):
    """Menor p > 0 con xs[i] = xs[i + p] en toda la lista (tras la primera vuelta)."""
    for p in range(1, len(xs) // 2 + 1):
        if all(xs[i] == xs[i + p] for i in range(len(xs) - p)):
            return p
    return None


def c_kuph_cnt_q18():
    # módulo de un contador de 4 bits y de dos en cascada (8 bits): contadores de rizado
    m4 = _periodo_lista([int(c, 2) for c in A.simular(A.contador(4), 20, 64).asentados])
    m8 = _periodo_lista([int(c, 2) for c in A.simular(A.contador(8), 40, 600).asentados])
    return (16, 256), (m4, m8)


def c_kuph_cnt_q19():
    # contador de 4 bits truncado a BCD con NAND al reset asíncrono: cuenta 0000…1001 y
    # (respuesta de la parte 2: «de Q1 a Q0») la NAND de la versión asíncrona lleva Q1
    bs = A.contador(4, modulo=10)
    seq = [int(c, 2) for c in A.simular(bs, 20, 30).asentados]
    usa_q1 = "Q1" in variables(bs[0].clr)
    return (list(range(10)) * 3, True), (seq[:30], usa_q1)


def c_kuph_cnt_q20():
    # divisor por 60 con dos décadas de reset asíncrono y una NAND que decodifica 60:
    # unidades Q3…Q0 (borrado en 10), decenas Q7…Q4 (reloj = bajada de Q3, borrado en 6)
    bs = [A.biestable(f"Q{k}", "T", "CLK" if k == 0 else f"Q{k - 1}", {"T": "1"}, "desc",
                      clr="Q3 Q1", tpd=1) for k in range(4)]
    bs += [A.biestable(f"Q{k}", "T", "Q3" if k == 4 else f"Q{k - 1}", {"T": "1"}, "desc",
                       clr="Q6 Q5", tpd=1) for k in range(4, 8)]
    sim = A.simular(bs, 40, 200)
    # nombres en orden Q0…Q7: el código es Q0 Q1 … Q7; valor = Σ Qk·2^k
    vals = [sum(int(b) << k for k, b in enumerate(c)) for c in sim.asentados]
    cuenta = [(v >> 4) * 10 + (v & 15) for v in vals]
    return (60, list(range(60))), (_periodo_lista(cuenta[:180]), cuenta[:60])


def c_kuph_ff_q21():
    # reloj de 240 Hz a un biestable que conmuta: periodo de reloj = 1 unidad (1/240 s)
    sim = A.simular([A.biestable("Q", "T", "CLK", {"T": "1"}, "asc", tpd=0)], 1, 40)
    subidas = [e.t for e in sim.eventos if e.nombre == "Q" and e.valor == 1]
    periodo_q = subidas[2] - subidas[1]
    return D(120), D(240) / periodo_q


def c_kuph_ff_q24():
    # D con realimentación de Q': cambia de estado en cada pulso de reloj (lienzo + motor)
    from academic_core.application.digital_design import DigitalDesign
    d = DigitalDesign()
    clk = d.add_input(0, 0)
    ff = d.add_gate("DFF", 60, 0)
    inv = d.add_gate("NOT", 120, 40)
    d.connect(ff, inv, 0)
    d.connect(inv, ff, 0)
    d.connect(clk, ff, 1)
    h, qs = [{clk: 0}], []
    for _ in range(6):
        h += [{clk: 1}, {clk: 0}]
        qs.append(int(d.evaluar_secuencial(h)[ff]))
    return [1, 0, 1, 0, 1, 0], qs


def c_kuph_ff_q10():
    # SR de flanco: S=1,R=0 con flanco de subida pone a 1; R=1,S=0 pone a 0
    pone = {q: BI.paso_asincrono("SR", q, 0, 1, {"S": 1, "R": 0})[0] for q in (0, 1)}
    quita = {q: BI.paso_asincrono("SR", q, 0, 1, {"S": 0, "R": 1})[0] for q in (0, 1)}
    return ({0: 1, 1: 1}, {0: 0, 1: 0}), (pone, quita)


def c_kuph_ff_q13():
    # JK: activas a 1 con flanco de subida; activas a 0 (J', K') con flanco de bajada
    def efecto(j, k, flanco):
        r = tuple(BI.paso_asincrono("JK", q, *((0, 1) if flanco == "asc" else (1, 0)),
                                    {"J": j, "K": k}, flanco=flanco)[0] for q in (0, 1))
        return {(1, 1): "set", (0, 0): "reset", (1, 0): "toggle", (0, 1): "hold"}[r]
    alto = {"set": (1, 0), "reset": (0, 1), "toggle": (1, 1)}
    bajo = {"set": (0, 1), "reset": (1, 0), "toggle": (0, 0)}   # (J', K') del enunciado
    motor = ({e: efecto(*v, "asc") for e, v in alto.items()},
             {e: efecto(1 - v[0], 1 - v[1], "desc") for e, v in bajo.items()})
    return ({"set": "set", "reset": "reset", "toggle": "toggle"},) * 2, motor


def c_kuph_cnt_q10():
    # cuatro JK con PRE' y CLR' en paralelo (lienzo + motor): fuerzan 1111 o 0000
    from academic_core.application.digital_design import DigitalDesign
    d = DigitalDesign()
    clk, pre, clr = d.add_input(0, 0), d.add_input(0, 40), d.add_input(0, 80)
    uno = d.add_const(1, 0, 120)
    ffs = []
    for k in range(4):
        f = d.add_gate("JKFF", 60 + 60 * k, 0)
        d.set_flipflop(f, flanco="desc", asincronas=True)
        d.connect(uno, f, 0)
        d.connect(uno, f, 1)
        d.connect(clk if k == 0 else ffs[-1], f, 2)
        d.connect(pre, f, 3)
        d.connect(clr, f, 4)
        ffs.append(f)

    def leer(h):
        r = d.evaluar_secuencial(h)
        return "".join(r[f] for f in reversed(ffs))
    h = [{clk: 0, pre: 1, clr: 1}, {clk: 1, pre: 1, clr: 1}, {clk: 0, pre: 1, clr: 1}]
    return ("1111", "0000"), (leer(h + [{clk: 0, pre: 0, clr: 1}]),
                              leer(h + [{clk: 0, pre: 1, clr: 0}]))


def c_kuph_sr_q16():
    # carga en paralelo y un desplazamiento a la derecha (MSB a la izquierda): la mitad
    c = RG.desplazamiento(4, "PIPO")               # entradas L, E, I3…I0
    res = []
    for v in range(16):
        cod, _ = C.paso(c, 0, (1 << 5) | v)        # L = 1, E = 0: carga v
        cod, _ = C.paso(c, cod, 0)                 # L = 0, E = 0: desplaza
        res.append(cod)
    return [v // 2 for v in range(16)], res


def c_kuph_sr_q17():
    # antirrebote: la salida sube solo tras ≥ 4 ciclos seguidos con la entrada a 1
    m = PL.antirrebote(4)
    minimo = None
    for n in range(1, 10):
        pasos, fin = F.simular(m, [1] * n)
        if m.salida[fin] == "1":
            minimo = n
            break
    return 4, minimo


# --- tercera vuelta: memorias, latches, registro universal, anillo, tiempos -------------

def c_kuph_mem_q9():
    # «4k × 8»: direcciones, bits totales, líneas de dirección y de datos
    o = MEM.organizacion("4k × 8")
    return (4096, 32768, 12, 8), (o.palabras, o.bits_totales, o.bits_dir, o.ancho)


def c_kuph_mem_q10():
    # 7500 caracteres ASCII, uno por byte (el «× 8» de la respuesta: el ancho es dato nuestro)
    o = MEM.organizacion_para(7500, 8)
    return ("8k × 8", 13), (o.texto(), o.bits_dir)


def c_kuph_mem_q13():
    # 4k × 4 con chips 1k × 4: cuatro chips, diez líneas comunes, decodificador 2 a 4 en A10, A11
    a = MEM.ampliacion("1k × 4", "4k × 4")
    return ((4, 10, "2 a 4", ("A10", "A11")),
            (a.chips, len(a.lineas_comunes), a.decodificador, a.lineas_decodificador))


def c_kuph_mem_q14():
    # DRAM 16M × 1 con doce líneas: se usan dos veces, 12 de los 24 bits cada vez
    r = MEM.multiplexado_direcciones(MEM.organizacion("16M × 1").palabras, 12)
    return (24, 2, (12, 12)), (r["bits_direccion"], r["veces"], r["bits_por_vez"])


def c_kuph_lat_q10():
    # latch SR de NOR al encender (salidas sin valor dado) con S = R = 0: impredecible;
    # con S = 1 deja de serlo. Motor de cinco valores (DL-5).
    from academic_core.domain.digital.digital2.motor import (
        Circuito,
        Estimulo,
        Puerta,
        Simulador,
    )
    c = Circuito()
    for r in ("s", "r", "q", "qn"):
        c.red(r)
    c.estimulo(Estimulo("es", "s", ((0, "0"), (10, "1"), (12, "0"))))
    c.estimulo(Estimulo("er", "r", ((0, "0"),)))
    c.puerta(Puerta("g1", "NOR", ("r", "qn"), "q", D(1), D(1)))
    c.puerta(Puerta("g2", "NOR", ("s", "q"), "qn", D(1), D(1)))
    tr = Simulador(c).ejecutar(30)

    def leer(t):
        v = tr.valor_en("q", t)
        return v if v in ("0", "1") else "impredecible"
    return ("impredecible", "1"), (leer(9), leer(30))


def c_kuph_lat_q11():
    # SR con habilitación: con E = 0 no hace caso de S ni de R
    ignora = all(BI.latch_sr_habilitado(0, s_, r_, q)[0] == q
                 for s_, r_, q in product((0, 1), repeat=3))
    return True, ignora


def c_kuph_lat_q17():
    # D latches de muestreo: con la habilitación a 0 conservan el último valor válido
    import random
    rng = random.Random(17)
    bien = True
    for _ in range(200):
        q, ultimo = 0, None
        for _ in range(12):
            g, d = rng.randint(0, 1), rng.randint(0, 1)
            q = BI.latch_d(g, d, q)
            if g:
                ultimo = d
            elif ultimo is not None and q != ultimo:
                bien = False
    return True, bien


def c_kuph_lat_q26():
    # transparente: habilitado, la salida sigue a la entrada en el acto
    q, sigue = 0, True
    for d in (1, 0, 0, 1, 1, 0, 1):
        q = BI.latch_d(1, d, q)
        sigue = sigue and q == d
    return True, sigue


def c_kuph_sr_q13():
    # registro universal: entrada serie o paralelo, salida serie o paralelo (4 bits, motor)
    c = RG.universal(4)                     # entradas S1 S0 R L I3…I0; salidas Y3…Y0

    def comb(s1, s0, r=0, l_=0, v=0):
        return (s1 << 7) | (s0 << 6) | (r << 5) | (l_ << 4) | v

    def salida(cod):
        return C.paso(c, cod, comb(0, 0))[1]
    par_in = all(salida(C.paso(c, 0, comb(1, 1, v=v))[0]) == format(v, "04b") for v in range(16))
    serie_in = serie_out = True
    for bits in product((0, 1), repeat=4):
        cod = 0
        for b in bits:                       # derecha: entra por Q3 (R)
            cod = C.paso(c, cod, comb(0, 1, r=b))[0]
        serie_in &= salida(cod) == "".join(map(str, reversed(bits)))
        v = int("".join(map(str, bits)), 2)
        cod, sale = C.paso(c, 0, comb(1, 1, v=v))[0], []
        for _ in range(4):                   # sale por Q0, primero el bit menos significativo
            sale.append(int(salida(cod)[-1]))
            cod = C.paso(c, cod, comb(0, 1))[0]
        serie_out &= sale == [int(x) for x in reversed(format(v, "04b"))]
    return ({"entrada serie": True, "entrada paralelo": True, "salida serie": True,
             "salida paralelo": True},
            {"entrada serie": serie_in, "entrada paralelo": par_in, "salida serie": serie_out,
             "salida paralelo": par_in})


def c_kuph_sr_q18():
    # contador en anillo de diez: uno de diez en secuencia; lo difícil es el 1 inicial
    # (desde todo ceros se queda en ceros)
    c = BL.anillo(10)
    estados = []
    for _, _, _, sig in C.simular(c, [0] * 10):
        estados.append(sig)
    uno_de_diez = all(bin(e).count("1") == 1 for e in estados) and len(set(estados)) == 10
    return (True, 0), (uno_de_diez, C.paso(c, 0, 0)[0])


def c_kuph_ff_q22():
    # FF1 → FF2 síncronos: el retardo de FF1 tiene que superar el hold de FF2, el reloj ser
    # lo bastante lento para el setup, y el pulso de reloj lo bastante ancho.
    def red(retardo, th, ts):
        return T.crear_red([T.registro("FF1", retardo, retardo, ts, th),
                            T.registro("FF2", retardo, retardo, ts, th)],
                           ["X"], ["Y"], [("X", "FF1"), ("FF1", "FF2"), ("FF2", "Y")])
    hold = (T.analizar(red(3, 2, 1)).hold_ok, T.analizar(red(1, 2, 1)).hold_ok)
    setup = T.analizar(red(3, 0, 4)).periodo_minimo > T.analizar(red(3, 0, 1)).periodo_minimo
    ancho = (bool(A.simular(A.contador(2), 10, 4, ancho_minimo=6).violaciones),
             bool(A.simular(A.contador(2), 20, 4, ancho_minimo=6).violaciones))
    return ((True, False), True, (True, False)), (hold, setup, ancho)


# --- Georgia Tech ECE 2020/2030: memorias y temporización (cuarta vuelta) -----------------
# Los tamaños se transcriben como en el enunciado: «million» = 2^20, «billion» = 2^30
# (la solución usa log2(1B) = 30 y log2(2 billion) = 31); los anchos en bytes, ×8.

_K = 1024
# id, palabras, ancho y lo que pregunta cada examen: bits de dirección, columnas, decodificador
# de columnas (n a m), palabras por columna, multiplexor (m a 1), número de multiplexores,
# líneas del número de columna y del desplazamiento
_GT_CUADRADO = [
    ("GT-FA08SL-E3-2A", "32M", 8, {"columnas": 16 * _K, "ppc": 2 * _K, "dec": (14, 16 * _K),
                                       "mux": (2 * _K, 1), "lcol": 14, "ldes": 11}),
    ("GT-FA10LW-E3-1A", "4M", 16, {"bits": 22, "columnas": 8 * _K, "dec": (13, 8 * _K), "ppc": 512,
                                       "mux": (512, 1), "ldes": 9}),
    ("GT-FA10SW-E3-2A", "64M", 16, {"columnas": 32 * _K, "dec": (15, 32 * _K), "mux": (2 * _K, 1),
                                        "muxes": 16, "lcol": 15, "ldes": 11}),
    ("GT-SP09LW-E3-1A", "4M", 64, {"columnas": 16 * _K, "ppc": 256, "dec": (14, 16 * _K), "bits": 22,
                                       "mux": (256, 1), "ldes": 8}),
    ("GT-SP09SW-E3-3A", "512M", 8, {"columnas": 64 * _K, "dec": (16, 64 * _K), "mux": (8 * _K, 1),
                                        "muxes": 8, "lcol": 16, "ldes": 13}),
    ("GT-SP10LW-E3-1A", "128M", 8, {"bits": 27, "columnas": 32 * _K, "dec": (15, 32 * _K),
                                        "ppc": 4 * _K, "mux": (4 * _K, 1), "ldes": 12}),
    ("GT-SP10SW-E3-1A", "32M", 8, {"columnas": 16 * _K, "dec": (14, 16 * _K), "mux": (2 * _K, 1),
                                       "muxes": 8, "lcol": 14, "ldes": 11}),
    ("GT-SP11SW-E3-2A", "512M", 8, {"columnas": 64 * _K, "dec": (16, 64 * _K), "mux": (8 * _K, 1),
                                        "muxes": 8, "lcol": 16, "ldes": 13}),
    ("GT-SP11SW-F-3A", "64M", 16, {"columnas": 32 * _K, "dec": (15, 32 * _K), "mux": (2 * _K, 1),
                                       "muxes": 16, "lcol": 15, "ldes": 11}),
    ("GT-SP12LW-E3-1A", "32M", 32, {"bits": 25, "columnas": 32 * _K, "dec": (15, 32 * _K), "ppc": _K,
                                        "mux": (_K, 1), "ldes": 10}),
    ("GT-SP14LW-E3-1A", "16M", 16, {"bits": 24, "columnas": 16 * _K, "dec": (14, 16 * _K), "ppc": _K,
                                        "mux": (_K, 1), "ldes": 10}),
    ("GT-SP19LW-E3-1A", "128M", 32, {"bits": 27, "columnas": 64 * _K, "dec": (16, 64 * _K),
                                         "ppc": 2 * _K, "mux": (2 * _K, 1), "ldes": 11}),
    ("GT-FA10LW-F-4A", "8M", 32, {"bits": 23, "columnas": 16 * _K, "dec": (14, 16 * _K), "ppc": 512,
                                      "mux": (512, 1), "ldes": 9}),
    ("GT-SP10LW-F-4A", "64M", 64, {"bits": 26, "columnas": 64 * _K, "dec": (16, 64 * _K), "ppc": _K,
                                       "mux": (_K, 1), "ldes": 10}),
]


def _gt_cuadrado(palabras, ancho, oficial):
    c = MEM.organizacion_cuadrada(f"{palabras} x {ancho}")
    motor = {"bits": c.bits_direccion, "columnas": c.columnas, "dec": c.decodificador_columnas,
             "ppc": c.palabras_por_columna, "mux": c.mux, "muxes": c.muxes,
             "lcol": c.lineas_columna, "ldes": c.lineas_desplazamiento}
    return oficial, {k: motor[k] for k in oficial}


# id, sistema, chip; oficial: líneas de dirección, chips por banco, bancos, decodificador
# (n a m) y chips en total
_GT_SISTEMA = [
    ('GT-FA08SL-E3-2B', '128M x 64', '32M x 8', (27, 8, 4, (2, 4), 32)),
    ('GT-FA10LW-E3-1B', '256M x 128', '4M x 16', (28, 8, 64, (6, 64), 512)),
    ('GT-FA10SW-E3-2B', '512M x 64', '64M x 16', (29, 4, 8, (3, 8), 32)),
    ('GT-SP09LW-E3-1B', '16M x 32', '2M x 8', (24, 4, 8, (3, 8), 32)),
    ('GT-SP09SW-E3-3B', '256M x 128', '64M x 16', (28, 8, 4, (2, 4), 32)),
    ('GT-SP10LW-E3-1B', '128M x 64', '4M x 16', (27, 4, 32, (5, 32), 128)),
    ('GT-SP10SW-E3-1B', '128M x 64', '16M x 16', (27, 4, 8, (3, 8), 32)),
    ('GT-SP11SW-E3-2B', '2G x 32', '512M x 8', (31, 4, 4, (2, 4), 16)),
    ('GT-SP11SW-F-3B', '512M x 32', '64M x 16', (29, 2, 8, (3, 8), 16)),
    ('GT-SP12LW-E3-1B', '1G x 64', '32M x 32', (30, 2, 32, (5, 32), 64)),
    ('GT-SP14LW-E3-1B', '256M x 64', '16M x 16', (28, 4, 16, (4, 16), 64)),
    ('GT-SP19LW-E3-1B', '8M x 128', '2M x 16', (23, 8, 4, (2, 4), 32)),
    ('GT-FA08SL-F-C', '512M x 64', '64M x 16', (29, 4, 8, (3, 8), 32)),
]


def _gt_sistema(sistema, chip, oficial):
    a = MEM.ampliacion(chip, sistema)
    lineas = len(a.lineas_comunes) + len(a.lineas_decodificador)
    return oficial, (lineas, a.en_paralelo, a.bancos, a.decodificador_nm, a.chips)


def c_gt_sp09sw_f_d():
    # 256M × 8 bytes con chips 16M × 32: líneas, chips por banco, bancos, decodificador y
    # tamaño total en bytes («2 GBytes» = 2^31)
    a = MEM.ampliacion("16M x 32", "256M x 64")
    lineas = len(a.lineas_comunes) + len(a.lineas_decodificador)
    return ((28, 2, 16, (4, 16), 2 ** 31),
            (lineas, a.en_paralelo, a.bancos, a.decodificador_nm, a.objetivo.bits_totales // 8))


def c_gt_12st_03():
    # práctica: X → sumador (100 ns) → biestables D (tpd 20, ts 5, th 2), biestables →
    # sumador (acumulador) y biestables → puerta (10 ns) → Z. Solo se dan retardos de
    # propagación: tcd = tpd (la solución usa 100 ns también para el hold).
    red = T.crear_red([T.combinacional("ADD", 100, 100), T.registro("FF", 20, 20, 5, 2),
                       T.combinacional("AND", 10, 10)], ["X"], ["Z"],
                      [("X", "ADD"), ("FF", "ADD"), ("ADD", "FF"), ("FF", "AND"), ("AND", "Z")])
    i = T.analizar(red)
    # X estable de t = −setup_entrada a t = hold_entrada; Z correcta en tpd_salida; fmax = 1/T
    return ((D(-105), D(-98), D(30), D(125)),
            (-i.setup_entrada, i.hold_entrada, i.tpd_salida["Z"], i.periodo_minimo))


# -- Harris & Harris, 2.ª ed., soluciones impares (tiempos en ps) ---------------------------

def _hh_xor(mejorado=False):
    """Ej. 3.33: biestables tpcq 70, tccq 50, ts 60, th 20; XOR tpd 100, tcd 55. El original
    tiene caminos de 3 XOR (el más largo) y de 1 XOR (el más corto); el mejorado de Alyssa,
    2 XOR en todos."""
    regs = [T.registro(f"R{i}", 50, 70, 60, 20) for i in range(1, 6)]
    xs = [T.combinacional(f"X{i}", 55, 100) for i in range(1, 4)]
    if mejorado:
        con = [("R1", "X1"), ("R2", "X1"), ("R3", "X2"), ("R4", "X2"), ("X1", "X3"),
               ("X2", "X3"), ("X3", "R5")]
    else:
        con = [("R1", "X1"), ("R2", "X1"), ("X1", "X2"), ("R3", "X2"), ("X2", "X3"),
               ("R4", "X3"), ("X3", "R5")]
    # los registros de origen se cargan desde una entrada (no cuenta en registro → registro)
    return T.crear_red(regs + xs, ["E"], [], con + [("E", f"R{i}") for i in range(1, 5)])


# --- Harris & Harris, DDCA 2.ª ed., soluciones impares, síntesis de FSM (cap. 3) ------
# Los datos son la tabla codificada que imprime la solución; el motor sintetiza (D, sin
# tocar el tratamiento de los códigos no usados: indiferentes) y se comparan sus
# ecuaciones con las impresas.

def _compara_ecuaciones(s, oficial: dict, nombres, cuenta=None):
    """Filas (en ``nombres``, el primero el de más peso) en que una ecuación del motor no
    coincide con la oficial. ``cuenta(fila)`` dice qué filas cuentan (por defecto todas)."""
    malas = []
    for f, txt in oficial.items():
        e_of = parse_expr(txt)
        for fila in range(1 << len(nombres)):
            env = {n: (fila >> (len(nombres) - 1 - k)) & 1 for k, n in enumerate(nombres)}
            if cuenta is not None and not cuenta(fila):
                continue
            if evaluate(e_of, env) != evaluate(s.ecuaciones[f], env):
                malas.append((f, fila))
    return malas


def _literales(expr) -> int:
    import re
    return len(re.findall(r"[A-Z][0-9]*'?", str(expr)))


def c_hh2e_3_23():
    """Ej. 3.23: tres estados en dos bits; el código 11 no se usa. La solución imprime las
    ecuaciones mínimas, que usan 11 como indiferente: se comparan en las 16 filas (también
    las de 11) y con el mismo número de literales."""
    m = F.desde_tabla("mealy", ["A", "B"], ["Q"], ["S0", "S1", "S2"], "S0",
                      {"S0": ["S0", "S0", "S1", "S1"], "S1": ["S0", "S2", "S0", "S2"],
                       "S2": ["S0", "S0", "S0", "S2"]},
                      {"S0": "0000", "S1": "0000", "S2": "0001"})
    s = S.sintetizar(m, {"S0": "00", "S1": "01", "S2": "10"}, "D", nombres_bits=["S1", "S0"])
    oficial = {"D_S1": "S0*B + S1*A*B", "D_S0": "S1'*S0'*A", "Q": "S1*A*B"}
    malas = _compara_ecuaciones(s, oficial, ("S1", "S0", "A", "B"))
    malas += [(f, "literales", _literales(s.ecuaciones[f]), _literales(parse_expr(t)))
              for f, t in oficial.items()
              if _literales(s.ecuaciones[f]) != _literales(parse_expr(t))]
    return [], malas


def c_hh2e_3_25():
    """Ej. 3.25: cinco estados en tres bits (011, 110 y 111 no se usan). La solución no
    aprovecha esos códigos (sus ecuaciones no son las mínimas con indiferentes): se comparan
    solo en los códigos usados, como T07-P2C."""
    m = F.desde_tabla("mealy", ["A"], ["Q"], ["S0", "S1", "S2", "S3", "S4"], "S0",
                      {"S0": ["S0", "S1"], "S1": ["S0", "S2"], "S2": ["S3", "S4"],
                       "S3": ["S0", "S1"], "S4": ["S3", "S4"]},
                      {"S0": "00", "S1": "00", "S2": "00", "S3": "01", "S4": "10"})
    cod = {"S0": "000", "S1": "001", "S2": "010", "S3": "100", "S4": "101"}
    s = S.sintetizar(m, cod, "D", nombres_bits=["S2", "S1", "S0"])
    oficial = {"D_S2": "S2'*S1*S0' + S2*S1'*S0", "D_S1": "S2'*S1'*S0*A",
               "D_S0": "A*(S2'*S0' + S2*S1')", "Q": "S2*S1'*S0'*A + S2*S1'*S0*A'"}
    usados = {int(c, 2) for c in cod.values()}
    return [], _compara_ecuaciones(s, oficial, ("S2", "S1", "S0", "A"),
                                   lambda fila: (fila >> 1) in usados)


def c_hh2e_3_27():
    """Ej. 3.27: contador Gray de 3 bits (los 8 códigos usados); salidas = estado."""
    orden = ["000", "001", "011", "010", "110", "111", "101", "100"]
    est = [f"G{c}" for c in orden]
    m = F.desde_tabla("moore", [], ["Q2", "Q1", "Q0"], est, est[0],
                      {e: [est[(k + 1) % 8]] for k, e in enumerate(est)},
                      {e: c for e, c in zip(est, orden, strict=True)})
    s = S.sintetizar(m, {e: c for e, c in zip(est, orden, strict=True)}, "D",
                     nombres_bits=["S2", "S1", "S0"])
    oficial = {"D_S2": "S1*S0' + S2*S0", "D_S1": "S2'*S0 + S1*S0'", "D_S0": "(S2 ^ S1)'",
               "Q2": "S2", "Q1": "S1", "Q0": "S0"}
    return [], _compara_ecuaciones(s, oficial, ("S2", "S1", "S0"))


def c_hh2e_3_29():
    """Ej. 3.29(c): cuatro estados (los 4 códigos usados), entradas B y A, salida Z."""
    m = F.desde_tabla("mealy", ["B", "A"], ["Z"], ["S0", "S1", "S2", "S3"], "S0",
                      {"S0": ["S0", "S3", "S0", "S1"], "S1": ["S0", "S3", "S2", "S1"],
                       "S2": ["S0", "S0", "S2", "S1"], "S3": ["S0", "S3", "S2", "S1"]},
                      {"S0": "0001", "S1": "0111", "S2": "0001", "S3": "0111"})
    s = S.sintetizar(m, {"S0": "00", "S1": "01", "S2": "10", "S3": "11"}, "D",
                     nombres_bits=["S1", "S0"])
    oficial = {"D_S1": "B'*A*(S1' + S0) + B*A'*(S1 + S0')", "D_S0": "A*(S1' + S0 + B)",
               "Z": "B*A + S0*(A + B)"}
    return [], _compara_ecuaciones(s, oficial, ("S1", "S0", "B", "A"))


def c_hh2e_3_33a():
    return D(430), T.analizar(_hh_xor()).periodo_minimo


def c_hh2e_3_33b():
    return D(70), T.desfase_tolerable(_hh_xor(), 500).setup        # a 2 GHz


def c_hh2e_3_33c():
    return D(85), T.desfase_tolerable(_hh_xor()).hold


def c_hh2e_3_33d():
    red = _hh_xor(mejorado=True)
    return (D(330), D(140)), (T.analizar(red).periodo_minimo, T.desfase_tolerable(red).hold)


def _hh_cadena(n, ff, comb):
    """R0 → n bloques combinacionales en cadena → R1."""
    regs = [T.registro("R0", *ff), T.registro("R1", *ff)]
    cs = [T.combinacional(f"C{i}", *comb) for i in range(n)]
    nodos = ["R0"] + [c.nombre for c in cs] + ["R1"]
    return T.crear_red(regs + cs, ["E"], [], [("E", "R0"), *pairwise(nodos)])


def _hh_niveles_maximos(periodo, ff, comb):
    # el motor da el periodo mínimo de cada cadena; aquí solo se busca la más larga que cabe
    n = 1
    while T.analizar(_hh_cadena(n + 1, ff, comb)).periodo_minimo <= periodo:
        n += 1
    return n


_HH_CLB = (("0.5", "0.72", "0.53", 0), ("0.3", "0.61"))          # ns (ej. 3.35)
_HH_LE = ((199, 199, 76, 0), (627, 627))                         # ps (ej. 5.57/5.59)


def c_hh2e_3_35a():
    return 38, _hh_niveles_maximos(25, *_HH_CLB)                    # 40 MHz


def c_hh2e_3_35b():
    return D("0.8"), T.desfase_tolerable(_hh_cadena(1, *_HH_CLB)).hold


def c_hh2e_3_37():
    # 1 GHz, cambios del dato N = 0,5 /s, T0 = 110 ps, ts = 70 ps, τ = 100 ps; MTBF de 50 años
    # de 3,15·10^7 s. Harris usa t_r = Tc − ts (sin tpcq: tpd = 0 aquí). «Esperar k ciclos» =
    # k + 1 etapas en el convenio t_r = (etapas − 1)(Tc − tpd − ts) del motor.
    ps = D("1e-12")
    args = (D("1e9"), D("0.5"), 0, 70 * ps, 100 * ps, 110 * ps)
    p1 = 1 / MT.mtbf_sincronizador(2, *args).mtbf_s
    p2 = 1 / MT.mtbf_sincronizador(3, *args).mtbf_s
    ciclos = MT.etapas_necesarias(50 * D("3.15e7"), *args) - 1
    # la solución da dos cifras significativas: se redondea el valor del motor a dos
    return (D("5.0e-6"), D("4.6e-10"), 2), (D(f"{p1:.1e}"), D(f"{p2:.1e}"), ciclos)


def c_hh2e_3_39():
    # MTBF × 10 con τ = 30 ps (despreciando el cambio de T0/Tc): cuánto más largo el ciclo.
    # El MTBF de partida y la tasa no importan (se cancelan); se toman dos cualesquiera.
    ps = D("1e-12")
    base = (30 * ps, 20 * ps, D("1e9"), D("1e3"))
    dif = MT.resolucion_para_mtbf(D("1e4"), *base) - MT.resolucion_para_mtbf(D("1e3"), *base)
    return 69, int((dif / ps).quantize(D(1)))


def c_hh2e_5_57b():
    return D(902), T.analizar(_hh_cadena(1, *_HH_LE)).periodo_minimo


def c_hh2e_5_57c_skew():
    return D(826), T.desfase_tolerable(_hh_cadena(1, *_HH_LE)).hold


def _hh_le_con_desfase(destino):
    regs = [T.registro("R0", *_HH_LE[0]), T.registro("R1", *_HH_LE[0], reloj=destino)]
    return T.crear_red(regs + [T.combinacional("LE", *_HH_LE[1])], ["E"], [],
                       [("E", "R0"), ("R0", "LE"), ("LE", "R1")])


def c_hh2e_5_57c_hold():
    # con 3 ns de desfase, la solución dice «3 ns is less than 826 ps, so there is no hold
    # time violation»; el motor ve el hold incumplido (3000 > 826)
    return True, T.analizar(_hh_le_con_desfase(3000)).hold_ok


def c_hh2e_5_57c_tc():
    # periodo con 3 ns de desfase por el lado del setup (reloj del destino adelantado)
    return D(3902), max(r.valor for r in T.analizar(_hh_le_con_desfase(-3000)).setup)


def c_hh2e_5_59():
    return 15, _hh_niveles_maximos(D(10000), *_HH_LE)            # 100 MHz


# --- WUSTL CSE 260M (2013), «Timing», ejercicios 1–3 con solución ------------------------


def _wustl_ex1():
    """Ej. 1: máquina de estados genérica. Lógica de estado siguiente: retardo máximo 3 ns;
    «Flip-flops» (un banco: varios biestables de estado, aquí dos) con retardo máximo 1,5 ns;
    setup 1,5 ns. El enunciado no da retardos mínimos ni hold: se ponen a 0 y no intervienen
    en lo que se pregunta (el periodo por el lado del setup)."""
    regs = [T.registro(f"F{i}", 0, "1.5", "1.5", 0) for i in range(2)]
    con = [("ENTRADAS", "NS"), ("F0", "NS"), ("F1", "NS"), ("NS", "F0"), ("NS", "F1")]
    return T.crear_red(regs + [T.combinacional("NS", 0, 3)], ["ENTRADAS"], [], con)


def _wustl_ex2():
    """Ej. 2 (figura): biestables s0 y s1 (setup 2, hold 0,5, retardo de 1 a 3 ns). Bloque
    de arriba (1–5 ns): A, B, s0 y s1 → s0. Bloque de abajo (0–3 ns): B, s0 y s1 → s1. Bloque
    de salida (2–4 ns): s0 y s1 → X. En la figura la línea de A llega al bloque de arriba con
    un punto de unión también sobre B (y la solución habla de un camino de 5 ns desde B)."""
    regs = [T.registro(n, 1, 3, 2, "0.5") for n in ("s0", "s1")]
    combs = [T.combinacional("ARRIBA", 1, 5), T.combinacional("ABAJO", 0, 3),
             T.combinacional("SALIDA", 2, 4)]
    con = [("A", "ARRIBA"), ("B", "ARRIBA"), ("s0", "ARRIBA"), ("s1", "ARRIBA"),
           ("ARRIBA", "s0"), ("B", "ABAJO"), ("s0", "ABAJO"), ("s1", "ABAJO"), ("ABAJO", "s1"),
           ("s0", "SALIDA"), ("s1", "SALIDA"), ("SALIDA", "X")]
    return T.crear_red(regs + combs, ["A", "B"], ["X"], con)


def c_wustl_ex1():
    return D("6.5"), T.con_desfase(_wustl_ex1(), "0.5").periodo_minimo


def c_wustl_ex2a():
    return True, T.con_desfase(_wustl_ex2(), "0.3").hold_ok        # «no hold time violations»


def c_wustl_ex2b():
    return D("10.3"), T.con_desfase(_wustl_ex2(), "0.3").periodo_minimo


def c_wustl_ex2c():
    return D(5), T.analizar(_wustl_ex2()).setup_por_entrada["B"]    # ns antes del flanco


def c_wustl_ex2d():
    return D(7), T.analizar(_wustl_ex2()).tpd_salida["X"]


#: Ej. 3: α = 50 µs entre cambios, T0 = 3 ns, τ = 2 ns (en segundos).
_WUSTL_EX3 = ("2e-9", "3e-9", "50e-6")


def c_wustl_ex3a():
    # la solución imprime 24 735×10⁻⁶ s (truncado en la última cifra): tolerancia 1×10⁻⁶ s
    m = MT.mtbf_periodos("10e-9", *_WUSTL_EX3).mtbf_s
    return True, abs(m - D("24735e-6")) <= D("1e-6")


def c_wustl_ex3b():
    return D("54e-9"), MT.periodo_para_mtbf(10, *_WUSTL_EX3, paso="1e-9", unidad="años")


def c_wustl_ex3c():
    return D("67e-9"), MT.periodo_para_mtbf(10_000, *_WUSTL_EX3, paso="1e-9", unidad="años")


# --- Texas Instruments, SDYA006 «Metastable Response in 5-V Logic Circuits» (1997) ----------
#
# Nota de aplicación con **medidas de biestables reales** (MTBF frente al tiempo de espera tx,
# figura 8) y ejemplos resueltos. Unidades: se transcriben en segundos y hercios (potencias de
# diez); la constante «T» de TI es la pendiente 1/τ (en 1/ns: × 10⁹ en 1/s).


def c_ti_eq2():
    # ec. (1)–(2): MTBF = 1/(fin·fclk·td) con fclk = 1 MHz, fin = 1 kHz, td = 30 ps → 33,3 s.
    # La ec. (1) no tiene tiempo de espera (t_r = 0, sin τ). La ec. (2) escribe «1 Hz» en el
    # denominador; con fin = 1 kHz del enunciado sale su 33,3 s (errata tipográfica).
    m = MT.mtbf(0, None, D("30e-12"), D("1e6"), D("1e3")).mtbf_s
    return D("33.3"), D(f"{m:.3g}")


def _ti_als():
    # ec. (9): lecturas de la recta 74ALS de la figura 8 (fclk = 1 MHz, fin = 500 kHz):
    # MTBF 10⁻² s a 10,5 ns y 10² s a 19,5 ns
    return MT.ajustar_mtbf(D("10.5e-9"), D("1e-2"), D("19.5e-9"), D("1e2"), D("1e6"),
                           D("500e3"))


def c_ti_eq9():
    # T = 1,02/ns (tres cifras)
    return D("1.02e9"), D(f"{_ti_als().pendiente:.3g}")


def c_ti_eq11():
    # To = 8,7·10⁻⁶ s (ec. 11 y tabla 1). TI calcula To con T ya redondeado a 1,02/ns; con
    # T exacto el motor da 9,28·10⁻⁶. Tolerancia relativa 11 %: el redondeo de T a tres cifras
    # (± 0,005/ns) mueve e^(T·19,5 ns) hasta un factor e^(0,005·19,5) = 1,102, y el de To a dos
    # cifras otro 0,6 %.
    t_w = _ti_als().t_w
    return True, abs(t_w / D("8.7e-6") - 1) <= D("0.11")


#: ec. (14)–(16): sincronizador de interrupciones; las cuentas usan fclk = 25 MHz y tsu = 15 ns
#: (la lista de datos dice 10 MHz y 25 ns, pero la ec. (15) y los dos resultados usan 25 MHz y
#: 15 ns: se transcribe la ec. (15)); fin = 10 kHz; tx = 1/fclk − tsu, sin tpd (tpd = 0, el
#: convenio de TI, como el de Harris & Harris); dos etapas: espera de un periodo.
_TI_SINC = (2, D("25e6"), D("10e3"), 0, D("15e-9"), None)


def c_ti_eq16():
    # SN74ALS74: T = 1,0/ns, To = 8,8·10⁻⁶ s (así en la ec. 16; la tabla da 8,7) → 3273 s
    m = MT.mtbf_sincronizador(*_TI_SINC, D("8.8e-6"), pendiente=D("1.0e9")).mtbf_s
    return D(3273), D(f"{m:.4g}")


def c_ti_as74():
    # SN74AS74 (tabla 1: T = 4,0/ns, To = 1,4·10³ s), los mismos datos → 2,4·10²¹ años
    m = MT.mtbf_sincronizador(*_TI_SINC, D("1.4e3"), pendiente=D("4.0e9")).mtbf_anios
    return D("2.4e21"), D(f"{m:.2g}")


# --- los mismos ejercicios por el análisis con fases (``seq.sta``, ``periodo_exacto``) --------
#
# No son ejercicios nuevos: la misma figura, transcrita con los constructores de ``sta`` (un
# reloj P que sube en 0 y baja a mitad de periodo; su periodo es solo la referencia de las
# fases, y ``periodo_exacto`` da el mínimo). Donde la pregunta es el periodo **por el lado
# del setup** (WUSTL-T-EX1, sin hold en el enunciado; HH2E-5-57C-TC, cuyo hold con 3 ns de
# desfase falla), ``periodo_exacto(..., solo_setup=True)``.


def _sta_red(periodo, regs, combs, entradas, con, incertidumbre=0):
    from academic_core.domain.digital.seq import sta as STA
    els = [STA.ff(n, *t, "P") for n, t in regs] + [STA.comb(n, *t) for n, t in combs]
    return STA.crear_red([STA.reloj("P", periodo, 0, Fraction(periodo, 2))], els, entradas,
                         con, incertidumbre=incertidumbre)


def _minimo_sta(red, solo_setup=False):
    from academic_core.domain.digital.seq import sta as STA
    return STA.periodo_exacto(red, solo_setup=solo_setup).minimo


def c_wustl_ex1_sta():
    regs = [(f"F{i}", (0, "1.5", "1.5", 0)) for i in range(2)]
    con = [("ENTRADAS", "NS"), ("F0", "NS"), ("F1", "NS"), ("NS", "F0"), ("NS", "F1")]
    red = _sta_red(10, regs, [("NS", (0, 3))], ["ENTRADAS"], con, incertidumbre="0.5")
    return Fraction("6.5"), _minimo_sta(red, solo_setup=True)


def c_hh2e_5_57c_tc_sta():
    red = _sta_red(1000, [("R0", _HH_LE[0]), ("R1", _HH_LE[0])], [("LE", _HH_LE[1])], ["E"],
                   [("E", "R0"), ("R0", "LE"), ("LE", "R1")], incertidumbre=3000)
    return 3902, _minimo_sta(red, solo_setup=True)


def c_hh2e_3_33a_sta():
    regs = [(f"R{i}", (50, 70, 60, 20)) for i in range(1, 6)]
    con = [("R1", "X1"), ("R2", "X1"), ("X1", "X2"), ("R3", "X2"), ("X2", "X3"),
           ("R4", "X3"), ("X3", "R5")] + [("E", f"R{i}") for i in range(1, 5)]
    red = _sta_red(500, regs, [(f"X{i}", (55, 100)) for i in range(1, 4)], ["E"], con)
    return 430, _minimo_sta(red)


def c_hh2e_5_57b_sta():
    red = _sta_red(1000, [("R0", _HH_LE[0]), ("R1", _HH_LE[0])], [("LE", _HH_LE[1])], ["E"],
                   [("E", "R0"), ("R0", "LE"), ("LE", "R1")])
    return 902, _minimo_sta(red)


def c_wustl_ex2b_sta():
    regs = [(n, (1, 3, 2, "0.5")) for n in ("s0", "s1")]
    combs = [("ARRIBA", (1, 5)), ("ABAJO", (0, 3)), ("SALIDA", (2, 4))]
    con = [("A", "ARRIBA"), ("B", "ARRIBA"), ("s0", "ARRIBA"), ("s1", "ARRIBA"),
           ("ARRIBA", "s0"), ("B", "ABAJO"), ("s0", "ABAJO"), ("s1", "ABAJO"), ("ABAJO", "s1"),
           ("s0", "SALIDA"), ("s1", "SALIDA")]
    # «SALIDA» va a X, que no es un elemento de sta (las salidas sin restricción no se analizan)
    red = _sta_red(10, regs, combs, ["A", "B"], con, incertidumbre="0.3")
    return Fraction("10.3"), _minimo_sta(red)


#: Casos de DL-8 en los que el motor no coincide con la respuesta oficial.
DL8_DISCREPAN = {"HH2E-3-29": (
    "discrepa: la ecuación impresa S'1 = B'A(S1' + S0) + BA'(S1 + S0') contradice la tabla "
    "3.6 de la propia solución en dos filas (estado 00 con BA = 10 va a 00, no a 1x; estado 01 "
    "con BA = 10 va a 10) y el diagrama (S0 se queda con A'); con BA'(S1 + S0) cuadraría. La "
    "edición RISC-V (2021) imprime la misma ecuación. El motor sigue la tabla; S'0 y Z coinciden"),
    "HH2E-5-57C-HOLD": (
    "discrepa: la solución dice que 3 ns de desfase no violan el hold porque «3 ns is less "
    "than 826 ps»; 3 ns = 3000 ps > 826 ps y el motor (y la propia cota de la solución) dan "
    "hold incumplido"),
    "WUSTL-T-EX2C": (
    "discrepa: la solución dice «Input B has a maximum delay path of 5 ns, so it must be stable "
    "by 3+2=5 ns before the clock rises»; con un camino de 5 ns y setup 2 el motor da 7 (5 + 2); "
    "el 3 + 2 de la solución parece el camino de B por el bloque de abajo (3 ns)"),
    "TI-SDYA006-EQ16": (
    "discrepa: con los datos de la propia ec. (16), e^(1,0·25)/(25 MHz·10 kHz·8,8·10⁻⁶) = "
    "32 729 s (unas 9 h); la nota da 3273 s ≈ 54 min, diez veces menos")}


CASOS = {
    "T07-P2B": c_t07_p2b, "T07-P2C": c_t07_p2c, "T07-P3A": c_t07_p3a, "T07-P3B": c_t07_p3b,
    "T07-P5B": c_t07_p5b, "T07-P6A": c_t07_p6a, "T07-P6B": c_t07_p6b, "T07-P7A": c_t07_p7a,
    "T07-P7B": c_t07_p7b, "T07-P7C": c_t07_p7c, "T07-P7D": c_t07_p7d, "T07-P7E": c_t07_p7e,
    "T07-P8A": c_t07_p8a, "T07-P8B": c_t07_p8b, "T07-P8C": c_t07_p8c, "T07-P8D": c_t07_p8d,
    "W17FSM-P1A-A": c_w17fsm_p1a_a, "W17FSM-P1A-B": c_w17fsm_p1a_b,
    "W17FSM-P1A-C": c_w17fsm_p1a_c, "W17FSM-P1C": c_w17fsm_p1c, "W17FSM-P2": c_w17fsm_p2,
    "W17FSM-P3": c_w17fsm_p3, "W17FSM-P4A": c_w17fsm_p4a, "W17FSM-P4B": c_w17fsm_p4b,
    "W17FSM-P4C": c_w17fsm_p4c, "W17FSM-P5A": c_w17fsm_p5a, "W17FSM-P6A": c_w17fsm_p6a,
    "W17FSM-P6B": c_w17fsm_p6b,
    "W17SEQ-P1A": c_w17seq_p1a, "W17SEQ-P1B": c_w17seq_p1b, "W17SEQ-P1C": c_w17seq_p1c,
    "W17SEQ-P2A": c_w17seq_p2a, "W17SEQ-P2B": c_w17seq_p2b, "W17SEQ-P2C": c_w17seq_p2c,
    "W17SEQ-P2D": c_w17seq_p2d, "W17SEQ-P4A": c_w17seq_p4a, "W17SEQ-P4B": c_w17seq_p4b,
    "W17SEQ-P4C": c_w17seq_p4c, "W17SEQ-P4D": c_w17seq_p4d, "W17SEQ-P5A": c_w17seq_p5a,
    "W17SEQ-P5B": c_w17seq_p5b, "W17SEQ-P5C": c_w17seq_p5c, "W17SEQ-P5D": c_w17seq_p5d,
    "Q09B-P1D": c_q09b_p1d, "Q09B-P3A": c_q09b_p3a, "Q09B-P3B": c_q09b_p3b,
    "Q09B-P3C": c_q09b_p3c, "Q09B-P3D": c_q09b_p3d, "Q09B-P3E": c_q09b_p3e,
    "Q09B-P3F": c_q09b_p3f,
    "KUPH-CNT-Q10": c_kuph_cnt_q10, "KUPH-CNT-Q18": c_kuph_cnt_q18,
    "KUPH-CNT-Q19": c_kuph_cnt_q19, "KUPH-CNT-Q20": c_kuph_cnt_q20,
    "KUPH-FF-Q10": c_kuph_ff_q10, "KUPH-FF-Q13": c_kuph_ff_q13, "KUPH-FF-Q21": c_kuph_ff_q21,
    "KUPH-FF-Q24": c_kuph_ff_q24, "KUPH-SR-Q16": c_kuph_sr_q16, "KUPH-SR-Q17": c_kuph_sr_q17,
    "KUPH-MEM-Q9": c_kuph_mem_q9, "KUPH-MEM-Q10": c_kuph_mem_q10,
    "KUPH-MEM-Q13": c_kuph_mem_q13, "KUPH-MEM-Q14": c_kuph_mem_q14,
    "KUPH-LAT-Q10": c_kuph_lat_q10, "KUPH-LAT-Q11": c_kuph_lat_q11,
    "KUPH-LAT-Q17": c_kuph_lat_q17, "KUPH-LAT-Q26": c_kuph_lat_q26,
    "KUPH-SR-Q13": c_kuph_sr_q13, "KUPH-SR-Q18": c_kuph_sr_q18, "KUPH-FF-Q22": c_kuph_ff_q22,
    "GT-SP09SW-F-D": c_gt_sp09sw_f_d, "GT-12ST-03": c_gt_12st_03,
    "HH2E-3-23": c_hh2e_3_23, "HH2E-3-25": c_hh2e_3_25, "HH2E-3-27": c_hh2e_3_27,
    "HH2E-3-29": c_hh2e_3_29,
    "HH2E-3-33A": c_hh2e_3_33a, "HH2E-3-33B": c_hh2e_3_33b, "HH2E-3-33C": c_hh2e_3_33c,
    "HH2E-3-33D": c_hh2e_3_33d, "HH2E-3-35A": c_hh2e_3_35a, "HH2E-3-35B": c_hh2e_3_35b,
    "HH2E-3-37": c_hh2e_3_37, "HH2E-3-39": c_hh2e_3_39, "HH2E-5-57B": c_hh2e_5_57b,
    "HH2E-5-57C-SKEW": c_hh2e_5_57c_skew, "HH2E-5-57C-HOLD": c_hh2e_5_57c_hold,
    "HH2E-5-57C-TC": c_hh2e_5_57c_tc, "HH2E-5-59": c_hh2e_5_59,
    "WUSTL-T-EX1": c_wustl_ex1, "WUSTL-T-EX2A": c_wustl_ex2a, "WUSTL-T-EX2B": c_wustl_ex2b,
    "WUSTL-T-EX2C": c_wustl_ex2c, "WUSTL-T-EX2D": c_wustl_ex2d, "WUSTL-T-EX3A": c_wustl_ex3a,
    "WUSTL-T-EX3B": c_wustl_ex3b, "WUSTL-T-EX3C": c_wustl_ex3c,
    "HH2E-3-33A-STA": c_hh2e_3_33a_sta, "HH2E-5-57B-STA": c_hh2e_5_57b_sta,
    "WUSTL-T-EX2B-STA": c_wustl_ex2b_sta, "WUSTL-T-EX1-STA": c_wustl_ex1_sta,
    "HH2E-5-57C-TC-STA": c_hh2e_5_57c_tc_sta,
    "TI-SDYA006-EQ2": c_ti_eq2, "TI-SDYA006-EQ9": c_ti_eq9, "TI-SDYA006-EQ11": c_ti_eq11,
    "TI-SDYA006-EQ16": c_ti_eq16, "TI-SDYA006-AS74": c_ti_as74,
}
CASOS.update({cid: (lambda p=p, w=w, o=o: _gt_cuadrado(p, w, o)) for cid, p, w, o in _GT_CUADRADO})
CASOS.update({cid: (lambda s_=s_, c=c, o=o: _gt_sistema(s_, c, o))
              for cid, s_, c, o in _GT_SISTEMA})
DL8_IDS = list(CASOS)


@pytest.mark.parametrize("cid", [
    pytest.param(c, marks=pytest.mark.xfail(strict=True, reason=DL8_DISCREPAN[c]))
    if c in DL8_DISCREPAN else c for c in DL8_IDS])
def test_caso_oficial(cid):
    oficial, motor = CASOS[cid]()
    assert motor == oficial, f"{cid}: oficial {oficial!r}, motor {motor!r}"


def test_q09b_sin_tcd_de_rom_no_hay_periodo():
    """Con tcd de la ROM 0 el hold 0.5 + 0 ≥ 0.6 falla: el motor no inventa un periodo."""
    i = T.analizar(_q09b_red("0"))
    assert i.periodo_minimo is None and not i.hold_ok


# Cada caso KUPH-* cita la respuesta oficial; la cita tiene que estar, literal, en el extracto
# archivado (docs/labs/fuentes/kuphaldt/), y la pregunta citada, en el archivo de esa hoja.
_FUENTES = Path(__file__).resolve().parents[1] / "docs" / "labs" / "fuentes" / "kuphaldt"
CITAS_KUPH = {
    "KUPH-CNT-Q10": ("counters", 10, "force the counter to zero (0000) or full count (1111)"),
    "KUPH-CNT-Q18": ("counters", 18,
                     "Four bit counter modulus = 16.\nEight bit counter modulus = 256."),
    "KUPH-CNT-Q19": ("counters", 19, "a simple wire move (from output Q1 to Q0)"),
    "KUPH-CNT-Q20": ("counters", 20, "Cascade two decade counters together, with a NAND gate to "
                                     "decode when the output is equal to 60"),
    "KUPH-FF-Q10": ("flip-flop-circuits", 10, "Set by making S high, R low, and E high."),
    "KUPH-FF-Q13": ("flip-flop-circuits", 13, "Toggle by activating J and K simultaneously, and "
                                              "clocking C."),
    "KUPH-FF-Q21": ("flip-flop-circuits", 21, "fout = 120 Hz"),
    "KUPH-FF-Q22": ("flip-flop-circuits", 22, "The propagation delay time of FF1 must also be "
                                              "larger than the hold time of FF2."),
    "KUPH-FF-Q24": ("flip-flop-circuits", 24, "the flip-flop must switch to the opposite state"),
    "KUPH-SR-Q13": ("shift-registers", 13, "input data in either serial or parallel form, as well "
                                           "as output data in either serial or parallel form"),
    "KUPH-SR-Q16": ("shift-registers", 16, "one-half (or approximately one-half)"),
    "KUPH-SR-Q17": ("shift-registers", 17, "continuously high for at least four clock pulses"),
    "KUPH-SR-Q18": ("shift-registers", 18, "achieving the initial “high” state in the first bit"),
    "KUPH-LAT-Q10": ("latch-circuits", 10, "The normal power-up state of a latch circuit is "
                                           "unpredictable, so long as both the inputs are "
                                           "inactive."),
    "KUPH-LAT-Q11": ("latch-circuits", 11, "When the Enable input is low (0), the circuit ignores "
                                           "the Set and Reset inputs"),
    "KUPH-LAT-Q17": ("latch-circuits", 17,
                     "holding that last valid input states on their Q outputs"),
    "KUPH-LAT-Q26": ("latch-circuits", 26, "outputs immediately and asynchronously "
                                           "(transparently) follow the input signal(s) when "
                                           "enabled"),
    "KUPH-MEM-Q9": ("memory-devices", 9, "There are 4096 addresses inside this ROM chip, for a "
                                         "total of 32768 bits of data storage. This chip will have "
                                         "twelve address bits and eight data bits."),
    "KUPH-MEM-Q10": ("memory-devices", 10, "Ideal memory organization: 8k × 8, thirteen address "
                                           "bits required."),
    "KUPH-MEM-Q13": ("memory-devices", 13, "Use four memory chips: parallel the ten address lines"),
    "KUPH-MEM-Q14": ("memory-devices", 14, "used twice to select any arbitrary address, bringing "
                                           "in 12 bits worth of the 24-bit address at a time"),
}


def _pregunta(hoja: str, n: int) -> str:
    texto = (_FUENTES / f"{hoja}.md").read_text(encoding="utf-8")
    trozos = texto.split(f"## Question {n} (")
    assert len(trozos) == 2, f"{hoja}: falta la pregunta {n}"
    return trozos[1].split("\n## Question ")[0]


def test_kuphaldt_citas_en_el_archivo():
    kuph = {c for c in CASOS if c.startswith("KUPH-")}
    assert kuph == set(CITAS_KUPH), kuph ^ set(CITAS_KUPH)
    for cid, (hoja, n, cita) in CITAS_KUPH.items():
        bloque = _pregunta(hoja, n)
        respuesta = bloque.split("--- Respuesta (Reveal answer) ---", 1)
        assert len(respuesta) == 2, cid
        assert cita in respuesta[1], f"{cid}: la cita no está en la respuesta archivada"
        assert "CC BY 1.0" in (_FUENTES / f"{hoja}.md").read_text(encoding="utf-8")
