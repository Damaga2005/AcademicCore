# SPDX-License-Identifier: MIT
"""§4.11/§4.12: el MNA simbólico con fuentes **dependientes** (ola 14).

Las cuatro fuentes lineales controladas —**E** (VCVS), **G** (VCCS), **H** (CCVS)
y **F** (CCCS)— y el op-amp ideal **O** entran en el MNA simbólico: la ganancia
puede ser un **símbolo** (p. ej. la `Av0` de un op-amp de ganancia finita, que es
una VCVS) y el control se copia del motor (`cp`/`cn` o `control_ref`). El segundo
camino —Thévenin para `Z`, el MNA exacto para `H`, el motor de CA para `jω`— y lo
que queda fuera (control circular, diodos, transformadores) se declara.
"""

from __future__ import annotations

import os
from fractions import Fraction

import pytest

from academic_core.domain.engineering.circuit import Circuit, Component
from academic_core.domain.engineering.circuits import (
    mna_simbolico as mna,
    simbolico as sim,
)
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


def _v(ref, valor, p, n):
    return Component(ref, "V", q(valor), {"+": p, "-": n})


def _r(ref, valor, a, b):
    return Component(ref, "R", q(valor), {"1": a, "2": b})


def _cap(ref, valor, a, b):
    return Component(ref, "C", q(valor), {"1": a, "2": b})


def _dep(ref, tipo, valor, p, n, **params):
    return Component(ref, tipo, q(valor) if valor is not None else None,
                     {"+": p, "-": n}, params)


def _opamp(ref, p, m, o):
    return Component(ref, "O", None, {"+": p, "-": m, "o": o})


def _sims(circuit):
    return {c.ref: c.ref for c in circuit.components if c.value is not None}


# --------------------------------------------------------------------------- #
# La VCVS (E) y el op-amp ideal (O)
# --------------------------------------------------------------------------- #

def test_la_vcvs_da_la_ganancia_como_razon():
    # v(out) = A·v(in), con R1 entre in y out. La fuente fija v(out): H = A.
    c = _c(_v("V1", "1 V", "in", "0"), _r("R1", "1 kohm", "in", "out"),
           _dep("E1", "E", "5", "out", "0", cp="in", cn="0"))
    r = sim.funcion_transferencia(c, "in", "out", "0", {"R1": "R1", "E1": "A"})
    assert r.estado == "SOLVED"
    assert r.texto == "A"
    assert r.comprobacion.startswith("coincide con el motor exacto")


def test_el_opamp_inversor_da_menos_r2_sobre_r1():
    # Op-amp ideal (nullor): H = -R2/R1, el resultado de siempre, ahora simbólico.
    c = _c(_v("V1", "1 V", "in", "0"), _r("R1", "1 kohm", "in", "m"),
           _r("R2", "10 kohm", "m", "out"), _opamp("O1", "0", "m", "out"))
    r = sim.funcion_transferencia(c, "in", "out", "0", {"R1": "R1", "R2": "R2"})
    assert r.estado == "SOLVED"
    assert r.texto == "-R2/R1"
    assert r.comprobacion.startswith("coincide con el motor exacto")


# --------------------------------------------------------------------------- #
# Las cuatro controladas: VCCS, CCCS, CCVS
# --------------------------------------------------------------------------- #

def test_la_vccs_es_una_admitancia_negativa():
    # R1 en paralelo con una VCCS J = gm·v(a,b): Y = 1/R1 - gm.
    c = _c(_r("R1", "1 kohm", "a", "b"),
           _dep("G1", "G", "0.5 mS", "a", "b", cp="a", cn="b"))
    z = sim.equivalente_simbolico(c, "a", "b", {"R1": "R1", "G1": "gm"})
    assert z.estado == "SOLVED"
    assert z.texto == "-R1/(R1*gm-1)"
    assert z.comprobacion.startswith("coincide con el motor exacto")
    assert z.valor == "2000 Ω"          # 1 kΩ // (-1/gm) con gm = 0.5 mS


def test_la_cccs_da_la_corriente_ampliada():
    # F1 copia la corriente de V1 (×β) e inyecta en out: H = -R3·β/(R1+R2).
    c = _c(_v("V1", "1 V", "in", "0"), _r("R1", "2 kohm", "in", "x"),
           _r("R2", "3 kohm", "x", "0"), _r("R3", "4 kohm", "out", "0"),
           _dep("F1", "F", "2", "out", "0", control_ref="V1"))
    r = sim.funcion_transferencia(c, "in", "out", "0",
                                  {"R1": "R1", "R2": "R2", "R3": "R3", "F1": "beta"})
    assert r.estado == "SOLVED"
    assert r.texto == "-R3*beta/(R1+R2)"
    assert r.comprobacion.startswith("coincide con el motor exacto")


