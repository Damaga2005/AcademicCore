# SPDX-License-Identifier: MIT
"""CI-13 ola 10: ejemplos de libro como pruebas doradas (§15.9)."""

from __future__ import annotations

import copy

import pytest

from academic_core.domain.circuits.exercises import EjercicioInvalido, carga, corrige
from academic_core.domain.circuits.exercises.libro import EJEMPLOS


def test_hay_tres_ejemplos_por_bloque_en_siete_bloques():
    """§15.9: «≥ 3 ejemplos de libro» por bloque, en los 7 bloques que se cubren (no en todos
    los CI-* del spec)."""
    from collections import Counter
    por_bloque = Counter(e["bloque"] for e in EJEMPLOS)
    assert len(EJEMPLOS) == 21 and len(por_bloque) == 7
    assert all(n >= 3 for n in por_bloque.values()), por_bloque
    assert len({e["id"] for e in EJEMPLOS}) == 21


def _oraculo():
    """Cifras de libro recalculadas aquí con ``math`` (independiente de `formula` y de `carga`)."""
    import math
    pi, r2 = math.pi, math.sqrt(2)
    g = (100 - 50) / (100 + 50)
    return {
        ("libro/divisor-cargado", "vo"): 10 * (500) / (1000 + 500),
        ("libro/divisor-sin-carga", "vo"): 12 * 3.3 / 8.0,
        ("libro/divisor-de-corriente", "i1"): 8.0,
        ("libro/wheatstone", "vg"): 1000 * 10 * (110 / 210 - 0.5),
        ("libro/wheatstone-equilibrio", "rx"): 470 * 2000 / 1000,
        ("libro/wheatstone-1-por-ciento", "vg"): 1000 * 5 * (1010 / 2010 - 0.5),
        ("libro/rlc-serie-resonancia", "f0"): 1 / (2 * pi * math.sqrt(10e-3 * 1e-6)),
        ("libro/rlc-serie-resonancia", "q"): math.sqrt(10e-3 / 1e-6) / 10,
        ("libro/rc-constante-de-tiempo", "tau"): 1000 * 10e3 * 10e-6,
        ("libro/rc-constante-de-tiempo", "vc"): 5 * (1 - math.exp(-1)),
        ("libro/emisor-comun", "av"): -(1e-3 / 25e-3) * 4700,
        ("libro/emisor-comun-degenerado", "av"): -(2e-3 / 25e-3) * 2200 / (1 + (2e-3 / 25e-3) * 100),
        ("libro/bjt-resistencia-de-emisor", "re"): 25e-3 / 0.5e-3,
        ("libro/bjt-resistencia-de-emisor", "rpi"): 200 * 25e-3 / 0.5e-3 / 1000,
        ("libro/sallen-key-iguales", "fc"): 1 / (2 * pi * 1600 * 100e-9),
        ("libro/sallen-key-ganancia", "k"): 3 - r2,
        ("libro/coeficiente-de-reflexion", "gamma"): g,
        ("libro/coeficiente-de-reflexion", "roe"): (1 + g) / (1 - g),
        ("libro/perdida-de-retorno", "rl"): -20 * math.log10(1 / 3),
        ("libro/boost-5-12", "vo"): 5 / (1 - 0.6),
        ("libro/buck-boost-12", "vo"): 12 * 0.4 / (1 - 0.4),
    }


def test_cifras_de_libro_contra_un_oraculo_independiente():
    lit = {(e["id"], o["id"]): float(o["esperado"].split()[0])
           for e in EJEMPLOS for o in e["objetivos"]}
    orac = _oraculo()
    for k, v in orac.items():
        assert k in lit, k
        assert lit[k] == pytest.approx(v, rel=2e-5), (k, lit[k], v)


@pytest.mark.parametrize("crudo", EJEMPLOS, ids=lambda e: e["id"])
def test_formula_y_cifras_de_libro_coinciden_y_se_corrige(crudo):
    ej = carga(crudo)                               # `carga` rehúsa si los dos caminos discrepan
    respuestas = {o.id: o.muestra(o.referencia) for o in ej.objetivos}
    assert corrige(ej, respuestas).veredicto == "correcto"
    literales = {o["id"]: o["esperado"] for o in crudo["objetivos"]}
    for o in ej.objetivos:                          # y la respuesta del libro, escrita a mano, también
        assert corrige(ej, {o.id: literales[o.id]}).por_paso[[x.id for x in ej.objetivos].index(o.id)].ok


@pytest.mark.parametrize("crudo", EJEMPLOS, ids=lambda e: e["id"])
def test_una_cifra_de_libro_equivocada_se_rehusa(crudo):
    malo = copy.deepcopy(crudo)
    o = malo["objetivos"][0]
    n, _, u = o["esperado"].partition(" ")
    # los dB se contrastan con tolerancia absoluta: se desplaza 3 dB; el resto, un 5 % relativo
    nuevo = float(n) + 3 if u == "dB" else float(n) * 1.05
    o["esperado"] = f"{nuevo:.6g} {u}".strip()
    with pytest.raises(EjercicioInvalido, match="no coinciden"):
        carga(malo)
