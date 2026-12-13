# SPDX-License-Identifier: MIT
"""DL-14 parte D: contadores con secuencia arbitraria contra soluciones oficiales (AGENTS.md,
regla 11).

Dos conjuntos:

- **desarrollo** (``SET_DESARROLLO``): vistos mientras se escribía ``seq.contadores``.
- **reservado 3** (``SET_RESERVADO3``): transcritos después de escribir el motor y pasados
  una vez sin tocarlo; el resultado de esa primera pasada es el de la matriz
  (``docs/labs/DIGITAL_DL14_MATRIX.md`` §2.1). De uno (``UAH-10fST3-9-*``) se había visto
  la última línea de la solución en un listado de búsqueda antes de transcribirlo; se
  declara en la matriz.

Fuentes (sin licencia abierta: no se versionan; URL y SHA-256 en la matriz, §2):

- ``WUN-*``: J. Wunderlich, «DESIGN of Counters», Elizabethtown College (rev. 11/19/21),
  ejemplos 1 (BCD con T) y 2 (secuencia con JK).
- ``UAH-*``: B. E. Gaede, EE 202, Univ. of Alabama in Huntsville, soluciones de exámenes
  (2010–2017).

Qué transcribe el test: la secuencia del enunciado, el biestable, los nombres de los bits
(A, B, C, D como en las tablas de la solución) y la respuesta impresa. El motor diseña
(``disenar_contador``) o analiza (``analizar_contador``). Comparación de ecuaciones: como
funciones sobre los 2^n códigos (los no usados incluidos, porque de ellos depende el
autoarranque), no como texto.

Casos ``*-circuito``: el **dato** es el circuito de la propia solución oficial (sus
ecuaciones) y lo que se compara es lo que la solución dice que hace en los códigos no
usados; validan el análisis (``analizar_contador``), no el diseño.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from academic_core.domain.digital.boolean.expr import evaluate
from academic_core.domain.digital.boolean.parse import parse_expr
from academic_core.domain.digital.seq.contadores import (
    analizar_contador,
    disenar_contador,
)


def _vector(e, bits) -> tuple[int, ...]:
    n = len(bits)
    return tuple(evaluate(e, {b: (x >> (n - 1 - j)) & 1 for j, b in enumerate(bits)})
                 for x in range(1 << n))


def _ecuaciones(sec, biestable, bits, oficiales):
    """Las funciones del motor y las oficiales como tablas sobre todos los códigos."""
    d = disenar_contador(sec, biestable, tuple(bits))
    got = {f: _vector(d.ecuaciones[f], bits) for f in oficiales}
    return got, {f: _vector(parse_expr(e), bits) for f, e in oficiales.items()}


def _caminos(a, codigos):
    return {u.codigo: u.camino[1:] for u in a.no_usados if u.codigo in codigos}


# -- desarrollo ----------------------------------------------------------------------------

BCD = "0000 0001 0010 0011 0100 0101 0110 0111 1000 1001"
WUN2 = "000 001 010 100 101 110"


def wun_1_ecuaciones():
    """Ej. 1, paso 7: Ta = AD + BCD, Tb = CD, Tc = A'D, Td = 1."""
    return _ecuaciones(BCD, "T", "ABCD", {"T_A": "AD + BCD", "T_B": "CD", "T_C": "A'D", "T_D": "1"})


def wun_1_no_usados():
    """Ej. 1, pasos 10-11: 1010→1011, 1011→0110, 1100→1101, 1101→0100, 1110→1111,
    1111→0010."""
    d = disenar_contador(BCD, "T", tuple("ABCD"))
    return ({u.codigo: u.siguiente for u in d.no_usados},
            {"1010": "1011", "1011": "0110", "1100": "1101", "1101": "0100", "1110": "1111",
             "1111": "0010"})


def wun_2_ecuaciones():
    """Ej. 2, paso 7: Ja = B, Ka = B, Jb = C, Kb = 1, Jc = B', Kc = 1."""
    return _ecuaciones(WUN2, "JK", "ABC", {"J_A": "B", "K_A": "B", "J_B": "C", "K_B": "1",
                                          "J_C": "B'", "K_C": "1"})


