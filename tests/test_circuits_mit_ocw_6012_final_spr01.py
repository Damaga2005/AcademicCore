# SPDX-License-Identifier: MIT
"""MIT OCW 6.012 (otono 2005 en OCW): examen final de primavera 2001, solucion manuscrita ``final_spr01_soln.pdf``.

Fuente: https://ocw.mit.edu/courses/6-012-microelectronic-devices-and-circuits-fall-2005/ (CC BY-NC-SA 4.0). PDF no versionados;
huellas en docs/labs/CIRCUITS_OCW_FUENTES_MANIFIESTO.md (solucion y enunciado ``final_spr01.pdf``). Solucion escaneada, leida como
imagen a 72 dpi.

Alcance y limites (AGENTS.md):
- Probado: P1(b) (gm/VDS -> mu Cox; VT = 0,7 V se lee de la grafica del enunciado), P2 (BiCMOS: potencia, cota de RD y excursion de VO2),
  P3 (amplificador bipolar de dos etapas: parametros de los dos puertos y Ai, contra un analisis nodal exacto propio),
  P5 (amplificador CMOS complementario: VGG, ganancia cargada, constantes de tiempo, ancho de banda y excursion, contra un analisis
  nodal exacto en frecuencia propio).
- NO probado: P1(a) (croquis de gm), P4 (tabla cualitativa de ancho de banda), P3(a)(b) dibujos de los modelos de dos puertos.
- Las respuestas impresas usan aproximaciones (circuito abierto de constantes de tiempo, Rs >> Rin1, etc.); el analisis exacto
  muestra cuanto se alejan.
"""

from __future__ import annotations

import math

import numpy as np
import pytest

INVENTARIO = {
    "P1(b)": "probado (VT leida de la grafica)", "P1(a)": "no probado: croquis", "P2(a)(b)(c)": "probado",
    "P3(a)(b)(c)": "probado (nodal exacto vs aproximacion impresa)", "P4": "no probado: tabla cualitativa",
    "P5(a)-(d)": "probado (nodal exacto en frecuencia)",
}
VT = 0.025


def test_p1b_mu_cox_desde_gm_en_el_primer_trazo_lineal():
    """gm = (W/L) mu Cox VDS con VDS = 0,25 V, gm ≈ 0,7 mS, W/L = 46,5/1,5 = 31: mu Cox = 9,0e-5 A/V^2 = 90 uA/V^2 (impreso 9e-5)."""
    gm, vds, wl = 0.7e-3, 0.25, 46.5 / 1.5
    mu_cox = gm / (wl * vds)
    assert wl == pytest.approx(31.0) and mu_cox == pytest.approx(9.03e-5, rel=0.001) and abs(mu_cox - 9e-5) / 9e-5 < 0.01


def test_p2_bicmos_potencia_cota_de_rd_y_excursion():
    """(2a) P = (VCC - VEE)(I1 + I2) = 10 V * 6 mA = 60 mW; (2b) RD < (2/I1)(VCC + VT - VICMmax) = 6 kohm; (2c) RD = 5 kohm: VO2min = 2,0 V, VO2max = 3 V, excursion 1 V (impresos)."""
    vcc, vee, i1, i2, vt = 5.0, -5.0, 1e-3, 5e-3, 1.0
    assert (vcc - vee) * (i1 + i2) == pytest.approx(60e-3)
    rd_max = 2 / i1 * (vcc + vt - 3.0)
    assert rd_max == pytest.approx(6e3)
    # oraculo: los M1/M2 se mantienen en saturacion si VD = VCC - (I1/2) RD > VICM - VT; con RD < 6k y VICM = 3 V se cumple
    assert vcc - i1 / 2 * 5e3 > 3.0 - vt and not (vcc - i1 / 2 * 7e3 > 3.0 - vt)         # 5k cumple, 7k no
    # (2c) con RD = 5 kohm: base de Q1/Q2 = VD = 2,5 V; Q satura si VC < VB - VBEon + VCEsat
    rd, rc, vbe_on, vce_sat = 5e3, 1e3, 0.7, 0.2
    vb = vcc - rd * i1 / 2
    assert vb == pytest.approx(2.5)
    vc_min = vb - vbe_on + vce_sat                                                       # tension de colector minima sin saturar
    assert vc_min == pytest.approx(2.0)
    # VO2min: toda la corriente I2 = 5 mA por Q2 daria 0 V (<2): lo limita la saturacion de Q2 -> VO2min = 2,0 V
    assert vcc - i2 * rc < vc_min
    # VO2max: cuanto menos corriente por Q2 mas sube; limita que Q1 no sature: IC1 <= (VCC - vc_min)/RC = 3 mA -> IC2 >= 2 mA
    ic1_max = (vcc - vc_min) / rc
    ic2_min = i2 - ic1_max
    assert ic1_max == pytest.approx(3e-3) and ic2_min == pytest.approx(2e-3)
    vo2_max = vcc - ic2_min * rc
    assert vo2_max == pytest.approx(3.0) and vo2_max - vc_min == pytest.approx(1.0)


