# SPDX-License-Identifier: MIT
"""MIT OCW 6.012 (otono 2005): Quiz 2, solucion manuscrita ``q2_soln.pdf`` (enunciado ``q2_fall05.pdf``).

Fuente: https://ocw.mit.edu/courses/6-012-microelectronic-devices-and-circuits-fall-2005/ (CC BY-NC-SA 4.0). PDF no versionados;
huellas en docs/labs/CIRCUITS_OCW_FUENTES_MANIFIESTO.md. Solucion escaneada, leida como imagen a 72 dpi.

Alcance y limites (AGENTS.md):
- Probado: P1 (MOSFET n+ poly: carga y velocidad en el canal, VT para ID = 1 mA), P3 (escalado de rd y Cd del diodo en 6 casos,
  con un modelo propio I = A q D ni^2 e^{V/Vt}/(N w), tau = w^2/(2 D)), P4 (energia y potencia de conmutacion).
- NO probado: P2 (leer dos curvas de una grafica y decidir que parametro fallo: razonamiento cualitativo) y P4 con las demas
  tablas del enunciado (no se piden).
- HALLAZGO P1: VT = 0,11 V se lee de la figura C-V (el impreso la usa tal cual). Con los datos del enunciado y la aproximacion
  de vaciamiento, VT = VFB + 2|phi_p| + gamma sqrt(2|phi_p|) = 0,07 V (VFB = -0,97 V de la misma figura): la figura y los datos
  difieren ≈ 40 mV. No se corrige el PDF; se fija la cifra impresa y la calculada.
"""

from __future__ import annotations

import math

import pytest

INVENTARIO = {
    "P1(a)-(f)": "probado (VT = 0,11 V leido de la figura; discrepancia con el calculo)", "P2": "no probado: graficas y razonamiento",
    "P3(a)-(f)": "probado (modelo de escalado propio; (3a) sin cifra impresa legible)", "P4(a)(b)": "probado",
}
Q, ES, EOX, NI, VT = 1.6e-19, 1.05e-12, 3.45e-13, 1e10, 0.025
COX = EOX / 5e-7
W, L, MU = 2.5e-4, 0.25e-4, 250.0


def _diodo(a=1.0, n=1.0, w=1.0, v=0.0, i0_a=1.0):
    """Modelo de diodo de base corta con la region debil dopada dominando: I = I0 a e^{v/Vt}/(n w), tau = w^2/(2D) (D = 1)."""
    i = a * math.exp(v / VT) / (n * w)
    tau = w ** 2 / 2.0
    rd = VT / i
    return i, rd, tau / rd

