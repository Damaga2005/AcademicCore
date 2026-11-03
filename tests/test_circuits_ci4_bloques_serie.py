# SPDX-License-Identifier: MIT
"""CI-4 §7.2 «Jerarquía»: los cuatro bloques de serie, contrastados con oráculos aparte.

Cada bloque se coloca como `X`, se aplana y se resuelve con el motor. El
resultado se compara con un cálculo **hecho en la prueba**, no con el código
que se prueba:

* Sallen-Key: DC `Vout = Vin` y `H(jω)` contra la fórmula cerrada
  `1/(1 − ω²R1R2C1C2 + jωC2(R1+R2))` (también con parámetros de instancia).
* Espejo: `Iout/Iref = β/(β+2)` (dos NPN iguales, misma VBE, sin Early).
* Par diferencial: simetría exacta con entradas iguales y el signo de la
  ganancia con una entrada diferencial de 1 mV.
* Emisor común: el punto Q contra una bisección escalar propia sobre el
  equivalente Thévenin de la base (Ebers-Moll directo).

El contraste con ngspice está en `test_circuits_ci4_bloques_serie_ngspice.py`.
Qué **no** se prueba: pequeña señal y respuesta en frecuencia de la etapa EC
y del par (dependen de CI-9, no de este bloque), ni piezas comerciales.
"""

from __future__ import annotations

import cmath
import math
from decimal import Decimal

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import bloques as B
from academic_core.domain.circuits.circuits import bloques_serie as BS
from academic_core.domain.circuits.circuits import parametros as P
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.spice_modelos import VT_TNOM
from academic_core.domain.circuits.mna.nonlinear import solve_nonlinear_dc
from academic_core.domain.circuits.units import parse_quantity as q

VT = float(VT_TNOM)
IS = 1e-14
BETA = 100.0


def _x(ref, hoja, nets):
    return Component(ref, "X", None, dict(nets),
                     {"sheet": hoja.name, "pins": [[p, l] for p, l in hoja.pins]})


def _dc(plano):
    """Equivalente DC exacto: cada condensador es un circuito abierto (no hay bobinas)."""
    out = Circuit(plano.name)
    for x in plano.components:
        assert x.type != "L"
        if x.type != "C":
            out.add(x)
    return out


def _sol(c, lib):
    r = solve_nonlinear_dc(_dc(B.aplanar(c, lib)))
    assert r.status.name == "CONVERGED", r.status
    v = {nv.node: float(nv.voltage.to_base()) for nv in r.node_voltages}
    i = {b.ref: float(b.current.to_base()) for b in r.branch_currents}
    return v, i


# ------------------------------------------------------------- forma ----

@pytest.mark.parametrize("nombre", sorted(BS.SERIE))
def test_cada_bloque_es_una_hoja_valida_y_dice_su_procedencia(nombre):
    h = BS.hoja_serie(nombre)
    assert "modelo docente" in h.notas
    # la hoja sobrevive a `circuits/1` (forma de la biblioteca guardada)
    vuelta = B.SubSheet.desde_entrada(h.entrada())
    assert vuelta.circuito.parametros == h.circuito.parametros
    # todo valor con expresión se recalcula a lo mismo
    assert P.reevalua(h.circuito).to_storage() == h.circuito.to_storage()
    fila = next(f for f in BS.catalogo_serie() if f["nombre"] == nombre)
    assert fila["pines"] == [p for p, _ in h.pins]


def test_bloque_desconocido():
    with pytest.raises(EntradaInvalida, match="no hay bloque de serie"):
        BS.hoja_serie("ota")


def test_anadir_no_pisa_una_hoja_del_alumno():
    lib, nombre = BS.anade_a_biblioteca({}, "espejo_corriente")
    assert nombre == "espejo_corriente"
    lib2, nombre2 = BS.anade_a_biblioteca(lib, "espejo_corriente")
    assert nombre2 == "espejo_corriente" and lib2.keys() == lib.keys()     # la misma: se reutiliza
    suya = B.SubSheet("espejo_corriente", (("ref", "l"), ("out", "r")), Circuit("x"))
    lib3, nombre3 = BS.anade_a_biblioteca({"espejo_corriente": suya}, "espejo_corriente")
    assert nombre3 == "espejo_corriente_2" and lib3["espejo_corriente"] is suya


# ------------------------------------------------------------- Sallen-Key ----

def _sk(params=None):
    h = BS.hoja_serie("sallen_key_pb")
    c = Circuit("sk")
    c.add(Component("V1", "V", q("2 V"), {"+": "in", "-": "0"}, {"ac": True}))
    c.add(_x("X1", h, {"in": "in", "out": "out"}))
    if params:
        c = P.fija_parametros_instancia(c, "X1", params, h)
    return c, {h.name: h}


def test_sallen_key_dc_es_ganancia_unidad():
    c, lib = _sk()
    tensiones, _ = _sol(c, lib)
    assert abs(tensiones["out"] - 2.0) < 1e-12


