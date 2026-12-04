"""Cierre de huecos de DL-2 (2026-11-28): Espresso (§5.5), AOI/OAI, multiplexor,
decodificador + OR, ROM y factorización multinivel (§5.6).

Oráculos independientes: ``evaluate`` fila a fila (no las máscaras del motor), el mínimo
certificado de QM para comparar la heurística, y el motor F8-Q para las redes AOI/OAI.
"""

from __future__ import annotations

import random

import pytest
from test_dl0_cierre import f8q_table

from academic_core.application.digital_lab import diseno_de_red
from academic_core.domain.digital.boolean import Const, evaluate, parse_expr
from academic_core.domain.digital.boolean.espresso import espresso
from academic_core.domain.digital.boolean.multinivel import (
    cubos_de,
    dividir,
    extraer_comunes,
    factorizar,
    kernels,
    sop_expr,
)
from academic_core.domain.digital.boolean.qm import quine_mccluskey
from academic_core.domain.digital.boolean.synth import sintetizar
from academic_core.domain.digital.boolean.techmap import (
    a_decodificador,
    a_multiplexor,
    a_rom,
)
from academic_core.errors import ValidationError


def ev(e, names, r):
    n = len(names)
    return evaluate(e, {x: (r >> (n - 1 - k)) & 1 for k, x in enumerate(names)})


# -- Espresso ------------------------------------------------------------------------------

def test_espresso_correcto_y_cerca_del_minimo_en_5_variables():
    rng = random.Random(151)
    peor = 0
    for _ in range(120):
        cel = list(range(32))
        rng.shuffle(cel)
        k1, k2 = rng.randint(1, 20), rng.randint(0, 5)
        ones, dc = cel[:k1], cel[k1:k1 + k2]
        e = espresso(5, ones, dc)
        for r in range(32):
            if r not in dc:
                assert ev(e.expr, "ABCDE", r) == (r in ones)
        q = quine_mccluskey(5, ones, dc)
        assert e.coste.literales >= q.minima.coste.literales   # nunca «mejor» que el mínimo
        peor += e.coste.literales > q.minima.coste.literales
    # medido con esta semilla (2026-11-28): 3 de 120 quedan por encima del mínimo. Es una
    # medida de la heurística, no una garantía; si cambia, actualizar DIGITAL_DL2_MATRIX.md
    assert peor == 3, peor
    assert "no certificada" in e.sello


def test_espresso_con_muchas_variables():
    """14 variables: f = x0·x1 + x2·x3' (más allá de QM no hace falta para este tamaño, pero
    se comprueba que la heurística encuentra los dos cubos)."""
    n = 14
    names = tuple(f"x{i}" for i in range(n))
    ones = [r for r in range(1 << n)
            if ((r >> 13) & 1 and (r >> 12) & 1) or ((r >> 11) & 1 and not (r >> 10) & 1)]
    e = espresso(n, ones, nombres=names)
    assert e.expr == parse_expr("x0·x1 + x2·x3'")


def test_espresso_casos_limite_y_errores():
    assert espresso(3, []).expr == Const(0)
    assert espresso(3, range(8)).expr == Const(1)
    with pytest.raises(ValidationError):
        espresso(21, [0])
    with pytest.raises(ValidationError):
        espresso(3, [1], [1])
    with pytest.raises(ValidationError):
        espresso(3, [9])


# -- AOI / OAI -----------------------------------------------------------------------------

@pytest.mark.parametrize("objetivo", ["aoi", "oai"])
def test_aoi_oai_todas_las_funciones_de_3_variables(objetivo):
    fin = {"aoi": "NOR", "oai": "NAND"}[objetivo]
    for f in range(256):
        ones = [r for r in range(8) if (f >> r) & 1]
        s = sintetizar("ABC", ones, objetivo=objetivo)
        e = s.red.exprs()["F"]
        assert all(ev(e, "ABC", r) == (r in ones) for r in range(8)), ones
        tipos = {p.tipo for p in s.red.puertas}
        assert tipos <= {"AND", "OR", "NOT", "NAND", "NOR"}
        if len(s.solucion.implicantes) >= 2:
            assert dict(s.red.salidas)["F"].startswith(fin.lower())


