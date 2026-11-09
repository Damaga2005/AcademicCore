# SPDX-License-Identifier: MIT
"""CI-2 ola 1 (§4.7): transitorios de primer orden con conmutación.

Cada tramo se comprueba contra el numérico con su `ic` (misma EDO, misma
condición) y contra el canónico `rc_escalon` resuelto a mano; la Rth sale
del Thevenin certificado y el permanente del puerto (Thevenin/Norton, que
es lo que no flota). Los rechazos dicen a dónde ir (orden 2 → Laplace).
"""

from __future__ import annotations

from decimal import Decimal
from fractions import Fraction

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import transitorio as T
from academic_core.domain.circuits.circuits import canonicos as K
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.pasos import Traza
from academic_core.domain.circuits.units import parse_quantity as q


def comp(ref, tipo, valor, pines):
    return Component(ref, tipo, q(valor), pines)


def rc_carga():
    c = Circuit("rc")
    c.add(comp("V1", "V", "5 V", {"+": "n1", "-": "0"}))
    c.add(comp("R1", "R", "1 kohm", {"1": "n1", "2": "n2"}))
    c.add(comp("C1", "C", "1 uF", {"1": "n2", "2": "0"}))
    return c


def test_rc_carga_contra_canonico():
    t = Traza()
    sol = T.solve_transitorio(
        [T.Tramo(rc_carga(), Fraction(0), None)], "C1",
        T.EstadoInicial("valor", Fraction(0)), t)
    tr = sol.tramos[0]
    assert (tr.tau, tr.xinf) == (Fraction(1, 1000), Fraction(5))
    mano = K.busca("rc_escalon").resuelve()["v_tau"]
    assert str(sol.evalua(Fraction(1, 1000)))[:25] == str(mano)[:25]
    assert any(p.fase == "VERIFY" for p in t.pasos)


def test_rc_descarga_desde_5V():
    c = Circuit("desc")
    c.add(comp("R1", "R", "2 kohm", {"1": "n1", "2": "0"}))
    c.add(comp("C1", "C", "1 uF", {"1": "n1", "2": "0"}))
    t = Traza()
    sol = T.solve_transitorio(
        [T.Tramo(c, Fraction(0), None)], "C1",
        T.EstadoInicial("valor", Fraction(5)), t)
    tr = sol.tramos[0]
    assert (tr.tau, tr.xinf) == (Fraction(1, 500), Fraction(0))
    # en τ cae a 5/e
    v = sol.evalua(Fraction(1, 500))
    assert abs(v - Decimal(5) / Decimal(1).exp()) < Decimal("1e-12")


def test_rl_carga():
    c = Circuit("rl")
    c.add(comp("V1", "V", "12 V", {"+": "n1", "-": "0"}))
    c.add(comp("R1", "R", "4 ohm", {"1": "n1", "2": "n2"}))
    c.add(comp("L1", "L", "2 H", {"1": "n2", "2": "0"}))
    sol = T.solve_transitorio(
        [T.Tramo(c, Fraction(0), None)], "L1",
        T.EstadoInicial("valor", Fraction(0)), Traza())
    tr = sol.tramos[0]
    assert (tr.tau, tr.xinf) == (Fraction(1, 2), Fraction(3))
    assert sol.evalua(Fraction(1, 2)) > 0  # sube hacia 3


def test_rth_por_divisor():
    c = Circuit("div")
    c.add(comp("V1", "V", "12 V", {"+": "n1", "-": "0"}))
    c.add(comp("R1", "R", "2 kohm", {"1": "n1", "2": "n2"}))
    c.add(comp("R2", "R", "4 kohm", {"1": "n2", "2": "0"}))
    c.add(comp("C1", "C", "1 uF", {"1": "n2", "2": "0"}))
    sol = T.solve_transitorio(
        [T.Tramo(c, Fraction(0), None)], "C1",
        T.EstadoInicial("valor", Fraction(0)), Traza())
    tr = sol.tramos[0]
    assert tr.rth == Fraction(4000, 3)  # 2k//4k
    assert tr.xinf == Fraction(8)  # divisor en vacío