@pytest.mark.parametrize("params, valores", [
    (None, (10e3, 10e3, 22e-9, 10e-9)),
    ({"r1": "22k", "c2": "4n7"}, (22e3, 10e3, 22e-9, 4.7e-9)),
])
def test_sallen_key_hjw_contra_formula_cerrada(params, valores):
    from academic_core.domain.circuits.ac.response import (
        ResponseDefinition, frequency_response, voltage_between,
    )
    c, lib = _sk(params)
    plano = B.aplanar(c, lib)
    r1, r2, c1, c2 = valores
    freqs = ["100 Hz", "1 kHz", "2 kHz", "10 kHz"]
    sweep = frequency_response(plano, ResponseDefinition(
        "transfer", (voltage_between("in", "0"), voltage_between("out", "0"), "V1")), freqs)
    for f, p in zip((100, 1e3, 2e3, 1e4), sweep.points):
        w = 2 * math.pi * f
        h = 1 / complex(1 - w * w * r1 * r2 * c1 * c2, w * c2 * (r1 + r2))
        got = complex(float(p.value.value.re), float(p.value.value.im))
        assert abs(got - h) <= 1e-9 * abs(h), (f, got, h)
        assert abs(cmath.phase(got) - cmath.phase(h)) < 1e-9


# ------------------------------------------------------------- espejo ----

def test_espejo_copia_la_corriente_con_beta_entre_beta_mas_dos():
    h = BS.hoja_serie("espejo_corriente")
    c = Circuit("m")
    c.add(Component("V1", "V", q("12 V"), {"+": "vcc", "-": "0"}))
    c.add(Component("R1", "R", q("11.3 kohm"), {"1": "vcc", "2": "r"}))
    c.add(Component("V2", "V", q("5 V"), {"+": "o", "-": "0"}))
    c.add(_x("X1", h, {"ref": "r", "out": "o"}))
    v, _ = _sol(c, {h.name: h})
    i_ref = (12 - v["r"]) / 11.3e3
    plano = solve_nonlinear_dc(_dc(B.aplanar(c, {h.name: h})))
    # la corriente que entra al colector de la copia (la que no es la de diodo)
    i_out = max(float(b.current.to_base()) for b in plano.branch_currents
                if b.ref.endswith(":C") and not b.ref.startswith("Q1"))
    assert abs(i_out / i_ref - BETA / (BETA + 2)) < 1e-9


# ------------------------------------------------------------- par diferencial ----

def _par(vd):
    h = BS.hoja_serie("par_diferencial")
    c = Circuit("dp")
    c.add(Component("V1", "V", q("12 V"), {"+": "vcc", "-": "0"}))
    c.add(Component("V2", "V", q("12 V"), {"+": "0", "-": "vee"}))
    c.add(Component("V3", "V", q(f"{vd} V"), {"+": "p", "-": "0"}))
    c.add(_x("X1", h, {"inp": "p", "inn": "0", "vcc": "vcc", "vee": "vee",
                       "outp": "op", "outn": "on"}))
    return _sol(c, {h.name: h})[0]


def test_par_simetrico_con_entradas_iguales():
    v = _par("0")
    assert abs(v["op"] - v["on"]) < 1e-15
    # cola: I = (Ve − Vee)/REE y cada colector α·I/2, con α = β/(β+1)
    ve = next(x for n, x in v.items() if n.endswith("_e"))
    i_cola = (ve + 12) / 10e3
    ic = (12 - v["on"]) / 10e3
    assert abs(ic - BETA / (BETA + 1) * i_cola / 2) < 1e-12


def test_par_signo_de_la_ganancia_diferencial():
    v = _par("0.001")
    assert v["on"] < v["op"]            # sube inp → Q1 conduce más → baja su colector (outn)


# ------------------------------------------------------------- emisor común ----

def _q_ec_bisection():
    """Punto Q por un camino propio: Thévenin de la base y bisección en VBE."""
    rb1, rb2, re, vcc = 47e3, 10e3, 1e3, 12.0
    vth, rth = vcc * rb2 / (rb1 + rb2), rb1 * rb2 / (rb1 + rb2)

    def f(vbe):
        ic = IS * (math.exp(vbe / VT) - 1)
        ib = ic / BETA
        return vth - ib * rth - vbe - (ic + ib) * re

    lo, hi = 0.3, 0.9
    for _ in range(200):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if f(mid) > 0 else (lo, mid)
    return IS * (math.exp(lo / VT) - 1)


def test_emisor_comun_punto_q_contra_biseccion():
    h = BS.hoja_serie("etapa_ec")
    c = Circuit("ec")
    c.add(Component("V1", "V", q("12 V"), {"+": "vcc", "-": "0"}))
    c.add(Component("V2", "V", q("0 V"), {"+": "i", "-": "0"}))
    c.add(_x("X1", h, {"in": "i", "vcc": "vcc", "out": "o"}))
    v, _ = _sol(c, {h.name: h})
    ic = (12 - v["o"]) / 4.7e3
    esperado = _q_ec_bisection()
    # Ebers-Moll con VBC < 0 añade términos de Is ≈ 1e-14 A: despreciables aquí
    assert abs(ic - esperado) <= 1e-6 * esperado
    assert v["o"] - next(x for n, x in v.items() if n.endswith("_e")) > 0.3   # en activa


def test_emisor_comun_con_parametros_de_instancia():
    h = BS.hoja_serie("etapa_ec")
    c = Circuit("ec")
    c.add(Component("V1", "V", q("12 V"), {"+": "vcc", "-": "0"}))
    c.add(Component("V2", "V", q("0 V"), {"+": "i", "-": "0"}))
    c.add(_x("X1", h, {"in": "i", "vcc": "vcc", "out": "o"}))
    c = P.fija_parametros_instancia(c, "X1", {"rc": "2k2"}, h)
    v, _ = _sol(c, {h.name: h})
    ic = (12 - v["o"]) / 2.2e3
    assert abs(ic - _q_ec_bisection()) <= 1e-6 * ic     # rc no cambia Ic (en activa, sin Early)
    plano = B.aplanar(c, {h.name: h})
    assert Decimal("2200") in {x.value.to_base() for x in plano.components if x.type == "R"}
