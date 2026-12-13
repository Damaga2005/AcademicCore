# SPDX-License-Identifier: MIT
"""DL-14 corte 1 (asíncronos en modo fundamental): el motor contra soluciones oficiales
(AGENTS.md, regla 11).

Fuentes (material de curso con los ejemplos resueltos; sin licencia abierta: no se
versionan; URL y SHA-256 en ``docs/labs/DIGITAL_DL14_MATRIX.md`` §2):

- ``WAT-*``: M. Sachdev, E&CE 223 *Digital Circuits & Systems*, Universidad de Waterloo,
  «Lecture Transparencies (Asynchronous Sequential Circuits)», págs. 216–243 (los ejemplos
  del cap. 9 de Mano).
- ``NCU-*``: «Chapter 9 Asynchronous Sequential Logic», curso DSD06, National Central
  University (Taiwán), transparencias 9-1…9-31 (los mismos ejemplos de Mano).
- ``KTH-*``: IE1204 *Digital Design*, KTH, «F12: Asynchronous Sequential Machines» (HT14;
  los ejemplos de Brown y Vranesic, cap. 9).

El test solo transcribe el enunciado (ecuaciones, circuito de latches o tabla dada, en sus
nombres y en el orden de columnas de la figura) y la respuesta impresa; el motor
(``domain.digital.seq.fundamental``) hace el resto. Ninguna respuesta se calcula con el
motor ni se le pasa como dato.

Estos ejemplos se vieron mientras se escribía el motor: **no** son una pasada sin ajustar
(ver la matriz).
"""

from __future__ import annotations

from itertools import product
from pathlib import Path

import pytest

from academic_core.domain.digital.boolean.expr import evaluate, to_text, variables
from academic_core.domain.digital.boolean.parse import parse_expr
from academic_core.domain.digital.seq import fundamental as F

GRAY2 = ["00", "01", "11", "10"]
BIN2 = ["00", "01", "10", "11"]


def _tabla(ex_o_analisis, filas, columnas, k):
    """La tabla de transición del motor en el orden de filas y columnas de la figura."""
    a = ex_o_analisis
    return {f: [format(a.tabla[(int(f, 2), int(c, 2))], f"0{k}b") for c in columnas] for f in filas}


def _misma_funcion(e1, e2) -> bool:
    vs = sorted(set(variables(e1)) | set(variables(e2)))
    return all(evaluate(e1, dict(zip(vs, b))) == evaluate(e2, dict(zip(vs, b)))
               for b in product((0, 1), repeat=len(vs)))


def _terminos(e) -> set:
    return {frozenset(t.replace(" ", "") for t in [p]) for p in to_text(e).split(" + ")}


# -- casos --------------------------------------------------------------------------------

def wat_220_tabla():
    """Waterloo p. 220–221: Y2 = x2'x1y2 + x2x1y1 + x2x1'y1', Y1 = x2'x1 + x2y1; tabla de
    transición (filas y2y1, columnas x2x1 en Gray)."""
    ex = F.excitacion(["x2", "x1"], ["y2", "y1"],
                      {"y2": "x2'x1y2 + x2x1y1 + x2x1'y1'", "y1": "x2'x1 + x2y1"})
    got = _tabla(F.analizar(ex), ["00", "01", "11", "10"], GRAY2, 2)
    return got, {"00": ["00", "01", "00", "10"], "01": ["00", "01", "11", "01"],
                 "11": ["00", "11", "11", "01"], "10": ["00", "11", "00", "10"]}


def wat_224_no_critica():
    """Waterloo p. 224 (izquierda): tabla dada; desde 00 estable con x = 0, x pasa a 1 y van
    a 11 las cuatro filas: carrera no crítica (00 → 11, 00 → 01 → 11, 00 → 10 → 11)."""
    a = F.excitacion_de_tabla(["x"], ["y1", "y2"],
                              {"00": ["00", "11"], "01": ["-", "11"], "11": ["-", "11"], "10": ["-", "11"]},
                              ["0", "1"])
    t = next(t for t in F.analizar_tabla(a).transiciones if (t.codigo, t.comb, t.nueva) == (0, 0, 1))
    return (t.destinos.tipo, t.destinos.estables), ("no_critica", (3,))