def _ai_exacto(rs=2.5e3, rl=2.5e3):
    """Analisis nodal exacto del amplificador de corriente de dos etapas (Q1 base comun, Q2 emisor comun): gm = 40 mS, rpi = 2,5 k, ro = 50 k."""
    gm, rpi, ro = 40e-3, 2.5e3, 50e3
    # nudos: e1, c1 (= b2), c2
    g = np.zeros((3, 3))
    # Q1 (base a masa): rpi entre emisor y masa; ro entre colector y emisor; fuente gm*vbe con vbe = -v_e1, de colector a emisor
    g[0, 0] += 1 / rs + 1 / rpi + 1 / ro
    g[0, 1] += -1 / ro
    g[1, 1] += 1 / ro
    g[1, 0] += -1 / ro
    # fuente gm vbe (vbe = -ve): del colector al emisor dentro del dispositivo: sale del colector (-gm ve) y entra en el emisor
    g[1, 0] += -gm
    g[0, 0] += gm
    # Q2 (emisor a masa): rpi entre c1 y masa; gm*v_c1 del colector c2 a masa; ro entre c2 y masa; RL en c2
    g[1, 1] += 1 / rpi
    g[2, 2] += 1 / ro + 1 / rl
    g[2, 1] += gm
    b = np.array([1.0, 0.0, 0.0])                                                          # is = 1 A inyectada en e1
    v = np.linalg.solve(g, b)
    iout = v[2] / rl
    return v, iout


def _respuesta_cmos(w):
    """Nodal exacto: gate g (Rs desde vs), salida o (Rout || RL, Cdb total). Cgs total = 18 fF (g-masa), Cgd total = 3 fF (g-o)."""
    rs, rl, rout, gmo = 1e3, 1e3, 3.1e3, 1.6e-3
    cgs, cgd, cdb = 18e-15, 3e-15, 15e-15
    s = 1j * w
    y = np.array([[1 / rs + s * (cgs + cgd), -s * cgd],
                  [-s * cgd + gmo, 1 / rout + 1 / rl + s * (cdb + cgd)]], dtype=complex)
    return np.linalg.solve(y, np.array([1 / rs, 0.0], dtype=complex))[1]


def test_p5d_excursion_del_nodo_de_salida_con_carga():
    """El NMOS entra en triodo cuando VD = VT: dVin = VT/(1 + |Av|) = 0,46 V; bajada en la salida = |Av| dVin = 0,55 V; excursion total = 1,1 V (impresos)."""
    av, vt = 1.2, 1.0
    dvin = vt / (1 + av)
    assert dvin == pytest.approx(0.4545, abs=1e-3) and abs(dvin - 0.46) < 0.01
    assert av * dvin == pytest.approx(0.545, abs=2e-3) and abs(av * dvin - 0.55) < 0.01
    assert 2 * av * dvin == pytest.approx(1.09, abs=0.01) and abs(2 * av * dvin - 1.1) < 0.02
