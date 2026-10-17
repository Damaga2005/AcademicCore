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


# -- SPICE, bloques, buses, lista de materiales y cableado -----------------------------

from academic_core.domain.engineering.circuit import BLOCK  # noqa: E402
from academic_core.domain.engineering.circuits.bloques import SubSheet, aplanar  # noqa: E402
from academic_core.domain.engineering.circuits.buses import revisa_buses  # noqa: E402
from academic_core.domain.engineering.circuits.salidas import bom, netlist_jerarquico  # noqa: E402
from academic_core.domain.engineering.circuits.spice import genera_spice, parse_spice  # noqa: E402


def _hoja(nombre, pines, *piezas):
    c = _circ(*piezas)
    return SubSheet(nombre, tuple((p, "l") for p in pines), c)


def _bloque(ref, hoja, pines):
    return Component(ref, BLOCK, None, dict(pines),
                     {"sheet": hoja, "pins": [[p, "l"] for p in pines]})


def test_spice_mega_no_es_mili():
    c = _circ(("R1", "R", "1 Mohm", "a", "0"))
    texto = genera_spice(c)
    assert "1megohm" in texto
    vuelta, _ = parse_spice(texto)
    assert vuelta.components[0].value.value * vuelta.components[0].value.unit.factor == 10 ** 6


def test_spice_valor_fuera_de_rango_se_rechaza_al_leer():
    _c, inf = parse_spice("t\nR1 a 0 1e9999999999\n.end\n")
    assert inf.ignoradas and "fuera de rango" in inf.ignoradas[0][1]


def test_spice_subcircuito_con_nudos_internos_por_instancia():
    c, _ = parse_spice("t\n.SUBCKT RC a b\nR1 a n 1k\nR2 n b 1k\n.ENDS\nX1 1 0 RC\nX2 2 0 RC\n"
                       "V1 1 0 1\nV2 2 0 1\n.end\n")
    redes = {n for x in c.components for n in x.pins.values()}
    assert {"X1_n", "X2_n"} <= redes and "n" not in redes


def test_spice_fuente_solo_transitoria_tiene_dc_cero():
    c, inf = parse_spice("t\nV1 in 0 SIN(0 1 1k)\nR1 in 0 1k\n.end\n")
    assert not inf.ignoradas and any(x.ref == "V1" for x in c.components)


def test_spice_modelos_en_cualquier_sitio_y_se_exportan():
    c, _ = parse_spice("t\nD1 a 0 DM\nQ1 c b 0 QN\nV1 a 0 1\n.MODEL DM D(IS=1e-14 N=1)\n"
                       ".MODEL QN NPN(BF=100)\n.end\n")
    texto = genera_spice(c)
    assert "D1 a 0 DM" in texto and ".MODEL DM D(IS=1e-14 N=1)" in texto
    assert ".MODEL QN NPN(BF=100)" in texto


def test_spice_avisa_si_el_titulo_parece_un_elemento():
    _c, inf = parse_spice("R1 a 0 1k\nR2 a 0 1k\n.end\n")
    assert any("título" in a for a in inf.avisos)


def test_aplanar_conserva_la_tierra_global():
    lib = {"S": _hoja("S", ["a"], ("R1", "R", "1 kohm", "a", "0"))}
    top = _circ(("R1", "R", "1 kohm", "in", "x"))
    top.add(_bloque("X1", "S", {"a": "x"}))
    plano = aplanar(top, lib)
    assert sorted(tuple(x.pins.values()) for x in plano.components) == [("in", "x"), ("x", "0")]


def test_netlist_jerarquico_rechaza_ciclos():
    a = Circuit("A")
    a.add(_bloque("X1", "B", {"p": "p"}))
    b = Circuit("B")
    b.add(_bloque("X1", "A", {"p": "p"}))
    lib = {"A": SubSheet("A", (("p", "l"),), a), "B": SubSheet("B", (("p", "l"),), b)}
    top = Circuit("t")
    top.add(_bloque("X1", "A", {"p": "n"}))
    with pytest.raises(EntradaInvalida, match="ciclo"):
        netlist_jerarquico(top, lib)


def test_bus_enorme_no_cuelga_y_resume_los_huecos():
    import time
    t0 = time.time()
    (cod, _ref, motivo), = revisa_buses(["A[0]", "A[100000000]"])
    assert cod == "SCHEMATIC_BUS_GAP" and "más" in motivo and len(motivo) < 400
    assert time.time() - t0 < 2


def test_bom_agrupa_el_mismo_valor_con_distinto_prefijo():
    c = _circ(("R1", "R", "1000 ohm", "a", "b"), ("R2", "R", "1 kohm", "b", "0"))
    filas = bom(c)
    assert len(filas) == 1 and filas[0].referencias == ("R1", "R2")


@pytest.mark.parametrize("piezas", [
    [("R1", "R", "1 kohm", "A", "B"), ("R2", "R", "1 kohm", "A", "B"),
     ("R3", "R", "1 kohm", "A", "B")],
    [("R1", "R", "1 kohm", "N0", "N1"), ("R2", "R", "1 kohm", "N0", "N1"),
     ("R3", "R", "1 kohm", "N0", "N1"), ("R4", "R", "1 kohm", "N0", "0"),
     ("R5", "R", "1 kohm", "N1", "0"), ("R6", "R", "1 kohm", "N0", "0"),
     ("R7", "R", "1 kohm", "N0", "N1"), ("R8", "R", "1 kohm", "0", "N0")],
])
def test_cableado_automatico_cuadra_con_el_netlist(piezas):
    from academic_core.application.schematic import comprueba_cableado
    assert comprueba_cableado(_circ(*piezas)) == []
