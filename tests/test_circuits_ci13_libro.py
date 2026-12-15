# SPDX-License-Identifier: MIT
"""CI-13 ola 10: ejemplos de libro como pruebas doradas (§15.9)."""

from __future__ import annotations

import copy

import pytest

from academic_core.domain.circuits.exercises import EjercicioInvalido, carga, corrige
from academic_core.domain.circuits.exercises.libro import EJEMPLOS


def test_hay_tres_ejemplos_por_bloque_en_siete_bloques():
    """§15.9: «≥ 3 ejemplos de libro» por bloque, en los 17 bloques de conceptos.BLOQUES
    los CI-* del spec)."""
    from collections import Counter
    por_bloque = Counter(e["bloque"] for e in EJEMPLOS)
    assert len(EJEMPLOS) == 51 and len(por_bloque) == 17
    assert all(n >= 3 for n in por_bloque.values()), por_bloque
    assert len({e["id"] for e in EJEMPLOS}) == 51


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
        ("libro/smith-gamma-25", "gamma"): (25 - 50) / (25 + 50),
        ("libro/smith-ree-0-2", "roe"): (1 + 0.2) / (1 - 0.2),
        ("libro/smith-zin-lambda8", "zin_re"): 2 * 50 * 50 * 100 / (50**2 + 100**2),
        ("libro/smith-zin-lambda8", "zin_im"): 50 * (2500 - 10000) / (2500 + 10000),
        ("libro/opamp-inversor", "av"): -4700 / 1000,
        ("libro/opamp-inversor", "vo"): 2 * -4.7,
        ("libro/opamp-no-inversor", "av"): 1 + 10000 / 1000,
        ("libro/opamp-no-inversor", "vo"): 1.5 * 11,
        ("libro/opamp-sumador", "vo"): -10000 * (2 / 10000 + 1 / 20000),
        ("libro/bjt-ic-beta", "ic"): 150 * 20e-6 * 1000,
        ("libro/bjt-divisor-vce", "ic"): ((12 * 10 / 57) - 0.7) / 1000 * 100 / 101 * 1000,
        ("libro/bjt-divisor-vce", "vce"): 12 - ((12 * 10 / 57) - 0.7) / 1000 * 100 / 101 * 5700,
        ("libro/bjt-ie-beta-mas-uno", "ie"): 200 * 15e-6 * 1000,
        ("libro/mos-id-saturacion", "id"): 1e-3 * 2 / 2 * 1000,
        ("libro/mos-gm-saturacion", "gm"): 2 * 2e-3 / 2 * 1000,
        ("libro/mos-ro-lambda", "ro"): 1 / 0.02e-3 / 1000,
        ("libro/bode-fc-rc", "fc"): 1 / (2 * pi * 4700 * 10e-9),
        ("libro/bode-ganancia-db", "gdb"): 20 * math.log10(250),
        ("libro/bode-modulo-10fc", "h"): 1 / math.sqrt(101),
        ("libro/diodo-corriente-exponencial", "id"): 1e-14 * (math.exp(0.65 / 0.02585) - 1) * 1000,
        ("libro/diodo-rd", "rd"): 0.025 / 0.002,
        ("libro/diodo-recta-carga", "vd"): 5 - 0.008 * 470,
        ("libro/rc-tau-47-47", "tau"): 4700 * 47e-6 * 1000,
        ("libro/rc-carga-2tau", "vc"): 10 * (1 - math.exp(-2)),
        ("libro/rc-descarga-tau", "vc"): 12 * math.exp(-1),
        ("libro/routh-kmax", "kmax"): 6.0,
        ("libro/routh-omega-limite", "w"): math.sqrt(24),
        ("libro/routh-margen-k", "margen"): -4.0,
        ("libro/thevenin-vth", "vth"): 12 * 4 / 6,
        ("libro/thevenin-rth", "rth"): 6 * 3 / 9,
        ("libro/thevenin-carga-adaptada", "i"): 8 / 4000 * 1000,
        ("libro/gum-tipo-b-rectangular", "u"): 0.5 / math.sqrt(3),
        ("libro/gum-tipo-b-triangular", "u"): 0.6 / math.sqrt(6),
        ("libro/gum-combinada-rss", "uc"): 5.0,
        ("libro/gum-combinada-rss", "uu"): 10.0,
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
