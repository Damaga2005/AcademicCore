# SPDX-License-Identifier: MIT
"""CI-2, límite L5: el transitorio por tramos deja de rehusar el orden ≥ 2.

Lo que no se reduce a un almacenador (un C y un L, C separados por R) y la
conmutación que redistribuye carga van a `transitorio_orden_n`, que resuelve cada
tramo con el circuito transformado de Laplace y el vector de estado completo.

Oráculos independientes de Laplace:

* **forma cerrada a mano** del RLC serie (sub y sobreamortiguado);
* **exponencial de matriz** de las ecuaciones de estado escritas a mano
  (`mpmath.expm`, 40 cifras), tramo a tramo, para escaleras RC de N etapas;
* **conservación de la carga** en la redistribución entre condensadores;
* el **tres constantes** de siempre (otro motor) en un problema de orden 1.

No cubre: fuentes no DC, dependientes, diodos y acoplos en orden N (se rehúsan),
ni más incógnitas que el tope de L7.
"""

from __future__ import annotations

import math
from decimal import Decimal
from fractions import Fraction

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import transitorio as T
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.pasos import Traza
from academic_core.domain.circuits.circuits.transitorio_orden_n import (
    solve_transitorio_orden_n,
)
from academic_core.domain.circuits.mna.errors import UnsupportedElementError
from academic_core.domain.circuits.units import parse_quantity as q

F = Fraction


def comp(ref, tipo, valor, pines):
    return Component(ref, tipo, q(valor), pines)


def rlc(r_ohm, vs="10 V"):
    c = Circuit("rlc")
    c.add(comp("V1", "V", vs, {"+": "a", "-": "0"}))
    c.add(comp("R1", "R", f"{r_ohm} ohm", {"1": "a", "2": "b"}))
    c.add(comp("L1", "L", "10 mH", {"1": "b", "2": "c"}))
    c.add(comp("C1", "C", "1 uF", {"1": "c", "2": "0"}))
    return c


def valores(**kw):
    return T.EstadoInicial("valores", valores={k: F(v) for k, v in kw.items()})


def solve(tramos, ref, estado, traza=None):
    return T.solve_transitorio(tramos, ref, estado,
                               traza if traza is not None else Traza())


def cerca(a, b, rel=1e-12):
    return abs(float(a) - b) <= rel * max(1.0, abs(b))


# --------------------------------------------------------------------------- #
# RLC serie: forma cerrada a mano
# --------------------------------------------------------------------------- #

def test_rlc_subamortiguado_contra_forma_cerrada():
    tr = Traza()
    s = solve([T.Tramo(rlc(100), F(0), None)], "C1", valores(C1=0, L1=0), tr)
    assert s.almacenadores == 2 and s.exacto and s.tramos[0].tau is None
    a, wd = 5000.0, math.sqrt(1e8 - 25e6)   # α = R/2L, ωd = √(ω0² − α²)
    for t in ("0.00001", "0.0001", "0.0005", "0.002"):
        x = float(t)
        esperado = 10 * (1 - math.exp(-a * x) * (math.cos(wd * x) + a / wd * math.sin(wd * x)))
        assert cerca(s.evalua(F(t)), esperado), t
    assert s.tramos[0].xinf == 10
    # el contraste contra solve_transient se hizo (no hay lazos de C ni cortes de L)
    assert any("contra transitorio numérico" in p.regla for p in tr.pasos)


def test_rlc_sobreamortiguado_raices_racionales_y_corriente_de_la_bobina():
    # R = 250 Ω: polos en −5000 y −20000 (racionales: camino exacto)
    s = solve([T.Tramo(rlc(250), F(0), None)], "L1", valores(C1=2, L1="0.01"))
    assert s.exacto
    # i_L(t) = A e^{−5000 t} + B e^{−20000 t}; i(0) = 0,01 y
    # L·i'(0) = Vs − R·i(0) − v_C(0) = 10 − 2,5 − 2 = 5,5 → i'(0) = 550
    p1, p2 = -5000.0, -20000.0
    i0, di0 = 0.01, 550.0
    b = (di0 - p1 * i0) / (p2 - p1)
    a = i0 - b
    for t in ("0", "0.00005", "0.0003", "0.001"):
        x = float(t)
        assert cerca(s.evalua(F(t)), a * math.exp(p1 * x) + b * math.exp(p2 * x)), t


