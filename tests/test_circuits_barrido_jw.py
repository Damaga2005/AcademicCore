# SPDX-License-Identifier: MIT
"""§4.12: el barrido de `|H(jω)|∠φ` sobre un grid de frecuencias (ola 15).

Reutiliza el contraste a `s = jω` de la ola 12: la misma `H(s)`, el mismo
`DecimalComplex` y el mismo π que el motor de CA, con **una sola** llamada al
motor para toda la lista (`ac.response.frequency_response`). Cada punto se
compara fasor a fasor; el barrido es `SOLVED` solo si **todos** coinciden. Lo que
no se cubra (frecuencia inválida, `H(s)` que no se forma) se declara.
"""

from __future__ import annotations

import os
from decimal import Decimal

import pytest

from academic_core.domain.engineering.ac.bode import log_frequencies
from academic_core.domain.engineering.circuit import Circuit, Component
from academic_core.domain.engineering.circuits import simbolico as sim
from academic_core.domain.engineering.units import parse_quantity as q


@pytest.fixture()
def core(tmp_path):
    os.environ["ACORE_DATA_DIR"] = str(tmp_path / "db")
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    return app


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


def _v(ref, valor, p, n):
    return Component(ref, "V", q(valor), {"+": p, "-": n})


def _dep(ref, tipo, valor, p, n, **params):
    return Component(ref, tipo, q(valor), {"+": p, "-": n}, params)


def _sims(circuit):
    return {c.ref: c.ref for c in circuit.components if c.value is not None}


def _divisor_rc():
    return _c(_v("V1", "1 V", "in", "0"), _r("R1", "2 kohm", "in", "out"),
              _cap("C1", "1 uF", "out", "0"))


GRID = ("1 Hz", 10, 3)          # 31 puntos de 1 Hz a 1 kHz


# --------------------------------------------------------------------------- #
# El barrido del divisor RC: la forma de una baja
# --------------------------------------------------------------------------- #

def test_el_barrido_rc_es_una_baja_y_coincide():
    r = sim.barrido_frecuencia(_divisor_rc(), "in", "out", "0",
                               log_frequencies("1 Hz", 10, 31), _sims(_divisor_rc()))
    assert r.estado == "SOLVED"
    assert len(r.puntos) == 31 and all(p.coincide for p in r.puntos)
    assert r.h_texto == "1/(s*C1)/(R1+1/(s*C1))"
    assert "los 31 puntos" in r.comprobacion
    # Banda de paso ~1 y banda atenuada <0,1: la baja no sube nunca.
    modulos = [Decimal(p.modulo) for p in r.puntos]
    assert modulos[0] > Decimal("0.99") and modulos[-1] < Decimal("0.1")
    assert modulos == sorted(modulos, reverse=True)


def test_el_barrido_de_un_punto_es_el_contraste_de_siempre():
    # Un solo punto por el barrido == el contraste de la ola 12, misma `|H|∠φ`.
    c = _divisor_rc()
    uno = sim.barrido_frecuencia(c, "in", "out", "0", ["1 kHz"], _sims(c))
    jw = sim.contraste_frecuencia(c, "in", "out", "0", "1 kHz", _sims(c))
    assert uno.estado == "SOLVED" and jw.estado == "SOLVED"
    assert f"{uno.puntos[0].modulo}∠{uno.puntos[0].fase} rad" == jw.valor


def test_el_barrido_acepta_un_divisor_sin_fuente():
    # Como el contraste: si la rama de entrada no tiene fuente, se añade una.
    c = _c(_r("R1", "2 kohm", "in", "out"), _l("L1", "10 mH", "out", "0"))
    r = sim.barrido_frecuencia(c, "in", "out", "0", log_frequencies("1 Hz", 10, 31),
                               _sims(c))
    assert r.estado == "SOLVED" and all(p.coincide for p in r.puntos)


