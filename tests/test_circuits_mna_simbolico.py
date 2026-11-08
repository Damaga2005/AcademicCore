# SPDX-License-Identifier: MIT
"""§4.11/§4.12: el MNA simbólico — la red que serie/paralelo no cierra.

Un puente (o cualquier red que no se reduzca) deja de declararse: el MNA
simbólico da una **razón exacta de polinomios** en `s` y en los símbolos, y el
motor exacto en un `s` real la comprueba. Lo que aún queda fuera —fuentes
dependientes (`Av0`), demasiadas incógnitas— se declara, no se aproxima.
"""

from __future__ import annotations

import os
from fractions import Fraction

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import (
    mna_simbolico as mna,
    simbolico as sim,
)
from academic_core.domain.circuits.units import parse_quantity as q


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


def _r(ref, valor, a, b):
    return Component(ref, "R", q(valor), {"1": a, "2": b})


def _cap(ref, valor, a, b):
    return Component(ref, "C", q(valor), {"1": a, "2": b})


def _v(ref, valor, p, n):
    return Component(ref, "V", q(valor), {"+": p, "-": n})


def _sims(circuit):
    return {c.ref: c.ref for c in circuit.components if c.type.upper() in ("R", "L", "C")}


def _puente(**extra):
    comps = [_r("R1", "2 kohm", "a", "x"), _r("R2", "3 kohm", "x", "b"),
             _r("R3", "4 kohm", "a", "y"), _r("R4", "5 kohm", "y", "b"),
             _r("R5", "6 kohm", "x", "y")]
    return _c(*comps, *extra.values())


# --------------------------------------------------------------------------- #
# La negación, que el MNA necesita para las sumas con signo
# --------------------------------------------------------------------------- #

def test_el_neg_se_escribe_y_se_parentiza():
    a, b, c = sim.Valor("A"), sim.Valor("B"), sim.Valor("C")
    assert sim.texto(sim.Neg(a)) == "-A"
    assert sim.texto(sim.Serie(a, sim.Neg(b))) == "A-B"
    assert sim.texto(sim.Serie(a, sim.Neg(sim.Serie(b, c)))) == "A-(B+C)"
    assert sim.texto(sim.Neg(sim.Producto(a, b))) == "-A*B"


def test_el_neg_se_evalua_y_declara_sus_simbolos():
    expr = sim.Serie(sim.Valor("R1"), sim.Neg(sim.Valor("R2")))
    assert sim.evalua(expr, {"R1": Fraction(5), "R2": Fraction(2)}) == 3
    assert sim.simbolos_de(expr) == {"R1", "R2"}


# --------------------------------------------------------------------------- #
# El puente: razón exacta, con y sin `s`
# --------------------------------------------------------------------------- #

def test_el_puente_da_una_razon_exacta_y_contrastada():
    c = _puente()
    r = sim.equivalente_simbolico(c, "a", "b", _sims(c))
    assert r.estado == "SOLVED"
    assert "/(" in r.texto                      # numerador y denominador: una razón
    assert r.comprobacion.startswith("coincide con el motor exacto")
    assert r.valor.endswith("Ω")                # doble vista, sin `s`
    assert [p.regla for p in r.pasos] == ["MNA simbólico", "Cramer"]


def test_el_puente_con_condensador_depende_de_s():
    c = _puente(C1=_cap("C1", "1 uF", "x", "y"))
    r = sim.equivalente_simbolico(c, "a", "b", _sims(c))
    assert r.estado == "SOLVED"
    assert "s*C1" in r.texto
    assert r.comprobacion.startswith("coincide con el motor exacto")
    assert "4 punto" in r.comprobacion          # con `s` se prueban varios puntos


def test_la_razon_del_puente_se_evalua_igual_que_a_mano():
    # Puente en equilibrio (los cinco iguales): R5 no lleva corriente y
    # Z(a,b) = (R1+R2)//(R3+R4) = 2R//2R = R. La razón del MNA lo dice.
    c = _c(_r("R1", "1 ohm", "a", "x"), _r("R2", "1 ohm", "x", "b"),
           _r("R3", "1 ohm", "a", "y"), _r("R4", "1 ohm", "y", "b"),
           _r("R5", "1 ohm", "x", "y"))
    r = sim.equivalente_simbolico(c, "a", "b", {f"R{i}": "R" for i in range(1, 6)})
    assert sim.evalua(r.expresion, {"R": Fraction(1)}) == Fraction(1)
    assert sim.evalua(r.expresion, {"R": Fraction(3)}) == Fraction(3)


