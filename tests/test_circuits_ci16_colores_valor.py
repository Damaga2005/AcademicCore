# SPDX-License-Identifier: MIT
"""CI-16 A11: el código de colores de resistencias va **siempre** con su valor (§17.7).

Lo único que produce bandas es `calc_ac.calc_colores`; ninguna vista las pinta. Aquí se
exige que cada paso de la traza que nombra un color lleve también el valor en Ω, en los
dos sentidos y con 4 y 5 cifras, y que ese valor sea el de las bandas según una tabla
IEC 60062 escrita aparte en esta prueba (no la del motor). Un inventario falla si otro
fichero de `src` empieza a nombrar colores de bandas.
"""

from __future__ import annotations

import re
from decimal import Decimal
from pathlib import Path

import pytest

from academic_core.domain.circuits.circuits import calc_ac

#: IEC 60062, escrita aquí a mano: dígito de cada color y exponente del multiplicador.
DIGITO = dict(zip(("negro", "marrón", "rojo", "naranja", "amarillo", "verde", "azul",
                   "violeta", "gris", "blanco"), range(10)))
EXPONENTE = {**DIGITO, "oro": -1, "dorado": -1, "plateado": -2, "plata": -2}
COLORES = set(EXPONENTE) | {"marron", "plata", "dorado"}

E24 = (10, 11, 12, 13, 15, 16, 18, 20, 22, 24, 27, 30, 33, 36, 39, 43, 47, 51, 56, 62,
       68, 75, 82, 91)
VALORES = [Decimal(m) * Decimal(10) ** e for m in E24 for e in range(-2, 6)]


def _nombra_color(texto: str) -> bool:
    return any(re.search(rf"\b{c}\b", texto) for c in COLORES)


def _valor_iec(bandas: list[str]) -> Decimal:
    *digitos, mult = bandas
    mant = 0
    for d in digitos:
        mant = mant * 10 + DIGITO[d]
    return Decimal(mant) * Decimal(10) ** EXPONENTE[mult]


@pytest.mark.parametrize("cifras", ["4", "5"])
def test_valor_a_bandas_cada_paso_con_color_lleva_el_valor(cifras):
    # con 5 cifras la mantisa tiene 3 dígitos y el multiplicador más bajo es ×0,01:
    # el mínimo es 1,00 Ω; por debajo el motor debe rechazar, no inventar bandas
    minimo = Decimal(1) if cifras == "5" else Decimal("0.1")
    for v in VALORES:
        if v < minimo:
            with pytest.raises(calc_ac.EntradaInvalida, match="fuera del código"):
                calc_ac.calc_colores(valor=f"{v} ohm", cifras=cifras)
            continue
        r = calc_ac.calc_colores(valor=f"{v} ohm", cifras=cifras)
        num = r.valor["valor_bandas_ohm"]
        assert num == _valor_iec(r.valor["bandas"]), v
        con_color = [p for p in r.traza.pasos if _nombra_color(p.despues)]
        assert con_color, v
        for p in con_color:
            assert "Ω" in p.despues and str(num) in p.despues, (v, p.despues)


@pytest.mark.parametrize("bandas, cifras, ohm", [
    ("marrón,negro,rojo,oro", "4", Decimal(1000)),
    ("amarillo,violeta,oro,oro", "4", Decimal("4.7")),
    ("rojo,rojo,negro,negro,marrón", "5", Decimal(220)),
    ("marrón,negro,negro,rojo,marrón,marrón", "5", Decimal(10000)),
])
def test_bandas_a_valor_da_el_valor_en_el_resultado_y_en_la_traza(bandas, cifras, ohm):
    r = calc_ac.calc_colores(bandas=bandas, cifras=cifras)
    assert r.valor["valor_ohm"] == ohm
    assert all("Ω" in p.despues for p in r.traza.pasos)


def test_contraejemplo_un_paso_sin_valor_se_detecta():
    assert _nombra_color("amarillo, violeta, rojo")
    assert "Ω" not in "amarillo, violeta, rojo"


def test_solo_calc_ac_nombra_colores_de_bandas():
    src = Path(__file__).resolve().parents[1] / "src" / "academic_core"
    # «violeta» y «marrón» no salen en otro sentido en Circuitos; física nuclear
    # los usa para los quarks (otro laboratorio, sin bandas).
    # circuit_tool_measurement solo tiene los colores que se escriben de ejemplo en la calculadora, que da su valor.
    # physics_phrases_everyday habla de luz violeta en un prisma.
    fuera = {"relativitat_nuclear_particules.py", "circuit_tool_measurement.py", "physics_phrases_everyday.py"}
    con = sorted(p.name for p in src.rglob("*.py")
                 if p.name not in fuera
                 and re.search(r"\b(violeta|marrón)\b", p.read_text(encoding="utf-8")))
    assert con == ["calc_ac.py"], con