def wat_224_critica():
    """Waterloo p. 224 (derecha): 01 y 10 son estables con x = 1: carrera crítica, con
    destinos 11, 01 y 10."""
    a = F.excitacion_de_tabla(["x"], ["y1", "y2"],
                              {"00": ["00", "11"], "01": ["-", "01"], "11": ["-", "11"], "10": ["-", "10"]},
                              ["0", "1"])
    t = next(t for t in F.analizar_tabla(a).transiciones if (t.codigo, t.comb, t.nueva) == (0, 0, 1))
    return (t.destinos.tipo, set(t.destinos.estables)), ("critica", {0b11, 0b01, 0b10})


def wat_225_oscila():
    """Waterloo p. 225 y NCU 9-16: Y = x1'x2 + x2y'; la columna x1x2 = 11 no tiene estado
    estable (el circuito oscila)."""
    ex = F.excitacion(["x1", "x2"], ["y"], {"y": "x1'x2 + x2y'"})
    an = F.analizar(ex)
    tabla = {f: [str(an.tabla[(int(f), int(c, 2))]) for c in GRAY2] for f in ("0", "1")}
    return (tabla, an.columnas_sin_estable), ({"0": ["0", "1", "1", "0"], "1": ["0", "1", "0", "0"]},
                                              (0b11,))


def _latches_mano():
    return F.desde_latches(["x1", "x2"], {"y1": ("x1y2", "x1'x2'"), "y2": ("x1x2", "x2'y1")}, "NOR")


def wat_229_latches():
    """Waterloo p. 228–229 y NCU 9-22: latches NOR con S1 = x1y2, R1 = x1'x2', S2 = x1x2,
    R2 = x2'y1: S·R = 0 en los dos; Y1 = x1y2 + x1y1 + x2y1, Y2 = x1x2 + x2y2 + y1'y2 y la
    tabla de transición."""
    ex, malas = _latches_mano()
    y1, y2 = ex.ecuaciones
    got = (not malas, _misma_funcion(y1, parse_expr("x1y2 + x1y1 + x2y1")),
           _misma_funcion(y2, parse_expr("x1x2 + x2y2 + y1'y2")),
           _tabla(F.analizar(ex), ["00", "01", "11", "10"], GRAY2, 2))
    return got, (True, True, True, {"00": ["00", "00", "01", "00"], "01": ["01", "01", "11", "11"],
                                    "11": ["00", "11", "11", "10"], "10": ["00", "10", "11", "10"]})


def ncu_922_carrera_critica():
    """NCU 9-22: la carrera crítica del mismo circuito, en y1y2 = 11 cuando x1x2 pasa de 01
    a 00 (puede acabar en 00 o en 01)."""
    ex, _ = _latches_mano()
    crit = {(t.codigo, t.comb, t.nueva): set(t.destinos.estables) for t in F.analizar(ex).criticas}
    return crit, {(0b11, 0b01, 0b00): {0b00, 0b01}}


def ncu_922_estables():
    """NCU 9-22: los estados totales estables (rodeados) del mismo circuito."""
    ex, _ = _latches_mano()
    est = {(format(y, "02b"), format(c, "02b")) for y, c in F.analizar(ex).estables}
    return est, {("00", "00"), ("00", "01"), ("00", "10"), ("01", "00"), ("01", "01"),
                 ("11", "01"), ("11", "11"), ("10", "01"), ("10", "10")}


