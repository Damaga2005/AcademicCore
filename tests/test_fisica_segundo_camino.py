# SPDX-License-Identifier: MIT
"""Segundos caminos: coinciden en las muestras, detectan un resultado alterado y no dan falsas alarmas."""

import random

import pytest

from academic_core.domain.circuits.mathlab.verify import NUMERIC_ONLY, VERIFIED, Seal
from academic_core.domain.circuits.physics import segundo_camino as S
from academic_core.domain.circuits.physics.calculadoras import calcular, normalizar_entradas
from academic_core.domain.circuits.physics.muestras import MUESTRAS
from academic_core.errors import AcademicCoreError

OPERACIONES = sorted(S.SEGUNDOS)


def _calculo(op, entrada=None):
    entrada = MUESTRAS[op] if entrada is None else entrada
    return normalizar_entradas(entrada), calcular({"operacion": op, "entrada": entrada}).valores


def _alterado(x):
    if isinstance(x, bool):
        return not x
    if isinstance(x, str):
        return x + "?"
    if isinstance(x, list):
        return [_alterado(y) for y in x]
    if isinstance(x, dict):
        return {k: _alterado(v) for k, v in x.items()}
    return x * 1.07 if x else 1.0


def _con(valores, clave, nuevo):
    cabeza, _, resto = clave.partition(".")
    if isinstance(valores, list):
        i = int(cabeza)
        return valores[:i] + [_con(valores[i], resto, nuevo) if resto else nuevo] + valores[i + 1:]
    return {**valores, cabeza: _con(valores[cabeza], resto, nuevo) if resto else nuevo}


@pytest.mark.parametrize("op", OPERACIONES)
def test_coincide_en_la_muestra(op):
    entrada, valores = _calculo(op)
    cuantas, malas = S.discrepancias(op, entrada, valores)
    assert cuantas >= 1 and malas == []


@pytest.mark.parametrize("op", OPERACIONES)
def test_detecta_cualquier_magnitud_alterada(op):
    entrada, valores = _calculo(op)
    funcion, _, _ = S.SEGUNDOS[op]
    for clave in funcion(entrada, valores):
        falso = _con(valores, clave, _alterado(S.leer(valores, clave)))
        # la comprobación se hace con los valores originales y se compara con los alterados
        esperado = funcion(entrada, valores)[clave]
        assert not S.cuadra(S.leer(falso, clave), esperado, S.SEGUNDOS[op][2]), clave
        sello = S.aplicar(op, Seal(NUMERIC_ONLY, "x", ""), entrada, falso)
        assert sello.verdict != VERIFIED, clave


def _variar(x, azar):
    if isinstance(x, float) and x and x not in (3e8, 299792458.0):
        return x * azar.choice([0.5, 0.8, 0.95, 1.05, 1.3, 2.0])
    if isinstance(x, list):
        return [_variar(y, azar) for y in x]
    if isinstance(x, dict):
        return {k: _variar(v, azar) for k, v in x.items()}
    return x


@pytest.mark.parametrize("op", OPERACIONES)
def test_sin_falsas_alarmas_con_otros_datos(op):
    azar = random.Random(op)
    for _ in range(6):
        datos = {k: (_variar(v, azar) if azar.random() < 0.6 else v) for k, v in MUESTRAS[op].items()}
        try:
            sello = calcular({"operacion": op, "entrada": datos}).sello
        except AcademicCoreError:
            continue
        # con otros datos el segundo camino debe coincidir o no aplicar, no quedarse sin decidir
        assert not (sello.method == "segundo_camino" and sello.verdict != VERIFIED), (datos, sello.detail)


def test_un_verificado_solo_puede_bajar():
    entrada, valores = _calculo("teorema_steiner")
    original = Seal(VERIFIED, "propio", "d")
    assert S.aplicar("teorema_steiner", original, entrada, valores) is original
    bajado = S.aplicar("teorema_steiner", original, entrada, {**valores, "I_O": 9.0})
    assert bajado.verdict == NUMERIC_ONLY and "I_O" in bajado.detail


def test_rozamiento_cinetico_mayor_que_el_estatico_se_rechaza():
    datos = dict(MUESTRAS["calculadora_dinamica_newton_general"])
    datos["coeficiente_rozamiento_estatico"], datos["coeficiente_rozamiento_cinetico"] = 0.12, 0.75
    with pytest.raises(AcademicCoreError):
        calcular({"operacion": "calculadora_dinamica_newton_general", "entrada": datos})


def test_momento_en_el_umbral_es_un_momento():
    r = calcular({"operacion": "umbral_produccion_relativista", "entrada": MUESTRAS["umbral_produccion_relativista"]})
    E, mc2 = r.valores["E_umbral_total_J"], MUESTRAS["umbral_produccion_relativista"]["masa_proyectil_kg"] * 299792458.0 ** 2
    assert r.valores["momento_en_umbral_kg_m_s"] == pytest.approx((E * E - mc2 * mc2) ** 0.5 / 299792458.0)


def test_nivel_de_combustible_fuera_de_rango_avisa():
    r = calcular({"operacion": "indicador_capacitiu_combustible",
                  "entrada": {"kappa": 2.0, "C_medida_pF": 42.0, "C_mitad_pF": 127.5}})
    assert r.valores["fraccion_combustible_h_H"] == 0.0 and r.avisos
