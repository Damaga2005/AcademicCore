# SPDX-License-Identifier: MIT
"""CI-3 ola 4: el modo `s` (M6) — el circuito transformado en `s` real, dibujado.

En `s` real toda impedancia es una resistencia (`s·L`, `1/(s·C)`), así que el
transformado se vuelve **resistivo** y se dibuja con sus valores exactos: es el
**mismo** circuito que resuelve el segundo camino de §4.8/§4.12
(`laplace_circuito.circuito_en_s`), y ahí se comprueba. La vista **simbólica**
(`s·L` como etiqueta del símbolo) pide el grafo de valores simbólicos de §6.4 y
aquí se **declara** en vez de dibujar algo que no es.
"""

from __future__ import annotations

from decimal import Decimal as D
from fractions import Fraction

import pytest

from academic_core.domain.engineering.circuit import Circuit, Component
from academic_core.domain.engineering.circuits import dibujo as B
from academic_core.domain.engineering.circuits.contrato import EntradaInvalida
from academic_core.domain.engineering.circuits.laplace_circuito import (
    circuito_en_s,
)
from academic_core.domain.engineering.units import parse_quantity as q


def c_(ref, tipo, valor, pines, params=None):
    return Component(ref, tipo, q(valor) if valor else None, pines, params or {})


def rc():
    c = Circuit("rc")
    c.add(c_("V1", "V", "12 V", {"+": "a", "-": "0"}))
    c.add(c_("R1", "R", "1 kohm", {"1": "a", "2": "o"}))
    c.add(c_("C1", "C", "1 uF", {"1": "o", "2": "0"}))
    return c


def rl():
    c = Circuit("rl")
    c.add(c_("V1", "V", "12 V", {"+": "a", "-": "0"}))
    c.add(c_("R1", "R", "100 ohm", {"1": "a", "2": "o"}))
    c.add(c_("L1", "L", "10 mH", {"1": "o", "2": "0"}))
    return c


def divisor():
    c = Circuit("div")
    c.add(c_("V1", "V", "12 V", {"+": "a", "-": "0"}))
    c.add(c_("R1", "R", "1 kohm", {"1": "a", "2": "o"}))
    c.add(c_("R2", "R", "1 kohm", {"1": "o", "2": "0"}))
    return c


def con_diodo():
    c = Circuit("d")
    c.add(c_("V1", "V", "5 V", {"+": "a", "-": "0"}))
    c.add(c_("R1", "R", "1 kohm", {"1": "a", "2": "b"}))
    c.add(Component("D1", "D", None, {"A": "b", "K": "0"},
                    {"Is": q("1e-14 A"), "n": q("1"), "Vt": q("25.85 mV")}))
    return c


def _r_con(t, pines):
    return [x for x in t.circuito.components
            if x.type.upper() == "R" and x.pins == pines]


def _i_con(t, pines):
    return [x for x in t.circuito.components
            if x.type.upper() == "I" and x.pins == pines]


# ---------------------------------------------------------------------------
# El transformado, con valores
# ---------------------------------------------------------------------------

def test_laplace_es_resistivo_con_las_impedancias_exactas():
    t = B.a_laplace(rc(), "8")
    assert t.aplicable, t.motivo_no
    assert not any(x.type.upper() in ("L", "C") for x in t.circuito.components)
    # R1 se conserva tal cual; el C1 pasa a 1/(s·C) = 1/(8·1µ) = 125 kΩ
    assert any(x.ref == "R1" for x in t.circuito.components)
    z = _r_con(t, {"1": "o", "2": "0"})
    assert len(z) == 1 and z[0].value.to_base() == D(125000)
    assert any("1/(s·C)" in ln for ln in t.lineas())


def test_laplace_la_bobina_es_s_por_l():
    t = B.a_laplace(rl(), "8")
    assert t.aplicable, t.motivo_no
    z = _r_con(t, {"1": "o", "2": "0"})
    # s·L = 8 · 10 mH = 0.08 Ω
    assert len(z) == 1 and z[0].value.to_base() == D("0.08")
    assert any("s·L" in ln for ln in t.lineas())


def test_laplace_la_fuente_dc_entra_como_escalon():
    t = B.a_laplace(rc(), "8")
    v1 = next(x for x in t.circuito.components if x.ref == "V1")
    assert v1.value.to_base() == D(3) / D(2)          # V₀/s = 12/8 = 1.5
    assert any("escalón" in ln for ln in t.lineas())
    # sin el convenio de escalón, la fuente se queda como estaba
    t2 = B.a_laplace(rc(), "8", escalon=False)
    v1b = next(x for x in t2.circuito.components if x.ref == "V1")
    assert v1b.value.to_base() == D(12)


# ---------------------------------------------------------------------------
# La condición inicial es una fuente
# ---------------------------------------------------------------------------