def wat_230_sr():
    """Waterloo p. 230 y NCU 9-24: con la tabla de transición dada (Y = 1 en x1x2 = 10 y,
    con y = 1, también en 11), los latches SR: S = x1x2', R = x1'."""
    a = F.excitacion_de_tabla(["x1", "x2"], ["y"], {"0": ["0", "0", "0", "1"], "1": ["0", "0", "1", "1"]}, GRAY2)
    (l,) = F.excitacion_sr(a, ["y"])
    return ((_misma_funcion(l.s.expr, parse_expr("x1x2'")), _misma_funcion(l.r.expr, parse_expr("x1'")),
             l.conflictos), (True, True, ()))


def _latch_d():
    return F.tabla_flujo(["D", "G"], {"a": ["c,-", "a,0", "b,-", "-,-"], "b": ["-,-", "a,-", "b,1", "e,-"],
                                     "c": ["c,0", "a,-", "-,-", "d,-"], "d": ["c,-", "-,-", "b,-", "d,0"],
                                     "e": ["f,-", "-,-", "b,-", "e,1"], "f": ["f,1", "a,-", "-,-", "e,-"]},
                         GRAY2, ["Q"])


def wat_234_reduccion():
    """Waterloo p. 233–234 y NCU 9-28/29 (latch D con G): la tabla primitiva se reduce a dos
    filas, (a, c, d) y (b, e, f)."""
    r = F.reducir(_latch_d())
    return (len(r.tabla.estados), (("a", "c", "d"), ("b", "e", "f")) in [tuple(sorted(c)) for c in r.cubiertas]), \
        (2, True)


def wat_235_ecuacion():
    """Waterloo p. 235 y NCU 9-30: con una variable, Y = DG + G'y."""
    r = F.reducir(_latch_d())
    a = F.asignar(r.tabla)
    (y,) = F.ecuaciones(a, ["y"]).excitacion
    return (a.bits, _terminos(y.expr)), (1, _terminos(parse_expr("DG + G'y")))


def wat_241_implicacion():
    """Waterloo p. 239–241: tabla de estados de siete filas; pares equivalentes (a, b),
    (d, e), (d, g), (e, g) y estados reducidos (a, b), c, (d, e, g), f."""
    t = F.tabla_flujo(["X"], {"a": ["d,0", "b,0"], "b": ["e,0", "a,0"], "c": ["g,0", "f,1"], "d": ["a,1", "d,0"],
                             "e": ["a,1", "d,0"], "f": ["c,0", "b,0"], "g": ["a,1", "e,0"]}, ["0", "1"], ["z"])
    r = F.reducir(t)
    return (set(r.pares), set(r.clases)), ({("a", "b"), ("d", "e"), ("d", "g"), ("e", "g")},
                                           {("a", "b"), ("c",), ("d", "e", "g"), ("f",)})


def ncu_910_mano():
    """NCU 9-10/9-11 (Mano, fig. 9-3): Y1 = xy1 + x'y2, Y2 = xy1' + x'y2; tabla y estados
    totales estables y1y2x = 000, 011, 110, 101."""
    ex = F.excitacion(["x"], ["y1", "y2"], {"y1": "xy1 + x'y2", "y2": "xy1' + x'y2"})
    an = F.analizar(ex)
    est = {format(y, "02b") + str(c) for y, c in an.estables}
    return (_tabla(an, ["00", "01", "11", "10"], ["0", "1"], 2), est), \
        ({"00": ["00", "01"], "01": ["11", "01"], "11": ["11", "10"], "10": ["00", "10"]},
         {"000", "011", "110", "101"})


def ncu_934_reduccion():
    """NCU 9-34: (a, b) y (c, d) son equivalentes."""
    t = F.tabla_flujo(["x"], {"a": ["c,0", "b,1"], "b": ["d,0", "a,1"], "c": ["a,1", "d,0"], "d": ["b,1", "d,0"]},
                      ["0", "1"], ["z"])
    return set(F.reducir(t).clases), {("a", "b"), ("c", "d")}


