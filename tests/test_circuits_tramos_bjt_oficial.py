# SPDX-License-Identifier: MIT
# datos: local-only (§19.1, D17): transcripción de examen; no se distribuye
"""BJT y diodos a tramos contra soluciones oficiales (regla 11), 2026-12-08.

Fuente: «Dispositivos Electrónicos: Exámenes Resueltos (2002-2009)», R. Navas-González,
Universidad de Málaga (``31_DE_uma_examenes.pdf``). Catalogados en
``docs/labs/ci9_ejercicios_reales/UMA_DE/CATALOGO.md`` (UMA-01, UMA-04) y
``.../UMA_DE_2/CATALOGO.md`` (UMA-11, UMA-15, UMA-17, UMA-20).

Qué hace la prueba: lee el netlist transcrito de la figura (``redes/*.net``), pasa los
modelos a tramos con los datos del enunciado (β, V_BE,on, V_CE,sat, Vγ) y pide al motor
la magnitud preguntada por su API pública (``solve_piecewise_bjt``,
``caracteristica_bjt``, ``niveles_logicos``). Compara con la cifra impresa en la
solución. No deriva entradas ni opera con las salidas: cada magnitud es un atributo o
método del motor.

Elección declarada de la prueba: el barrido de la característica se pide en
``[0, VCC]`` (el recorrido de una entrada lógica de esa alimentación). Por eso en UMA-20
(«vi ≥ 1.17 V») solo se contrasta el extremo inferior; que siga valiendo por encima de
VCC no se comprueba.

Tolerancia: media unidad de la última cifra impresa (el motor da fracciones exactas; la
solución redondea). Unidades: la cifra oficial se transcribe en unidades SI con la
potencia de diez del prefijo impreso (``5.8 µA`` → ``"5.8E-6"``).

UMA-11 ``PCC = 12 mW`` (2026-12-09): la solución (pág. 64, apartado c) define el consumo estático
como la potencia que aporta ``VCC`` con la salida a 0 lógico, es decir, con una entrada alta. El
motor la da con ``consumo_estatico(…).entrada_alta``, que pone la entrada a ``VOH``. Antes de esa
fecha estaba no soportado: la media de los dos estados daría 6 mW, y no se ajustó.
"""
from __future__ import annotations

from decimal import Decimal
from fractions import Fraction as F
from pathlib import Path

import pytest

from academic_core.domain.circuits.circuits.spice import parse_spice
from academic_core.domain.circuits.circuits.tramos import ModeloDiodo
from academic_core.domain.circuits.circuits.tramos_bjt import (
    ModeloBJTTramos, caracteristica_bjt, consumo_estatico, niveles_logicos, solve_piecewise_bjt,
)

RAIZ = Path(__file__).resolve().parents[1] / "docs" / "labs" / "ci9_ejercicios_reales"
PDF = "31_DE_uma_examenes.pdf"


def red(carpeta: str, ident: str):
    c, info = parse_spice((RAIZ / carpeta / "redes" / f"{ident}.net").read_text())
    assert not info.ignoradas, info.ignoradas   # nada de la figura se pierde al leerla
    return c


def bjt(ref):  # datos comunes de los enunciados: β = 100, V_BE,on = 0.7 V, V_CE,sat = 0.2 V
    return ModeloBJTTramos(ref, beta=100, vbe_on=F("0.7"), vce_sat=F("0.2"))


def diodo(ref, vg="0.7"):
    return ModeloDiodo(ref, kind="VGAMMA", vgamma=F(vg))


def cerca(motor, oficial: str):
    """|motor − oficial| ≤ media unidad de la última cifra impresa."""
    d = Decimal(oficial)
    tol = F(1, 2) * F(10) ** d.as_tuple().exponent
    assert abs(F(motor) - F(d)) <= tol, f"motor {float(motor)!r} frente a oficial {oficial}"


