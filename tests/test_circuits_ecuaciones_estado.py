# SPDX-License-Identifier: MIT
"""2026-11-29: ``ecuaciones_estado`` (A, B, C, D de un circuito lineal y su transferencia) y
``bode.forma_de_raices`` (de las raíces de un enunciado a la forma de Bode).

Oráculos: circuitos de libro escritos a mano (RC, RL, RLC serie), la transformada de Laplace del
motor (otro camino, ya dentro de la función) y, aquí, evaluación directa de la H en raíces
frente a la de Bode. Límites: valores numéricos, sin lazos de condensadores."""

from __future__ import annotations

from fractions import Fraction as F

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits.bode import forma_de_raices, magnitud_asintotica, magnitud_real
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.ecuaciones_estado import ecuaciones_de_estado, transferencia
from academic_core.domain.circuits.units import parse_quantity as q


def _c(*els):
    c = Circuit("t")
    for ref, tipo, valor, pines in els:
        c.add(Component(ref, tipo, q(valor) if valor else None, pines))
    return c


def test_rc():
    c = _c(("V1", "V", "1 V", {"+": "a", "-": "0"}), ("R1", "R", "2 ohm", {"1": "a", "2": "b"}),
           ("C1", "C", "0.5 F", {"1": "b", "2": "0"}))
    e = ecuaciones_de_estado(c, ["V1"], [("V", "b"), ("I", "C1")])
    assert e.A == ((-1,),) and e.B == ((1,),)                 # dv/dt = (V − v)/(RC), RC = 1
    assert e.C == ((1,), (F(-1, 2),)) and e.D == ((0,), (F(1, 2),))   # i_C = (V − v)/R
    assert transferencia(e, 0, 0) == ((1,), (1, 1))           # 1/(s + 1)
    assert e.comprobacion.startswith("coincide")


def test_rlc_serie_con_fuente_de_corriente_y_de_tension():
    c = _c(("V1", "V", "1 V", {"+": "a", "-": "0"}), ("R1", "R", "3 ohm", {"1": "a", "2": "b"}),
           ("L1", "L", "1 H", {"1": "b", "2": "m"}), ("C1", "C", "0.5 F", {"1": "m", "2": "0"}),
           ("I1", "I", "1 A", {"+": "m", "-": "0"}))
    e = ecuaciones_de_estado(c, ["V1", "I1"], [("V", "m")], estados=["L1", "C1"])
    # L di/dt = V − R i − v ; C dv/dt = i + I
    assert e.A == ((-3, -1), (2, 0)) and e.B == ((1, 0), (0, 2))
    num, den = transferencia(e, 0, 0)
    assert den == (1, 3, 2) and num == (2,)                    # V_C/V = 2/(s² + 3s + 2)


def test_entradas_mal_declaradas():
    c = _c(("V1", "V", "1 V", {"+": "a", "-": "0"}), ("R1", "R", "1 ohm", {"1": "a", "2": "b"}),
           ("C1", "C", "1 F", {"1": "b", "2": "0"}))
    with pytest.raises(EntradaInvalida, match="declárala"):
        ecuaciones_de_estado(c, [])
    with pytest.raises(EntradaInvalida):
        ecuaciones_de_estado(c, ["R1"])
    with pytest.raises(EntradaInvalida):
        ecuaciones_de_estado(c, ["V1"], estados=["C1", "C9"])
    sin = _c(("V1", "V", "1 V", {"+": "a", "-": "0"}), ("R1", "R", "1 ohm", {"1": "a", "2": "0"}))
    with pytest.raises(EntradaInvalida, match="condensadores"):
        ecuaciones_de_estado(sin, ["V1"])


def test_lazo_de_condensadores_se_declara():
    c = _c(("V1", "V", "1 V", {"+": "a", "-": "0"}), ("C1", "C", "1 F", {"1": "a", "2": "0"}),
           ("R1", "R", "1 ohm", {"1": "a", "2": "0"}))
    with pytest.raises(EntradaInvalida):
        ecuaciones_de_estado(c, ["V1"])


@pytest.mark.parametrize("w", [F(1, 10), F(3), F(250), F(7000)])
def test_forma_de_raices_es_la_misma_h(w):
    h = forma_de_raices(10 ** 4, ceros=(-10,), polos=(0, -1000))
    assert h.k == 100 and h.integradores == -1
    import cmath
    import math
    z = 10 ** 4 * (1j * float(w) + 10) / (1j * float(w) * (1j * float(w) + 1000))
    assert float(magnitud_real(h, w)[0]) == pytest.approx(20 * math.log10(abs(z)), abs=1e-9)
    assert float(magnitud_real(h, w)[1]) == pytest.approx(math.degrees(cmath.phase(z)), abs=1e-9)


def test_forma_de_raices_repetidas_y_errores():
    h = forma_de_raices(1, ceros=(0, 0), polos=(-1, -1))
    assert h.integradores == 2 and h.esquinas[0].orden == 2 and h.k == 1
    assert float(magnitud_asintotica(h, F(100))) == pytest.approx(0, abs=1e-12)
    for mal in (dict(ganancia=0), dict(ganancia=1, polos=(2,)), dict(ganancia=1, polos=(1j,))):
        with pytest.raises(EntradaInvalida):
            forma_de_raices(**mal)