def kth_f12_sr_nor():
    """KTH F12 págs. 5–9: latch de dos NOR, Y = (R + (S + y)')'; tabla (columnas SR = 00, 01,
    10, 11) y estables rodeados."""
    ex = F.excitacion(["S", "R"], ["y"], {"y": "(R + (S + y)')'"})
    an = F.analizar(ex)
    tabla = {f: [str(an.tabla[(int(f), int(c, 2))]) for c in BIN2] for f in ("0", "1")}
    est = {(str(y), format(c, "02b")) for y, c in an.estables}
    return (tabla, est), ({"0": ["0", "0", "1", "0"], "1": ["1", "0", "1", "0"]},
                          {("0", "00"), ("0", "01"), ("0", "11"), ("1", "00"), ("1", "10")})


def _maestro_esclavo():
    # ym e ys se escriben y1 e y2 (el lector de expresiones solo admite una letra con cifras)
    return F.excitacion(["C", "D"], ["y1", "y2"], {"y1": "CD + C'y1", "y2": "C'y1 + Cy2"}, {"Q": "y2"})


def kth_f12_maestro_esclavo():
    """KTH F12 págs. 14–15: biestable maestro-esclavo de dos latches D, Ym = CD + C'ym,
    Ys = C'ym + Cys, Q = ys; tabla de excitación (columnas CD = 00, 01, 10, 11), estables y
    salida."""
    ex = _maestro_esclavo()
    an = F.analizar(ex)
    filas = ["00", "01", "10", "11"]
    tabla = _tabla(an, filas, BIN2, 2)
    est = {(format(y, "02b"), format(c, "02b")) for y, c in an.estables}
    q = [ex.salida(int(f, 2), 0) for f in filas]
    return (tabla, est, q), ({"00": ["00", "00", "00", "10"], "01": ["00", "00", "01", "11"],
                              "10": ["11", "11", "00", "10"], "11": ["11", "11", "01", "11"]},
                             {("00", "00"), ("00", "01"), ("00", "10"), ("01", "10"), ("10", "11"),
                              ("11", "00"), ("11", "01"), ("11", "11")},
                             ["0", "1", "0", "1"])


def kth_f12_imposibles():
    """KTH F12 págs. 16–19: en la tabla de flujo del maestro-esclavo (S1…S4) las casillas
    S3 con CD = 00 y S2 con CD = 01 no se alcanzan con un solo cambio de entrada: «-»."""
    t = F.tabla_flujo(["C", "D"], {"S1": ["S1", "S1", "S1", "S3"], "S2": ["S1", "S1", "S2", "S4"],
                                  "S3": ["S4", "S4", "S1", "S3"], "S4": ["S4", "S4", "S2", "S4"]},
                      BIN2, ["Q"], moore={"S1": "0", "S2": "1", "S3": "0", "S4": "1"})
    return set(F.imposibles(t)), {("S3", 0b00), ("S2", 0b01)}


def _paridad():
    return F.tabla_flujo(["x"], {"A": ["A", "B"], "B": ["C", "B"], "C": ["C", "D"], "D": ["A", "D"]},
                         ["0", "1"], ["z"], moore={"A": "0", "B": "1", "C": "1", "D": "0"})


def kth_f12_paridad_codigos():
    """KTH F12 págs. 22–28: generador de paridad serie; con dos variables hay una
    codificación de distancia 1 en todas las transiciones (A = 00, B = 01, C = 11, D = 10
    en y2y1)."""
    a = F.asignar(_paridad())
    cod = {e: format(v, "02b") for e, v in a.codigos.items()}
    return (a.bits, a.ciclos, cod), (2, 0, {"A": "00", "B": "01", "C": "11", "D": "10"})


def kth_f12_paridad_ecuaciones():
    """KTH F12 págs. 32–33: sin riesgos, Y2 = x'y1 + y2y1 + xy2, Y1 = xy2' + y2'y1 + x'y1 y
    z = y1."""
    a = F.asignar(_paridad())
    eq = F.ecuaciones(a, ["y2", "y1"], sin_riesgos=True)
    y2, y1 = eq.excitacion
    (z,) = eq.salidas
    return (_terminos(y2.expr), _terminos(y1.expr), to_text(z.expr)), \
        (_terminos(parse_expr("x'y1 + y2y1 + xy2")), _terminos(parse_expr("xy2' + y2'y1 + x'y1")), "y1")


