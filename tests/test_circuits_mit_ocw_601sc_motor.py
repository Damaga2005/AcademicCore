# SPDX-License-Identifier: MIT
# datos: local-only (§19.1, D17): transcripción de examen; no se distribuye
"""Regla 11 (2026-11-28): MIT OCW 6.01SC *Introduction to EECS I* (primavera 2011), soluciones
oficiales de los exámenes, apartados de circuitos, resueltos por el MOTOR (`resolver_dc`, Thévenin
y Norton del laboratorio, op-amp ideal `O` y `sintesis_opamp.dc_con_limites` para la saturación).

Fuentes (PDF de OCW con texto; se leyeron también las figuras, a 70 ppp, el 2026-11-28; no se copian):
``mit6_01scs11_mid02_f10_sol.pdf`` (cabecera «Midterm 2 Solutions — Spring 10»),
``mit6_01scs11_final_f10_sol.pdf``, ``mit6_01scs11_final_s10_sol.pdf``,
``mit6_01scs11_final_f09_sol.pdf`` y ``mit6_01scs11_final_s11_sol.pdf``, del curso
``6-01sc-introduction-to-electrical-engineering-and-computer-science-i-spring-2011``.

La topología de cada circuito se transcribe de la figura de la solución, contrastada con las
ecuaciones de nudo que la propia solución escribe. Los valores esperados son las cifras impresas
(exactas: fracciones de 1 Ω, 10 V…), así que la tolerancia es **igualdad exacta** de `Fraction`, salvo
el rango sin saturar, que el motor halla con un op-amp de A0 = 1e6 (tolerancia 1e-4 V, del A0 finito).
Valida estos apartados, no la corrección general del motor.

Regla (2026-11-29, AGENTS.md regla 11): la prueba **solo transcribe** el enunciado (topología de
la figura, datos, qué se pregunta) y compara con la cifra o la expresión impresa. Todo cálculo lo
hace el motor: las respuestas literales («VT = Vx/4», «2R», «3V1 + 4V2 = 26») las da el MNA
simbólico (`mna_simbolico.solucion_mna`, `equivalente_literal`, `equivalente_mna`,
`transferencia_mna`, `relacion_lineal`) y el rango sin saturar, `sintesis_opamp.rango_lineal`.
La comparación de una expresión literal con la impresa se hace **evaluando las dos** en tres
juegos de valores exactos (la impresa transcrita tal cual, como función).
"""

from __future__ import annotations

from fractions import Fraction as F

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import mna_simbolico as M
from academic_core.domain.circuits.circuits import sintesis_opamp as SO
from academic_core.domain.circuits.circuits.simbolico import evalua
from academic_core.domain.circuits.circuits.solver import resolver_dc
from academic_core.domain.circuits.units import parse_quantity as q

OK, DISC, NS, EXCL = "coincide", "discrepa", "no soportado", "excluido"
CATALOGO = {
    ("mid2 S10", "1a Io"): (OK, "1 A"),
    ("mid2 S10", "1b Vo"): (OK, "8 V"),
    ("mid2 S10", "2a Vo/Vi"): (OK, "-1/4"),
    ("mid2 S10", "2b Vo/Vi"): (OK, "5/4"),
    ("mid2 S10", "3a diseño"): (EXCL, "diseño con respuesta no única (la propia solución lo dice): no hay cifra que comparar"),
    ("mid2 S10", "7 VT, RT, IN, RN"): (OK, "Vx/4, 3Rx/4, Vx/(3Rx), 3Rx/4"),
    ("final F10", "1.2 escalera 1"): (OK, "2R"),
    ("final F10", "1.2 escalera 2"): (OK, "5R/3"),
    ("final F10", "2 V-"): (OK, "Vo/4"),
    ("final F10", "2 V+"): (OK, "Vi/2 + 2,5 V"),
    ("final F10", "2 Vo"): (OK, "2Vi + 10 V"),
    ("final F10", "2 rango sin saturar"): (OK, "-5 V < Vi < 0"),
    ("final S10", "5a Vth, Rth"): (OK, "7,5 V; 0,75 Ω"),
    ("final S10", "5b Vth, Rth"): (OK, "10 V; 4 Ω"),
    ("final S10", "5c Vth, Rth"): (OK, "10 V; 4 Ω"),
    ("final S10", "5d Vth, Rth"): (OK, "10 V; 2 Ω (op-amp seguidor)"),
    ("final F09", "4A.1 Dana V1..V3"): (OK, "7,5; 5,0; 2,5 V"),
    ("final F09", "4A.3 Flann V1..V3"): (OK, "8,75; 5; 1,25 V"),
    ("final S11", "1 relación V1, V2"): (OK, "3V1 + 4V2 = 26"),
}