def test_aoi_simulada_con_el_motor_certificado():
    rng = random.Random(157)
    for _ in range(10):
        ones = sorted(rng.sample(range(16), rng.randint(2, 13)))
        for obj in ("aoi", "oai"):
            s = sintetizar("ABCD", ones, objetivo=obj)
            if not s.red.puertas:
                continue
            d = diseno_de_red(s.red)
            out = dict(s.red.salidas)["F"]
            assert f8q_table(d.elements, d.wires, {v: v for v in "ABCD"}, [out])[out] == tuple(ones)


# -- multiplexor, decodificador, ROM ------------------------------------------------------

def test_multiplexor_shannon_correcto_para_toda_seleccion():
    rng = random.Random(163)
    for _ in range(40):
        cel = list(range(16))
        rng.shuffle(cel)
        ones, dc = cel[:rng.randint(0, 10)], cel[10:12]
        dc = [x for x in dc if x not in ones]
        sel = tuple(rng.sample("ABCD", rng.randint(1, 3)))
        m = a_multiplexor("ABCD", ones, dc, seleccion=sel)
        assert len(m.entradas) == 1 << len(sel)
        for r in range(16):
            if r not in dc:
                assert ev(m.expr, "ABCD", r) == (r in ones)


def test_multiplexor_errores_y_tipos():
    m = a_multiplexor("AB", [1, 2], seleccion=("A", "B"))
    assert [e.tipo for e in m.entradas] == ["constante"] * 4
    m = a_multiplexor("ABC", [1, 2, 4, 7], seleccion=("A",))
    assert {e.tipo for e in m.entradas} == {"expresión"} and "elige otras" in m.explicacion()
    for sel in ((), ("Z",), ("A", "A")):
        with pytest.raises(ValidationError):
            a_multiplexor("ABC", [1], seleccion=sel)


def test_decodificador_or_o_nor_segun_lo_mas_corto():
    d = a_decodificador("ABC", [1, 2])
    assert d.puerta == "OR" and d.salidas == (1, 2)
    d = a_decodificador("ABC", [0, 1, 2, 3, 4, 5, 7])
    assert d.puerta == "NOR" and d.salidas == (6,)
    for f in range(256):
        ones = [r for r in range(8) if (f >> r) & 1]
        e = a_decodificador("ABC", ones).expr
        assert all(ev(e, "ABC", r) == (r in ones) for r in range(8))


def test_rom_contenido():
    r = a_rom("AB", [("S", [1, 2], []), ("C", [3], [0])])
    assert r.palabras == ("00", "10", "10", "01") and r.tamano == "4 × 2 bits"
    assert "se graban como 0" in r.explicacion()
    with pytest.raises(ValidationError):
        a_rom("AB", [])


# -- multinivel ----------------------------------------------------------------------------

def test_division_algebraica_y_nucleos():
    F = cubos_de(parse_expr("ac + ad + bc + bd + e"))
    Q, R = dividir(F, cubos_de(parse_expr("a + b")))
    assert sop_expr(Q) == parse_expr("c + d") and sop_expr(R) == parse_expr("e")
    ks = {sop_expr(k) for _, k in kernels(F)}
    assert parse_expr("a + b") in ks and parse_expr("c + d") in ks


def test_factorizar_ahorra_y_equivale():
    f = factorizar(parse_expr("ade + bde + cde + af + bf + cf + g"))
    assert f.factorizada == parse_expr("g + (a + b + c)(f + de)")
    assert (f.lit_dos_niveles, f.lit_multinivel) == (16, 7)


def test_factorizar_propiedad_equivalencia_y_nunca_peor():
    rng = random.Random(167)
    for _ in range(80):
        ones = sorted(rng.sample(range(32), rng.randint(1, 20)))
        sop = quine_mccluskey(5, ones).minima.expr
        f = factorizar(sop)
        assert all(ev(f.factorizada, "ABCDE", r) == (r in ones) for r in range(32))
        assert f.lit_multinivel <= f.lit_dos_niveles


def test_extraer_comunes_entre_salidas():
    m = extraer_comunes([("F", parse_expr("ac + ad + bc + bd")), ("G", parse_expr("ae + be + f"))])
    assert m.nodos[0][1] == parse_expr("a + b")
    assert m.lit_despues < m.lit_antes
    with pytest.raises(ValidationError):
        extraer_comunes([])
    with pytest.raises(ValidationError):
        factorizar(parse_expr("(a + b)c"))
