# SPDX-License-Identifier: MIT
"""CI-5 núcleo + CI-0 formato: SPICE de subconjunto y `circuits/1`.

El oráculo real (Circuito 2.cir/.out de CCE) solo corre donde exista el
fichero (licencia local, no viaja al repo): si falta, se salta y se dice.
Todo lo demás corre en cualquier máquina.
"""

from __future__ import annotations

import pathlib
from fractions import Fraction

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import schematic as SCH
from academic_core.domain.circuits.circuits import spice as SP
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.solver import resolver_dc
from academic_core.domain.circuits.units import parse_quantity as q

CIRCUITO2 = pathlib.Path(
    r"C:\Users\dmart\OneDrive\Ingenieria Electronica de Telecomunicaciones"
    r"\1.º\1.º Cuatrimestre\CCE\PSPICE\Circuito 2.cir")
CIRCUITO2_OUT = CIRCUITO2.with_suffix(".out")


def test_circuito2_oraculo_pspice():
    if not CIRCUITO2.exists():
        pytest.skip("fichero local CCE/PSPICE no disponible aquí")
    c, inf = SP.parse_spice(CIRCUITO2.read_text(encoding="utf-8",
                                                errors="replace"))
    assert not inf.ignoradas, inf.ignoradas
    assert inf.renombrados.get("VHELP", "").startswith("V")
    res = resolver_dc(c)
    assert res.sello.ok
    espera = {"1": -4.25, "2": 10.0, "3": 7.05923877, "4": 11.17771630,
              "5": 11.17701040, "6": 13.53032530, "7": 10.88364020,
              "10": 0.0}
    for nudo, ref in espera.items():
        assert abs(float(res.solucion.tensiones[nudo]) - ref) < 1e-4, nudo
    corrientes = {k: float(v) for k, v in res.solucion.corrientes.items()}
    assert abs(corrientes["V1"] - -5.322e-3) < 1e-6
    assert abs(corrientes["V9200"] - 3.530e-3) < 1e-6


def test_sufijos_spice():
    c, _inf = SP.parse_spice("* t\nR1 a b 4K7\nR2 a b 2MEG2\n"
                             "R3 a b 2M2\nC1 a b 10u\nV1 a b DC 5\n.end\n")
    vals = {x.ref: x.value.to_base() for x in c.components}
    from decimal import Decimal
    assert vals["R1"] == Decimal(4700)
    assert vals["R2"] == Decimal("2200000")
    # en SPICE la M sola es mili (2M2 = 2.2 mΩ); mega es MEG
    assert vals["R3"] == Decimal("0.0022")
    assert vals["C1"] == Decimal("0.00001")


def test_include_siempre_rechazado():
    _c, inf = SP.parse_spice("* t\n.INCLUDE otro.cir\nR1 a b 1k\n.end\n")
    assert any("seguridad" in m for _l, m in inf.ignoradas)


def test_k_se_trae_como_equivalente_con_motivo():
    # CI-5 cierre: K entra (B.6) como fuga + magnetizante + T ideal; antes se
    # rechazaba. La equivalencia se prueba en test_circuits_ci5_cierre.py.
    c, inf = SP.parse_spice("* t\nL1 a b 1m\nL2 b 0 1m\nK1 L1 L2 0.9\n.end\n")
    assert not inf.ignoradas
    assert any("equivalente exacto" in a for a in inf.avisos)
    assert any(x.type == "T" for x in c.components)


def test_subckt_expande():
    txt = ("* t\n.SUBCKT DIV a b\nR1 a m 1k\nR2 m b 1k\n.ENDS\n"
           "X1 n1 0 DIV\nV1 n1 0 DC 10\n.end\n")
    c, inf = SP.parse_spice(txt)
    refs = sorted(x.ref for x in c.components)
    assert any(r.startswith("R91") for r in refs)
    assert any("expandido" in a for a in inf.avisos)


def test_ida_y_vuelta():
    c = Circuit("ida")
    c.add(Component("V1", "V", q("12 V"), {"+": "n1", "-": "0"}))
    c.add(Component("R1", "R", q("2 kohm"), {"1": "n1", "2": "n2"}))
    c.add(Component("R2", "R", q("4 kohm"), {"1": "n2", "2": "0"}))
    c2, inf = SP.parse_spice(SP.genera_spice(c))
    assert not inf.ignoradas
    assert {x.ref for x in c2.components} == {"V1", "R1", "R2"}
    r = resolver_dc(c2)
    assert r.solucion.tensiones["n2"] == Fraction(8)


def test_signo_i_ida_y_vuelta():
    c = Circuit("sg")
    c.add(Component("I1", "I", q("5 mA"), {"+": "n1", "-": "0"}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "n1", "2": "0"}))
    txt = SP.genera_spice(c)
    assert "DC -5mA" in txt  # canónico entrega: SPICE lo niega
    c2, _inf = SP.parse_spice(txt)
    r = resolver_dc(c2)
    assert r.solucion.tensiones["n1"] == Fraction(5)


def test_esquema_ida_y_vuelta():
    c = Circuit("esq")
    c.add(Component("V1", "V", q("12 V"), {"+": "n1", "-": "0"}))
    c.add(Component("R1", "R", q("2 kohm"), {"1": "n1", "2": "0"}))
    doc = SCH.SchematicDoc.from_circuit(c, "divisor")
    assert not doc.valida()
    doc2 = SCH.SchematicDoc.from_json(doc.to_json())
    assert doc2.digest_funcional() == doc.digest_funcional()
    c3 = doc2.to_circuit()
    assert {x.ref for x in c3.components} == {"V1", "R1"}


def test_digest_dibujo_separa_funcional():
    c = Circuit("d")
    c.add(Component("R1", "R", q("1 kohm"), {"1": "a", "2": "b"}))
    a = SCH.SchematicDoc.from_circuit(c, pos={"R1": [0, 0]})
    b = SCH.SchematicDoc.from_circuit(c, pos={"R1": [99, 99]})
    assert a.digest_funcional() == b.digest_funcional()
    assert a.digest_dibujo() != b.digest_dibujo()


def test_formato_rechaza_schema_mayor_y_fin_linea():
    c = Circuit("e")
    c.add(Component("R1", "R", q("1 kohm"), {"1": "a", "2": "b"}))
    doc = SCH.SchematicDoc.from_circuit(c)
    txt = doc.to_json().replace('"schema": 1', '"schema": 99')
    with pytest.raises(EntradaInvalida):
        SCH.SchematicDoc.from_json(txt)
    CRLF = doc.to_json().replace("\n", "\r\n")
    assert SCH.SchematicDoc.from_json(CRLF).digest_funcional() == \
        doc.digest_funcional()


def test_valor_roto_dice_como():
    doc = SCH.SchematicDoc()
    from academic_core.domain.circuits.circuits.schematic import (
        EsquemaEntry,
    )
    doc.componentes.append(EsquemaEntry("R1", "R", ["a", "b"], "cuatro",
                                        "ohm"))
    assert any("4k7" in f or "R1" in f for f in doc.valida())
