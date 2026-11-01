# SPDX-License-Identifier: MIT
"""CI-5 núcleo + CI-0 formato: SPICE de subconjunto y `circuits/1`.

El oráculo real (Circuito 2.cir/.out de CCE, salida de PSpice Lite) está en
`tests/fixtures/cce_pspice/` desde el 2026-10-31 (antes solo existía en el
OneDrive del usuario y la prueba se saltaba aquí). Todo corre en cualquier
máquina.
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

DATOS = pathlib.Path(__file__).parent / "fixtures" / "cce_pspice"
CIRCUITO2 = DATOS / "Circuito 2.cir"
CIRCUITO2_OUT = DATOS / "Circuito 2.out"


def _lee_out_pspice(texto: str) -> tuple[dict, dict, dict]:
    """Nudos, corrientes de fuentes V y las líneas de G/H de un `.out` de PSpice."""
    import re
    bias = texto.split("SMALL SIGNAL BIAS SOLUTION", 1)[1].split("TOTAL POWER", 1)[0]
    nudos = {n: float(v) for n, v in re.findall(r"\(\s*(\w+)\)\s*([-+0-9.E]+)", bias)}
    fuentes = {n: float(v) for n, v in
               re.findall(r"^\s+(V\w*)\s+([-+0-9.E]+)\s*$", bias.split("CURRENT", 1)[1], re.M)}
    op = texto.split("OPERATING POINT INFORMATION", 1)[1]
    controladas = {}
    for bloque in re.split(r"\*{4} ", op)[1:]:
        filas = [ln.split() for ln in bloque.splitlines() if ln.strip()]
        nombres = next((f[1:] for f in filas if f[0] == "NAME"), [])
        for f in filas:
            if f[0] in ("V-SOURCE", "I-SOURCE"):
                for nombre, v in zip(nombres, f[1:]):
                    controladas.setdefault(nombre, {})[f[0]] = float(v)
    return nudos, fuentes, controladas


def _circuito2():
    c, inf = SP.parse_spice(CIRCUITO2.read_text(encoding="utf-8", errors="replace"))
    return c, inf, resolver_dc(c)


def test_el_out_de_pspice_se_lee_entero():
    nudos, fuentes, ctrl = _lee_out_pspice(CIRCUITO2_OUT.read_text(encoding="utf-8"))
    assert set(nudos) == {"1", "2", "3", "4", "5", "6", "7", "10"}
    assert fuentes == {"V1": -5.322e-3, "VHELP": 3.530e-3}
    assert ctrl == {"G1": {"I-SOURCE": 2.941e-3},
                    "H1": {"V-SOURCE": 7.059e-4, "I-SOURCE": -2.353e-3}}


def test_circuito2_oraculo_pspice():
    """Nudos (8 cifras de PSpice), corrientes de V y el .OP de G1/H1, leídos del `.out`."""
    nudos, fuentes, ctrl = _lee_out_pspice(CIRCUITO2_OUT.read_text(encoding="utf-8"))
    c, inf, res = _circuito2()
    assert not inf.ignoradas, inf.ignoradas
    assert inf.renombrados.get("VHELP", "").startswith("V")
    assert res.sello.ok
    for nudo, ref in nudos.items():
        # PSpice imprime 8 decimales y resuelve con su RELTOL: 1e-7 V cubre ambas cosas
        assert abs(float(res.solucion.tensiones[nudo]) - ref) < 1e-7, nudo
    corrientes = {k: float(v) for k, v in res.solucion.corrientes.items()}
    vhelp = inf.renombrados["VHELP"]
    # PSpice da 4 cifras en estas corrientes: se compara a media unidad de la última
    assert abs(corrientes["V1"] - fuentes["V1"]) <= 0.5e-6
    assert abs(corrientes[vhelp] - fuentes["VHELP"]) <= 0.5e-6
    assert abs(corrientes["G1"] - ctrl["G1"]["I-SOURCE"]) <= 0.5e-6
    assert abs(corrientes["H1"] - ctrl["H1"]["I-SOURCE"]) <= 0.5e-6
    v_h1 = float(res.solucion.tensiones["4"] - res.solucion.tensiones["5"])
    assert abs(v_h1 - ctrl["H1"]["V-SOURCE"]) <= 0.5e-7


#: PSPICE.pdf (informe de la práctica 1.2 de CCE del usuario), p. 1, §1.2.1:
#: (V en V, |I| en mA, P absorbida). En el informe la columna dice «mW», pero
#: R2 y H1 vienen con «µ» (86,480764 µW y −1,6612612 µW): se leen en vatios con
#: su prefijo, que es lo que cuadra con V·I.
INFORME_TELLEGEN = {
    "R1": ("2.6466851", "2.6466851", "7.0049420e-3"),
    "R2": ("0.2940761", "0.2940761", "86.480764e-6"),
    "R3": ("2.3533149", "2.3533149", "5.5380910e-3"),
    "R4": ("4.11847753", "2.059238765", "8.4809287e-3"),
    "R5": ("7.05923877", "3.529619385", "24.916426e-3"),
    "R6": ("2.94076123", "1.470380615", "4.3240383e-3"),
    "R7": ("14.24999997", "3.85135134324", "54.881757e-3"),
    "R8": ("4.24999997", "1.14864864054", "4.8817567e-3"),
    "H1": ("0.0007059", "2.3533149", "-1.6612612e-6"),
    "G1": ("10.8836402", "2.9407612", "32.006187e-3"),
    "I1": ("17.78032527", "5.0000000", "-88.901626e-3"),
    "V1": ("10.00000000", "5.3217320", "-53.217320e-3"),
}


def _absorbidas_circuito2() -> dict:
    """V, |I| y P absorbida de cada elemento, con el convenio de SPICE y las
    tensiones del motor (la corriente de H se toma del motor: no hay otra)."""
    c, inf, res = _circuito2()
    v = {k: float(x) for k, x in res.solucion.tensiones.items()}
    i_motor = {k: float(x) for k, x in res.solucion.corrientes.items()}
    out = {}
    for x in c.components:
        if x.metadata.get("spice_serie_de"):
            continue
        ref, t = x.ref.upper(), x.type.upper()
        if t == "R":
            a, b = v[x.pins["1"]], v[x.pins["2"]]
            r = float(x.value.to_base())
            out[ref] = (abs(a - b), abs(a - b) / r, (a - b) ** 2 / r)
        elif t in ("V", "H"):
            u = v[x.pins["+"]] - v[x.pins["-"]]
            i = i_motor[ref]                         # de + a − por dentro (SPICE)
            out[ref] = (abs(u), abs(i), u * i)
        elif t == "I":                               # SPICE: I1 1 6 5m, de 1 a 6 por dentro
            i = -float(x.value.to_base())            # el canónico guarda −valor SPICE
            u = v[x.pins["+"]] - v[x.pins["-"]]
            out[ref] = (abs(u), abs(i), u * i)
        elif t == "G":                               # G1 7 0 4 7 0.01
            gm = -float(x.value.to_base())
            i = gm * (v[x.parameters["cp"]] - v[x.parameters["cn"]])
            u = v[x.pins["+"]] - v[x.pins["-"]]
            out[ref] = (abs(u), abs(i), u * i)
    return out


@pytest.mark.parametrize("ref", sorted(INFORME_TELLEGEN))
def test_circuito2_tabla_de_tellegen_del_informe(ref):
    calc = _absorbidas_circuito2()[ref]
    tension, corriente_ma, potencia = (float(s) for s in INFORME_TELLEGEN[ref])
    # el informe copia PSpice con 7–8 cifras significativas
    assert abs(calc[0] - tension) <= 1e-7 * max(1.0, tension) + 1e-7, (ref, calc[0])
    assert abs(calc[1] * 1e3 - corriente_ma) <= 1e-6 * max(1.0, corriente_ma), (ref, calc[1])
    assert abs(calc[2] - potencia) <= 2e-7 * abs(potencia) + 1e-9, (ref, calc[2])


def test_circuito2_tellegen_suma_cero():
    p = _absorbidas_circuito2()
    vhelp = _circuito2()[1].renombrados["VHELP"].upper()
    assert set(p) - {vhelp} == set(INFORME_TELLEGEN)   # los 12 del informe
    assert p[vhelp][2] == 0                          # VHELP es 0 V: no absorbe nada
    assert abs(sum(x[2] for x in p.values())) < 1e-15
    assert abs(sum(float(s[2]) for s in INFORME_TELLEGEN.values())) < 1e-8   # y el informe también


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
