"""Cierre de huecos de DL-0 y DL-1 detectados tras DL-2 (2026-11-28).

- DL0-21: la expansión a canónica desde **cualquier** forma usa ahora las leyes de DL-1
  (antes salía de la tabla). Oráculo: ``evaluate`` sobre cada paso.
- DL0-23: huella reproducible también de las trazas de pasos (``dl-steps/1``).
- DL1 §4.8: reducción algebraica con indiferentes (``simplificar_funcion``). Oráculo:
  evaluación de la expresión final en las filas especificadas y mínimo de QM.
"""

from __future__ import annotations

import random

import pytest
from test_dl0_boolean import corpus

from academic_core.application import digital_lab
from academic_core.domain.digital.boolean import (
    evaluate,
    expandir_a_canonica,
    expandir_a_canonica_pos,
    parse_expr,
    variables,
)
from academic_core.domain.digital.boolean.canonical import digest_pasos
from academic_core.domain.digital.boolean.qm import quine_mccluskey
from academic_core.domain.digital.boolean.rewrite import coste
from academic_core.domain.digital.boolean.simplify import (
    simplificar,
    simplificar_funcion,
)


def mts(e, names):
    n = len(names)
    return tuple(r for r in range(1 << n)
                 if evaluate(e, {x: (r >> (n - 1 - k)) & 1 for k, x in enumerate(names)}))


def test_canonica_desde_cualquier_forma_con_pasos_de_dl1():
    for e in corpus(seed=131, count=120, names="ABCD", depth=3):
        names = tuple(sorted(variables(e)))
        if not names:
            continue
        for fn in (expandir_a_canonica, expandir_a_canonica_pos):
            final, pasos = fn(e, names)
            assert mts(final, names) == mts(e, names)
            for p in pasos:
                if p.expr is not None and p.fila is None:
                    assert mts(p.expr, names) == mts(e, names), p.descripcion


def test_canonica_de_un_xor_y_un_producto_de_sumas_ya_no_pasa_por_la_tabla():
    _, pasos = expandir_a_canonica(parse_expr("A xor B"))
    descs = [p.descripcion for p in pasos]
    assert not any("tabla de verdad" in d for d in descs)
    assert any("XOR" in d for d in descs) and "Ya es una suma de productos" in descs
    _, pasos = expandir_a_canonica(parse_expr("(A + B)(A' + C)"))
    assert any(d.startswith("Distributiva") for d in (p.descripcion for p in pasos))
    _, pasos = expandir_a_canonica_pos(parse_expr("AB + C"))
    assert "Ya es un producto de sumas" in [p.descripcion for p in pasos]


def test_digest_de_pasos_reproducible_y_sensible():
    e = parse_expr("A'BC + AB'C + ABC' + ABC")
    a, b = simplificar(e), simplificar(e)
    assert a.digest == b.digest and len(a.digest) == 64
    assert simplificar(parse_expr("A'B + AB' + AB")).digest != a.digest
    _, p1 = expandir_a_canonica(parse_expr("A + B"))
    _, p2 = expandir_a_canonica(parse_expr("A + B"))
    assert digest_pasos(p1) == digest_pasos(p2) != digest_pasos(p1[:-1])


def test_indiferentes_en_el_algebra_se_eligen_donde_reducen():
    r = simplificar_funcion("ABCD", [4, 8, 10, 11, 12, 15], [9, 14])
    assert r.indiferentes_a_1 == (9, 14) and r.indiferentes_a_0 == ()
    assert "válido solo para las combinaciones especificadas" in r.avisos[0]
    assert r.minima is True


def test_indiferentes_propiedad_filas_especificadas_y_minimo():
    rng = random.Random(137)
    minimas = 0
    for _ in range(40):
        cel = list(range(16))
        rng.shuffle(cel)
        k1, k2 = rng.randint(1, 9), rng.randint(1, 4)
        ones, dc = sorted(cel[:k1]), sorted(cel[k1:k1 + k2])
        for objetivo in ("sop", "pos"):
            r = simplificar_funcion("ABCD", ones, dc, objetivo)
            got = set(mts(r.final, ("A", "B", "C", "D")))
            for m in range(16):
                if m not in dc:
                    assert (m in got) == (m in ones)
            assert set(r.indiferentes_a_1) | set(r.indiferentes_a_0) == set(dc)
            assert set(r.indiferentes_a_1) == got & set(dc)
            q = quine_mccluskey(4, ones, dc, forma=objetivo)
            assert coste(r.final).literales >= q.minima.coste.literales
            minimas += r.minima is True
    assert minimas >= 40   # medida, no garantía: el álgebra no siempre llega al mínimo


def test_sin_indiferentes_es_la_reduccion_de_la_canonica():
    r = simplificar_funcion("ABC", [3, 5, 6, 7])
    assert r.final == parse_expr("AB + AC + BC") and r.indiferentes_a_1 == ()


@pytest.mark.parametrize("texto,final,sigma", [
    ("F(A,B,C,D)=Σm(4,8,10,11,12,15)+d(9,14)", "AB' + AC + BC'D'", "Σm(4,8,10,11,12,15) + d(9,14)"),
    ("Σm(1,2,3)", "A + B", "Σm(1,2,3)"),
    ("F(A,B,C) = A B + A B'", "A", "Σm(4,5,6,7)"),
])
def test_fachada_reducir_acepta_funciones_con_indiferentes(texto, final, sigma):
    r = digital_lab.reducir(texto)
    assert r.final == final and r.minterminos == sigma
