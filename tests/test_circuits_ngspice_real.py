# SPDX-License-Identifier: MIT
"""CI-5: el contraste del punto de trabajo con ngspice **de verdad**.

`test_circuits_ngspice_ui.py` sustituye ngspice por un doble; aquí se ejecuta el
binario real (``external``: no bloquea la suite normal, se lanza con
``pytest -m external``). ngspice es una implementación independiente del motor
exacto, así que un «match» es evidencia de que el punto de trabajo es correcto
para estos circuitos, dentro de las tolerancias de ``application/oracle.py``.
"""

from __future__ import annotations

import os
import shutil

import pytest

from academic_core.domain.engineering.circuit import Circuit, Component
from academic_core.domain.engineering.units import parse_quantity as q

pytestmark = [
    pytest.mark.external,
    pytest.mark.skipif(shutil.which("ngspice") is None, reason="ngspice no está instalado"),
]

DIODO = {"Is": q("1e-14 A"), "n": q("1"), "Vt": q("0.025852 V")}
BJT = {"Is": q("1e-16 A"), "Bf": q("200"), "Br": q("2"), "Nf": q("1.0"), "Nr": q("1.0"),
       "Vt": q("0.025852 V"), "polarity": "NPN"}


def _divisor():
    c = Circuit("divisor")
    c.add(Component("V1", "V", q("10 V"), {"+": "in", "-": "0"}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "in", "2": "out"}))
    c.add(Component("R2", "R", q("3 kohm"), {"1": "out", "2": "0"}))
    return c


def _puente_con_fuente_de_corriente():
    c = Circuit("puente")
    c.add(Component("I1", "I", q("2 mA"), {"+": "0", "-": "a"}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "a", "2": "b"}))
    c.add(Component("R2", "R", q("2 kohm"), {"1": "a", "2": "c"}))
    c.add(Component("R3", "R", q("3 kohm"), {"1": "b", "2": "0"}))
    c.add(Component("R4", "R", q("4 kohm"), {"1": "c", "2": "0"}))
    c.add(Component("R5", "R", q("5 kohm"), {"1": "b", "2": "c"}))
    return c


def _dependientes():
    c = Circuit("dependientes")
    c.add(Component("V1", "V", q("1 V"), {"+": "in", "-": "0"}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "in", "2": "x"}))
    c.add(Component("R2", "R", q("1 kohm"), {"1": "x", "2": "0"}))
    c.add(Component("E1", "E", q("10"), {"+": "y", "-": "0"}, {"cp": "x", "cn": "0"}))
    c.add(Component("R3", "R", q("2 kohm"), {"1": "y", "2": "z"}))
    c.add(Component("G1", "G", q("1 mS"), {"+": "z", "-": "0"}, {"cp": "x", "cn": "0"}))
    c.add(Component("R4", "R", q("1 kohm"), {"1": "z", "2": "0"}))
    return c


def _diodo():
    c = Circuit("diodo")
    c.add(Component("V1", "V", q("5 V"), {"+": "in", "-": "0"}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "in", "2": "a"}))
    c.add(Component("D1", "D", None, {"A": "a", "K": "0"}, dict(DIODO)))
    return c


def _etapa_bjt():
    c = Circuit("etapa")
    c.add(Component("V1", "V", q("12 V"), {"+": "vcc", "-": "0"}))
    c.add(Component("R1", "R", q("47 kohm"), {"1": "vcc", "2": "b"}))
    c.add(Component("R2", "R", q("4.7 kohm"), {"1": "b", "2": "0"}))
    c.add(Component("R3", "R", q("1 kohm"), {"1": "vcc", "2": "c"}))
    c.add(Component("R4", "R", q("470 ohm"), {"1": "e", "2": "0"}))
    c.add(Component("Q1", "Q", None, {"C": "c", "B": "b", "E": "e"}, dict(BJT)))
    return c


@pytest.fixture
def app(tmp_path):
    os.environ["ACORE_DATA_DIR"] = str(tmp_path / "db")
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    a = AcademicApp(Settings.load())
    a.settings.ensure_dirs()
    a.engineering.create_project("P")
    return a


@pytest.mark.parametrize("hacer", [_divisor, _puente_con_fuente_de_corriente, _dependientes,
                                   _diodo, _etapa_bjt])
def test_el_punto_de_trabajo_coincide_con_ngspice_real(app, hacer):
    circuito = hacer()
    app.engineering.save_circuit("P", circuito)
    _informe, veredicto = app.engineering.contraste_ngspice("P", circuito.name)
    assert veredicto.status == "match", (veredicto.status, veredicto.detail,
                                         veredicto.max_abs_diff)
    assert veredicto.nodes >= 1 and veredicto.version
