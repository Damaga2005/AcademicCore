# SPDX-License-Identifier: MIT
"""L7 (2026-11-09, duodécima tanda): circuito transformado de Laplace con diodos a
tramos (`laplace_circuito.resolver_laplace_con_diodos`).

Oráculos **a mano** (V(s) escrita en sympy; no usan el MNA del motor):

* fuente de 5 V → diodo (Vγ = 0,7 V) → R1 → C a masa, desde 0 V: el diodo conduce
  siempre, V(s) = 4,3/(s·(1 + s·R1·C));
* lo mismo con R2 en paralelo con la C: V(s) = (4,3·k)/(s·(1 + s·C·R1‖R2)),
  k = R2/(R1 + R2); con Vγ + Rs, R1 → R1 + Rs;
* fuente de −5 V (diodo en inversa siempre) y C desde 2 V con R2: el diodo no
  conduce nunca, V(s) = 2/(s + 1/(R2·C));
* C desde 6 V con R2: el diodo pasa de OFF a ON en t* = R2·C·ln(6/4,3) (a mano):
  no hay una V(s) única y se rehúsa con ese instante;
* sin almacenadores: V(s) = V_dc/s con V_dc del divisor a mano;

* Zener (Vz = 5,1 V, Rz = 100 Ω) en paralelo con la C tras R1 desde 12 V (decimocuarta
  tanda): desde 6 V queda en ruptura siempre, V(s) = v∞/s + (6 − v∞)/(s + 1/(C·R1‖Rz))
  con v∞ = (12/R1 + Vz/Rz)/(1/R1 + 1/Rz) = 63/11 V; desde 0 V entra en ruptura en
  t* = −R1·C·ln(1 − 5,1/12) y con la fuente a 0 V sale de ella en
  t* = ln((6 − v∞)/(5,1 − v∞))·C·R1‖Rz, v∞ = 51/11 V (rehusados con ese instante);

y x(t) contra la forma cerrada. No cubre: diodos con transistores, ondas no escalón.
"""

from __future__ import annotations

import math
from decimal import Decimal
from fractions import Fraction as F

import pytest
import sympy as sp

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import laplace_circuito as LC
from academic_core.domain.circuits.circuits import tramos as T
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.units import parse_quantity as q

S = sp.Symbol("s")
R1, C1, R2 = sp.Rational(1000), sp.Rational(1, 10 ** 6), sp.Rational(10000)
VG = {"D1": T.ModeloDiodo("D1", "VGAMMA", F(7, 10))}


def red(vfuente="5 V", r2=None):
    c = Circuit("rd")
    c.add(Component("V1", "V", q(vfuente), {"+": "a", "-": "0"}))
    c.add(Component("D1", "D", None, {"A": "a", "K": "b"}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "b", "2": "o"}))
    c.add(Component("C1", "C", q("1 uF"), {"1": "o", "2": "0"}))
    if r2:
        c.add(Component("R2", "R", q(r2), {"1": "o", "2": "0"}))
    return c


def _vs(inf) -> sp.Expr:
    return sp.cancel(sp.sympify(inf.vs_texto.replace("^", "**"), locals={"s": S}))


def test_conduce_siempre_carga_del_c():
    inf = LC.resolver_laplace_con_diodos(red(), "o", VG)
    assert inf.ok
    ref = sp.Rational(43, 10) / (S * (1 + S * R1 * C1))
    assert sp.cancel(_vs(inf) - ref) == 0
    assert "D1': 'ON'" in inf.comprobacion and "cola" in inf.comprobacion
    for t in ("0.0001", "0.001", "0.005"):
        x = 4.3 * (1 - math.exp(-float(t) / 1e-3))
        assert abs(float(inf.evalua(F(t))) - x) < 1e-12


def test_con_r2_y_con_rs_a_mano():
    inf = LC.resolver_laplace_con_diodos(red(r2="10 kohm"), "o", VG)
    par = R1 * R2 / (R1 + R2)
    ref = sp.Rational(43, 10) * R2 / (R1 + R2) / (S * (1 + S * C1 * par))
    assert sp.cancel(_vs(inf) - ref) == 0
    rs = {"D1": T.ModeloDiodo("D1", "VGAMMA_RS", F(7, 10), rs=F(500))}
    inf = LC.resolver_laplace_con_diodos(red(r2="10 kohm"), "o", rs)
    r1 = R1 + 500
    par = r1 * R2 / (r1 + R2)
    ref = sp.Rational(43, 10) * R2 / (r1 + R2) / (S * (1 + S * C1 * par))
    assert sp.cancel(_vs(inf) - ref) == 0


def test_en_inversa_no_conduce_nunca():
    inf = LC.resolver_laplace_con_diodos(red("-5 V", "10 kohm"), "o", VG, {"C1": F(2)})
    ref = 2 / (S + 1 / (R2 * C1))
    assert sp.cancel(_vs(inf) - ref) == 0
    assert "D1': 'OFF'" in inf.comprobacion