# --------------------------------------------------------------------------- #
# Escaleras RC de N etapas con conmutación: exponencial de matriz a mano
# --------------------------------------------------------------------------- #

def escalera(n, vs, rs, cs):
    c = Circuit(f"escalera{n}")
    c.add(comp("V1", "V", f"{vs} V", {"+": "n0", "-": "0"}))
    for k in range(1, n + 1):
        c.add(comp(f"R{k}", "R", f"{rs[k - 1]} ohm", {"1": f"n{k - 1}", "2": f"n{k}"}))
        c.add(comp(f"C{k}", "C", f"{cs[k - 1]} uF", {"1": f"n{k}", "2": "0"}))
    return c


def expm_escalera(n, vs, rs, cs, x0, t, mp):
    """C_k v_k' = (v_{k−1} − v_k)/R_k − (v_k − v_{k+1})/R_{k+1}, v_0 = Vs."""
    A = mp.zeros(n, n)
    b = mp.zeros(n, 1)
    for k in range(n):
        ck = mp.mpf(cs[k]) / 10 ** 6
        A[k, k] -= 1 / (mp.mpf(rs[k]) * ck)
        if k > 0:
            A[k, k - 1] += 1 / (mp.mpf(rs[k]) * ck)
        else:
            b[0] += mp.mpf(vs) / (mp.mpf(rs[0]) * ck)
        if k + 1 < n:
            A[k, k] -= 1 / (mp.mpf(rs[k + 1]) * ck)
            A[k, k + 1] += 1 / (mp.mpf(rs[k + 1]) * ck)
    xinf = -(A ** -1) * b
    x = mp.matrix([v if isinstance(v, mp.mpf) else mp.mpf(v.numerator) / v.denominator
                   for v in x0])
    return mp.expm(A * t) * (x - xinf) + xinf


@pytest.mark.parametrize("n", [2, 3, 5])
def test_escalera_rc_con_conmutacion_contra_expm(n):
    mp = pytest.importorskip("mpmath")
    mp.mp.dps = 40
    rs = [1000 * (k + 1) for k in range(n)]
    cs = [k + 1 for k in range(n)]
    t1 = F(3, 1000)
    tramos = [T.Tramo(escalera(n, 5, rs, cs), F(0), t1),
              T.Tramo(escalera(n, 0, rs, cs), t1, None)]
    x0 = [F(k, 2) for k in range(n)]
    s = solve(tramos, f"C{n}", valores(**{f"C{k + 1}": x0[k] for k in range(n)}))
    assert s.almacenadores == n
    if n >= 3:
        assert s.exacto is False  # polos irracionales: Aberth, rotulado
    x_fin1 = expm_escalera(n, 5, rs, cs, x0, mp.mpf(3) / 1000, mp)
    for t in ("0.0005", "0.003"):
        esperado = expm_escalera(n, 5, rs, cs, x0, mp.mpf(t), mp)[n - 1]
        assert abs(mp.mpf(str(s.evalua(F(t)))) - esperado) < mp.mpf("1e-25"), t
    for t in ("0.004", "0.02"):
        dt = mp.mpf(t) - mp.mpf(3) / 1000
        esperado = expm_escalera(n, 0, rs, cs, list(x_fin1), dt, mp)[n - 1]
        assert abs(mp.mpf(str(s.evalua(F(t)))) - esperado) < mp.mpf("1e-25"), t
    # el estado que pasa al tramo 1 es el de todos los condensadores
    assert set(s.tramos[1].iniciales) == {f"C{k + 1}" for k in range(n)}


