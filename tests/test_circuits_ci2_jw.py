# SPDX-License-Identifier: MIT
"""§4.12: el contraste de `H(s)` a `s = jω` con el motor de CA (tercer camino).

La `H(s)` simbólica del divisor (`Z2/(Z1+Z2)`) se evalúa en `s = jω` y se
compara, fasor a fasor, con el **MNA complejo** de `ac.response.frequency_response`.
`ω = 2πf` es irracional, así que la evaluación usa el **mismo** `DecimalComplex` y
**el mismo π** que el motor: la única diferencia posible es la del camino. Lo que
el motor no cubra (no divisor, frecuencia inválida) se declara, no se aproxima.
"""

from __future__ import annotations

from decimal import Decimal
from fractions import Fraction

import pytest

from academic_core.domain.engineering.circuit import Circuit, Component
from academic_core.domain.engineering.circuits import simbolico as sim
from academic_core.domain.engineering.math.decimal_complex import DecimalComplex
from academic_core.domain.engineering.math.trig import decimal_pi, make_context
from academic_core.domain.engineering.units import parse_quantity as q


def _c(*comps):
    c = Circuit("red")
    for comp in comps:
        c.add(comp)
    return c


def _r(ref, valor, a, b):
    return Component(ref, "R", q(valor), {"1": a, "2": b})


def _l(ref, valor, a, b):
    return Component(ref, "L", q(valor), {"1": a, "2": b})


def _cap(ref, valor, a, b):
    return Component(ref, "C", q(valor), {"1": a, "2": b})


def _sims(circuit):
    return {c.ref: c.ref for c in circuit.components if c.type.upper() in ("R", "L", "C")}


def _jω(circuito, entrada="in", salida="out", comun="0", f="1 kHz"):
    return sim.contraste_frecuencia(circuito, entrada, salida, comun, f, _sims(circuito))


def _divisor_rc():
    return _c(Component("V1", "V", q("1 V"), {"+": "in", "-": "0"}),
              _r("R1", "2 kohm", "in", "out"), _cap("C1", "1 uF", "out", "0"))


def _divisor_rl():
    return _c(_r("R1", "2 kohm", "in", "out"), _l("L1", "10 mH", "out", "0"))


def _divisor_rr():
    return _c(_r("R1", "2 kohm", "in", "out"), _r("R2", "3 kohm", "out", "0"))


# --------------------------------------------------------------------------- #
# El divisor: H(jω) coincide con el MNA complejo del motor
# --------------------------------------------------------------------------- #

def test_el_divisor_rc_coincide_a_jw():
    r = _jω(_divisor_rc())
    assert r.estado == "SOLVED"
    assert r.comprobacion.startswith("coincide con el motor de CA en s=jω")
    assert "∠" in r.valor and r.valor.endswith("rad")


def test_el_divisor_rl_coincide_a_jw():
    r = _jω(_divisor_rl())
    assert r.estado == "SOLVED"
    assert r.texto == "s*L1/(R1+s*L1)"
    assert r.comprobacion.startswith("coincide")


def test_el_divisor_resistivo_da_el_ganador_real():
    r = _jω(_divisor_rr())
    assert r.estado == "SOLVED"
    assert r.valor == "0.6∠0 rad"  # R2/(R1+R2) = 3000/5000, sin parte imaginaria


def test_la_expresion_es_la_del_servicio_no_se_recalcula():
    # la UI no recalcula: la cadena tiene que ser la del servicio
    r = _jω(_divisor_rc())
    assert r.texto == "1/(s*C1)/(R1+1/(s*C1))"
    assert r.expresion is not None and "s" in sim.simbolos_de(r.expresion)


def test_coincide_en_todo_el_barrido():
    c = _divisor_rc()
    for f in ("1 Hz", "50 Hz", "1 kHz", "100 kHz", "1 MHz"):
        r = _jω(c, f=f)
        assert r.estado == "SOLVED", (f, r.estado, r.comprobacion)


def test_dos_frecuencias_distintas_dan_fasores_distintos():
    c = _divisor_rc()
    assert _jω(c, f="100 Hz").valor != _jω(c, f="100 kHz").valor


def test_la_frecuencia_admite_una_quantity():
    r = sim.contraste_frecuencia(_divisor_rc(), "in", "out", "0", q("2 kHz"),
                                 _sims(_divisor_rc()))
    assert r.estado == "SOLVED"


