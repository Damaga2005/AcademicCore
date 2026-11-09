# SPDX-License-Identifier: MIT
"""RPS con acoplos múltiples entre bobinas (`circuits/acoplos.py`, límite 4).

Evidencia y límites:

* **Otro método (acoplo simple):** con una sola `K` el parser sustituye la pareja por un transformador
  ideal; `solve_fasorial` la resuelve. El módulo, con la mutua directa en el MNA, tiene que dar lo mismo.
* **Forma cerrada (acoplos múltiples):** tres bobinas en serie con `L = ΣLᵢ ± 2ΣMᵢⱼ` (todas aditivas, y con
  la central invertida) y un par con k = 1 (matriz de inductancias singular), calculados a mano.
* **Rechazos:** M mayor que √(L₁L₂), combinación de tres acoplos no realizable (menor principal negativo,
  comprobado aquí aparte), ref inexistente, acoplo repetido o consigo misma, float, elemento fuera de alcance.
* **Sensibilidad:** con el signo de una M invertido el resultado cambia.
* **Segundo camino interno:** EXACT frente a HIGH_PRECISION cuando los datos son racionales y las fases
  están en los ejes; el flag `exacto` lo dice.

No cubre: transitorio, DC, dependientes, no lineales, varias frecuencias, ni `parse_spice` (que sigue
rechazando varias `K`). Los casos de Mujal 10.2, 10.5, 10.17, 10.19 y 10.20 están en
`test_circuits_mujal_marin_ca.py`.
"""

from __future__ import annotations

from decimal import Decimal as D
from fractions import Fraction as F

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits.acoplos import solve_rps_acoplada
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.fasores import solve_fasorial
from academic_core.domain.circuits.units import parse_quantity as q


def _cx(z):
    return complex(float(z.re), float(z.im))


def _serie(ls, ms, w=1, r="2 ohm", v="10 V"):
    """V1 → R1 → L1 → L2 → L3 → tierra, con las mutuas `ms` = {(i, j): M}."""
    c = Circuit("serie")
    c.add(Component("V1", "V", q(v), {"+": "s", "-": "0"}, {"phase": "0"}))
    c.add(Component("R1", "R", q(r), {"1": "s", "2": "a"}))
    nodos = ["a", "b", "c", "0"]
    for i, ell in enumerate(ls):
        c.add(Component(f"L{i + 1}", "L", q(f"{ell} H"), {"1": nodos[i], "2": nodos[i + 1]}))
    return c, [(f"L{i}", f"L{j}", m) for (i, j), m in ms.items()]


def test_un_solo_acoplo_coincide_con_el_equivalente_con_transformador_del_parser():
    from tests.test_circuits_mujal_marin_ca import _red, _fhz
    net = "V1 s 0 AC 10 0\nR1 s a 5\nL1 a m 5\nC1 m 0 0.1\nL2 b m 5\nK1 L1 L2 0.4\nR2 b r 5\nV2 r 0 AC 10 90\n"
    ref = solve_fasorial(_red(net), _fhz(1))
    c = Circuit("acoplado")
    c.add(Component("V1", "V", q("10 V"), {"+": "s", "-": "0"}, {"phase": "0"}))
    c.add(Component("R1", "R", q("5 ohm"), {"1": "s", "2": "a"}))
    c.add(Component("L1", "L", q("5 H"), {"1": "a", "2": "m"}))
    c.add(Component("C1", "C", q("0.1 F"), {"1": "m", "2": "0"}))
    c.add(Component("L2", "L", q("5 H"), {"1": "b", "2": "m"}))
    c.add(Component("R2", "R", q("5 ohm"), {"1": "b", "2": "r"}))
    c.add(Component("V2", "V", q("10 V"), {"+": "r", "-": "0"}, {"phase": "90"}))
    inf = solve_rps_acoplada(c, 1, [("L1", "L2", D("0.4") * 5)])         # M = k·√(L1·L2) = 2
    assert inf.exacto
    import cmath
    for nodo in ("a", "m", "b"):
        m, p = ref.tensiones[nodo]
        assert abs(_cx(inf.tensiones[nodo]) - cmath.rect(float(m), float(p))) < 1e-9, nodo


@pytest.mark.parametrize("signo_central", [1, -1])
def test_tres_bobinas_en_serie_coinciden_con_la_inductancia_total_a_mano(signo_central):
    # L_total = ΣLᵢ + 2·ΣMᵢⱼ·(±): la central en el otro sentido invierte M12 y M23 (la corriente la recorre al revés
    # respecto a los puntos). Aquí se da el signo de cada M y la fórmula suma 2·Mᵢⱼ con ese signo.
    ls = [F(1), F(2), F(3)]
    m12, m13, m23 = F(1, 2), F(1, 3), F(3, 4) * signo_central
    c, mut = _serie(ls, {(1, 2): m12, (1, 3): m13, (2, 3): m23})
    inf = solve_rps_acoplada(c, 3, [(a, b, m) for a, b, m in mut])
    ltot = sum(ls) + 2 * (m12 + m13 + m23)
    esperado = 10 / complex(2.0, 3 * float(ltot))                          # corriente del lazo, ω = 3
    assert abs(_cx(inf.corrientes["L1"]) - esperado) < 1e-12               # L1 (a → b) la recorre en ese sentido
    assert abs(_cx(inf.corrientes["V1"]) + esperado) < 1e-12               # la fuente: corriente entrando por «+»


