# SPDX-License-Identifier: MIT
"""CI-2, límite L5/L6: N almacenadores en serie/paralelo se reducen a uno.

Antes, `transitorio.py` rehusaba cualquier segundo C o L aunque fuera
reducible («dos almacenadores es orden 2»). Ahora se reducen, sin tope de N.

Oráculos independientes de la reducción:

* **forma cerrada a mano**: `τ = R·Ceq` / `L_eq/R` y `x(t) = x∞ + (x0 − x∞)·e^(−t/τ)`
  con `Ceq` y `Leq` calculados en la prueba, no por el módulo;
* **el circuito transformado de Laplace** (`laplace_circuito.resolver_laplace`)
  sobre el circuito **original sin reducir**: otro motor (MNA en `s` con
  funciones racionales exactas) que ve cada condensador por separado;
* el camino certificado de **un solo almacenador** con el valor equivalente
  (para el senoidal y el de diodos): misma fórmula, mismos números.

Lo que estas pruebas no cubren: reducción con fuentes dependientes dentro del
grupo (no se fusionan), redes que no son serie/paralelo (puente, estrella:
siguen rehusadas como orden ≥ 2) y N mayores que 40.
"""

from __future__ import annotations

from decimal import Decimal
from fractions import Fraction

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import laplace_circuito as LC
from academic_core.domain.circuits.circuits import transitorio as T
from academic_core.domain.circuits.circuits import transitorio_senoidal as TS
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida, con_precision
from academic_core.domain.circuits.circuits.invariantes import InvarianteRota
from academic_core.domain.circuits.circuits.pasos import Traza
from academic_core.domain.circuits.circuits.reduccion_almacenadores import (
    Grupo, Reduccion, reduce_almacenadores, verifica_grupo,
)
from academic_core.domain.circuits.circuits.tramos import ModeloDiodo
from academic_core.domain.circuits.units import Quantity, parse_quantity as q, parse_unit

R = Fraction(1000)
V = Fraction(5)


def comp(ref, tipo, valor, pines, params=None):
    if valor is None:
        return Component(ref, tipo, None, pines)
    return Component(ref, tipo, q(valor), pines, params or {})


def fuente_r():
    c = Circuit("base")
    c.add(comp("V1", "V", "5 V", {"+": "n1", "-": "0"}))
    c.add(comp("R1", "R", "1 kohm", {"1": "n1", "2": "n2"}))
    return c


def solve(c, ref, x0=Fraction(0), traza=None):
    return T.solve_transitorio([T.Tramo(c, Fraction(0), None)], ref,
                               T.EstadoInicial("valor", x0),
                               traza if traza is not None else Traza())


def mano(tau, x0, xinf, t):
    with con_precision():
        td = Decimal(t.numerator) / Decimal(t.denominator)
        ta = Decimal(tau.numerator) / Decimal(tau.denominator)
        xi = Decimal(xinf.numerator) / Decimal(xinf.denominator)
        x0d = Decimal(x0.numerator) / Decimal(x0.denominator)
        return xi + (x0d - xi) * (-td / ta).exp()


def instantes(tau):
    return [tau / 4, tau, 3 * tau]


def laplace_v(c, nodo, t):
    r = LC.resolver_laplace(c, nodo)
    assert r.estado == "SOLVED", r.motivo
    return Decimal(r.evalua(t))


# --------------------------------------------------------------------------- #
# C en paralelo: N = 2, 5, 40 (orientaciones mezcladas)
# --------------------------------------------------------------------------- #

@pytest.mark.parametrize("n", [2, 5, 40])
def test_n_condensadores_en_paralelo(n):
    c = fuente_r()
    for k in range(1, n + 1):
        pines = {"1": "n2", "2": "0"} if k % 2 else {"1": "0", "2": "n2"}
        c.add(comp(f"C{k}", "C", "1 uF", pines))
    traza = Traza()
    sol = solve(c, "C1", traza=traza)
    tau = R * n * Fraction(1, 10**6)
    assert sol.tramos[0].tau == tau
    assert sol.tramos[0].xinf == V
    assert sol.x_es_de_ref is True
    assert sol.reduccion.count("∥") == n - 1
    for t in instantes(tau):
        assert abs(sol.evalua(t) - mano(tau, Fraction(0), V, t)) < Decimal("1e-40")
    if n <= 5:  # Laplace sobre el circuito original (3 incógnitas en s)
        for t in instantes(tau):
            assert abs(sol.evalua(t) - laplace_v(c, "n2", t)) < Decimal("1e-30")
    assert any("contra el grupo original" in p.regla for p in traza.pasos)


# --------------------------------------------------------------------------- #
# C en serie: N = 2, 3, 6 (con un elemento al revés)
# --------------------------------------------------------------------------- #

