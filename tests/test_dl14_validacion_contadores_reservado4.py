# SPDX-License-Identifier: MIT
"""DL-14 corte 3: contadores con entradas (arriba/abajo, habilitación), autoarranque
exacto, coberturas mínimas alternativas, tipos de biestable mezclados y salidas de Moore,
contra soluciones oficiales (AGENTS.md, regla 11).

**Reservado 4**: se transcribió después de reescribir ``seq.contadores`` para el corte 3 y
se pasó **una vez** sin tocar el motor. El resultado de esa primera pasada es el estado de
la matriz (``docs/labs/DIGITAL_DL14_MATRIX.md`` §2.4).

Fuentes (sin licencia abierta: no se versionan; la URL y el SHA-256 están en la matriz):

- ``KFUPM-EE151-*``: A. S. Hasan Mahmoud, EE 151/200, KFUPM, «Sequential Circuit Design
  Examples», diapositivas 45-47 («Up/Down Counter with Enable»).
- ``KFUPM-L54-*``: COE, KFUPM, «Lesson 5.4» (contador 0, 1, 2, 4, 5, 6 con JK).
- ``PUR-LHW10-*``: ECE 270, Purdue, Spring 2019, LHW10 solution, problemas 2 (Johnson
  autocorrector) y 3 (anillo autocorrector).
- ``ODU-*``: R. L. Jones, EET 310, Old Dominion Univ., «state_example_rev2» (secuencia
  6-3-1-4 con D, D, JK).
- ``OAK-HW4-2-*``: D. Llamocca, ECE 2700, Oakland Univ., Fall 2024, Homework 4 solution,
  problema 2 (contador con habilitación y salida z).

Qué transcribe el test: la secuencia, las entradas y su significado tal como las da el
enunciado (qué hace cada combinación), el tipo de biestable, los nombres de los bits, el
requisito «self-correcting» como modo ``autoarranque_exacto`` y la respuesta impresa. El
motor diseña, analiza o enumera las alternativas mínimas; el test solo compara. Las
ecuaciones se comparan como funciones sobre todas las combinaciones de bits y entradas,
no como texto.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from academic_core.domain.digital.boolean.expr import evaluate
from academic_core.domain.digital.boolean.parse import parse_expr
from academic_core.domain.digital.seq.contadores import (
    alternativas_minimas,
    analizar_contador,
    disenar_contador,
)


def _vector(e, variables) -> tuple[int, ...]:
    n = len(variables)
    return tuple(evaluate(e, {v: (x >> (n - 1 - j)) & 1 for j, v in enumerate(variables)})
                 for x in range(1 << n))


def _comparar(d, oficiales: dict[str, str]):
    v = d.sintesis.variables
    todas = {**d.ecuaciones, **d.sintesis.salidas}
    return ({f: _vector(todas[f], v) for f in oficiales},
            {f: _vector(parse_expr(e), v) for f, e in oficiales.items()})


# -- KFUPM EE151: arriba/abajo con habilitación ---------------------------------------------

def kfupm_ee151_ecuaciones():
    """«If E = 0, the circuit remains in the same state … E = 1 and X = 1: 00 → 01 → 10 →
    11 … E = 1 and X = 0: 00 → 11 → 10 → 01». Respuesta: JA = KA = BEX + B'EX',
    JB = KB = E."""
    d = disenar_contador("00 01 10 11", "JK", tuple("AB"), sentido="X", habilitacion="E")
    return _comparar(d, {"J_A": "BEX + B'EX'", "K_A": "BEX + B'EX'", "J_B": "E", "K_B": "E"})


# -- KFUPM Lesson 5.4 -----------------------------------------------------------------------

def kfupm_l54_ecuaciones():
    """0, 1, 2, 4, 5, 6 con JK. Respuesta: JA = B, KA = B, JB = C, KB = 1, JC = B', KC = 1."""
    d = disenar_contador("000 001 010 100 101 110", "JK", tuple("ABC"))
    return _comparar(d, {"J_A": "B", "K_A": "B", "J_B": "C", "K_B": "1", "J_C": "B'", "K_C": "1"})


# -- Purdue ECE 270 LHW10: Johnson y anillo autocorrectores ----------------------------------