def test_acoplo_perfecto_k_1_con_matriz_de_inductancias_singular():
    # L1 = L2 = 1 H, M = 1 H (k = 1): v2 = v1. Primario: 10 V → 1 Ω → L1; secundario: L2 ∥ 2 Ω. ω = 1.
    # Va·(1 + jω/R1 + jω/R2) = jω·Vs/R1  ⇒  Va = j·10/(1 + 1,5j)
    c = Circuit("k1")
    c.add(Component("V1", "V", q("10 V"), {"+": "s", "-": "0"}, {"phase": "0"}))
    c.add(Component("R1", "R", q("1 ohm"), {"1": "s", "2": "a"}))
    c.add(Component("L1", "L", q("1 H"), {"1": "a", "2": "0"}))
    c.add(Component("L2", "L", q("1 H"), {"1": "b", "2": "0"}))
    c.add(Component("R2", "R", q("2 ohm"), {"1": "b", "2": "0"}))
    inf = solve_rps_acoplada(c, 1, [("L1", "L2", 1)])
    va = 10j / (1 + 1.5j)
    assert abs(_cx(inf.tensiones["a"]) - va) < 1e-12
    assert abs(_cx(inf.tensiones["b"]) - va) < 1e-12                      # v2 = v1
    assert inf.exacto


def test_el_signo_de_la_mutua_importa():
    c, mut = _serie([F(1), F(2), F(3)], {(1, 2): F(1, 2), (2, 3): F(1, 2)})
    a = solve_rps_acoplada(c, 1, mut)
    b = solve_rps_acoplada(c, 1, [(x, y, -m) for x, y, m in mut])
    assert abs(_cx(a.corrientes["L1"]) - _cx(b.corrientes["L1"])) > 1e-3


def test_m_mayor_que_la_raiz_de_l1_l2_se_rechaza():
    c, _ = _serie([F(1), F(1)], {})
    with pytest.raises(EntradaInvalida, match="semidefinida"):
        solve_rps_acoplada(c, 1, [("L1", "L2", F(101, 100))])


def test_tres_acoplos_individualmente_posibles_pero_no_realizables_se_rechazan():
    # k = 0,9 en dos parejas y −0,9 en la tercera: cada pareja es válida (|k| < 1) pero la matriz conjunta no.
    ls = [F(1), F(1), F(1)]
    ms = [("L1", "L2", F(9, 10)), ("L1", "L3", F(9, 10)), ("L2", "L3", F(-9, 10))]
    mat = [[F(1), ms[0][2], ms[1][2]], [ms[0][2], F(1), ms[2][2]], [ms[1][2], ms[2][2], F(1)]]
    det = (mat[0][0] * (mat[1][1] * mat[2][2] - mat[1][2] * mat[2][1])
           - mat[0][1] * (mat[1][0] * mat[2][2] - mat[1][2] * mat[2][0])
           + mat[0][2] * (mat[1][0] * mat[2][1] - mat[1][1] * mat[2][0]))
    assert det < 0                                                        # comprobado aparte: no es PSD
    c, _ = _serie(ls, {})
    with pytest.raises(EntradaInvalida, match="semidefinida"):
        solve_rps_acoplada(c, 1, ms)
    # y con las tres positivas (k = 0,5), que sí es realizable, se resuelve
    ok = [("L1", "L2", F(1, 2)), ("L1", "L3", F(1, 2)), ("L2", "L3", F(1, 2))]
    assert solve_rps_acoplada(c, 1, ok).exacto


@pytest.mark.parametrize("mutuas,error", [
    ([("L1", "L9", 1)], EntradaInvalida),                                 # no existe
    ([("L1", "L1", 1)], EntradaInvalida),                                 # consigo misma
    ([("L1", "L2", F(1, 4)), ("L2", "L1", F(1, 4))], EntradaInvalida),    # repetida
    ([("L1", "L2", 0.25)], EntradaInvalida),                              # float
])
def test_entradas_invalidas_se_rechazan(mutuas, error):
    c, _ = _serie([F(1), F(1)], {})
    with pytest.raises(error):
        solve_rps_acoplada(c, 1, mutuas)


def test_omega_no_positiva_y_elemento_fuera_de_alcance():
    c, mut = _serie([F(1), F(1)], {(1, 2): F(1, 2)})
    with pytest.raises(EntradaInvalida):
        solve_rps_acoplada(c, 0, mut)
    c.add(Component("D1", "D", None, {"A": "a", "K": "0"}))
    # 2026-11-09: el D ya no está fuera de alcance (pequeña señal sobre el equivalente
    # por modos, ver test_circuits_acoplos_transistores.py); sin sus parámetros de
    # Shockley se rehúsa por eso
    with pytest.raises(EntradaInvalida, match="Is"):
        solve_rps_acoplada(c, 1, mut)


def test_fase_fuera_de_los_ejes_no_tiene_segundo_camino_exacto_y_se_dice():
    c, mut = _serie([F(1), F(2)], {(1, 2): F(1, 2)})
    c.components[0].parameters["phase"] = "30"
    inf = solve_rps_acoplada(c, 1, mut)
    assert not inf.exacto and any("sin segundo camino" in x for x in inf.comprobaciones)
    # y con la fase en un eje sí lo hay
    c.components[0].parameters["phase"] = "90"
    assert solve_rps_acoplada(c, 1, mut).exacto
