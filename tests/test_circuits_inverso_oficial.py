# SPDX-License-Identifier: MIT
"""Problemas inversos a tramos contra soluciones oficiales (regla 11), 2026-12-09.

Fuente: «Dispositivos Electrónicos: Exámenes Resueltos (2002-2009)», R. Navas-González,
Universidad de Málaga (``31_DE_uma_examenes.pdf``). Catalogado en
``docs/labs/ci9_ejercicios_reales/UMA_DE_2/CATALOGO.md`` (UMA-12).

Qué hace la prueba: lee el netlist transcrito (``redes/UMA-12.net``) y transcribe las
especificaciones del enunciado tal cual (``NMH = 4·NML``, ``TW = 0.29 V``, ``LS = 2.9 V``).
Las incógnitas son las que pide el enunciado (``VBEon``, ``VCEsat``, ``β``). El motor las
identifica con ``identifica_parametros`` y da los niveles con la característica resultante.
La prueba no deriva entradas ni opera con las salidas.

Elecciones declaradas de la prueba (no son datos de la solución):

* el enunciado solo da ``RBB/RC = 5``; el netlist usa ``RC = 1 kΩ`` y ``RBB = 5 kΩ``. Que la
  respuesta no depende de la escala se prueba aparte
  (``test_circuits_inverso_tramos.py::test_identifica_escala_de_rc_no_cambia_los_parametros``);
* el valor inicial de Newton es el del modelo por omisión de ``ModeloBJTTramos`` (β = 100,
  V_BE,on = 0.7 V, V_CE,sat = 0.2 V). Que se llega a lo mismo desde otro valor inicial se
  comprueba en ``test_uma12_otro_valor_inicial``;
* el barrido de la característica es ``[0, VCC]``, como en ``test_circuits_tramos_bjt_oficial``.

Tolerancia: media unidad de la última cifra impresa (el motor da fracciones exactas).

No soportado (contado aparte): UMA-12 (c), ``RC`` para un consumo estático de 3 mW. Igual que
en UMA-11, no hay en el motor una definición de PCC de la puerta que se pueda identificar con
la de la solución. No se ajusta.
"""
from __future__ import annotations

from decimal import Decimal
from fractions import Fraction as F
from pathlib import Path

import pytest

from academic_core.domain.circuits.circuits.inverso_tramos import (
    Incognita, Objetivo, identifica_parametros,
)
from academic_core.domain.circuits.circuits.spice import parse_spice
from academic_core.domain.circuits.circuits.tramos_bjt import ModeloBJTTramos

RAIZ = Path(__file__).resolve().parents[1] / "docs" / "labs" / "ci9_ejercicios_reales"
PDF = "31_DE_uma_examenes.pdf"


def red(carpeta: str, ident: str):
    c, info = parse_spice((RAIZ / carpeta / "redes" / f"{ident}.net").read_text())
    assert not info.ignoradas, info.ignoradas
    return c


def cerca(motor, oficial: str):
    """|motor − oficial| ≤ media unidad de la última cifra impresa."""
    d = Decimal(oficial)
    tol = F(1, 2) * F(10) ** d.as_tuple().exponent
    assert abs(F(motor) - F(d)) <= tol, f"motor {float(motor)!r} frente a oficial {oficial}"


INCOGNITAS_12 = [Incognita("Q1", "beta"), Incognita("Q1", "vbe_on"), Incognita("Q1", "vce_sat")]
ESPEC_12 = [Objetivo.relacion("nmh", "nml", 4), Objetivo.igual("tw", "0.29"),
            Objetivo.igual("ls", "2.9")]


def uma12(modelo):
    # VCC = 3 V: el barrido de la entrada V2 va de 0 a VCC
    return identifica_parametros(red("UMA_DE_2", "UMA-12"), {"Q1": modelo}, "V2", "c", 0, 3,
                                 INCOGNITAS_12, ESPEC_12)


@pytest.fixture(scope="module")
def i12():
    return uma12(ModeloBJTTramos("Q1", beta=100))


CATALOGO = [
    # UMA-12: examen extraordinario ITIG 04/05 (21-9-2005), problema 1 (págs. 71 y 73-74)
    ("UMA-12", f"{PDF} p.71/73-74 P1", "VOH", "3", lambda r: r.niveles.voh),
    ("UMA-12", f"{PDF} p.71/73-74 P1", "VOL", "0.1", lambda r: r.niveles.vol),
    ("UMA-12", f"{PDF} p.71/73-74 P1", "VIL", "0.622", lambda r: r.niveles.vil),
    ("UMA-12", f"{PDF} p.71/73-74 P1", "VIH", "0.912", lambda r: r.niveles.vih),
    ("UMA-12", f"{PDF} p.71/73-74 P1", "NM", "0.522", lambda r: r.niveles.nm),
    ("UMA-12", f"{PDF} p.71/73-74 P1", "VBEon", "0.622", lambda r: r.valores[("Q1", "vbe_on")]),
    ("UMA-12", f"{PDF} p.71/73-74 P1", "VCEsat", "0.1", lambda r: r.valores[("Q1", "vce_sat")]),
    ("UMA-12", f"{PDF} p.71/73-74 P1", "β", "50", lambda r: r.valores[("Q1", "beta")]),
]

NO_SOPORTADOS = [
    ("UMA-12", f"{PDF} p.71/73-74 P1", "RC (PCC = 3 mW)", "2.9E3",
     "sin definición de PCC en el motor que reproduzca la de la solución; no se ajusta"),
]


@pytest.mark.parametrize("ident,fuente,magnitud,oficial,accesor", CATALOGO,
                         ids=[f"{c[0]}-{c[2]}" for c in CATALOGO])
def test_oficial(i12, ident, fuente, magnitud, oficial, accesor):
    cerca(accesor(i12), oficial)


def test_uma12_exacto(i12):
    # los parámetros salen como fracciones que anulan exactamente las especificaciones
    assert i12.exacto and i12.residuo == 0


def test_uma12_otro_valor_inicial(i12):
    otro = uma12(ModeloBJTTramos("Q1", beta=20, vbe_on=F("0.5"), vce_sat=F("0.3")))
    assert otro.valores == i12.valores


def test_recuento():
    """Recuento separado (regla 11): en alcance = coinciden + no soportados."""
    coinciden = {c[0] for c in CATALOGO}
    no_soportados = {c[0] for c in NO_SOPORTADOS}
    assert coinciden.union(no_soportados) == {"UMA-12"}
    assert len(CATALOGO) == 8 and len(NO_SOPORTADOS) == 1
    assert no_soportados.intersection(coinciden) == {"UMA-12"}   # UMA-12 queda parcial