def test_la_fuente_de_entrada_se_fuerza_a_1v():
    # una fuente nula no debe dejarnos sin cociente: se fuerza a 1 V (fase 0)
    c = _c(Component("V1", "V", q("0 V"), {"+": "in", "-": "0"}),
           _r("R1", "2 kohm", "in", "out"), _cap("C1", "1 uF", "out", "0"))
    assert _jω(c).estado == "SOLVED"


def test_el_sentido_de_la_fuente_no_cambia_el_cociente():
    c = _c(Component("V1", "V", q("1 V"), {"+": "0", "-": "in"}),
           _r("R1", "2 kohm", "in", "out"), _cap("C1", "1 uF", "out", "0"))
    assert _jω(c).estado == "SOLVED"


def test_con_los_pasos_del_divisor():
    r = _jω(_divisor_rc())
    assert any(p.regla == "excitación" for p in r.pasos)


# --------------------------------------------------------------------------- #
# Lo que no se cubre se declara
# --------------------------------------------------------------------------- #

@pytest.mark.parametrize("f", ["0 Hz", "-3 Hz", "2 V", 100.0, "", True])
def test_la_frecuencia_debe_ser_f_positiva_en_hz(f):
    r = _jω(_divisor_rc(), f=f)
    assert r.estado == "INVALID_INPUT"
    assert r.comprobacion.startswith("la frecuencia debe ser f > 0 en Hz")


def test_la_red_no_divisora_tambien_se_contrasta_a_jw():
    # Un tercer camino directo in→0 rompe la hipótesis del divisor: la resuelve
    # el MNA simbólico y a jω se contrasta con el motor de CA como cualquier otra.
    c = _c(_r("R1", "2 kohm", "in", "out"), _r("R2", "3 kohm", "out", "0"),
           _r("R3", "4 kohm", "in", "0"))
    r = _jω(c)
    assert r.estado == "SOLVED"
    assert r.comprobacion.startswith("coincide con el motor de CA")


def test_terminales_invalidos_no_se_comparan():
    c = _divisor_rc()
    assert sim.contraste_frecuencia(c, "in", "out", "out", "1 kHz",
                                    _sims(c)).estado == "INVALID_INPUT"


def test_dos_fuentes_en_la_rama_de_entrada_es_ambiguo():
    c = _c(Component("V1", "V", q("1 V"), {"+": "in", "-": "0"}),
           Component("V2", "V", q("2 V"), {"+": "in", "-": "0"}),
           _r("R1", "2 kohm", "in", "out"), _cap("C1", "1 uF", "out", "0"))
    # el excitador no puede ser dos fuentes a la vez: la copia se declara
    assert sim._excitado(c, "in", "0") == (None, None)


# --------------------------------------------------------------------------- #
# La evaluación en jω y la generalización de `evalua`
# --------------------------------------------------------------------------- #

def _omega(f_hz):
    ctx = make_context()
    return ctx.multiply(ctx.multiply(Decimal(2), decimal_pi()), Decimal(f_hz))


def test_la_evaluacion_en_jw_da_el_h_analitico():
    c = _divisor_rc()
    h = sim.funcion_transferencia(c, "in", "out", "0", _sims(c)).expresion
    s = DecimalComplex(Decimal(0), _omega(1000))
    val = sim.evalua(h, {"R1": Fraction(2000), "C1": Fraction(1, 10 ** 6), "s": s},
                     convierte=sim._sin_coaccion)
    # H(s) = 1/(1 + s·R·C) por el camino directo (R·C = 1/500)
    manual = DecimalComplex.one() / (DecimalComplex.one() + s * Fraction(1, 500))
    assert abs(val.re - manual.re) < Decimal("1e-30")
    assert abs(val.im - manual.im) < Decimal("1e-30")


def test_evalua_en_el_camino_real_sigue_dando_fraccion():
    s, r1 = sim.Valor("s"), sim.Valor("R1")
    expr = sim.Serie(r1, sim.Producto(s, sim.Valor("L1")))
    v = sim.evalua(expr, {"R1": Fraction(3), "L1": Fraction(5), "s": Fraction(2)})
    assert v == Fraction(13) and isinstance(v, Fraction)
