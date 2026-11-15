# SPDX-License-Identifier: MIT
"""MIT OCW 6.012 (otono 2005): Quiz 1, solucion manuscrita ``q1_soln.pdf`` (enunciado ``q1_fall05.pdf``).

Fuente: https://ocw.mit.edu/courses/6-012-microelectronic-devices-and-circuits-fall-2005/ (CC BY-NC-SA 4.0). PDF no versionados;
huellas en docs/labs/CIRCUITS_OCW_FUENTES_MANIFIESTO.md. Solucion escaneada, leida como imagen a 72 dpi (y un recorte a 160 dpi).

Alcance y limites (AGENTS.md):
- P1 (barra con dopaje monotono): las 8 respuestas circuladas se contrastan con un equilibrio numerico propio (perfil
  Na(x) = ni 10^(6(x/L - 1/2)), p = (Na + sqrt(Na^2 + 4 ni^2))/2, phi = -Vt ln(p/ni)); los croquis (1i)-(1k) no se prueban.
- P2(b), P3(a)-(c), P4(a)-(d): aritmetica con constantes del enunciado. P3(d)(e) y P2(a) son cualitativos: solo las cotas.
- HALLAZGO P2(b): la solucion imprime VFB = -0,15 V; con kT/q = 0,025 V y ln(1e20/1e17) sale -0,173 V (el signo y el razonamiento
  coinciden; la cifra impresa corresponde a ≈ 50 mV por decada). Se prueba -0,173 V y se documenta la diferencia.
"""

from __future__ import annotations

import math

import numpy as np
import pytest

INVENTARIO = {
    "P1(a)-(h)": "probado (equilibrio numerico propio)", "P1(i)-(k)": "no probado: croquis", "P2(a)": "no probado: croquis",
    "P2(b)": "probado, con discrepancia de cifra (-0,15 impreso vs -0,173)", "P3(a)-(c)": "probado", "P3(d)(e)": "probado solo como cota",
    "P4(a)-(d)": "probado",
}
Q, ES, EOX, NI, VT = 1.6e-19, 1.05e-12, 3.45e-13, 1e10, 0.025


def test_p1_barra_con_dopaje_monotono_en_equilibrio():
    """Impresos: hueco maximo en x = L; electron maximo en x = 0; J_p difusion -x; J_p deriva +x; J_n difusion -x; J_n deriva +x; E hacia +x; potencial maximo en x = 0."""
    x = np.linspace(0, 1, 20001)
    na = NI * 10 ** (6 * (x - 0.5))
    p = (na + np.sqrt(na ** 2 + 4 * NI ** 2)) / 2
    n = NI ** 2 / p
    phi = -VT * np.log(p / NI)
    e = -np.gradient(phi, x)                                       # campo (unidades arbitrarias de longitud)
    assert np.argmax(p) == len(x) - 1 and np.argmin(n) == len(x) - 1 and np.argmax(n) == 0     # (1a) (1b)
    dp, dn = np.gradient(p, x), np.gradient(n, x)
    assert np.all(dp > 0) and np.all(dn < 0)
    # J_p,dif ∝ -dp/dx < 0 (-x); J_n,dif ∝ +dn/dx < 0 (-x)                                       (1c) (1e)
    assert np.all(-dp < 0) and np.all(dn < 0)
    assert np.all(e > 0)                                            # (1g) campo hacia +x
    # J_p,deriva ∝ p E > 0 (+x); J_n,deriva ∝ n E > 0 (+x) (corriente de electrones en +x: carga negativa, pero el signo de J_n = q n mu E) (1d) (1f)
    assert np.all(p * e > 0) and np.all(n * e > 0)
    assert np.argmax(phi) == 0                                      # (1h)
    # equilibrio: la corriente total de huecos es cero en cada punto: q mu p E - q D dp/dx = 0 con D = mu Vt
    assert np.max(np.abs(p * e - VT * dp)[10:-10] / (VT * np.abs(dp)[10:-10] + 1e-30)) < 1e-3


