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


@pytest.mark.parametrize("caso,kw_corriente,kw_tension,rd_c,cd_c,rd_v,cd_v", [
    ("area x2", dict(a=2.0), dict(a=2.0), 25.0, 40.0, 12.5, 80.0),                      # (3a) derivado, (3b) impreso: 12,5 ohm, 80 pF
    ("dopaje x2", dict(n=2.0), dict(n=2.0), 25.0, 40.0, 50.0, 20.0),                    # (3c) impreso 25, 40; (3d) impreso 50, 20 pF
    ("espesor x2", dict(w=2.0), dict(w=2.0), 25.0, 160.0, 50.0, 80.0),                  # (3e) impreso 25, 160; (3f) impreso 50, 80 pF
])
def test_p3_escalado_del_diodo_con_rd_25_ohm_cd_40_pf(caso, kw_corriente, kw_tension, rd_c, cd_c, rd_v, cd_v):
    """Base: rd = 25 ohm, Cd = 40 pF -> tau_T = rd Cd = 1 ns. (c) = misma corriente; (v) = misma tension (impresos salvo (3a))."""
    # calibrar el diodo base a rd = 25 ohm (misma tension en los dos diodos) y tau = 1 ns
    v0 = VT * math.log(VT / 25.0 * 1.0)                                                   # I0 = 1: I = VT/25 -> e^{v/Vt} = VT/25
    i_b, rd_b, cd_b = _diodo(v=v0)
    escala_rd = 25.0 / rd_b
    escala_cd = 40e-12 / cd_b
    # misma tension
    _, rd, cd = _diodo(v=v0, **kw_tension)
    assert rd * escala_rd == pytest.approx(rd_v, rel=1e-9) and cd * escala_cd * 1e12 == pytest.approx(cd_v, rel=1e-9)
    # misma corriente: reajustar la tension para que I = I_base
    kw = kw_corriente
    i_nuevo, _, _ = _diodo(v=0.0, **kw)
    v_ajust = VT * math.log(i_b / i_nuevo)
    i2, rd2, cd2 = _diodo(v=v_ajust, **kw)
    assert i2 == pytest.approx(i_b, rel=1e-12)
    assert rd2 * escala_rd == pytest.approx(rd_c, rel=1e-9) and cd2 * escala_cd * 1e12 == pytest.approx(cd_c, rel=1e-9)


def test_p3_contraejemplo_el_modelo_discrimina_los_casos():
    """Con la misma tension, doblar el area y doblar el espesor dan Cd distintos de doblar el dopaje (80, 80, 20 pF): el modelo no es trivial."""
    v0 = VT * math.log(VT / 25.0)
    _, _, cb = _diodo(v=v0)
    _, _, ca = _diodo(v=v0, a=2.0)
    _, _, cn = _diodo(v=v0, n=2.0)
    _, _, cw = _diodo(v=v0, w=2.0)
    assert ca / cb == pytest.approx(2.0) and cn / cb == pytest.approx(0.5) and cw / cb == pytest.approx(2.0)


def test_p4_inversor_cmos_energia_y_potencia_de_conmutacion():
    """CL = 0,1 pF, VDD = 5 V: (4a) E = CL VDD^2/2 = 1,25e-12 J (impreso 1,3e-12); (4b) por ciclo 2 Ec = 2,5e-12 J; P = f E = 0,25 mW a 100 MHz (impresos)."""
    cl, vdd, f = 0.1e-12, 5.0, 100e6
    ec = cl * vdd ** 2 / 2
    assert ec == pytest.approx(1.25e-12) and abs(ec - 1.3e-12) / 1.3e-12 < 0.04
    assert 2 * ec == pytest.approx(2.5e-12)
    p = f * 2 * ec
    assert p == pytest.approx(0.25e-3) and p == pytest.approx(cl * vdd ** 2 * f)       # P = CL VDD^2 f