# --------------------------------------------------------------------------- #
# Redistribución de carga: lo que el tres constantes rehusaba
# --------------------------------------------------------------------------- #

def test_condensador_que_entra_en_paralelo_conserva_la_carga():
    a = Circuit("descarga")
    a.add(comp("R2", "R", "1 kohm", {"1": "n", "2": "0"}))
    a.add(comp("C1", "C", "1 uF", {"1": "n", "2": "0"}))
    b = Circuit("junta")
    b.add(comp("R2", "R", "1 kohm", {"1": "n", "2": "0"}))
    b.add(comp("C1", "C", "1 uF", {"1": "n", "2": "0"}))
    b.add(comp("C2", "C", "3 uF", {"1": "n", "2": "0"}))
    t1 = F(1, 1000)
    tr = Traza()
    s = solve([T.Tramo(a, F(0), t1), T.Tramo(b, t1, None)], "C1",
              valores(C1=10, C2=2), tr)
    v1 = 10 * math.exp(-1)                      # τ = 1 ms en el tramo 0
    salto = (1e-6 * v1 + 3e-6 * 2) / 4e-6        # Q1 + Q2 = (C1 + C2)·v
    assert cerca(s.evalua(t1), v1)
    assert cerca(s.tramos[1].x0, salto)
    assert cerca(s.evalua(F(5, 1000)), salto * math.exp(-4e-3 / 4e-3))
    # C1 ∥ C2 con c.i. distintas: el numérico con ic es singular y se dice
    assert any("sin contraste numérico" in p.regla for p in tr.pasos)


# --------------------------------------------------------------------------- #
# Permanente previo de todos, y el orden 1 contra el tres constantes
# --------------------------------------------------------------------------- #

def test_permanente_previo_de_un_c_y_un_l():
    previo = Circuit("previo")
    previo.add(comp("V1", "V", "10 V", {"+": "a", "-": "0"}))
    previo.add(comp("R1", "R", "1 kohm", {"1": "a", "2": "n1"}))
    previo.add(comp("L1", "L", "10 mH", {"1": "n1", "2": "n2"}))
    previo.add(comp("R2", "R", "4 kohm", {"1": "n2", "2": "0"}))
    previo.add(comp("C1", "C", "1 uF", {"1": "n1", "2": "0"}))
    libre = Circuit("libre")
    libre.add(comp("L1", "L", "10 mH", {"1": "n1", "2": "n2"}))
    libre.add(comp("R2", "R", "4 kohm", {"1": "n2", "2": "0"}))
    libre.add(comp("C1", "C", "1 uF", {"1": "n1", "2": "0"}))
    s = solve([T.Tramo(libre, F(0), None)], "C1",
              T.EstadoInicial("permanente", circuito_previo=previo))
    assert s.tramos[0].iniciales == {"C1": F(8), "L1": F(2, 1000)}
    assert s.evalua(F(0)) == 8 or cerca(s.evalua(F(0)), 8.0)


def test_orden_uno_por_laplace_igual_que_tres_constantes():
    c = Circuit("rc")
    c.add(comp("V1", "V", "5 V", {"+": "n1", "-": "0"}))
    c.add(comp("R1", "R", "1 kohm", {"1": "n1", "2": "n2"}))
    c.add(comp("C1", "C", "1 uF", {"1": "n2", "2": "0"}))
    d = Circuit("rc0")
    d.add(comp("R1", "R", "2 kohm", {"1": "n2", "2": "0"}))
    d.add(comp("C1", "C", "1 uF", {"1": "n2", "2": "0"}))
    tramos = [T.Tramo(c, F(0), F(1, 1000)), T.Tramo(d, F(1, 1000), None)]
    tres = solve(tramos, "C1", T.EstadoInicial("valor", F(1)))
    lap = solve_transitorio_orden_n(tramos, "C1", valores(C1=1), Traza())
    assert tres.almacenadores == 1 and lap.almacenadores == 1
    for t in (F(0), F(1, 3000), F(1, 1000), F(2, 1000), F(7, 1000)):
        assert abs(tres.evalua(t) - lap.evalua(t)) < Decimal("1e-40"), t