def test_p2b_tension_de_banda_plana_n_mas_sobre_n_discrepancia_de_cifra():
    """VFB = -(phi_G - phi_B) = -Vt ln(1e20/1e17) = -0,173 V (impreso -0,15 V, con la misma signo y razonamiento)."""
    vfb = -(VT * math.log(1e20 / NI) - VT * math.log(1e17 / NI))
    assert vfb == pytest.approx(-0.1727, abs=1e-3) and vfb < 0
    assert abs(vfb - (-0.15)) < 0.03                                # el impreso difiere ≈ 13 % (regla de 50 mV/decada)
    assert abs(vfb + 0.15) > 0.02


def test_p3_union_pn_con_campo_trapezoidal():
    """E = 1e5 V/cm en 0-50 nm y baja linealmente a 0 en 100 nm: xd = 100 nm; Cj = eps/xd = 1,05e-7 F/cm^2 (impreso 1,1e-7);
    phi_B = integral E dx = 0,75 V; en 50-100 nm: Na = eps |dE/dx|/q = 1,3e17 cm^-3; x<0: Nd >> 1,3e17 (impresos)."""
    xs = np.linspace(0, 100e-7, 200001)
    e = np.where(xs < 50e-7, 1e5, 1e5 * (100e-7 - xs) / 50e-7)
    assert ES / 100e-7 == pytest.approx(1.05e-7)
    phib = np.trapezoid(e, xs) if hasattr(np, "trapezoid") else np.trapz(e, xs)
    assert phib == pytest.approx(0.75, rel=1e-6)
    rho = ES * (-1e5 / 50e-7)
    assert rho == pytest.approx(-2.1e-2, rel=1e-9)
    na = -rho / Q
    assert na == pytest.approx(1.31e17, rel=0.01) and abs(na - 1.3e17) / 1.3e17 < 0.02
    # coherencia de unidades: ancho de vaciamiento x p-side = 50 nm a densidad Na: Q = q Na x = 1,05e-7 ... campo maximo en la union = 1e5
    assert Q * na * 50e-7 / ES == pytest.approx(1e5, rel=1e-6)
    # en 0 < x < 50 nm el campo es constante: carga nula (cota: Na << 1,3e17)
    assert abs(np.gradient(e, xs)[1000]) < 1e-3


def test_p4_mos_p_na_1e16_tox_50nm_concentracion_de_huecos_en_la_superficie():
    """(4a) banda plana: p(0) = Na = 1e16; (4b) umbral: n(0) = Na, p(0) = ni^2/Na = 1e4; (4c) 0,5 V de caida: p(0) = Na e^{-0,5/0,025} = 2,1e7;
    (4d) C = 50 nF/cm^2: Cox = 69, Cj = 182 nF/cm^2, xd = 58 nm, phi_s = 2,6e-2 V, p(0) = 3,5e15 cm^-3 (impresos)."""
    na, tox = 1e16, 50e-7
    assert na == 1e16                                                           # (4a)
    assert NI ** 2 / na == pytest.approx(1e4)                                   # (4b)
    assert na * math.exp(-0.5 / VT) == pytest.approx(2.06e7, rel=0.01) and abs(na * math.exp(-0.5 / VT) - 2.1e7) / 2.1e7 < 0.03
    cox = EOX / tox
    assert cox == pytest.approx(69e-9, rel=0.001)
    c = 50e-9
    assert c < cox
    cj = 1 / (1 / c - 1 / cox)
    xd = ES / cj
    assert cj == pytest.approx(182e-9, rel=0.01) and xd == pytest.approx(58e-7, rel=0.01)
    phis = Q * na * xd ** 2 / (2 * ES)
    assert phis == pytest.approx(2.6e-2, rel=0.03)
    assert na * math.exp(-phis / VT) == pytest.approx(3.5e15, rel=0.05)
    # el punto esta en vaciamiento: C esta entre Cmin (en umbral) y Cox
    phi_th = 2 * VT * math.log(na / NI)
    xd_max = math.sqrt(2 * ES * phi_th / (Q * na))
    cmin = 1 / (1 / cox + xd_max / ES)
    assert cmin < c < cox and cmin == pytest.approx(23e-9, rel=0.05)
    assert phis < phi_th                                                        # y por debajo del umbral
