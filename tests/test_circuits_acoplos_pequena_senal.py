# SPDX-License-Identifier: MIT
"""L2/L4 (2026-11-09): pequeña señal con diodos y bobinas acopladas; la amplitud
ambigua se rehúsa.

* `acoplos.solve_rps_acoplada_multi` con un diodo de Shockley: punto de trabajo por
  el Newton de CI-9 y pequeña señal sobre el equivalente por modos. Se contrasta
  con la malla serie a mano: L_eq = L1 + L2 + 2M y r_d = n·V_T/I_D en el punto de
  trabajo (mpmath, 40 cifras).
* Defecto corregido (`fasores._multi_pequena_senal`): una fuente con frecuencia
  asignada y sin `ac`/`ac_mag` daba **0 en silencio** con no lineales, mientras que
  sin ellos la misma llamada toma el valor como amplitud. Ahora se rehúsa (salvo una
  fuente de valor 0, que vale 0 en los dos casos).

No cubre: `solve_rps_acoplada` (una ω racional) con no lineales, que sigue
rehusando el D (usa `solve_rps_acoplada_multi`); transistores; gran señal (L10).
"""

from __future__ import annotations

from decimal import Decimal
from fractions import Fraction

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import acoplos as A
from academic_core.domain.circuits.circuits import fasores as FA
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.units import parse_quantity as q

mp = pytest.importorskip("mpmath")
F = Fraction
MUT = [("L1", "L2", F(1))]


def red(param_v1, m_signo=1):
    c = Circuit("x")
    c.add(Component("V1", "V", q("10 V"), {"+": "s", "-": "0"}, param_v1))
    c.add(Component("R1", "R", q("2 ohm"), {"1": "s", "2": "a"}))
    c.add(Component("L1", "L", q("1 H"), {"1": "a", "2": "b"}))
    pines = {"1": "b", "2": "d"} if m_signo > 0 else {"1": "d", "2": "b"}
    c.add(Component("L2", "L", q("2 H"), pines))
    c.add(Component("D1", "D", None, {"A": "d", "K": "e"},
                    {"Is": q("1e-14 A"), "Vt": q("0.025 V"), "n": q("1")}))
    c.add(Component("R2", "R", q("3 ohm"), {"1": "e", "2": "0"}))
    return c


@pytest.mark.parametrize("f", ["1 Hz", "0.05 Hz"])
@pytest.mark.parametrize("m_signo", [1, -1])
def test_pequena_senal_con_diodo_y_acoplo_contra_la_malla_a_mano(f, m_signo):
    """Aditivo (L2 de b a d): L_eq = 1 + 2 + 2 = 5 H; sustractivo (de d a b): 1 H."""
    o = A.solve_rps_acoplada_multi(red({"ac_mag": q("1 V")}, m_signo), {"V1": f}, MUT)
    fz = q(f).to_base()
    with mp.workdps(40):
        i_d = mp.mpf(str(o.por_frecuencia[Decimal(0)].tensiones["e"][0])) / 3
        rd = mp.mpf("0.025") / i_d
        w = 2 * mp.pi * mp.mpf(str(fz))
        z = 3 / (5 + rd + 1j * w * (5 if m_signo > 0 else 1))
        mod, fase = o.por_frecuencia[fz].tensiones["e"]
        # el punto de trabajo sale del Newton (~10⁻¹⁶ relativo): de ahí la tolerancia
        assert abs(mp.mpf(str(mod)) - abs(z)) < mp.mpf("1e-14") * abs(z)
        assert abs(mp.mpf(str(fase)) - mp.arg(z)) < mp.mpf("1e-14")


def test_frecuencia_sin_amplitud_de_pequena_senal_se_rehusa():
    with pytest.raises(EntradaInvalida, match="ac_mag"):
        A.solve_rps_acoplada_multi(red({}), {"V1": "1 Hz"}, MUT)
    with pytest.raises(EntradaInvalida, match="ac_mag"):
        FA.solve_fasorial_multi(red({}), {"V1": "1 Hz"})


def test_sin_no_lineales_el_valor_sigue_siendo_la_amplitud():
    """El camino lineal no cambia: la misma llamada sin diodo usa los 10 V."""
    c = Circuit("rl")
    c.add(Component("V1", "V", q("10 V"), {"+": "s", "-": "0"}))
    c.add(Component("R1", "R", q("3 ohm"), {"1": "s", "2": "a"}))
    c.add(Component("L1", "L", q("1 H"), {"1": "a", "2": "0"}))
    o = FA.solve_fasorial_multi(c, {"V1": "1 Hz"})
    with mp.workdps(40):
        z = 10 * 1j * 2 * mp.pi / (3 + 1j * 2 * mp.pi)
        mod, _f = o.por_frecuencia[Decimal(1)].tensiones["a"]
        assert abs(mp.mpf(str(mod)) - abs(z)) < mp.mpf("1e-20")


def test_fuente_de_valor_cero_sin_ac_no_es_ambigua():
    """Una fuente de 0 V con frecuencia y sin `ac` vale 0 en los dos caminos."""
    c = red({"ac_mag": q("1 V")})
    c.add(Component("V2", "V", q("0 V"), {"+": "e", "-": "e2"}))
    c.add(Component("R3", "R", q("1 ohm"), {"1": "e2", "2": "0"}))
    o = FA.solve_fasorial_multi(c, {"V1": "1 Hz", "V2": "1 Hz"})
    assert Decimal(1) in o.por_frecuencia
