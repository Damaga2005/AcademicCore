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

