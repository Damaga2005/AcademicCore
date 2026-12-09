# SPDX-License-Identifier: MIT
# datos: local-only (§19.1, D17): transcripción de examen; no se distribuye
"""Problemas inversos a tramos contra soluciones oficiales (regla 11), 2026-12-09.

Fuente: «Dispositivos Electrónicos: Exámenes Resueltos (2002-2009)», R. Navas-González,
Universidad de Málaga (``31_DE_uma_examenes.pdf``). Catalogados en
``docs/labs/ci9_ejercicios_reales/UMA_DE_2/CATALOGO.md`` (UMA-12) y
``.../UMA_DE_3/CATALOGO.md`` (UMA-DE3-01, 02, 07, 08, 09 y 11; figuras transcritas o revisadas el
2026-12-09 con el PDF que aportó el usuario).

UMA-DE3-07: (a) ``Rx`` para ``I = 1 mA`` lo despeja ``despeja``, con la R sustituida por una
fuente de corriente incógnita. (b) Thévenin y Norton desde A(+)–B(−) los da ``resolver_dc`` sobre
``SolucionInversa.circuito``, el circuito con la ``Rx`` del motor: el netlist trae un marcador de
1 Ω, no la cifra oficial.

UMA-DE3-01, 08 y 11 («el circuito se ha probado en el laboratorio»; «se desea vo = 1.7 V»): el
netlist transcribe la figura con las fuentes desconocidas a 0 como marcador. Las medidas del
enunciado se transcriben tal cual con ``Medida``, y el motor despeja las fuentes con
``despeja_fuentes``. Las demás magnitudes son lecturas de su ``solucion``, incluido el balance de
potencias (``balance_potencias``). Cada R del netlist va orientada según la flecha de corriente de
la figura, así que ``corriente(R)`` es la corriente pedida con su signo.

UMA-DE3-02 y 09: el motor identifica ``VBEon``, ``VCEsat`` y ``β`` a partir de los niveles medidos
(``VIH``, ``VIL`` y ``VOL``; ``VOH = VCC`` no depende de ellos). En DE3-09 ese modelo se usa para
los dos BJT de la cadena de la Figura 2(c), «dos inversores idénticos al de la Figura 2(a)», que se
resuelve con ``solve_piecewise_bjt``. Pasar el modelo identificado a la otra red es transcribir que
los transistores son idénticos; no se hace ninguna cuenta con él.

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

Discrepancias (``xfail`` estricto):

* UMA-DE3-02 (c) ``VBEon = 0.662 V``: el motor da 0.622 V. La propia solución escribe
  ``VBEon = VIL`` y VIL = 0.622 V en la tabla del enunciado, así que parece una errata, pero se
  deja como discrepancia;
* UMA-DE3-11 (b) ``P(vi) = 9.9 µW``: el motor da 10.8 µW. La solución calcula
  ``Ii = 0.041 − (0.02 + 0.009)`` mA y escribe 0.011 mA, cuando la resta da 0.012 mA
  (0.9 V × 0.012 mA = 10.8 µW).

UMA-12 (c) y UMA-DE3-02 (b), resueltos el 2026-12-09:

* UMA-12 (c), ``RC`` para un consumo estático de 3 mW. La solución (pág. 74) lo define como la
  potencia que aporta ``VCC`` con la salida a 0 lógico. El motor identifica ``RC`` con el objetivo
  ``consumo_entrada_alta`` y ``RBB`` proporcional (``RBB/RC = 5``, del enunciado), partiendo del
  modelo identificado en (b);
* UMA-DE3-02 (b), el fan-out ``n = 36``: ``fan_out`` conecta ``n`` copias de la puerta a la salida
  y busca el mayor ``n`` con salida alta ≥ ``VIH`` y baja ≤ ``VIL``. Las copias se enumeran en el
  mismo estado: es un límite declarado del motor.

No queda nada no soportado en este fichero.
"""
from __future__ import annotations