def test_conmutacion_con_continuidad():
    d = Circuit("desc2")
    d.add(comp("R2", "R", "2 kohm", {"1": "n2", "2": "0"}))
    d.add(comp("C1", "C", "1 uF", {"1": "n2", "2": "0"}))
    t = Traza()
    sol = T.solve_transitorio(
        [T.Tramo(rc_carga(), Fraction(0), Fraction(5, 1000)),
         T.Tramo(d, Fraction(5, 1000), None)],
        "C1", T.EstadoInicial("valor", Fraction(0)), t)
    v5 = sol.evalua(Fraction(5, 1000))
    assert v5 > Decimal(4.9) and v5 < Decimal(5)  # casi cargado
    # el segundo tramo arranca exactamente donde acaba el primero
    assert sol.tramos[1].x0 == v5
    assert sol.tramos[1].tau == Fraction(1, 500)
    assert sol.tramos[1].xinf == 0
    assert sol.evalua(Fraction(6, 1000)) < v5  # descargando


def test_permanente_previo():
    d = Circuit("desc3")
    d.add(comp("R2", "R", "2 kohm", {"1": "n2", "2": "0"}))
    d.add(comp("C1", "C", "1 uF", {"1": "n2", "2": "0"}))
    sol = T.solve_transitorio(
        [T.Tramo(d, Fraction(0), None)], "C1",
        T.EstadoInicial("permanente", circuito_previo=rc_carga()), Traza())
    assert sol.tramos[0].x0 == Decimal(5)  # venía cargado a 5 V


def test_dos_almacenadores_es_orden_dos():
    # 2026-11-07: el orden 2 ya no se rehúsa; va a transitorio_orden_n (Laplace
    # por tramos), que exige la condición inicial de cada almacenador
    c = rc_carga()
    c.add(comp("C2", "C", "1 uF", {"1": "n1", "2": "0"}))
    with pytest.raises(EntradaInvalida, match="sola no basta"):
        T.solve_transitorio([T.Tramo(c, Fraction(0), None)], "C1",
                            T.EstadoInicial("valor", Fraction(0)), Traza())
    sol = T.solve_transitorio(
        [T.Tramo(c, Fraction(0), None)], "C1",
        T.EstadoInicial("valores", valores={"C1": 0, "C2": 0}), Traza())
    assert sol.almacenadores == 2


def test_tramos_con_hueco_fallan():
    with pytest.raises(EntradaInvalida):
        T.solve_transitorio(
            [T.Tramo(rc_carga(), Fraction(0), Fraction(1, 1000)),
             T.Tramo(rc_carga(), Fraction(2, 1000), None)],
            "C1", T.EstadoInicial("valor", Fraction(0)), Traza())


def test_sin_tramos_falla():
    with pytest.raises(EntradaInvalida):
        T.solve_transitorio([], "C1", T.EstadoInicial("valor", Fraction(0)),
                            Traza())


def test_elemento_que_no_existe_falla():
    with pytest.raises(EntradaInvalida):
        T.solve_transitorio([T.Tramo(rc_carga(), Fraction(0), None)], "C9",
                            T.EstadoInicial("valor", Fraction(0)), Traza())


def test_t_fuera_de_tramos_falla():
    sol = T.solve_transitorio(
        [T.Tramo(rc_carga(), Fraction(0), Fraction(1, 1000))], "C1",
        T.EstadoInicial("valor", Fraction(0)), Traza())
    with pytest.raises(EntradaInvalida):
        sol.evalua(Fraction(2, 1000))


def test_t_float_se_rechaza():
    sol = T.solve_transitorio(
        [T.Tramo(rc_carga(), Fraction(0), None)], "C1",
        T.EstadoInicial("valor", Fraction(0)), Traza())
    with pytest.raises(EntradaInvalida):
        sol.evalua(0.001)


def test_la_traza_cuenta_el_metodo():
    t = Traza()
    T.solve_transitorio([T.Tramo(rc_carga(), Fraction(0), None)], "C1",
                        T.EstadoInicial("valor", Fraction(0)), t)
    fases = [p.fase for p in t.pasos]
    for f in ("ASSUME", "FORMULATE", "SOLVE", "VERIFY"):
        assert f in fases
    t2 = Traza()
    T.solve_transitorio([T.Tramo(rc_carga(), Fraction(0), None)], "C1",
                        T.EstadoInicial("valor", Fraction(0)), t2)
    assert t.digest() == t2.digest()