def _txt(valor) -> str:
    """Número exacto como texto decimal (los de la prueba tienen desarrollo finito)."""
    from decimal import Decimal
    f = F(valor)
    return str(Decimal(f.numerator) / Decimal(f.denominator))


def _c(nombre: str, *elems) -> Circuit:
    c = Circuit(nombre)
    for ref, tipo, valor, pines in elems:
        unidad = {"R": "ohm", "V": "V", "I": "A"}.get(tipo)
        c.add(Component(ref, tipo, q(f"{_txt(valor)} {unidad}") if unidad else None, pines))
    return c


def R(ref, a, b, v):
    return (ref, "R", v, {"1": a, "2": b})


def V(ref, p, n, v):
    return (ref, "V", v, {"+": p, "-": n})


def I(ref, desde, hacia, v):
    """Fuente que saca ``v`` A del nudo ``desde`` y los mete en ``hacia`` (la flecha del dibujo
    apunta a ``hacia``). Convenio del motor, medido aquí: la corriente entra al circuito por «+»."""
    return (ref, "I", v, {"+": hacia, "-": desde})


def O(ref, mas, menos, sal):
    return (ref, "O", None, {"+": mas, "-": menos, "o": sal})


def _v(c, n="vo"):
    return F(resolver_dc(c).solucion.tensiones[n])


def _thevenin(c, mas, menos):
    inf = resolver_dc(c, "THEVENIN", (mas, menos))
    eq = {k.lower(): v for k, v in inf.equivalente.items()}
    return F(eq["vth"]), F(eq["rth"])


JUEGOS = ({"Vx": F(4), "Rx": F(4), "R": F(1), "Vi": F(-3), "V1": F(2), "V2": F(5)},
          {"Vx": F(7), "Rx": F(10), "R": F(3), "Vi": F(1, 2), "V1": F(-1), "V2": F(3)},
          {"Vx": F(-2), "Rx": F(1, 3), "R": F(100), "Vi": F(0), "V1": F(9), "V2": F(-4)})


def _igual(motor, impresa) -> bool:
    """``motor``: Razon o árbol del motor; ``impresa``: la respuesta oficial transcrita como función."""
    for j in JUEGOS:
        a = motor.evalua(j) if isinstance(motor, M.Razon) else evalua(motor, j)
        if a != impresa(j):
            return False
    return True


# -- Midterm 2 (Spring 10) ------------------------------------------------------------------

def test_mid2_1a_corriente_de_la_fuente():
    c = _c("1a", V("V1", "a", "0", 2), R("R1", "a", "0", 1), I("I1", "0", "a", 1))
    # Io: la flecha de la figura sale por el + de la fuente; el motor da la corriente de + a − por dentro
    assert -F(resolver_dc(c).solucion.corrientes["V1"]) == 1


def test_mid2_1b_tension_de_salida():
    c = _c("1b", V("V1", "a", "0", 10), R("R1", "a", "t", 1), R("R2", "t", "m", 1),
           R("R3", "a", "m", 1), R("R4", "m", "0", 1))
    assert _v(c, "t") == 8


