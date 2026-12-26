# SPDX-License-Identifier: MIT
"""Regla 11: apartados de transistores CMOS de exámenes de Disseny Digital (230911), con su solución oficial.

El circuito, los datos y la respuesta se copian de la transcripción de la maqueta (``docs/ux/maqueta/proto.html``, ``CMLIB``); los PDF no
están en el repositorio, así que no se han vuelto a cotejar con ellos. El motor recibe el circuito tal como está dibujado y da la
respuesta; aquí solo se compara. Tolerancia: 0,5 %, porque las soluciones redondean a tres o cuatro cifras.

Recuento: 16 apartados. 12 cuadran, 3 no (QP26 c y d1: la solución usa datos distintos de los del enunciado; con los suyos, cuadran) y 1 es
parcial (QT25 a: el anillo se escribe como cadena abierta). Fuera, sin contar: QT25 b-d (la oscilación del anillo no está en este modelo) y
QP25 P1 (paso con realimentación, sin transcribir en la maqueta)."""

from __future__ import annotations

from fractions import Fraction
from itertools import product

import pytest

from academic_core.application import cmos_circuit as C
from academic_core.domain.digital import redes_cmos as R

QT24 = ("entradas: D, N, E1, E0\nX = D'\nY = (X·(N + E1·E0))'\nA = Y' [C=5p]", dict(vdd="3.3", rsn="4k", rsp="12k", cox="100f", ln="1", lp="1", wn="2", wp="6"))
QT23 = ("entradas: A, B, C, D\nnA = A'\nX = ((nA + B)·C + D)'\nF = X' [WN=4 WP=8 C=20f]", dict(vdd="2", rsn="10k", rsp="20k", cox="10f", ln="0.1", lp="0.1", wn="1", wp="2"))
RE26 = ("entradas: A, B, S\nnA = A'\nnB = B'\nnS = S'\nF = ((nS + nB)·(S + nA))' [C=20f]", dict(vdd="1.5", rsn="2.5k", rsp="10k", cox="5f", ln="0.2", lp="0.2", wn="0.2", wp="0.8"))
QP26 = ("entradas: A, B\nnA = A'\nnB = B'\nF = N(nB·nA) P(nA·B) [C=20f]", dict(vdd="1.5", rsn="2.5k", rsp="10k", cox="5f", ln="0.2", lp="0.2", wn="0.2", wp="0.8"))
QP26_SOLUTION = (QP26[0].replace("C=20f", "C=10f"), QP26[1] | dict(rsn="0.25k", rsp="1k"))
QP24 = ("entradas: A, B, C\nX = N(A + B) P(B·A) [WP=2 WN=1]\nF = N(X + C) P(C·X) [WP=4 WN=2 C=10f]", dict(vdd="2", rsn="10k", rsp="20k", cox="5f", ln="0.1", lp="0.1", wn="1", wp="1"))
QT25 = ("V2 = V1'\nV3 = V2'\nV4 = V3'", dict(vdd="1.5", rsn="5k", rsp="15k", cox="50f", ln="0.2", lp="0.2", wn="0.5", wp="0.5"))


def _open(exam):
    w = C.read(exam[0])
    return w.circuit, C.values(exam[1], w.loads)


def _bits(c, text: str) -> dict[str, int]:
    return dict(zip(c.entradas, map(int, text)))


def _near(got, official: float) -> bool:
    return abs(float(got) - official) <= 0.005 * official


@pytest.mark.parametrize(("exam", "node", "official"), [
    pytest.param(QT24, "A", lambda D, N, E1, E0: (not D) and (N or (E1 and E0)), id="QT24 P1 a"),
    pytest.param(QT23, "F", lambda A, B, C, D: (((not A) or B) and C) or D, id="QT23 P3 a"),
    pytest.param(RE26, "F", lambda A, B, S: ((not S) and A) or (S and B), id="Reav. QP26 P2 a"),
])
def test_the_function(exam, node, official):
    c, _d = _open(exam)
    assert [r.valores[node] for r in R.tabla(c)] == [int(bool(official(*v))) for v in product((0, 1), repeat=len(c.entradas))]


def test_qp26_b_is_a_tri_state_buffer():
    """Oficial: F = A si B = 0 y alta impedancia si B = 1."""
    c, _d = _open(QP26)
    assert [r.valores["F"] for r in R.tabla(c)] == [0, "Z", 1, "Z"]


@pytest.mark.parametrize(("exam", "node", "before", "after", "official", "letters"), [
    pytest.param(QT24, "A", "0011", "0000", 12.4e-9, "(3/2)·R_P·C_Y + R_N·C_A", id="QT24 P1 b"),
    pytest.param(QT23, "F", "0100", "0110", 23e-12, "(3/2)·R_N·C_X + R_P,F·C_F", id="QT23 P3 c"),
    pytest.param(RE26, "F", "011", "010", 102.5e-12, "R_P·C_nS + 2·R_N·C_F", id="Reav. QP26 P2 c"),
])
def test_the_delay(exam, node, before, after, official, letters):
    c, d = _open(exam)
    t = R.retardo(c, d, _bits(c, before), _bits(c, after))
    assert _near(t.salto(node).hasta, official) and C.formula(c, t, node) == letters


def test_qt24_c_the_most_it_can_burn():
    c, d = _open(QT24)
    assert _near(R.peor_consumo(c, d, Fraction(100_000))[0], 7.187e-6)


@pytest.mark.parametrize(("exam", "sequence", "f", "official"), [
    pytest.param(QT23, ("0100", "0110"), 400_000_000, 51.2e-6, id="QT23 P3 d"),
    pytest.param(QP24, ("001", "111"), 100_000_000, 1.2e-6, id="QP24 Q3"),
])
def test_the_power(exam, sequence, f, official):
    c, d = _open(exam)
    assert _near(sum(g.potencia for g in R.consumo(c, d, [_bits(c, x) for x in sequence], Fraction(f))), official)


def test_qp24_q4_with_eight_transistors():
    """Oficial: F = A·B + C' con 8 transistores."""
    assert C.synthesize("F = A·B + C'")[2][0].transistors == 8


def _qp26(exam) -> list[tuple[float, float]]:
    """(motor, oficial) de los apartados c y d de QP26 P2."""
    c, d = _open(exam)
    worst = R.peor_retardo(c, d, "F")
    burnt = [sum(g.potencia for g in R.consumo(c, d, [_bits(c, x) for x in two], Fraction(200_000_000))) for two in (("00", "10"), ("01", "11"))]
    return list(zip(map(float, (worst[0][0], worst[1][0], *burnt)), (5.25e-12, 5.25e-12, 4.95e-6, 0.45e-6)))


def test_qp26_with_the_data_of_its_solution():
    assert all(_near(got, official) for got, official in _qp26(QP26_SOLUTION))


def test_qp26_as_written_does_not_match():
    """No cuadran con el enunciado (C_F = 20 fF, R_SP = 10 kΩ, R_SN = 2,5 kΩ): la solución usa 10 fF, 1 kΩ y 0,25 kΩ. El último apartado no depende de ellos."""
    assert [_near(got, official) for got, official in _qp26(QP26)] == [False, False, False, True]


def test_qt25_a_partial_the_ring_written_as_a_chain():
    c, d = _open(QT25)
    wp = R.dimensionar(c, d, "V2").wp
    assert wp == Fraction(3, 2)
    c, d = _open((QT25[0], QT25[1] | {"wp": str(float(wp))}))
    worst = R.peor_retardo(c, d, "V2")
    assert _near(worst[0][0], 40e-12) and _near(worst[1][0], 40e-12)
