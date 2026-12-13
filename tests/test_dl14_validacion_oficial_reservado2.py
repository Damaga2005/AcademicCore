# SPDX-License-Identifier: MIT
"""DL-14 corte 1: conjunto **reservado 2** (AGENTS.md, regla 11).

Buscado y transcrito después del reservado 1; pasado una vez sin tocar el motor (resultado
de esa primera pasada en ``docs/labs/DIGITAL_DL14_MATRIX.md`` §2.1).

Fuentes (sin licencia abierta: no se versionan; URL y SHA-256 en la matriz, §2):

- ``KTH-O7-*``: W. Sandqvist, IE1204 *Digital Design*, KTH, ejercicios resueltos 7
  («DigDesO7_eng»), ejercicio 11.5 (biestable D de doble flanco, DETFF: tabla de flujo,
  minimización, codificación) y 11.6 (análisis de un circuito asíncrono).
- ``UNIVR-*``: «Asynchronous Control Circuit Design - L4», Univ. de Verona (2016),
  transparencia 18, «Essential Hazard Example».

El test solo transcribe la tabla o las ecuaciones del enunciado (en el orden de columnas de
la figura) y la respuesta impresa; el motor hace el resto.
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


def _tabla_codigos(tabla, filas, k=2):
    return {f: [("-" if (s := tabla[(int(f, 2), int(c, 2))]) is None else format(s, f"0{k}b"))
                for c in GRAY2] for f in filas}


# -- KTH O7 11.5: DETFF ------------------------------------------------------------------

def _detff():
    """Tabla de flujo de 11.5 (columnas CD = 00, 01, 11, 10; salida Q, Moore)."""
    filas = {"A": "A C - E", "B": "B D - E", "C": "A C H -", "D": "B D H -", "E": "A - G E",
             "F": "A - H F", "G": "- D G E", "H": "- D H F"}
    return F.tabla_flujo(["C", "D"], {e: f.split() for e, f in filas.items()}, GRAY2, ["Q"],
                         moore=dict(zip("ABCDEFGH", "01010101", strict=True)))


def _detff_reducida():
    """«11.5 New Flow table»: A, B, E, F."""
    return F.tabla_flujo(["C", "D"], {"A": ["A", "A", "F", "E"], "B": ["B", "B", "F", "E"],
                                      "E": ["A", "B", "E", "E"], "F": ["A", "B", "F", "F"]},
                         GRAY2, ["Q"], moore={"A": "0", "B": "1", "E": "0", "F": "1"})


def kth_o7_115_equivalencias():
    """«There are no Equivalent states»."""
    return F.equivalencias(_detff())[-1], tuple((e,) for e in "ABCDEFGH")


def kth_o7_115_reduccion():
    """P3 = (AC)(EG)(BD)(FH): «Four states are enough!»."""
    r = F.reducir(_detff())
    cubs = [tuple(sorted(tuple(sorted(c)) for c in cub)) for cub in r.cubiertas]
    return (len(r.tabla.estados), (("A", "C"), ("B", "D"), ("E", "G"), ("F", "H")) in cubs), (4, True)


def kth_o7_115_tabla():
    """«11.5 New Flow table»: A: A A F E /0; B: B B F E /1; E: A B E E /0; F: A B F F /1."""
    r = F.reducir(_detff())
    clase = {}
    for nom in r.tabla.estados:
        for e in nom.split(","):
            clase.setdefault(e, nom)
    letra = {clase[x]: x for x in "ABEF"}
    got = {letra[n]: ([letra.get(r.tabla.siguiente[(n, int(c, 2))], "-") for c in GRAY2],
                      r.tabla.salida[(n, 0)]) for n in r.tabla.estados}
    return got, {"A": (["A", "A", "F", "E"], "0"), "B": (["B", "B", "F", "E"], "1"),
                 "E": (["A", "B", "E", "E"], "0"), "F": (["A", "B", "F", "F"], "1")}


def kth_o7_115_codificacion():
    """«Eg. A=00, F=01, B=11, E=10»: con dos variables, las cuatro transiciones son de
    distancia 1 (ningún estado de paso)."""
    a = F.asignar(_detff_reducida())
    return (a.bits, a.ciclos), (2, 0)


def kth_o7_115_excitacion():
    """«11.5 Exitation table» con A = 10, F = 11, B = 01, E = 00 (filas q1q0 = 00, 01, 11, 10)."""
    a = F.asignacion_dada(_detff_reducida(), {"A": "10", "F": "11", "B": "01", "E": "00"})
    return _tabla_codigos(a.transicion, ["00", "01", "11", "10"]), {
        "00": ["10", "01", "00", "00"], "01": ["01", "01", "11", "00"],
        "11": ["10", "01", "11", "11"], "10": ["10", "10", "11", "00"]}


def kth_o7_115_salida():
    """«Q = q0»."""
    a = F.asignacion_dada(_detff_reducida(), {"A": "10", "F": "11", "B": "01", "E": "00"})
    (q,) = F.ecuaciones(a, ["q1", "q0"]).salidas
    return _terminos(q.expr), {"q0"}


# -- KTH O7 11.6: análisis ----------------------------------------------------------------

def _ej116():
    return F.excitacion(["I", "C"], ["Y1", "Y0"],
                        {"Y1": "Y1Y0I' + Y1Y0'I + Y0I'C' + Y0'IC' + Y1C", "Y0": "Y0Y1 + Y0C' + Y1C"},
                        {"Q": "Y0"})


def kth_o7_116_excitacion():
    """«11.6 Exitation table» (filas Y1Y0 = 00, 01, 11, 10; columnas IC = 00, 01, 11, 10)."""
    an = F.analizar(_ej116())
    return _tabla_codigos(an.tabla, ["00", "01", "11", "10"]), {
        "00": ["00", "00", "00", "10"], "01": ["11", "00", "00", "01"],
        "11": ["11", "11", "11", "01"], "10": ["00", "11", "11", "10"]}


def kth_o7_116_imposibles():
    """Casillas tachadas: fila 01 e IC = 01, fila 10 e IC = 01."""
    t = F.flujo_de_excitacion(_ej116(), {0b00: "A", 0b01: "B", 0b11: "C", 0b10: "D"})
    return set(F.imposibles(t)), {("B", 0b01), ("D", 0b01)}


def kth_o7_116_flujo():
    """«11.6 Flow table»: A: A A A D /0; B: C - A B /1; C: C C C B /1; D: A - C D /0."""
    t = F.sin_imposibles(F.flujo_de_excitacion(_ej116(), {0b00: "A", 0b01: "B", 0b11: "C", 0b10: "D"}))
    got = {e: ([t.siguiente[(e, int(c, 2))] or "-" for c in GRAY2], t.salida[(e, 0)]) for e in t.estados}
    return got, {"A": (["A", "A", "A", "D"], "0"), "B": (["C", "-", "A", "B"], "1"),
                 "C": (["C", "C", "C", "B"], "1"), "D": (["A", "-", "C", "D"], "0")}


# -- Verona L4, transparencia 18 -----------------------------------------------------------

def _univr():
    """Tabla 1 (00), 2 (01), 3 (11), 4 (10); columnas x = 0, 1; salida tras la coma."""
    t = F.tabla_flujo(["x"], {"S1": ["S1,0", "S2,0"], "S2": ["S3,0", "S2,0"], "S3": ["S3,0", "S4,0"],
                             "S4": ["S1,1", "S4,1"]}, ["0", "1"], ["z"])
    return t, F.asignacion_dada(t, {"S1": "00", "S2": "01", "S3": "11", "S4": "10"})


def univr_18_ecuaciones():
    """Y0 = x·y1' + x'·y0, Y1 = x·y1 + x'·y0."""
    _, a = _univr()
    y1, y0 = F.ecuaciones(a, ["y1", "y0"]).excitacion
    return (_terminos(y1.expr), _terminos(y0.expr)), \
        (_terminos(parse_expr("xy1 + x'y0")), _terminos(parse_expr("xy1' + x'y0")))


