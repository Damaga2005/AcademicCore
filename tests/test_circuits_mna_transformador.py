# SPDX-License-Identifier: MIT
"""§4.11/§4.12 + §F8-G: el transformador ideal `T` en el MNA simbólico.

El motor numérico ya llevaba el transformador ideal (dos devanados, razón de
espiras `n`); el MNA **simbólico** lo declaraba fuera de alcance. Aquí se cierra
ese hueco: `T` aporta **dos** incógnitas de rama (una por devanado) y el estampado
se copia del motor numérico, de modo que la razón sale simbólica o numérica y el
segundo camino (Thévenin exacto en `s` real) la certifica. Lo que sigue fuera
—usar un devanado como corriente de control de otra fuente— se declara, no se
aproxima.
"""

from __future__ import annotations

import os
from fractions import Fraction

import pytest

from academic_core.domain.engineering.circuit import Circuit, Component
from academic_core.domain.engineering.circuits import (
    mna_simbolico as mna,
    simbolico as sim,
)
from academic_core.domain.engineering.units import parse_quantity as q


@pytest.fixture()
def core(tmp_path):
    os.environ["ACORE_DATA_DIR"] = str(tmp_path / "db")
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    return app


def _c(*comps):
    c = Circuit("red")
    for comp in comps:
        c.add(comp)
    return c


def _t(ref, razon, p, m, s, t):
    # pins: "1"/"2" primario +/-, "3"/"4" secundario +/- (§F8-G).
    return Component(ref, "T", q(razon), {"1": p, "2": m, "3": s, "4": t})


def _r(ref, valor, a, b):
    return Component(ref, "R", q(valor), {"1": a, "2": b})


def _v(ref, valor, p, n):
    return Component(ref, "V", q(valor), {"+": p, "-": n})


def _carga_secundario():
    # Carga de 10 Ω en el secundario; razón 2. Visto desde el primario: R/n².
    return _c(_t("T1", "2", "in", "0", "out", "0"), _r("R1", "10 ohm", "out", "0"))


def _carga_primario():
    # Carga de 10 Ω en el primario; razón 2. Visto desde el secundario: n²·R.
    return _c(_t("T1", "2", "in", "0", "out", "0"), _r("R1", "10 ohm", "in", "0"))


# --------------------------------------------------------------------------- #
# La ley de reflexión, en los dos sentidos
# --------------------------------------------------------------------------- #

def test_el_transformador_refleja_la_carga_del_secundario():
    r = sim.equivalente_simbolico(_carga_secundario(), "in", "0")
    assert r.estado == "SOLVED"
    assert r.comprobacion.startswith("coincide con el motor exacto")
    # 10 Ω / 2² = 2,5 Ω, valor exacto (Fraction), sin `s`.
    assert Fraction(5, 2) == sim.evalua(r.expresion, {})
    assert r.valor == "2.5 Ω"


def test_el_transformador_refleja_la_carga_del_primario():
    r = sim.equivalente_simbolico(_carga_primario(), "out", "0")
    assert r.estado == "SOLVED"
    assert r.comprobacion.startswith("coincide con el motor exacto")
    # 2² · 10 Ω = 40 Ω.
    assert sim.evalua(r.expresion, {}) == Fraction(40)
    assert r.valor == "40 Ω"


def test_la_razon_de_espiras_es_un_simbolo():
    r = sim.equivalente_simbolico(_carga_secundario(), "in", "0", {"T1": "n1"})
    assert r.estado == "SOLVED"
    assert "n1" in r.texto                     # R/n1²: el símbolo viaja en la razón
    assert r.comprobacion.startswith("coincide con el motor exacto")
    # 10 / n1² ; con n1 = 2 vale 2,5.
    assert sim.evalua(r.expresion, {"n1": Fraction(2)}) == Fraction(5, 2)


def test_dos_devanados_son_dos_incognitas():
    r = sim.equivalente_simbolico(_carga_secundario(), "in", "0")
    detalle = r.pasos[0].detalle
    # 2 nudos (in, out) + 2 ramas del transformador = 4 incógnitas: el `T` no es
    # una sola rama como V/E/H/O.
    assert "4 incógnitas" in detalle and "2 nudos + 2 ramas" in detalle
    assert [p.regla for p in r.pasos] == ["MNA simbólico", "Cramer"]


# --------------------------------------------------------------------------- #
# La función de transferencia del transformador
# --------------------------------------------------------------------------- #

def test_la_h_de_un_transformador_es_la_razon():
    c = _c(_v("V1", "1 V", "in", "0"), _t("T1", "2", "in", "0", "out", "0"),
           _r("R1", "10 ohm", "out", "0"))
    r = sim.funcion_transferencia(c, "in", "out", "0")
    assert r.estado == "SOLVED"
    # Ideal: V(out)/V(in) = n = 2, exacto y sin `s`.
    assert r.texto == "2"
    assert r.comprobacion.startswith("coincide con el motor exacto (MNA)")


# --------------------------------------------------------------------------- #
# El límite que sigue: se declara, no se aproxima
# --------------------------------------------------------------------------- #

def test_el_transformador_no_puede_llevar_corriente_de_control():
    # H (CCVS) cuyo control_ref apunta a un devanado del transformador: el MNA
    # simbólico lo rechaza (`_Fuera` -> None) y el informe declara, no aproxima.
    c = _c(_v("V1", "1 V", "in", "0"), _t("T1", "2", "in", "0", "out", "0"),
           _r("R1", "10 ohm", "out", "0"),
           Component("H1", "H", q("1 ohm"), {"+": "x", "-": "0"},
                     {"control_ref": "T1"}))
    assert mna.equivalente_mna(c, "out", "0", {}) is None
    r = sim.equivalente_simbolico(c, "out", "0")
    assert r.estado == "UNSUPPORTED"


# --------------------------------------------------------------------------- #
# El servicio lo sirve sin tocar la UI
# --------------------------------------------------------------------------- #

def test_el_servicio_resuelve_el_transformador(core):
    core.engineering.create_project("P")
    core.engineering.save_circuit("P", _carga_secundario())
    v = core.engineering.equivalente_simbolico("P", "red", "in", "0")
    assert v.ok
    assert v.comprobacion.startswith("coincide")
    assert v.valor == "2.5 Ω"
