# SPDX-License-Identifier: MIT
"""§4.11 (primera tajada): reducción simbólica serie/paralelo y formato «//».

Cada caso se comprueba de verdad: la expresión se reduce con las dos reglas y el
mismo valor, con datos numéricos sembrados, sale del motor **exacto** de Thévenin
(fuente de prueba + MNA), que no usa estas reglas. Lo que no sea serie/paralelo
(un puente) se declara y **no se aproxima**.
"""

from __future__ import annotations

import os
from fractions import Fraction

import pytest

from academic_core.domain.engineering.circuit import Circuit, Component
from academic_core.domain.engineering.circuits import simbolico as sim
from academic_core.domain.engineering.units import parse_quantity as q


def _c(*comps):
    c = Circuit("red")
    for comp in comps:
        c.add(comp)
    return c


def _r(ref, valor, a, b):
    return Component(ref, "R", q(valor), {"1": a, "2": b})


# --------------------------------------------------------------------------- #
# Las dos reglas y el formato UPC
# --------------------------------------------------------------------------- #

def test_la_serie_suma_y_poda_las_puntas():
    c = _c(_r("R1", "2 kohm", "a", "m"), _r("R2", "3 kohm", "m", "b"),
           _r("R9", "9 kohm", "m", "z"))  # rama colgando: no lleva corriente
    r = sim.equivalente_simbolico(c, "a", "b", {"R1": "R1", "R2": "R2"})
    assert r.estado == "SOLVED"
    assert r.texto == "R1+R2"
    assert r.valor == "5000 Ω"  # doble vista con los valores reales


def test_el_paralelo_se_escribe_con_doble_barra():
    c = _c(_r("R1", "2 kohm", "a", "b"), _r("R2", "6 kohm", "a", "b"))
    r = sim.equivalente_simbolico(c, "a", "b", {"R1": "R1", "R2": "R2"})
    assert r.texto == "R1//R2"


def test_el_ejemplo_del_spec_rth_igual_r1_par_r2_mas_r3():
    c = _c(_r("R1", "2 kohm", "x", "m"), _r("R2", "6 kohm", "x", "m"),
           _r("R3", "1 kohm", "m", "b"))
    r = sim.equivalente_simbolico(c, "x", "b", {"R1": "R1", "R2": "R2", "R3": "R3"})
    assert r.estado == "SOLVED"
    assert r.texto == "R1//R2+R3"          # ∥ liga más que +, como en las portadas
    assert r.valor == "2500 Ω"


def test_precedencia_al_renderizar():
    assert sim.texto(sim.Paralelo(sim.Serie(sim.Valor("R1"), sim.Valor("R2")),
                                  sim.Valor("R3"))) == "(R1+R2)//R3"
    assert sim.texto(sim.Serie(sim.Paralelo(sim.Valor("R1"), sim.Valor("R2")),
                               sim.Valor("R3"))) == "R1//R2+R3"


# --------------------------------------------------------------------------- #
# Thévenin anula las fuentes: tensión a corto, corriente a abierto
# --------------------------------------------------------------------------- #

def test_la_fuente_de_tension_se_anula_en_corto():
    # m≡b por la fuente: R1 y R2 quedan en paralelo entre a y b
    c = _c(_r("R1", "2 kohm", "a", "m"), Component("V1", "V", q("9 V"), {"+": "m", "-": "b"}),
           _r("R2", "6 kohm", "a", "b"))
    r = sim.equivalente_simbolico(c, "a", "b", {"R1": "R1", "R2": "R2"})
    assert r.estado == "SOLVED"
    assert r.texto == "R1//R2"
    assert any("corto" in p.regla for p in r.pasos)


def test_la_fuente_de_corriente_se_anula_en_abierto():
    c = _c(Component("I1", "I", q("2 mA"), {"+": "a", "-": "b"}), _r("R1", "2 kohm", "a", "b"))
    r = sim.equivalente_simbolico(c, "a", "b", {"R1": "R1"})
    assert r.estado == "SOLVED" and r.texto == "R1"
    assert any("abierto" in p.regla for p in r.pasos)


