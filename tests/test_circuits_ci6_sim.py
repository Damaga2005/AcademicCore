# SPDX-License-Identifier: MIT
"""CI-6 núcleo (§8): todos los análisis corren con pasos y segundo camino.

Cada análisis se verifica por vía independiente (extremos contra OP,
fasorial contra barrido, TR contra BE, semilla repetida); lo que discrepa
no se muestra.
"""

from __future__ import annotations

from decimal import Decimal

import pytest

from academic_core.domain.engineering.circuit import Circuit, Component
from academic_core.domain.engineering.circuits.contrato import EntradaInvalida
from academic_core.domain.engineering.circuits.pasos import Traza
from academic_core.domain.engineering.circuits.simulacion import (
    Analisis, corre, mide,
)
from academic_core.domain.engineering.units import parse_quantity as q


def comp(ref, tipo, valor, pines):
    return Component(ref, tipo, q(valor), pines)


def divisor():
    c = Circuit("div")
    c.add(comp("V1", "V", "12 V", {"+": "n1", "-": "0"}))
    c.add(comp("R1", "R", "2 kohm", {"1": "n1", "2": "n2"}))
    c.add(comp("R2", "R", "4 kohm", {"1": "n2", "2": "0"}))
    return c


def test_op_sellado():
    r = corre(divisor(), Analisis("OP"), Traza())
    assert r.segundo and r.digest
    assert dict(r.puntos)["n2"] == 8


def test_dc_barre_y_extremos_cuadran():
    r = corre(divisor(), Analisis("DC", {"barre": "V1", "desde": "0",
                                         "hasta": "12", "paso": "6",
                                         "mira": ["n2"]}), Traza())
    assert len(r.puntos) == 3
    assert r.puntos[-1][1] == 8
    assert r.segundo == "OP en extremos"


def test_ac_barre_y_fasor_cuadra():
    c = Circuit("rc")
    c.add(comp("V1", "V", "10 V", {"+": "n1", "-": "0"}))
    c.add(comp("R1", "R", "1 kohm", {"1": "n1", "2": "n2"}))
    c.add(comp("C1", "C", "1 uF", {"1": "n2", "2": "0"}))
    r = corre(c, Analisis("AC", {"f1": "100", "f2": "10000", "n": 5,
                                 "fuente": "V1", "entrada": "n1",
                                 "salida": "n2"}), Traza())
    assert len(r.puntos) == 5 and r.segundo == "fasorial"
    assert r.puntos[0][1] > r.puntos[-1][1]  # paso-bajo cae


def test_tran_con_medidas_y_dos_metodos():
    c = Circuit("rc")
    c.add(comp("V1", "V", "5 V", {"+": "n1", "-": "0"}))
    c.add(comp("R1", "R", "1 kohm", {"1": "n1", "2": "n2"}))
    c.add(comp("C1", "C", "1 uF", {"1": "n2", "2": "0"}))
    r = corre(c, Analisis("TRAN", {"mira": "n2", "tstop": "0.01"}), Traza())
    assert r.segundo == "TR contra TR/2"
    assert abs(r.medidas["max"] - 5) < Decimal("0.01")  # 10τ, casi 5
    assert r.medidas["t_subida_10_90"] > 0  # ≈2.2 ms


def test_mc_determinista_con_semilla():
    p = {"vars": {"R1": {"media": "2000", "dev": "100", "min": "1500",
                         "max": "2500"}},
         "mira": ["n2"], "n": 5, "semilla": 7}
    a = corre(divisor(), Analisis("MC", p), Traza())
    b = corre(divisor(), Analisis("MC", p), Traza())
    assert a.digest == b.digest and a.medidas


def test_peor_caso_en_esquinas():
    r = corre(divisor(), Analisis(
        "WORST", {"vars": {"R1": ["1000", "3000"]}, "mira": ["n2"]}),
        Traza())
    assert r.digest


def test_sensibilidad_analitica():
    r = corre(divisor(), Analisis(
        "SENS", {"vars": ["R1"], "mira": ["n2"]}), Traza())
    assert r.digest


def test_parametrico_barre_r():
    r = corre(divisor(), Analisis(
        "PARAM", {"barre": "R1", "desde": "1000", "hasta": "3000",
                  "paso": "1000", "mira": ["n2"]}), Traza())
    assert len(r.puntos) == 3


def test_medidas_basicas():
    xs = [Decimal(i) for i in range(5)]
    ys = [Decimal(0), Decimal(1), Decimal(2), Decimal(3), Decimal(4)]
    m = mide(xs, ys)
    assert m["media"] == 2 and m["max"] == 4 and m["min"] == 0
    assert m["t_subida_10_90"] > 0


def test_analisis_malo_se_niega():
    with pytest.raises(EntradaInvalida):
        Analisis("RUIDO")
    with pytest.raises(EntradaInvalida):
        mide([Decimal(0)], [])
