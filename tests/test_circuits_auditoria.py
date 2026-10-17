"""Auditoría 2026-10-17 del laboratorio de circuitos: errores hallados contra un MNA
independiente."""

from __future__ import annotations

from fractions import Fraction

import pytest

from academic_core.domain.engineering.circuit import Circuit, Component
from academic_core.domain.engineering.circuits import fasores as F
from academic_core.domain.engineering.circuits import solver as S
from academic_core.domain.engineering.circuits.contrato import EntradaInvalida
from academic_core.domain.engineering.units import parse_quantity as q


def _circ(*piezas) -> Circuit:
    c = Circuit("c")
    for ref, tipo, valor, a, b in piezas:
        pins = {"1": a, "2": b} if tipo in "RLC" else {"+": a, "-": b}
        c.add(Component(ref, tipo, q(valor), pins))
    return c


@pytest.mark.parametrize("metodo", [None, "SERIE_PARALELO", "NODAL", "MNA"])
@pytest.mark.parametrize("r1_pins, esperado", [
    (("n", "0"), Fraction(-2)),       # R «al revés» respecto de la fuente
    (("0", "n"), Fraction(-2)),
])
def test_fuente_de_corriente_con_mas_a_tierra_y_una_sola_r(metodo, r1_pins, esperado):
    # la corriente sale por «+» (tierra) y vuelve por «−» (n): V(n) = −I·R. El método
    # serie-paralelo daba 4 V y el segundo camino lo rechazaba: un circuito válido
    # acababa en error
    c = _circ(("I1", "I", "2 mA", "0", "n"), ("R1", "R", "1 kohm", *r1_pins))
    r = S.resolver_dc(c) if metodo is None else S.resolver_dc(c, metodo=metodo)
    assert r.solucion.tensiones["n"] == esperado


def test_resistencia_nula_se_rechaza_con_un_error_claro():
    c = _circ(("V1", "V", "5 V", "in", "0"), ("R1", "R", "1 kohm", "in", "a"),
              ("R2", "R", "0 ohm", "a", "0"))
    with pytest.raises(EntradaInvalida, match="R2"):
        S.resolver_dc(c)       # antes: ZeroDivisionError en el método nodal


def test_fasores_de_un_circuito_solo_resistivo():
    # sin L ni C el camino EXACT sí resuelve y la comparación leía un atributo que no
    # existe (AttributeError: «voltage»)
    c = _circ(("V1", "V", "10 V", "in", "0"), ("R1", "R", "1 kohm", "in", "out"),
              ("R2", "R", "3 kohm", "out", "0"))
    r = F.solve_fasorial(c, "50 Hz")
    modulo, fase = r.tensiones["out"]
    assert abs(float(modulo) - 7.5) < 1e-12 and fase == 0
    assert r.sello.veredicto == "verificado" and r.sello.metodo_2 == "EXACT"


