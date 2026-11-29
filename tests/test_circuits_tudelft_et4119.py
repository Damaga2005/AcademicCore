# SPDX-License-Identifier: MIT
# datos: local-only (§19.1, D17): transcripción de examen; no se distribuye
"""TU Delft OCW, ET4119 Electronic Power Conversion (2009/2010): homework 2, problema 1 (boost en DCM, Prius).

Fuente: https://ocw.tudelft.nl/course-exercises/electronic-power-conversion-exercises/ (CC BY-NC-SA 4.0; la plataforma
anuncia su retirada a finales de 2026: conservar la copia local, no versionada, en
``Downloads/Circuits_Lab_Ejercicios/tudelft/2._DC-DC_converters__with_solutions_.pdf``).

Alcance y limites (AGENTS.md):
- Probado: HW2 P1.1 (L critica), P1.2 (ciclos de trabajo en DCM), P1.3 (condensador por balance de carga).
- NO probado: HW2 P2 (puente completo: el motor no tiene esa topologia; solo se comprueba la aritmetica D = 0,7),
  HW1 (rectificador monofasico con Ls y trifasico: sin calculadora equivalente en el motor; THD 0,311 solo aritmetica),
  HW3 (inversores, sin solucion publicada), y los examenes ET4252/ET8017 (analogico, no examinados).
- Oraculo propio: formulas del boost en DCM resueltas con sympy; el motor es ``calc_dcdc`` (simulacion + formula).
"""

from __future__ import annotations

import math

import pytest

from academic_core.domain.circuits.circuits import convertidores as C

INVENTARIO = {
    "HW1": "no probado: sin calculadora equivalente (solo THD 0,311 como aritmetica abajo)",
    "HW2-P1.1": "probado", "HW2-P1.2": "probado", "HW2-P1.3": "probado (balance de carga, sin motor)",
    "HW2-P2": "solo aritmetica: motor sin puente completo", "HW3": "sin solucion publicada",
    "ET4252/ET8017 examenes": "no examinados",
}

F_SW, VO = 20e3, 500.0
TS = 1 / F_SW


def lcrit(vin, io):
    x = vin / VO
    return VO * TS / (2 * io) * x * x * (1 - x)       # L = D(1-D)^2 R T / 2 con D = 1 - x, R = Vo/Io


@pytest.mark.parametrize("vin,impreso", [(150.0, 78.75e-6), (250.0, 156.25e-6)])
def test_p1_1_inductancia_critica_parcial(vin, impreso):
    assert abs(lcrit(vin, 10.0) - impreso) < 1e-9                                # impresos: 78,75 uH y 156,25 uH
    # El motor marca el limite: un 1 % por debajo es DCM, un 1 % por encima es CCM (R = Vo/Io = 50 ohm)
    d = f"{1 - vin / VO:.12f}"
    por_debajo = C.calc_dcdc("boost", f"{vin} V", "20 kHz", f"{lcrit(vin, 10.0) * 0.99:.12e} H", "100 uF", "50 ohm", d)
    por_encima = C.calc_dcdc("boost", f"{vin} V", "20 kHz", f"{lcrit(vin, 10.0) * 1.01:.12e} H", "100 uF", "50 ohm", d)
    assert por_debajo.valor["modo"] == "DCM" and por_encima.valor["modo"] == "CCM"


@pytest.mark.parametrize("vin,d_impreso", [(150.0, 0.443), (250.0, 0.224)])
def test_p1_2_ciclo_de_trabajo_en_dcm_para_500v_y_4A_parcial(vin, d_impreso):
    sp = pytest.importorskip("sympy")
    L = 78.75e-6                                                                  # Lo = Lcrit(Vin_min)
    d = sp.symbols("d", positive=True)
    # boost DCM: Io = Vin^2 D^2 T / (2 L Vo (1 - Vin/Vo)) ... resuelto para D con Io = 4 A (formula del libro)
    io = sp.Rational(4)
    ec = sp.Eq(io, sp.Float(vin) ** 2 * d ** 2 * sp.Float(TS) / (2 * sp.Float(L) * sp.Float(VO) * (1 - sp.Float(vin) / sp.Float(VO))))
    # si la ecuacion anterior no es la del problema, el contraste con la cifra impresa lo delata
    d_calc = float(sp.solve(ec, d)[0])
    assert abs(d_calc - d_impreso) < 5e-4
    r = C.calc_dcdc("boost", f"{vin} V", "20 kHz", "78.75 uH", "100 uF", "125 ohm", f"{d_impreso}")
    assert r.valor["modo"] == "DCM" and r.valor["modo_sim"] == "DCM"
    assert abs(float(r.valor["Vo"]) - 500) < 1.0                                  # el motor da ~500 V con el D impreso
    assert abs(float(r.valor["Io"]) - 4) < 0.02


# Revision 2026-11-29 (regla «el motor resuelve el examen, la prueba solo comprueba», AGENTS.md regla 11):
# (P1.3 y el THD estan en test_circuits_tudelft_formulas_motor.py, PARCIALES). Las pruebas escriben la formula de la solucion (Lcrit, boost en DCM con SymPy) o dan al motor la respuesta impresa (D) para comprobarla: PARCIAL.
CATALOGO_REGLA11 = {k: "PARCIAL" for k in (
    'HW2-P1.1',
    'HW2-P1.2',
)}
PARCIALES = set(CATALOGO_REGLA11)


def test_catalogo_regla11_cuenta_honestamente():
    assert len(PARCIALES) == 2