from decimal import Decimal
from fractions import Fraction as F
from pathlib import Path

import pytest

from dataclasses import replace

from academic_core.domain.circuits.circuits.inverso_tramos import (
    Incognita, Medida, Objetivo, despeja_fuentes, identifica_parametros,
)
from academic_core.domain.circuits.circuits.solver import resolver_dc
from academic_core.domain.circuits.circuits.spice import parse_spice
from academic_core.domain.circuits.circuits.tramos import ModeloDiodo
from academic_core.domain.circuits.circuits.tramos_bjt import (
    ModeloBJTTramos, fan_out, solve_piecewise_bjt,
)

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


@pytest.fixture(scope="module")
def i12c(i12):
    # (c) RC para un consumo estático de 3 mW; RBB/RC = 5 se conserva; modelo de (b)
    return identifica_parametros(red("UMA_DE_2", "UMA-12"), i12.modelos, "V2", "c", 0, 3,
                                 [Incognita("R1", proporcionales=("R2",))],
                                 [Objetivo.igual("consumo_entrada_alta", "3E-3")], alimentacion="V1")


@pytest.fixture(scope="module")
def d01():
    # tabla de medidas: VAC = 2 V, VBC = 4 V, I6 = 9 mA (C es la referencia)
    return despeja_fuentes(red("UMA_DE_3", "UMA-DE3-01"), {}, ["V1", "V2"],
                           [Medida.tension("a", "0", 2), Medida.tension("b", "0", 4),
                            Medida.corriente("R6", "9E-3")])


@pytest.fixture(scope="module")
def d07():
    # (a) se sabe que I = 1 mA (corriente de R1 de C a masa); Rx (R4) es la incógnita
    return despeja_fuentes(red("UMA_DE_3", "UMA-DE3-07"), {}, ["R4"],
                           [Medida.corriente("R1", "1E-3")])


@pytest.fixture(scope="module")
def th07(d07):
    # (b) equivalentes desde los terminales A(+) (masa) y B(−)
    return (resolver_dc(d07.circuito, "THEVENIN", ("0", "B")).equivalente,
            resolver_dc(d07.circuito, "NORTON", ("0", "B")).equivalente)


@pytest.fixture(scope="module")
def d08():
    # tabla de medidas: VAC = 2 V, VBC = 5 V; diodo con Vγ = 0.7 V
    return despeja_fuentes(red("UMA_DE_3", "UMA-DE3-08"),
                           {"D1": ModeloDiodo("D1", vgamma=F("0.7"))}, ["V1", "V2"],
                           [Medida.tension("a", "0", 2), Medida.tension("b", "0", 5)])


@pytest.fixture(scope="module")
def d11():
    # se desea vo = 1.7 V; D: Vγ = 0.7 V; Q: VBE = 0.7 V, VCEsat = 0.2 V, β = 100
    modelos = {"D1": ModeloDiodo("D1", vgamma=F("0.7")),
               "Q1": ModeloBJTTramos("Q1", beta=100, vbe_on=F("0.7"), vce_sat=F("0.2"))}
    return despeja_fuentes(red("UMA_DE_3", "UMA-DE3-11"), modelos, ["V2"],
                           [Medida.tension("o", "0", "1.7")])


INCOGNITAS_RTL = INCOGNITAS_12
#: tabla de niveles medidos de DE3-02 y DE3-09 (VOH = VCC no depende del modelo)
MEDIDOS_RTL = [Objetivo.igual("vih", "0.912"), Objetivo.igual("vil", "0.622"),
               Objetivo.igual("vol", "0.1")]


@pytest.fixture(scope="module")
def i02():
    return identifica_parametros(red("UMA_DE_3", "UMA-DE3-02"), {"Q1": ModeloBJTTramos("Q1", beta=100)},
                                 "V2", "c", 0, 3, INCOGNITAS_RTL, MEDIDOS_RTL)