def wun_2_no_usados():
    """Ej. 2, pasos 10-11: 111→000, 011→100."""
    d = disenar_contador(WUN2, "JK", tuple("ABC"))
    return {u.codigo: u.siguiente for u in d.no_usados}, {"011": "100", "111": "000"}


def uah_10ft3_9_ecuaciones():
    """Fall 2010, Test 3, ej. 9 (T): A = AB' + A'BC', B = AB + B'C, C = BC + A'B'C'
    (entradas de los T)."""
    return _ecuaciones("001 011 010 110 100 000", "T", "ABC",
                       {"T_A": "AB' + A'BC'", "T_B": "AB + B'C", "T_C": "BC + A'B'C'"})


SF11 = "0000 0001 0011 0111 1111 1110 1100 1000"
SF11_OFICIAL = {"D_A": "AB + BC", "D_B": "C", "D_C": "BD + A'C", "D_D": "A'B' + A'C"}


def uah_10fsf_11_ecuaciones():
    """Fall 2010, Sample Final, ej. 11 (D): DA = AB + BC, DB = C, DC = BD + A'C,
    DD = A'B' + A'C."""
    return _ecuaciones(SF11, "D", "ABCD", SF11_OFICIAL)


def uah_10fsf_11_autoarranque():
    """«correcting» en los 8 códigos no usados."""
    return disenar_contador(SF11, "D", tuple("ABCD")).autoarranque, True


def uah_10fsf_11_circuito():
    """El circuito de la solución: ¿recorre la secuencia? (la solución lo da por hecho)."""
    return analizar_contador(SF11, "D", SF11_OFICIAL, tuple("ABCD")).cumple, True


# -- reservado 3 -------------------------------------------------------------------------

F11 = "0000 0100 0110 0010 0011 0111 1111 1110 1010 1011 1001 0001"
F11_OFICIAL = {"D_A": "AC + CD", "D_B": "C'D' + BD + A'CD", "D_C": "B + A'C + CD'",
               "D_D": "AB' + B'C + A'CD"}


def uah_10ff_11_ecuaciones():
    """Fall 2010, Final, ej. 11 (D): DA = AC + CD, DB = C'D' + BD + A'CD,
    DC = B + A'C + CD', DD = AB' + B'C + A'CD."""
    return _ecuaciones(F11, "D", "ABCD", F11_OFICIAL)


def uah_10ff_11_no_usados():
    """0101 → 1110; 1000 → 0101, 1110; 1100 → 0110; 1101 → 1110."""
    d = disenar_contador(F11, "D", tuple("ABCD"))
    return (_caminos(d, {"0101", "1000", "1100", "1101"}),
            {"0101": ("1110",), "1000": ("0101", "1110"), "1100": ("0110",), "1101": ("1110",)})


def uah_10ff_11_autoarranque():
    """«correcting» en todos."""
    return disenar_contador(F11, "D", tuple("ABCD")).autoarranque, True


def uah_10ff_11_circuito():
    """Mismos caminos con el circuito de la solución."""
    a = analizar_contador(F11, "D", F11_OFICIAL, tuple("ABCD"))
    return ((a.cumple, _caminos(a, {"0101", "1000", "1100", "1101"})),
            (True, {"0101": ("1110",), "1000": ("0101", "1110"), "1100": ("0110",),
                    "1101": ("1110",)}))


ST3 = "001 011 010 110 101 100"


def uah_10fst3_9_ecuaciones():
    """Fall 2010, Sample Test 3, ej. 9 (D): DA = BC' + AC, DB = A', DC = AC' + A'B'."""
    return _ecuaciones(ST3, "D", "ABC", {"D_A": "BC' + AC", "D_B": "A'", "D_C": "AC' + A'B'"})


def uah_10fst3_9_desde_000():
    """«For 000 … the next state will be 011 and the counter has self-corrected»."""
    d = disenar_contador(ST3, "D", tuple("ABC"))
    return (d.siguiente["000"], d.autoarranque), ("011", True)


F12 = "000 010 011 111 110 100"


def uah_13ff_12_ecuaciones():
    """Fall 2013, Final, ej. 12 (D): DA = AB + BC (impreso «AB + Bx»: el lazo verde del
    mapa es la columna B·C), DB = A' + C, DC = A'B."""
    return _ecuaciones(F12, "D", "ABC", {"D_A": "AB + BC", "D_B": "A' + C", "D_C": "A'B"})


