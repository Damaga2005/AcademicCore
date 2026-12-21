# SPDX-License-Identifier: MIT
"""DL-12: el corrector de ejercicios **secuenciales** (``digital-seq-exercise/1``) contra
soluciones oficiales (AGENTS.md, regla 11).

Cada caso es un ejercicio «implementa esta máquina de estados» cuya solución oficial
imprime las ecuaciones de un biestable D por bit y las de las salidas:

- el **enunciado** es la FSM tal como la da la fuente (tabla o diagrama), escrita aquí
  literalmente en el formato de texto de DL-8;
- la **entrega** es el circuito de la solución oficial, transcrito una puerta por operador
  (sin simplificar ni compartir), con el biestable de cada bit puesto al código que la
  solución da al estado inicial;
- la **respuesta oficial** es que ese circuito implementa la máquina: veredicto
  «correcto». El corrector (``fsm_de_esquema`` + ``distinguir_esquema``) decide solo.

Fuentes (las mismas transcripciones que DL-8; detalle y SHA-256 en
``docs/labs/DIGITAL_VALIDACION_OFICIAL.md``): MIT 6.004 (2009), tutorial 7, P2 (T07-P2C);
D. M. Harris y S. L. Harris, *DDCA* 2.ª ed., soluciones de los ejercicios impares
3.23, 3.25 y 3.27 (HH2E-3-23/25/27). **Excluido**: HH2E-3-29, cuya ecuación impresa de S'1
contradice la tabla de la propia solución (catálogo, §DL-8): no hay una respuesta oficial
única que comparar.

Un acierto valida solo estos cuatro ejercicios, no el corrector en general.
"""

from __future__ import annotations

import pytest

from academic_core.application import digital_ejercicios_seq as SEQ
from academic_core.application.digital_design import DigitalDesign
from academic_core.domain.digital.boolean.expr import And, Not, Or, Var, Xor
from academic_core.domain.digital.boolean.parse import parse_expr

_TIPO = {And: "AND", Or: "OR", Xor: "XOR"}


def dibujar_seq(entradas, bits, inicial, ecuaciones, salidas) -> DigitalDesign:
    """La solución transcrita: un DFF por bit (``inicial``: el código del estado inicial
    que da la solución), una puerta por operador de cada ecuación impresa, una salida
    ``out_<nombre>`` por salida."""
    d = DigitalDesign("oficial")
    d.rename(d.add_input(), "CLK")
    for v in entradas:
        d.rename(d.add_input(), v)
    for b, v in zip(bits, inicial, strict=True):
        d.elements[b] = {"type": "DFF", "x": 60, "y": 0, "flanco": "asc", "inicial": int(v)}

    def nodo(e) -> str:
        if isinstance(e, Var):
            return e.name
        if isinstance(e, Not):
            g = d.add_gate("NOT")
            d.connect(nodo(e.arg), g, 0)
            return g
        g = d.add_gate(_TIPO[type(e)])
        d.set_arity(g, len(e.args))
        for p, a in enumerate(e.args):
            d.connect(nodo(a), g, p)
        return g
    for b in bits:
        d.connect(nodo(parse_expr(ecuaciones[f"D_{b}"])), b, 0)     # pin D
        d.connect("CLK", b, 1)
    for y in salidas:
        o = d.add_output()
        d.rename(o, f"out_{y}")
        d.connect(nodo(parse_expr(ecuaciones[y])), f"out_{y}", 0)
    return d


