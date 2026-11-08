# SPDX-License-Identifier: MIT
"""L3 (2026-11-08): una bobina en varias `K` en el lector SPICE.

Antes, una bobina en dos `K` se rechazaba («acoplos múltiples fuera del alcance»).
Ahora el grupo conexo de bobinas acopladas se sustituye por su equivalente exacto por
modos (`spice._acopla_grupo`: L = Λ·D·Λᵀ, una bobina por modo y transformadores ideales
de razón Λ_kj). Pruebas: transitorio (con el permanente previo) contra la forma cerrada, la exportación
(vuelven las L y las K), lo no físico (matriz no semidefinida) y |k| = 1 (modo nulo).
La alterna contra el oráculo propio y contra `acoplos` está en
`test_circuits_mujal_marin_ca.py` (10.17, 10.19, 10.20 y la inductancia total).

También K dentro de `.subckt` (antes se rehusaba): contra la misma red en plano.

No cubre: la UI.
"""

from __future__ import annotations

import math
from decimal import Decimal
from fractions import Fraction as F

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import spice
from academic_core.domain.circuits.circuits import transitorio as T
from academic_core.domain.circuits.circuits.pasos import Traza
from academic_core.domain.circuits.units import parse_quantity as q

KS = ["K12 L1 L2 0.5", "K13 L1 L3 0.3", "K23 L2 L3 -0.4"]


def _serie(v):
    c = Circuit("rlc3")
    c.add(Component("V1", "V", q(f"{v} V"), {"+": "s", "-": "0"}))
    c.add(Component("R1", "R", q("10 ohm"), {"1": "s", "2": "a"}))
    c.add(Component("L1", "L", q("1 H"), {"1": "a", "2": "b"}))
    c.add(Component("L2", "L", q("4 H"), {"1": "b", "2": "d"}))
    c.add(Component("L3", "L", q("9 H"), {"1": "d", "2": "e"}))
    c.add(Component("C1", "C", q("0.01 F"), {"1": "e", "2": "0"}))
    inf = spice.InformeSpice()
    out = spice._acopla(c, KS, {}, inf)
    assert not inf.ignoradas, inf.ignoradas
    return out


def test_transitorio_rlc_serie_con_tres_bobinas_acopladas_contra_la_forma_cerrada():
    """L_total = 1 + 4 + 9 + 2·(1 + 0,9 − 2,4) = 13 H (M = k·√(Li·Lj)); RLC serie
    subamortiguado desde el reposo: v_C = 10·(1 − e^(−αt)·(cos ωd·t + α/ωd·sen ωd·t))."""
    s = T.solve_transitorio([T.Tramo(_serie(10), F(0), None)], "C1",
                            T.EstadoInicial("permanente", circuito_previo=_serie(0)), Traza())
    L, R, C = 13.0, 10.0, 0.01
    a = R / (2 * L)
    wd = math.sqrt(1 / (L * C) - a * a)
    for t in (0.3, 1.0, 2.5):
        v = 10 * (1 - math.exp(-a * t) * (math.cos(wd * t) + a / wd * math.sin(wd * t)))
        assert abs(float(s.evalua(Decimal(repr(t)))) - v) < 1e-12, t


def test_el_antes_lo_rechazaba_y_la_exportacion_vuelve_a_las_l_y_las_k():
    red = ("x\nV1 s 0 10\nR1 s a 10\nL1 a b 1\nL2 b d 4\nL3 d 0 9\n"
           + "\n".join(KS) + "\n.end\n")
    c, inf = spice.parse_spice(red)
    assert not inf.ignoradas
    assert any("equivalente exacto por modos" in a for a in inf.avisos)
    texto = spice.genera_spice(c)
    for linea in ("L1 a b 1", "L2 b d 4", "L3 d 0 9", *KS):
        assert linea in texto, (linea, texto)
    assert "T94" not in texto and "_m0" not in texto
    c2, inf2 = spice.parse_spice(texto)
    assert not inf2.ignoradas
    assert sorted(x.ref for x in c2.components) == sorted(x.ref for x in c.components)