def kth_f12_estado_de_paso():
    """KTH F12 págs. 29–30 (Brown y Vranesic, fig. 9.21a): con A = 00, B = 01, C = 10 las
    transiciones entre B y C tienen distancia 2; se resuelven con un estado de paso en 11.
    Tabla de transición resultante (filas y2y1 = 00, 01, 11, 10; columnas r2r1 = 00, 01,
    11, 10)."""
    t = F.tabla_flujo(["r2", "r1"], {"A": ["A", "B", "C", "-"], "B": ["A", "B", "C", "B"],
                                    "C": ["A", "B", "C", "C"]}, BIN2, ["g2", "g1"],
                      moore={"A": "00", "B": "01", "C": "10"})
    a = F.asignar(t)
    filas = ["00", "01", "11", "10"]
    tabla = {f: [("-" if (s := a.transicion[(int(f, 2), int(c, 2))]) is None else format(s, "02b"))
                 for c in GRAY2] for f in filas}
    cod = {e: format(v, "02b") for e, v in a.codigos.items()}
    return (a.bits, cod, tabla), (2, {"A": "00", "B": "01", "C": "10"},
                                  {"00": ["00", "01", "-", "10"], "01": ["00", "01", "01", "11"],
                                   "11": ["-", "01", "-", "10"], "10": ["00", "11", "10", "10"]})


def _maquina_golosinas():
    return F.tabla_flujo(["D", "N"], {"A": ["A", "B", "C", "-"], "B": ["D", "B", "-", "-"], "C": ["A", "-", "C", "-"],
                                     "D": ["D", "E", "F", "-"], "E": ["A", "E", "-", "-"], "F": ["A", "-", "F", "-"]},
                         BIN2, ["z"], moore={"A": "0", "B": "0", "C": "1", "D": "0", "E": "1", "F": "1"})


def kth_f12_golosinas_clases():
    """KTH F12 págs. 38–41 (máquina de golosinas, B&V p. 610): clases de equivalencia
    (A) (B) (CF) (D) (E)."""
    return F.equivalencias(_maquina_golosinas())[-1], (("A",), ("B",), ("C", "F"), ("D",), ("E",))


def kth_f12_golosinas_moore():
    """KTH F12 pág. 44: en la tabla de cinco filas solo C y E son compatibles como Moore."""
    t = F.tabla_flujo(["D", "N"], {"A": ["A", "B", "C", "-"], "B": ["D", "B", "-", "-"], "C": ["A", "-", "C", "-"],
                                  "D": ["D", "E", "C", "-"], "E": ["A", "E", "-", "-"]},
                      BIN2, ["z"], moore={"A": "0", "B": "0", "C": "1", "D": "0", "E": "1"})
    return F.compatibles(t)[0], {("C", "E")}


def _ilustrativo():
    """KTH F12 pág. 45, la tabla primitiva **tal como está impresa**."""
    filas = {"A": "A F C -", "B": "A B - H", "C": "G - C -", "D": "- F - D", "E": "G - E D", "F": "- F - K",
             "G": "G B J -", "H": "- L E H", "J": "G - J -", "K": "- B E K", "L": "A L - K"}
    return F.tabla_flujo(["X1", "X2"], {e: f.split() for e, f in filas.items()}, BIN2, ["Q"],
                         moore=dict(zip("ABCDEFGHJKL", "01011001011", strict=True)))


