# SPDX-License-Identifier: MIT
"""CI-4 §7.8: las reglas eléctricas del DRC que faltaban (`drc_electrico`).

Dos clases de evidencia:

1. **Casos con nombre** por regla, con el positivo y su vecino negativo.
2. **Contraste diferencial con el MNA** sobre 600 circuitos aleatorios
   sembrados de R, C, L, V e I. El DRC solo mira el grafo; el MNA resuelve
   el sistema con `Fraction`. En DC una C es un abierto (aquí: fuente de
   0 A, que conserva el nudo) y una L un corto (fuente de 0 V). Para estas
   redes con R > 0 la matriz es singular **si y solo si** hay un defecto
   topológico, así que el DRC tiene que dar error estructural exactamente
   cuando el MNA no resuelve. El oráculo es otro algoritmo (álgebra lineal
   exacta), no la misma búsqueda en el grafo.

Lo que no se prueba aquí: fuentes dependientes, transformador y bloques en
el contraste aleatorio (sus reglas son casos con nombre).
"""

from __future__ import annotations

import random
from decimal import Decimal

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import drc_electrico as DE
from academic_core.domain.circuits.circuits.editor import drc
from academic_core.domain.circuits.mna.result import SolveStatus
from academic_core.domain.circuits.mna.solver import solve_linear_dc
from academic_core.domain.circuits.units import parse_quantity as q

ESTRUCTURALES = {"E-FLOTANTE", "E-CORTE-I", "E-LAZO-V", "E-V-PARALELO", "E-V-CORTO",
                 "E-SIN-REF"}


def _c(*piezas):
    c = Circuit("t")
    for ref, tipo, valor, pines, *params in piezas:
        c.add(Component(ref, tipo, q(valor) if valor else None, pines,
                        params[0] if params else {}))
    return c


def _codigos(c, analisis=None):
    return [h.codigo for h in drc(c, analisis)]


# ----------------------------------------------------------------- flotantes ----

def test_nudo_que_solo_llega_por_un_condensador_es_flotante():
    c = _c(("V1", "V", "5 V", {"+": "a", "-": "0"}),
           ("R1", "R", "1 kohm", {"1": "a", "2": "0"}),
           ("C1", "C", "1 uF", {"1": "a", "2": "b"}),
           ("C2", "C", "1 uF", {"1": "b", "2": "0"}))
    h = [x for x in drc(c) if x.codigo == "E-FLOTANTE"]
    assert len(h) == 1 and h[0].ref == "b" and "C1, C2" in h[0].motivo
    # con una R a tierra deja de serlo
    c.add(Component("R2", "R", q("1 Mohm"), {"1": "b", "2": "0"}))
    assert "E-FLOTANTE" not in _codigos(c)


def test_puerta_del_mosfet_aislada_es_flotante():
    p = {"polarity": "NMOS"}
    c = _c(("V1", "V", "5 V", {"+": "d", "-": "0"}),
           ("M1", "M", "", {"D": "d", "G": "g", "S": "0", "B": "0"}, p))
    h = [x for x in drc(c) if x.codigo == "E-FLOTANTE"]
    assert len(h) == 1 and h[0].ref == "g" and "no conduce en DC" in h[0].motivo


def test_nudo_entre_dos_fuentes_de_corriente_es_corte_de_corriente():
    c = _c(("I1", "I", "1 mA", {"+": "a", "-": "0"}),
           ("I2", "I", "1 mA", {"+": "0", "-": "a"}))
    h = [x for x in drc(c) if x.codigo == "E-CORTE-I"]
    assert len(h) == 1 and "I1, I2" in h[0].motivo


def test_salida_del_opamp_tiene_camino_a_tierra():
    c = _c(("V1", "V", "1 V", {"+": "in", "-": "0"}),
           ("R1", "R", "1 kohm", {"1": "in", "2": "n"}),
           ("R2", "R", "2 kohm", {"1": "n", "2": "out"}),
           ("O1", "O", "", {"+": "0", "-": "n", "o": "out"}))
    assert not [x for x in drc(c) if x.severidad == "error"]


