# SPDX-License-Identifier: MIT
"""CI-2: el barrido con rupturas de la caracteristica vo(vi) (§4.6, punto 7).

El spec pide la **caracteristica de transferencia** de un circuito con diodos:
un barrido en ``vi`` con deteccion de los **puntos de ruptura** (donde el estado
del diodo cambia) y la tabla ``intervalo de vi -> estado -> vo(vi)``.

Los oráculos son **a mano** ✓:

* con ``vi = 2 mA``, el diodo (modelo Vγ = 0,7 V) conduce y la tension del
  nodo es **exactamente 0,7 V** ✓; la corriente del diodo es la del generador
  menos la de la resistencia en paralelo ✓;
* el **punto de ruptura** está donde la corriente del diodo cruza cero ✓, es
  decir donde ``vo = Vγ`` ✓ y la resistencia en paralelo se lleva toda la
  corriente: ``vi = Vγ/R = 0,7 mA`` ✓.
"""

from __future__ import annotations

from decimal import Decimal
from fractions import Fraction

import pytest

from academic_core.domain.engineering.circuit import Circuit, Component
from academic_core.domain.engineering.circuits.tramos import (
    ModeloDiodo,
    barrido_caracteristica,
)
from academic_core.domain.engineering.units import parse_quantity as q

D = Decimal


def _c(*comps):
    c = Circuit("car")
    for comp in comps:
        c.add(comp)
    return c


def _r(ref, valor, a, b):
    return Component(ref, "R", q(valor), {"1": a, "2": b})


def _i(ref, valor, p, n):
    return Component(ref, "I", q(valor), {"+": p, "-": n})


def _d(ref, a, k):
    return Component(ref, "D", None, {"A": a, "K": k},
                     {"Is": q("1e-14 A"), "n": q("1.0"), "Vt": q("0.025852 V")})


def _circuito():
    # Un generador de corriente, un diodo en paralelo con una resistencia ✓.
    return _c(_i("I1", "1 mA", "a", "0"), _d("D1", "a", "0"),
              _r("R1", "1 kohm", "a", "0"))


def _modelos():
    return {"D1": ModeloDiodo(ref="D1", kind="VGAMMA", vgamma=Fraction(7, 10))}


def _barrido(valores):
    return barrido_caracteristica(_circuito(), _modelos(), "I1", "a",
                                  [D(v) for v in valores], ref_corriente="D1")


def test_el_barrido_da_la_tension_del_nodo():
    # Con 2 mA el diodo conduce: la tension del nodo es exactamente Vγ ✓.
    sol = _barrido(["-0.001", "0", "0.0005", "0.002"])
    assert sol.status == "SOLVED"
    assert len(sol.puntos) == 4
    # Con 2 mA: vo = 0,7 V ✓ (el diodo en ON impone Vγ ✓).
    assert sol.puntos[-1].salida == D("0.7")
    # Y la corriente del diodo: la del generador menos la de R1 ✓
    # (0,7 V por 1 kΩ = 0,7 mA ✓) -> 1,3 mA ✓.
    assert sol.puntos[-1].corriente == D("0.0013")


def test_el_estado_del_diodo_cambia_con_el_signo():
    sol = _barrido(["-0.001", "0", "0.002"])
    assert sol.puntos[0].estados["D1"] == "OFF"
    assert sol.puntos[1].estados["D1"] == "OFF"
    assert sol.puntos[2].estados["D1"] == "ON"


def test_el_punto_de_ruptura_esta_donde_la_corriente_cruza_cero():
    # El diodo conduce a partir de vi = Vγ/R = 0,7 mA ✓.
    sol = _barrido(["-0.001", "0", "0.002"])
    assert len(sol.rupturas) == 1
    ruptura = sol.rupturas[0]
    assert ruptura.antes["D1"] == "OFF"
    assert ruptura.despues["D1"] == "ON"
    assert abs(ruptura.valor - D("0.0007")) < D("1e-9")


def test_la_tabla_de_intervalos_va_con_el_estado():
    sol = _barrido(["-0.001", "0", "0.002"])
    filas = sol.intervalos
    assert len(filas) == 3
    # Los dos primeros puntos estan en el intervalo 0 (antes de la ruptura) ✓
    # y el ultimo en el 1 ✓.
    assert filas[0][1] == 0 and filas[1][1] == 0
    assert filas[2][1] == 1


def test_sin_ruptura_no_hay_rupturas():
    sol = _barrido(["0.002", "0.003"])
    assert sol.rupturas == ()


def test_un_barrido_de_un_solo_valor_se_rechaza():
    from academic_core.domain.engineering.circuits.contrato import (
        EntradaInvalida,
    )
    with pytest.raises(EntradaInvalida):
        _barrido(["0.002"])


def test_una_fuente_que_no_existe_se_rechaza():
    from academic_core.domain.engineering.circuits.contrato import (
        EntradaInvalida,
    )
    with pytest.raises(EntradaInvalida):
        barrido_caracteristica(_circuito(), _modelos(), "V9", "a",
                               [D("0"), D("0.001")])
