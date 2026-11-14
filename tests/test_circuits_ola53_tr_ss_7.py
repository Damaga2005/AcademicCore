# SPDX-License-Identifier: MIT
"""Ola 53 (TR-SS-7, §6.6.2): «simplificar opcional: asociaciones serie/paralelo
(cada una otro paso)». Miller y la reflexión de impedancias **no** se hacen.

Oráculos:

- **Equivalencia**: los fasores de los nudos que quedan son los mismos con y
  sin simplificar (motor de alterna sobre los dos circuitos).
- **Fórmula**: la ganancia del emisor común es ``−gm·(RC ∥ (RL1 + RL2))``.
- **Valores**: cada R nueva vale ``a·b/(a+b)`` o ``a + b`` de las que asocia.
- **Correspondencia**: la R nueva procede de las dos que sustituye.
"""

from __future__ import annotations

from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import dibujo as B
from academic_core.domain.circuits.circuits.correspondencia import correspondencia
from academic_core.domain.circuits.units import parse_quantity as q
from tests.test_circuits_ola53_bjt_pequena_senal_opcionales import _ac, _gm_rpi


def ec_con_carga():
    c = Circuit("ec")
    c.add(Component("V1", "V", q("0 V"), {"+": "i", "-": "0"},
                    {"ac_mag": q("1 mV"), "ac_phase": D(0)}))
    c.add(Component("C1", "C", q("1 F"), {"1": "i", "2": "b"}))
    c.add(Component("V2", "V", q("12 V"), {"+": "vcc", "-": "0"}))
    c.add(Component("R1", "R", q("1 Mohm"), {"1": "vcc", "2": "b"}))     # IC ≈ 0,5 mA:
    c.add(Component("R2", "R", q("100 kohm"), {"1": "b", "2": "0"}))     # en activa
    c.add(Component("R3", "R", q("2.2 kohm"), {"1": "vcc", "2": "c"}))
    c.add(Component("R4", "R", q("3.3 kohm"), {"1": "c", "2": "m"}))     # carga en dos
    c.add(Component("R5", "R", q("6.7 kohm"), {"1": "m", "2": "0"}))     # trozos: serie
    c.add(Component("Q1", "Q", None, {"C": "c", "B": "b", "E": "0"},
                    {"polarity": "NPN", "Is": q("1e-14 A"), "Bf": q("100"), "Br": q("1"),
                     "Nf": q("1"), "Nr": q("1"), "Vt": q("25.85 mV")}))
    return c


def _val(circ, ref):
    return next(x for x in circ.components if x.ref == ref).value.value


def test_asocia_y_sigue_siendo_el_mismo_circuito():
    sin = B.transformacion(ec_con_carga(), "pequena_senal")
    con = B.transformacion(ec_con_carga(), "pequena_senal", simplificar=True)
    assert con.aplicable, con.motivo_no
    reglas = [s.regla for s in con.sustituciones if s.regla.startswith("TR-SS-7")]
    assert reglas.count("TR-SS-7-S") == 1 and reglas.count("TR-SS-7-P") == 2
    a, b = _ac(sin.circuito), _ac(con.circuito)
    assert "m" in a and "m" not in b                          # la serie quitó «m»
    for n in b:
        assert abs(a[n] - b[n]) <= 1e-12 * max(1e-12, abs(a[n])), n


def test_ganancia_contra_la_formula():
    con = B.transformacion(ec_con_carga(), "pequena_senal", simplificar=True)
    assert con.aplicable, con.motivo_no
    gm, _rpi, _ic = _gm_rpi(ec_con_carga())
    rl = 3300 + 6700
    av = _ac(con.circuito)["c"] / 1e-3
    assert av.real == pytest.approx(-gm * (2200 * rl / (2200 + rl)), rel=1e-9)


def test_los_valores_de_cada_asociacion():
    con = B.transformacion(ec_con_carga(), "pequena_senal", simplificar=True)
    por = {s.antes: s for s in con.sustituciones if s.regla.startswith("TR-SS-7")}
    serie = next(s for k, s in por.items() if "R4 + R5" in k)
    rs = serie.destinos[0]
    base = next(s for k, s in por.items() if "R1 ∥ R2" in k or "R2 ∥ R1" in k)
    rb = base.destinos[0]
    assert _val(con.circuito, rb) == D(10) ** 6 * D(10) ** 5 / D(1100000)
    carga = next(s for k, s in por.items() if rs in k)
    assert _val(con.circuito, carga.destinos[0]) == D(2200) * D(10000) / D(12200)


def test_el_paso_a_paso_y_la_correspondencia():
    ps = B.pasos(ec_con_carga(), "pequena_senal", simplificar=True)
    tr = B.transformacion(ec_con_carga(), "pequena_senal", simplificar=True)
    assert ps[-1].circuito.to_storage() == tr.circuito.to_storage()
    corr = correspondencia(ps)
    destinos_r1 = {f.destino for f in corr.desde("R1")}
    destinos_r2 = {f.destino for f in corr.desde("R2")}
    assert destinos_r1 == destinos_r2 and len(destinos_r1) == 1
    assert all(f.colectiva for f in corr.desde("R4"))


def test_conserva_un_nudo():
    con = B.transformacion(ec_con_carga(), "pequena_senal", simplificar=True, conserva=("m",))
    assert "m" in _ac(con.circuito)
    assert not any(s.regla == "TR-SS-7-S" for s in con.sustituciones)


def test_no_quita_un_nudo_de_un_dispositivo_ni_de_control():
    con = B.transformacion(ec_con_carga(), "pequena_senal", simplificar=True)
    nudos = _ac(con.circuito)
    assert {"b", "c"} <= set(nudos)                        # base y colector, del BJT


def test_sin_simplificar_todo_igual():
    a = B.transformacion(ec_con_carga(), "pequena_senal")
    assert a.aplicable, a.motivo_no                       # el circuito de prueba está en activa
    b = B.transformacion(ec_con_carga(), "pequena_senal", simplificar=False)
    assert a.circuito.to_storage() == b.circuito.to_storage()
    assert not any(s.regla.startswith("TR-SS-7") for s in a.sustituciones)


def test_con_ro_y_rbb_tambien_comprueba():
    con = B.transformacion(ec_con_carga(), "pequena_senal", simplificar=True,
                           va={"Q1": "60 V"}, rbb={"Q1": "100 ohm"})
    assert con.aplicable, con.motivo_no
    gm, rpi, ic = _gm_rpi(ec_con_carga())
    ro = 60 / ic
    carga = 2200 * 10000 / 12200
    av = _ac(con.circuito)["c"] / 1e-3
    assert av.real == pytest.approx(-gm * (carga * ro / (carga + ro)) * rpi / (rpi + 100), rel=1e-9)