@pytest.mark.parametrize("n", [2, 3, 6])
def test_n_condensadores_en_serie(n):
    c = fuente_r()
    nudos = ["n2"] + [f"m{k}" for k in range(1, n)] + ["0"]
    for k in range(n):
        a, b = nudos[k], nudos[k + 1]
        pines = {"1": b, "2": a} if k == 1 else {"1": a, "2": b}
        c.add(comp(f"C{k + 1}", "C", "3 uF", pines))
    sol = solve(c, "C1")
    ceq = Fraction(3, 10**6) / n
    tau = R * ceq
    assert sol.tramos[0].tau == tau
    assert sol.x_es_de_ref is False  # x es la tensión del grupo, no la de C1
    for t in instantes(tau):
        esperado = mano(tau, Fraction(0), V, t)
        assert abs(sol.evalua(t) - esperado) < Decimal("1e-40")
        # Laplace ve los N condensadores por separado y sus nudos internos
        assert abs(sol.evalua(t) - laplace_v(c, "n2", t)) < Decimal("1e-30")


def test_anidado_paralelo_en_serie_es_exacto():
    c = fuente_r()
    c.add(comp("C1", "C", "1 uF", {"1": "n2", "2": "a"}))
    c.add(comp("C2", "C", "1 uF", {"1": "n2", "2": "a"}))
    c.add(comp("C3", "C", "1 uF", {"1": "a", "2": "0"}))
    sol = solve(c, "C3", x0=Fraction(1))
    # (1 µ + 1 µ) en serie con 1 µ = 2/3 µF: τ = 2/3 ms, exacto
    assert sol.tramos[0].tau == Fraction(1, 1500)
    assert sol.reduccion == "(C1 ∥ C2) + C3"
    for t in instantes(Fraction(1, 1500)):
        assert abs(sol.evalua(t) - mano(Fraction(1, 1500), Fraction(1), V, t)) < Decimal("1e-40")


# --------------------------------------------------------------------------- #
# L en serie y en paralelo
# --------------------------------------------------------------------------- #

def test_bobinas_en_serie_y_paralelo():
    c = fuente_r()
    c.add(comp("L1", "L", "2 mH", {"1": "n2", "2": "a"}))
    c.add(comp("L2", "L", "2 mH", {"1": "a", "2": "b"}))
    c.add(comp("L3", "L", "4 mH", {"1": "b", "2": "0"}))
    c.add(comp("L4", "L", "4 mH", {"1": "0", "2": "b"}))  # al revés
    sol = solve(c, "L1")
    leq = Fraction(4, 1000) + Fraction(4 * 4, 8) / 1000   # 2+2 en serie con 4∥4
    tau = leq / R
    assert sol.tramos[0].tau == tau == Fraction(3, 500000)
    assert sol.tramos[0].xinf == V / R
    assert sol.x_es_de_ref is True  # L1 está en la serie: su corriente es la del grupo
    for t in instantes(tau):
        assert abs(sol.evalua(t) - mano(tau, Fraction(0), V / R, t)) < Decimal("1e-40")
        # v(n2) = V − R·i en el circuito original, por Laplace
        assert abs((V - R * Fraction(sol.evalua(t))) - Fraction(laplace_v(c, "n2", t))) < Fraction(1, 10**25)


def test_x_es_de_ref_solo_cuando_la_magnitud_es_comun():
    c = fuente_r()
    c.add(comp("L1", "L", "1 mH", {"1": "n2", "2": "0"}))
    c.add(comp("L2", "L", "1 mH", {"1": "n2", "2": "0"}))
    assert solve(c, "L1").x_es_de_ref is False  # L en paralelo: se reparte la corriente


# --------------------------------------------------------------------------- #
# Lo que no se reduce va al orden N (antes se rehusaba)
# --------------------------------------------------------------------------- #

def test_un_c_y_un_l_no_se_reducen():
    c = fuente_r()
    c.add(comp("C1", "C", "1 uF", {"1": "n2", "2": "0"}))
    c.add(comp("L1", "L", "1 mH", {"1": "n2", "2": "0"}))
    with pytest.raises(EntradaInvalida, match="sola no basta"):  # va a orden N
        solve(c, "C1")


def test_nudo_interno_con_otra_conexion_no_es_serie():
    c = fuente_r()
    c.add(comp("C1", "C", "1 uF", {"1": "n2", "2": "a"}))
    c.add(comp("C2", "C", "1 uF", {"1": "a", "2": "0"}))
    c.add(comp("R2", "R", "1 kohm", {"1": "a", "2": "0"}))
    with pytest.raises(EntradaInvalida, match="sola no basta"):  # va a orden N
        solve(c, "C1")


def test_elemento_con_ic_propio_no_se_fusiona():
    c = fuente_r()
    c.add(comp("C1", "C", "1 uF", {"1": "n2", "2": "0"}))
    c.add(comp("C2", "C", "1 uF", {"1": "n2", "2": "0"},
               {"ic": Quantity(Decimal(1), parse_unit("V"))}))
    with pytest.raises(EntradaInvalida, match="sola no basta"):  # va a orden N
        solve(c, "C1")