# ---------------------------------------------------------------- modelos -------- #
M01 = {"D1": diodo("D1"), "D2": diodo("D2"), "Q1": bjt("Q1")}
M04 = {"Q1": bjt("Q1"), "Q2": bjt("Q2")}
M11 = {"D1": diodo("D1"), "D2": diodo("D2"), "Q1": bjt("Q1")}
M15 = {"Q1": bjt("Q1")}
M20 = {"D1": diodo("D1", "0.4"), "Q1": bjt("Q1")}


@pytest.fixture(scope="module")
def s01():
    return solve_piecewise_bjt(red("UMA_DE", "UMA-01"), M01)


@pytest.fixture(scope="module")
def s04():
    return solve_piecewise_bjt(red("UMA_DE", "UMA-04"), M04)


@pytest.fixture(scope="module")
def n04():
    return niveles_logicos(caracteristica_bjt(red("UMA_DE", "UMA-04"), M04, "V2", "c1", 0, 5))


@pytest.fixture(scope="module")
def n11():
    return niveles_logicos(caracteristica_bjt(red("UMA_DE_2", "UMA-11"), M11, "V2", "c", 0, 5))


@pytest.fixture(scope="module")
def c11(n11):
    # consumo estático: potencia de VCC (V1) con la entrada va (V2) a cada nivel lógico
    return consumo_estatico(red("UMA_DE_2", "UMA-11"), M11, "V1", "V2", n11)


@pytest.fixture(scope="module")
def car15():
    return caracteristica_bjt(red("UMA_DE_2", "UMA-15"), M15, "V2", "c", 0, 5)


@pytest.fixture(scope="module")
def car17():
    return caracteristica_bjt(red("UMA_DE_2", "UMA-17"), M15, "V2", "c", 0, 5)


@pytest.fixture(scope="module")
def s20():
    return solve_piecewise_bjt(red("UMA_DE_2", "UMA-20"), M20)


@pytest.fixture(scope="module")
def car20():
    return caracteristica_bjt(red("UMA_DE_2", "UMA-20"), M20, "V2", "c", 0, 5)


