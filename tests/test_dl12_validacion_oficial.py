# SPDX-License-Identifier: MIT
"""DL-12 (corrector «circuito digital»): validación contra soluciones oficiales (regla 11).

Fuentes: MIT OpenCourseWare 6.004, primavera 2009 (tutoriales 3, 4 y 5, soluciones) y
primavera 2017 (*Combinational Logic Worksheet*, respuestas); URL y SHA-256 en
``docs/labs/DIGITAL_VALIDACION_OFICIAL.md`` §1. Las transcripciones (enunciado y respuesta
oficial) son **las mismas** de ``test_dl0_validacion_oficial_mit6004.py``: se importan de
allí, no se copian.

Cada caso es un ejercicio ``digital-exercise/1`` que el test solo transcribe:

- **circuito**: el esquema del enunciado, puerta a puerta tal como está dibujado (cada
  operador de la expresión con funciones, ``NAND(…)``, ``X'``…, es una puerta; una
  constante es una CONST), se entrega como circuito; la salida pedida es la **respuesta
  oficial** (tabla o expresión). El corrector evalúa el circuito y lo compara;
- **expresión mínima**: el dato del enunciado (tabla, Σ o expresión) es la salida pedida y
  la **respuesta oficial** es la entrega, con la forma ``sop_minima`` (o ``pos_minima``).
  El corrector decide si es la función pedida y si su coste es el mínimo certificado.

El veredicto esperado es ``correcto`` (la solución oficial es correcta y, en los casos
de mínima, mínima). Tolerancia: ninguna (booleano exacto). Un ``incumple`` o
``incorrecto`` del corrector con la respuesta oficial se cataloga como «discrepa»; no se
oculta.

Lo que esto NO demuestra: que el corrector acierte con entregas incorrectas (eso lo prueban
``test_dl12_corrector.py`` con su oráculo independiente y sus mutaciones) ni corrección
general. Valida solo estos ejercicios.
"""

from __future__ import annotations

import pathlib
import re

import pytest
from test_dl0_validacion_oficial_mit6004 import (
    EQUIVALENTES,
    MINIMAS,
    SIMPLIFICACION,
    TABLAS,
)

from academic_core.application.digital_design import DigitalDesign
from academic_core.domain.digital import ejercicios as E
from academic_core.domain.digital.boolean.expr import (
    And,
    Const,
    Nand,
    Nor,
    Not,
    Or,
    Var,
    Xnor,
    Xor,
)
from academic_core.domain.digital.boolean.parse import parse_expr

CATALOGO = pathlib.Path(__file__).resolve().parents[1] / "docs" / "labs" / \
    "DIGITAL_VALIDACION_OFICIAL.md"
_TIPO = {And: "AND", Or: "OR", Nand: "NAND", Nor: "NOR", Xor: "XOR", Xnor: "XNOR"}


def dibujar(esquema: str, variables) -> DigitalDesign:
    """El esquema transcrito, una puerta por operador (sin simplificar ni compartir)."""
    d = DigitalDesign("oficial")
    for v in variables:
        d.rename(d.add_input(), v)

    def nodo(e) -> str:
        if isinstance(e, Var):
            return e.name
        if isinstance(e, Const):
            return d.add_const(e.value)
        if isinstance(e, Not):
            g = d.add_gate("NOT")
            d.connect(nodo(e.arg), g, 0)
            return g
        g = d.add_gate(_TIPO[type(e)])
        d.set_arity(g, len(e.args))
        for p, a in enumerate(e.args):
            d.connect(nodo(a), g, p)
        return g
    o = d.add_output()
    d.connect(nodo(parse_expr(esquema)), o, 0)
    return d


def _salida(entrada: str) -> dict:
    """La salida pedida tal como la da el enunciado: columna de tabla o expresión."""
    for pref in ("Σ:", "T:"):
        if entrada.startswith(pref):
            return {"nombre": "F", "tabla": entrada[len(pref):]}
    return {"nombre": "F", "expresion": entrada}


# (id, fuente, variables, esquema dibujado, respuesta oficial como salida pedida)
CIRCUITOS = [(f"{c[0]}-DL12", c[1], c[2], c[3], {"nombre": "F", "tabla": c[4]})
             for c in TABLAS] + \
            [(f"{c[0]}-DL12", c[1], c[2], c[3], {"nombre": "F", "expresion": c[4]})
             for c in EQUIVALENTES if not c[3].startswith("Σ:")]

