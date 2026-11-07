# SPDX-License-Identifier: MIT
"""CI-2, límite L7: el circuito transformado admite dependientes y op-amp ideal.

Antes, E, G, H, F y O se declaraban `UNSUPPORTED`. Ahora entran en el MNA en `s`
con el estampado de `mna/problem.py`; la corriente de control de H y F, si es la
de una L o un C, se escribe en `s` con su condición inicial.

Oráculos independientes:

* **forma cerrada a mano** (integrador ideal, Sallen-Key de ganancia 1, H
  controlada por una L con corriente inicial, G y F controladas por un C);
* el **sello** de `resolver_laplace`: el MNA exacto en `s` real (`resolver_dc`,
  otro motor, que estampa las dependientes por su cuenta); en `s` real la L y
  el C de control se miden con un amperímetro de 0 V;
* la **exponencial de matriz** de las ecuaciones de estado (`mpmath.expm`) en un
  transitorio de orden 2 con un seguidor E entre etapas.

No cubre: el transformador ideal T (sigue `UNSUPPORTED`), ni el dibujo y el grafo
simbólico en `s` (siguen sin dependientes: usan `TIPOS`, que no cambia).
"""

from __future__ import annotations

import math
from fractions import Fraction

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import laplace_circuito as LC
from academic_core.domain.circuits.circuits import transitorio as T
from academic_core.domain.circuits.circuits.pasos import Traza
from academic_core.domain.circuits.units import parse_quantity as q

F = Fraction


def comp(ref, tipo, valor, pines, par=None):
    return Component(ref, tipo, q(valor), pines, par or {})


def resuelve(c, nodo, **kw):
    r = LC.resolver_laplace(c, nodo, **kw)
    assert r.estado == "SOLVED", r.motivo
    assert r.sello is not None and r.sello.ok, r.comprobacion
    return r


def cerca(x, y, rel=1e-12):
    return abs(float(x) - y) <= rel * max(1.0, abs(y))


def rc(c, a="a", b="b", r="1 kohm", cap="1 uF"):
    c.add(comp("V1", "V", "1 V", {"+": a, "-": "0"}))
    c.add(comp("R1", "R", r, {"1": a, "2": b}))
    c.add(comp("C1", "C", cap, {"1": b, "2": "0"}))
    return c


def test_integrador_con_op_amp_ideal():
    c = Circuit("integrador")
    c.add(comp("V1", "V", "1 V", {"+": "a", "-": "0"}))
    c.add(comp("R1", "R", "1 kohm", {"1": "a", "2": "m"}))
    c.add(comp("C1", "C", "1 uF", {"1": "m", "2": "o"}))
    c.add(Component("O1", "O", None, {"+": "0", "-": "m", "o": "o"}))
    r = resuelve(c, "o")
    assert r.vs_texto == "-1000/s^2"          # −1/(R·C·s²): rampa −t/RC
    for t in ("0.001", "0.005"):
        assert cerca(r.evalua(F(t)), -float(t) * 1000)


def test_sallen_key_de_ganancia_unidad():
    c = Circuit("sk")
    c.add(comp("V1", "V", "1 V", {"+": "a", "-": "0"}))
    c.add(comp("R1", "R", "1 kohm", {"1": "a", "2": "b"}))
    c.add(comp("R2", "R", "1 kohm", {"1": "b", "2": "c"}))
    c.add(comp("C1", "C", "2 uF", {"1": "b", "2": "o"}))
    c.add(comp("C2", "C", "1 uF", {"1": "c", "2": "0"}))
    c.add(Component("E1", "E", q("1"), {"+": "o", "-": "0"}, {"cp": "c", "cn": "0"}))
    r = resuelve(c, "o")
    # H(s) = 1/(R1R2C1C2 s² + C2(R1+R2) s + 1), escalón: 5e5/(s(s² + 1000 s + 5e5))
    assert r.vs_texto == "500000/(s^3 + 1000*s^2 + 500000*s)"
    a, wd = 500.0, 500.0
    for t in ("0.0005", "0.002", "0.01"):
        x = float(t)
        esperado = 1 - math.exp(-a * x) * (math.cos(wd * x) + a / wd * math.sin(wd * x))
        assert cerca(r.evalua(F(t)), esperado), t


def test_h_controlada_por_una_bobina_con_corriente_inicial():
    c = Circuit("h")
    c.add(comp("V1", "V", "1 V", {"+": "a", "-": "0"}))
    c.add(comp("R1", "R", "1 kohm", {"1": "a", "2": "b"}))
    c.add(comp("L1", "L", "1 H", {"1": "b", "2": "0"}))
    c.add(Component("H1", "H", q("500 ohm"), {"+": "d", "-": "0"}, {"control_ref": "L1"}))
    c.add(comp("R2", "R", "1 kohm", {"1": "d", "2": "0"}))
    r = resuelve(c, "d", condiciones={"L1": F(2, 1000)})
    # i_L = 1 mA + (2 − 1) mA·e^{−1000 t}; V(d) = 500·i_L
    for t in ("0", "0.0007", "0.004"):
        x = float(t)
        assert cerca(r.evalua(F(t)), 500 * (1e-3 + 1e-3 * math.exp(-1000 * x))), t


