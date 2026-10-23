# SPDX-License-Identifier: MIT
"""CI-2 (límites): el camino incremental — del punto de trabajo a la Z(s)/H(s).

El MNA simbólico solo cubre circuitos **lineales** ✓. Con un diodo, lo que se
pide es la respuesta **en el punto de operación** ✓: el diodo se sustituye por
su resistencia dinámica ``rd = 1/gd`` ✓ y ese circuito, ya lineal ✓, lo
resuelve el MNA simbólico ✓.

Los oráculos son **cálculos distintos** de los del motor:

* la ``rd`` se recalcula a mano con la fórmula de Shockley ✓
  (``Id = Is·(e^(Vd/(n·Vt)) − 1)`` ✓ y ``gd = Id/(n·Vt)`` ✓);
* la ``H(s)`` se contrasta con el **motor exacto** sobre el mismo circuito
  incremental ✓ (el segundo camino del §4.12 ✓).

Lo que no entra se declara: el transistor (su modelo incremental lleva un
control diferencial que el MNA simbólico no admite ✓) y un punto de trabajo que
no converge ✓.
"""

from __future__ import annotations

import os
from decimal import Decimal

import pytest

from academic_core.domain.engineering.circuit import Circuit, Component
from academic_core.domain.engineering.circuits import simbolico_incremental as SI
from academic_core.domain.engineering.units import parse_quantity as q


def _c(*comps):
    c = Circuit("red")
    for comp in comps:
        c.add(comp)
    return c


def _r(ref, valor, a, b):
    return Component(ref, "R", q(valor), {"1": a, "2": b})


def _v(ref, valor, p, n):
    return Component(ref, "V", q(valor), {"+": p, "-": n})


def _cap(ref, valor, a, b):
    return Component(ref, "C", q(valor), {"1": a, "2": b})


def _diodo(ref, a, k, is_="1e-14", n="1.0", vt="0.025852"):
    return Component(ref, "D", None, {"A": a, "K": k},
                     {"Is": q(f"{is_} A"), "n": q(n), "Vt": q(f"{vt} V")})


def _rectificador():
    # V1 - R1 - D1 - R2: un diodo en serie con dos resistencias ✓.
    return _c(_v("V1", "5 V", "in", "0"), _r("R1", "1 kohm", "in", "mid"),
              _diodo("D1", "mid", "0"), _r("R2", "2 kohm", "mid", "0"))


# --------------------------------------------------------------------------- #
# El circuito incremental
# --------------------------------------------------------------------------- #

def test_el_diodo_se_sustituye_por_su_rd():
    resultado = SI.circuito_incremental(_rectificador())
    assert resultado.ok
    assert list(resultado.resistencias) == ["D1"]
    # La resistencia interna es una R (y el circuito la nombra como tal) ✓.
    internos = [c for c in resultado.circuito.components
                if c.type.upper() == "R" and c.ref.startswith("R9")
                or (c.type.upper() == "R" and c.ref not in ("R1", "R2"))]
    assert len(internos) == 1
    assert internos[0].pins["1"] == "mid" and internos[0].pins["2"] == "0"


def test_la_rd_coincide_con_la_shockley_calculada_a_mano():
    # Oráculo independiente: la conductancia de Shockley, a mano ✓.
    # g = Is/(n·Vt)·e^(Vd/(n·Vt))  (la derivada exacta de I = Is·(e^x − 1) ✓).
    resultado = SI.circuito_incremental(_rectificador())
    vd = resultado.punto["mid"] - resultado.punto["0"]
    is_ = Decimal("1e-14")
    n = Decimal("1.0")
    vt = Decimal("0.025852")
    exponente = (vd / (n * vt)).exp()
    gd = (is_ / (n * vt)) * exponente
    rd_esperada = Decimal(1) / gd
    # El motor calcula con 50 dígitos ✓; la mano con los del contexto por
    # defecto ✓: se comparan con una tolerancia relativa ✓.
    assert abs(resultado.resistencias["D1"] - rd_esperada) < rd_esperada * Decimal("1e-20")