def test_cambio_de_estado_se_rehusa_con_el_instante():
    with pytest.raises(EntradaInvalida, match="cambian de estado") as e:
        LC.resolver_laplace_con_diodos(red(r2="10 kohm"), "o", VG, {"C1": F(6)})
    t_mano = 1e-2 * math.log(6 / 4.3)
    t_msg = float(str(e.value).split("t = ")[1].split(" s")[0])
    assert abs(t_msg - t_mano) < 1e-12 * t_mano
    assert "OFF" in str(e.value) and "ON" in str(e.value)


def test_sin_almacenadores():
    c = Circuit("r")
    c.add(Component("V1", "V", q("5 V"), {"+": "a", "-": "0"}))
    c.add(Component("D1", "D", None, {"A": "a", "K": "b"}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "b", "2": "o"}))
    c.add(Component("R2", "R", q("3 kohm"), {"1": "o", "2": "0"}))
    inf = LC.resolver_laplace_con_diodos(c, "o", VG)
    assert sp.cancel(_vs(inf) - sp.Rational(43, 10) * 3 / 4 / S) == 0
    c2 = Circuit("r2")
    for comp in c.components:
        c2.add(Component(comp.ref, comp.type, q("-5 V") if comp.ref == "V1" else comp.value,
                         comp.pins))
    assert _vs(LC.resolver_laplace_con_diodos(c2, "o", VG)) == 0


def test_entradas_invalidas():
    with pytest.raises(EntradaInvalida, match="sin diodos"):
        LC.resolver_laplace_con_diodos(red(), "o", {})
    # el camino sin diodos sigue rehusando el D (no lo trata como un cable)
    inf = LC.resolver_laplace(red(), "o")
    assert not inf.ok


def test_cola_sin_certificar_se_rehusa(monkeypatch):
    """Un solo segmento certificado solo hasta t (el resto «bajo demanda»): no se sabe
    si el diodo cambia después, así que no hay V(s) para todo t ≥ 0 (falla cerrado).
    Se inyecta ese resultado del transitorio (un caso físico así no está a mano)."""
    from academic_core.domain.circuits.circuits import transitorio_ondas as TO
    from academic_core.domain.circuits.circuits.transitorio import (
        SolucionTransitorio, TramoResuelto,
    )

    def falso(tramos, ref, estado, traza=None, modelos=None, verifica=True):
        tr = TramoResuelto(F(0), F(1, 100), None, None, Decimal(0), None, "", {"D1": "ON"})
        return SolucionTransitorio(ref, "C", "V", [tr])
    monkeypatch.setattr(TO, "a_tramos", falso)
    with pytest.raises(EntradaInvalida, match="la cola no se certifica"):
        LC.resolver_laplace_con_diodos(red(), "o", VG)


def red_zener(vfuente="12 V"):
    c = Circuit("z")
    c.add(Component("V1", "V", q(vfuente), {"+": "a", "-": "0"}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "a", "2": "o"}))
    c.add(Component("C1", "C", q("1 uF"), {"1": "o", "2": "0"}))
    c.add(Component("D1", "D", None, {"A": "0", "K": "o"}))
    return c


ZENER = {"D1": T.ModeloDiodo("D1", "ZENER", F(7, 10), rs=F(100), vz=F(51, 10))}
RP = sp.Rational(1000 * 100, 1100)


def _t_msg(e) -> float:
    return float(str(e.value).split("t = ")[1].split(" s")[0])


def test_zener_en_ruptura_siempre_a_mano():
    inf = LC.resolver_laplace_con_diodos(red_zener(), "o", ZENER, {"C1": F(6)})
    assert inf.ok and "D1': 'BRK'" in inf.comprobacion
    vinf = (sp.Rational(12, 1000) + sp.Rational(51, 1000)) / (sp.Rational(1, 1000) + sp.Rational(1, 100))
    assert vinf == sp.Rational(63, 11)
    ref = vinf / S + (6 - vinf) / (S + 1 / (C1 * RP))
    assert sp.cancel(_vs(inf) - ref) == 0
    for t in ("0.00005", "0.0002", "0.001"):
        x = 63 / 11 + (6 - 63 / 11) * math.exp(-float(t) * 11000)
        assert abs(float(inf.evalua(F(t))) - x) < 1e-12


def test_zener_entra_y_sale_de_la_ruptura_se_rehusa():
    with pytest.raises(EntradaInvalida, match="cambian de estado") as e:
        LC.resolver_laplace_con_diodos(red_zener(), "o", ZENER)
    t_mano = -1e-3 * math.log(1 - 5.1 / 12)
    assert abs(_t_msg(e) - t_mano) < 1e-12 * t_mano and "BRK" in str(e.value)
    with pytest.raises(EntradaInvalida, match="cambian de estado") as e:
        LC.resolver_laplace_con_diodos(red_zener("0 V"), "o", ZENER, {"C1": F(6)})
    vinf = 51 / 11
    t_mano = math.log((6 - vinf) / (5.1 - vinf)) / 11000
    assert abs(_t_msg(e) - t_mano) < 1e-12 * t_mano
    assert "{'D1': 'BRK'} → {'D1': 'OFF'}" in str(e.value)