# --------------------------------------------------------------------------- #
# H(s) de una red que no es un divisor
# --------------------------------------------------------------------------- #

def _no_divisor():
    # in —R1— mid —R2— out —R3— 0, con C1 en `mid`: el divisor no se sostiene.
    return _c(_v("V1", "1 V", "in", "0"), _r("R1", "1 kohm", "in", "mid"),
              _r("R2", "2 kohm", "mid", "out"), _r("R3", "3 kohm", "out", "0"),
              _cap("C1", "1 uF", "mid", "0"))


def test_la_red_no_divisora_da_h_exacta():
    c = _no_divisor()
    r = sim.funcion_transferencia(c, "in", "out", "0", _sims(c))
    assert r.estado == "SOLVED"
    assert r.texto == "R3/(s*C1*R1*R2+s*C1*R1*R3+R1+R2+R3)"
    assert r.comprobacion.startswith("coincide con el motor exacto")


def test_el_contraste_a_jw_del_no_divisor():
    c = _no_divisor()
    r = sim.contraste_frecuencia(c, "in", "out", "0", "1 kHz", _sims(c))
    assert r.estado == "SOLVED"
    assert "∠" in r.valor and r.valor.endswith("rad")
    assert r.comprobacion.startswith("coincide con el motor de CA")


# --------------------------------------------------------------------------- #
# Los límites que quedan: se declaran, no se aproximan
# --------------------------------------------------------------------------- #

def test_un_tipo_fuera_de_alcance_sigue_declarandose():
    # Un diodo no es del MNA simbólico (ni el motor lineal lo lleva sin punto de
    # trabajo): se declara, no se aproxima.
    c = _c(_v("V1", "1 V", "in", "0"), _r("R1", "1 kohm", "in", "out"),
           _r("R2", "1 kohm", "out", "0"),
           Component("D1", "D", None, {"A": "out", "K": "0"}))
    r = sim.funcion_transferencia(c, "in", "out", "0", _sims(c))
    assert r.estado == "UNSUPPORTED"
    assert "cubre R, L, C, V e I" in r.texto


def test_malla_densa_de_13_incognitas_ya_no_tiene_tope():
    # Malla densa de 14 nudos (13 incógnitas): antes LIMIT_EXCEEDED (tope 8 hasta el
    # 2026-11-02, 12 hasta el 2026-11-08); ahora Bareiss, contrastado por Thévenin.
    # Con R iguales, Z(n0, n1) de un grafo completo K_m es 2R/m = 2000/14 Ω.
    comps, k = [], 0
    for i in range(14):
        for j in range(i + 1, 14):
            k += 1
            comps.append(_r(f"R{k}", "1 kohm", f"n{i}", f"n{j}"))
    r = mna.equivalente_mna(_c(*comps), "n0", "n1", {})
    assert r is not None and r.estado == "SOLVED"
    assert r.comprobacion.startswith("coincide")
    assert r.texto == "1000/7"


def test_una_red_abierta_se_queda_en_el_otro_camino():
    # Sin camino entre los terminales el MNA es singular: no inventa un informe.
    c = _c(_r("R1", "1 kohm", "a", "x"), _r("R2", "1 kohm", "y", "b"))
    assert mna.equivalente_mna(c, "a", "b", _sims(c)) is None
    assert sim.equivalente_simbolico(c, "a", "b", _sims(c)).estado == "ABIERTO"


# --------------------------------------------------------------------------- #
# El servicio lo sirve sin tocar la UI (solo viaja el texto)
# --------------------------------------------------------------------------- #

def test_el_servicio_resuelve_el_puente(core):
    core.engineering.create_project("P")
    core.engineering.save_circuit("P", _puente())
    v = core.engineering.equivalente_simbolico("P", "red", "a", "b")
    assert v.ok and "/(" in v.texto
    assert v.comprobacion.startswith("coincide")
    assert any(p.startswith("MNA simbólico") for p in v.pasos)