def test_laplace_la_condicion_inicial_del_condensador_es_una_fuente():
    t = B.a_laplace(rc(), "8", condiciones={"C1": "3 V"})
    fuentes = _i_con(t, {"+": "o", "-": "0"})
    # C·v(0⁻) = 1 µF · 3 V = 3 µA (en el modelo Norton del transformado)
    assert len(fuentes) == 1 and fuentes[0].value.to_base() == D("0.000003")
    assert any("c.i. como fuente" in ln for ln in t.lineas())


def test_laplace_la_condicion_inicial_de_la_bobina_es_una_fuente():
    t = B.a_laplace(rl(), "8", condiciones={"L1": "2 A"})
    fuentes = _i_con(t, {"+": "o", "-": "0"})
    # −i(0⁻)/s = −2/8 = −0.25 A
    assert len(fuentes) == 1 and fuentes[0].value.to_base() == D("-0.25")


def test_laplace_sin_condicion_no_hay_fuente_de_estado():
    t = B.a_laplace(rc(), "8")
    assert not any(x.type.upper() == "I" for x in t.circuito.components)


def test_laplace_lee_la_condicion_con_o_sin_unidad():
    unidades = B.a_laplace(rl(), "8", condiciones={"L1": "2 A"})
    numeros = B.a_laplace(rl(), "8", condiciones={"L1": 2})
    milesimas = B.a_laplace(rl(), "8", condiciones={"L1": "2000 mA"})
    assert unidades.circuito.to_storage() == numeros.circuito.to_storage()
    assert milesimas.circuito.to_storage() == unidades.circuito.to_storage()


def test_laplace_ignora_la_condicion_de_un_elemento_que_no_existe():
    t = B.a_laplace(rc(), "8", condiciones={"C9": "3 V"})
    assert not any(x.type.upper() == "I" for x in t.circuito.components)


def test_laplace_rechaza_un_float_en_la_condicion():
    with pytest.raises(EntradaInvalida):
        B.a_laplace(rc(), "8", condiciones={"C1": 0.5})


def test_laplace_rechaza_una_condicion_de_otra_dimension():
    # un condensador espera una tensión: «2 mA» se rechaza, no se aproxima
    with pytest.raises(EntradaInvalida):
        B.a_laplace(rc(), "8", condiciones={"C1": "2 mA"})


# ---------------------------------------------------------------------------
# Es el transformado CERTIFICADO de §4.12, no una copia
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("circuito, condiciones", [
    (rc(), {}),
    (rc(), {"C1": "3 V"}),
    (rl(), {"L1": "2 A"}),
    (divisor(), {}),
])
def test_laplace_es_el_transformado_certificado_de_ci2(circuito, condiciones):
    t = B.a_laplace(circuito, "8", condiciones=condiciones)
    iniciales = {k.upper(): Fraction(v.split()[0]) for k, v in condiciones.items()}
    chk = circuito_en_s(circuito, Fraction(8), iniciales)
    assert t.circuito.to_storage() == chk.to_storage()


def test_laplace_sin_dinamica_conserva_las_resistencias():
    t = B.a_laplace(divisor(), "4")
    assert t.aplicable
    assert {x.ref for x in t.circuito.components if x.type == "R"} == {"R1", "R2"}
    assert not any(x.type.upper() == "I" for x in t.circuito.components)
    v1 = next(x for x in t.circuito.components if x.ref == "V1")
    assert v1.value.to_base() == D(3)                 # 12/4


# ---------------------------------------------------------------------------
# Paso a paso y declaraciones
# ---------------------------------------------------------------------------

def test_laplace_los_pasos_terminan_en_el_certificado():
    p = B.pasos(rc(), "laplace", s="8", condiciones={"C1": "3 V"})
    tr = B.transformacion(rc(), "laplace", s="8", condiciones={"C1": "3 V"})
    assert [x.indice for x in p] == list(range(len(p)))
    assert p[0].sustitucion is None
    assert p[-1].circuito.to_storage() == tr.circuito.to_storage()
    c1 = next(x for x in p
              if x.sustitucion is not None and x.sustitucion.ref == "C1")
    # la regla fina de la tabla §6.6.5, no la familia del modo
    assert c1.sustitucion.regla == "TR-S-1" and c1.regla == "TR-S-1"
    assert c1.destinos                                # declara las refs nuevas


def test_laplace_es_un_modo_con_leyenda_y_regla():
    assert "laplace" in B.MODOS and "laplace" in B.LEYENDAS
    t = B.a_laplace(rc(), "8")
    assert t.modo == "laplace" and t.leyenda


def test_laplace_declara_los_tipos_que_no_cubre():
    t = B.a_laplace(con_diodo(), "8")
    assert not t.aplicable
    assert "D" in t.motivo_no and "R, L, C" in t.motivo_no


@pytest.mark.parametrize("s", ["0", "-1", "0.0"])
def test_laplace_necesita_un_s_real_positivo(s):
    with pytest.raises(EntradaInvalida):
        B.a_laplace(rc(), s)


def test_laplace_con_s_no_numerica_se_rechaza():
    with pytest.raises(EntradaInvalida):
        B.a_laplace(rc(), "abc")