def _h(c):
    inf = M.transferencia_mna(c, "vi", "vo", "0")
    assert inf is not None and inf.estado == "SOLVED", inf
    return inf.expresion


def test_mid2_2a_inversor_con_red_en_t():
    c = _c("2a", V("V1", "vi", "0", 1), R("R1", "vi", "x", 1), R("R2", "x", "m", 1),
           R("R3", "m", "vo", 1), R("R4", "x", "vo", 1), O("O1", "0", "m", "vo"))
    assert _igual(_h(c), lambda j: F(-1, 4))                     # impreso: Vo/Vi = −1/4


def test_mid2_2b_no_inversor_con_red_en_t():
    c = _c("2b", V("V1", "vi", "0", 1), O("O1", "vi", "m", "vo"), R("R1", "m", "vo", 1),
           R("R2", "m", "x", 1), R("R3", "x", "vo", 1), R("R4", "x", "0", 1))
    assert _igual(_h(c), lambda j: F(5, 4))                      # impreso: Vo/Vi = 5/4


def test_mid2_7_thevenin_y_norton_literales():
    """Figura: Vx, 2Rx en serie y el puerto sobre Rx, con otra Rx a tierra. Impreso: VT = Vx/4,
    RT = 3Rx/4, IN = Vx/(3Rx), RN = 3Rx/4."""
    c = _c("7", V("V1", "top", "0", 4), R("R1", "top", "np", 8), R("R2", "np", "nm", 4),
           R("R3", "nm", "0", 4))
    e = M.equivalente_literal(c, "np", "nm", {"V1": "Vx", "R1": "2*Rx", "R2": "Rx", "R3": "Rx"})
    assert e is not None and e.estado == "SOLVED", e
    assert _igual(e.vth, lambda j: j["Vx"] / 4)
    assert _igual(e.rth, lambda j: 3 * j["Rx"] / 4)
    assert _igual(e.i_norton, lambda j: j["Vx"] / (3 * j["Rx"]))


# -- Final Fall 10 -------------------------------------------------------------------------

def _z(c, simbolos):
    inf = M.equivalente_mna(c, "a", "0", simbolos)
    assert inf is not None and inf.estado == "SOLVED", inf
    return inf.expresion


def test_final_f10_escaleras_literales():
    """Todas las resistencias valen R; se pregunta la resistencia vista desde el puerto."""
    e1 = _c("e1", R("R1", "a", "b", 1), R("R2", "b", "0", 1))
    e2 = _c("e2", R("R1", "a", "b", 1), R("R2", "b", "0", 1), R("R3", "b", "c", 1), R("R4", "c", "0", 1))
    assert _igual(_z(e1, {r: "R" for r in ("R1", "R2")}), lambda j: 2 * j["R"])          # impreso: 2R
    assert _igual(_z(e2, {r: "R" for r in ("R1", "R2", "R3", "R4")}),
                  lambda j: 5 * j["R"] / 3)                                               # impreso: 5R/3


def _f10():
    return _c("f10", V("V1", "vi", "0", 1), R("R1", "vi", "p", 10), R("R2", "p", "0", 15),
              R("R3", "p", "s", 30), V("V2", "s", "0", 15), R("R4", "m", "0", 10), R("R5", "m", "vo", 30),
              O("O1", "p", "m", "vo"))


def test_final_f10_opamp_lineal_literal():
    s = M.solucion_mna(_f10(), {"V1": "Vi"})
    assert s is not None and s.estado == "SOLVED", s
    t = s.tensiones
    assert _igual(t["m"], lambda j: t["vo"].evalua(j) / 4)                    # impreso: V− = Vo/4
    assert _igual(t["p"], lambda j: j["Vi"] / 2 + F(5, 2))                    # impreso: V+ = Vi/2 + 2,5 V
    assert _igual(t["vo"], lambda j: 2 * j["Vi"] + 10)                        # impreso: Vo = 2Vi + 10 V


