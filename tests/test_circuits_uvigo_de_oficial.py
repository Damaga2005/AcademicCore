# SPDX-License-Identifier: MIT
# datos: local-only (§19.1, D17): transcripción de examen; no se distribuye
"""UVIGO_DE (Universidade de Vigo, Dispositivos Electrónicos I) contra soluciones oficiales (regla 11).

Fecha: 2026-12-10. Antes de esta fecha el catálogo daba UVIGO-DE-01, 03 y 04 como «coincide» sin
ninguna prueba con su id, y UVIGO-DE-02 como «no soportado».

- UVIGO-DE-01: `08_DE_uvigo_D00_5.pdf`, pág. 1, ej. 51 (dic. 2000).
  - El circuito es la red `redes/UVIGO-DE-01.net` con el NMOS del enunciado: VTH = 3,4 V y K = 20 mA/V².
  - Convención documentada en el catálogo y en §9.0 de `CIRCUITS_LAB.md`: el motor escribe
    `ID = (Kp/2)(VGS − Vt)²`, así que `K` entra como `Kp = 40 mA/V²`. Es la misma ecuación con otro nombre.
  - Oficial: ID = 57,29519 mA. Tolerancia relativa 1e-4 (6 cifras).
- UVIGO-DE-03: `10_DE_uvigo_D00_4.pdf`, ej. 41.
  - P-JFET con Idss = 27 mA y |VP| = 6 V. La fuente se transcribe con V(vdd) = −15 V, como resuelve la solución.
  - Oficial: VDS = −4,50353 V. Tolerancia relativa 1e-4.
- UVIGO-DE-04: `11_DE_uvigo_J00_4.pdf`, ej. 41.
  - Oficial: VA = −2,35 V; I(R) = −5 mA (sentido A → masa).
  - Tolerancia 1e-9: datos exactos y solución exacta.
- UVIGO-DE-02: `09_DE_uvigo_S06_4.pdf`, ej. 41 (sep. 2006).
  - Serie R1-D1-J1 con la puerta al surtidor, resuelta con `calc_jfet_fuente_corriente`. El test solo
    transcribe los datos: R1, Vγ, Rf, Idss, |VP|, VDSmax y las potencias máximas.
  - Oficial: I = 16 mA, UEmin = 23,6035 V, UEmax = 39,9035 V. Tolerancia relativa 1e-5 (6 cifras).
  - Antes era «no soportado».
- UVIGO-DE-05: excluido (ejemplo simbólico, sin cifras); no entra aquí.
"""

from __future__ import annotations

from decimal import Decimal

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits.calc_dispositivos_fisica import calc_jfet_fuente_corriente
from academic_core.domain.circuits.circuits.spice import parse_spice
from academic_core.domain.circuits.mna.analysis import KP_DIM, LAMBDA_DIM, _unit1
from academic_core.domain.circuits.mna.nonlinear import solve_nonlinear_dc
from academic_core.domain.circuits.units import Quantity, parse_unit


def _q(v, u):
    if u == "A/V^2":
        return Quantity(Decimal(v), _unit1(KP_DIM))
    if u == "1/V":
        return Quantity(Decimal(v), _unit1(LAMBDA_DIM))
    return Quantity(Decimal(v), parse_unit(u))


def _red(texto: str, modelos: dict) -> Circuit:
    """La red transcrita con los parámetros del enunciado puestos en cada pieza no lineal."""
    c, _ = parse_spice(texto)
    nuevo = Circuit(c.name)
    for comp in c.components:
        pr = modelos.get(comp.ref.upper())
        nuevo.add(Component(comp.ref, comp.type, comp.value, dict(comp.pins),
                            pr if pr is not None else dict(comp.parameters), dict(comp.metadata)))
    return nuevo


def _jfet(pol, idss, vp):
    return {"polarity": pol, "Idss": _q(idss, "A"), "Vp": _q(vp, "V"), "Lambda": _q("0", "1/V")}


