# SPDX-License-Identifier: MIT
"""MIT OCW 6.101 (primavera 2007) PS5: solucion oficial ``st07_ps5solution.pdf`` (CC BY-NC-SA 4.0).

PDF no versionado: ver docs/labs/CIRCUITS_OCW_FUENTES_MANIFIESTO.md (SHA-256 y descarga).

Alcance y limites (AGENTS.md):
- El zip de OCW solo trae la SOLUCION de PS5, no el enunciado ni las figuras. Por eso:
  P1 (inversor con carga): el circuito se deduce sin ambiguedad de las ecuaciones impresas -> probado con el motor.
  P2 (amplificador diferencial con Rv): topologia no verificable sin figura; solo se comprueba el algebra impresa
     (resolver sus ecuaciones (1)-(4) con sympy y comparar con la formula final). NO prueba que el circuito sea ese.
  P3 (a)-(d): los valores 40/12 y 30/12 con vI = 0,5 sen(wt) salen de la solucion; sin figura es solo aritmetica impresa.
  P4 (amplificador logaritmico): aritmetica y propiedad de la formula (identidad del logaritmo).
- No se prueba nada de PS5 que no aparezca en la solucion impresa.
"""

from __future__ import annotations

import math
from fractions import Fraction as F

import pytest
import sympy as sp

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits.solver import resolver_dc
from academic_core.domain.circuits.units import parse_quantity as q

INVENTARIO = {
    "P1(a)(b)": "probado con el motor (inversor con carga)", "P2": "parcial: solo algebra impresa, topologia sin figura",
    "P3(a)-(d)": "parcial: aritmetica impresa (sin figura)", "P4": "parcial: aritmetica y log-identidad (sin figura)",
}


def _inversor(v1, r1, r2, rl):
    c = Circuit("ps5p1")
    for ref, t, x, pins in (
            ("V1", "V", f"{v1} V", {"+": "i", "-": "0"}), ("R1", "R", r1, {"1": "i", "2": "n"}),
            ("R2", "R", r2, {"1": "n", "2": "o"}), ("R3", "R", rl, {"1": "o", "2": "0"}),
            ("O1", "O", None, {"+": "0", "-": "n", "o": "o"})):
        c.add(Component(ref, t, q(x) if x is not None else None, pins))
    return resolver_dc(c)


@pytest.mark.parametrize("v1,r1,r2,rl", [(2, "1 kohm", "5 kohm", "2 kohm"), (3, "3 kohm", "1 kohm", "500 ohm"),
                                         (-1, "2 kohm", "2 kohm", "10 kohm")])
def test_p1_inversor_con_carga_vo_y_corriente_de_salida(v1, r1, r2, rl):
    """(a) vo/v1 = -R2/R1 (la carga no lo cambia); (b) i3 = (v1/R1)(1 + R2/RL), con i2 = v1/R1 = i3 + vo/RL (impreso)."""
    inf = _inversor(v1, r1, r2, rl)
    assert inf.sello.ok
    R1, R2, RL = (F(int(x.split()[0])) * (1000 if x.endswith("kohm") else 1) for x in (r1, r2, rl))
    vo = inf.solucion.tensiones["o"]
    assert vo == -R2 / R1 * v1
    i2 = F(v1) / R1
    i3 = i2 - vo / RL                                       # KCL del impreso: i2 = i3 + vo/RL
    assert i3 == F(v1) / R1 * (1 + R2 / RL)


def test_p1_mutacion_la_formula_sin_el_termino_de_carga_es_distinta():
    """Contraejemplo: i3 sin el termino R2/RL (error tipico) difiere de la corriente real salvo RL -> infinito."""
    inf = _inversor(2, "1 kohm", "5 kohm", "2 kohm")
    vo = inf.solucion.tensiones["o"]
    i3 = F(2, 1000) - vo / F(2000)
    assert i3 != F(2, 1000) and i3 == F(2, 1000) * (1 + F(5000, 2000))


def test_p2_algebra_impresa_de_las_ecuaciones_1_a_4():
    """vo = (2 R2/R1)(1 + R2/Rv)(vI2 - vI1) al resolver las ecuaciones impresas (1)-(4) con v- = v+ (solo algebra)."""
    R1, R2, Rv, v1, v2, vA, vB, vo = sp.symbols("R1 R2 Rv vI1 vI2 vA vB vo")
    e1 = sp.Eq((v1 - vA) / (R1 + R2), (vA - vB) / Rv + (vA - vo) / R2)
    e2 = sp.Eq((v2 - vB) / (R1 + R2), (vB - vA) / Rv + vB / R2)
    vm = R1 / (R1 + R2) * vA + R2 / (R1 + R2) * v1
    vp = R1 / (R1 + R2) * vB + R2 / (R1 + R2) * v2
    s = sp.solve([e1, e2, sp.Eq(vm, vp)], [vA, vB, vo], dict=True)[0]
    assert sp.simplify(s[vo] - 2 * R2 / R1 * (1 + R2 / Rv) * (v2 - v1)) == 0
    # contraejemplo: sin el factor 2 la formula no coincide
    assert sp.simplify(s[vo] - R2 / R1 * (1 + R2 / Rv) * (v2 - v1)) != 0


def test_p3_aritmetica_impresa_etapa_diferencial():
    """vI = 0,5 sen(wt): vOB = (1 + 40/12) vI = 2,1667; vOC = -(30/12) vI = -1,25; Vo = 3,417; ganancia 6,83 (impresos)."""
    a = 0.5
    assert abs((1 + 40 / 12) * a - 2.1667) < 5e-5
    assert abs(-(30 / 12) * a + 1.25) < 1e-12
    assert abs((1 + 40 / 12) * a + (30 / 12) * a - 3.417) < 5e-4
    assert abs(((1 + 40 / 12) + 30 / 12) - 6.8333) < 1e-4            # 6,83 = 3,417/0,5


def test_p4_amplificador_logaritmico_constantes_y_log_identidad():
    """vo = (333/20)(vo1 - vo2) = 16,65 (vo1 - vo2); vo1 - vo2 = VT ln(v2 R1/(v1 R2)); 16,65 * 0,026 = 0,4329 (impresos)."""
    assert abs(333 / 20 - 16.65) < 1e-12 and abs(16.65 * 0.026 - 0.4329) < 1e-12
    VT, Is, R1, R2, v1, v2 = 0.026, 1e-14, 10e3, 20e3, 0.3, 0.9
    ic1, ic2 = v1 / R1, v2 / R2
    vbe1, vbe2 = VT * math.log(ic1 / Is), VT * math.log(ic2 / Is)
    # vo1 = vBE1 etc. con el signo del impreso: -VT ln(ic/Is); la diferencia vo1 - vo2 = VT ln(ic2/ic1)
    assert abs((-vbe1) - (-vbe2) - VT * math.log(ic2 / ic1)) < 1e-12
    assert abs(VT * math.log(ic2 / ic1) - VT * math.log(v2 * R1 / (v1 * R2))) < 1e-12
    assert abs(vbe1 - vbe2 + VT * math.log(ic2 / ic1)) < 1e-12        # independiente de Is: la Is se cancela
