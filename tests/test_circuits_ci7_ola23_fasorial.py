# SPDX-License-Identifier: MIT
"""CI-7 ola 23 (§8.9.1): diagrama fasorial, suma vectorial y triángulo de potencias.

Oráculos que no son el código probado:

* serie R-L-C con fuente ``Vs``: ``I = Vs/(R + jωL + 1/(jωC))`` y cada caída
  ``Z·I`` evaluadas con `mpmath` a 60 cifras; ``P = ½|I|²R`` y
  ``Q = ½|I|²(ωL − 1/(ωC))``;
* Tellegen (``Σ S = 0``) en un circuito con dos fuentes y una malla doble;
* la suma de caídas cierra en la fuente (KVL) también con un elemento al revés.
"""

from __future__ import annotations

import os
from decimal import Decimal

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import mpmath
import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits.fasorial import (
    _lazo,
    diagrama_fasorial,
    texto_diagrama,
)
from academic_core.domain.circuits.units import parse_quantity as q

D = Decimal


@pytest.fixture(autouse=True)
def _precision_mpmath():
    # otros ficheros cambian mpmath.mp.dps al importarse: aquí se fija en cada prueba
    with mpmath.workdps(60):
        yield


def _rlc(c_al_reves=False, vs="2 V"):
    c = Circuit("rlc")
    c.add(Component("V1", "V", q(vs), {"+": "a", "-": "0"}, {}))
    c.add(Component("R1", "R", q("100 ohm"), {"1": "a", "2": "b"}, {}))
    c.add(Component("L1", "L", q("10 mH"), {"1": "b", "2": "c"}, {}))
    pins = {"1": "0", "2": "c"} if c_al_reves else {"1": "c", "2": "0"}
    c.add(Component("C1", "C", q("1 uF"), pins, {}))
    return c


def _m(x):
    return mpmath.mpf(str(x))


@pytest.mark.parametrize("f", [100, 1000, 1591, 20000])
def test_serie_rlc_contra_la_forma_cerrada(f):
    d = diagrama_fasorial(_rlc(), f"{f} Hz")
    w = 2 * mpmath.pi * f
    zr, zl, zc = mpmath.mpf(100), 1j * w * mpmath.mpf("0.01"), 1 / (1j * w * mpmath.mpf("1e-6"))
    i = 2 / (zr + zl + zc)
    esperado = {("R1", "V"): zr * i, ("L1", "V"): zl * i, ("C1", "V"): zc * i,
                ("R1", "I"): i, ("L1", "I"): i, ("C1", "I"): i,
                ("V1", "V"): mpmath.mpc(2), ("V1", "I"): -i}       # + → − por dentro
    for fz in d.fasores:
        e = esperado[(fz.ref, fz.tipo)]
        assert abs(_m(fz.re) - e.real) < mpmath.mpf("1e-35"), (fz.ref, fz.tipo)
        assert abs(_m(fz.im) - e.imag) < mpmath.mpf("1e-35"), (fz.ref, fz.tipo)
    p = abs(i) ** 2 * 100 / 2
    qv = abs(i) ** 2 * (w * mpmath.mpf("0.01") - 1 / (w * mpmath.mpf("1e-6"))) / 2
    assert abs(_m(d.p_fuentes) - p) < mpmath.mpf("1e-35")
    assert abs(_m(d.q_fuentes) - qv) < mpmath.mpf("1e-35")
    assert abs(_m(d.cos_phi) - p / mpmath.sqrt(p ** 2 + qv ** 2)) < mpmath.mpf("1e-30")
    assert d.caracter == ("inductivo" if qv > 0 else "capacitivo")


def test_tellegen_y_potencias_por_rama():
    d = diagrama_fasorial(_rlc(), "1 kHz")
    assert abs(d.tellegen[0]) < D("1e-35") and abs(d.tellegen[1]) < D("1e-35")
    pot = {r: (p, qq) for r, p, qq in d.potencias}
    assert abs(pot["L1"][0]) < D("1e-35") and pot["L1"][1] > 0        # L: solo Q > 0
    assert abs(pot["C1"][0]) < D("1e-35") and pot["C1"][1] < 0        # C: solo Q < 0
    assert pot["R1"][0] > 0 and abs(pot["R1"][1]) < D("1e-35")
    assert pot["V1"][0] < 0                                           # la fuente entrega


@pytest.mark.parametrize("al_reves", [False, True])
def test_la_suma_de_caidas_cierra_en_la_fuente(al_reves):
    d = diagrama_fasorial(_rlc(c_al_reves=al_reves), "1 kHz")
    assert [r for r, _a, _b in d.cadena] == ["R1", "L1", "C1"]
    _r, re, im = d.cadena[-1]
    assert abs(re - d.fuente_lazo[0]) < D("1e-35") and abs(im - d.fuente_lazo[1]) < D("1e-35")
    assert "suma de caídas" in texto_diagrama(d)