def test_lo_no_fisico_se_rechaza_en_voz_alta():
    """k12 = k13 = 0,9 y k23 = −0,9 con tres bobinas de 1 H: la matriz de inductancias
    tiene det = 1 − 3·0,81 − 2·0,729 < 0 (no semidefinida): no es físico."""
    red = ("x\nV1 s 0 10\nR1 s a 10\nL1 a b 1\nL2 b d 1\nL3 d 0 1\n"
           "K12 L1 L2 0.9\nK13 L1 L3 0.9\nK23 L2 L3 -0.9\n.end\n")
    _c, inf = spice.parse_spice(red)
    assert len(inf.ignoradas) == 3
    assert all("semidefinida" in m for _l, m in inf.ignoradas)


def test_acoplo_perfecto_deja_un_modo_nulo_y_v2_igual_a_v1():
    """k = 1 entre L1 y L2 (1 H cada una) y L3 acoplada con k = 0,5 a las dos (con k23 = 0 no es
    semidefinida: det = −1; con k23 = 0,5 sí, singular): el modo
    nulo no lleva bobina. A mano en DC + AC no hace falta: con k = 1 y L1 = L2, las dos
    tensiones son iguales; se mira en el transitorio de un RL: L1 en serie con R a 10 V,
    L2 y L3 en vacío: v(L2) = v(L1) = 10·e^(−R·t/L1') con L1' = L1 (los secundarios no
    cargan)."""
    c = Circuit("k1")
    c.add(Component("V1", "V", q("10 V"), {"+": "s", "-": "0"}))
    c.add(Component("R1", "R", q("10 ohm"), {"1": "s", "2": "a"}))
    c.add(Component("L1", "L", q("1 H"), {"1": "a", "2": "0"}))
    c.add(Component("L2", "L", q("1 H"), {"1": "b", "2": "0"}))
    c.add(Component("R2", "R", q("1 Gohm"), {"1": "b", "2": "0"}))
    c.add(Component("L3", "L", q("4 H"), {"1": "e", "2": "0"}))
    c.add(Component("R3", "R", q("1 Gohm"), {"1": "e", "2": "0"}))
    inf = spice.InformeSpice()
    eq = spice._acopla(c, ["K12 L1 L2 1", "K13 L1 L3 0.5", "K23 L2 L3 0.5"], {}, inf)
    assert not inf.ignoradas
    modos = [x for x in eq.components if x.type == "L"]
    assert len(modos) == 2                  # 3 bobinas, un modo nulo
    from academic_core.domain.circuits.circuits.fasores import solve_fasorial
    r = solve_fasorial(eq, "1 Hz")
    va, vb, ve = (r.tensiones[n][0] for n in ("a", "b", "e"))
    assert abs(va - vb) < Decimal("1e-20") * va
    assert abs(ve - va) < Decimal("1e-6") * va       # M13·I/(L1·I)·… = 0,5·2 = 1 vez v1


def test_k_dentro_de_un_subcircuito_igual_que_la_red_plana():
    """Antes, una K dentro de `.subckt` se rehusaba. Dos instancias de un transformador
    (L1 = 4, L2 = 1, k = 0,9) contra la misma red escrita en plano (el equivalente por
    parejas de siempre): mismas tensiones a 10⁻³⁰."""
    from academic_core.domain.circuits.circuits.fasores import solve_fasorial
    sub = (".subckt TR p1 p2 s1 s2\nL1 p1 p2 4\nL2 s1 s2 1\nK1 L1 L2 0.9\n.ends\n"
           "V1 a 0 AC 1\nR1 a b 1\nX1 b 0 c 0 TR\nX2 b 0 d 0 TR\nR2 c 0 10\nR3 d 0 20\n")
    plana = ("V1 a 0 AC 1\nR1 a b 1\nLA b 0 4\nLB c 0 1\nKA LA LB 0.9\nLC b 0 4\nLD d 0 1\n"
             "KB LC LD 0.9\nR2 c 0 10\nR3 d 0 20\n")
    r = []
    for red in (sub, plana):
        c, inf = spice.parse_spice("x\n" + red + ".end\n")
        assert not inf.ignoradas, inf.ignoradas
        r.append(solve_fasorial(c, "1 Hz"))
    for n in ("b", "c", "d"):
        (m1, p1), (m2, p2) = r[0].tensiones[n], r[1].tensiones[n]
        assert abs(m1 - m2) < Decimal("1e-30") and abs(p1 - p2) < Decimal("1e-30"), n