# --------------------------------------------------------------------- lazos ----

def test_lazo_de_tres_fuentes_y_bobinas():
    c = _c(("V1", "V", "1 V", {"+": "a", "-": "0"}),
           ("V2", "V", "1 V", {"+": "b", "-": "a"}),
           ("L1", "L", "1 mH", {"1": "b", "2": "0"}),
           ("R1", "R", "1 kohm", {"1": "b", "2": "0"}))
    h = [x for x in drc(c) if x.codigo == "E-LAZO-V"]
    assert len(h) == 1 and "V1" in h[0].motivo and "V2" in h[0].motivo \
        and "L1" in h[0].motivo and "bobinas" in h[0].motivo


def test_dos_bobinas_en_paralelo_y_bobina_en_corto():
    c = _c(("V1", "V", "1 V", {"+": "a", "-": "0"}),
           ("R1", "R", "1 kohm", {"1": "a", "2": "b"}),
           ("L1", "L", "1 mH", {"1": "b", "2": "0"}),
           ("L2", "L", "2 mH", {"1": "b", "2": "0"}),
           ("L3", "L", "1 mH", {"1": "b", "2": "b"}))
    motivos = [x.motivo for x in drc(c) if x.codigo == "E-LAZO-V"]
    assert any("bobinas solas" in m for m in motivos)
    assert any("misma red" in m for m in motivos)


def test_fuentes_en_paralelo_no_se_repiten_como_lazo():
    c = _c(("V1", "V", "1 V", {"+": "a", "-": "0"}),
           ("V2", "V", "2 V", {"+": "a", "-": "0"}))
    cods = _codigos(c)
    assert "E-V-PARALELO" in cods and "E-LAZO-V" not in cods


# --------------------------------------------------------- dos salidas, op-amp ----

def test_dos_opamps_en_la_misma_salida():
    c = _c(("V1", "V", "1 V", {"+": "in", "-": "0"}),
           ("O1", "O", "", {"+": "in", "-": "out", "o": "out"}),
           ("O2", "O", "", {"+": "in", "-": "out", "o": "out"}),
           ("R1", "R", "1 kohm", {"1": "out", "2": "0"}))
    h = [x for x in drc(c) if x.codigo == "E-DOS-SALIDAS"]
    assert len(h) == 1 and "O1, O2" in h[0].motivo


def test_fuente_a_tierra_y_opamp_en_la_misma_red():
    c = _c(("V1", "V", "1 V", {"+": "out", "-": "0"}),
           ("O1", "O", "", {"+": "0", "-": "out", "o": "out"}))
    assert "E-DOS-SALIDAS" in _codigos(c)


def test_comparador_sin_realimentacion_y_schmitt():
    base = (("V1", "V", "1 V", {"+": "in", "-": "0"}),
            ("O1", "O", "", {"+": "in", "-": "ref", "o": "out"}),
            ("R1", "R", "1 kohm", {"1": "ref", "2": "0"}),
            ("R9", "R", "1 kohm", {"1": "out", "2": "0"}))
    h = [x for x in drc(_c(*base)) if x.codigo == "A-SIN-REALIM"]
    assert len(h) == 1 and "Schmitt" not in h[0].motivo
    schmitt = _c(*base, ("R2", "R", "10 kohm", {"1": "out", "2": "in"}))
    h = [x for x in drc(schmitt) if x.codigo == "A-SIN-REALIM"]
    assert len(h) == 1 and "Schmitt" in h[0].motivo
    # realimentación por la tierra no cuenta, por una R a la entrada − sí
    inversor = _c(*base, ("R3", "R", "10 kohm", {"1": "out", "2": "ref"}))
    assert "A-SIN-REALIM" not in _codigos(inversor)


def test_seguidor_tiene_realimentacion():
    c = _c(("V1", "V", "1 V", {"+": "in", "-": "0"}),
           ("O1", "O", "", {"+": "in", "-": "out", "o": "out"}))
    assert "A-SIN-REALIM" not in _codigos(c)


# ------------------------------------------------------------- valores, modelos ----