RED01 = "\n".join(["* UVIGO-DE-01", "M1 d g s s M", "R1 vdc d 180ohm", "R2 s 0 150ohm", "R3 d g 2200ohm",
                   "V1 vdc 0 24V", ".end"])
MOD01 = {"M1": {"polarity": "NMOS", "Kp": _q("0.040", "A/V^2"), "Vto": _q("3.4", "V"),
                "Lambda": _q("0", "1/V"), "Phi": _q("0.6", "V"), "Gamma": _q("0", "1")}}
RED03 = "\n".join(["* UVIGO-DE-03", "J1 vdd g s J", "R1 vdd g 220kohm", "R2 g 0 120kohm", "R3 s 0 22kohm",
                   "V1 0 vdd 15V", ".end"])
MOD03 = {"J1": _jfet("PCHAN", "0.027", "6")}
RED04 = "\n".join(["* UVIGO-DE-04", "J1 vdd1 a a J", "J2 vdd2 a a J", "R1 a 0 470ohm", "V1 vdd1 0 10V",
                   "V2 0 vdd2 10V", ".end"])
MOD04 = {"J1": _jfet("NCHAN", "0.003", "6"), "J2": _jfet("PCHAN", "0.008", "5")}


def _op(red, mod):
    sol = solve_nonlinear_dc(_red(red, mod))
    assert sol.status.name == "CONVERGED", sol.status
    v = {nv.node: float(nv.voltage.to_base()) for nv in sol.node_voltages}
    i = {b.ref: float(b.current.to_base()) for b in sol.branch_currents}
    return v, i


def _ue02():
    return calc_jfet_fuente_corriente("16 mA", "3.7 V", "1.2 kohm", vgamma="0.7 V", rf="220 mohm",
                                      vds_max="23 V", p_max="320 mW", p_r_max="500 mW", p_d_max="145 mW")


def test_uvigo_de_01_id():
    _v, i = _op(RED01, MOD01)
    assert i["M1:D"] == pytest.approx(57.29519e-3, rel=1e-4)


def test_uvigo_de_03_vds():
    # VDS lo da el informe de dispositivos del motor (`sim_op.dispositivos`), sin restar en el test
    from academic_core.domain.circuits.circuits.sim_op import dispositivos
    c = _red(RED03, MOD03)
    sol = solve_nonlinear_dc(c)
    assert sol.status.name == "CONVERGED"
    v = {nv.node: nv.voltage.to_base() for nv in sol.node_voltages}
    assert float(dispositivos(c, v)["J1"]["Vds"]) == pytest.approx(-4.50353, rel=1e-4)


def test_uvigo_de_04_va_e_ir():
    v, i = _op(RED04, MOD04)
    assert v["a"] == pytest.approx(-2.35, rel=1e-9)
    assert i["R1"] == pytest.approx(-5e-3, rel=1e-9)


@pytest.mark.parametrize("magnitud, oficial", [("I", 16e-3), ("UE_min", 23.6035), ("UE_max", 39.9035)])
def test_uvigo_de_02_rango(magnitud, oficial):
    r = _ue02()
    assert r.sello.veredicto == "verificado"
    assert float(r.valor[magnitud]) == pytest.approx(oficial, rel=1e-5)


def test_uvigo_de_02_limita_la_potencia_no_vdsmax():
    # la solución oficial razona que con VDSmax daría 42,9035 V pero la potencia limita a 20 V
    r = _ue02()
    assert r.valor["limita"] == "P_J,max"
    sin_p = calc_jfet_fuente_corriente("16 mA", "3.7 V", "1.2 kohm", vgamma="0.7 V", rf="220 mohm",
                                       vds_max="23 V")
    assert sin_p.sello.ok  # CI-8 (§11 gate evidencia): segundo camino de CI-CALC-jfet-fuente-corriente
    assert float(sin_p.valor["UE_max"]) == pytest.approx(42.9035, rel=1e-5)