JOHNSON = "000 001 011 111 110 100"
ANILLO = "001 010 100"
QS = ("Q2", "Q1", "Q0")


def pur_lhw10_2_ecuaciones():
    """Johnson de 3 bits autocorrector. Respuesta: next_Q2 = Q1 & (Q2 | Q0),
    next_Q1 = Q0, next_Q0 = ~Q2."""
    d = disenar_contador(JOHNSON, "D", QS, no_usados="autoarranque_exacto")
    return _comparar(d, {"D2": "Q1Q2 + Q0Q1", "D1": "Q0", "D0": "Q2'"})


def pur_lhw10_2_autoarranque():
    """«self-correcting»: el diseño del motor también lo es."""
    d = disenar_contador(JOHNSON, "D", QS, no_usados="autoarranque_exacto")
    return d.autoarranque, True


def pur_lhw10_2_circuito():
    """El circuito oficial, analizado: recorre la secuencia; 010 → 001, 101 → 010 (tabla
    de la solución) y se corrige."""
    a = analizar_contador(JOHNSON, "D", {"D2": "Q1(Q2 + Q0)", "D1": "Q0", "D0": "Q2'"}, QS)
    return ((a.cumple, a.autoarranque, {u.codigo: u.siguiente for u in a.no_usados}),
            (True, True, {"010": "001", "101": "010"}))


def pur_lhw10_3_ecuaciones():
    """Anillo de 3 bits autocorrector. Respuesta: next_Q2 = Q1, next_Q1 = Q0,
    next_Q0 = ~(Q1 | Q0)."""
    d = disenar_contador(ANILLO, "D", QS, no_usados="autoarranque_exacto")
    return _comparar(d, {"D2": "Q1", "D1": "Q0", "D0": "(Q1 + Q0)'"})


def pur_lhw10_3_no_usados():
    """Tabla de la solución: 000 → 001, 011 → 110, 101 → 010, 110 → 100, 111 → 110."""
    d = disenar_contador(ANILLO, "D", QS, no_usados="autoarranque_exacto")
    return ({u.codigo: u.siguiente for u in d.no_usados},
            {"000": "001", "011": "110", "101": "010", "110": "100", "111": "110"})


# -- ODU EET 310: 6-3-1-4 --------------------------------------------------------------------

ODU = "110 011 001 100"


def odu_largo_da():
    """Método largo: los estados ilegales van a 3 (011). Tabla 3: DA = A'B'C + AB'C'."""
    d = disenar_contador(ODU, "D", tuple("ABC"), no_usados="011")
    return _comparar(d, {"D_A": "A'B'C + AB'C'"})


def odu_corto_ecuaciones():
    """Método corto (indiferencias), D, D, JK: DA = B', JC = B, KC = B'; «two different but
    equally simple answers»: DB = A o DB = C' (págs. 12-15; las barras de negación se leen
    en la imagen de la página, no en el texto extraído)."""
    d = disenar_contador(ODU, ("D", "D", "JK"), tuple("ABC"))
    got, esp = _comparar(d, {"D_A": "B'", "J_C": "B", "K_C": "B'"})
    v = d.sintesis.variables
    got["D_B"] = frozenset(_vector(s.expr, v) for s in d.sintesis.minimos["D_B"].soluciones)
    esp["D_B"] = frozenset(_vector(parse_expr(x), v) for x in ("A", "C'"))
    return got, esp


def odu_corto_no_usados():
    """Con la elección oficial DB = A: 0 → 4, 2 → 1, 5 → 6, 7 → 3. Cada una tiene que estar
    entre los siguientes posibles de las alternativas mínimas del motor."""
    a = alternativas_minimas(disenar_contador(ODU, ("D", "D", "JK"), tuple("ABC")))
    oficial = {"000": "100", "010": "001", "101": "110", "111": "011"}
    return {c: n in a.siguientes[c] for c, n in oficial.items()}, dict.fromkeys(oficial, True)


def odu_corto_autoarranque():
    """«ends up in a legal state within 2 clock cycles» (con cualquiera de las dos)."""
    a = alternativas_minimas(disenar_contador(ODU, ("D", "D", "JK"), tuple("ABC")))
    return a.autoarranque, "siempre"