@pytest.mark.parametrize("tipo, valor, que", [
    ("R", "0 ohm", "cable"), ("R", "-1 kohm", "negativa"),
    ("C", "-1 uF", "negativa"), ("L", "0 H", "nula"),
])
def test_valores_imposibles(tipo, valor, que):
    pines = {"1": "a", "2": "0"}
    c = _c(("V1", "V", "1 V", {"+": "a", "-": "0"}) if tipo != "L" else
           ("I1", "I", "1 mA", {"+": "a", "-": "0"}),
           ("X1".replace("X", tipo), tipo, valor, pines))
    h = [x for x in drc(c) if x.codigo == "E-VALOR"]
    assert len(h) == 1 and que in h[0].motivo


def test_modelo_incompleto_o_con_sobras():
    c = _c(("V1", "V", "5 V", {"+": "a", "-": "0"}),
           ("R1", "R", "1 kohm", {"1": "a", "2": "b"}),
           ("D1", "D", "", {"A": "b", "K": "0"}, {"Is": q("1e-14 A"), "n": q("1")}),
           ("D2", "D", "", {"A": "b", "K": "0"},
            {"Is": q("1e-14 A"), "n": q("1"), "Vt": q("25 mV"), "nombre": "x"}),
           ("D3", "D", "", {"A": "b", "K": "0"},
            {"Is": q("-1e-14 A"), "n": q("1"), "Vt": q("25 mV")}),
           ("D4", "D", "", {"A": "b", "K": "0"},
            {"kind": "ZENER", "Is": q("1e-14 A"), "n": q("1"), "Vt": q("25 mV")}))
    h = {x.ref: x.motivo for x in drc(c) if x.codigo == "E-MODELO"}
    assert "faltan Vt" in h["D1"]
    assert "sobran nombre" in h["D2"]
    assert "dominio" in h["D3"]
    assert "faltan Iz, Vz, nz" in h["D4"]


def test_ac_sin_analisis_solo_con_la_lista():
    c = _c(("V1", "V", "1 V", {"+": "a", "-": "0"}, {"ac_mag": q("1 V")}),
           ("R1", "R", "1 kohm", {"1": "a", "2": "0"}))
    assert "I-AC-SIN-ANALISIS" not in _codigos(c)               # sin lista: no se sabe
    assert "I-AC-SIN-ANALISIS" in _codigos(c, [{"tipo": "op"}])
    assert "I-AC-SIN-ANALISIS" not in _codigos(c, [{"tipo": "ac"}])


# --------------------------------------------- contraste diferencial con el MNA ----

def _equivalente_dc(c: Circuit) -> Circuit:
    """C → fuente de 0 A (abierto que conserva el nudo); L → fuente de 0 V."""
    out = Circuit("dc")
    k = 9000
    for x in c.components:
        t = x.type.upper()
        if t == "C":
            k += 1
            out.add(Component(f"I{k}", "I", q("0 A"), {"+": x.pins["1"], "-": x.pins["2"]}))
        elif t == "L":
            k += 1
            out.add(Component(f"V{k}", "V", q("0 V"), {"+": x.pins["1"], "-": x.pins["2"]}))
        else:
            out.add(x)
    return out


def _aleatorio(rng: random.Random, i: int) -> Circuit:
    nudos = ["0"] + [f"n{j}" for j in range(rng.randint(1, 4))]
    c = Circuit(f"r{i}")
    for j in range(rng.randint(1, 6)):
        t = rng.choice("RRRCLVI")
        a, b = rng.choice(nudos), rng.choice(nudos)
        if a == b and t in "RC":
            b = rng.choice([n for n in nudos if n != a] or [a])
        valor = {"R": f"{rng.randint(1, 9)} kohm", "C": "1 uF", "L": "1 mH",
                 "V": f"{rng.randint(1, 9)} V", "I": f"{rng.randint(1, 9)} mA"}[t]
        pines = {"1": a, "2": b} if t in "RCL" else {"+": a, "-": b}
        c.add(Component(f"{t}{j + 1}", t, q(valor), pines))
    return c