def kth_f12_ilustrativo_clases():
    """KTH F12 pág. 45: P1 = (AG) (BL) (C) (D) (E) (F) (HK) (J); P2 = (A) (G) (BL) (C) (D)
    (E) (F) (HK) (J)."""
    ps = F.equivalencias(_ilustrativo())
    norm = [{tuple(c) for c in p} for p in ps]
    return norm, [{("A", "G"), ("B", "L"), ("C",), ("D",), ("E",), ("F",), ("H", "K"), ("J",)},
                  {("A",), ("G",), ("B", "L"), ("C",), ("D",), ("E",), ("F",), ("H", "K"), ("J",)}]


def kth_f12_ilustrativo_estados():
    """KTH F12 pág. 47: la tabla final tiene cuatro estados."""
    return len(F.reducir(_ilustrativo()).tabla.estados), 4


def kth_f12_ilustrativo_tabla():
    """KTH F12 pág. 47: tabla final A: A A C B /0; B: A B D B /1; C: C B C D /0; D: C A D D /1
    (columnas X = 00, 01, 10, 11). Se compara con los estados del motor en el orden de las
    clases que contienen A, B, C y D."""
    r = F.reducir(_ilustrativo())
    clase = {}
    for nom in r.tabla.estados:
        for e in nom.split(","):
            clase[e] = nom
    letra = {clase[x]: x for x in "ABCD"}
    got = {letra[n]: ([letra.get(r.tabla.siguiente[(n, c)], "-") for c in range(4)], r.tabla.salida[(n, 0)])
           for n in r.tabla.estados}
    return got, {"A": (["A", "A", "C", "B"], "0"), "B": (["A", "B", "D", "B"], "1"),
                 "C": (["C", "B", "C", "D"], "0"), "D": (["C", "A", "D", "D"], "1")}


# -- añadidos con ``verificar_con_retardos`` (después de los reservados 1 y 2) ------------

def _sr_f13():
    """KTH F13 transp. 47–48: tabla reducida y codificación a = 00, e = 01, c = 10 (y2y1)."""
    t = F.tabla_flujo(["S", "R"], {"a": ["a", "c", "e", "a"], "c": ["c", "c", "e", "a"],
                                   "e": ["a", "e", "e", "a"]}, GRAY2, ["Q", "Qn"],
                      moore={"a": "10", "c": "01", "e": "10"})
    return F.asignacion_dada(t, {"a": "00", "e": "01", "c": "10"})


def kth_f13_idiotsaker():
    """KTH F13 transp. 50: el circuito Y2 = S'y2 + S'Ry1' + Ry2y1', Y1 = Ry1 + SR es
    «idiotsäker» (a prueba de tontos): con un cambio de entrada cada vez, ninguna transición
    falla, sean cuales sean los retardos de las puertas."""
    a = _sr_f13()
    ec = F.ecuaciones_dadas(a, {"y2": "S'y2 + S'Ry1' + Ry2y1'", "y1": "Ry1 + SR"})
    return F.verificar_con_retardos(a, ec), ()


def kth_f13_idiotsaker_kompakt():
    """KTH F13 transp. 54, «Idiotsäker och kompakt»: Y2 = S'y2 + Ry1', Y1 = Ry1 + SR."""
    a = _sr_f13()
    ec = F.ecuaciones_dadas(a, {"y2": "S'y2 + Ry1'", "y1": "Ry1 + SR"})
    return F.verificar_con_retardos(a, ec), ()


def univr_18_circuito():
    """Verona L4 transp. 18: el circuito Y0 = xy1' + x'y0, Y1 = xy1 + x'y0 es el «Essential
    Hazard Example» y lleva retardos δ0, δ1 en los lazos: sin ellos, con algún orden de
    retardos alguna transición acaba mal (no solo oscila)."""
    t = F.tabla_flujo(["x"], {"S1": ["S1,0", "S2,0"], "S2": ["S3,0", "S2,0"], "S3": ["S3,0", "S4,0"],
                             "S4": ["S1,1", "S4,1"]}, ["0", "1"], ["z"])
    a = F.asignacion_dada(t, {"S1": "00", "S2": "01", "S3": "11", "S4": "10"})
    f = F.verificar_con_retardos(a, F.ecuaciones_dadas(a, {"y1": "xy1 + x'y0", "y0": "xy1' + x'y0"}))
    return any(not x.solo_oscila for x in f), True