def test_final_f10_rango_sin_saturar():
    """Enunciado: salida del op-amp entre 0 y 10 V (sus alimentaciones). Impreso: −5 V < Vi < 0."""
    r = SO.rango_lineal(_f10(), "V1", vsat=10, vsat_neg=0)
    assert (r.minimo, r.maximo) == (-5, 0)
    assert r.comprobacion.startswith("coincide")


# -- Final Spring 10: equivalencias -----------------------------------------------------------

def test_final_s10_5a():
    c = _c("a", V("V1", "t", "0", 10), R("R1", "t", "n2", 1), R("R2", "n2", "0", 3))
    assert _thevenin(c, "n2", "0") == (F(15, 2), F(3, 4))


def test_final_s10_5b():
    c = _c("b", V("V1", "t", "0", 10), R("R1", "t", "0", 8), R("R2", "t", "n2", 8), R("R3", "t", "n2", 8))
    assert _thevenin(c, "n2", "0") == (10, 4)


def test_final_s10_5c():
    c = _c("c", I("I1", "0", "t", F(5, 2)), R("R1", "t", "n2", 16), R("R2", "n2", "0", 4))
    assert _thevenin(c, "n2", "0") == (10, 4)


def test_final_s10_5d_seguidor():
    c = _c("d", V("V1", "s", "0", 10), R("R1", "s", "p", 2), O("O1", "p", "o", "o"), R("R2", "o", "n2", 2))
    assert _thevenin(c, "n2", "0") == (10, 2)


# -- Final Fall 09: fuentes con seguidores ------------------------------------------------------

def test_final_f09_dana():
    c = _c("dana", V("V1", "s", "0", 10), R("R1", "s", "a", 100), R("R2", "a", "b", 100),
           R("R3", "b", "c", 100), R("R4", "c", "0", 100),
           O("O1", "a", "v1", "v1"), O("O2", "b", "v2", "v2"), O("O3", "c", "v3", "v3"))
    t = resolver_dc(c).solucion.tensiones
    assert (F(t["v1"]), F(t["v2"]), F(t["v3"])) == (F(15, 2), 5, F(5, 2))


def test_final_f09_flann():
    c = _c("flann", V("V1", "s", "0", 10), R("R1", "s", "m", 100), R("R2", "m", "0", 100),
           O("O2", "m", "v2", "v2"), R("R3", "s", "a", 100), R("R4", "a", "v2", 300),
           R("R5", "v2", "b", 300), R("R6", "b", "0", 100),
           O("O1", "a", "v1", "v1"), O("O3", "b", "v3", "v3"))
    t = resolver_dc(c).solucion.tensiones
    assert (F(t["v1"]), F(t["v2"]), F(t["v3"])) == (F(35, 4), 5, F(5, 4))


# -- Final Spring 11: relación entre excitaciones ------------------------------------------------

def test_final_s11_relacion_entre_v1_y_v2():
    """Se pregunta qué relación entre V1 y V2 hace que la corriente por la resistencia de 2 Ω
    valga 1 A. Impreso: 3V1 + 4V2 = 26."""
    c = _c("s11", V("V1", "a", "0", 1), R("R1", "a", "e", 4), R("R2", "e", "b", 3),
           V("V2", "b", "0", 1), R("R3", "e", "0", 2))
    s = M.solucion_mna(c, {"V1": "V1", "V2": "V2"})
    assert s is not None and s.estado == "SOLVED", s
    rel = M.relacion_lineal(s.corrientes["R3"], 1)
    assert (rel.coeficientes, rel.termino) == ({"V1": 3, "V2": 4}, 26)
    assert rel.texto == "3·V1 + 4·V2 = 26"


def test_catalogo_cuenta_honestamente():
    n = {k: sum(1 for v in CATALOGO.values() if v[0] == k) for k in (OK, DISC, NS, EXCL)}
    assert len(CATALOGO) == sum(n.values()) == 19
    assert (n[OK], n[DISC], n[NS], n[EXCL]) == (18, 0, 0, 1)