# -- Oakland ECE 2700 HW4 P2: habilitación y salida ------------------------------------------

OAK = "000 001 011 101 111 010 100 110"


def oak_hw4_2_ecuaciones():
    """E = 0 retiene; z = 1 en 110. Respuesta: Q2+ = E'Q2 + Q2Q1' + EQ2'Q1,
    Q1+ = E'Q1 + EQ2Q1' + Q2Q1Q0 + EQ1'Q0, Q0+ = Q1'Q0 + E'Q0 + Q2'Q0 + EQ2'Q1',
    z = Q2Q1Q0'."""
    d = disenar_contador(OAK, "D", QS, habilitacion="E", salidas={"z": ["110"]})
    return _comparar(d, {"D2": "E'Q2 + Q2Q1' + EQ2'Q1",
                         "D1": "E'Q1 + EQ2Q1' + Q2Q1Q0 + EQ1'Q0",
                         "D0": "Q1'Q0 + E'Q0 + Q2'Q0 + EQ2'Q1'",
                         "z": "Q2Q1Q0'"})


SET_RESERVADO4 = {
    "KFUPM-EE151-ecuaciones": kfupm_ee151_ecuaciones,
    "KFUPM-L54-ecuaciones": kfupm_l54_ecuaciones,
    "PUR-LHW10-2-ecuaciones": pur_lhw10_2_ecuaciones,
    "PUR-LHW10-2-autoarranque": pur_lhw10_2_autoarranque,
    "PUR-LHW10-2-circuito": pur_lhw10_2_circuito,
    "PUR-LHW10-3-ecuaciones": pur_lhw10_3_ecuaciones,
    "PUR-LHW10-3-no-usados": pur_lhw10_3_no_usados,
    "ODU-largo-DA": odu_largo_da,
    "ODU-corto-ecuaciones": odu_corto_ecuaciones,
    "ODU-corto-no-usados": odu_corto_no_usados,
    "ODU-corto-autoarranque": odu_corto_autoarranque,
    "OAK-HW4-2-ecuaciones": oak_hw4_2_ecuaciones,
}

CASOS = SET_RESERVADO4

#: excluidos (sin respuesta oficial que comparar)
EXCLUIDOS: dict[str, str] = {}

#: discrepancias con su motivo (xfail estricto)
DISCREPAN: dict[str, str] = {
    "PUR-LHW10-2-ecuaciones": "la solución da next_Q2 = Q1(Q2 + Q0) (6 literales en total); el "
                              "mínimo exacto del motor entre los diseños que arrancan solos es "
                              "D2 = Q1, D1 = Q0, D0 = Q2' + Q0Q1' (5 literales), que también se "
                              "corrige (010 → 101 → 011): hay más de un Johnson autocorrector",
}


@pytest.mark.parametrize("cid", [pytest.param(c, marks=[pytest.mark.xfail(strict=True, reason=DISCREPAN[c])]
                                              if c in DISCREPAN else []) for c in CASOS])
def test_caso_oficial(cid):
    got, esperado = CASOS[cid]()
    assert got == esperado, (got, esperado)


def test_recuento():
    """En el alcance, coinciden, discrepan, sin soporte y excluidos (la matriz dice lo mismo)."""
    dis = [c for c in CASOS if c in DISCREPAN]
    assert (len(CASOS), len(CASOS) - len(dis), len(dis), 0, len(EXCLUIDOS)) == (12, 11, 1, 0, 0)


def test_catalogo_sincronizado():
    """Cada caso está en la tabla de la matriz (§2.4) con su estado."""
    doc = (Path(__file__).resolve().parents[1] / "docs" / "labs" / "DIGITAL_DL14_MATRIX.md").read_text(encoding="utf-8")
    cat = doc.split("### 2.4")[1].split("\n## 3")[0]
    for cid in [*CASOS, *EXCLUIDOS]:
        estado = "excluido" if cid in EXCLUIDOS else ("discrepa" if cid in DISCREPAN else "coincide")
        fila = next((l for l in cat.splitlines() if l.startswith(f"| `{cid}` |")), None)
        assert fila is not None, cid
        assert fila.rstrip().endswith(f"| {estado} |"), (cid, fila)
