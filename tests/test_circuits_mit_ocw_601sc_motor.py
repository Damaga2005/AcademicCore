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
"""

from __future__ import annotations

from fractions import Fraction as F

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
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


# -- Midterm 2 (Spring 10) ------------------------------------------------------------------

def test_mid2_1a_corriente_de_la_fuente():
    c = _c("1a", V("V1", "a", "0", 2), R("R1", "a", "0", 1), I("I1", "0", "a", 1))
    io = -F(resolver_dc(c).solucion.corrientes["V1"])       # Io sale por el + de la fuente
    assert io == 1


def test_mid2_1b_tension_de_salida():
    c = _c("1b", V("V1", "a", "0", 10), R("R1", "a", "t", 1), R("R2", "t", "m", 1),
           R("R3", "a", "m", 1), R("R4", "m", "0", 1))
    assert _v(c, "t") == 8


def test_mid2_2a_inversor_con_red_en_t():
    c = _c("2a", V("V1", "vi", "0", 1), R("R1", "vi", "x", 1), R("R2", "x", "m", 1),
           R("R3", "m", "vo", 1), R("R4", "x", "vo", 1), O("O1", "0", "m", "vo"))
    assert _v(c) == F(-1, 4)


def test_mid2_2b_no_inversor_con_red_en_t():
    c = _c("2b", V("V1", "vi", "0", 1), O("O1", "vi", "m", "vo"), R("R1", "m", "vo", 1),
           R("R2", "m", "x", 1), R("R3", "x", "vo", 1), R("R4", "x", "0", 1))
    assert _v(c) == F(5, 4)


def test_mid2_7_thevenin_y_norton():
    """Vx = 4 V y Rx = 4 Ω: VT = 1 V, RT = 3 Ω, IN = 1/3 A, RN = 3 Ω."""
    c = _c("7", V("V1", "top", "0", 4), R("R1", "top", "np", 8), R("R2", "np", "nm", 4),
           R("R3", "nm", "0", 4))
    vt, rt = _thevenin(c, "np", "nm")
    assert (vt, rt) == (1, 3)
    inf = resolver_dc(c, "NORTON", ("np", "nm"))
    eq = {k.lower(): F(v) for k, v in inf.equivalente.items()}
    assert eq["in"] == F(1, 3) and eq["rn"] == 3


# -- Final Fall 10 -------------------------------------------------------------------------

def test_final_f10_escaleras():
    """R = 1 Ω; la resistencia vista desde el puerto es la Rth de una red sin fuentes."""
    e1 = _c("e1", R("R1", "a", "b", 1), R("R2", "b", "0", 1))
    e2 = _c("e2", R("R1", "a", "b", 1), R("R2", "b", "0", 1), R("R3", "b", "c", 1), R("R4", "c", "0", 1))
    assert _thevenin(e1, "a", "0") == (0, 2)
    assert _thevenin(e2, "a", "0") == (0, F(5, 3))


def _f10(vi):
    return _c("f10", V("V1", "vi", "0", vi), R("R1", "vi", "p", 10), R("R2", "p", "0", 15),
              R("R3", "p", "s", 30), V("V2", "s", "0", 15), R("R4", "m", "0", 10), R("R5", "m", "vo", 30),
              O("O1", "p", "m", "vo"))


@pytest.mark.parametrize("vi", [F(-3), F(-1, 2), F(0), F(2)])
def test_final_f10_opamp_lineal(vi):
    t = resolver_dc(_f10(vi)).solucion.tensiones
    vo, vm, vp = F(t["vo"]), F(t["m"]), F(t["p"])
    assert vm == vo / 4
    assert vp == vi / 2 + F(5, 2)
    assert vo == 2 * vi + 10


def test_final_f10_rango_sin_saturar():
    """0 < Vo < 10 V: el motor con A0 = 1e6 y rieles en 0 y 10 V; se busca por bisección dónde
    deja de estar en la zona lineal (todos los límites «OFF»)."""
    from academic_core.domain.circuits.circuits import sintesis_opamp as SO

    def lineal(vi) -> bool:
        _m, s = SO.dc_con_limites(_f10(vi), F(10 ** 6), vsat=10, vsat_neg=0)
        return all(e == "OFF" for e in s.estados.values())

    assert lineal(F(-5, 2)) and not lineal(F(-6)) and not lineal(F(1))
    for vi, riel in ((F(-6), 0), (F(1), 10)):                 # saturada, la salida queda en el riel
        _m, s = SO.dc_con_limites(_f10(vi), F(10 ** 6), vsat=10, vsat_neg=0)
        assert abs(F(s.solucion.tensiones["vo"]) - riel) < F(1, 10 ** 4)
    def frontera(dentro, fuera):
        for _ in range(40):
            mid = (dentro + fuera) / 2
            dentro, fuera = (mid, fuera) if lineal(mid) else (dentro, mid)
        return dentro
    assert abs(frontera(F(-5, 2), F(-6)) - (-5)) < F(1, 10 ** 4)
    assert abs(frontera(F(-5, 2), F(1)) - 0) < F(1, 10 ** 4)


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
    """I (por los 2 Ω) es lineal en V1 y V2: I = a·V1 + b·V2. El motor da a y b resolviendo con
    cada fuente sola; I = 1 A ⇔ (a/1)·V1 + (b/1)·V2 = 1, que debe ser 3V1 + 4V2 = 26."""
    def corriente(v1, v2):
        c = _c("s11", V("V1", "a", "0", v1), R("R1", "a", "e", 4), R("R2", "e", "b", 3),
               V("V2", "b", "0", v2), R("R3", "e", "0", 2))
        return F(resolver_dc(c).solucion.tensiones["e"]) / 2
    a, b = corriente(1, 0), corriente(0, 1)
    assert (a, b) == (F(3, 26), F(4, 26))
    assert corriente(2, 5) == 1 and corriente(6, 2) == 1         # dos puntos de la recta oficial


def test_catalogo_cuenta_honestamente():
    n = {k: sum(1 for v in CATALOGO.values() if v[0] == k) for k in (OK, DISC, NS, EXCL)}
    assert len(CATALOGO) == sum(n.values()) == 19
    assert (n[OK], n[DISC], n[NS], n[EXCL]) == (18, 0, 0, 1)
