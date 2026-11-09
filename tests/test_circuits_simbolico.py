# SPDX-License-Identifier: MIT
"""§4.11/§4.12: reducción simbólica serie/paralelo, formato «//» y constructor
transformado (impedancias en `s`, `Z(s)` y `H(s)`).

Cada caso se comprueba de verdad: la expresión se reduce con las dos reglas y el
mismo valor sale del motor **exacto** —de Thévenin para `Z`, del MNA para `H`—
que no usa estas reglas. El truco: en un `s` **real** toda impedancia (`s·L`,
`1/(s·C)`) es una resistencia, así que el circuito transformado es resistivo y el
motor exacto lo resuelve. Lo que no sea serie/paralelo (un puente) o no sea un
divisor lo resuelve el **MNA simbólico** (`mna_simbolico.py`); solo lo que tampoco
entre en su alcance se declara y **no se aproxima**.
"""

from __future__ import annotations

import os
from fractions import Fraction

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import simbolico as sim
from academic_core.domain.circuits.units import parse_quantity as q


def _c(*comps):
    c = Circuit("red")
    for comp in comps:
        c.add(comp)
    return c


def _r(ref, valor, a, b):
    return Component(ref, "R", q(valor), {"1": a, "2": b})


def _l(ref, valor, a, b):
    return Component(ref, "L", q(valor), {"1": a, "2": b})


def _cap(ref, valor, a, b):
    return Component(ref, "C", q(valor), {"1": a, "2": b})


def _sims(circuit):
    """En el dominio hay que decir qué símbolo lleva cada elemento (el servicio lo hace solo)."""
    return {c.ref: c.ref for c in circuit.components if c.type.upper() in ("R", "L", "C")}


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
# Lo que serie/paralelo no cierra: lo resuelve el MNA simbólico
# --------------------------------------------------------------------------- #

def test_el_puente_lo_resuelve_el_mna_simbolico():
    # El puente no se reduce serie/paralelo: sale una razón exacta de polinomios.
    c = _c(_r("R1", "2 kohm", "a", "x"), _r("R2", "3 kohm", "x", "b"),
           _r("R3", "4 kohm", "a", "y"), _r("R4", "5 kohm", "y", "b"),
           _r("R5", "6 kohm", "x", "y"))
    r = sim.equivalente_simbolico(c, "a", "b", {f"R{i}": f"R{i}" for i in range(1, 6)})
    assert r.estado == "SOLVED"
    assert r.comprobacion.startswith("coincide con el motor exacto")
    assert r.valor.endswith("Ω")
    assert any(p.regla == "MNA simbólico" for p in r.pasos)


def test_circuito_abierto():
    c = _c(_r("R1", "2 kohm", "a", "z"), _r("R2", "3 kohm", "y", "b"))
    r = sim.equivalente_simbolico(c, "a", "b")
    assert r.estado == "ABIERTO" and "no hay camino" in r.comprobacion


def test_un_tipo_fuera_de_alcance_se_declara():
    c = _c(Component("D1", "D", q("1 V"), {"A": "a", "K": "b"}), _r("R1", "2 kohm", "a", "b"))
    r = sim.equivalente_simbolico(c, "a", "b")
    assert r.estado == "UNSUPPORTED" and "cubre R, L, C, V e I" in r.texto


def test_sin_tope_de_simbolos_cadena_de_30_en_serie():
    # 2026-11-08: antes, más de 12 símbolos daban LIMIT_EXCEEDED. 30 R en serie:
    # la expresión es la suma de los 30 y el segundo camino (valores reales) coincide
    n = 30
    c = _c(*[_r(f"R{i}", "1 kohm", f"n{i}", f"n{i + 1}") for i in range(1, n + 1)])
    r = sim.equivalente_simbolico(c, "n1", f"n{n + 1}", {f"R{i}": f"R{i}" for i in range(1, n + 1)})
    assert r.estado == "SOLVED"
    assert sorted(r.texto.replace(" ", "").split("+")) == sorted(f"R{i}" for i in range(1, n + 1))
    assert r.comprobacion.startswith("coincide"), r.comprobacion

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
# El constructor transformado: R → R, L → s·L, C → 1/(s·C) (§4.11/§4.12)
# --------------------------------------------------------------------------- #

def _z(circuito, pos="a", neg="b"):
    return sim.equivalente_simbolico(circuito, pos, neg, _sims(circuito))


def test_el_condensador_es_uno_sobre_s_c():
    r = _z(_c(_cap("C1", "1 uF", "a", "b")))
    assert r.estado == "SOLVED" and r.texto == "1/(s*C1)"
    assert r.valor == ""  # con `s` no hay «doble vista» numérica
    assert r.comprobacion.startswith("coincide")


def test_la_bobina_es_s_por_l():
    r = _z(_c(_l("L1", "3 mH", "a", "b")))
    assert r.estado == "SOLVED" and r.texto == "s*L1"
    assert r.comprobacion.startswith("coincide")