T37 = "000 010 100 110"


def uah_13ft3_7_ecuaciones():
    """Fall 2013, Test 3, ej. 7 (JK): JA = B, KA = B, JB = 1, KB = 1, JC = 0, KC = 0."""
    return _ecuaciones(T37, "JK", "ABC", {"J_A": "B", "K_A": "B", "J_B": "1", "K_B": "1",
                                         "J_C": "0", "K_C": "0"})


def uah_13ft3_7_desde_101():
    """«the next state from 101 is 111»."""
    return disenar_contador(T37, "JK", tuple("ABC")).siguiente["101"], "111"


S13 = "000 001 010 011 100 101"


def uah_14sf_13_ecuaciones():
    """Spring 2014, Final, ej. 13 (D): DA = AC' + BC, DB = A'B'C + BC', DC = C'."""
    return _ecuaciones(S13, "D", "ABC", {"D_A": "AC' + BC", "D_B": "A'B'C + BC'", "D_C": "C'"})


def uah_14sf_13_no_usados():
    """«From 111 … (100) in one cycle. From 110 … in two cycles (100), after … 111»."""
    d = disenar_contador(S13, "D", tuple("ABC"))
    return (_caminos(d, {"110", "111"}), d.autoarranque), ({"110": ("111", "100"), "111": ("100",)}, True)


def uah_14st2_7_ecuaciones():
    """Spring 2014, Test 2, ej. 7 (JK): JA = B' + C', KA = C' + B', JB = C, KB = C,
    JC = 1, KC = 1."""
    return _ecuaciones("000 101 010 111 100 001 110 011", "JK", "ABC",
                       {"J_A": "B' + C'", "K_A": "C' + B'", "J_B": "C", "K_B": "C", "J_C": "1",
                        "K_C": "1"})


def uah_16ft2_7_ecuaciones():
    """Fall 2016, Test 2, ej. 7 (JK): JA = BC', KA = B'C', JB = A'C, KB = AC,
    JC = A'B' + AB, KC = AB' + A'B."""
    return _ecuaciones("000 001 011 010 110 111 101 100", "JK", "ABC",
                       {"J_A": "BC'", "K_A": "B'C'", "J_B": "A'C", "K_B": "AC",
                        "J_C": "A'B' + AB", "K_C": "AB' + A'B"})


def uah_17st2_7_ecuaciones():
    """Spring 2017, Test 2, ej. 7 (JK): JA = 1, KA = 1, JB = A' + C, KB = A' + C, JC = A',
    KC = A'."""
    return _ecuaciones("000 111 001 110 010 101 011 100", "JK", "ABC",
                       {"J_A": "1", "K_A": "1", "J_B": "A' + C", "K_B": "A' + C", "J_C": "A'",
                        "K_C": "A'"})


SET_DESARROLLO = {
    "WUN-1-ecuaciones": wun_1_ecuaciones,
    "WUN-1-no-usados": wun_1_no_usados,
    "WUN-2-ecuaciones": wun_2_ecuaciones,
    "WUN-2-no-usados": wun_2_no_usados,
    "UAH-10fT3-9-ecuaciones": uah_10ft3_9_ecuaciones,
    "UAH-10fSF-11-ecuaciones": uah_10fsf_11_ecuaciones,
    "UAH-10fSF-11-autoarranque": uah_10fsf_11_autoarranque,
    "UAH-10fSF-11-circuito": uah_10fsf_11_circuito,
}

SET_RESERVADO3 = {
    "UAH-10fF-11-ecuaciones": uah_10ff_11_ecuaciones,
    "UAH-10fF-11-no-usados": uah_10ff_11_no_usados,
    "UAH-10fF-11-autoarranque": uah_10ff_11_autoarranque,
    "UAH-10fF-11-circuito": uah_10ff_11_circuito,
    "UAH-10fST3-9-ecuaciones": uah_10fst3_9_ecuaciones,
    "UAH-10fST3-9-desde-000": uah_10fst3_9_desde_000,
    "UAH-13fF-12-ecuaciones": uah_13ff_12_ecuaciones,
    "UAH-13fT3-7-ecuaciones": uah_13ft3_7_ecuaciones,
    "UAH-13fT3-7-desde-101": uah_13ft3_7_desde_101,
    "UAH-14sF-13-ecuaciones": uah_14sf_13_ecuaciones,
    "UAH-14sF-13-no-usados": uah_14sf_13_no_usados,
    "UAH-14sT2-7-ecuaciones": uah_14st2_7_ecuaciones,
    "UAH-16fT2-7-ecuaciones": uah_16ft2_7_ecuaciones,
    "UAH-17sT2-7-ecuaciones": uah_17st2_7_ecuaciones,
}