@pytest.fixture(scope="module")
def f02(i02):
    # fan-out: cargas idénticas a la puerta de la Figura 2(a), que comparten VCC (V1)
    return fan_out(red("UMA_DE_3", "UMA-DE3-02"), i02.modelos, "V2", "c", i02.niveles,
                   alimentacion=("V1",))


@pytest.fixture(scope="module")
def s09():
    q = identifica_parametros(red("UMA_DE_3", "UMA-DE3-09a"), {"Q1": ModeloBJTTramos("Q1", beta=100)},
                              "V2", "c", 0, 3, INCOGNITAS_RTL, MEDIDOS_RTL).modelos["Q1"]
    # dos inversores idénticos al de la Figura 2(a); LED con Vγ = 1.2 V
    return solve_piecewise_bjt(red("UMA_DE_3", "UMA-DE3-09"),
                               {"Q1": q, "Q2": replace(q, ref="Q2"),
                                "D1": ModeloDiodo("D1", vgamma=F("1.2"))})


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

#: (caso, fuente, magnitud, oficial, fixture, accesor)
CATALOGO_DE3 = [
    # UMA-DE3-01: examen ITIS 06/07 septiembre, problema 1 (págs. 99 y 101)
    ("UMA-DE3-01", f"{PDF} p.99/101 P1", "I1", "-1E-3", "d01", lambda d: d.solucion.corriente("R1")),
    ("UMA-DE3-01", f"{PDF} p.99/101 P1", "I5", "-6E-3", "d01", lambda d: d.solucion.corriente("R5")),
    ("UMA-DE3-01", f"{PDF} p.99/101 P1", "V1", "1", "d01", lambda d: d.valores["V1"]),
    ("UMA-DE3-01", f"{PDF} p.99/101 P1", "V2", "10", "d01", lambda d: d.valores["V2"]),
    ("UMA-DE3-01", f"{PDF} p.99/101 P1", "potencia consumida", "150E-3", "d01",
     lambda d: d.solucion.balance_potencias().consumida),
    ("UMA-DE3-01", f"{PDF} p.99/101 P1", "P(V1)", "10E-3", "d01",
     lambda d: d.solucion.potencia_absorbida("V1")),
    ("UMA-DE3-01", f"{PDF} p.99/101 P1", "P(V2)", "-150E-3", "d01",
     lambda d: d.solucion.potencia_absorbida("V2")),
    # UMA-DE3-07: examen ITIS 07/08 septiembre, problema 2 (págs. 111 y 116)
    ("UMA-DE3-07", f"{PDF} p.111/116 P2", "Rx", "1E3", "d07", lambda d: d.valores["R4"]),
    ("UMA-DE3-07", f"{PDF} p.111/116 P2", "ETH", "4.5", "th07", lambda t: t[0]["Vth"]),
    ("UMA-DE3-07", f"{PDF} p.111/116 P2", "RTH (≈ 1.071 kΩ)", "1.071E3", "th07", lambda t: t[0]["Rth"]),
    ("UMA-DE3-07", f"{PDF} p.111/116 P2", "IN", "4.2E-3", "th07", lambda t: t[1]["In"]),
    ("UMA-DE3-07", f"{PDF} p.111/116 P2", "RN (≈ 1.071 kΩ)", "1.071E3", "th07", lambda t: t[1]["Rn"]),
    # UMA-DE3-08: examen ITIS 08/09 junio, problema 1 (págs. 117 y 119)
    ("UMA-DE3-08", f"{PDF} p.117/119 P1", "ID", "0", "d08", lambda d: d.solucion.corriente("D1")),
    ("UMA-DE3-08", f"{PDF} p.117/119 P1", "I3", "-3E-3", "d08", lambda d: d.solucion.corriente("R3")),
    ("UMA-DE3-08", f"{PDF} p.117/119 P1", "V1", "4", "d08", lambda d: d.valores["V1"]),
    ("UMA-DE3-08", f"{PDF} p.117/119 P1", "V2", "10", "d08", lambda d: d.valores["V2"]),
    ("UMA-DE3-08", f"{PDF} p.117/119 P1", "potencia consumida", "80E-3", "d08",
     lambda d: d.solucion.balance_potencias().consumida),
    ("UMA-DE3-08", f"{PDF} p.117/119 P1", "P(V1)", "4E-3", "d08",
     lambda d: d.solucion.potencia_absorbida("V1")),
    ("UMA-DE3-08", f"{PDF} p.117/119 P1", "P(V2)", "-80E-3", "d08",
     lambda d: d.solucion.potencia_absorbida("V2")),
    # UMA-DE3-11: examen ITIS 08/09 septiembre, problema 1 (págs. 123 y 125-126)
    ("UMA-DE3-11", f"{PDF} p.123/125-126 P1", "vi", "0.9", "d11", lambda d: d.valores["V2"]),
    ("UMA-DE3-11", f"{PDF} p.123/125-126 P1", "P(VCC)", "-15.205E-3", "d11",
     lambda d: d.solucion.potencia_absorbida("V1")),
    ("UMA-DE3-11", f"{PDF} p.123/125-126 P1", "P(D)", "0.7E-3", "d11",
     lambda d: d.solucion.potencia_absorbida("D1")),
    ("UMA-DE3-11", f"{PDF} p.123/125-126 P1", "P(Q)", "3.414E-3", "d11",
     lambda d: d.solucion.potencia_absorbida("Q1")),
    # UMA-DE3-02: examen ITIS 06/07 septiembre, problema 2 (págs. 99 y 102)
    ("UMA-DE3-02", f"{PDF} p.99/102 P2", "NML", "0.522", "i02", lambda r: r.niveles.nml),
    ("UMA-DE3-02", f"{PDF} p.99/102 P2", "NMH", "2.088", "i02", lambda r: r.niveles.nmh),
    ("UMA-DE3-02", f"{PDF} p.99/102 P2", "NM", "0.522", "i02", lambda r: r.niveles.nm),
    ("UMA-DE3-02", f"{PDF} p.99/102 P2", "VCEsat", "0.1", "i02", lambda r: r.valores[("Q1", "vce_sat")]),
    ("UMA-DE3-02", f"{PDF} p.99/102 P2", "β", "50", "i02", lambda r: r.valores[("Q1", "beta")]),
    ("UMA-DE3-02", f"{PDF} p.99/102 P2", "fan-out", "36", "f02", lambda f: f.n),
    # UMA-12 (c): examen extraordinario ITIG 04/05, problema 1 (págs. 71 y 74)
    ("UMA-12", f"{PDF} p.71/73-74 P1", "RC (PCC = 3 mW)", "2.9E3", "i12c",
     lambda r: r.valores[("R1", "valor")]),
    # UMA-DE3-09: examen ITIS 08/09 junio, problema 2 (págs. 117 y 120-121)
    ("UMA-DE3-09", f"{PDF} p.117/120-121 P2", "vo1 (≈ 2.40)", "2.40", "s09", lambda s: s.v("n1")),
    ("UMA-DE3-09", f"{PDF} p.117/120-121 P2", "vo2", "0.1", "s09", lambda s: s.v("o2")),
]

