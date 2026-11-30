# SPDX-License-Identifier: MIT
# datos: local-only (§19.1, D17): transcripción de examen; no se distribuye
"""MIT OCW 6.012 final primavera 2001 (``final_spr01.pdf``, ``final_spr01_soln.pdf``) P3: el MOTOR resuelve y se compara con lo impreso (regla 11).

Revisión 2026-11-29 (regla «el motor resuelve el examen, la prueba solo comprueba»): la versión anterior transcribía la red YA reducida
a pequeña señal con gm = 40 mS, rπ = 2,5 k y ro = 50 k sacados de la solución, ponía un corto de 0,001 Ω y dividía la salida entre RL. Ahora
se transcribe el circuito de la figura del enunciado (pág. 7: Q1 en base común con la fuente de señal is ∥ RS e IBIAS en el emisor, I1 = 1 mA
al colector, que va a la base de Q2; Q2 en emisor común con I2 = 1 mA y la carga RC = 2,5 k; VCC = 5 V, VEE = -5 V) y el motor monta la
pequeña señal (``modelo_pequena_senal`` con gm, rπ y ro calculados por el motor desde IC, β = 100, VA = 50 V y kT/q = 0,025 V) y la resuelve
(``mna_simbolico``). Supuesto declarado: IC = 1 mA en los dos transistores (las fuentes ideales I1 e I2 fijan la corriente de colector;
se desprecia la base de Q2, como la solución). Cada bipuerta se mide como la define el curso: R_in con la salida en cortocircuito y R_out con
la entrada abierta (con RS en la primera etapa).
Tolerancia: media unidad de la última cifra impresa.
"""
from __future__ import annotations

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import mna_simbolico as MS
from academic_core.domain.circuits.circuits.pequena_senal_literal import modelo_pequena_senal, parametros_de_polarizacion
from academic_core.domain.circuits.units import parse_quantity as q

CATALOGO = {
    "P3(a) Rin1 = 25 ohm": ("1/gm = 25 ohm", "motor: modelo_pequena_senal + equivalente_literal"),
    "P3(a) Rout1 = 2,6 Mohm": ("ro[1 + gm(rpi || RS)]", "motor: modelo_pequena_senal + equivalente_literal"),
    "P3(b) Rin2 = 2,5 k, Gm2 = 40 mS, Rout2 = 50 k": ("rpi, gm, ro", "motor: parametros_de_polarizacion + equivalente_literal"),
    "P3(c) Ai = 100": ("Ai = Gmo2 Rin2 = 100", "DISCREPANCIA: el circuito completo da 93,3 (la aproximacion impresa sobreestima un 7 %; xfail estricto)"),
    "P2": ("BiCMOS: potencia, RD, excursion", "NO SOPORTADO: margen de modo comun y excursion del diferencial sin entrada del motor"),
    "P5": ("CMOS: VGG, ganancia, ancho de banda por constantes de tiempo, excursion", "EN OTRO FICHERO: test_circuits_mit_ocw_6012_q2_finales_motor.py (final_spr01 P5(a)-(d))"),
    "P1, P4": ("graficas y tabla cualitativa", "NO SOPORTADO"),
}

BJT = {"ic": "1 mA", "vt": "0.025 V", "beta": "100", "va": "50 V"}


def _amplificador():
    c = Circuit("p3")
    c.add(Component("V1", "V", q("5 V"), {"+": "vcc", "-": "0"}))
    c.add(Component("V2", "V", q("5 V"), {"+": "0", "-": "vee"}))
    c.add(Component("I1", "I", q("1 mA"), {"+": "c1", "-": "vcc"}))
    c.add(Component("I2", "I", q("1 mA"), {"+": "c2", "-": "vcc"}))
    c.add(Component("I3", "I", q("1 mA"), {"+": "e1", "-": "vee"}))          # IBIAS
    c.add(Component("I4", "I", q("1 A"), {"+": "e1", "-": "vee"}))           # is (señal, flecha hacia el emisor)
    c.add(Component("R1", "R", q("2.5 kohm"), {"1": "e1", "2": "vee"}))       # RS
    c.add(Component("R2", "R", q("2.5 kohm"), {"1": "0", "2": "c2"}))         # RC; su corriente de 1 a 2 es iOUT (flecha hacia el colector)
    c.add(Component("Q1", "Q", None, {"C": "c1", "B": "0", "E": "e1"}))
    c.add(Component("Q2", "Q", None, {"C": "c2", "B": "c1", "E": "vee"}))
    return c