def test_un_corto_entre_los_terminales_da_cero():
    c = _c(Component("V1", "V", q("5 V"), {"+": "a", "-": "b"}), _r("R1", "2 kohm", "a", "b"))
    r = sim.equivalente_simbolico(c, "a", "b", {"R1": "R1"})
    assert r.estado == "SOLVED" and r.texto == "0"


# --------------------------------------------------------------------------- #
# Lo que no se puede reducir: se declara, no se aproxima
# --------------------------------------------------------------------------- #

def test_el_puente_se_declara_y_no_se_aproxima():
    c = _c(_r("R1", "2 kohm", "a", "x"), _r("R2", "3 kohm", "x", "b"),
           _r("R3", "4 kohm", "a", "y"), _r("R4", "5 kohm", "y", "b"),
           _r("R5", "6 kohm", "x", "y"))
    r = sim.equivalente_simbolico(c, "a", "b", {f"R{i}": f"R{i}" for i in range(1, 6)})
    assert r.estado == "UNSUPPORTED" and r.expresion is None
    assert "puente" in r.texto and "no es serie/paralelo" in r.comprobacion


def test_circuito_abierto():
    c = _c(_r("R1", "2 kohm", "a", "z"), _r("R2", "3 kohm", "y", "b"))
    r = sim.equivalente_simbolico(c, "a", "b")
    assert r.estado == "ABIERTO" and "no hay camino" in r.comprobacion


def test_un_tipo_fuera_de_alcance_se_declara():
    c = _c(Component("C1", "C", q("1 uF"), {"1": "a", "2": "b"}), _r("R1", "2 kohm", "a", "b"))
    r = sim.equivalente_simbolico(c, "a", "b")
    assert r.estado == "UNSUPPORTED" and "cubre R, V e I" in r.texto


def test_el_tope_de_simbolos_del_spec():
    comps = [_r(f"R{i}", "1 kohm", f"n{i}", f"n{i + 1}") for i in range(1, 14)]
    c = _c(*comps)
    r = sim.equivalente_simbolico(c, "n1", "n14", {f"R{i}": f"R{i}" for i in range(1, 14)})
    assert r.estado == "LIMIT_EXCEEDED" and "13 > 12" in r.comprobacion
    # con 12 símbolos sí entra
    c2 = _c(*[_r(f"R{i}", "1 kohm", f"n{i}", f"n{i + 1}") for i in range(1, 13)])
    r2 = sim.equivalente_simbolico(c2, "n1", "n13", {f"R{i}": f"R{i}" for i in range(1, 13)})
    assert r2.estado == "SOLVED"


def test_terminales_invalidos():
    c = _c(_r("R1", "2 kohm", "a", "b"))
    assert sim.equivalente_simbolico(c, "a", "a").estado == "INVALID_INPUT"
    assert sim.equivalente_simbolico(c, "a", "z").estado == "INVALID_INPUT"


# --------------------------------------------------------------------------- #
# El segundo camino: exacto, contra el motor de Thévenin
# --------------------------------------------------------------------------- #

@pytest.mark.parametrize("circuito,pos,neg", [
    (_c(_r("R1", "2 kohm", "a", "b"), _r("R2", "6 kohm", "a", "b")), "a", "b"),
    (_c(_r("R1", "2 kohm", "a", "m"), _r("R2", "3 kohm", "m", "b")), "a", "b"),
    (_c(_r("R1", "2 kohm", "x", "m"), _r("R2", "6 kohm", "x", "m"), _r("R3", "1 kohm", "m", "b")),
     "x", "b"),
])
def test_la_expresion_coincide_con_el_motor_exacto(circuito, pos, neg):
    r = sim.equivalente_simbolico(circuito, pos, neg)
    assert r.estado == "SOLVED"
    assert r.comprobacion.startswith("coincide con el motor exacto"), r.comprobacion


def test_los_pasos_dicen_que_regla_se_aplico():
    c = _c(_r("R1", "2 kohm", "x", "m"), _r("R2", "6 kohm", "x", "m"),
           _r("R3", "1 kohm", "m", "b"))
    r = sim.equivalente_simbolico(c, "x", "b", {"R1": "R1", "R2": "R2", "R3": "R3"})
    reglas = [p.regla for p in r.pasos]
    assert "paralelo" in reglas and "serie" in reglas


