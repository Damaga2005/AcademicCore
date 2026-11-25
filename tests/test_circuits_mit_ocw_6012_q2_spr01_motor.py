# SPDX-License-Identifier: MIT
# datos: local-only (§19.1, D17): transcripción de examen; no se distribuye
"""MIT OCW 6.012 Quiz 2 primavera 2001 (``q2_spr01_soln.pdf``) P1: el MOTOR (``solve_nonlinear_dc``, MOSFET nivel 1) resuelve y se compara con lo impreso (regla 11).

Solucion escaneada leida como imagen en una sesion anterior (cifras impresas: Wp/Wn = 3,6, Wp = 5,4 um, Wn = 1,5 um, |Av(VM)| = 11,7, NML = NMH = 2,3 V); este
fichero no vuelve a leer el PDF (no recontrastado el 2026-11-16: el manifiesto es el mismo).
Inversor CMOS: VDD = 5 V, VTn = 0,5 V, VTp = -1 V, lambda = 0,1 1/V (ambos), mu_n = 400, mu_p = 200 cm^2/Vs, tox = 10 nm (Cox = 3,45e-7 F/cm^2), Ln = Lp = 1 um.
El motor resuelve la curva de transferencia con la relacion Wp/Wn = 3,6 IMPRESA (Kn = mu_n Cox Wn/Ln, Kp = mu_p Cox Wp/Lp; el motor usa ID = Kp/2 (VGS - VT)^2 (1 + lambda VDS)).
VM se busca por biseccion (Vout = Vin) y la ganancia por diferencia finita centrada: no se copia ninguna cifra impresa al motor.
Tolerancias: VM 0,05 V (el impreso redondea Wp/Wn a 3,6); |Av| 3 %.
Resultado: VM coincide; |Av(VM)| NO coincide: la formula impresa omite el factor (1 + lambda VDS) de la corriente y da 11,7 frente a ~14,6 del modelo completo. DISCREPANCIA estricta.
Limites: P1(b), P4, P5 de este examen siguen con oraculo propio (sin motor); P2, P3, P1(d) no probados.
"""
from __future__ import annotations

from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.mna.nonlinear import solve_nonlinear_dc
from academic_core.domain.circuits.units import Quantity, Unit, parse_quantity as q

CATALOGO = {
    "P1(a) VM = 2,5 V": ("VM = 2,5 V con Wp/Wn = 3,6", "motor: solve_nonlinear_dc"),
    "P1(c) |Av(VM)| = 11,7": ("11,7", "DISCREPANCIA: el motor da ~14,6 (el impreso omite 1 + lambda VDS)"),
    "P4 VOUT = 1,1 V": ("VOUT = 1,1 V (impreso; 1,07 de la ecuacion)", "motor: solve_nonlinear_dc"),
    "P1(b), P5": ("anchos para tp = 1 ns, diodo de base corta", "NO SOPORTADO: siguen con oraculo propio, sin motor"),
}

KP = (-2, -4, 6, 3, 0, 0, 0)
LAM = (-1, -2, 3, 1, 0, 0, 0)
ADIM = (0,) * 7
COX = 3.45e-13 / 10e-7                                   # F/cm^2
WN_UM, WR = 1.5, 3.6                                     # Wn = 1,5 um (impreso), Wp/Wn = 3,6 (impreso)


def _kp(v):
    return Quantity(D(repr(v)), Unit("A/V2", "A", "", KP, D(1)))


def _vout(vin):
    c = Circuit("inversor")
    c.add(Component("V1", "V", q("5 V"), {"+": "vdd", "-": "0"}))
    c.add(Component("V2", "V", q(f"{vin:.12f} V"), {"+": "g", "-": "0"}))
    lam = Quantity(D("0.1"), Unit("1/V", "V", "", LAM, D(1)))
    gam = Quantity(D(0), Unit("1", "1", "", ADIM, D(1)))
    c.add(Component("M1", "M", None, {"D": "o", "G": "g", "S": "0", "B": "0"},
                    {"polarity": "NMOS", "Kp": _kp(400 * COX * WN_UM), "Vto": q("0.5 V"), "Lambda": lam, "Phi": q("0.6 V"), "Gamma": gam}))
    c.add(Component("M2", "M", None, {"D": "o", "G": "g", "S": "vdd", "B": "vdd"},
                    {"polarity": "PMOS", "Kp": _kp(200 * COX * WN_UM * WR), "Vto": q("1 V"), "Lambda": lam, "Phi": q("0.6 V"), "Gamma": gam}))
    c.add(Component("R9", "R", q("1 Gohm"), {"1": "o", "2": "0"}))        # arranque: nudo de salida sin camino a masa con ambos MOS en corte
    r = solve_nonlinear_dc(c, limit_junctions=True)
    assert r.status.name == "CONVERGED", r.diagnostics
    return float(next(nv.voltage.value for nv in r.node_voltages if nv.node == "o"))


def _vm():
    lo, hi = 1.0, 4.0
    for _ in range(60):
        m = (lo + hi) / 2
        lo, hi = (m, hi) if _vout(m) > m else (lo, m)
    return (lo + hi) / 2


def test_p1a_tension_de_conmutacion():
    assert _vm() == pytest.approx(2.5, abs=0.05)                       # oficial: VM = 2,5 V


@pytest.mark.xfail(strict=True, reason="DISCREPANCIA: la formula impresa omite (1 + lambda VDS) en la corriente: 11,7 impreso, ~14,6 con el modelo completo del motor")
def test_p1c_ganancia_en_vm():
    vm, h = _vm(), 1e-3
    av = (_vout(vm + h) - _vout(vm - h)) / (2 * h)
    assert abs(av) == pytest.approx(11.7, rel=0.03)                   # oficial: |Av| = 11,7


def test_p4_nmos_con_carga_resistiva_mal_conectado():
    """NMOS con el drenador a VDD = 5 V, la puerta a VIN = 5 V y la carga R = 1 k en la fuente (Kp = 250 uA/V^2, VT = 1 V, lambda = 0):
    el motor halla el punto de trabajo; el impreso da VOUT = 1,1 V (la ecuacion VOUT^2 - 16 VOUT + 16 = 0 da 1,07 V)."""
    c = Circuit("p4")
    c.add(Component("V1", "V", q("5 V"), {"+": "vdd", "-": "0"}))
    c.add(Component("M1", "M", None, {"D": "vdd", "G": "vdd", "S": "o", "B": "0"},
                    {"polarity": "NMOS", "Kp": _kp(250e-6), "Vto": q("1 V"),
                     "Lambda": Quantity(D(0), Unit("1/V", "V", "", LAM, D(1))), "Phi": q("0.6 V"),
                     "Gamma": Quantity(D(0), Unit("1", "1", "", ADIM, D(1)))}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "o", "2": "0"}))
    r = solve_nonlinear_dc(c, limit_junctions=True)
    assert r.status.name == "CONVERGED", r.diagnostics
    vout = float(next(nv.voltage.value for nv in r.node_voltages if nv.node == "o"))
    assert vout == pytest.approx(1.1, abs=0.05)                        # oficial: VOUT = 1,1 V


def test_catalogo_cuenta_honestamente():
    ok = [k for k, x in CATALOGO.items() if x[1].startswith("motor")]
    di = [k for k, x in CATALOGO.items() if x[1].startswith("DISCREPANCIA")]
    ns = [k for k, x in CATALOGO.items() if x[1].startswith("NO SOPORTADO")]
    assert (len(ok), len(di), len(ns)) == (2, 1, 1) and len(CATALOGO) == 4
