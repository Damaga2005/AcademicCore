# SPDX-License-Identifier: MIT
# datos: local-only (§19.1, D17): transcripción de examen; no se distribuye
"""MIT OCW 6.012 quiz 2 de otono 2005 (``q2_fall05.pdf`` y ``q2_soln.pdf``; huella en docs/labs/CIRCUITS_OCW_FUENTES_MANIFIESTO.md): P3 (escalado de
rd y Cd de un diodo) y P4 (energia y potencia de conmutacion del inversor CMOS) resueltos por el MOTOR y comparados con lo impreso (regla 11).

Revision 2026-11-29 (regla «el motor resuelve el examen, la prueba solo comprueba»): la version anterior (y su gemela de
``test_circuits_mit_ocw_6012_pdf2_motor.py``, retirada) inventaba un diodo fisico (W' = 1,4142 um, D = 10 cm2/s), escalaba las salidas del motor
con cocientes calculados en la prueba y escribia la integral de la energia. Ahora: P3 con ``calc_escalado_diodo`` (el enunciado da solo
rd = 25 ohm y Cd = 40 pF y pide el efecto de duplicar area, dopado o espesor a igual corriente o tension; supuestos de la solucion y del
motor: diodo ideal muy asimetrico de base corta) y P4 con ``calc_inversor_energia`` (CL = 0,1 pF, VDD = 5 V, 100 MHz).
Tolerancias: 1 % en P3 (cifras exactas: 12,5, 25, 50...); P4(a) 4 % (1,25e-12 J impreso redondeado a 1,3e-12).
"""
from __future__ import annotations

import pytest

from academic_core.domain.circuits.circuits import dispositivos_ext as X
from academic_core.domain.circuits.circuits.inversor_mos import calc_inversor_energia

CATALOGO = {
    "P3 (a)-(f) escalado de rd y Cd": ("25/40; 12,5/80; 25/40; 50/20; 25/160; 50/80", "motor: calc_escalado_diodo"),
    "P4 energia y potencia de conmutacion": ("E = 1,3e-12 J; 0,25 mW a 100 MHz", "motor: calc_inversor_energia"),
}


@pytest.mark.parametrize("ap,cambio,a_igual,rd_of,cd_of", [
    ("3a", "area", "corriente", 25.0, 40.0), ("3b", "area", "tension", 12.5, 80.0),
    ("3c", "dopado", "corriente", 25.0, 40.0), ("3d", "dopado", "tension", 50.0, 20.0),
    ("3e", "espesor", "corriente", 25.0, 160.0), ("3f", "espesor", "tension", 50.0, 80.0),
])
def test_p3_escalado_del_diodo(ap, cambio, a_igual, rd_of, cd_of):
    r = X.calc_escalado_diodo("25 ohm", "40 pF", cambio, "2", a_igual)
    assert r.sello.veredicto == "verificado", r.sello
    assert float(r.valor["rd"]) == pytest.approx(rd_of, rel=0.01)              # oficial rd (ohm)
    assert float(r.valor["Cd"]) * 1e12 == pytest.approx(cd_of, rel=0.01)       # oficial Cd (pF)


def test_p4_inversor_cmos_energia_y_potencia():
    r = calc_inversor_energia("0.1 pF", "5 V", "100 MHz")
    assert r.sello.veredicto == "verificado"
    assert float(r.valor["E_almacenada"]) == pytest.approx(1.3e-12, rel=0.04)  # (4a) impreso 1,3e-12 J
    assert float(r.valor["P"]) * 1e3 == pytest.approx(0.25, rel=1e-9)          # (4b) impreso 0,25 mW


def test_regresion_integrar_con_denominador_1e13():
    """HALLAZGO ARREGLADO: antes devolvia 2,5e-12 con sello verificado (tolerancia absoluta en la comprobacion). Ver tests/test_mathlab_escala_pequena.py."""
    import academic_core.domain.circuits.mathlab as ML
    r = ML.calcular(ML.Peticion("integrar", {"expr": "x/10000000000000", "var": "x", "a": "0", "b": "5"}))
    assert float(r.aproximado.real) == pytest.approx(1.25e-12, rel=1e-9)


def test_catalogo_cuenta_honestamente():
    assert all(v[1].startswith("motor") for v in CATALOGO.values()) and len(CATALOGO) == 2