CASOS = {
    "WAT-220-tabla": wat_220_tabla,
    "WAT-224-no-critica": wat_224_no_critica,
    "WAT-224-critica": wat_224_critica,
    "WAT-225-oscila": wat_225_oscila,
    "WAT-229-latches": wat_229_latches,
    "NCU-922-carrera-critica": ncu_922_carrera_critica,
    "NCU-922-estables": ncu_922_estables,
    "WAT-230-sr": wat_230_sr,
    "WAT-234-reduccion": wat_234_reduccion,
    "WAT-235-ecuacion": wat_235_ecuacion,
    "WAT-241-implicacion": wat_241_implicacion,
    "NCU-910-mano": ncu_910_mano,
    "NCU-934-reduccion": ncu_934_reduccion,
    "KTH-F12-sr-nor": kth_f12_sr_nor,
    "KTH-F12-maestro-esclavo": kth_f12_maestro_esclavo,
    "KTH-F12-imposibles": kth_f12_imposibles,
    "KTH-F12-paridad-codigos": kth_f12_paridad_codigos,
    "KTH-F12-paridad-ecuaciones": kth_f12_paridad_ecuaciones,
    "KTH-F12-estado-de-paso": kth_f12_estado_de_paso,
    "KTH-F12-golosinas-clases": kth_f12_golosinas_clases,
    "KTH-F12-golosinas-moore": kth_f12_golosinas_moore,
    "KTH-F12-ilustrativo-clases": kth_f12_ilustrativo_clases,
    "KTH-F12-ilustrativo-estados": kth_f12_ilustrativo_estados,
    "KTH-F12-ilustrativo-tabla": kth_f12_ilustrativo_tabla,
    "KTH-F13-idiotsaker": kth_f13_idiotsaker,
    "KTH-F13-idiotsaker-kompakt": kth_f13_idiotsaker_kompakt,
    "UNIVR-18-circuito": univr_18_circuito,
}

#: discrepancias con su motivo (xfail estricto: si dejan de discrepar, la prueba falla)
DISCREPAN = {
    "KTH-F12-ilustrativo-clases": "fuente incoherente: la tabla primitiva impresa (pág. 45) tiene C a "
                                  "X = 11 «-» y la reducida de la pág. 46 «D»; con lo impreso C y J son "
                                  "equivalentes y la solución los separa",
    "KTH-F12-ilustrativo-tabla": "la misma casilla: C a X = 11 sale «-» (no especificada en la tabla "
                                 "impresa) y la solución pone D",
}


@pytest.mark.parametrize("cid", [pytest.param(c, marks=[pytest.mark.xfail(strict=True, reason=DISCREPAN[c])]
                                              if c in DISCREPAN else []) for c in CASOS])
def test_caso_oficial(cid):
    got, esperado = CASOS[cid]()
    assert got == esperado, (got, esperado)


def test_recuento():
    """En el alcance, coinciden, discrepan, sin soporte y excluidos (la matriz dice lo mismo)."""
    n = len(CASOS)
    assert (n, n - len(DISCREPAN), len(DISCREPAN), 0, 0) == (27, 25, 2, 0, 0)


def test_catalogo_sincronizado():
    """Cada caso está en la tabla de la matriz con su estado."""
    doc = (Path(__file__).resolve().parents[1] / "docs" / "labs" / "DIGITAL_DL14_MATRIX.md").read_text(encoding="utf-8")
    for cid in CASOS:
        estado = "discrepa" if cid in DISCREPAN else "coincide"
        assert f"| `{cid}` |" in doc and f"| `{cid}` |" in doc.split("\n## 3")[0], cid
        fila = next(l for l in doc.splitlines() if l.startswith(f"| `{cid}` |"))
        assert fila.rstrip().endswith(f"| {estado} |"), (cid, fila)