def test_el_barrido_de_un_no_divisor_usa_el_mna():
    # Un puente con un condensador no se reduce serie/paralelo: lo resuelve el MNA
    # simbólico (ola 13) y se barre igual, contrastado con el motor de CA.
    c = _c(_v("V1", "1 V", "in", "0"), _r("R1", "2 kohm", "in", "x"),
           _r("R2", "3 kohm", "x", "out"), _r("R3", "4 kohm", "in", "y"),
           _r("R4", "5 kohm", "y", "out"), _r("R5", "6 kohm", "x", "y"),
           _cap("C1", "1 uF", "out", "0"))
    r = sim.barrido_frecuencia(c, "in", "out", "0", log_frequencies("10 Hz", 5, 21),
                               _sims(c))
    assert r.estado == "SOLVED" and len(r.puntos) == 21
    assert all(p.coincide for p in r.puntos)


def test_el_barrido_lleva_dependientes():
    # La VCVS fija v(out) = A·v(in): |H| es llana y vale A en todo el grid.
    c = _c(_v("V1", "1 V", "in", "0"), _r("R1", "1 kohm", "in", "out"),
           _dep("E1", "E", "5", "out", "0", cp="in", cn="0"))
    r = sim.barrido_frecuencia(c, "in", "out", "0", log_frequencies("1 Hz", 10, 31),
                               _sims(c))
    assert r.estado == "SOLVED" and all(p.coincide for p in r.puntos)
    assert {p.modulo for p in r.puntos} == {"5"}


# --------------------------------------------------------------------------- #
# Lo que no entra se declara
# --------------------------------------------------------------------------- #

def test_una_frecuencia_invalida_se_declara():
    c = _divisor_rc()
    r = sim.barrido_frecuencia(c, "in", "out", "0", ["1 kHz", "cero"], _sims(c))
    assert r.estado == "INVALID_INPUT" and not r.puntos
    r2 = sim.barrido_frecuencia(c, "in", "out", "0", ["-5 Hz"], _sims(c))
    assert r2.estado == "INVALID_INPUT"


def test_sin_frecuencias_se_declara():
    c = _divisor_rc()
    r = sim.barrido_frecuencia(c, "in", "out", "0", [], _sims(c))
    assert r.estado == "INVALID_INPUT" and not r.puntos


def test_lo_que_no_es_del_modulo_se_declara():
    # Un diodo deja `funcion_transferencia` sin `H(s)`: el estado se propaga.
    c = _c(_v("V1", "1 V", "in", "0"), _r("R1", "1 kohm", "in", "out"),
           _r("R2", "1 kohm", "out", "0"), Component("D1", "D", None, {"A": "out", "K": "0"}))
    r = sim.barrido_frecuencia(c, "in", "out", "0", ["1 kHz"], _sims(c))
    assert r.estado == "UNSUPPORTED" and not r.puntos


# --------------------------------------------------------------------------- #
# El servicio: el grid logarítmico lo arma él, el dominio no inventa puntos
# --------------------------------------------------------------------------- #

def test_el_servicio_barre_el_grid(core):
    core.engineering.create_project("P")
    c = _divisor_rc()
    core.engineering.save_circuit("P", c)
    v = core.engineering.barrido_frecuencia("P", "red", "in", "out", "0", "1 Hz", "10", "3")
    assert v.ok and len(v.puntos) == 31
    assert v.puntos[0][0] == "1 Hz" and v.puntos[-1][0] == "1000 Hz"
    assert all(ok for _f, _valor, ok in v.puntos)
    assert "∠" in v.puntos[0][1] and v.puntos[0][1].endswith("rad")


def test_el_servicio_declara_un_grid_imposible(core):
    core.engineering.create_project("P")
    core.engineering.save_circuit("P", _divisor_rc())
    v = core.engineering.barrido_frecuencia("P", "red", "in", "out", "0", "cero", "10", "3")
    assert v.estado == "INVALID_INPUT" and not v.puntos