# --------------------------------------------------------------------------- #
# Lo que se sigue rehusando, en voz alta
# --------------------------------------------------------------------------- #

def test_con_varios_almacenadores_un_solo_valor_no_basta():
    with pytest.raises(EntradaInvalida, match="sola no basta"):
        solve([T.Tramo(rlc(100), F(0), None)], "C1", T.EstadoInicial("valor", F(0)))


def test_faltan_condiciones_no_se_supone_reposo():
    with pytest.raises(EntradaInvalida, match="faltan condiciones iniciales de L1"):
        solve([T.Tramo(rlc(100), F(0), None)], "C1", valores(C1=0))


def test_bobina_con_corriente_que_sale_del_circuito():
    sin_l = Circuit("sin_l")
    sin_l.add(comp("R1", "R", "1 kohm", {"1": "c", "2": "0"}))
    sin_l.add(comp("C1", "C", "1 uF", {"1": "c", "2": "0"}))
    with pytest.raises(EntradaInvalida, match="tensión infinita"):
        solve([T.Tramo(rlc(100), F(0), F(1, 1000)), T.Tramo(sin_l, F(1, 1000), None)],
              "C1", valores(C1=0, L1=0))


def test_dependientes_en_orden_n_entran_y_el_transformador_no():
    # 2026-11-07: las dependientes entran en Laplace; una E que solo carga su
    # propia salida no cambia v_C del RLC (misma respuesta que sin ella)
    c = rlc(100)
    c.add(Component("E1", "E", q("2"), {"+": "d", "-": "0"}, {"cp": "c", "cn": "0"}))
    c.add(comp("R9", "R", "1 kohm", {"1": "d", "2": "0"}))
    con = solve([T.Tramo(c, F(0), None)], "C1", valores(C1=0, L1=0))
    sin = solve([T.Tramo(rlc(100), F(0), None)], "C1", valores(C1=0, L1=0))
    for t in (F(1, 10000), F(1, 1000)):
        assert abs(con.evalua(t) - sin.evalua(t)) < Decimal("1e-40")
    t1 = rlc(100)
    t1.add(Component("T1", "T", q("2"), {"1": "c", "2": "0", "3": "d", "4": "0"}))
    t1.add(comp("R9", "R", "1 kohm", {"1": "d", "2": "0"}))
    with pytest.raises(UnsupportedElementError, match="Laplace"):
        solve([T.Tramo(t1, F(0), None)], "C1", valores(C1=0, L1=0))


def test_permanente_previo_con_c_en_serie_flotante_se_rehusa():
    previo = Circuit("serie")
    previo.add(comp("V1", "V", "10 V", {"+": "a", "-": "0"}))
    previo.add(comp("C1", "C", "1 uF", {"1": "a", "2": "m"}))
    previo.add(comp("C2", "C", "1 uF", {"1": "m", "2": "0"}))
    previo.add(comp("R1", "R", "1 kohm", {"1": "a", "2": "0"}))
    tramo = Circuit("t")
    tramo.add(comp("R1", "R", "1 kohm", {"1": "a", "2": "m"}))
    tramo.add(comp("C1", "C", "1 uF", {"1": "a", "2": "m"}))
    tramo.add(comp("C2", "C", "1 uF", {"1": "m", "2": "0"}))
    with pytest.raises(UnsupportedElementError, match="historia|no fija"):
        solve([T.Tramo(tramo, F(0), None)], "C2",
              T.EstadoInicial("permanente", circuito_previo=previo))
