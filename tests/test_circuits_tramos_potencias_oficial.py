# SPDX-License-Identifier: MIT
# datos: local-only (§19.1, D17): transcripción de examen; no se distribuye
"""Corrientes de rama y potencias con elementos a tramos contra soluciones oficiales (regla 11),
2026-12-09.

Fuente: «Dispositivos Electrónicos: Exámenes Resueltos (2002-2009)», R. Navas-González,
Universidad de Málaga (``31_DE_uma_examenes.pdf``). Catalogados en
``docs/labs/ci9_ejercicios_reales/UMA_DE/CATALOGO.md`` (UMA-09) y ``.../UMA_DE_3/CATALOGO.md``
(UMA-DE3-05).

Qué hace la prueba: lee el netlist transcrito y pasa los modelos a tramos con los datos del
enunciado. Cada magnitud es una lectura del motor: ``solve_piecewise_bjt``, ``corriente``,
``potencia_absorbida`` (convenio de elemento pasivo, el de la solución) y ``balance_potencias``
(potencia consumida y quién la aporta). La prueba no deriva entradas ni opera con las salidas.

Elección declarada (UMA-DE3-05): el enunciado da ``VBEsat = 0.63 V`` y no ``VBEon``. Se usa
``VBEon = VBEsat``, y ``test_de3_05_estado_no_depende_de_vbeon`` comprueba que con 0.7 V el estado
y las lecturas son los mismos. La medida ``IC = 470 µA`` no es una entrada: el circuito está
completamente dado, y el motor la reproduce (se contrasta como una magnitud más).

Tolerancia: media unidad de la última cifra impresa. ``RB2 = 2/3 kΩ`` entra como ``{2k/3}``, un
``Decimal`` de 28 cifras, muy por debajo de esa tolerancia.
"""
from __future__ import annotations

from decimal import Decimal
from fractions import Fraction as F
from pathlib import Path

import pytest

from academic_core.domain.circuits.circuits.spice import parse_spice
from academic_core.domain.circuits.circuits.tramos import ModeloDiodo
from academic_core.domain.circuits.circuits.tramos_bjt import ModeloBJTTramos, solve_piecewise_bjt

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


def modelo_de3_05(vbe_on="0.63"):
    # VBEsat = 0.63 V, VCEsat = 0.2 V, β = 100
    return {"Q1": ModeloBJTTramos("Q1", beta=100, vbe_on=F(vbe_on), vbe_sat=F("0.63"),
                                  vce_sat=F("0.2"))}


@pytest.fixture(scope="module")
def s09():
    # diodos ideales
    return solve_piecewise_bjt(red("UMA_DE", "UMA-09"),
                               {d: ModeloDiodo(d, kind="IDEAL", vgamma=F(0)) for d in ("D1", "D2")})


@pytest.fixture(scope="module")
def s05():
    return solve_piecewise_bjt(red("UMA_DE_3", "UMA-DE3-05"), modelo_de3_05())


CATALOGO = [
    # UMA-09: examen extraordinario ITIG 04/05 (21-9-2005), problema 2 (págs. 71 y 74-75)
    ("UMA-09", f"{PDF} p.71/74-75 P2", "vo", "3", "s09", lambda s: s.v("y")),
    ("UMA-09", f"{PDF} p.71/74-75 P2", "potencia consumida", "7.5E-3", "s09",
     lambda s: s.balance_potencias().consumida),
    ("UMA-09", f"{PDF} p.71/74-75 P2", "P(V) aportada", "-3E-3", "s09",
     lambda s: s.potencia_absorbida("V1")),
    ("UMA-09", f"{PDF} p.71/74-75 P2", "P(I) aportada", "-4.5E-3", "s09",
     lambda s: s.potencia_absorbida("I1")),
    # UMA-DE3-05: examen ITIS 07/08 junio (11-6-2008), problema 6 (págs. 105 y 109)
    ("UMA-DE3-05", f"{PDF} p.105/109 P6", "IC (medida)", "0.47E-3", "s05", lambda s: s.corriente("Q1.C")),
    ("UMA-DE3-05", f"{PDF} p.105/109 P6", "IB", "0.1E-3", "s05", lambda s: s.corriente("Q1.B")),
    ("UMA-DE3-05", f"{PDF} p.105/109 P6", "IB1", "1.9E-3", "s05", lambda s: s.corriente("R2")),
    ("UMA-DE3-05", f"{PDF} p.105/109 P6", "IB2", "1.8E-3", "s05", lambda s: s.corriente("R3")),
    ("UMA-DE3-05", f"{PDF} p.105/109 P6", "IE", "0.57E-3", "s05", lambda s: s.corriente("Q1.E")),
    ("UMA-DE3-05", f"{PDF} p.105/109 P6", "ICC", "-2.37E-3", "s05", lambda s: s.corriente("V1")),
    ("UMA-DE3-05", f"{PDF} p.105/109 P6", "VO", "0.57", "s05", lambda s: s.v("e")),
    ("UMA-DE3-05", f"{PDF} p.105/109 P6", "P(VCC)", "-11.85E-3", "s05",
     lambda s: s.potencia_absorbida("V1")),
    ("UMA-DE3-05", f"{PDF} p.105/109 P6", "P(RE)", "0.3249E-3", "s05",
     lambda s: s.potencia_absorbida("R4")),
]


@pytest.mark.parametrize("ident,fuente,magnitud,oficial,fix,accesor", CATALOGO,
                         ids=[f"{c[0]}-{c[2]}" for c in CATALOGO])
def test_oficial(request, ident, fuente, magnitud, oficial, fix, accesor):
    cerca(accesor(request.getfixturevalue(fix)), oficial)


def test_uma09_estados_y_quien_aporta(s09):
    # «D1 en corte y D2 conduciendo»; aportan la fuente de tensión y la de corriente
    assert s09.estados == {"D1": "OFF", "D2": "ON"} and s09.alternativas == 0
    assert s09.balance_potencias().aportan == ("I1", "V1")


def test_de3_05_saturacion(s05):
    # (a) «Q trabaja en saturación»: único estado consistente
    assert s05.estados == {"Q1": "SATURACION"} and s05.alternativas == 0


def test_de3_05_estado_no_depende_de_vbeon(s05):
    otro = solve_piecewise_bjt(red("UMA_DE_3", "UMA-DE3-05"), modelo_de3_05("0.7"))
    assert otro.estados == s05.estados and otro.tensiones == s05.tensiones


def test_recuento():
    casos = {c[0] for c in CATALOGO}
    assert casos == {"UMA-09", "UMA-DE3-05"}
    assert len(CATALOGO) == 13