# (id, fuente, variables, dato del enunciado, forma, respuesta oficial)
EXPRESIONES = [(f"{c[0]}-DL12", c[1], c[2], c[3], f"{c[4]}_minima", c[5]) for c in MINIMAS] + \
              [(f"{c[0]}-DL12", c[1], c[2], c[3], "sop_minima", c[4]) for c in SIMPLIFICACION]

#: casos en los que el corrector no da «correcto» con la respuesta oficial (ninguno ahora)
DISCREPAN: dict[str, str] = {}

DL12_IDS = [c[0] for c in CIRCUITOS] + [c[0] for c in EXPRESIONES]


def _vars(v) -> list[str]:
    return list(v)


@pytest.mark.parametrize("cid,src,names,esquema,salida", CIRCUITOS,
                         ids=[c[0] for c in CIRCUITOS])
def test_circuito_oficial(cid, src, names, esquema, salida):
    ej = E.cargar({"esquema": E.ESQUEMA, "id": cid, "enunciado": src,
                   "variables": _vars(names), "salidas": [salida]})
    r = E.corregir(ej, dibujar(esquema, _vars(names)).datos_planos())
    esperado = DISCREPAN.get(cid, "correcto")
    assert r.veredicto == esperado, (cid, r.mensaje)


@pytest.mark.parametrize("cid,src,names,dato,forma,oficial", EXPRESIONES,
                         ids=[c[0] for c in EXPRESIONES])
def test_expresion_minima_oficial(cid, src, names, dato, forma, oficial):
    ej = E.cargar({"esquema": E.ESQUEMA, "id": cid, "enunciado": src,
                   "variables": _vars(names), "entrega": "expresion",
                   "salidas": [_salida(dato)], "restricciones": {"forma": forma}})
    r = E.corregir(ej, oficial)
    esperado = DISCREPAN.get(cid, "correcto")
    assert r.veredicto == esperado, (cid, r.mensaje, r.pistas)


def test_el_dibujo_es_puerta_a_puerta():
    """El esquema se dibuja sin simplificar: NAND(NOR(NOR(A,B'),AND(A,B)),OR(A,B)) son
    6 puertas (la NOT de B' incluida), con 4 niveles."""
    ej = E.cargar({"esquema": E.ESQUEMA, "id": "x", "variables": ["A", "B"],
                   "salidas": [{"nombre": "F", "tabla": "1101"}]})
    r = E.corregir(ej, dibujar("NAND(NOR(NOR(A, B'), AND(A, B)), OR(A, B))", "AB")
                   .datos_planos())
    assert (r.medidas.puertas, r.medidas.niveles) == (6, 4)


def test_una_respuesta_cambiada_no_pasa():
    """Control: el mismo montaje con la respuesta oficial alterada da «incorrecto» o
    «incumple», nunca «correcto» (el test no es un eco)."""
    cid, _src, names, esquema, salida = CIRCUITOS[0]
    tabla = salida["tabla"]
    mala = ("0" if tabla[0] == "1" else "1") + tabla[1:]
    ej = E.cargar({"esquema": E.ESQUEMA, "id": cid, "variables": _vars(names),
                   "salidas": [{"nombre": "F", "tabla": mala}]})
    assert E.corregir(ej, dibujar(esquema, _vars(names)).datos_planos()).veredicto \
        == "incorrecto"
    cid, _src, names, dato, forma, oficial = EXPRESIONES[0]
    ej = E.cargar({"esquema": E.ESQUEMA, "id": cid, "variables": _vars(names),
                   "entrega": "expresion", "salidas": [_salida(dato)],
                   "restricciones": {"forma": forma}})
    assert E.corregir(ej, f"({oficial}) + 0*A").veredicto != "correcto"


def test_catalogo_dl12_sincronizado():
    text = CATALOGO.read_text(encoding="utf-8")
    rows = dict(re.findall(r"^\| `([A-Za-z0-9-]+-DL12)` \|.*\| (coincide|discrepa) \|$",
                           text, re.MULTILINE))
    from test_dl12_validacion_oficial_seq import CASOS as SECUENCIALES
    assert set(rows) == set(DL12_IDS) | {c[0] for c in SECUENCIALES}
    assert {k for k, v in rows.items() if v == "discrepa"} == set(DISCREPAN)