def test_g_y_f_controladas_por_un_condensador():
    g = rc(Circuit("g"))
    g.add(Component("G1", "G", q("0.01 S"), {"+": "d", "-": "0"}, {"cp": "b", "cn": "0"}))
    g.add(comp("R2", "R", "100 ohm", {"1": "d", "2": "0"}))
    rg = resuelve(g, "d")            # J = gm·v_b hacia d: V(d) = gm·R2·v_b = v_b
    f = rc(Circuit("f"))
    f.add(Component("F1", "F", q("10"), {"+": "0", "-": "d"}, {"control_ref": "C1"}))
    f.add(comp("R2", "R", "100 ohm", {"1": "d", "2": "0"}))
    rf = resuelve(f, "d")            # V(d) = −10·R2·C·dv_b/dt = −e^{−1000 t}
    for t in ("0.0002", "0.003"):
        x = float(t)
        assert cerca(rg.evalua(F(t)), 1 - math.exp(-1000 * x)), t
        assert cerca(rf.evalua(F(t)), -math.exp(-1000 * x)), t


def test_f_encadenada_y_control_circular():
    c = rc(Circuit("cadena"))
    c.add(Component("F1", "F", q("2"), {"+": "0", "-": "d"}, {"control_ref": "C1"}))
    c.add(comp("R2", "R", "1 ohm", {"1": "d", "2": "0"}))
    c.add(Component("F2", "F", q("3"), {"+": "0", "-": "e"}, {"control_ref": "F1"}))
    c.add(comp("R3", "R", "1 ohm", {"1": "e", "2": "0"}))
    r = resuelve(c, "e")
    # i(F1, + → − por dentro) = −2·i_C; F2 entrega 3·(−2·i_C) en 0: V(e) = +6·i_C·R3
    for t in ("0.0001", "0.002"):
        x = float(t)
        assert cerca(r.evalua(F(t)), 6 * 1e-3 * math.exp(-1000 * x)), t
    lazo = Circuit("lazo")
    lazo.add(comp("V1", "V", "1 V", {"+": "a", "-": "0"}))
    lazo.add(comp("R1", "R", "1 kohm", {"1": "a", "2": "0"}))
    lazo.add(comp("C1", "C", "1 uF", {"1": "a", "2": "b"}))
    lazo.add(comp("R2", "R", "1 kohm", {"1": "b", "2": "0"}))
    lazo.add(Component("F1", "F", q("2"), {"+": "0", "-": "b"}, {"control_ref": "F2"}))
    lazo.add(Component("F2", "F", q("2"), {"+": "0", "-": "b"}, {"control_ref": "F1"}))
    assert LC.resolver_laplace(lazo, "b").estado == "INVALID_INPUT"


def test_transformador_ideal_sigue_fuera():
    c = rc(Circuit("t"))
    c.add(Component("T1", "T", q("2"), {"1": "b", "2": "0", "3": "d", "4": "0"}))
    r = LC.resolver_laplace(c, "b")
    assert r.estado == "UNSUPPORTED" and "tipo T" in r.motivo


def test_transitorio_orden_dos_con_seguidor_entre_etapas_contra_expm():
    mp = pytest.importorskip("mpmath")
    mp.mp.dps = 40
    c = Circuit("buffer")
    c.add(comp("V1", "V", "5 V", {"+": "a", "-": "0"}))
    c.add(comp("R1", "R", "1 kohm", {"1": "a", "2": "b"}))
    c.add(comp("C1", "C", "1 uF", {"1": "b", "2": "0"}))
    c.add(Component("E1", "E", q("2"), {"+": "e", "-": "0"}, {"cp": "b", "cn": "0"}))
    c.add(comp("R2", "R", "2 kohm", {"1": "e", "2": "d"}))
    c.add(comp("C2", "C", "1 uF", {"1": "d", "2": "0"}))
    s = T.solve_transitorio([T.Tramo(c, F(0), None)], "C2",
                            T.EstadoInicial("valores", valores={"C1": 1, "C2": 3}), Traza())
    assert s.almacenadores == 2
    # v1' = (5 − v1)/(R1 C1), v2' = (2 v1 − v2)/(R2 C2)
    A = mp.matrix([[-1000, 0], [1000, -500]])
    b = mp.matrix([5000, 0])
    xinf = -(A ** -1) * b
    for t in ("0.0004", "0.003", "0.01"):
        x = mp.expm(A * mp.mpf(t)) * (mp.matrix([1, 3]) - xinf) + xinf
        assert abs(mp.mpf(str(s.evalua(F(t)))) - x[1]) < mp.mpf("1e-25"), t
