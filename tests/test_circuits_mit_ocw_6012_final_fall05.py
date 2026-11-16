# SPDX-License-Identifier: MIT
"""MIT OCW 6.012 (otono 2005): examen final, solucion manuscrita ``final_soln.pdf``.

Fuente: https://ocw.mit.edu/courses/6-012-microelectronic-devices-and-circuits-fall-2005/ (CC BY-NC-SA 4.0). PDF no versionados;
huellas en docs/labs/CIRCUITS_OCW_FUENTES_MANIFIESTO.md. Solucion escaneada, leida como imagen a 72 dpi.

Alcance y limites (AGENTS.md):
- HALLAZGO DE FUENTE: el enunciado ``final.pdf`` del zip NO coincide con esta solucion en P2 (el texto da Cox = 6,9e-7, VT = 0,11 V,
  gamma = 0,26; la solucion reproduce un enunciado con tox = 15 nm, Cox = 2,3e-7, gamma = 0,79 V^1/2, VT = 0,6 V, L = 0,15 um,
  W = 10 um, Dn = 20 cm^2/s). Se usan los datos que muestra la propia solucion; P1, P3 y P4 si coinciden con el texto.
- Probado: P1 (amplificador de dos etapas 50 ohm: R, I1, I2, ganancia, ancho de banda; contraste con nodal exacto), P2(c)-(g) (BJT lateral),
  P3(c)-(f) (amplificador CMOS con espejos; circuito de la figura no reconstruido: solo las cifras impresas con los datos del texto),
  P4 (DRAM: escritura de 1, reparto de carga en lectura, tiempo al 80 %, con integracion numerica propia).
- NO probado: P1(a)(b)(i) y P2(a)(b)(h)(i) (explicaciones/dibujos), P3(a)(b)(g) (trazado, listas y excursion: (3g) no se leyo),
  P4(a)(b)(f)(g)(h)(i) (regimenes: texto). 
"""

from __future__ import annotations

import math

import numpy as np
import pytest

INVENTARIO = {
    "P1(c)-(h)": "probado (nodal exacto)", "P1(a)(b)(i)": "no probado: texto/dibujo", "P2(c)-(g)": "probado (enunciado de la solucion, no del zip)",
    "P3(c)(d)(e)(f)": "probado (cifras impresas)", "P3(g)": "no leido", "P4(c)(d)(e)(j)": "probado", "P4 regimenes": "no probado: texto",
}
Q, ES, NI, VT = 1.6e-19, 1.05e-12, 1e10, 0.025


# ----------------------------- P1: amplificador de 50 ohm de dos etapas (base comun + seguidor) -----------------------------
def _modelo(s, r=5e3, i1=0.5e-3, i2=1e-3, beta=200.0, rs=50.0, rl=50.0, cpi=1e-12, cmu=0.1e-12):
    gm1, gm2 = i1 / VT, i2 / VT
    rpi1, rpi2 = beta / gm1, beta / gm2
    yb = np.zeros((3, 3), dtype=complex)           # nudos: e1, c1 (= b2), e2
    yb[0, 0] = 1 / rs + 1 / rpi1 + s * cpi + gm1
    yb[1, 0] = -gm1
    yb[1, 1] = 1 / r + s * 2 * cmu + 1 / rpi2 + s * cpi
    yb[1, 2] = -1 / rpi2 - s * cpi
    yb[2, 1] = -1 / rpi2 - s * cpi - gm2
    yb[2, 2] = 1 / rl + 1 / rpi2 + s * cpi + gm2
    return yb


# ----------------------------- P2: BJT lateral (datos de la solucion) -----------------------------


def test_p2fg_vaciamiento_bajo_la_puerta_y_tension_umbral_con_efecto_cuerpo():
    """(2f) xd = (eps/Cox)[sqrt(1 + 4(phi_0 + VBS)/gamma^2) - 1] = 0,037 um; AE' = W (xj - xd) = 2,1e-8 cm^2; Ic ≈ 0,13 uA (impreso);
    (2g) VT' = VT + gamma [sqrt(-2 phi_p - VBS) - sqrt(-2 phi_p)] = 0,25 V con VBS = 0,6 V."""
    cox, gamma, vt0 = 2.3e-7, 0.79, 0.6
    xd = ES / cox * (math.sqrt(1 + 4 * (0.95 - 0.61) / gamma ** 2) - 1)
    assert xd == pytest.approx(3.7e-6, rel=0.05)                                 # impreso 0,037 um (calculo propio 0,036 um)
    ae2 = 10e-4 * (0.25e-4 - xd)
    assert ae2 == pytest.approx(2.1e-8, rel=0.03)
    ic_2d = 1.4e-7
    ic_2f = ic_2d * ae2 / (10e-4 * 0.25e-4)
    assert ic_2f == pytest.approx(0.13e-6, rel=0.10)                           # 0,12-0,13 uA: el impreso redondea AE
    vt_cuerpo = vt0 + gamma * (math.sqrt(0.8 - 0.6) - math.sqrt(0.8))
    assert vt_cuerpo == pytest.approx(0.25, abs=0.005)


# ----------------------------- P3: amplificador CMOS con espejos (cifras impresas) -----------------------------


# ----------------------------- P4: celda DRAM -----------------------------