DISCREPANCIAS = [
    ("UMA-DE3-02", f"{PDF} p.99/102 P2", "VBEon", "0.662", "i02",
     lambda r: r.valores[("Q1", "vbe_on")],
     "motor 0.622 V; la solución escribe VBEon = VIL y VIL = 0.622 V en la tabla"),
    ("UMA-DE3-11", f"{PDF} p.123/125-126 P1", "P(vi)", "9.9E-6", "d11",
     lambda d: d.solucion.potencia_absorbida("V2"),
     "motor 10.8 µW; la solución resta 0.041 − 0.029 mA y escribe 0.011 en vez de 0.012"),
]

NO_SOPORTADOS = []


@pytest.mark.parametrize("ident,fuente,magnitud,oficial,accesor", CATALOGO,
                         ids=[f"{c[0]}-{c[2]}" for c in CATALOGO])
def test_oficial(i12, ident, fuente, magnitud, oficial, accesor):
    cerca(accesor(i12), oficial)


@pytest.mark.parametrize("ident,fuente,magnitud,oficial,fix,accesor", CATALOGO_DE3,
                         ids=[f"{c[0]}-{c[2]}" for c in CATALOGO_DE3])
def test_oficial_de3(request, ident, fuente, magnitud, oficial, fix, accesor):
    cerca(accesor(request.getfixturevalue(fix)), oficial)


