# SPDX-License-Identifier: MIT
"""DL-14 corte 1: conjunto **reservado 1** (AGENTS.md, regla 11).

Ejemplos que no se miraron mientras se escribía el motor; se transcribieron y se pasaron
una vez sin tocar el motor (resultado de esa primera pasada en
``docs/labs/DIGITAL_DL14_MATRIX.md`` §3).

Fuentes (sin licencia abierta: no se versionan; URL y SHA-256 en la matriz, §2):

- ``KTH-F13-*``: IE1204/IE1205 *Digital Design*, KTH, «F13: Asynkron FSM 2»,
  transparencias 42–54: el latch SR con SET dominante.
- ``UCSD-*``: A. Benso, CSE142, UC San Diego (verano de 2003), «1.2 Synthesis»,
  transparencias 17–38: el reconocedor de la secuencia 00-01-11 y la carrera crítica.

El test solo transcribe la tabla o el circuito del enunciado (en el orden de columnas de la
figura) y la respuesta impresa; el motor hace el resto.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from academic_core.domain.digital.boolean.expr import to_text
from academic_core.domain.digital.boolean.parse import parse_expr
from academic_core.domain.digital.seq import fundamental as F

GRAY2 = ["00", "01", "11", "10"]


def _terminos(e) -> set:
    return {t.replace(" ", "") for t in to_text(e).split(" + ")}


def _tabla_codigos(a, filas, k=2):
    return {f: [("-" if (s := a.transicion[(int(f, 2), int(c, 2))]) is None else format(s, f"0{k}b"))
                for c in GRAY2] for f in filas}


def _por_letra(r, letras):
    """Cada estado de la tabla reducida, nombrado por la letra de la solución que contiene."""
    clase = {}
    for nom in r.tabla.estados:
        for e in nom.split(","):
            clase.setdefault(e, nom)
    return {clase[x]: x for x in letras}


# -- KTH F13: latch SR con SET dominante --------------------------------------------------

def _sr_primitiva():
    """Tabla primitiva de la transparencia 44 (columnas SR = 00, 01, 11, 10; salidas QQ')."""
    filas = {"a": "a d - b", "b": "a - e b", "c": "c d - b", "d": "c d e -", "e": "- f e b",
             "f": "a f e -"}
    return F.tabla_flujo(["S", "R"], {e: f.split() for e, f in filas.items()}, GRAY2, ["Q", "Qn"],
                         moore={"a": "10", "b": "10", "c": "01", "d": "01", "e": "10", "f": "10"})


def _sr_reducida():
    """Tabla reducida de la transparencia 47: a, c, e."""
    return F.tabla_flujo(["S", "R"], {"a": ["a", "c", "e", "a"], "c": ["c", "c", "e", "a"],
                                      "e": ["a", "e", "e", "a"]}, GRAY2, ["Q", "Qn"],
                         moore={"a": "10", "c": "01", "e": "10"})


def kth_f13_sr_equivalencias():
    """Transp. 45: «Det finns inga ekvivalenta tillstånd» (no hay estados equivalentes)."""
    return F.equivalencias(_sr_primitiva())[-1], tuple((e,) for e in "abcdef")


def kth_f13_sr_reduccion():
    """Transp. 47: tres estados, a(ab), e(ef), c(cd); hacen falta dos variables."""
    r = F.reducir(_sr_primitiva())
    return (len(r.tabla.estados), (("a", "b"), ("c", "d"), ("e", "f")) in
            [tuple(sorted(tuple(sorted(c)) for c in cub)) for cub in r.cubiertas]), (3, True)


def kth_f13_sr_tabla():
    """Transp. 47: tabla reducida a: a c e a /10; c: c c e a /01; e: a e e a /10."""
    r = F.reducir(_sr_primitiva())
    letra = _por_letra(r, "ace")
    got = {letra[n]: ([letra.get(r.tabla.siguiente[(n, int(c, 2))], "-") for c in GRAY2],
                      r.tabla.salida[(n, 0)]) for n in r.tabla.estados}
    return got, {"a": (["a", "c", "e", "a"], "10"), "c": (["c", "c", "e", "a"], "01"),
                 "e": (["a", "e", "e", "a"], "10")}


def kth_f13_sr_bits():
    """Transp. 48: dos variables; c → e con SR = 11 es un doble cambio y necesita un estado de
    paso (uno solo)."""
    a = F.asignar(_sr_reducida())
    return (a.bits, a.ciclos), (2, 1)


def kth_f13_sr_transicion():
    """Transp. 48: con a = 00, e = 01, c = 10 (y2y1) y el estado de paso 11, la tabla Y2Y1
    (filas y2y1 = 00, 01, 11, 10)."""
    a = F.asignacion_dada(_sr_reducida(), {"a": "00", "e": "01", "c": "10"})
    return _tabla_codigos(a, ["00", "01", "11", "10"]), {
        "00": ["00", "10", "01", "00"], "01": ["00", "01", "01", "00"],
        "11": ["-", "-", "01", "-"], "10": ["10", "10", "11", "00"]}


def kth_f13_sr_ecuaciones():
    """Transp. 49: Y2 = S'y2 + S'Ry1' + Ry2y1', Y1 = Ry1 + SR, Q = y2' (sin azares)."""
    a = F.asignacion_dada(_sr_reducida(), {"a": "00", "e": "01", "c": "10"})
    eq = F.ecuaciones(a, ["y2", "y1"])
    y2, y1 = eq.excitacion
    q = eq.salidas[0]
    return (_terminos(y2.expr), _terminos(y1.expr), _terminos(q.expr)), \
        (_terminos(parse_expr("S'y2 + S'Ry1' + Ry2y1'")), _terminos(parse_expr("Ry1 + SR")),
         _terminos(parse_expr("y2'")))


def _sr_alternativa():
    """Transp. 52: la misma tabla con 11 (inestable) en la fila 00 y SR = 11."""
    return F.excitacion_de_tabla(["S", "R"], ["y2", "y1"],
                                 {"00": ["00", "10", "11", "00"], "01": ["00", "01", "01", "00"],
                                  "11": ["-", "-", "01", "-"], "10": ["10", "10", "11", "00"]}, GRAY2)


def kth_f13_sr_alternativa_carrera():
    """Transp. 52–53: de 00 a 11 en la columna 3 es un doble cambio «ofarlig» (no crítico):
    siempre acaba estable en 01."""
    t = next(t for t in F.analizar_tabla(_sr_alternativa()).transiciones
             if (t.codigo, t.nueva) == (0b00, 0b11))
    return (t.destinos.tipo, t.destinos.estables), ("no_critica", (0b01,))


def kth_f13_sr_alternativa_ecuaciones():
    """Transp. 53: Y2 = S'y2 + Ry1', Y1 = Ry1 + SR."""
    y2, y1 = F.ecuaciones(_sr_alternativa(), ["y2", "y1"]).excitacion
    return (_terminos(y2.expr), _terminos(y1.expr)), \
        (_terminos(parse_expr("S'y2 + Ry1'")), _terminos(parse_expr("Ry1 + SR")))


# -- UCSD: reconocedor 00-01-11 -----------------------------------------------------------

def _ucsd_primitiva():
    """Transp. 20 (columnas ab = 00, 01, 11, 10; salida u)."""
    return F.tabla_flujo(["a", "b"], {"A": ["A,0", "B,0", "-,-", "F,0"], "B": ["A,0", "B,0", "C,-", "-,-"],
                                      "C": ["A,-", "C,1", "C,1", "F,-"], "F": ["A,0", "F,0", "F,0", "F,0"]},
                         GRAY2, ["u"])


def _ucsd_reducida():
    """Transp. 37: D (= A, B), C, F."""
    return F.tabla_flujo(["a", "b"], {"D": ["D,0", "D,0", "C,-", "F,0"], "C": ["D,-", "C,1", "C,1", "F,-"],
                                      "F": ["D,0", "F,0", "F,0", "F,0"]}, GRAY2, ["u"])


def ucsd_27_compatibles():
    """Transp. 27: no hay estados equivalentes; solo A y B son compatibles."""
    return (F.equivalencias(_ucsd_primitiva())[-1], F.compatibles(_ucsd_primitiva())[0]), \
        ((("A",), ("B",), ("C",), ("F",)), {("A", "B")})


def ucsd_27_reducida():
    """Transp. 27: D: D,0 D,0 C,- F,0; C: D,- C,1 C,1 F,-; F: D,0 F,0 F,0 F,0."""
    r = F.reducir(_ucsd_primitiva())
    nombre = {n: ("D" if "A" in n.split(",") else n) for n in r.tabla.estados}
    got = {nombre[n]: [f"{nombre.get(r.tabla.siguiente[(n, int(c, 2))], '-')},{r.tabla.salida[(n, int(c, 2))]}"
                       for c in GRAY2] for n in r.tabla.estados}
    return got, {"D": ["D,0", "D,0", "C,-", "F,0"], "C": ["D,-", "C,1", "C,1", "F,-"],
                 "F": ["D,0", "F,0", "F,0", "F,0"]}


def ucsd_30_carrera_critica():
    """Transp. 30: tabla Y1Y2 dada; desde 00 con ab = 00 → 10 se acaba en 01 si cambia antes
    Y2, en 10 si cambia antes Y1, y debería acabar en 11: carrera crítica."""
    a = F.excitacion_de_tabla(["a", "b"], ["y1", "y2"],
                              {"00": ["00", "10", "-", "11"], "01": ["01", "01", "00", "01"],
                               "10": ["-", "11", "10", "10"], "11": ["-", "-", "-", "11"]}, GRAY2)
    t = next(t for t in F.analizar_tabla(a).transiciones if (t.codigo, t.comb, t.nueva) == (0, 0b00, 0b10))
    return (t.destinos.tipo, set(t.destinos.estables)), ("critica", {0b01, 0b10, 0b11})


def ucsd_38_transicion():
    """Transp. 38: con D = 10, F = 11, C = 00 la transición C → F (ab = 10) pasa por E = 01;
    tabla Y1Y0 impresa (filas y1y0 = 00, 01, 11, 10)."""
    a = F.asignacion_dada(_ucsd_reducida(), {"D": "10", "F": "11", "C": "00"})
    return _tabla_codigos(a, ["00", "01", "11", "10"]), {
        "00": ["10", "10", "00", "01"], "01": ["-", "-", "-", "11"],
        "11": ["10", "11", "11", "11"], "10": ["10", "10", "00", "11"]}


def ucsd_38_salida():
    """Transp. 38: mapa de u por código (filas y1y0 = 00, 01, 11, 10)."""
    a = F.asignacion_dada(_ucsd_reducida(), {"D": "10", "F": "11", "C": "00"})
    got = {f: [a.salidas[(int(f, 2), int(c, 2))] for c in GRAY2] for f in ["00", "01", "11", "10"]}
    return got, {"00": ["-", "1", "1", "-"], "01": ["-", "-", "-", "-"], "11": ["0", "0", "0", "0"],
                 "10": ["0", "0", "-", "0"]}


CASOS = {
    "KTH-F13-sr-equivalencias": kth_f13_sr_equivalencias,
    "KTH-F13-sr-reduccion": kth_f13_sr_reduccion,
    "KTH-F13-sr-tabla": kth_f13_sr_tabla,
    "KTH-F13-sr-bits": kth_f13_sr_bits,
    "KTH-F13-sr-transicion": kth_f13_sr_transicion,
    "KTH-F13-sr-ecuaciones": kth_f13_sr_ecuaciones,
    "KTH-F13-sr-alternativa-carrera": kth_f13_sr_alternativa_carrera,
    "KTH-F13-sr-alternativa-ecuaciones": kth_f13_sr_alternativa_ecuaciones,
    "UCSD-27-compatibles": ucsd_27_compatibles,
    "UCSD-27-reducida": ucsd_27_reducida,
    "UCSD-30-carrera-critica": ucsd_30_carrera_critica,
    "UCSD-38-transicion": ucsd_38_transicion,
    "UCSD-38-salida": ucsd_38_salida,
}

#: discrepancias con su motivo (xfail estricto: si dejan de discrepar, la prueba falla)
DISCREPAN = {
    "KTH-F13-sr-tabla": "la fuente dice «Många valmöjligheter»: hay tres cubiertas mínimas cerradas "
                        "(la oficial a(ab), e(ef), c(cd) está entre ellas, ver KTH-F13-sr-reduccion); "
                        "el motor elige (a) (bef) (cd) y su tabla pone a en SR = 10 a «e» donde la "
                        "oficial pone «a»",
    "UCSD-38-transicion": "fuente incoherente: la tabla Y1Y0 impresa pone 10 en la fila 00 (C) y "
                          "ab = 01, pero su tabla de estados dice C estable allí (C: D C C E); el "
                          "motor da 00",
}


@pytest.mark.parametrize("cid", [pytest.param(c, marks=[pytest.mark.xfail(strict=True, reason=DISCREPAN[c])]
                                              if c in DISCREPAN else []) for c in CASOS])
def test_caso_oficial(cid):
    got, esperado = CASOS[cid]()
    assert got == esperado, (got, esperado)


def test_recuento():
    """En el alcance, coinciden, discrepan, sin soporte y excluidos (la matriz dice lo mismo)."""
    n = len(CASOS)
    assert (n, n - len(DISCREPAN), len(DISCREPAN), 0, 0) == (13, 11, 2, 0, 0)


def test_catalogo_sincronizado():
    """Cada caso está en la tabla de la matriz con su estado."""
    doc = (Path(__file__).resolve().parents[1] / "docs" / "labs" / "DIGITAL_DL14_MATRIX.md").read_text(encoding="utf-8")
    for cid in CASOS:
        estado = "discrepa" if cid in DISCREPAN else "coincide"
        assert f"| `{cid}` |" in doc.split("\n## 3")[0], cid
        fila = next(l for l in doc.splitlines() if l.startswith(f"| `{cid}` |"))
        assert fila.rstrip().endswith(f"| {estado} |"), (cid, fila)