def _etapa(transistor, pines, extra=()):
    c = Circuit("etapa")
    c.add(Component(transistor, "Q", None, pines))
    for comp in extra:
        c.add(comp)
    return modelo_pequena_senal(c, (), {transistor: BJT}).circuito


def _rth(circuito, nodo):
    e = MS.equivalente_literal(circuito, nodo, "0")
    assert e is not None and e.estado == "SOLVED", e
    return float(e.rth.numero)


def test_p3a_resistencia_de_entrada_de_la_primera_etapa():
    red = _etapa("Q1", {"C": "c1", "B": "0", "E": "e1"}, [Component("V9", "V", q("0 V"), {"+": "c1", "-": "0"})])
    assert _rth(red, "e1") == pytest.approx(25.0, abs=0.5)                     # oficial: Rin1 = 1/gm = 25 ohm


def test_p3a_resistencia_de_salida_de_la_primera_etapa():
    red = _etapa("Q1", {"C": "c1", "B": "0", "E": "e1"}, [Component("R1", "R", q("2.5 kohm"), {"1": "e1", "2": "0"})])
    assert _rth(red, "c1") * 1e-6 == pytest.approx(2.6, abs=0.05)              # oficial: Rout1 = 2,6 Mohm


def test_p3b_segunda_etapa():
    entrada = _etapa("Q2", {"C": "c2", "B": "b2", "E": "0"}, [Component("V9", "V", q("0 V"), {"+": "c2", "-": "0"})])
    salida = _etapa("Q2", {"C": "c2", "B": "b2", "E": "0"})
    assert _rth(entrada, "b2") * 1e-3 == pytest.approx(2.5, abs=0.05)          # oficial: Rin2 = rpi = 2,5 k
    assert float(parametros_de_polarizacion("Q2", "Q", BJT)["gm"]) * 1e3 == pytest.approx(40, abs=0.5)   # oficial: Gm2 = 40 mS
    assert _rth(salida, "c2") * 1e-3 == pytest.approx(50, abs=0.5)             # oficial: Rout2 = ro = 50 k


def _ai():
    ps = modelo_pequena_senal(_amplificador(), "I4", {"Q1": BJT, "Q2": BJT})
    s = MS.solucion_mna(ps.circuito, {"I4": "Is"})
    assert s is not None and s.estado == "SOLVED", s
    return s.corrientes["R2"]                                                    # iOUT como múltiplo de Is


def test_p3c_ganancia_del_motor():
    """No es la comparación oficial (esa es la xfail de abajo): fija lo que da el motor, iOUT = (1334000/14301)·Is ≈ 93,3·Is."""
    assert _ai().texto == "1334000/14301*Is"


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="DISCREPANCIA: la red completa da Ai = 93,3; el impreso (100) usa Rs >> Rin1, Rout1 >> Rin2, Rout2 >> RL")
def test_p3c_ganancia_de_corriente_cargada():
    assert float(_ai().evalua({"Is": 1})) == pytest.approx(100.0, abs=0.5)      # oficial: Ai = 100


def test_catalogo_cuenta_honestamente():
    ok = [k for k, v in CATALOGO.items() if v[1].startswith("motor")]
    di = [k for k, v in CATALOGO.items() if v[1].startswith("DISCREPANCIA")]
    ns = [k for k, v in CATALOGO.items() if v[1].startswith("NO SOPORTADO")]
    assert (len(ok), len(di), len(ns)) == (3, 1, 2) and len(CATALOGO) == 7