# ------------------------------------------------------- catálogo trazable -------- #
# (id, fuente, magnitud, oficial impreso, fixture, accesor del motor)
CATALOGO = [
    # UMA-01: examen ordinario ITIG 02/03, problema 1 (págs. 11 y 13)
    ("UMA-01", f"{PDF} p.11/13 P1", "IB", "5.8E-6", "s01", lambda s: s.corriente("Q1.B")),
    ("UMA-01", f"{PDF} p.11/13 P1", "IDB", "5.8E-6", "s01", lambda s: s.corriente("D1")),
    ("UMA-01", f"{PDF} p.11/13 P1", "IDE", "585.8E-6", "s01", lambda s: s.corriente("D2")),
    ("UMA-01", f"{PDF} p.11/13 P1", "VBE", "0.7", "s01", lambda s: s.bjt["Q1"].vbe),
    ("UMA-01", f"{PDF} p.11/13 P1", "IC", "580E-6", "s01", lambda s: s.corriente("Q1.C")),
    ("UMA-01", f"{PDF} p.11/13 P1", "IRC", "580E-6", "s01", lambda s: s.corriente("R3")),
    ("UMA-01", f"{PDF} p.11/13 P1", "VRC", "5.8", "s01", lambda s: s.tension_elemento("R3")),
    ("UMA-01", f"{PDF} p.11/13 P1", "VCE", "3.5", "s01", lambda s: s.bjt["Q1"].vce),
    ("UMA-01", f"{PDF} p.11/13 P1", "VRB1", "7.9", "s01", lambda s: s.tension_elemento("R1")),
    ("UMA-01", f"{PDF} p.11/13 P1", "IRB1", "7.9E-6", "s01", lambda s: s.corriente("R1")),
    ("UMA-01", f"{PDF} p.11/13 P1", "VRB2", "2.1", "s01", lambda s: s.tension_elemento("R2")),
    ("UMA-01", f"{PDF} p.11/13 P1", "IRB2", "2.1E-6", "s01", lambda s: s.corriente("R2")),
    ("UMA-01", f"{PDF} p.11/13 P1", "ICC", "587.9E-6", "s01", lambda s: s.corriente_entregada("V1")),
    ("UMA-01", f"{PDF} p.11/13 P1", "vo", "4.2", "s01", lambda s: s.v("c")),
    ("UMA-01", f"{PDF} p.11/13 P1", "P(VCC)", "5.879E-3", "s01", lambda s: s.potencia_entregada("V1")),
    # UMA-04: examen ordinario II 03/04, problema 1 (págs. 27 y 29)
    ("UMA-04", f"{PDF} p.27/29 P1", "VOH", "5", "n04", lambda n: n.voh),
    ("UMA-04", f"{PDF} p.27/29 P1", "VOL", "0.9", "n04", lambda n: n.vol),
    ("UMA-04", f"{PDF} p.27/29 P1", "VIL", "1.4", "n04", lambda n: n.vil),
    ("UMA-04", f"{PDF} p.27/29 P1", "VIH", "4.68", "n04", lambda n: n.vih),
    ("UMA-04", f"{PDF} p.27/29 P1", "NM", "0.32", "n04", lambda n: n.nm),
    ("UMA-04", f"{PDF} p.27/29 P1", "vo (vi=1.5)", "4.875", "s04", lambda s: s.v("c1")),
    ("UMA-04", f"{PDF} p.27/29 P1", "P(VCC) (vi=1.5)", "62.5E-6", "s04", lambda s: s.potencia_entregada("V1")),
    ("UMA-04", f"{PDF} p.27/29 P1", "IB2 (vi=1.5)", "0.125E-6", "s04", lambda s: s.corriente("Q2.B")),
    # UMA-11: examen ordinario ITIG 04/05, problema 1 (págs. 61 y 63-66)
    ("UMA-11", f"{PDF} p.61/63-66 P1", "VOH", "5", "n11", lambda n: n.voh),
    ("UMA-11", f"{PDF} p.61/63-66 P1", "VOL", "0.2", "n11", lambda n: n.vol),
    ("UMA-11", f"{PDF} p.61/63-66 P1", "VIL", "2.45", "n11", lambda n: n.vil),
    ("UMA-11", f"{PDF} p.61/63-66 P1", "VIH", "2.49", "n11", lambda n: n.vih),
    ("UMA-11", f"{PDF} p.61/63-66 P1", "NML", "2.25", "n11", lambda n: n.nml),
    ("UMA-11", f"{PDF} p.61/63-66 P1", "NMH", "2.51", "n11", lambda n: n.nmh),
    ("UMA-11", f"{PDF} p.61/63-66 P1", "NM", "2.25", "n11", lambda n: n.nm),
    ("UMA-11", f"{PDF} p.61/63-66 P1", "TW", "0.04", "n11", lambda n: n.tw),
    ("UMA-11", f"{PDF} p.61/63-66 P1", "LS", "4.8", "n11", lambda n: n.ls),
    ("UMA-11", f"{PDF} p.61/63-66 P1", "PCC", "12E-3", "c11", lambda c: c.entrada_alta),
    # UMA-15: examen ordinario ITIG 05/06, problema 1 (págs. 79 y 81-82)
    ("UMA-15", f"{PDF} p.79/81-82 P1", "fin de corte (vi ≤ 1.4)", "1.4", "car15",
     lambda c: c.intervalos_con("Q1", "CORTE")[0][1]),
    ("UMA-15", f"{PDF} p.79/81-82 P1", "vo en corte", "2.5", "car15",
     lambda c: c.tramo_de({"Q1": "CORTE"}).ordenada),
    ("UMA-15", f"{PDF} p.79/81-82 P1", "pendiente en corte", "0", "car15",
     lambda c: c.tramo_de({"Q1": "CORTE"}).pendiente),
    ("UMA-15", f"{PDF} p.79/81-82 P1", "inicio de saturación (vi ≥ 1.423)", "1.423", "car15",
     lambda c: c.intervalos_con("Q1", "SATURACION")[0][0]),
    ("UMA-15", f"{PDF} p.79/81-82 P1", "vo en saturación", "0.2", "car15",
     lambda c: c.tramo_de({"Q1": "SATURACION"}).ordenada),
    ("UMA-15", f"{PDF} p.79/81-82 P1", "pendiente en saturación", "0", "car15",
     lambda c: c.tramo_de({"Q1": "SATURACION"}).pendiente),
    # UMA-17: examen extraordinario ITIG 05/06, problema 2 (págs. 87 y 89)
    ("UMA-17", f"{PDF} p.87/89 P2", "inicio de activa", "1.4", "car17",
     lambda c: c.intervalos_con("Q1", "ACTIVA")[0][0]),
    ("UMA-17", f"{PDF} p.87/89 P2", "fin de activa", "1.423", "car17",
     lambda c: c.intervalos_con("Q1", "ACTIVA")[0][1]),
    ("UMA-17", f"{PDF} p.87/89 P2", "pendiente en activa", "-100", "car17",
     lambda c: c.tramo_de({"Q1": "ACTIVA"}).pendiente),
    ("UMA-17", f"{PDF} p.87/89 P2", "ordenada en activa", "142.5", "car17",
     lambda c: c.tramo_de({"Q1": "ACTIVA"}).ordenada),
    # UMA-20: examen ITIS 06/07 junio, problema 6 (págs. 93 y 97-98)
    ("UMA-20", f"{PDF} p.93/97-98 P6", "vi mínima con Ds ON y Q activa", "1.17", "car20",
     lambda c: c.intervalos_con({"D1": "ON", "Q1": "ACTIVA"})[0][0]),
    ("UMA-20", f"{PDF} p.93/97-98 P6", "vo (vi=2)", "0.3", "s20", lambda s: s.v("c")),
    ("UMA-20", f"{PDF} p.93/97-98 P6", "P(VCC) (vi=2)", "2.35E-3", "s20",
     lambda s: s.potencia_entregada("V1")),
]