@pytest.mark.parametrize("ident,fuente,magnitud,oficial,fix,accesor,nota", DISCREPANCIAS,
                         ids=[f"{c[0]}-{c[2]}" for c in DISCREPANCIAS])
@pytest.mark.xfail(strict=True, raises=AssertionError, reason="discrepancia con la cifra impresa")
def test_discrepancia(request, ident, fuente, magnitud, oficial, fix, accesor, nota):
    cerca(accesor(request.getfixturevalue(fix)), oficial)


def test_de3_01_aporta_solo_v2(d01):
    # «aportada únicamente por la fuente independiente V2»
    assert d01.solucion.balance_potencias().aportan == ("V2",)
    assert len(d01.todas) == 1


def test_de3_07_rth_es_15_14_kohm(th07):
    # la solución da también la fracción: RTH = RN = 15/14 kΩ
    assert th07[0]["Rth"] == F(15000, 14) == th07[1]["Rn"]


def test_de3_07_rx_unica(d07):
    assert len(d07.todas) == 1 and not d07.indeterminados


def test_de3_08_diodo_cortado_y_aporta_solo_v2(d08):
    # «el diodo estará cortado»; «aportada únicamente por la fuente independiente V2»
    assert d08.solucion.estados == {"D1": "OFF"}
    assert d08.solucion.balance_potencias().aportan == ("V2",)
    assert len(d08.todas) == 1 and not d08.indeterminados


def test_de3_11_estados(d11):
    # «D debe conducir»; «Q debe conducir en su región activa»; única solución
    assert d11.solucion.estados == {"D1": "ON", "Q1": "ACTIVA"}
    assert len(d11.todas) == 1 and not d11.indeterminados


def test_de3_09_estados(s09):
    # «Q1 está en corte, Q2 conduce en saturación y el diodo LED está iluminado»
    assert s09.estados == {"D1": "ON", "Q1": "CORTE", "Q2": "SATURACION"}
    assert s09.alternativas == 0


def test_uma12_exacto(i12):
    # los parámetros salen como fracciones que anulan exactamente las especificaciones
    assert i12.exacto and i12.residuo == 0


def test_uma12_otro_valor_inicial(i12):
    otro = uma12(ModeloBJTTramos("Q1", beta=20, vbe_on=F("0.5"), vce_sat=F("0.3")))
    assert otro.valores == i12.valores


def test_recuento():
    """Recuento separado (regla 11): en alcance = coinciden + discrepan + no soportados."""
    coinciden = {c[0] for c in CATALOGO}.union(c[0] for c in CATALOGO_DE3)
    discrepan = {c[0] for c in DISCREPANCIAS}
    no_soportados = {c[0] for c in NO_SOPORTADOS}
    assert coinciden.union(discrepan, no_soportados) == {
        "UMA-12", "UMA-DE3-01", "UMA-DE3-02", "UMA-DE3-07", "UMA-DE3-08", "UMA-DE3-09", "UMA-DE3-11"}
    assert len(CATALOGO) == 8 and len(CATALOGO_DE3) == 32
    assert len(DISCREPANCIAS) == 2 and not no_soportados
    # casos enteros que coinciden: UMA-12, DE3-01, 07, 08 y 09; DE3-02 y 11 discrepan en una cifra
    assert coinciden.difference(discrepan) == {"UMA-12", "UMA-DE3-01", "UMA-DE3-07", "UMA-DE3-08",
                                               "UMA-DE3-09"}