# (id, fuente, FSM del enunciado, entradas, bits, código inicial, ecuaciones oficiales, salidas)
CASOS = [
    ("T07-P2C-DL12", "MIT 6.004 S09, tutorial 7, P2 (diagrama de P2.A; ecuaciones de P2.C)",
     ("tipo: moore\nentradas: b\nsalidas: L\ninicial: N0\n"
      "N0 | N0 N1 | 1\nN1 | N2 N0 | 0\nN2 | N1 N2 | 0"),
     ["b"], ["S1", "S0"], "00",
     {"L": "S1'*S0'", "D_S1": "S1'*S0*b' + S1*S0'*b", "D_S0": "S1'*S0'*b + S1*S0'*b'"},
     ["L"]),
    ("HH2E-3-23-DL12", "Harris & Harris, DDCA 2.ª ed., ej. 3.23 (solución impar)",
     ("tipo: mealy\nentradas: A B\nsalidas: Q\ninicial: S0\n"
      "S0 | S0 S0 S1 S1 | 0 0 0 0\nS1 | S0 S2 S0 S2 | 0 0 0 0\nS2 | S0 S0 S0 S2 | 0 0 0 1"),
     ["A", "B"], ["S1", "S0"], "00",
     {"D_S1": "S0*B + S1*A*B", "D_S0": "S1'*S0'*A", "Q": "S1*A*B"}, ["Q"]),
    ("HH2E-3-25-DL12", "Harris & Harris, DDCA 2.ª ed., ej. 3.25 (solución impar, tabla 3.4)",
     ("tipo: mealy\nentradas: A\nsalidas: Q\ninicial: S0\n"
      "S0 | S0 S1 | 0 0\nS1 | S0 S2 | 0 0\nS2 | S3 S4 | 0 0\nS3 | S0 S1 | 0 1\n"
      "S4 | S3 S4 | 1 0"),
     ["A"], ["S2", "S1", "S0"], "000",
     {"D_S2": "S2'*S1*S0' + S2*S1'*S0", "D_S1": "S2'*S1'*S0*A",
      "D_S0": "A*(S2'*S0' + S2*S1')", "Q": "S2*S1'*S0'*A + S2*S1'*S0*A'"}, ["Q"]),
    ("HH2E-3-27-DL12", "Harris & Harris, DDCA 2.ª ed., ej. 3.27 (contador Gray de 3 bits)",
     ("tipo: moore\nentradas: -\nsalidas: Q2 Q1 Q0\ninicial: G000\n"
      "G000 | G001 | 000\nG001 | G011 | 001\nG011 | G010 | 011\nG010 | G110 | 010\n"
      "G110 | G111 | 110\nG111 | G101 | 111\nG101 | G100 | 101\nG100 | G000 | 100"),
     [], ["S2", "S1", "S0"], "000",
     {"D_S2": "S1*S0' + S2*S0", "D_S1": "S2'*S0 + S1*S0'", "D_S0": "(S2 ^ S1)'",
      "Q2": "S2", "Q1": "S1", "Q0": "S0"}, ["Q2", "Q1", "Q0"]),
]
OFICIAL = "correcto"     # la solución publicada implementa la máquina pedida


@pytest.mark.parametrize("caso", CASOS, ids=[c[0] for c in CASOS])
def test_solucion_oficial_es_correcta(caso):
    cid, _fuente, fsm, entradas, bits, inicial, ecs, salidas = caso
    ej = SEQ.cargar({"esquema": SEQ.ESQUEMA, "id": cid, "fsm": fsm})
    r = SEQ.corregir(ej, dibujar_seq(entradas, bits, inicial, ecs, salidas))
    assert r.veredicto == OFICIAL, (cid, r.veredicto, r.motivo, r.contraejemplo)


def test_control_negativo_la_transcripcion_importa():
    """No es una respuesta oficial: comprueba que el caso no pasaría con cualquier
    circuito (otro código inicial; otra ecuación de salida)."""
    cid, _f, fsm, entradas, bits, _ini, ecs, salidas = CASOS[0]
    ej = SEQ.cargar({"esquema": SEQ.ESQUEMA, "id": cid, "fsm": fsm})
    assert SEQ.corregir(ej, dibujar_seq(entradas, bits, "01", ecs, salidas)).veredicto \
        == "incorrecto"
    assert SEQ.corregir(ej, dibujar_seq(entradas, bits, "00", {**ecs, "L": "S1'"},
                                        salidas)).veredicto == "incorrecto"


def test_catalogo_lista_los_casos():
    import pathlib
    cat = (pathlib.Path(__file__).resolve().parents[1] / "docs" / "labs" /
           "DIGITAL_VALIDACION_OFICIAL.md").read_text(encoding="utf-8")
    for c in CASOS:
        assert f"| `{c[0]}` |" in cat and \
            next(x for x in cat.splitlines() if f"`{c[0]}`" in x).endswith("| coincide |"), c[0]