def univr_18_riesgo_esencial():
    """La tabla es el «Essential Hazard Example»: tiene algún riesgo esencial."""
    t, _ = _univr()
    return bool(F.riesgos_esenciales(t)), True


CASOS = {
    "KTH-O7-115-equivalencias": kth_o7_115_equivalencias,
    "KTH-O7-115-reduccion": kth_o7_115_reduccion,
    "KTH-O7-115-tabla": kth_o7_115_tabla,
    "KTH-O7-115-codificacion": kth_o7_115_codificacion,
    "KTH-O7-115-excitacion": kth_o7_115_excitacion,
    "KTH-O7-115-salida": kth_o7_115_salida,
    "KTH-O7-116-excitacion": kth_o7_116_excitacion,
    "KTH-O7-116-imposibles": kth_o7_116_imposibles,
    "KTH-O7-116-flujo": kth_o7_116_flujo,
    "UNIVR-18-ecuaciones": univr_18_ecuaciones,
    "UNIVR-18-riesgo-esencial": univr_18_riesgo_esencial,
}

#: discrepancias con su motivo (xfail estricto: si dejan de discrepar, la prueba falla)
DISCREPAN: dict[str, str] = {}


@pytest.mark.parametrize("cid", [pytest.param(c, marks=[pytest.mark.xfail(strict=True, reason=DISCREPAN[c])]
                                              if c in DISCREPAN else []) for c in CASOS])
def test_caso_oficial(cid):
    got, esperado = CASOS[cid]()
    assert got == esperado, (got, esperado)


def test_recuento():
    """En el alcance, coinciden, discrepan, sin soporte y excluidos (la matriz dice lo mismo)."""
    n = len(CASOS)
    assert (n, n - len(DISCREPAN), len(DISCREPAN), 0, 1) == (11, 11, 0, 0, 1)


def test_catalogo_sincronizado():
    """Cada caso está en la tabla de la matriz con su estado."""
    doc = (Path(__file__).resolve().parents[1] / "docs" / "labs" / "DIGITAL_DL14_MATRIX.md").read_text(encoding="utf-8")
    for cid in CASOS:
        estado = "discrepa" if cid in DISCREPAN else "coincide"
        assert f"| `{cid}` |" in doc.split("\n## 3")[0], cid
        fila = next(l for l in doc.splitlines() if l.startswith(f"| `{cid}` |"))
        assert fila.rstrip().endswith(f"| {estado} |"), (cid, fila)