def test_rl_en_serie():
    r = _z(_c(_r("R1", "2 kohm", "a", "m"), _l("L1", "3 mH", "m", "b")))
    assert r.texto == "s*L1+R1"          # el orden lo fija la reducción (L1 antes que R1)


def test_rc_en_paralelo():
    r = _z(_c(_r("R1", "2 kohm", "a", "b"), _cap("C1", "1 uF", "a", "b")))
    assert r.texto == "1/(s*C1)//R1"


def test_rlc_en_serie():
    c = _c(_r("R1", "2 kohm", "a", "m"), _l("L1", "3 mH", "m", "n"),
           _cap("C1", "1 uF", "n", "b"))
    assert _z(c).texto == "R1+1/(s*C1)+s*L1"


@pytest.mark.parametrize("circuito", [
    _c(_r("R1", "2 kohm", "a", "m"), _l("L1", "3 mH", "m", "b")),
    _c(_r("R1", "2 kohm", "a", "b"), _cap("C1", "1 uF", "a", "b")),
    _c(_r("R1", "2 kohm", "a", "m"), _l("L1", "3 mH", "m", "n"),
       _cap("C1", "1 uF", "n", "b")),
    _c(_r("R1", "1 kohm", "a", "m"), _l("L1", "3 mH", "m", "b"),
       _cap("C1", "1 uF", "m", "b")),
])
def test_la_impedancia_coincide_con_el_motor_en_varios_s(circuito):
    r = _z(circuito)
    assert r.estado == "SOLVED"
    assert r.comprobacion.startswith("coincide"), r.comprobacion
    assert "punto(s) reales de s" in r.comprobacion


def test_el_truco_del_s_real_sale_de_la_teoria():
    # En s=1 el condensador de 1 µF es 1 MΩ: la expresión y el motor deben dar lo mismo.
    c = _c(_cap("C1", "1 uF", "a", "b"))
    expr = _z(c).expresion
    assert sim.evalua(expr, {"s": Fraction(1), "C1": Fraction(1, 1000000)}) == Fraction(1000000)


# --------------------------------------------------------------------------- #
# La función de transferencia H(s) = Z2/(Z1+Z2) de un divisor (§4.12)
# --------------------------------------------------------------------------- #

def _divisor_rc():
    return _c(Component("V1", "V", q("1 V"), {"+": "in", "-": "0"}),
              _r("R1", "2 kohm", "in", "out"), _cap("C1", "1 uF", "out", "0"))


def _h(circuito, entrada="in", salida="out", comun="0"):
    return sim.funcion_transferencia(circuito, entrada, salida, comun, _sims(circuito))


def test_el_divisor_rc_da_h_de_s():
    r = _h(_divisor_rc())
    assert r.estado == "SOLVED"
    assert r.texto == "1/(s*C1)/(R1+1/(s*C1))"
    assert r.comprobacion.startswith("coincide")


def test_la_fuente_de_entrada_se_aparta_no_se_anula():
    r = _h(_divisor_rc())
    assert any(p.regla == "excitación" for p in r.pasos)
    assert not any(p.regla == "fuente de tensión a corto" for p in r.pasos)


def test_el_paso_de_la_excitacion_sale_una_vez():
    # la fuente se aparta en las dos reducciones (Z1 y Z2): un hecho, un paso
    r = _h(_divisor_rc())
    excit = [p for p in r.pasos if p.regla == "excitación"]
    assert len(excit) == 1


def test_el_divisor_resistivo_es_el_ganador_de_tension():
    c = _c(_r("R1", "2 kohm", "in", "out"), _r("R2", "3 kohm", "out", "0"))
    r = _h(c)
    assert r.estado == "SOLVED" and r.texto == "R2/(R1+R2)"
    assert r.comprobacion.startswith("coincide")


def test_la_escalera_con_paralelo_final_es_un_divisor():
    c = _c(_r("R1", "2 kohm", "in", "x"), _r("R2", "3 kohm", "x", "out"),
           _r("R3", "4 kohm", "out", "0"), _r("R4", "5 kohm", "out", "0"))
    r = _h(c)
    assert r.estado == "SOLVED"
    assert r.texto == "(R3//R4)/(R1+R2+R3//R4)"


def test_si_la_red_no_es_un_divisor_lo_resuelve_el_mna():
    # Un tercer camino directo in→0 rompe la hipótesis del divisor: el MNA
    # simbólico da la H(s) exacta (aquí la fuente fija `in`, así que R3 no manda).
    c = _c(_r("R1", "2 kohm", "in", "out"), _r("R2", "3 kohm", "out", "0"),
           _r("R3", "4 kohm", "in", "0"))
    r = _h(c)
    assert r.estado == "SOLVED" and r.texto == "R2/(R1+R2)"
    assert r.comprobacion.startswith("coincide")


def test_h_con_terminales_invalidos():
    c = _c(_r("R1", "2 kohm", "in", "out"))
    assert sim.funcion_transferencia(c, "in", "out", "out", _sims(c)).estado == "INVALID_INPUT"