def test_el_grupo_no_puede_cambiar_entre_tramos():
    a = fuente_r()
    a.add(comp("C1", "C", "1 uF", {"1": "n2", "2": "0"}))
    a.add(comp("C2", "C", "1 uF", {"1": "n2", "2": "0"}))
    b = fuente_r()
    b.add(comp("C1", "C", "1 uF", {"1": "n2", "2": "0"}))
    # 2026-11-07: ya no se rehúsa; va a orden N (la carga se redistribuye, ver
    # test_circuits_ci2_transitorio_orden_n.py), que pide todas las condiciones
    with pytest.raises(EntradaInvalida, match="sola no basta"):
        T.solve_transitorio([T.Tramo(a, Fraction(0), Fraction(1, 1000)),
                             T.Tramo(b, Fraction(1, 1000), None)], "C1",
                            T.EstadoInicial("valor", Fraction(0)), Traza())


def test_sin_grupo_el_circuito_no_se_toca():
    c = fuente_r()
    c.add(comp("C1", "C", "1 uF", {"1": "n2", "2": "0"}))
    red = reduce_almacenadores(c, "C1")
    assert red.circuito is c and not red.reducido
    assert solve(c, "C1").reduccion is None


# --------------------------------------------------------------------------- #
# El segundo camino detecta una reducción equivocada
# --------------------------------------------------------------------------- #

def test_verifica_grupo_rechaza_un_valor_equivocado():
    c = fuente_r()
    c.add(comp("C1", "C", "2 uF", {"1": "n2", "2": "0"}))
    c.add(comp("C2", "C", "3 uF", {"1": "n2", "2": "0"}))
    red = reduce_almacenadores(c, "C1")
    verifica_grupo(red)  # el bueno pasa
    g = red.grupo
    malo = Grupo(g.tipo, g.forma, g.a, g.b, Fraction(6, 5) / 10**6, hijos=g.hijos)  # serie en vez de ∥
    with pytest.raises(InvarianteRota, match="no reproduce la impedancia"):
        verifica_grupo(Reduccion(red.circuito, malo, red.original))


# --------------------------------------------------------------------------- #
# Las otras dos entradas: senoidal y con diodos
# --------------------------------------------------------------------------- #

def _sine():
    return {"wave": {"type": "sine", "vo": q("0 V"), "va": q("2 V"),
                     "freq": Decimal(1000), "td": Decimal(0)}}


def test_senoidal_con_tres_c_en_paralelo_es_el_de_uno_equivalente():
    def red(n_c, valor):
        k = Circuit("rc")
        k.add(Component("V1", "V", q("0 V"), {"+": "in", "-": "0"}, _sine()))
        k.add(comp("R1", "R", "1 kohm", {"1": "in", "2": "out"}))
        for i in range(1, n_c + 1):
            k.add(comp(f"C{i}", "C", valor, {"1": "out", "2": "0"}))
        return k
    tres = TS.solve_transitorio_senoidal(red(3, "100 nF"), "C1",
                                         T.EstadoInicial("valor", Fraction(1, 2)))
    uno = TS.solve_transitorio_senoidal(red(1, "300 nF"), "C1",
                                        T.EstadoInicial("valor", Fraction(1, 2)))
    assert tres.tau == uno.tau and tres.reduccion == "C1 ∥ C2 ∥ C3"
    for t in (Fraction(1, 10**4), Fraction(1, 10**3), Fraction(5, 10**3)):
        assert abs(tres.evalua(t) - uno.evalua(t)) < Decimal("1e-40")


def test_con_diodos_dos_c_en_paralelo_es_el_de_uno_equivalente():
    def clamp(cs):
        c = Circuit("clamp")
        c.add(comp("V1", "V", "5 V", {"+": "n1", "-": "0"}))
        c.add(comp("R1", "R", "1 kohm", {"1": "n1", "2": "n2"}))
        for i, v in enumerate(cs, 1):
            c.add(comp(f"C{i}", "C", v, {"1": "n2", "2": "0"}))
        c.add(comp("D1", "D", None, {"A": "n2", "K": "0"}))
        return c
    m = {"D1": ModeloDiodo("D1", "VGAMMA", Fraction(7, 10))}
    dos = T.solve_con_diodos([T.Tramo(clamp(["1 uF", "1 uF"]), Fraction(0), None)], "C1",
                             m, T.EstadoInicial("valor", Fraction(0)), Traza())
    uno = T.solve_con_diodos([T.Tramo(clamp(["2 uF"]), Fraction(0), None)], "C1",
                             m, T.EstadoInicial("valor", Fraction(0)), Traza())
    assert dos.reduccion == "C1 ∥ C2"
    assert [r.estados for r in dos.tramos] == [r.estados for r in uno.tramos]
    assert dos.tramos[0].t_fin == uno.tramos[0].t_fin
    assert dos.evalua(Fraction(1, 1000)) == uno.evalua(Fraction(1, 1000))