def test_dos_fuentes_y_dos_mallas_tellegen_sin_suma():
    c = Circuit("dos")
    c.add(Component("V1", "V", q("3 V"), {"+": "a", "-": "0"}, {}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "a", "2": "m"}, {}))
    c.add(Component("C1", "C", q("100 nF"), {"1": "m", "2": "0"}, {}))
    c.add(Component("L1", "L", q("50 mH"), {"1": "m", "2": "b"}, {}))
    c.add(Component("V2", "V", q("1 V"), {"+": "b", "-": "0"}, {}))
    d = diagrama_fasorial(c, "2 kHz")
    assert abs(d.tellegen[0]) < D("1e-35") and abs(d.tellegen[1]) < D("1e-35")
    assert d.cadena == ()
    assert any("una sola fuente" in a for a in d.avisos)


def test_un_lazo_con_ramas_en_paralelo_no_es_lazo():
    c = _rlc()
    c.add(Component("R9", "R", q("1 kohm"), {"1": "b", "2": "0"}, {}))
    d = diagrama_fasorial(c, "1 kHz")
    assert d.cadena == () and any("no es un solo lazo" in a for a in d.avisos)
    v1 = next(x for x in c.components if x.ref == "V1")
    assert _lazo(c, v1) is None


def test_circuito_que_el_motor_no_resuelve():
    c = Circuit("mal")
    c.add(Component("V1", "V", q("1 V"), {"+": "a", "-": "0"}, {}))
    c.add(Component("V2", "V", q("2 V"), {"+": "a", "-": "0"}, {}))
    d = diagrama_fasorial(c, "1 kHz")
    assert d.fasores == () and "no resolvió" in d.avisos[0]
    assert "no resolvió" in texto_diagrama(d)


# ---------------------------------------------------------------------------
# vista y página
# ---------------------------------------------------------------------------

def test_la_vista_pinta_fasores_suma_y_triangulo(qtbot):
    from academic_core.ui.fasorial import FasorialPlot, factor_corrientes
    v = FasorialPlot()
    qtbot.addWidget(v)
    d = diagrama_fasorial(_rlc(), "1 kHz")
    v.fijar(d)
    k = factor_corrientes(d)
    mv = max(f.modulo for f in d.fasores if f.tipo == "V")
    mi = max(f.modulo for f in d.fasores if f.tipo == "I")
    assert mv / 10 < mi * k <= mv * 10                    # misma escala, ±1 década
    nombres = [c.nombre for c in v.grafica.curvas]
    assert "V(R1)" in nombres and f"I(R1)×{k}" in nombres and "suma de caídas" in nombres
    ir = next(c for c in v.grafica.curvas if c.nombre == f"I(R1)×{k}")
    fr = next(f for f in d.fasores if f.ref == "R1" and f.tipo == "I")
    assert ir.puntos[1] == (fr.re * k, fr.im * k)
    assert [c.nombre for c in v.triangulo.curvas] == ["P", "Q", "S"]
    assert v.triangulo.curvas[2].puntos[1] == (d.p_fuentes, d.q_fuentes)
    assert f"×{k}" in v.etiqueta.text()


def test_la_pagina_pinta_el_fasorial_con_el_ac_de_un_punto(qtbot, tmp_path):
    os.environ["ACORE_DATA_DIR"] = str(tmp_path)
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    from academic_core.ui.simulation import SimulationPanel
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    panel = SimulationPanel(app)
    qtbot.addWidget(panel)
    assert panel.fasorial.isHidden()
    panel._on_result(panel._execute("AC_POINT", "", None, None))
    assert not panel.fasorial.isHidden()
    d = panel.fasorial.diagrama
    assert str(d.frecuencia).startswith("1000")
    assert [r for r, _a, _b in d.cadena] == ["R1", "C1"]           # el RC de la demostración
    panel._on_result(panel._execute("OP", "", None, None))
    assert panel.fasorial.isHidden()


def test_con_un_circuito_del_proyecto_el_fasorial_es_el_suyo(qtbot, tmp_path):
    # antes la rama del proyecto no guardaba su circuito: el diagrama salía del
    # de la corrida anterior (aquí, el RC de la demostración)
    os.environ["ACORE_DATA_DIR"] = str(tmp_path)
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    from academic_core.ui.simulation import SimulationPanel
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    panel = SimulationPanel(app)
    qtbot.addWidget(panel)
    panel._on_result(panel._execute("AC_POINT", "", None, None))      # demo RC
    panel._on_result(panel._execute("AC_POINT", "", (_rlc(), "c", "V1"), None))
    assert [r for r, _a, _b in panel.fasorial.diagrama.cadena] == ["R1", "L1", "C1"]