CASOS = {**SET_DESARROLLO, **SET_RESERVADO3}

#: excluidos (sin respuesta oficial que comparar)
EXCLUIDOS = {
    "UAH-10fT3-9-desde-111": "la solución no contesta «What will happen if the counter is started in state 111?»",
    "UAH-13fF-12-autoarranque": "la solución no contesta «Is the counter self-correcting…?»",
}

#: discrepancias con su motivo (xfail estricto: si dejan de discrepar, la prueba falla)
DISCREPAN: dict[str, str] = {
    "UAH-10fSF-11-ecuaciones": "la DC impresa (BD + A'C) da 0 en 0001, que tiene que ir a 0011: no "
                               "realiza la secuencia; además DA = AB + BC y DD = A'B' + A'C no son "
                               "mínimas (el motor: DA = B, DB = C, DC = D, DD = A', un Johnson)",
    "UAH-10fSF-11-autoarranque": "con las ecuaciones mínimas (Johnson) los 8 códigos no usados forman "
                                 "un ciclo propio: no arranca solo; el «correcting» oficial es el de su "
                                 "circuito, que no es mínimo",
    "UAH-10fSF-11-circuito": "el circuito impreso va de 0001 a 0001 (DC = BD + A'C = 0), no a 0011",
    "UAH-10fF-11-ecuaciones": "la DA impresa (AC + CD) da 1 en 0011, que va a 0111: no realiza la "
                              "secuencia; la tabla de no usados de la misma solución usa DA = 1 en "
                              "0101, coherente con AC + BD, que es la del motor (errata C/B)",
    "UAH-10fF-11-circuito": "con la DA impresa (AC + CD) el circuito va de 0011 a 1111 y de 0101 a "
                            "0110; la tabla oficial de no usados es la de AC + BD",
    "UAH-13fF-12-ecuaciones": "DA oficial AB + BC (4 literales) no aprovecha las indiferencias 001 y "
                              "101; el motor da AB + C (3 literales), también correcta",
}


@pytest.mark.parametrize("cid", [pytest.param(c, marks=[pytest.mark.xfail(strict=True, reason=DISCREPAN[c])]
                                              if c in DISCREPAN else []) for c in CASOS])
def test_caso_oficial(cid):
    got, esperado = CASOS[cid]()
    assert got == esperado, (got, esperado)


def test_recuento():
    """En el alcance, coinciden, discrepan, sin soporte y excluidos, por conjunto (la matriz
    dice lo mismo)."""
    dev = [c for c in SET_DESARROLLO if c in DISCREPAN]
    res = [c for c in SET_RESERVADO3 if c in DISCREPAN]
    assert (len(SET_DESARROLLO), len(SET_DESARROLLO) - len(dev), len(dev)) == (8, 5, 3)
    assert (len(SET_RESERVADO3), len(SET_RESERVADO3) - len(res), len(res)) == (14, 11, 3)
    assert (len(CASOS), 0, len(EXCLUIDOS)) == (22, 0, 2)


def test_catalogo_sincronizado():
    """Cada caso y cada excluido está en la tabla de la matriz con su estado."""
    doc = (Path(__file__).resolve().parents[1] / "docs" / "labs" / "DIGITAL_DL14_MATRIX.md").read_text(encoding="utf-8")
    cat = doc.split("\n## 3")[0]
    for cid in [*CASOS, *EXCLUIDOS]:
        estado = "excluido" if cid in EXCLUIDOS else ("discrepa" if cid in DISCREPAN else "coincide")
        assert f"| `{cid}` |" in cat, cid
        fila = next(l for l in cat.splitlines() if l.startswith(f"| `{cid}` |"))
        assert fila.rstrip().endswith(f"| {estado} |"), (cid, fila)