def test_el_punto_de_trabajo_es_el_del_motor_no_lineal():
    # El nodo del medio está por debajo de los 5 V (el diodo deja caer ~0,7 V
    # más la caída en R2) ✓: el punto de trabajo es el real ✓.
    resultado = SI.circuito_incremental(_rectificador())
    v_mid = resultado.punto["mid"]
    assert Decimal("0.3") < v_mid < Decimal("1.0")
    assert resultado.punto["in"] == Decimal("5")


def test_un_circuito_sin_no_lineales_queda_igual():
    c = _c(_v("V1", "5 V", "in", "0"), _r("R1", "1 kohm", "in", "out"),
           _r("R2", "2 kohm", "out", "0"))
    resultado = SI.circuito_incremental(c)
    assert resultado.ok
    assert resultado.resistencias == {}
    assert resultado.circuito is c


def test_el_condensador_no_impide_el_punto_de_trabajo():
    # El punto de trabajo es en continua: el condensador va abierto ✓.
    c = _c(_v("V1", "5 V", "in", "0"), _r("R1", "1 kohm", "in", "mid"),
           _cap("C1", "1 uF", "mid", "0"), _diodo("D1", "mid", "0"),
           _r("R2", "2 kohm", "mid", "0"))
    resultado = SI.circuito_incremental(c)
    assert resultado.ok
    assert list(resultado.resistencias) == ["D1"]


def test_un_transistor_se_declara():
    c = _c(_v("V1", "5 V", "in", "0"), _r("R1", "1 kohm", "in", "b"),
           Component("Q1", "Q", None, {"C": "c", "B": "b", "E": "0"},
                     {"Is": q("1e-16 A"), "Bf": q("200"),
                      "Vt": q("0.025852 V")}))
    resultado = SI.circuito_incremental(c)
    assert resultado.estado == "UNSUPPORTED"
    assert "incremental" in resultado.motivo and "CI-9" in resultado.motivo
    informe = SI.funcion_transferencia_incremental(c, "in", "c", "0")
    assert informe.estado == "UNSUPPORTED"


# --------------------------------------------------------------------------- #
# La Z(s) y la H(s) del circuito incremental
# --------------------------------------------------------------------------- #

def test_la_h_del_circuito_incremental_es_exacta_y_contrastada():
    informe = SI.funcion_transferencia_incremental(_rectificador(), "in", "mid", "0")
    assert informe.estado == "SOLVED"
    # El resultado es una razón simbólica de la red lineal ✓.
    assert "/" in informe.texto
    assert "R1" in informe.texto and "R2" in informe.texto
    # El segundo camino: coincide con el motor exacto ✓.
    assert "coincide con el motor exacto" in informe.comprobacion


def test_la_paso_explica_el_punto_de_trabajo():
    informe = SI.funcion_transferencia_incremental(_rectificador(), "in", "mid", "0")
    assert informe.pasos
    primero = informe.pasos[0]
    assert "punto de trabajo" in primero.detalle and "D1" in primero.detalle


def test_la_z_del_circuito_incremental_also_contrasta():
    informe = SI.equivalente_simbolico_incremental(_rectificador(), "mid", "0")
    assert informe.estado == "SOLVED"
    assert "coincide con el motor exacto" in informe.comprobacion


# --------------------------------------------------------------------------- #
# El servicio lo sirve sin tocar la UI
# --------------------------------------------------------------------------- #

def test_el_servicio_usa_el_camino_incremental(core):
    core.engineering.create_project("P")
    core.engineering.save_circuit("P", _rectificador())
    v = core.engineering.funcion_transferencia("P", "red", "in", "mid", "0")
    assert v.ok
    assert "/" in v.texto
    assert any("punto de trabajo" in p for p in v.pasos)


@pytest.fixture()
def core(tmp_path):
    os.environ["ACORE_DATA_DIR"] = str(tmp_path / "db")
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    return app