def test_h_se_comprueba_aunque_cambien_los_valores():
    c = _c(_r("R1", "1 kohm", "in", "out"), _cap("C1", "2 uF", "out", "0"))
    r = _h(c)
    assert r.estado == "SOLVED" and r.comprobacion.startswith("coincide")


# --------------------------------------------------------------------------- #
# El álgebra mínima: producto, cociente y el símbolo `s`
# --------------------------------------------------------------------------- #

def test_texto_del_producto_y_del_cociente():
    s, r1 = sim.Valor("s"), sim.Valor("R1")
    assert sim.texto(sim.Producto(s, r1)) == "s*R1"
    assert sim.texto(sim.Cociente(sim.Valor("1", Fraction(1)), sim.Producto(s, r1))) == "1/(s*R1)"
    # el cociente parentiza el numerador compuesto; el denominador compuesto también
    assert sim.texto(sim.Cociente(sim.Serie(r1, s), r1)) == "(R1+s)/R1"


def test_evalua_con_el_simbolo_s():
    s, r1 = sim.Valor("s"), sim.Valor("R1")
    expr = sim.Serie(r1, sim.Producto(s, sim.Valor("L1")))
    assert sim.evalua(expr, {"R1": Fraction(3), "L1": Fraction(5), "s": Fraction(2)}) == Fraction(13)
    assert sim.simbolos_de(expr) == {"R1", "L1", "s"}


def test_el_servicio_incluye_l_y_c_en_los_simbolos(core):
    core.engineering.create_project("P")
    core.engineering.save_circuit("P", _c(_r("R1", "2 kohm", "a", "b"),
                                           _cap("C1", "1 uF", "a", "b")))
    v = core.engineering.equivalente_simbolico("P", "red", "a", "b")
    assert v.ok and v.texto == "1/(s*C1)//R1"


def test_el_servicio_da_h_de_s(core):
    core.engineering.create_project("P")
    core.engineering.save_circuit("P", _divisor_rc())
    v = core.engineering.funcion_transferencia("P", "red", "in", "out", "0")
    assert v.ok and v.texto == "1/(s*C1)/(R1+1/(s*C1))"
    assert v.comprobacion.startswith("coincide")


def test_el_servicio_da_h_en_jw_contrastada(core):
    core.engineering.create_project("P")
    core.engineering.save_circuit("P", _divisor_rc())
    v = core.engineering.contraste_frecuencia("P", "red", "in", "out", "0", "1 kHz")
    assert v.ok and v.texto == "1/(s*C1)/(R1+1/(s*C1))"
    assert "∠" in v.valor and v.valor.endswith("rad")
    assert v.comprobacion.startswith("coincide con el motor de CA")



# --------------------------------------------------------------------------- #
# La vista: el equivalente simbólico dentro del diálogo Thévenin/Norton
# --------------------------------------------------------------------------- #

def _panel(qtbot, core, circuit):
    from academic_core.ui.circuits import EngineeringPanel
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
    from academic_core.application.circuits import SimbolicoView
    from academic_core.ui.circuits import EngineeringPanel
    ok = EngineeringPanel._filas_simbolicas(
        SimbolicoView("SOLVED", "R1//R2+R3", ("paralelo: R1//R2",), "coincide", "2500 Ω"))
    assert ("Equivalente simbólico", "R1//R2+R3 = 2500 Ω") in ok
    assert ("Reducción", "paralelo: R1//R2") in ok
    malo = EngineeringPanel._filas_simbolicas(SimbolicoView("UNSUPPORTED", "", (), "queda un puente"))
    assert malo == [("Equivalente simbólico", "UNSUPPORTED: queda un puente")]


def test_el_dialogo_de_equivalente_ensena_lo_simbolico(qtbot, core, monkeypatch):
    panel = _panel(qtbot, core, _th())
    monkeypatch.setattr("academic_core.ui.circuits.prompt_form",
                        lambda *a, **k: {"pos": "x", "neg": "0"})
    panel._equivalent()
    filas = dict(panel.equiv.rows)
    assert filas.get("Equivalente simbólico") == "R1//R2+R3 = 2500 Ω"
    assert "Reducción" in filas
    assert filas["Contraste (motor exacto)"].startswith("coincide")
    assert not panel.equiv.isHidden()


def test_el_dialogo_ensena_z_de_s_cuando_hay_l_o_c(qtbot, core, monkeypatch):
    panel = _panel(qtbot, core, _c(_r("R1", "2 kohm", "a", "b"),
                                   _cap("C1", "1 uF", "a", "b")))
    monkeypatch.setattr("academic_core.ui.circuits.prompt_form",
                        lambda *a, **k: {"pos": "a", "neg": "b"})
    panel._equivalent()
    filas = dict(panel.equiv.rows)
    assert filas.get("Equivalente simbólico") == "1/(s*C1)//R1"
    assert filas["Contraste (motor exacto)"].startswith("coincide")
    assert not panel.equiv.isHidden()