def test_el_drc_dice_error_estructural_si_y_solo_si_el_mna_no_resuelve():
    rng = random.Random(20261031)
    casos = errores = 0
    for i in range(600):
        c = _aleatorio(rng, i)
        if not any(n.upper() in ("0", "GND") for n in c.nets):
            continue
        estructural = bool(ESTRUCTURALES & set(_codigos(c)))
        res = solve_linear_dc(_equivalente_dc(c))
        resuelve = res.status is SolveStatus.SOLVED
        assert estructural is not resuelve, (
            [f"{x.ref} {x.type} {x.pins}" for x in c.components], _codigos(c), res.status)
        casos += 1
        errores += estructural
    # la muestra tiene que tener de las dos clases, si no el contraste no dice nada
    assert casos > 500 and 50 < errores < casos - 50, (casos, errores)


def test_reglas_sin_tierra_no_inventan_flotantes():
    c = _c(("R1", "R", "1 kohm", {"1": "a", "2": "b"}))
    assert DE.flotantes(c) == []
    assert "E-SIN-REF" in _codigos(c)


def test_valores_decimales_exactos():
    assert DE.valores(_c(("R1", "R", "1e-30 ohm", {"1": "a", "2": "0"}))) == []
    assert Decimal("1e-30") > 0


def test_uniones_de_semiconductor_conducen_en_dc():
    """Nudos a los que solo se llega por la unión de un D, un BJT o un JFET.

    Oráculo: el motor no lineal converge en estos circuitos (con el C
    quitado, como hace su equivalente DC), así que no son flotantes.
    """
    from academic_core.domain.circuits.mna.analysis import dc_equivalent
    from academic_core.domain.circuits.mna.nonlinear import solve_nonlinear_dc
    diodo = {"Is": q("1e-14 A"), "n": q("1"), "Vt": q("25.85 mV")}
    bjt = {"polarity": "NPN", "Is": q("1e-16 A"), "Bf": q("100"), "Br": q("1"),
           "Nf": q("1"), "Nr": q("1"), "Vt": q("25.85 mV")}
    c = _c(("V1", "V", "5 V", {"+": "a", "-": "0"}),
           ("R1", "R", "1 kohm", {"1": "a", "2": "x"}),
           ("D1", "D", "", {"A": "x", "K": "b"}, diodo),
           ("C1", "C", "1 uF", {"1": "b", "2": "0"}),
           ("D2", "D", "", {"A": "b", "K": "0"}, diodo),
           ("Q1", "Q", "", {"C": "a", "B": "x", "E": "e"}, bjt),
           ("C2", "C", "1 uF", {"1": "e", "2": "0"}),
           ("R2", "R", "1 kohm", {"1": "e", "2": "0"}))
    assert not [x for x in drc(c) if x.severidad == "error"], drc(c)
    assert solve_nonlinear_dc(dc_equivalent(c)).status.name == "CONVERGED"


def test_el_solver_dice_la_causa_en_lenguaje_de_circuito():
    """§7.8: la matriz singular se traduce («la columna 1 se anula» no basta)."""
    from academic_core.domain.circuits.circuits.solver import resolver_dc
    from academic_core.domain.circuits.mna.errors import (
        NumericalSolveError,
        SingularSystemError,
    )
    corte = _c(("V1", "V", "5 V", {"+": "a", "-": "0"}),
               ("R1", "R", "1 kohm", {"1": "a", "2": "0"}),
               ("I1", "I", "1 mA", {"+": "a", "-": "b"}),
               ("I2", "I", "1 mA", {"+": "b", "-": "0"}))
    with pytest.raises(SingularSystemError, match="E-CORTE-I en b"):
        resolver_dc(corte)
    lazo = _c(("V1", "V", "5 V", {"+": "a", "-": "0"}),
              ("V2", "V", "5 V", {"+": "a", "-": "b"}),
              ("V3", "V", "5 V", {"+": "b", "-": "0"}),
              ("R1", "R", "1 kohm", {"1": "a", "2": "0"}))
    with pytest.raises((NumericalSolveError, SingularSystemError), match="E-LAZO-V"):
        resolver_dc(lazo)