NO_SOPORTADOS = []


@pytest.mark.parametrize("ident,fuente,magnitud,oficial,fix,accesor", CATALOGO,
                         ids=[f"{c[0]}-{c[2]}" for c in CATALOGO])
def test_oficial(request, ident, fuente, magnitud, oficial, fix, accesor):
    cerca(accesor(request.getfixturevalue(fix)), oficial)


def test_uma01_estados(s01):
    # «Q en activa y DB y DE conduciendo»
    assert s01.estados == {"D1": "ON", "D2": "ON", "Q1": "ACTIVA"}
    assert s01.alternativas == 0


def test_uma04c_sin_valor_logico(n04):
    # (c) «En vi = 1.5 V no es asignable ningún valor lógico»
    assert n04.valor_logico(F("1.5")) is None


def test_uma17_activa_un_solo_intervalo(car17):
    assert len(car17.intervalos_con("Q1", "ACTIVA")) == 1


def test_uma20_estados(s20):
    assert s20.estados == {"D1": "ON", "Q1": "ACTIVA"}


def test_uma20_rango_hasta_el_final_del_barrido(car20):
    # «vi ≥ 1.17»: un único intervalo que llega al final del barrido pedido
    iv = car20.intervalos_con({"D1": "ON", "Q1": "ACTIVA"})
    assert len(iv) == 1 and iv[0][1] == 5


def test_recuento():
    """Recuento separado (regla 11): en alcance = coinciden + no soportados."""
    coinciden = {c[0] for c in CATALOGO}
    no_soportados = {c[0] for c in NO_SOPORTADOS}
    casos = coinciden.union(no_soportados)
    assert casos == {"UMA-01", "UMA-04", "UMA-11", "UMA-15", "UMA-17", "UMA-20"}
    assert len(CATALOGO) == 46 and len(NO_SOPORTADOS) == 0
    # desde el 2026-12-09 (PCC con consumo_estatico) no queda ningún caso parcial
    assert not no_soportados.intersection(coinciden)