def test_la_ccvs_da_la_transresistencia():
    # H1 fija v(out) = rm·I(V1): H = -rm/(R1+R2).
    c = _c(_v("V1", "1 V", "in", "0"), _r("R1", "2 kohm", "in", "x"),
           _r("R2", "3 kohm", "x", "0"), _r("R3", "4 kohm", "out", "0"),
           _dep("H1", "H", "1000 ohm", "out", "0", control_ref="V1"))
    r = sim.funcion_transferencia(c, "in", "out", "0",
                                  {"R1": "R1", "R2": "R2", "R3": "R3", "H1": "rm"})
    assert r.estado == "SOLVED"
    assert r.texto == "-rm/(R1+R2)"
    assert r.comprobacion.startswith("coincide con el motor exacto")


# --------------------------------------------------------------------------- #
# La ganancia numérica y el contraste a jω
# --------------------------------------------------------------------------- #

def test_la_ganancia_numerica_tambien_entra():
    # Sin símbolos, la razón se reduce a un número: 1 kΩ // (-1/gm) = 2 kΩ.
    c = _c(_r("R1", "1 kohm", "a", "b"),
           _dep("G1", "G", "0.5 mS", "a", "b", cp="a", cn="b"))
    z = sim.equivalente_simbolico(c, "a", "b", {})
    assert z.estado == "SOLVED"
    assert z.texto == "2000"            # denominador constante: se divide exacto
    assert z.valor == "2000 Ω"


def test_el_contraste_a_jw_con_dependientes():
    c = _c(_v("V1", "1 V", "in", "0"), _r("R1", "1 kohm", "in", "out"),
           _cap("C1", "1 uF", "out", "0"), _dep("E1", "E", "10", "out", "0",
                                                cp="in", cn="0"))
    r = sim.contraste_frecuencia(c, "in", "out", "0", "1 kHz",
                                 {"R1": "R1", "C1": "C1", "E1": "A"})
    assert r.estado == "SOLVED"
    assert r.valor == "10∠0 rad"        # la fuente fija v(out) = 10·v(in)
    assert r.comprobacion.startswith("coincide con el motor de CA")


# --------------------------------------------------------------------------- #
# Lo que no entra se declara
# --------------------------------------------------------------------------- #

def test_el_control_circular_se_declara():
    # F1 y F2 se controlan mutuamente: la sustitución no puede representarlo.
    c = _c(_r("R1", "1 kohm", "a", "0"),
           _dep("F1", "F", "2", "a", "0", control_ref="F2"),
           _dep("F2", "F", "3", "a", "0", control_ref="F1"))
    assert mna.equivalente_mna(c, "a", "0", {"R1": "R1"}) is None
    assert sim.equivalente_simbolico(c, "a", "0", {"R1": "R1"}).estado == "UNSUPPORTED"


def test_una_dependiente_sin_control_no_inventa_nada():
    # A una VCVS le falta el par cp/cn: fuera de alcance, no se aproxima.
    c = _c(_r("R1", "1 kohm", "a", "b"), Component("E1", "E", q("5"), {"+": "a", "-": "b"}))
    assert mna.equivalente_mna(c, "a", "b", {"R1": "R1"}) is None


def test_una_ganancia_sin_valor_queda_fuera():
    c = _c(_r("R1", "1 kohm", "a", "b"),
           Component("G1", "G", None, {"+": "a", "-": "b"}, {"cp": "a", "cn": "b"}))
    assert mna.equivalente_mna(c, "a", "b", {"R1": "R1"}) is None


def test_una_ganancia_fraccionaria_se_suma_bien():
    # F con β = 1/4 y un par de resistencias: la razón exacta, sin float.
    c = _c(_v("V1", "1 V", "in", "0"), _r("R1", "1 kohm", "in", "x"),
           _r("R2", "1 kohm", "x", "0"), _r("R3", "1 kohm", "out", "0"),
           _dep("F1", "F", "0.25", "out", "0", control_ref="V1"))
    r = sim.funcion_transferencia(c, "in", "out", "0", {})
    assert r.estado == "SOLVED"
    assert r.texto == "-1/8"            # -R3·β/(R1+R2) = -1000·(1/4)/2000
    assert Fraction(-1, 8) == sim.evalua(r.expresion, {})


# --------------------------------------------------------------------------- #
# El servicio lo sirve sin tocar la UI (solo viaja el texto)
# --------------------------------------------------------------------------- #

def test_el_servicio_resuelve_un_amplificador(core):
    core.engineering.create_project("P")
    amp = _c(_v("V1", "1 V", "in", "0"), _r("R1", "1 kohm", "in", "m"),
             _r("R2", "10 kohm", "m", "out"), _opamp("O1", "0", "m", "out"))
    core.engineering.save_circuit("P", amp)
    v = core.engineering.funcion_transferencia("P", "red", "in", "out", "0")
    assert v.ok and v.texto == "-R2/R1"
    assert any(p.startswith("MNA simbólico") for p in v.pasos)