# --------------------------------------------------------------------------- #
# El álgebra mínima
# --------------------------------------------------------------------------- #

def test_evalua_y_simbolos_de():
    expr = sim.Serie(sim.Paralelo(sim.Valor("R1"), sim.Valor("R2")), sim.Valor("R3", Fraction(1000)))
    assert sim.simbolos_de(expr) == {"R1", "R2"}
    # R1=2000, R2=2000 → 1000 + 1000 (R3 numérico) = 2000
    assert sim.evalua(expr, {"R1": Fraction(2000), "R2": Fraction(2000)}) == Fraction(2000)
    with pytest.raises(KeyError):
        sim.evalua(expr, {"R1": Fraction(1)})


# --------------------------------------------------------------------------- #
# El servicio: la expresión en los símbolos del propio circuito
# --------------------------------------------------------------------------- #

@pytest.fixture()
def core(tmp_path):
    os.environ["ACORE_DATA_DIR"] = str(tmp_path / "db")
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    return app


def _th():
    c = Circuit("th")
    c.add(Component("V1", "V", q("9 V"), {"+": "a", "-": "0"}))
    c.add(_r("R1", "2 kohm", "x", "m"))
    c.add(_r("R2", "6 kohm", "x", "m"))
    c.add(_r("R3", "1 kohm", "m", "0"))
    return c


def test_el_servicio_da_la_expresion_en_simbolos_del_circuito(core):
    core.engineering.create_project("P")
    core.engineering.save_circuit("P", _th())
    v = core.engineering.equivalente_simbolico("P", "th", "x", "0")
    assert v.ok and v.estado == "SOLVED"
    assert v.texto == "R1//R2+R3" and v.valor == "2500 Ω"
    assert v.pasos and v.comprobacion.startswith("coincide")
    assert "fuente de tensión a corto" in v.pasos[0]


# --------------------------------------------------------------------------- #
# La vista: el equivalente simbólico dentro del diálogo Thévenin/Norton
# --------------------------------------------------------------------------- #

def _panel(qtbot, core, circuit):
    from academic_core.ui.engineering import EngineeringPanel
    if core.engineering.repo.get_project("P") is None:
        core.engineering.create_project("P")
    core.engineering.repo.save_circuit("P", circuit)
    panel = EngineeringPanel(core)
    qtbot.addWidget(panel)
    panel.resize(1300, 800)
    panel.refresh_projects()
    panel.projects.setCurrentRow(0)
    panel.circuits.setCurrentRow(0)
    return panel


def test_las_filas_del_equivalente_incluyen_lo_simbolico(core):
    from academic_core.application.engineering import SimbolicoView
    from academic_core.ui.engineering import EngineeringPanel
    ok = EngineeringPanel._filas_simbolicas(
        SimbolicoView("SOLVED", "R1//R2+R3", ("paralelo: R1//R2",), "coincide", "2500 Ω"))
    assert ("Rth simbólico", "R1//R2+R3 = 2500 Ω") in ok
    assert ("Reducción", "paralelo: R1//R2") in ok
    malo = EngineeringPanel._filas_simbolicas(SimbolicoView("UNSUPPORTED", "", (), "queda un puente"))
    assert malo == [("Rth simbólico", "UNSUPPORTED: queda un puente")]


def test_el_dialogo_de_equivalente_ensena_lo_simbolico(qtbot, core, monkeypatch):
    panel = _panel(qtbot, core, _th())
    monkeypatch.setattr("academic_core.ui.engineering.prompt_form",
                        lambda *a, **k: {"pos": "x", "neg": "0"})
    panel._equivalent()
    filas = dict(panel.equiv.rows)
    assert filas.get("Rth simbólico") == "R1//R2+R3 = 2500 Ω"
    assert "Reducción" in filas
    assert filas["Contraste (motor exacto)"].startswith("coincide")
    assert not panel.equiv.isHidden()
